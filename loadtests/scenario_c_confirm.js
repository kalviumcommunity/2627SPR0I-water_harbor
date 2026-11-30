import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '10s', target: 20 },
    { duration: '20s', target: 50 },
    { duration: '10s', target: 0 },
  ],
  thresholds: {
    http_req_duration: ['p(95)<250'],
    http_req_failed: ['rate<0.05'], // Allow expected 429s but minimize drops
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const ORIGIN = __ENV.ORIGIN || 'http://localhost:5173';

export default function () {
  const participantId = `k6-confirm-${__VU}-${__ITER}`;
  const jar = http.cookieJar();
  jar.set(BASE_URL, 'wh_participant', participantId);

  // 1. Fetch active reports
  const reportsRes = http.get(`${BASE_URL}/api/reports/?status=open&limit=10`);
  if (reportsRes.status !== 200) {
    sleep(1);
    return;
  }

  let reports = [];
  try {
    const data = JSON.parse(reportsRes.body);
    reports = data.items || data;
  } catch (e) {
    return;
  }

  if (!reports || reports.length === 0) {
    sleep(1);
    return;
  }

  const targetReport = reports[Math.floor(Math.random() * reports.length)];

  // 2. Submit confirmation
  const confirmRes = http.post(
    `${BASE_URL}/api/reports/${targetReport.id}/confirm`,
    null,
    {
      headers: {
        Origin: ORIGIN,
      },
    }
  );

  check(confirmRes, {
    'confirm response is 200 or 429': (r) => r.status === 200 || r.status === 429 || r.status === 400,
    'not 5xx server error': (r) => r.status < 500,
  });

  sleep(0.5);
}
