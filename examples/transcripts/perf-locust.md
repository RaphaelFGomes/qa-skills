# Transcript: perf-locust

What running the skill on REQ-001's performance requirements looks like inside the Demo Library
project (`examples/demo-app/` is the project root, so paths below are relative to it). The skill
planned the load test and wrote the scripts, in [tests/load/](../demo-app/tests/load/). The app
can't run on the machine the skill ran on, so the run itself is handed to the examples workflow on
GitHub Actions, which starts the app and the load generator on the same runner. The report (Steps 6
to 8 of the skill) comes later, from the CSV files that run writes. Nothing below was measured.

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
when its `_stats.csv` file exists. Steps 6 to 8 come later, from the files the job keeps: the
`plan.json`, the parser, the diagnosis shown before anything is written, and the report at
`docs/qa/reports/perf-locust-<date>.html`.
