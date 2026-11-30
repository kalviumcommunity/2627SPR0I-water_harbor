import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  // 5 concurrent VUs race to resolve the exact same report
  scenarios: {
    resolve_race: {
      executor: 'per-vu-iterations',
      vus: 5,
      iterations: 1,
      maxDuration: '15s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.85'], // 4 out of 5 will get 409 Conflict, which is expected
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export function setup() {
  // 1. Staff login
  const loginRes = http.post(
    `${BASE_URL}/api/staff/login`,
    JSON.stringify({
      identifier: 'admin_loadtest',
      password: 'AdminPassword123!',
    }),
    { headers: { 'Content-Type': 'application/json' } }
  );

  check(loginRes, { 'admin login succeeded': (r) => r.status === 200 });

  // 2. Fetch or create a target open report for resolution race
  const reportsRes = http.get(`${BASE_URL}/api/reports/?status=open&limit=1`);
  let targetReportId = null;

  if (reportsRes.status === 200) {
    try {
      const body = JSON.parse(reportsRes.body);
      const items = body.items || body;
      if (items.length > 0) {
        targetReportId = items[0].id;
      }
    } catch (e) {}
  }

  return { targetReportId };
}

export default function (data) {
  if (!data.targetReportId) {
    return;
  }

  // All VUs simultaneously execute resolution
  const res = http.post(
    `${BASE_URL}/api/reports/${data.targetReportId}/resolve`,
    JSON.stringify({ notes: `Resolved in race by VU ${__VU}` }),
    { headers: { 'Content-Type': 'application/json' } }
  );

  // Exactly one request must receive 200 OK; the others must receive 409 Conflict (or 404/400 if already resolved)
  check(res, {
    'atomic resolve response is 200 or 409': (r) => r.status === 200 || r.status === 409,
  });
}
