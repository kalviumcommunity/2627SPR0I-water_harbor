import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '30s', target: 30 },  // Ramp-up to 30 peak users
    { duration: '1m', target: 60 },   // Sustained campus peak at 60 users
    { duration: '30s', target: 0 },   // Ramp-down
  ],
  thresholds: {
    http_req_duration: ['p(95)<300'],
    http_req_failed: ['rate<0.05'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const ORIGIN = __ENV.ORIGIN || 'http://localhost:5173';

export default function () {
  const roll = Math.random();

  if (roll < 0.70) {
    // 70% of traffic: Directory Browsing & Map Viewing
    const locRes = http.get(`${BASE_URL}/api/campus-locations/hierarchy`);
    check(locRes, { 'locations ok': (r) => r.status === 200 });

    const wpRes = http.get(`${BASE_URL}/api/water-points/`);
    check(wpRes, { 'water points ok': (r) => r.status === 200 });

    const etag = wpRes.headers['ETag'] || wpRes.headers['etag'];
    if (etag) {
      http.get(`${BASE_URL}/api/water-points/`, {
        headers: { 'If-None-Match': etag },
      });
    }
  } else if (roll < 0.85) {
    // 15% of traffic: Confirmation Clicks
    const reportsRes = http.get(`${BASE_URL}/api/reports/?status=open&limit=5`);
    if (reportsRes.status === 200) {
      try {
        const data = JSON.parse(reportsRes.body);
        const items = data.items || data;
        if (items.length > 0) {
          const rep = items[0];
          const confirmRes = http.post(
            `${BASE_URL}/api/reports/${rep.id}/confirm`,
            null,
            { headers: { Origin: ORIGIN } }
          );
          check(confirmRes, { 'confirm handled': (r) => r.status === 200 || r.status === 429 });
        }
      } catch (e) {}
    }
  } else if (roll < 0.95) {
    // 10% of traffic: Queue / Status Inspection
    const repRes = http.get(`${BASE_URL}/api/reports/?limit=20`);
    check(repRes, { 'reports query ok': (r) => r.status === 200 });
  } else {
    // 5% of traffic: Health Check / Metrics Scraping
    const healthRes = http.get(`${BASE_URL}/health`);
    check(healthRes, { 'health check ok': (r) => r.status === 200 });

    const metricsRes = http.get(`${BASE_URL}/metrics`);
    check(metricsRes, { 'metrics scrape ok': (r) => r.status === 200 });
  }

  sleep(Math.random() * 2 + 1);
}
