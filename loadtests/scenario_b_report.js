import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '10s', target: 10 },
    { duration: '20s', target: 20 },
    { duration: '10s', target: 0 },
  ],
  thresholds: {
    http_req_duration: ['p(95)<400'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const ORIGIN = __ENV.ORIGIN || 'http://localhost:5173';

// 1x1 transparent GIF binary
const dummyPhoto = [
  0x47, 0x49, 0x46, 0x38, 0x39, 0x61, 0x01, 0x00, 0x01, 0x00, 0x80, 0x00, 0x00,
  0xff, 0xff, 0xff, 0x00, 0x00, 0x00, 0x21, 0xf9, 0x04, 0x01, 0x00, 0x00, 0x00,
  0x00, 0x2c, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x01, 0x00, 0x00, 0x02, 0x02,
  0x44, 0x01, 0x00, 0x3b,
];

export default function () {
  const participantId = `k6-user-${__VU}-${Date.now()}`;
  const jar = http.cookieJar();
  jar.set(BASE_URL, 'wh_participant', participantId);

  // 1. Fetch water points to find an eligible ID
  const wpRes = http.get(`${BASE_URL}/api/water-points/`);
  if (wpRes.status !== 200) {
    sleep(1);
    return;
  }

  let waterPoints = [];
  try {
    waterPoints = JSON.parse(wpRes.body);
  } catch (e) {
    return;
  }

  if (waterPoints.length === 0) return;
  const targetWp = waterPoints[Math.floor(Math.random() * waterPoints.length)];

  // 2. Submit issue report
  const payload = {
    water_point_id: String(targetWp.id),
    description: `Load test report from VU ${__VU} iteration ${__ITER}`,
    photo: http.file(dummyPhoto, 'sample.gif', 'image/gif'),
  };

  const res = http.post(`${BASE_URL}/api/reports/`, payload, {
    headers: {
      Origin: ORIGIN,
    },
  });

  check(res, {
    'submission handled (201 or 429)': (r) => r.status === 201 || r.status === 429 || r.status === 409,
    'not 5xx internal server error': (r) => r.status < 500,
  });

  sleep(2);
}
