# perf-locust

Plan, write, run and report API load tests with [Locust](https://locust.io/), then get one HTML
report with a plain-language diagnosis.

```
/qa:perf-locust stress test the checkout API on STAGING, up to 400 users, p95 under 800 ms
/qa:perf-locust 30-minute soak of the library loans endpoints on DEV
```

(Installed by copying the folder instead of using the plugin? The command is `/perf-locust`.)

Prefer k6? See [`perf-k6`](../perf-k6). Testing how a page loads in a browser? See
[`perf-ui`](../perf-ui).

## What it does

1. **Settles the test.** Type, target environment, endpoints, load profile and SLOs come from your
   message, then `.qa-skills.yml`, then the repo (an existing locustfile, an OpenAPI file), then
   a question.
2. **Writes or extends the Locust script** only after you confirm the plan: tasks with stable
   request names, tags, a spike shape if needed, a `locust.conf`. With a locustfile already in
   place it prefers flags and tags over editing it.
3. **Echoes the plan back and asks again before it runs**: the target, users, ramp, duration,
   endpoints, SLOs and the exact commands. A confirmed plan is not a confirmed run.
4. **Runs headless**, step by step, and parses Locust's CSV files.
5. **Shows the diagnosis first**, then writes `<paths.reports>/perf-locust-<date>.html` after you
   confirm.

## Test types

| Type | Answers | Runs as |
|---|---|---|
| `load` | Does it hold up under the expected load? | One steady run |
| `stress` | Where does it break? | Steps of doubling users; stops at the first step that breaks an SLO |
| `scalability` | Does throughput grow in proportion to users? | Equal steps, every step runs; reports scaling efficiency |
| `spike` | Does it absorb a sudden surge and recover? | One run: baseline, surge, recovery |
| `soak` | Does it degrade over time? | One long run; reports latency drift and error creep |

## The report

One self-contained HTML file: no network, opens from an email attachment.

- A verdict and a headline in plain words, and the findings behind it.
- Budget cards for p95, p99, error rate and throughput against your SLOs.
- Charts per stage and over time, per-endpoint latency, with **Download PNG** and **Download SVG**.
- The failures: every kind of error, where it happened and how often, whenever there were any.
- Caveats: what a client-side load test cannot tell you.

## Safety

- It never runs anything without a separate, explicit "run" confirmation.
- It never loads an environment with `allow_load_tests: false`, or one that looks like production,
  unless you named it in the conversation and confirmed after being warned.
- Shared environments get a plain warning before stress, spike, soak and scalability tests.
- It never writes, prints or asks for a credential. Tokens come from environment variables.
- Mutating endpoints (POST, PUT, DELETE) are listed and confirmed one by one.
- Nothing is invented: no endpoint, body, host or number that was not read from your repo, your
  message or Locust's output.

## Configuration (optional)

Pin values in `.qa-skills.yml` to skip discovery. See the
[configuration reference](../../docs/configuration.md). The skill reads the `load` block only when
`load.tool` is `locust` or unset.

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
  tool: locust
  scripts_dir: tests/load
  run_command: locust -f tests/load/locustfile.py
  thresholds: { p95_ms: 800, p99_ms: 1500, error_rate_pct: 1 }
```

## Requirements

- Locust installed (`pip install "locust==2.48.0"`; the current release needs Python 3.11 or
  newer). The skill never installs it for you.
- Python 3.9+ for the bundled parser and report script. Without it, the skill falls back to a
  manual summary and says so ([references/manual-fallback.md](references/manual-fallback.md)).
- A reachable target and, if it needs authentication, the credential in an environment variable.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Every request fails with `PermissionError ... Operation not permitted` | A forced proxy or sandbox. See "Proxied or sandboxed environments" in [references/locust.md](references/locust.md). It is not an API bug. |
| The report says the generator may be the limit | One Locust process uses one core. Re-run with `--processes`, and check the generator's CPU. |
| Locust exits with code 1 | At least one request failed. That is a result, not a crash: read the failures table. |
| The spike or soak report has no percentiles per phase | Locust was run without `--csv-full-history`, or with `--processes` on a release before 2.47. |
| Latencies look too good against HTTPS | `FastHttpUser` does not verify certificates by default, and a local target has no network latency. The report says so. |
