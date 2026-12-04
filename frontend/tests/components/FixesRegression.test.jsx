import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AppContext } from '../../src/context/context';
import { ReportPage } from '../../src/pages/ReportPage';
import { StaffDashboard } from '../../src/pages/StaffDashboard';
import { Navbar } from '../../src/components/Navbar';
import * as apiModule from '../../src/lib/api';

function buildContextValue(overrides = {}) {
  return {
    waterPoints: [
      {
        id: 8,
        name: 'Block 1 - Floor 1 Water Point',
        location: 'Block 1, Floor 1',
        building: 'Block 1',
        type: 'dispenser',
        is_active: true,
        current_status: 'reported_unavailable',
      },
    ],
    activeWaterPoints: [
      {
        id: 8,
        name: 'Block 1 - Floor 1 Water Point',
        location: 'Block 1, Floor 1',
        building: 'Block 1',
        type: 'dispenser',
        is_active: true,
        current_status: 'reported_unavailable',
      },
    ],
    campusLocations: [],
    reports: [
      {
        id: 6,
        water_point_id: 8,
        description: 'Water not dispensing from station.',
        status: 'reported_unavailable',
        reported_at: new Date().toISOString(),
        public_note: 'Existing note',
        is_description_redacted: false,
        confirmation_count: 0,
      },
    ],
    confirmedReportIds: new Set(),
    activeReportsMap: new Map(),
    resolvedReportsMap: new Map(),
    photoUploadsEnabled: true,
    stats: { total: 1, reportedUnavailable: 1, staffConfirmedResolved: 0, noRecentReport: 0 },
    loading: false,
    isRefreshing: false,
    error: null,
    lastUpdated: new Date().toISOString(),
    toast: null,
    showToast: vi.fn(),
    hideToast: vi.fn(),
    refreshData: vi.fn().mockResolvedValue({ ok: true }),
    addReport: vi.fn().mockResolvedValue({ success: true }),
    confirmReportAction: vi.fn(),
    claimReportAction: vi.fn(),
    unclaimReportAction: vi.fn(),
    resolveReportAction: vi.fn(),
    createCampusLocationAction: vi.fn(),
    updateCampusLocationAction: vi.fn(),
    createWaterPointAction: vi.fn(),
    updateWaterPointAction: vi.fn(),
    staffSession: {
      authenticated: true,
      staff: { id: 1, identifier: 'priya', display_name: 'Priya', role: 'admin' },
    },
    staffAuthLoading: false,
    loginStaff: vi.fn(),
    logoutStaff: vi.fn(),
    ...overrides,
  };
}

describe('Regression tests for Fixes 1, 2, and 7', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('Fix 1: hides photo upload UI when photoUploadsEnabled=false and still submits text-only report', async () => {
    const addReport = vi.fn().mockResolvedValue({ success: true });
    const ctx = buildContextValue({ photoUploadsEnabled: false, addReport });

    render(
      <MemoryRouter>
        <AppContext.Provider value={ctx}>
          <ReportPage />
        </AppContext.Provider>
      </MemoryRouter>
    );

    expect(screen.queryByLabelText(/attach photo/i)).toBeNull();
    expect(screen.queryByText(/upload a jpeg, png, or webp image/i)).toBeNull();

    const textarea = screen.getByLabelText(/description/i);
    fireEvent.change(textarea, { target: { value: 'Water not dispensing' } });

    fireEvent.click(screen.getByRole('button', { name: /submit issue report/i }));

    await waitFor(() => {
      expect(addReport).toHaveBeenCalledWith('8', 'Water not dispensing', null);
    });
  });

  it('Fix 1: displays photo upload UI when photoUploadsEnabled=true', () => {
    const ctx = buildContextValue({ photoUploadsEnabled: true });

    render(
      <MemoryRouter>
        <AppContext.Provider value={ctx}>
          <ReportPage />
        </AppContext.Provider>
      </MemoryRouter>
    );

    expect(screen.getByLabelText(/attach photo/i)).toBeTruthy();
    expect(screen.getByText(/upload a jpeg, png, or webp image/i)).toBeTruthy();
  });

  it('Fix 2: keeps moderation dialog open and preserves unsaved notes when saving fails (401/403/network)', async () => {
    const showToast = vi.fn();
    const ctx = buildContextValue({ showToast });

    const moderateSpy = vi
      .spyOn(apiModule, 'moderateReport')
      .mockRejectedValueOnce({ response: { status: 403, data: { detail: 'CSRF verification failed' } } })
      .mockRejectedValueOnce({ response: { status: 401 } })
      .mockRejectedValueOnce(new Error('Network Error'))
      .mockResolvedValueOnce({ id: 6, public_note: 'Technician en route', is_description_redacted: true });

    render(
      <MemoryRouter>
        <AppContext.Provider value={ctx}>
          <StaffDashboard />
        </AppContext.Provider>
      </MemoryRouter>
    );

    // Open moderation dialog
    fireEvent.click(screen.getByRole('button', { name: /edit public advisory/i }));

    const noteArea = screen.getByPlaceholderText(/plumber dispatched/i);
    const redactCheckbox = screen.getByLabelText(/redact student description/i);

    fireEvent.change(noteArea, { target: { value: 'Technician en route' } });
    fireEvent.click(redactCheckbox);

    // 1) 403 CSRF error -> modal remains open, unsaved state preserved, error displayed
    fireEvent.click(screen.getByRole('button', { name: /save advisory/i }));
    await waitFor(() => {
      expect(screen.getByRole('alert').textContent).toContain('CSRF verification failed');
    });
    expect(screen.getByPlaceholderText(/plumber dispatched/i).value).toBe('Technician en route');
    expect(screen.getByLabelText(/redact student description/i).checked).toBe(true);

    // 2) 401 expired session -> modal remains open with notes preserved
    fireEvent.click(screen.getByRole('button', { name: /save advisory/i }));
    await waitFor(() => {
      expect(screen.getByRole('alert').textContent).toContain('session has expired');
    });
    expect(screen.getByPlaceholderText(/plumber dispatched/i).value).toBe('Technician en route');

    // 3) Network failure -> modal remains open with notes preserved
    fireEvent.click(screen.getByRole('button', { name: /save advisory/i }));
    await waitFor(() => {
      expect(screen.getByRole('alert').textContent).toContain('Unable to reach the backend server');
    });
    expect(screen.getByPlaceholderText(/plumber dispatched/i).value).toBe('Technician en route');

    // 4) Retry succeeds -> modal closes and success toast fires
    fireEvent.click(screen.getByRole('button', { name: /save advisory/i }));
    await waitFor(() => {
      expect(screen.queryByPlaceholderText(/plumber dispatched/i)).toBeNull();
    });
    expect(moderateSpy).toHaveBeenCalledTimes(4);
    expect(showToast).toHaveBeenLastCalledWith('Public advisory updated.', 'success');
  });

  it('Fix 7: renders Report Issue in desktop navbar without duplicating mobile links when closed', () => {
    const ctx = buildContextValue({ staffSession: null });

    render(
      <MemoryRouter initialEntries={['/']}>
        <AppContext.Provider value={ctx}>
          <Navbar />
        </AppContext.Provider>
      </MemoryRouter>
    );

    const desktopNav = screen.getByRole('navigation', { name: /main navigation/i });
    const links = Array.from(desktopNav.querySelectorAll('a'));
    expect(links.map((a) => a.textContent.trim())).toEqual([
      'Dashboard',
      'Report Issue',
      'Staff Login',
    ]);
    expect(links[1].getAttribute('href')).toBe('/report');

    // Mobile drawer toggles cleanly and exposes mobile Report Issue link
    fireEvent.click(screen.getByRole('button', { name: /open menu/i }));
    expect(screen.getAllByRole('link', { name: /report issue/i })).toHaveLength(2);
  });
});
