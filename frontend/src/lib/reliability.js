export const STAFF_REFRESH_INTERVAL_MS = 30000;

/**
 * Formats API/network errors into clear user-facing messages without
 * claiming success or masking backend unavailability.
 */
export function formatBackendError(err, action = 'load') {
  if (action === 'logout') {
    const detail = err?.response?.data?.detail;
    if (!err?.response) {
      return 'Unable to reach the backend server. Logout failed and your staff session is still active.';
    }
    if (typeof detail === 'string' && detail.trim()) {
      return `Logout failed: ${detail}`;
    }
    return 'Failed to sign out on the server. Your staff session is still active.';
  }

  if (err?.response?.status === 401) {
    return 'Staff authorization failed. Check your staff key.';
  }

  const detail = err?.response?.data?.detail;
  if (typeof detail === 'string' && detail.trim()) {
    return detail;
  }

  if (!err?.response) {
    if (action === 'submit') {
      return 'Unable to reach the backend server. Your report was not saved.';
    }
    if (action === 'resolve') {
      return 'Unable to reach the backend server. Resolution was not saved.';
    }
    return 'Unable to reach the backend server. Live data could not be loaded.';
  }

  if (action === 'submit') {
    return 'Failed to submit report. Please try again.';
  }
  if (action === 'resolve') {
    return 'Failed to resolve report. Please try again.';
  }
  return 'Failed to load data from the backend server.';
}

/**
 * Ensures at most one refresh request runs at a time by sharing the
 * active promise stored in `inFlightRef`.
 */
export function executeSingleFlight(inFlightRef, fn) {
  if (inFlightRef.current) {
    return inFlightRef.current;
  }

  const promise = Promise.resolve()
    .then(fn)
    .finally(() => {
      if (inFlightRef.current === promise) {
        inFlightRef.current = null;
      }
    });

  inFlightRef.current = promise;
  return promise;
}

/**
 * Keyed single-flight coordinator: deduplicates concurrent requests only when
 * `key` matches and `force` is false. Allows an authenticated refresh to
 * supersede an in-flight unauthenticated refresh.
 */
export function executeKeyedSingleFlight(inFlightRef, { key, force = false }, fn) {
  const current = inFlightRef.current;
  if (current && !force && current.key === key) {
    return current.promise;
  }

  let entry;
  const promise = Promise.resolve()
    .then(fn)
    .finally(() => {
      if (inFlightRef.current === entry) {
        inFlightRef.current = null;
      }
    });

  entry = { key, promise };
  inFlightRef.current = entry;
  return promise;
}

/**
 * Fetches water points and either privileged staff reports (when authenticated)
 * or public reports. Never falls back to public reports when an authenticated
 * staff request fails.
 */
export async function fetchDashboardData({
  isAuthenticated,
  fetchWaterPoints,
  fetchReports,
  fetchStaffReports,
}) {
  const reportsPromise = isAuthenticated ? fetchStaffReports() : fetchReports();
  const [waterPoints, reports] = await Promise.all([
    fetchWaterPoints(),
    reportsPromise,
  ]);
  return { waterPoints, reports };
}

/**
 * Executes server-side logout and runs `onSuccess` only after the backend
 * confirms logout succeeded. On failure, retains session state and invokes `onError`.
 */
export async function performStaffLogout({ apiStaffLogout, onSuccess, onError }) {
  try {
    const result = await apiStaffLogout();
    await onSuccess(result);
    return { ok: true, result };
  } catch (err) {
    onError?.(err);
    throw err;
  }
}

/**
 * Granular optimistic rollback (BL-4.7a):
 * Reverts ONLY the affected report item within the reports array upon resolution failure,
 * preserving any concurrent modifications or additions to other reports.
 */
export function revertReportOptimisticUpdate(reports, targetReportId, originalReport) {
  if (!Array.isArray(reports)) return [];
  if (!originalReport) {
    return reports.filter((r) => r.id !== targetReportId);
  }
  return reports.map((r) => (r.id === targetReportId ? originalReport : r));
}

/**
 * Request sequence guard (BL-3.3a): tracks monotonically increasing request generations
 * to ignore out-of-order/stale async responses.
 */
export function createRequestSequenceGuard() {
  let latestSequence = 0;
  return {
    nextSequence() {
      latestSequence += 1;
      const current = latestSequence;
      return {
        sequence: current,
        isLatest() {
          return current === latestSequence;
        },
      };
    },
    getLatestSequence() {
      return latestSequence;
    },
    reset() {
      latestSequence = 0;
    },
  };
}

/**
 * Starts interval polling with visibility awareness (BL-3.3a):
 * - Pauses polling when the document is hidden (`document.hidden === true`).
 * - Immediately refetches when visibility returns (`visibilitychange`) or window receives `focus`.
 * - Clears timers and detaches event listeners on unmount.
 */
export function startDashboardPolling(
  onTick,
  intervalMs = STAFF_REFRESH_INTERVAL_MS,
  timers = globalThis,
  doc = typeof document !== 'undefined' ? document : null,
  win = typeof window !== 'undefined' ? window : null
) {
  let active = true;
  const intervalId = timers.setInterval(() => {
    if (!active) {
      return;
    }
    if (doc && doc.hidden) {
      return;
    }
    void onTick();
  }, intervalMs);

  const handleVisibilityChange = () => {
    if (!active) return;
    if (doc && !doc.hidden) {
      void onTick();
    }
  };

  const handleFocus = () => {
    if (!active) return;
    void onTick();
  };

  if (doc && typeof doc.addEventListener === 'function') {
    doc.addEventListener('visibilitychange', handleVisibilityChange);
  }
  if (win && typeof win.addEventListener === 'function') {
    win.addEventListener('focus', handleFocus);
  }

  return () => {
    active = false;
    timers.clearInterval(intervalId);
    if (doc && typeof doc.removeEventListener === 'function') {
      doc.removeEventListener('visibilitychange', handleVisibilityChange);
    }
    if (win && typeof win.removeEventListener === 'function') {
      win.removeEventListener('focus', handleFocus);
    }
  };
}
