import type { Options, Scenario } from 'k6/options';

export type TestType = 'load' | 'stress' | 'spike' | 'soak' | 'scalability';

// The `name` tag of each request (paths from openapi.json): one row per endpoint in the report,
// whatever the loan id, and the key of the endpoint's threshold below.
export const ENDPOINTS = {
  signIn: 'POST /api/auth/login',
  search: 'GET /api/books',
  borrow: 'POST /api/loans',
  renew: 'POST /api/loans/{id}/renew',
  return: 'POST /api/loans/{id}/return',
} as const;

// Everything tunable comes from environment variables, so the same script serves every test type.
// The defaults keep a bare run within the load agreed for REQ-001 in CI: 6 iterations per second
// (7 requests each, about 42 requests per second) for 2 minutes, at most 50 VUs because only 50
// load-test members exist (one VU per member), and REQ-001's budgets. The run commands pass every
// value anyway.
const num = (name: string, fallback: number): number => Number(__ENV[name] ?? fallback);
const text = (name: string, fallback: string): string => __ENV[name] ?? fallback;

export function buildOptions(): Options {
  const type = text('TEST_TYPE', 'load') as TestType;
  const preAllocatedVUs = num('PRE_VUS', 50);
  const maxVUs = num('MAX_VUS', 50);
  let scenario: Scenario;

  if (type === 'spike') {
    // One run: baseline, a near-instant surge, then recovery. Cut it into phases when parsing.
    const base = num('BASE_RATE', 5);
    const peak = num('PEAK_RATE', 60);
    scenario = {
      executor: 'ramping-arrival-rate',
      startRate: base,
      timeUnit: '1s',
      preAllocatedVUs,
      maxVUs,
      stages: [
        { target: base, duration: text('BASELINE', '30s') },
        { target: peak, duration: text('SURGE_RAMP', '5s') },
        { target: peak, duration: text('SURGE_HOLD', '30s') },
        { target: base, duration: text('SURGE_RAMP', '5s') },
        { target: base, duration: text('RECOVERY', '60s') },
      ],
    };
  } else if (text('MODEL', 'open') === 'closed') {
    // A fixed number of concurrent users: each VU loops, so latency slows the offered load down.
    scenario = { executor: 'constant-vus', vus: num('VUS', 20), duration: text('DURATION', '5m') };
  } else {
    // load, soak, and one step of a stress or scalability ladder: a constant arrival rate.
    // Run one step per RATE; the ladder is orchestrated outside the script.
    // With RAMP (a load or soak run), the rate first climbs from 0 over RAMP, then holds for DURATION.
    const rate = num('RATE', 6);
    const duration = text('DURATION', '2m');
    const ramp = text('RAMP', '0s');
    scenario =
      parseFloat(ramp) > 0
        ? {
            executor: 'ramping-arrival-rate',
            startRate: 0,
            timeUnit: '1s',
            preAllocatedVUs,
            maxVUs,
            stages: [
              { target: rate, duration: ramp },
              { target: rate, duration },
            ],
          }
        : { executor: 'constant-arrival-rate', rate, timeUnit: '1s', duration, preAllocatedVUs, maxVUs };
  }

  const searchP95 = num('SLO_SEARCH_P95_MS', 300);
  const loansP95 = num('SLO_LOANS_P95_MS', 500);
  const errorRate = num('SLO_ERROR_RATE', 0);
  return {
    scenarios: { api: scenario },
    thresholds: {
      // SLOs, from REQ-001 (Non-functional): catalog search under 300 ms at the 95th percentile;
      // borrowing, renewing and returning under 500 ms each, under the same load; no errors.
      [`http_req_duration{name:${ENDPOINTS.search}}`]: [`p(95)<${searchP95}`],
      [`http_req_duration{name:${ENDPOINTS.borrow}}`]: [`p(95)<${loansP95}`],
      [`http_req_duration{name:${ENDPOINTS.renew}}`]: [`p(95)<${loansP95}`],
      [`http_req_duration{name:${ENDPOINTS.return}}`]: [`p(95)<${loansP95}`],
      // "<=", so that an error rate of 0 means no failed request at all.
      http_req_failed: [{ threshold: `rate<=${errorRate}`, abortOnFail: false }],
      checks: [`rate>=${1 - errorRate}`],
    },
    // p(99) is not in k6's default trend stats; the report needs it.
    summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)', 'p(99)'],
  };
}
