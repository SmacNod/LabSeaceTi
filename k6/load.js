import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    cierre: {
      executor: 'ramping-arrival-rate',
      startRate: 20,
      timeUnit: '1s',
      preAllocatedVUs: 50,
      maxVUs: 500,
      stages: [
        { target: 20, duration: '60s' },
        { target: 100, duration: '60s' },
        { target: 200, duration: '60s' },
        { target: 300, duration: '60s' },
        { target: 400, duration: '60s' },
        { target: 400, duration: '60s' }
      ]
    }
  },
  thresholds: {
    http_req_failed: ['rate<0.20']
  }
};

const base = __ENV.BASE_URL || 'http://host.docker.internal:8001';

export default function () {
  const payload = JSON.stringify({
    proveedor_id: `postor-${__VU}`,
    pdf_kb: 512
  });

  const response = http.post(
    `${base}/ofertas`,
    payload,
    {
      headers: {
        'Content-Type': 'application/json'
      }
    }
  );

  check(response, {
    'respuesta HTTP aceptable': (r) =>
      r.status >= 200 && r.status < 500
  });
}
