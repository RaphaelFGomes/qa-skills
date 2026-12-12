---
name: perf-locust
description: Plans, writes, runs and reports API load tests with Locust 2.x - load, stress, spike, soak, and scalability (does throughput grow in proportion to users, not just where the API breaks). Echoes the plan back (target environment, users, ramp, duration, endpoints, SLOs), asks before it runs anything, never loads a production or protected environment unless you name it, then turns Locust's CSV output into one self-contained HTML report with percentiles, throughput, per-endpoint and error breakdowns, and a plain-language diagnosis. Writes or extends the locustfile when the repo has none. Use when the user asks for a load test, stress test, spike test, soak or endurance test, how many users or requests per second an API can take, a scalability test, or to run Locust or write a locustfile.
argument-hint: "<test type, target environment, endpoints or journey, load profile, SLOs>"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/parse_locust.py *), Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/render_report.py *)
---

# API Load Tests — Locust

Plans an API load test, writes or extends the Locust script, runs it headless after you confirm,
and reports the result as one HTML file with a diagnosis a non-specialist can read. Locust idioms,
version notes, the canonical locustfile and the run commands are in
[references/locust.md](references/locust.md). The plan and results formats are in
[references/report-format.md](references/report-format.md). Read both before planning.

For web pages in a browser use `perf-ui`. For k6 instead of Locust use `perf-k6`.

## Ground rules

1. **Preview before writing.** No file is created or edited until the user confirms the plan. The
   report is shown as a diagnosis first and written only after a second confirmation.
2. **Never run a load test unconfirmed.** Running is a separate, explicit confirmation of the exact
   target, users, ramp, duration and what the load will touch. A confirmed plan is not a confirmed
   run.
3. **Protected environments.** Never run against an environment whose `allow_load_tests` is
   `false`, or that looks like production (`prod`, `production`, `live`), unless the user named it
   in this conversation and confirmed after being told the risk. A shared environment (anything not
   local) needs the same plain warning for stress, spike, soak and scalability: other people
   share it.
4. **Never fabricate.** No endpoint, payload field, header, host, credential or number you did not
   read from the repo, the API description, the user or Locust's output. Unknowns are questions.
   Missing metrics stay missing.
5. **Flag guesses** with `<!-- REVIEW -->` in the preview, and list them under "Needs your review".
   Markers never reach a saved file.
6. **No secrets.** Credentials come from environment variables the user already has. Never ask for
   one in the chat, never write one to a file, never print one in a command line or a report.
7. **English output.** Glossary terms (`project.glossary`) stay verbatim.
8. **Settings come from**, in order: the user's message, `.qa-skills.yml`, discovery in the repo,
   then asking.
9. **Newest stable Locust, within the installed version.** Use the modern form from the reference
   that the installed version supports. Never upgrade or install anything without asking.
10. **Report honestly.** A failed run, a 100 % error rate, a script error or a skipped stage is
    reported as such, with the output. Locust measures the client's view only: never name a
    bottleneck the data cannot show.

## Step 0 — Settings and stack

Keys this skill uses from `.qa-skills.yml` (all optional). Read the `load` keys only when
`load.tool` is `locust` or unset:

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
  tool: locust
  scripts_dir: tests/load         # where the locustfile lives
  run_command: locust -f tests/load/locustfile.py
  profiles:                       # defaults per test type, overridden by the message
    load: { users: 50, spawn_rate: 5, duration: 5m }
    stress: { steps: [50, 100, 200, 400], step_duration: 3m }
  thresholds: { p95_ms: 800, p99_ms: 1500, error_rate_pct: 1, min_rps: null }
```

Resolve, and say where each value came from:

- **Target.** The environment named in the message, else `default_environment`, else ask with the
  `environments` names as options. The base URL is the environment's `api_url`. Never guess a host.
  If the flag is `false` or the environment looks like production, apply ground rule 3 now, before
  planning any further.
- **Locust installed?** Run `locust -V` (Bash, normal permission flow). Not installed: stop and say
  how to install it (`pip install "locust==2.48.0"`, or `uv tool install "locust==2.48.0"`), noting
  the Python version
  the reference requires. Do not install it yourself. Do not invent results.
- **Existing scripts.** `load.scripts_dir`, else Glob `**/locustfile*.py`, `locust.conf`,
  `pyproject.toml` with `[tool.locust]`, a `load` or `perf` folder, CI files that call `locust`.
  Read what you find: user classes, tasks, tags, `host`, auth, the shape class if any.
- **Another load tool** (a k6 script, JMeter plan, Gatling project) and no Locust files: say so,
  suggest `perf-k6` for k6, and continue with Locust only if the user wants it added.
- **Locust version and Python.** From `locust -V`. Compare with the version notes in the reference
  and use only what that version has. List what an upgrade would unlock in the final report.

## Step 0.5 — Proxied or sandboxed environments

Some managed machines and sandboxes force all network traffic through a local proxy. Locust's
`HttpUser` ignores the proxy environment variables on purpose, so every request fails with
`PermissionError(1, 'Operation not permitted')` while `curl` works. That is a measurement-environment
problem, not an API bug and not a script bug.

Suspect it when a proxy variable (`HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`) is set, or when a first
run fails 100 % with `PermissionError`. If neither, skip this step. Otherwise follow
"Proxied or sandboxed environments" in the reference: a small extra script loaded next to the
locustfile, never an edit to it. If the probe still fails, report that the environment does not
allow the load generator to reach the target, and stop. Latency measured through a proxy is not a
clean server figure: say so in the report notes.

## Step 1 — Understand the test

Resolve each item. Ask one question for what is still open, offering what you found as options.

1. **Test type**, one of:

   | Type | Question it answers | How it runs |
   |---|---|---|
   | load | Does it hold up under the expected load? | One steady run |
   | stress | Where does it break? | Steps of increasing users, geometric (doubling). Stops at the first step that breaks an SLO |
   | scalability | Does throughput grow in proportion to users? | Steps of equal size, five or more. Runs every step, because the curve is the result |
   | spike | Does it absorb a sudden surge and recover? | One run with a shape: baseline, near-instant surge, recovery |
   | soak | Does it degrade over time? | One long, moderate run. Latency drift and error creep are the result |

2. **Scope.** The endpoints or journeys to exercise, and their mix. Sources, in order: the user's
   message; the existing locustfile's tasks and tags; an API description (Glob
   `**/openapi*.{json,yaml,yml}`, `**/swagger*`); route definitions; a Postman collection; an
   existing functional API test suite. Mutating endpoints (POST, PUT, DELETE) create real data:
   list them and ask which are safe to hit, and with what data. Never invent a body.
3. **Load profile.** Users, spawn rate, duration, from the message, then `load.profiles`, then the
   defaults below, which you offer and the user confirms:

   | Type | Default |
   |---|---|
   | load | 50 users, 5 per second, 5 minutes |
   | stress | 50, 100, 200, 400, 800 users, 3 minutes per step, spawn rate = users / 10 |
   | scalability | 100, 200, 300, 400, 500, 600 users, 3 minutes per step, spawn rate = users / 10 |
   | spike | 20 users for 1 minute, 400 users for 3 minutes (spawned at once), 20 users for 2 minutes |
   | soak | 50 users, 5 per second, 2 hours: confirm the duration explicitly |

   Stress doubles so it reaches the cliff in few runs. Scalability uses equal steps so the points
   on the curve are evenly spaced; five or more, because three points show no shape.
4. **SLOs.** p95, p99, error rate and optionally a minimum throughput, from the message, then
   `load.thresholds`. Without any, offer p95 ≤ 800 ms, p99 ≤ 1500 ms and errors ≤ 1 % as a starting
   point to confirm; the report judges against whatever is confirmed.
5. **Authentication.** What the API needs, and the environment variable that holds it. Never the
   value.
6. **Load generator.** One Locust process is limited to one CPU core. For more than a few hundred
   users or about 1000 requests per second, plan `--processes` as the reference explains, and tell
   the user that a saturated generator looks like a slow API.

## Step 2 — Plan the scripts

- **A locustfile exists:** prefer driving it with flags, `--tags` and `--exclude-tags`, and a
  separate shape file, over editing it. Edit only to add tasks that are missing, and show the diff
  in the preview.
- **None exists** (greenfield): plan the layout from the reference: `locustfile.py`, a
  `locust.conf`, and a shape file for spikes, under `load.scripts_dir` (default `tests/load`).
  Note the install command; do not run it.
- Every endpoint, header and body in a script traces to Step 1's sources. A task with a guessed
  path or payload carries `<!-- REVIEW -->` in the preview and a `# REVIEW` comment in the file.
- Requests with ids in the URL get a stable `name=` so each endpoint is one row in the report.
- Use the modern form for the installed version (reference, version notes).

## Step 3 — Preview and confirm the plan

Show it all, and write nothing yet:

````
## Load test plan — <title>   (Locust <version>, Python <version>)

| | |
|---|---|
| Test type | stress |
| Target | STAGING (https://api.staging.example.com) — source: .qa-skills.yml |
| Protected? | allow_load_tests: true — shared environment, others will notice |
| Endpoints | GET /books (weight 3), GET /books/:id (2) |
| Profile | steps 50, 100, 200, 400 users · 3 min each · spawn rate users/10 |
| Stop rule | stops at the first step that breaks an SLO |
| SLOs | p95 ≤ 800 ms · p99 ≤ 1500 ms · errors ≤ 1 % |
| Auth | Bearer token from $API_TOKEN (set? yes/no — never printed) |
| Generator | 1 process / `--processes 4` |
| Estimated duration | 12 min + ramp |

### Files
| File | New / Edit | What |

### Run commands (not run yet)
<the exact commands, with the CSV prefix of each step>

### Needs your review
- <guesses, each with <!-- REVIEW -->>
````

Ask with `AskUserQuestion`: **Looks good** (write the files) or **Edit something** (apply, show
again). Confirming writes the files. It does **not** start the test.

## Step 4 — Write the scripts

Create or edit only what the preview listed. Then check the files load without sending a request:
`locust -f <file> --list`. Fix what you introduced. Report a failure as a failure.

## Step 5 — Confirm and run

1. **Confirm the run**, with `AskUserQuestion`, quoting the exact target, users, ramp, duration,
   mutating endpoints and the line "this will send real traffic to <target>". Options: **Run now**,
   **Smoke run first** (1 user, 10 seconds, to prove the script and the connection), **Not now**.
   For a protected or shared environment, add the impact in one plain sentence. Confirm again if
   anything changed since.
2. **Output folder.** Create a temporary folder for the raw files with `mktemp -d`, and say where.
   Offer to keep it at the end. The shell supplies timestamps (`date +%F`); never invent one.
3. **Run** headless with CSV output, one run per step, exactly as the reference gives, with a unique
   `--csv` prefix per step and `--csv-full-history`. Locust exits with code 1 when any request
   failed: that is a result, not a crash. A run is valid when `<prefix>_stats.csv` exists. For soaks
   and anything longer than a few minutes, run in the background and tell the user how to cancel;
   do not poll in a loop.
4. **Stop rules.** Stress: after each step, write the plan so far, run the parser and
   `render_report.py --check`, and stop at the first step that reports `fail`. Scalability: run every
   step unless more than 25 % of requests fail, which makes further points meaningless; say which
   steps were skipped. Spike and soak: one run.
5. **Always include failures.** When any request failed, the failure and exception CSVs are part of
   the result. Do not summarise the error rate without saying what failed.

## Step 6 — Parse

Write `plan.json` next to the CSVs (format in the reference): title, test type, the runs with their
`csvPrefix`, `label`, `users` and `spawnRate`, the SLOs, the environment `name` and `target`, a
`profile` with the plain facts (ramp, duration, processes), and `notes` for anything the reader
needs (a proxy, a warm-up, a skipped step). For a spike or a soak, give the `phases` with their
windows in seconds, taken from the shape you wrote.

```
python3 "${CLAUDE_SKILL_DIR}/scripts/parse_locust.py" <dir>/plan.json --out <dir>/results.json
```

If `${CLAUDE_SKILL_DIR}` was not substituted, find the script with Glob `**/perf-locust/scripts/parse_locust.py`.
Exit `0` ok, `1` an invalid plan or CSV (fix the input, run again), `2` a missing file (was the
run started with `--csv`?). If Python is not available, follow
[references/manual-fallback.md](references/manual-fallback.md) and say that you did.

## Step 7 — Diagnose and preview the report

```
python3 "${CLAUDE_SKILL_DIR}/scripts/render_report.py" <dir>/results.json --check
```

Show the user the verdict, the headline, the findings and the caveats in the conversation, in the
script's words, adding only what you observed. Then ask with `AskUserQuestion`: **Write the
report**, **Edit something** (a different SLO, more steps, another run), or **Numbers only**.

On **Write the report**:

```
python3 "${CLAUDE_SKILL_DIR}/scripts/render_report.py" <dir>/results.json --out "<paths.reports>/perf-locust-<YYYY-MM-DD>.html"
```

`<paths.reports>` is `paths.reports`, else `docs/qa/reports` (ask when nothing suggests a folder;
create it only when the user agrees). If the file exists, ask: overwrite or write `-v2`.

## Step 8 — Report back

- Path of the report, and the raw-files folder (offer to keep or delete it).
- Type, target, profile, SLO verdict, the headline, the breaking point or scaling shape.
- Failures, in full: kinds, endpoints, counts. Script exceptions are test bugs, say so.
- Anything skipped or cut short, and why.
- What Locust cannot say: server CPU, memory, database, downstream calls. Suggest what to watch on
  the server side during the next run.
- Newer Locust features an upgrade would unlock, if the installed version is behind.
- Anything still marked `<!-- REVIEW -->`, and an offer to save the answers you had to ask for into
  `.qa-skills.yml` (never a secret).

## Checklist

- [ ] Target resolved from the message, config or the user; protected or production environment not loaded without being named and confirmed
- [ ] Locust version and Python checked; only supported APIs used
- [ ] Endpoints, headers, bodies traced to a source or flagged `<!-- REVIEW -->`; mutating endpoints confirmed
- [ ] Plan echoed: target, users, ramp, duration, endpoints, SLOs, command; files written only after "Looks good"
- [ ] The run confirmed separately, with the target and the traffic named
- [ ] Headless run with `--csv` and `--csv-full-history`; unique prefix per step; exit code 1 not mistaken for a crash
- [ ] Stress stopped at the first failing step; scalability ran every step; skipped steps stated
- [ ] Failures and exceptions parsed and reported whenever there were any
- [ ] Proxy or sandbox symptoms checked (Step 0.5) and stated in the report notes if they applied
- [ ] Diagnosis shown before the HTML was written; file at `<paths.reports>/perf-locust-<date>.html`, no silent overwrite
- [ ] No secret in a file, command line or report; no fabricated metric; caveats stated
