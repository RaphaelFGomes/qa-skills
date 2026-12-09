---
name: perf-k6
description: Plans, writes, runs and reports API load tests with k6 (v1.x and v2.x, TypeScript or JavaScript) - load, stress, spike, soak, and scalability (does throughput grow in proportion to the offered rate, not just where the API breaks). Echoes the plan back (target environment, rate or VUs, ramp, duration, endpoints, thresholds as SLOs), asks before it runs anything, never loads a production or protected environment unless you name it, then turns k6's summary and JSON output into one self-contained HTML report with percentiles, throughput, per-endpoint, checks, threshold and error breakdowns, and a plain-language diagnosis. Writes or extends the k6 script when the repo has none. Use when the user asks for a load test, stress test, spike test, soak or endurance test, how many requests per second an API can take, a scalability test, or to run k6 or write a k6 script.
argument-hint: "<test type, target environment, endpoints or journey, load profile, SLOs>"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/parse_k6.py *), Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/render_report.py *)
---

# API Load Tests — k6

Plans an API load test, writes or extends the k6 script, runs it after you confirm, and reports the
result as one HTML file with a diagnosis a non-specialist can read. k6 idioms, version notes, the
canonical script and the run commands are in [references/k6.md](references/k6.md). The plan and
results formats are in [references/report-format.md](references/report-format.md). Read both before
planning.

For web pages in a browser use `perf-ui`. For Locust instead of k6 use `perf-locust`.

## Ground rules

1. **Preview before writing.** No file is created or edited until the user confirms the plan. The
   report is shown as a diagnosis first and written only after a second confirmation.
2. **Never run a load test unconfirmed.** Running is a separate, explicit confirmation of the exact
   target, rate or VUs, ramp, duration and what the load will touch. A confirmed plan is not a
   confirmed run.
3. **Protected environments.** Never run against an environment whose `allow_load_tests` is
   `false`, or that looks like production (`prod`, `production`, `live`), unless the user named it
   in this conversation and confirmed after being told the risk. A shared environment (anything not
   local) needs the same plain warning for stress, spike, soak and scalability: other people
   share it.
4. **Never fabricate.** No endpoint, payload field, header, host, credential or number you did not
   read from the repo, the API description, the user or k6's output. Unknowns are questions.
   Missing metrics stay missing.
5. **Flag guesses** with `<!-- REVIEW -->` in the preview, and list them under "Needs your review".
   Markers never reach a saved file.
6. **No secrets.** Credentials come from environment variables the user already has, read in the
   script from `__ENV`. Never ask for one in the chat, never write one to a file, and never put one
   on a command line (`-e TOKEN=...` shows in process lists and logs): export it in the shell.
7. **English output.** Glossary terms (`project.glossary`) stay verbatim.
8. **Settings come from**, in order: the user's message, `.qa-skills.yml`, discovery in the repo,
   then asking.
9. **Newest stable k6, within the installed version.** Use the modern form from the reference that
   the installed version supports. Never use experimental modules (`k6/experimental/*`) or
   features behind `--features` in a generated script. Never upgrade or install anything without
   asking.
10. **Report honestly.** A failed run, a 100 % error rate, a script exception, dropped iterations or
    a skipped stage is reported as such, with the output. k6 measures the client's view only: never
    name a bottleneck the data cannot show.

## Step 0 — Settings and stack

Keys this skill uses from `.qa-skills.yml` (all optional). Read the `load` keys only when
`load.tool` is `k6` or unset:

```yaml
paths:
  reports: docs/qa/reports        # the HTML report goes here
environments:
  - name: STAGING
    url: https://staging.example.com
    api_url: https://api.staging.example.com
    allow_load_tests: true        # false = never load this environment
default_environment: STAGING
load:
  tool: k6
  scripts_dir: tests/load/k6      # where the k6 script lives
  run_command: k6 run tests/load/k6/api-load.ts
  profiles:                       # defaults per test type, overridden by the message
    load: { rate: 20, duration: 5m }
    stress: { steps: [20, 40, 80, 160], step_duration: 3m }
  thresholds: { p95_ms: 800, p99_ms: 1500, error_rate_pct: 1, min_rps: null }
```

Resolve, and say where each value came from:

- **Target.** The environment named in the message, else `default_environment`, else ask with the
  `environments` names as options. The base URL is the environment's `api_url`. Never guess a host.
  If the flag is `false` or the environment looks like production, apply ground rule 3 now, before
  planning any further.
- **k6 installed?** Run `k6 version` (Bash, normal permission flow). Not installed: stop and say how
  to install it (the package manager, a release binary, or the `grafana/k6` container image). Do not
  install it yourself. Do not invent results.
- **Existing scripts.** `load.scripts_dir`, else Glob `**/*.k6.{ts,js}`, `**/k6/**/*.{ts,js}`, files
  that import `k6/http`, a `load`, `perf` or `k6` folder, CI files that call `k6 run`. Read what you
  find: options, scenarios, thresholds, helpers, auth, how the target is passed.
- **Another load tool** (Locust, JMeter, Gatling) and no k6 files: say so, suggest `perf-locust` for
  Locust, and continue with k6 only if the user wants it added.
- **k6 version.** From `k6 version`. Compare with the version notes in the reference and use only
  what that version has. List what an upgrade would unlock in the final report. Type definitions:
  `@types/k6` in `package.json`, if the repo type-checks its scripts.

## Step 0.5 — Proxied or sandboxed environments

Some managed machines and sandboxes force all network traffic through a proxy, or forbid direct
connections from tools other than the ones they allow. In that situation every request fails at
once with status 0 and network error codes (`1212` connection refused, `1050` timeout, `1101` unknown
host, `1220` reset by peer) instead of HTTP statuses, while `curl` to the same host works. That is a
measurement-environment problem, not an API bug and not a script bug.

Suspect it when a proxy variable is set, or when a first run fails 100 % with status 0. If
neither, skip this step. Otherwise follow "Proxied or sandboxed environments" in the reference:
run the one-request probe with the proxy variables exported, and if it still fails, report that
the environment does not let the generator reach the target, and stop. Do not claim that k6 does or
does not honour the proxy variables: the probe decides. Latency
measured through a proxy is not a clean server figure: say so in the report notes.

## Step 1 — Understand the test

Resolve each item. Ask one question for what is still open, offering what you found as options.

1. **Test type**, one of:

   | Type | Question it answers | How it runs |
   |---|---|---|
   | load | Does it hold up under the expected load? | One steady run |
   | stress | Where does it break? | Steps of increasing rate, geometric (doubling). Stops at the first step that breaks an SLO |
   | scalability | Does throughput grow in proportion to the offered rate? | Steps of equal size, five or more. Runs every step, because the curve is the result |
   | spike | Does it absorb a sudden surge and recover? | One run: baseline, near-instant surge, recovery |
   | soak | Does it degrade over time? | One long, moderate run. Latency drift and error creep are the result |

2. **Scope.** The endpoints or journeys to exercise, and their mix. Sources, in order: the user's
   message; the existing script's requests; an API description (Glob
   `**/openapi*.{json,yaml,yml}`, `**/swagger*`); route definitions; a Postman collection; an
   existing functional API test suite. Mutating endpoints (POST, PUT, DELETE) create real data:
   list them and ask which are safe to hit, and with what data. Never invent a body.
3. **Load model and profile.** The default is **open**: a constant arrival rate (iterations per
   second) with `constant-arrival-rate`, or `ramping-arrival-rate` for a spike. Latency then cannot
   slow the offered load down, which is what a throughput or capacity question needs. Use a
   **closed** model (`constant-vus`, `ramping-vus`) only when the question is about a number of
   concurrent users, or the user asks. Rate, duration and VU limits come from the message, then
   `load.profiles`, then these defaults, which you offer and the user confirms:

   | Type | Default |
   |---|---|
   | load | 20 iterations per second, 5 minutes |
   | stress | 20, 40, 80, 160, 320 per second, 3 minutes per step |
   | scalability | 20, 40, 60, 80, 100, 120 per second, 3 minutes per step |
   | spike | 5 per second for 1 minute, 60 per second for 2 minutes (reached within 5 seconds), 5 per second for 2 minutes |
   | soak | 10 per second, 2 hours: confirm the duration explicitly |

   Stress doubles so it reaches the cliff in few runs. Scalability uses equal steps so the points
   on the curve are evenly spaced; five or more, because three points show no shape.
4. **SLOs as thresholds.** p95, p99, error rate and optionally a minimum throughput, from the
   message, then `load.thresholds`. Without any, offer p95 ≤ 800 ms, p99 ≤ 1500 ms and errors ≤ 1 %
   as a starting point to confirm. They go into the script as k6 thresholds and into the plan as
   `slos`: the report judges against whatever is confirmed.
5. **Authentication.** What the API needs, and the environment variable that holds it. Never the
   value.
6. **Load generator.** An arrival-rate scenario needs enough pre-allocated VUs. Estimate
   `preAllocatedVUs` as rate × expected latency in seconds × 2, with `maxVUs` several times that.
   Dropped iterations in the result mean the generator, or the API, could not keep up.

## Step 2 — Plan the script

- **A k6 script exists:** reuse its helpers and conventions; add the scenario, tags and thresholds
  the test needs, and show the diff in the preview. Do not rewrite what works.
- **None exists** (greenfield): plan the layout from the reference: `api-load.ts`, `profiles.ts`
  and a `tsconfig.json` for type-checking, under `load.scripts_dir` (default `tests/load/k6`). Use
  TypeScript when the repo uses it or the k6 version runs `.ts` directly; otherwise JavaScript.
  Note the type-check install command (`@types/k6`, `typescript`); do not run it.
- Every endpoint, header and body in a script traces to Step 1's sources. A request with a guessed
  path or payload carries `<!-- REVIEW -->` in the preview and a `// REVIEW` comment in the file.
- Requests with ids in the URL get a stable `name` tag so each endpoint is one row in the report.
- Checks assert on the response (status, a field), never on timing; thresholds carry the SLOs.
- Set `summaryTrendStats` to include `p(99)`: it is not in k6's default.
- Use the modern form for the installed version (reference, version notes).

## Step 3 — Preview and confirm the plan

Show it all, and write nothing yet:

````
## Load test plan — <title>   (k6 <version>)

| | |
|---|---|
| Test type | stress |
| Target | STAGING (https://api.staging.example.com) — source: .qa-skills.yml |
| Protected? | allow_load_tests: true — shared environment, others will notice |
| Endpoints | GET /books, GET /books/:id |
| Model and profile | open · steps 20, 40, 80, 160 iterations/s · 3 min each · preAllocatedVUs 20, maxVUs 200 |
| Stop rule | stops at the first step that breaks an SLO |
| SLOs (thresholds) | p95 ≤ 800 ms · p99 ≤ 1500 ms · errors ≤ 1 % |
| Auth | Bearer token from $API_TOKEN (set? yes/no — never printed) |
| Estimated duration | 12 min + ramp |

### Files
| File | New / Edit | What |

### Run commands (not run yet)
<the exact commands, with the output file names of each step>

### Needs your review
- <guesses, each with <!-- REVIEW -->>
````

Ask with `AskUserQuestion`: **Looks good** (write the files) or **Edit something** (apply, show
again). Confirming writes the files. It does **not** start the test.

## Step 4 — Write the script

Create or edit only what the preview listed. Then check, without sending a request: the type-check
command (`tsc --noEmit` with `@types/k6`) when the repo has one, and `k6 inspect <script>`, which
loads the script and prints its options. Fix what you introduced. Report a failure as a failure.
Never silence a type error with `@ts-ignore`.

## Step 5 — Confirm and run

1. **Confirm the run**, with `AskUserQuestion`, quoting the exact target, rate or VUs, ramp,
   duration, mutating endpoints and the line "this will send real traffic to <target>". Options:
   **Run now**, **Smoke run first** (1 iteration per second, 10 seconds, to prove the script and the
   connection), **Not now**. For a protected or shared environment, add the impact in one plain
   sentence. Confirm again if anything changed since.
2. **Output folder.** Create a temporary folder for the raw files with `mktemp -d`, and say where.
   Offer to keep it at the end. The shell supplies timestamps (`date +%F`); never invent one.
3. **Run** one step at a time, exactly as the reference gives, with `--summary-export` and, for
   anything that needs per-endpoint figures, errors or a timeline, `--out json=<file>.json.gz`.
   k6 exits non-zero when a threshold fails (99): that is a result, not a crash. A run is valid when
   the summary file exists. Other non-zero codes (script exception, invalid config) are real
   errors: show the output. For soaks and anything longer than a few minutes, run in the
   background and tell the user how to cancel; do not poll in a loop.
4. **Stop rules.** Stress: after each step, write the plan so far, run the parser and
   `render_report.py --check`, and stop at the first step that reports `fail`. Scalability: run every
   step unless more than 25 % of requests fail, which makes further points meaningless; say which
   steps were skipped. Spike and soak: one run, with the points file.
5. **Always include failures.** When any request failed, the error kinds and endpoints are part of
   the result, which needs the points file. Without it, say so and what to re-run. Do not
   summarise the error rate without saying what failed.

## Step 6 — Parse

Write `plan.json` next to the outputs (format in the reference): title, test type, the runs with
their `summary` and `points` files, `label` and `targetRate` or `users`, the SLOs, `model`
(`open` or `closed`), the environment `name` and `target`, a `profile` with the plain facts (rate,
ramp, duration, VU limits), and `notes` for anything the reader needs (a proxy, a skipped step).
For a spike or a soak, give the `phases` with their windows in seconds, taken from the scenario
stages (skip the first seconds of each ramp).

```
python3 "${CLAUDE_SKILL_DIR}/scripts/parse_k6.py" <dir>/plan.json --out <dir>/results.json
```

If `${CLAUDE_SKILL_DIR}` was not substituted, find the script with Glob `**/perf-k6/scripts/parse_k6.py`.
Exit `0` ok, `1` an invalid plan or unrecognised content (fix the input, run again), `2` a missing
file. If Python is not available, follow [references/manual-fallback.md](references/manual-fallback.md)
and say that you did.

## Step 7 — Diagnose and preview the report

```
python3 "${CLAUDE_SKILL_DIR}/scripts/render_report.py" <dir>/results.json --check
```

Show the user the verdict, the headline, the findings and the caveats in the conversation, in the
script's words, adding only what you observed. Include failed thresholds, failed checks and dropped
iterations when present. Then ask with `AskUserQuestion`: **Write the report**, **Edit something** (a
different SLO, more steps, another run), or **Numbers only**.

On **Write the report**:

```
python3 "${CLAUDE_SKILL_DIR}/scripts/render_report.py" <dir>/results.json --out "<paths.reports>/perf-k6-<YYYY-MM-DD>.html"
```

`<paths.reports>` is `paths.reports`, else `docs/qa/reports` (ask when nothing suggests a folder;
create it only when the user agrees). If the file exists, ask: overwrite or write `-v2`.

## Step 8 — Report back

- Path of the report, and the raw-files folder (offer to keep or delete it).
- Type, target, profile, SLO verdict, the headline, the breaking point or scaling shape.
- Failures, in full: kinds, endpoints, counts; failed checks and thresholds. Script exceptions are
  test bugs, say so.
- Anything skipped or cut short, and why.
- What k6 cannot say: server CPU, memory, database, downstream calls. Suggest what to watch on the
  server side during the next run.
- Newer k6 features an upgrade would unlock, if the installed version is behind.
- Anything still marked `<!-- REVIEW -->`, and an offer to save the answers you had to ask for into
  `.qa-skills.yml` (never a secret).

## Checklist

- [ ] Target resolved from the message, config or the user; protected or production environment not loaded without being named and confirmed
- [ ] k6 version checked; only supported APIs used; no `k6/experimental/*` and no feature flags
- [ ] Endpoints, headers, bodies traced to a source or flagged `<!-- REVIEW -->`; mutating endpoints confirmed
- [ ] Plan echoed: target, rate or VUs, ramp, duration, endpoints, SLOs, commands; files written only after "Looks good"
- [ ] The run confirmed separately, with the target and the traffic named
- [ ] Open model unless a user count was the question; VU limits sized; `p(99)` in `summaryTrendStats`
- [ ] Summary file per step, points file where errors, endpoints or phases were needed; exit code 99 not mistaken for a crash
- [ ] Stress stopped at the first failing step; scalability ran every step; skipped steps stated
- [ ] Failures, failed checks, failed thresholds and dropped iterations reported whenever there were any
- [ ] Proxy or sandbox symptoms checked (Step 0.5) and stated in the report notes if they applied
- [ ] Diagnosis shown before the HTML was written; file at `<paths.reports>/perf-k6-<date>.html`, no silent overwrite
- [ ] No secret in a file, command line or report; no fabricated metric; caveats stated
