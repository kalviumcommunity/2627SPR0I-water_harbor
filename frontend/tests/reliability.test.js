import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { initialSeedWaterPoints, initialSeedReports } from '../src/data/seedData.js';
import {
  STAFF_REFRESH_INTERVAL_MS,
  formatBackendError,
  executeSingleFlight,
  executeKeyedSingleFlight,
  fetchDashboardData,
  performStaffLogout,
  startDashboardPolling,
  createRequestSequenceGuard,
  revertReportOptimisticUpdate,
} from '../src/lib/reliability.js';
import { setCsrfToken, getCsrfToken, staffLogout } from '../src/lib/api.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const srcDir = path.resolve(__dirname, '../src');

test('seedData contains no fictional water points or reports', () => {
  assert.deepEqual(initialSeedWaterPoints, []);
  assert.deepEqual(initialSeedReports, []);
});

test('AppContext does not import seedData or use localStorage fallback', () => {
  const appContextSource = fs.readFileSync(
    path.join(srcDir, 'context/AppContext.jsx'),
    'utf8'
  );
  assert.equal(appContextSource.includes('seedData'), false);
  assert.equal(appContextSource.includes('localStorage'), false);
  assert.equal(appContextSource.includes('isFallback'), false);
});

test('AppContext safely handles staff logout, session restoration, and 401 expiry', () => {
  const appContextSource = fs.readFileSync(
    path.join(srcDir, 'context/AppContext.jsx'),
    'utf8'
  );
  // Must not silently fall back to public fetchReports when fetchStaffReports fails
  assert.equal(appContextSource.includes('fetchStaffReports().catch'), false);
  // Must wait for initial session check before loading data
  assert.equal(appContextSource.includes('if (!staffAuthLoading)'), true);
  // Must handle 401 by clearing staff session and CSRF token
  assert.equal(appContextSource.includes('err?.response?.status === 401'), true);
  // Must use performStaffLogout instead of clearing session in finally
  assert.equal(appContextSource.includes('performStaffLogout'), true);
});

test('frontend files do not expose hardcoded demo credentials or keys', () => {
  const filesToCheck = [
    'pages/StaffDashboard.jsx',
    'components/Navbar.jsx',
    'components/RepairDialog.jsx',
    'components/staff/StaffLoginForm.jsx',
    'utils/constants.js',
    'lib/api.js',
  ];

  for (const relPath of filesToCheck) {
    const fullPath = path.join(srcDir, relPath);
    if (!fs.existsSync(fullPath)) continue;
    const content = fs.readFileSync(fullPath, 'utf8');

    assert.equal(
      content.includes('campus-staff-key-2026'),
      false,
      `${relPath} must not contain campus-staff-key-2026`
    );
    assert.equal(
      content.includes('qwerth'),
      false,
      `${relPath} must not contain qwerth`
    );
    assert.equal(
      content.includes('Password123!'),
      false,
      `${relPath} must not contain Password123!`
    );
    assert.equal(
      content.includes('X-Staff-Key'),
      false,
      `${relPath} must not use legacy X-Staff-Key`
    );
    assert.equal(
      content.includes("sessionStorage.getItem('staff_access_key')"),
      false,
      `${relPath} must not store access key in sessionStorage`
    );
  }
});

test('in-memory CSRF token getter and setter operate correctly', () => {
  assert.equal(getCsrfToken(), null);
  setCsrfToken('test-csrf-token-xyz');
  assert.equal(getCsrfToken(), 'test-csrf-token-xyz');
  setCsrfToken(null);
  assert.equal(getCsrfToken(), null);
});

test('staffLogout retains CSRF token when backend request fails and clears on success', async () => {
  setCsrfToken('active-csrf-token');

  const failingClient = {
    async post() {
      throw new Error('Network Error');
    },
  };

  await assert.rejects(() => staffLogout(failingClient), /Network Error/);
  assert.equal(getCsrfToken(), 'active-csrf-token');

  const succeedingClient = {
    async post(url) {
      assert.equal(url, '/api/staff/logout');
      return { data: { message: 'Signed out successfully.' } };
    },
  };

  const res = await staffLogout(succeedingClient);
  assert.equal(res.message, 'Signed out successfully.');
  assert.equal(getCsrfToken(), null);
});

test('performStaffLogout retains session on failure and clears only on confirmed logout', async () => {
  let session = { authenticated: true, staff: { display_name: 'Staff' } };
  let errorNotified = null;

  await assert.rejects(
    () =>
      performStaffLogout({
        apiStaffLogout: async () => {
          throw new Error('Server unreachable');
        },
        onSuccess: () => {
          session = null;
        },
        onError: (err) => {
          errorNotified = formatBackendError(err, 'logout');
        },
      }),
    /Server unreachable/
  );

  assert.notEqual(session, null);
  assert.match(errorNotified, /logout failed.*still active/i);

  const result = await performStaffLogout({
    apiStaffLogout: async () => ({ message: 'Signed out' }),
    onSuccess: () => {
      session = null;
    },
    onError: () => {
      assert.fail('onError should not be called on success');
    },
  });

  assert.equal(result.ok, true);
  assert.equal(session, null);
});

test('fetchDashboardData does not fall back to public reports when authenticated staff request fails', async () => {
  let publicReportsCalled = 0;

  await assert.rejects(
    () =>
      fetchDashboardData({
        isAuthenticated: true,
        fetchWaterPoints: async () => [{ id: 1, name: 'WP 1' }],
        fetchReports: async () => {
          publicReportsCalled += 1;
          return [];
        },
        fetchStaffReports: async () => {
          const err = new Error('Server Error');
          err.response = { status: 500, data: { detail: 'Database error' } };
          throw err;
        },
      }),
    /Server Error/
  );

  assert.equal(publicReportsCalled, 0);

  const staffResult = await fetchDashboardData({
    isAuthenticated: true,
    fetchWaterPoints: async () => [{ id: 1, name: 'WP 1' }],
    fetchReports: async () => {
      publicReportsCalled += 1;
      return [];
    },
    fetchStaffReports: async () => [{ id: 10, resolved_by: 'Staff Officer' }],
  });

  assert.equal(publicReportsCalled, 0);
  assert.equal(staffResult.reports[0].resolved_by, 'Staff Officer');
});

test('executeKeyedSingleFlight deduplicates same-key calls but allows authenticated refresh to supersede public', async () => {
  const inFlightRef = { current: null };
  let resolvePublic;
  let publicCalls = 0;
  let staffCalls = 0;

  const publicPromise1 = executeKeyedSingleFlight(
    inFlightRef,
    { key: 'public', force: false },
    () =>
      new Promise((resolve) => {
        publicCalls += 1;
        resolvePublic = resolve;
      })
  );

  const publicPromise2 = executeKeyedSingleFlight(
    inFlightRef,
    { key: 'public', force: false },
    () => {
      publicCalls += 1;
      return Promise.resolve('should-not-run');
    }
  );

  assert.equal(publicPromise1, publicPromise2);
  await Promise.resolve();
  assert.equal(publicCalls, 1);

  // An authenticated refresh must NOT be suppressed by an in-flight public refresh
  const staffPromise = executeKeyedSingleFlight(
    inFlightRef,
    { key: 'staff', force: false },
    async () => {
      staffCalls += 1;
      return 'staff-reports';
    }
  );

  assert.notEqual(staffPromise, publicPromise1);
  assert.equal(await staffPromise, 'staff-reports');
  assert.equal(staffCalls, 1);

  resolvePublic('stale-public');
  assert.equal(await publicPromise1, 'stale-public');
  assert.equal(inFlightRef.current, null);
});

test('formatBackendError reports clear offline errors without claiming success', () => {
  const networkError = new Error('Network Error');

  assert.match(formatBackendError(networkError, 'load'), /unable to reach the backend server/i);
  assert.match(formatBackendError(networkError, 'submit'), /your report was not saved/i);
  assert.match(formatBackendError(networkError, 'resolve'), /resolution was not saved/i);
  assert.match(formatBackendError(networkError, 'logout'), /logout failed.*still active/i);

  const authError = { response: { status: 401, data: {} } };
  assert.match(formatBackendError(authError, 'resolve'), /authorization failed/i);

  const apiDetailError = { response: { status: 503, data: { detail: 'Database unavailable' } } };
  assert.equal(formatBackendError(apiDetailError, 'load'), 'Database unavailable');
});

test('executeSingleFlight prevents overlapping requests and recovers after completion or failure', async () => {
  const inFlightRef = { current: null };
  let callCount = 0;
  let resolveFirst;

  const firstPromise = executeSingleFlight(
    inFlightRef,
    () =>
      new Promise((resolve) => {
        callCount += 1;
        resolveFirst = resolve;
      })
  );

  const overlappingPromise = executeSingleFlight(inFlightRef, () => {
    callCount += 1;
    return Promise.resolve('should-not-run');
  });

  assert.equal(overlappingPromise, firstPromise);

  await Promise.resolve();
  assert.equal(callCount, 1);

  resolveFirst('first-result');
  assert.equal(await firstPromise, 'first-result');
  assert.equal(inFlightRef.current, null);

  // Subsequent failed call clears in-flight state so a retry can run
  await assert.rejects(
    () =>
      executeSingleFlight(inFlightRef, () => {
        callCount += 1;
        return Promise.reject(new Error('backend down'));
      }),
    /backend down/
  );
  assert.equal(inFlightRef.current, null);

  const retryResult = await executeSingleFlight(inFlightRef, () => {
    callCount += 1;
    return Promise.resolve('recovered');
  });
  assert.equal(retryResult, 'recovered');
  assert.equal(callCount, 3);
});

test('startDashboardPolling polls at 30s and cleans up on unmount', () => {
  assert.equal(STAFF_REFRESH_INTERVAL_MS, 30000);

  let registeredFn = null;
  let registeredDelay = null;
  let clearedId = null;
  const fakeTimerId = 42;

  const fakeTimers = {
    setInterval(fn, delay) {
      registeredFn = fn;
      registeredDelay = delay;
      return fakeTimerId;
    },
    clearInterval(id) {
      clearedId = id;
    },
  };

  let ticks = 0;
  const stopPolling = startDashboardPolling(
    () => {
      ticks += 1;
    },
    STAFF_REFRESH_INTERVAL_MS,
    fakeTimers
  );

  assert.equal(registeredDelay, 30000);
  registeredFn();
  registeredFn();
  assert.equal(ticks, 2);

  // Simulate component unmount cleanup
  stopPolling();
  assert.equal(clearedId, fakeTimerId);

  // Late callback after unmount must not invoke refresh
  registeredFn();
  assert.equal(ticks, 2);
});

test('startDashboardPolling pauses when document.hidden is true and resumes on visible or focus', () => {
  let timerFn = null;
  const fakeTimers = {
    setInterval(fn) {
      timerFn = fn;
      return 101;
    },
    clearInterval() {},
  };

  const docListeners = {};
  const fakeDoc = {
    hidden: true,
    addEventListener(event, fn) {
      docListeners[event] = fn;
    },
    removeEventListener(event) {
      delete docListeners[event];
    },
  };

  const winListeners = {};
  const fakeWin = {
    addEventListener(event, fn) {
      winListeners[event] = fn;
    },
    removeEventListener(event) {
      delete winListeners[event];
    },
  };

  let ticks = 0;
  const stopPolling = startDashboardPolling(
    () => {
      ticks += 1;
    },
    30000,
    fakeTimers,
    fakeDoc,
    fakeWin
  );

  // 1. When hidden, timer tick does NOT increment ticks
  timerFn();
  assert.equal(ticks, 0, 'Polling must pause when document is hidden');

  // 2. When document becomes visible (visibilitychange), triggers refresh
  fakeDoc.hidden = false;
  docListeners['visibilitychange']();
  assert.equal(ticks, 1, 'Refetches on visibility change to visible');

  // 3. When window receives focus, triggers refresh
  winListeners['focus']();
  assert.equal(ticks, 2, 'Refetches on window focus');

  // 4. While visible, timer ticks work normally
  timerFn();
  assert.equal(ticks, 3);

  // 5. Unmount clears listeners
  stopPolling();
  assert.equal(Object.keys(docListeners).length, 0);
  assert.equal(Object.keys(winListeners).length, 0);
});

test('createRequestSequenceGuard ignores stale or out-of-order responses', () => {
  const guard = createRequestSequenceGuard();

  const ticket1 = guard.nextSequence();
  assert.equal(ticket1.sequence, 1);
  assert.equal(ticket1.isLatest(), true);

  const ticket2 = guard.nextSequence();
  assert.equal(ticket2.sequence, 2);
  assert.equal(ticket2.isLatest(), true);
  // ticket1 is now stale
  assert.equal(ticket1.isLatest(), false);

  const ticket3 = guard.nextSequence();
  assert.equal(ticket3.sequence, 3);
  assert.equal(ticket1.isLatest(), false);
  assert.equal(ticket2.isLatest(), false);
  assert.equal(ticket3.isLatest(), true);
});

test('revertReportOptimisticUpdate reverts only the targeted report without discarding concurrent updates', () => {
  const originalReport1 = {
    id: 1,
    water_point_id: 10,
    status: 'reported_unavailable',
    description: 'Broken faucet',
  };

  const initialReport2 = {
    id: 2,
    water_point_id: 20,
    status: 'reported_unavailable',
    assigned_staff_id: null,
  };

  // State right after optimistic update of report 1
  const optimisticList = [
    {
      ...originalReport1,
      status: 'staff_confirmed_resolved',
      resolved_by: 'Staff',
    },
    initialReport2,
  ];

  // While resolution is in-flight, report 2 was claimed by a colleague, and report 3 was filed:
  const liveListDuringInFlight = [
    optimisticList[0], // optimistic report 1
    { ...initialReport2, assigned_staff_id: 42 }, // report 2 claimed concurrently
    { id: 3, water_point_id: 30, status: 'reported_unavailable' }, // new report 3
  ];

  // Resolution of report 1 fails (e.g. network drop or 409 conflict)
  const rolledBackList = revertReportOptimisticUpdate(
    liveListDuringInFlight,
    1,
    originalReport1
  );

  assert.equal(rolledBackList.length, 3, 'All list items must be preserved');

  // Report 1 is reverted back to original reported_unavailable
  const reverted1 = rolledBackList.find((r) => r.id === 1);
  assert.equal(reverted1.status, 'reported_unavailable');
  assert.equal(reverted1.resolved_by, undefined);

  // Concurrently modified report 2 retained colleague assignment!
  const keptReport2 = rolledBackList.find((r) => r.id === 2);
  assert.equal(keptReport2.assigned_staff_id, 42, 'Concurrent updates to other reports must NOT be overwritten');

  // Concurrently filed report 3 is retained!
  const keptReport3 = rolledBackList.find((r) => r.id === 3);
  assert.equal(keptReport3.id, 3, 'Concurrent new reports must NOT be discarded');
});
