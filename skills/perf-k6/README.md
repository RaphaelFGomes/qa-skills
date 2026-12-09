# perf-k6

Plan, write, run and report API load tests with [k6](https://k6.io/), then get one HTML report
with a plain-language diagnosis.

```
/qa:perf-k6 stress test the checkout API on STAGING up to 320 requests per second, p95 under 800 ms
/qa:perf-k6 spike test the library loans search on DEV
```

(Installed by copying the folder instead of using the plugin? The command is `/perf-k6`.)

Prefer Locust? See [`perf-locust`](../perf-locust). Testing how a page loads in a browser? See
[`perf-ui`](../perf-ui).

## What it does

1. **Settles the test.** Type, target environment, endpoints, load profile and SLOs come from your
   message, then `.qa-skills.yml`, then the repo (an existing k6 script, an OpenAPI file), then a
   question.
2. **Writes or extends the k6 script** only after you confirm the plan: TypeScript by default,
   scenarios per test type, SLOs as k6 thresholds, checks, tags so each endpoint is one row in the
   report. With a script already in place it reuses its helpers.
3. **Echoes the plan back and asks again before it runs**: the target, rate or VUs, ramp, duration,
   endpoints, thresholds and the exact commands. A confirmed plan is not a confirmed run.
4. **Runs k6** step by step and parses its summary and JSON output.
5. **Shows the diagnosis first**, then writes `<paths.reports>/perf-k6-<date>.html` after you
   confirm.

## Test types

| Type | Answers | Runs as |
|---|---|---|
| `load` | Does it hold up under the expected load? | One steady run |
| `stress` | Where does it break? | Steps of doubling rate; stops at the first step that breaks an SLO |
| `scalability` | Does throughput grow in proportion to the offered rate? | Equal steps, every step runs; reports scaling efficiency |
| `spike` | Does it absorb a sudden surge and recover? | One run: baseline, surge, recovery |
| `soak` | Does it degrade over time? | One long run; reports latency drift and error creep |

By default the load is an **arrival rate** (`constant-arrival-rate`, `ramping-arrival-rate`): k6
starts iterations at a fixed pace whatever the latency, so a slow API cannot hide by slowing the
test down. A fixed number of concurrent users (`constant-vus`) is available when that is the question.

## The report

One self-contained HTML file: no network, opens from an email attachment.

- A verdict and a headline in plain words, and the findings behind it.
- Budget cards for p95, p99, error rate and throughput against your SLOs.
- Charts per stage and over time, per-endpoint latency, with **Download PNG** and **Download SVG**.
- The failures: every kind of error, where it happened and how often, whenever there were any,
  plus failed checks and failed thresholds.
- Dropped iterations, when k6 could not keep up with the target rate, and the caveats: what a
  client-side load test cannot tell you.

## Safety

- It never runs anything without a separate, explicit "run" confirmation.
- It never loads an environment with `allow_load_tests: false`, or one that looks like production,
  unless you named it in the conversation and confirmed after being warned.
- Shared environments get a plain warning before stress, spike, soak and scalability tests.
- It never writes, prints or asks for a credential. Tokens come from environment variables and are
  never put on the command line.
- Mutating endpoints (POST, PUT, DELETE) are listed and confirmed one by one.
- It never uses experimental k6 modules (`k6/experimental/*`) or feature flags.
- Nothing is invented: no endpoint, body, host or number that was not read from your repo, your
  message or k6's output.

## Configuration (optional)

Pin values in `.qa-skills.yml` to skip discovery. See the
[configuration reference](../../docs/configuration.md). The skill reads the `load` block only when
`load.tool` is `k6` or unset.

```yaml
paths:
  reports: docs/qa/reports
environments:
  - name: STAGING
    api_url: https://api.staging.example.com
    allow_load_tests: true
  - name: PRODUCTION
    api_url: https://api.example.com
    allow_load_tests: false
default_environment: STAGING
load:
  tool: k6
  scripts_dir: tests/load/k6
  run_command: k6 run tests/load/k6/api-load.ts
  thresholds: { p95_ms: 800, p99_ms: 1500, error_rate_pct: 1 }
```

## Requirements

- k6 installed. The skill is written for k6 2.4 and knows what changed since 1.x; it adapts to the
  version it finds and never installs anything for you. TypeScript scripts run directly from
  k6 0.57.
- Optional, to type-check the script: `@types/k6` and `typescript` in the repo.
- Python 3.9+ for the bundled parser and report script. Without it, the skill falls back to a
  manual summary and says so ([references/manual-fallback.md](references/manual-fallback.md)).
- A reachable target and, if it needs authentication, the credential in an environment variable.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Every request fails with status 0 and error codes such as 1212 or 1050 | A proxy or sandbox may block the generator. See "Proxied or sandboxed environments" in [references/k6.md](references/k6.md). It is not an API bug. |
| The report lists dropped iterations | k6 could not start iterations at the target rate. Raise `PRE_VUS` and `MAX_VUS`, or the generator's machine is the limit. |
| k6 exits with code 99 | At least one threshold failed. That is a result, not a crash: read the report. |
| No per-endpoint table, error kinds or timeline | The run had no `--out json=` file. Re-run with it; the summary alone cannot give them. |
| `p99` is missing | The script did not set `summaryTrendStats` with `p(99)`. The skill's script does; the machine-readable summary has no p99 at all. |
