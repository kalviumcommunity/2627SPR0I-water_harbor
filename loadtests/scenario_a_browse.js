import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '15s', target: 20 },  // Ramp-up to 20 users
    { duration: '30s', target: 50 },  // Steady state at 50 users
    { duration: '15s', target: 0 },   // Ramp-down
  ],
  thresholds: {
    http_req_duration: ['p(95)<150'], // 95% of requests should complete under 150ms
    http_req_failed: ['rate<0.01'],   // Less than 1% errors
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export default function () {
  // 1. Fetch campus location hierarchy
  const locRes = http.get(`${BASE_URL}/api/campus-locations/hierarchy`);
  check(locRes, {
    'hierarchy status is 200': (r) => r.status === 200,
    'hierarchy has locations': (r) => {
      try {
        const body = JSON.parse(r.body);
        return Array.isArray(body) && body.length > 0;
      } catch (e) {
        return false;
      }
    },
  });

  // 2. Initial fetch of water points (capture ETag)
  const wpRes = http.get(`${BASE_URL}/api/water-points/`);
  check(wpRes, {
    'water points status is 200': (r) => r.status === 200,
    'etag header present': (r) => !!r.headers['ETag'] || !!r.headers['etag'],
  });

  const etag = wpRes.headers['ETag'] || wpRes.headers['etag'];

  // 3. Conditional fetch with If-None-Match (expect 304 Not Modified)
  if (etag) {
    const cachedRes = http.get(`${BASE_URL}/api/water-points/`, {
      headers: {
        'If-None-Match': etag,
      },
    });
    check(cachedRes, {
      'cached water points status is 304': (r) => r.status === 304,
    });
  }

  sleep(1);
}
