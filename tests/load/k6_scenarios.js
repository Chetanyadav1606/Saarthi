import http from 'k6/http';
import { check, sleep, group } from 'k6';

// k6 Load Test Configuration (H-03 / P6.3)
export const options = {
  stages: [
    { duration: '5s', target: 5 },   // Ramp up to 5 virtual users
    { duration: '15s', target: 10 }, // Hold 10 virtual users
    { duration: '5s', target: 0 },   // Ramp down
  ],
  thresholds: {
    // SLA Budgets:
    'http_req_duration{name:dashboard}': ['p(95)<200'],  // Dashboard p95 < 200ms
    'http_req_duration{name:lists}': ['p(95)<250'],      // Lists p95 < 250ms
    'http_req_duration{name:extraction}': ['p(95)<500'], // 202 Extraction trigger < 500ms
    'http_req_duration{name:chat}': ['p(95)<50'],        // Chat cached queries < 50ms
    http_req_failed: ['rate<0.01'],                      // Less than 1% errors
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000/api/v1';

export function setup() {
  // Login as admin and student to obtain Bearer tokens
  const adminLogin = http.post(
    `${BASE_URL}/auth/login`,
    JSON.stringify({ email: 'admin@saarthi.dev', password: 'Admin@123' }),
    { headers: { 'Content-Type': 'application/json' } }
  );

  const studentLogin = http.post(
    `${BASE_URL}/auth/login`,
    JSON.stringify({ email: 'student@saarthi.dev', password: 'Student@123' }),
    { headers: { 'Content-Type': 'application/json' } }
  );

  return {
    adminToken: adminLogin.json('access_token'),
    studentToken: studentLogin.json('access_token'),
  };
}

export default function (data) {
  const adminHeaders = {
    Authorization: `Bearer ${data.adminToken}`,
    'Content-Type': 'application/json',
  };

  const studentHeaders = {
    Authorization: `Bearer ${data.studentToken}`,
    'Content-Type': 'application/json',
  };

  // 1. Dashboard Scenario
  group('Dashboard Scenario', () => {
    const res = http.get(`${BASE_URL}/admin/dashboard`, {
      headers: adminHeaders,
      tags: { name: 'dashboard' },
    });
    check(res, { 'dashboard status is 200': (r) => r.status === 200 });
  });

  // 2. Lists Scenario
  group('Lists Scenario', () => {
    const res = http.get(`${BASE_URL}/admin/applications?limit=50`, {
      headers: adminHeaders,
      tags: { name: 'lists' },
    });
    check(res, { 'applications status is 200': (r) => r.status === 200 });
  });

  // 3. Chat Scenario (Cached FAQ queries)
  group('Chat Scenario', () => {
    const payload = JSON.stringify({ message: 'What is the fee structure?' });
    const res = http.post(`${BASE_URL}/chat`, payload, {
      headers: studentHeaders,
      tags: { name: 'chat' },
    });
    check(res, { 'chat status is 200': (r) => r.status === 200 });
  });

  sleep(0.5);
}
