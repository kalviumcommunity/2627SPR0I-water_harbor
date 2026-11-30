import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '10s', target: 10 },
    { duration: '20s', target: 25 },
    { duration: '10s', target: 0 },
  ],
  thresholds: {
    http_req_duration: ['p(95)<200'],
    http_req_failed: ['rate<0.01'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export function setup() {
  // Login as technician to obtain session cookie
  const loginPayload = JSON.stringify({
    identifier: 'tech_alpha',
    password: 'TechPassword123!',
  });

  const res = http.post(`${BASE_URL}/api/staff/login`, loginPayload, {
    headers: { 'Content-Type': 'application/json' },
  });

  check(res, {
    'login successful': (r) => r.status === 200,
  });

  return { cookies: res.cookies };
}

export default function (data) {
  // 1. Poll staff queue with assigned=me
  const queueRes = http.get(`${BASE_URL}/api/staff/queue?assigned=me&limit=20`);
  check(queueRes, {
    'queue status is 200': (r) => r.status === 200,
    'queue returned valid items': (r) => {
      try {
        const body = JSON.parse(r.body);
        return Array.isArray(body) || Array.isArray(body.items);
      } catch (e) {
        return false;
      }
    },
  });

  // 2. Keyset cursor pagination query
  const cursorRes = http.get(`${BASE_URL}/api/reports/?limit=10`);
  check(cursorRes, {
    'cursor list status is 200': (r) => r.status === 200,
    'cursor pagination metadata present': (r) => {
      try {
        const body = JSON.parse(r.body);
        return 'next_cursor' in body || Array.isArray(body);
      } catch (e) {
        return false;
      }
    },
  });

  sleep(3);
}
