# Load-test plan and results format

Shared by `perf-locust` and `perf-k6` (each skill ships an identical copy). The skill writes a
**plan**, a parser turns the tool's output into a **results** file, and `render_report.py` turns the
results into the HTML report. Both files are JSON. Never edit a results file by hand: fix the plan
or the tool output, then run the parser again.

```
plan.json  --parse_locust.py / parse_k6.py-->  results.json  --render_report.py-->  report.html
```

## Plan (input of the parser)

| Key | Required | Meaning |
|---|---|---|
| `title` | yes | Report title, for example `Library loans API: load test` |
| `testType` | yes | `load`, `stress`, `spike`, `soak` or `scalability` |
| `runs` | yes | One entry per tool run (see below). One run = one result. Several runs = the stages of a staged test |
| `phases` | no | Windows inside **one** run, for a spike (baseline, spike, recovery) or a soak (first and last hour). Needs the run's time series |
| `slos` | no | `p95Ms`, `p99Ms`, `errorRatePct`, `minRps`. Without any SLO the report states what was measured and judges nothing |
| `model` | no | `closed` (a fixed number of users, the default) or `open` (a fixed arrival rate). With `open`, stages are compared by `targetRate` |
| `environment` | no | `{ "name": "STAGING", "target": "https://..." }`, shown in the header |
| `profile` | no | Free key/value text for the "Test plan" card, for example `{ "Ramp": "30 s", "Duration": "5 min" }` |
| `subtitle`, `generatedAt`, `notes`, `tool.version`, `generatorWarnings` | no | Shown as given. `generatedAt` comes from the shell, never invented |

A **run** has `label` (required, shown in tables), optional `users`, `spawnRate` and `targetRate`
(the load the run was configured with), and the tool's files:

- Locust: `csvPrefix`, the value given to `--csv`. The parser reads `<prefix>_stats.csv`
  (required), `_failures.csv`, `_exceptions.csv` and `_stats_history.csv`.
- k6: `summary` (required: the `--summary-export` file, or `handleSummary` output) and `points`
  (optional: the `--out json=` file, plain or `.gz`). Without `points` there is no per-endpoint
  table from the file, no timeline and no phases.

A **phase** has `label`, `fromS` and `toS` (seconds from the start of the run) and optionally
`users` or `targetRate`. Windows may leave gaps, for example to skip a ramp-down.

## Results (output of the parser, input of the renderer)

Schema id `qa-perf-results/1`. Latencies are in milliseconds, rates in percent (0 to 100).

| Key | Meaning |
|---|---|
| `schema`, `tool.name` (`locust` or `k6`), `tool.version` | Identity. The version is `null` when unknown |
| `title`, `subtitle`, `testType`, `model`, `environment`, `profile`, `slos`, `notes`, `generatedAt` | Passed through from the plan |
| `summary` | The whole-run metrics, or `null` for a staged test |
| `stages[]` | One per run (staged test) or per phase (spike, soak) |
| `endpoints[]` | Per-endpoint metrics of the single run |
| `errors[]` | `{ error, endpoint, occurrences }`, humanised and groupable (`HTTP 503 Service Unavailable`) |
| `timeline` | `{ intervalS, p95: "rolling" or "cumulative", points[] }` with `t`, `users`, `rps`, `p95Ms`, `errorRatePct` |
| `thresholds[]`, `checks[]` | k6 only: `{ metric, expression, ok }` and `{ name, passes, fails }` |
| `generator` | `warnings[]`, `scriptErrors[]` (Locust), `droppedIterations` (k6): what the load generator itself reported |

A metrics object (`summary`, a stage, an endpoint) has `requests`, `failures`, `errorRatePct`,
`rps`, `avgMs`, `minMs`, `p50Ms`, `p90Ms`, `p95Ms`, `p99Ms`, `maxMs`, `durationS`. Any value the tool
did not produce is `null`, and the report shows `n/a`. A stage also carries `label`, `users` and
`targetRate`.

## What the renderer decides

`render_report.py` validates the results (exit `1` on errors, warnings on stderr), then computes the
diagnosis and fills `assets/report-template.html`. It never changes the measurements.

- **Status** of a metric against its SLO: `pass`, `near` (within the SLO but less than 20 % headroom),
  `fail` or `na` (no SLO or no value).
- **load**: the worst status of the whole run.
- **stress**: the first stage that breaks an SLO; the stage before it is the tested capacity.
- **scalability**: per stage `loadFactor`, `rpsFactor` and `efficiencyPct = rpsFactor / loadFactor x 100`.
  The curve is `linear` (efficiency stays at 85 % or more), `sub-linear` (it decays while the system keeps
  serving) or `ceiling` (throughput stops growing or errors break the SLO).
- **spike**: baseline, spike and recovery. Recovered when the recovery p95 is within 1.2x the baseline p95.
- **soak**: p95 growth between the first and last window: 1.2x or more is drift, 1.5x or more is a failure.

Usage: `python3 render_report.py results.json --out report.html`, or `--check` to validate and print
the diagnosis without writing a file. Exit codes: `0` ok, `1` invalid results, `2` usage or I/O error.
