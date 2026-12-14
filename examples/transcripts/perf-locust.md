# Transcript: perf-locust

What running the skill on REQ-001's performance requirements looks like inside the Demo Library
project (`examples/demo-app/` is the project root, so paths below are relative to it). The skill
planned the load test and wrote the scripts, in [tests/load/](../demo-app/tests/load/). The app
can't run on the machine the skill ran on, so the run itself was handed to the examples workflow on
GitHub Actions, which started the app and the load generator on the same runner
([run 49188550576](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49188550576)). The report
part of the skill (Steps 6 to 8) then ran on the files that run wrote, which are kept in
[docs/qa/reports/perf-locust-2026-12-14/](../demo-app/docs/qa/reports/perf-locust-2026-12-14/). The
report is
[docs/qa/reports/perf-locust-2026-12-14.html](../demo-app/docs/qa/reports/perf-locust-2026-12-14.html).

## Prompt

```
/qa:perf-locust load test for REQ-001's performance requirements: catalog search, and borrow / renew / return under the same load, on CI
```

## Step 0: settings and stack

- The skill read `references/locust.md` and `references/report-format.md` before planning.
- No `.qa-skills.yml` in the project: values come from the message, the repo, then questions.
- Existing scripts: none. There's no `locustfile*.py`, no `locust.conf`, no `pyproject.toml` with
  `[tool.locust]` and no `load` or `perf` folder, and no CI file calls `locust`. This is
  greenfield, under the default `tests/load/`.
- Another load tool: none. The only match for `k6` is an audit report about the `perf-k6` skill,
  under `docs/qa/reports/skill-audits/`, not a k6 script.
- Locust on this machine (paths shortened):

```
$ locust -V
locust 2.45.0 from .../site-packages/locust (Python 3.14.6)
Exception ignored on calling weakref callback <function _removeHandlerRef at 0x...>:
Traceback (most recent call last):
  ...
RuntimeError: greenlet is being finalized
```

  Exit code 0. Against the reference's version notes, 2.45.0 lacks three things:
  `request_name` / `rename_request` (2.46.7), `--processes` together with `--csv-full-history`
  (2.47.0), and consistent percentile labels with the final stats written on shutdown (2.48.0).
  The gevent message is the one the reference ties to a Python build the release doesn't
  support. It recommends Python 3.11 to 3.13.
- Step 0.5, proxies: `HTTP_PROXY`, `HTTPS_PROXY` and `NO_PROXY` (and their lower-case forms) are
  set on this machine. That would matter for a run from here, but the run happens on the CI
  runner, against the app on the same runner, so no proxy shim is planned. The CI job records
  which proxy variables are set there (names only).
- Target: the message names CI, but nothing configures it, and the skill never guesses a host.
  It asked two questions:

```
Target
The message names CI, but no environment is configured (there is no .qa-skills.yml), and the skill never guesses a host. What is the API's base URL in CI, and are load tests allowed there?

1. http://127.0.0.1:3000: the app's default address, from README.md and server.js (HOST and PORT)
2. http://localhost:3000: from openapi.json (servers)
3. Type something else
```

Answer used (typed):

```
One environment, named CI: API at http://127.0.0.1:3000. The app runs inside a GitHub Actions job (Ubuntu, Node 26) on the same runner as the load generator; load tests are allowed there (it is a throwaway in-memory app). No other environment exists; there is no production.
```

```
Locust version
This machine has Locust 2.45.0 on Python 3.14.6, where gevent printed "greenlet is being finalized"; the skill's reference is written for 2.48.0. The run happens in CI: which Locust should the scripts and the CI job use?

1. 2.48.0, pinned: pip install "locust==2.48.0" on Python 3.13, the release the reference was checked against (Recommended)
2. 2.45.0, the release on this machine
3. Type something else
```

Answer used: `2.48.0, pinned` (the release the skill's reference pins).

The target isn't production, load tests are allowed, and it's local to the runner, so ground rule 3
doesn't apply. A load test needs no shared-environment warning. Nothing is installed or upgraded on
this machine: the CI job installs Locust. The scripts use only what both releases have (a `name=`
on every request, one process), so the skill's load check can also run here on 2.45.0.

## Step 1: the test

- Test type, from the message: `load`, one steady run.
- Scope, from the message, read against `openapi.json` and the routes in `src/app.js`:
  - catalog search, `GET /api/books`
  - borrow, `POST /api/loans` with the body `{ "bookId" }`
  - renew, `POST /api/loans/{id}/renew`, and return, `POST /api/loans/{id}/return`, both with no
    body

  The in-process API tests (`test/unit/app.test.js`) use the same shapes. A journey needs a book
  with a copy on the shelf, which the API description's `GET /api/books?available=true` returns.
- Authentication, from `README.md` and `openapi.json`: `POST /api/auth/login` returns a token for
  `Authorization: Bearer`. The fixed token `API_TOKEN_MEMBER` acts as `member-1` only, and 50 users
  on one account would run into the 3-loan limit and the one-copy rule. So each user signs in as
  its own member.
- SLOs, from REQ-001 (Non-functional): catalog search p95 under 300 ms with no errors; borrow,
  renew and return p95 under 500 ms under the same load. No p99 or throughput target.
- Load generator: 50 users, about 45 requests per second by the think time (an estimate, not a
  measurement). One process is enough: the reference plans `--processes` above a few hundred users
  or about 1000 requests per second.
- Still open: the load profile, the data the mutating endpoints may use, and whether "no errors"
  covers the loans. The skill asked three questions:

```
Load profile
REQ-001 says 50 members at the same time but gives no ramp-up, duration or think time (open question 8 of the REQ-001 mindmap). Which profile should the load test use?

1. 50 users, 5 per second, 5 minutes: the skill's default for a load test, with REQ-001's 50 members (Recommended)
2. 50 users, 5 per second, 2 minutes: shorter, because the CI runner also runs the app
3. Type something else
```

Answer used (typed):

```
A load test with 50 concurrent users, a short ramp-up, and at most 2 minutes of load in total (the CI runner is a small VM shared with the app).
```

```
Data for the mutating endpoints
Signing in creates a session, and borrowing, renewing and returning change loans and the copies on the shelf. Which accounts and books may the load use?
- POST /api/auth/login: a session per member
- POST /api/loans: takes a copy off the shelf
- POST /api/loans/{id}/renew: moves the due date 14 days on
- POST /api/loans/{id}/return: puts the copy back; a late return adds a fine

1. The 50 load-test members, load-member-001@library.test to load-member-050@library.test (test mode, password from DEMO_MEMBER_PASSWORD), and any book with a copy on the shelf (Recommended)
2. The seeded members member-1 to member-3@library.test, or the fixed token API_TOKEN_MEMBER (acts as member-1)
3. Type something else
```

Answer used (typed):

```
The 50 load-test members load-member-001@library.test … load-member-050@library.test exist in test mode, all with the password in the environment variable DEMO_MEMBER_PASSWORD (set in CI). Each member can hold at most 3 loans and the same book can't be borrowed twice by one member, so a borrow → renew → return journey must return what it borrows. Books bk-0001 … bk-0120 exist with 1 to 4 copies each; GET /api/books?available=true lists books with a copy on the shelf.
```

```
Errors
REQ-001 asks for no errors on catalog search. Does that also apply to borrowing, renewing and returning (open question 8 of the mindmap), and is a business refusal, such as 409 NO_COPIES_AVAILABLE when another member took the last copy, an error?

1. 0 % everywhere; expected business refusals are not errors (Recommended)
2. 0 % for catalog search only; up to 1 % for borrowing, renewing and returning
3. Type something else
```

Answer used (typed):

```
Thresholds from REQ-001: catalog search p95 < 300 ms; borrow/renew/return p95 < 500 ms; errors 0% — expected business refusals (for example 409 when a copy is gone) must not count as errors.
```

## Steps 2 and 3: plan and preview

Greenfield, so the skill used the reference's layout: `tests/load/locustfile.py` and
`tests/load/locust.conf`. A load test needs no shape file. Nothing had been written when the skill
showed this preview:

````
## Load test plan — REQ-001: catalog search, and borrow, renew and return under the same load   (Locust 2.48.0, Python 3.13, in CI)

| | |
|---|---|
| Test type | load |
| Target | CI (http://127.0.0.1:3000) — source: your answer |
| Protected? | No: load tests allowed (your answer). The app runs in memory on the CI runner itself and is thrown away after the job: not shared, not production |
| Endpoints | GET /api/books (catalog search, task weight 3) · borrow → renew → return journey (weight 1): GET /api/books?available=true&genre=…, then POST /api/loans, POST /api/loans/{id}/renew, POST /api/loans/{id}/return · POST /api/auth/login once per user |
| Profile | 50 users, one per load-test member · 5 per second (10 s ramp) · 2 min in total, ramp included · think time 1 to 3 s between tasks <!-- REVIEW --> · --stop-timeout 10s lets a journey under way finish, so every borrowed book is returned |
| Stop rule | None: one steady run |
| SLOs | p95 ≤ 300 ms · errors 0 % (REQ-001; no p99 or throughput target) <!-- REVIEW --> |
| Not errors | 409 NO_COPIES_AVAILABLE on POST /api/loans: another member took the last copy (your answer). Any other refusal counts as an error: the journey never causes one |
| Auth | Bearer token per member from POST /api/auth/login; password from $DEMO_MEMBER_PASSWORD (set here? no; set in CI by the workflow; never printed) |
| Generator | 1 process: about 45 requests per second expected from the think time, far below one core. The generator and the app share the CI runner |
| Estimated duration | 2 min, plus up to 10 s for journeys under way; the smoke run adds 10 s |

### Mutating endpoints
| Endpoint | Changes | Data |
|---|---|---|
| POST /api/auth/login | a session per member | load-member-001 … 050@library.test, password from $DEMO_MEMBER_PASSWORD |
| POST /api/loans | takes a copy off the shelf | { "bookId" } of a book from GET /api/books?available=true&genre=<random genre> that the member doesn't have |
| POST /api/loans/{id}/renew | due date + 14 days | the loan just made |
| POST /api/loans/{id}/return | puts the copy back; no fine (returned the day it was borrowed) | the loan just made; a failed return is retried by the next journey |

### Files
| File | New / Edit | What |
|---|---|---|
| tests/load/locustfile.py | New | LibraryMember (FastHttpUser): signs in as its own load-test member; search_catalog (weight 3, tag search) and borrow_renew_return (weight 1, tag loans); one report row per endpoint (name= on every request) |
| tests/load/locust.conf | New | The agreed defaults for runs started from tests/load: headless, 50 users, 5 per second, 2m, stop-timeout 10s, csv-full-history, only-summary. No host, no password |

Install (in CI, not run here): pip install "locust==2.48.0"

### Run commands (not run yet)
```
locust -f tests/load/locustfile.py --headless --host http://127.0.0.1:3000 \
  -u 50 -r 5 -t 2m --stop-timeout 10s \
  --csv "$OUT/load-u50" --csv-full-history --only-summary
```
CSV prefix: $OUT/load-u50 ($OUT = a new mktemp -d folder): load-u50_stats.csv, _failures.csv, _exceptions.csv, _stats_history.csv.

### Needs your review
- Think time: 1 to 3 s between tasks, the reference's default; neither REQ-001 nor your answers give one. <!-- REVIEW -->
- Mix: 3 catalog searches for each borrow → renew → return journey. Each journey also searches once for a book on the shelf, so there are about 4 searches for every 3 loan requests. <!-- REVIEW -->
- Searches: each picks one of four kinds at random, all reported as one row, GET /api/books: a word of a title or an author's last name (data/books.json), a genre with a sort order, available books only with a sort order, or a catalog page (1 to 6). <!-- REVIEW -->
- Ramp: "a short ramp-up" read as 5 users per second, the skill's default rate: all 50 members in 10 s. <!-- REVIEW -->
- Two budgets, one SLO set: the report judges the whole run, and flags slow endpoints, against p95 ≤ 300 ms, the catalog search budget. That never passes what REQ-001 fails, but a borrow, renew or return row between 300 and 500 ms is still within REQ-001: the report's notes will say so. REQ-001 says "under 300 ms"; the report counts exactly 300 ms as within. <!-- REVIEW -->
- Each journey returns its book right after renewing it, so few copies are on loan at any moment, unlike a real library. <!-- REVIEW -->
````

The skill then asked:

```
Load test plan
Does the plan look right? Confirming writes the two files under tests/load/. It does not start the test.

1. Looks good: write the files
2. Edit something: tell me what to change
```

Answer used: `Looks good`.

## Step 4: files written

The skill wrote the two files of the preview, without the REVIEW markers:

- [tests/load/locustfile.py](../demo-app/tests/load/locustfile.py)
- [tests/load/locust.conf](../demo-app/tests/load/locust.conf)

Then it checked, with the Locust on this machine, that they load without sending a request (host
name redacted):

```
$ locust -f tests/load/locustfile.py --list
[2026-12-13 21:49:02,180] <host>/INFO/locust.main: Starting Locust 2.45.0
Available Users:
    LibraryMember
```

Exit code 0. The same check passes from `tests/load/`, where Locust picks up `./locust.conf`, and
from the project root with `--config tests/load/locust.conf`. With Python 3.13.10,
`python3 -m py_compile tests/load/locustfile.py` printed nothing and exited 0. The same check on the
pinned 2.48.0 is the CI job's first Locust command.

## Step 5: confirm the run

```
Run the load test
Target: CI, http://127.0.0.1:3000, the app on the CI runner itself. 50 users, 5 per second (10 s ramp), 2 minutes in total, then up to 10 s for journeys under way to finish. Mutating endpoints: POST /api/auth/login, POST /api/loans, POST /api/loans/{id}/renew and POST /api/loans/{id}/return, as the 50 load-test members.
This will send real traffic to http://127.0.0.1:3000.

1. Run now
2. Smoke run first: 1 user, 10 seconds, to prove the script and the connection
3. Not now
```

Answer used: `Smoke run first`.

The run was handed to CI at this point. The app can't run on the machine the skill ran on, so no
request was sent from here and nothing was measured. The examples workflow runs the commands below
on one runner, from `examples/demo-app`, with the app started in test mode (`DEMO_TEST_MODE=1`):

```
pip install "locust==2.48.0"                       # Python 3.13
OUT="$(mktemp -d)"                                 # the raw-files folder, kept as the job's results
locust -f tests/load/locustfile.py --list
locust -f tests/load/locustfile.py --headless --host http://127.0.0.1:3000 \
  -u 1 -r 1 -t 10s --stop-timeout 10s \
  --csv "$OUT/smoke-u1" --csv-full-history --only-summary
# only if the smoke run exits 0:
locust -f tests/load/locustfile.py --headless --host http://127.0.0.1:3000 \
  -u 50 -r 5 -t 2m --stop-timeout 10s \
  --csv "$OUT/load-u50" --csv-full-history --only-summary
```

Locust exits with code 1 when any request failed. That is a result, not a crash: a run is valid
when its `_stats.csv` file exists. Steps 6 to 8 below ran later, on the files the job kept.

## The CI run

[Run 49188550576](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49188550576), on branch
`phase-2-examples` at commit `c389526`, ran the commands above on one runner. The skill keeps its
raw-files folder: the job's files are copied, unchanged, into
[docs/qa/reports/perf-locust-2026-12-14/](../demo-app/docs/qa/reports/perf-locust-2026-12-14/),
next to the report.

`environment.txt` (path shortened):

```
locust 2.48.0 from .../site-packages/locust (Python 3.13.18)
Python 3.13.18
cpus: 4
generatedAt: 2026-12-14T00:59:00Z
proxy variables set: 
```

No proxy variable was set on the runner, so Step 0.5 didn't apply. This is the Step 4 check on the
pinned release (`list.txt`):

```
[2026-12-14 00:59:00,710] runnervm5g69j/INFO/locust.main: Starting Locust 2.48.0
Available Users:
    LibraryMember
```

The smoke run exited 0 after 13 requests, none failed: 1 sign-in, 6 catalog searches, and 2 each of
borrow, renew and return. So the load run went ahead, and it exited 0 too. Its log,
[load-u50.log](../demo-app/docs/qa/reports/perf-locust-2026-12-14/load-u50.log):

```
[2026-12-14 00:59:11,359] runnervm5g69j/INFO/locust.main: Starting Locust 2.48.0
[2026-12-14 00:59:11,360] runnervm5g69j/INFO/locust.main: Run time limit set to 120 seconds
[2026-12-14 00:59:11,361] runnervm5g69j/INFO/locust.runners: Ramping to 50 users at a rate of 5.00 per second
[2026-12-14 00:59:20,375] runnervm5g69j/INFO/locust.runners: All users spawned: {"LibraryMember": 50} (50 total users)
[2026-12-14 01:01:11,172] runnervm5g69j/INFO/locust.main: --run-time limit reached, shutting down
[2026-12-14 01:01:11,200] runnervm5g69j/INFO/locust.main: Shutting down (exit code 0)
Type     Name                                                                          # reqs      # fails |    Avg     Min     Max    Med |   req/s  failures/s
--------|----------------------------------------------------------------------------|-------|-------------|-------|-------|-------|-------|--------|-----------
POST     /api/auth/login                                                                   50     0(0.00%) |     33      11      58     34 |    0.42        0.00
GET      /api/books                                                                      2907     0(0.00%) |      1       0      26      1 |   24.27        0.00
POST     /api/loans                                                                       712     0(0.00%) |      0       0      10      1 |    5.94        0.00
POST     /api/loans/{id}/renew                                                            712     0(0.00%) |      0       0      12      0 |    5.94        0.00
POST     /api/loans/{id}/return                                                           712     0(0.00%) |      0       0      12      0 |    5.94        0.00
--------|----------------------------------------------------------------------------|-------|-------------|-------|-------|-------|-------|--------|-----------
         Aggregated                                                                      5093     0(0.00%) |      1       0      58      1 |   42.51        0.00

Response time percentiles (approximated)
Type     Name                                                                                  50%    66%    75%    80%    90%    95%    98%    99%  99.9% 99.99%   100% # reqs
--------|--------------------------------------------------------------------------------|--------|------|------|------|------|------|------|------|------|------|------|------
POST     /api/auth/login                                                                        34     44     46     52     54     57     58     58     58     58     58     50
GET      /api/books                                                                              1      2      3      3      3      4      4     11     15     26     26   2907
POST     /api/loans                                                                              1      1      1      1      1      1      3     10     10     10     10    712
POST     /api/loans/{id}/renew                                                                   0      0      0      0      1      1      2      3     12     12     12    712
POST     /api/loans/{id}/return                                                                  0      0      0      0      0      1      2      2     12     12     12    712
--------|--------------------------------------------------------------------------------|--------|------|------|------|------|------|------|------|------|------|------|------
         Aggregated                                                                              1      1      1      3      3      4     10     13     53     58     58   5093
```

The app's log has only its start line, `Demo Library on http://127.0.0.1:3000 (test mode)`. The
load generator logged no CPU warning.

## Step 6: parse

The skill wrote
[plan.json](../demo-app/docs/qa/reports/perf-locust-2026-12-14/plan.json) next to the CSV files.
It holds the facts of the run (Locust 2.48.0 and the start time from `environment.txt`; no
generator warning in the log) and the confirmed plan, with the CI run in the Test plan card. It
also holds the notes the reader needs: the two budgets, the refusal that isn't an error, the shared
runner, the sign-ins, the books returned at once, and the smoke run. `${CLAUDE_SKILL_DIR}` is the
installed skill folder; this example used the repository's copy, `skills/perf-locust`.

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/parse_locust.py" docs/qa/reports/perf-locust-2026-12-14/plan.json --out docs/qa/reports/perf-locust-2026-12-14/results.json
{
  "ok": true,
  "runs": 1,
  "stages": 0,
  "requests": 5093,
  "failures": 0,
  "endpoints": 5,
  "errorKinds": 0,
  "timelinePoints": 119,
  "scriptErrors": 0,
  "written": [
    "docs/qa/reports/perf-locust-2026-12-14/results.json"
  ]
}
```

Exit code 0.

## Step 7: diagnosis, then the report

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_report.py" docs/qa/reports/perf-locust-2026-12-14/results.json --check
```

Exit code 0, no warnings. The skill showed the verdict, the headline, the findings and the caveats
in the script's words, and added what it observed in the numbers:

````
## Diagnosis — Demo Library API: REQ-001 load test

Verdict: pass
Within its SLOs at this load, with headroom.

Findings
- p95: 4.0 ms, within the SLO of 300 ms (1% of it).
- Error rate: 0.00%, within the SLO of 0.00%.

Observed in the numbers
- REQ-001, endpoint by endpoint: catalog search (GET /api/books, 2,907 requests) p95 4 ms, against a budget of 300 ms; borrow (POST /api/loans), renew and return p95 1 ms each, against 500 ms (712 requests each).
- 5,093 requests in 119 s, 42.5 per second. None failed, the script raised no exception, and Locust exited with code 0. p99 13 ms over the whole run (REQ-001 sets no p99 target).
- No borrow was refused: borrows, renewals and returns are 712 each, so every borrow went on to a renewal and a return, and no return was retried.
- The slowest requests are the 50 sign-ins (POST /api/auth/login: p95 57 ms, max 59 ms), all during the ramp. The rolling p95 reads 42 to 44 ms during the ramp and falls back to 3 ms by 18 s, as the sign-ins leave Locust's 10-second window. From then to the end of the run it stays at 3 to 4 ms, with no drift.
- The load generator logged no CPU warning.

Caveats
- Measured from the client side only: server CPU, memory, database and downstream calls were not observed, so a slow percentile shows where users wait, not where the bottleneck is.
- Results depend on the load generator's machine and its network path to the target.
- The target is local: network latency is absent, so production numbers will be higher.
- Locust rounds response times above 100 ms to two significant digits before computing percentiles, so percentiles are approximate.
- REQ-001 sets two p95 budgets: catalog search (GET /api/books) under 300 ms, and borrowing, renewing and returning (POST /api/loans, /api/loans/{id}/renew and /api/loans/{id}/return) under 500 ms each. This report applies the stricter 300 ms to the whole run and to every endpoint, so a borrow, renew or return endpoint between 300 and 500 ms would still be within REQ-001.
- A borrow refused with 409 NO_COPIES_AVAILABLE (another member took the last copy since the search) counts as a success: an expected business refusal, as agreed. Any other refusal counts as an error. None happened in this run: every borrow went on to a renewal and a return.
- The load generator (one Locust process) and the app ran on the same GitHub Actions runner (4 CPUs) and shared it.
- Each user signed in once (POST /api/auth/login, during the ramp); those requests are part of the whole-run figures.
- Each journey returned its book right after renewing it, so few copies were on loan at any moment, unlike in a real library.
- A smoke run (1 user, 10 seconds) ran first against the same app, with no failures.
````

The skill then asked:

```
Load test report
Write the report to docs/qa/reports/perf-locust-2026-12-14.html (the date of the run)?

1. Write the report
2. Edit something: a different SLO, more steps, another run
3. Numbers only: no file, the figures above are the result
```

Answer used: `Write the report`. The folder `docs/qa/reports/` already existed, and no report of that
name did, so there was nothing to ask about creating or overwriting.

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_report.py" docs/qa/reports/perf-locust-2026-12-14/results.json --out "docs/qa/reports/perf-locust-2026-12-14.html"
```

Exit code 0, verdict `pass`, no warnings, written:
[docs/qa/reports/perf-locust-2026-12-14.html](../demo-app/docs/qa/reports/perf-locust-2026-12-14.html).

## Step 8: report back

```
Wrote the load test report: docs/qa/reports/perf-locust-2026-12-14.html, one file that opens offline.
The run's raw files are kept next to it, in docs/qa/reports/perf-locust-2026-12-14/: the CSV files and logs of the smoke run and the load run, environment.txt, plan.json and results.json. CI run: https://github.com/RaphaelFGomes/qa-skills/actions/runs/49188550576 (commit c389526).

- Load test on CI (http://127.0.0.1:3000): 50 users, 5 per second, 2 minutes with the ramp, Locust 2.48.0 on Python 3.13.18, one process.
- Verdict: pass. Within its SLOs at this load, with headroom: p95 4 ms against 300 ms, errors 0 %.
- REQ-001, endpoint by endpoint: catalog search p95 4 ms (budget 300 ms); borrow, renew and return p95 1 ms each (budget 500 ms). A load test runs one level of load, so there is no breaking point to report.
- Failures: none. 5,093 requests, 0 failed, no script exception, no borrow refused.
- Nothing was skipped or cut short. The smoke run (1 user, 10 s, 13 requests) passed first, and the load run stopped at its 2-minute limit with exit code 0.
- What Locust can't say: the app's CPU, memory and event loop were not observed, and the generator shared the runner with the app. The target was on the same machine, so there was no network latency: members over a network would wait longer. In the next run, watch the Node process's CPU and event-loop delay, its memory as loan records pile up, and how long catalog searches take as the number of loans grows (availability is counted from the loans).
- Locust 2.48.0 is the latest release: an upgrade would unlock nothing.
- Nothing is still marked REVIEW. The guesses confirmed with the plan are in the report's Test plan card and notes: think time 1 to 3 s, 3 searches per journey, four kinds of search, a 10-second ramp, one SLO set for two budgets, and books returned at once.

Save the answers you gave into .qa-skills.yml, so that the next run skips the questions? Nothing secret goes in it:

environments:
  - name: CI
    api_url: http://127.0.0.1:3000
    allow_load_tests: true
default_environment: CI
load:
  tool: locust
  scripts_dir: tests/load
  run_command: locust -f tests/load/locustfile.py
  profiles:
    load: { users: 50, spawn_rate: 5, duration: 2m }
  thresholds: { p95_ms: 300, error_rate_pct: 0 }
```

The example stops at this offer: no `.qa-skills.yml` was written.
