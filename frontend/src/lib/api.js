import axios from 'axios';
import { fetchAllPages } from './paginate.js';

export const API_BASE_URL =
  (typeof import.meta !== 'undefined' && import.meta.env && import.meta.env.VITE_API_URL !== undefined)
    ? import.meta.env.VITE_API_URL
    : 'http://localhost:8000';

// In-memory CSRF token store (never written to localStorage or sessionStorage)
let inMemoryCsrfToken = null;

export function setCsrfToken(token) {
  inMemoryCsrfToken = token || null;
}

export function getCsrfToken() {
  return inMemoryCsrfToken;
}

export function getReportPhotoUrl(photoUrl) {
  if (!photoUrl) return null;
  if (photoUrl.startsWith('http://') || photoUrl.startsWith('https://')) {
    return photoUrl;
  }
  return `${API_BASE_URL}${photoUrl}`;
}

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 45000,
  withCredentials: true, // Enable sending HttpOnly cookies cross-origin / same-origin
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor: attach CSRF token header on mutating operations
apiClient.interceptors.request.use(
  (config) => {
    const method = config.method?.toUpperCase();
    if (inMemoryCsrfToken && ['POST', 'PATCH', 'PUT', 'DELETE'].includes(method)) {
      config.headers['X-CSRF-Token'] = inMemoryCsrfToken;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor to format errors
apiClient.interceptors.response.use(
  (response) => {
    if (response.data && response.data.csrf_token) {
      setCsrfToken(response.data.csrf_token);
    }
    return response;
  },
  (error) => {
    if (error.response?.status === 409) {
      error.isDuplicate = true;
    }
    return Promise.reject(error);
  }
);

export const api = apiClient;

// ── Campus Locations ────────────────────────────────────────────────────────
export async function fetchCampusLocations({ includeInactive = false } = {}) {
  const res = await apiClient.get('/api/campus-locations', {
    params: includeInactive ? { include_inactive: true } : undefined,
  });
  return res.data;
}

export async function createCampusLocation(payload) {
  const res = await apiClient.post('/api/campus-locations', payload);
  return res.data;
}

export async function updateCampusLocation(locationId, payload, ifMatch = null) {
  const headers = {};
  if (ifMatch) {
    headers['If-Match'] = ifMatch.startsWith('"') ? ifMatch : `"${ifMatch}"`;
  }
  const res = await apiClient.patch(`/api/campus-locations/${locationId}`, payload, { headers });
  return res.data;
}

// ── Water Points ────────────────────────────────────────────────────────────
/**
 * Fetches water points with server-computed current_status and active_report_id preserved.
 */
export async function fetchWaterPoints({ includeInactive = false, campusLocationId, type } = {}) {
  const baseParams = {};
  if (includeInactive) baseParams.include_inactive = true;
  if (campusLocationId) baseParams.campus_location_id = campusLocationId;
  if (type) baseParams.type = type;

  return fetchAllPages(async ({ skip, limit }) => {
    const res = await apiClient.get('/api/water-points', {
      params: { ...baseParams, skip, limit },
    });
    return res.data;
  });
}

export async function createWaterPoint(payload) {
  const res = await apiClient.post('/api/water-points', payload);
  return res.data;
}

export async function updateWaterPoint(waterPointId, payload) {
  const res = await apiClient.patch(`/api/water-points/${waterPointId}`, payload);
  return res.data;
}

// ── Public Reports & Confirmations ──────────────────────────────────────────
export async function fetchReports() {
  const [unresolved, resolved] = await Promise.all([
    fetchAllPages(async ({ skip, limit }) => {
      const res = await apiClient.get('/api/reports', {
        params: { status: 'reported_unavailable', skip, limit },
      });
      return res.data;
    }),
    apiClient
      .get('/api/reports', {
        params: { status: 'staff_confirmed_resolved', limit: 100 },
      })
      .then((res) => res.data),
  ]);

  return [...unresolved, ...resolved];
}

export async function fetchReportConfig() {
  const res = await apiClient.get('/api/reports/config');
  return res.data;
}

export async function fetchMyConfirmations() {
  const res = await apiClient.get('/api/reports/my-confirmations');
  return res.data?.report_ids || [];
}

export async function submitReport(waterPointId, description, photoFile = null) {
  if (photoFile) {
    const formData = new FormData();
    formData.append('water_point_id', String(Number(waterPointId)));
    formData.append('description', description.trim());
    formData.append('photo', photoFile);
    const res = await apiClient.post('/api/reports', formData, {
      headers: { 'Content-Type': undefined },
    });
    return res.data;
  }

  const res = await apiClient.post('/api/reports', {
    water_point_id: Number(waterPointId),
    description: description.trim(),
  });
  return res.data;
}

export async function confirmReport(reportId) {
  const res = await apiClient.post(`/api/reports/${reportId}/confirm`);
  return res.data;
}

// ── Staff Authenticated Actions ─────────────────────────────────────────────
export async function staffLogin(accessKey, identifier = null) {
  const payload = {
    access_key: accessKey.trim(),
  };
  if (identifier && identifier.trim()) {
    payload.identifier = identifier.trim().toLowerCase();
  }
  const res = await apiClient.post('/api/staff/login', payload);
  if (res.data?.csrf_token) {
    setCsrfToken(res.data.csrf_token);
  }
  return res.data;
}

export async function fetchStaffSession() {
  const res = await apiClient.get('/api/staff/session');
  if (res.data?.csrf_token) {
    setCsrfToken(res.data.csrf_token);
  }
  return res.data;
}

export async function staffLogout(client = apiClient) {
  const res = await client.post('/api/staff/logout');
  setCsrfToken(null);
  return res.data;
}

export async function fetchStaffReports({ status, assigned, waterPointId } = {}) {
  const baseParams = {};
  if (waterPointId) baseParams.water_point_id = waterPointId;
  if (assigned) baseParams.assigned = assigned;

  if (status) {
    return fetchAllPages(async ({ skip, limit }) => {
      const res = await apiClient.get('/api/staff/reports', {
        params: { ...baseParams, status, skip, limit },
      });
      return res.data;
    });
  }

  const [unresolved, resolved] = await Promise.all([
    fetchAllPages(async ({ skip, limit }) => {
      const res = await apiClient.get('/api/staff/reports', {
        params: { ...baseParams, status: 'reported_unavailable', skip, limit },
      });
      return res.data;
    }),
    apiClient
      .get('/api/staff/reports', {
        params: { ...baseParams, status: 'staff_confirmed_resolved', limit: 100 },
      })
      .then((res) => res.data),
  ]);

  return [...unresolved, ...resolved];
}

export async function claimReport(reportId) {
  const res = await apiClient.post(`/api/reports/${reportId}/claim`);
  return res.data;
}

export async function unclaimReport(reportId) {
  const res = await apiClient.post(`/api/reports/${reportId}/unclaim`);
  return res.data;
}

export async function getReportEvents(reportId) {
  const res = await apiClient.get(`/api/reports/${reportId}/events`);
  return res.data;
}

export async function moderateReport(reportId, { public_note, is_description_redacted }) {
  const res = await apiClient.patch(`/api/reports/${reportId}/moderation`, {
    public_note,
    is_description_redacted,
  });
  return res.data;
}

export async function resolveReport(reportId, resolutionNotes) {
  const payload = {
    resolution_notes: resolutionNotes?.trim() || null,
  };
  const res = await apiClient.post(`/api/reports/${reportId}/resolve`, payload);
  return res.data;
}

export async function fetchStaffAccounts() {
  const res = await apiClient.get('/api/staff/accounts');
  return res.data;
}

export async function createStaffAccount(accountData) {
  const res = await apiClient.post('/api/staff/accounts', accountData);
  return res.data;
}

export async function toggleStaffAccountActive(id) {
  const res = await apiClient.patch(`/api/staff/accounts/${id}/toggle-active`);
  return res.data;
}

export default apiClient;
