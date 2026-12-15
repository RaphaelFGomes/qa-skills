# Transcript: perf-k6

What running the skill on REQ-001's performance requirements looks like inside the Demo Library
project (`examples/demo-app/` is the project root, so paths below are relative to it). The project
already had a Locust load test for the same requirement, from [perf-locust](perf-locust.md); the
team also wanted the k6 version. The skill planned it and wrote the scripts, in
[tests/load/k6/](../demo-app/tests/load/k6/), with a type check in
[package.json](../demo-app/package.json). The app can't run on the machine the skill ran on, so the
run is handed to the examples workflow on GitHub Actions, which starts the app and k6 on the same
runner. This transcript stops at that hand-off: the report part of the skill (Steps 6 to 8) runs
later, on the files the CI run keeps.

## Prompt

```
/qa:perf-k6 load test for REQ-001's performance requirements: catalog search, and borrow / renew / return under the same load, on CI
```

## Step 0: settings and stack

- The skill read `references/k6.md` and `references/report-format.md` before planning.
- No `.qa-skills.yml` in the project: values come from the message, the repo, then questions.
- Existing k6 scripts: none. There's no `*.k6.ts` or `*.k6.js`, no `k6` folder, no file that
  imports `k6/http`, and no CI file calls `k6 run` (the examples workflow runs the Locust test, in
  its `perf-locust` job). The only matches for `k6` are the audit reports about the `perf-k6` skill,
  under `docs/qa/reports/skill-audits/`, and the Locust run's HTML report, whose embedded report
  code serves both tools. Neither is a k6 script.
- Another load tool: Locust. [tests/load/locustfile.py](../demo-app/tests/load/locustfile.py) and
  [tests/load/locust.conf](../demo-app/tests/load/locust.conf), written by `perf-locust`, load the
  same endpoints for the same requirement, and their report passed. The skill said so, pointed to
  `perf-locust` for that test, and asked before adding k6 (below).
- k6 on this machine:

```
$ k6 version
(eval):1: command not found: k6
```

  Exit code 127. The skill said how to install it (a package manager, a release binary, or the
  `grafana/k6` container image), installed nothing, and planned no run from here. With no version to
  read, it asked which one the scripts target.
- Type definitions: there's no `@types/k6` in `package.json`, and the project type-checks its
  TypeScript (`tsconfig.json`, `cypress/tsconfig.json`, `typescript` 7.0.2 in `devDependencies`).
  The reference sets up a type check for the k6 scripts, and asks first.
- Step 0.5, proxies: `HTTP_PROXY`, `HTTPS_PROXY` and `NO_PROXY` (and their lower-case forms) are set
  on this machine. That would matter for a run from here, but the run happens on the CI runner,
  against the app on the same runner, so no probe is planned. The CI job records which proxy
  variables are set there (names only).
- Target: the message names CI, but nothing configures it, and the skill never guesses a host.

The skill asked four questions:

```
Another load tool
The project already has a Locust load test for REQ-001: tests/load/locustfile.py and tests/load/locust.conf, written by perf-locust, and its report passed. For that test, use perf-locust. Add a k6 version as well?

1. Add the k6 version alongside, under tests/load/k6/, and leave the Locust files as they are
2. No k6: keep the Locust test only (perf-locust runs it)
```

Answer used: `Add the k6 version alongside`. The team also wants the k6 version.

```
Target
The message names CI, but no environment is configured (there is no .qa-skills.yml), and the skill never guesses a host. What is the API's base URL in CI, and are load tests allowed there?

1. http://127.0.0.1:3000: the app's default address, from README.md and server.js (HOST and PORT)
2. http://localhost:3000: from openapi.json (servers)
3. Type something else
```

Answer used (typed):

```
One environment, named "CI": API at http://127.0.0.1:3000 — the app runs inside a GitHub Actions job (Ubuntu, Node 26) on the same runner as the load generator; load tests are allowed there (throwaway in-memory app). CI exports API_URL=http://127.0.0.1:3000/ and BASE_URL=http://127.0.0.1:3000. No other environment exists.
```

```
k6 version
k6 isn't installed on this machine, so there's no version to read, and the skill doesn't install it. The run happens in CI: which k6 should the scripts and the CI job use?

1. 2.4.0, pinned: the release the skill's reference is written for (the latest stable, 2026-11-12), with TypeScript scripts, which it runs directly (Recommended)
2. A 1.x release, the line that still gets security fixes: the scripts would avoid what 2.x added
3. Type something else
```

Answer used: `2.4.0, pinned`, the release the skill's reference pins, with TypeScript scripts, the
reference's default layout.

```
Type check
The project type-checks its TypeScript, and k6 runs .ts files without checking their types. Set up a type check for the k6 scripts?

1. Yes, as the reference does: "@types/k6": "2.4.1" in devDependencies (exact; typescript 7.0.2 is already there) and a script that runs tsc --noEmit -p tests/load/k6. Nothing is installed here (Recommended)
2. No type check
```

Answer used: `Yes, as the reference does`.

The target isn't production, load tests are allowed, and it's local to the runner, so ground rule 3
doesn't apply, and a load test needs no shared-environment warning. The script reads the target
from `BASE_URL`, the reference's variable, and the run commands pass it explicitly. Nothing is
installed or upgraded on this machine: the CI job installs k6 2.4.0 and the project's dependencies.

## Step 1: the test

- Test type, from the message: `load`, one steady run.
- Scope, from the message, read against `openapi.json` and the routes in `src/app.js`:
  - catalog search, `GET /api/books` (`q`, `genre`, `available`, `sort`, `page`)
  - borrow, `POST /api/loans` with the body `{ "bookId" }`
  - renew, `POST /api/loans/{id}/renew`, and return, `POST /api/loans/{id}/return`, both with no
    body

  A journey needs a book with a copy on the shelf, which `GET /api/books?available=true` returns.
  Errors come back as `{ "error": { "code", "message" } }`.
- Authentication, from `README.md` and `openapi.json`: `POST /api/auth/login` returns a token for
  `Authorization: Bearer`. The fixed token `API_TOKEN_MEMBER` acts as `member-1` only, and 50 VUs on
  one account would run into the 3-loan limit and the one-copy rule. So each VU signs in as its own
  member.
- SLOs, from REQ-001 (Non-functional): catalog search p95 under 300 ms with no errors; borrow, renew
  and return p95 under 500 ms under the same load. No p99 or throughput target. The mindmap's
  load-test case lists borrowing, renewing and returning as three expected results, so each gets
  its own threshold.
- Load model: the skill's default is open, an arrival rate. REQ-001 counts members instead ("50
  members at the same time"), so the model goes into the profile question.
- Still open: the load profile, the data the mutating endpoints may use, and whether "no errors"
  covers the loans. The skill asked three questions:

```
Load profile
REQ-001 says 50 members at the same time but gives no rate, ramp or duration (open question 8 of the REQ-001 mindmap). The skill's default is an open model: k6 starts iterations at a fixed rate, so a slow API can't slow the offered load down. Which load should the test offer?

1. Open model, 20 iterations per second for 5 minutes: the skill's default for a load test, with the 50 load-test members as the VUs (Recommended)
2. Closed model: 50 VUs, one per member, each pausing between visits, like the Locust run (50 users, 1 to 3 s between tasks)
3. Type something else
```

Answer used (typed):

```
A "load" test, ramped, at most 2 minutes of load in total (the CI runner is a small VM shared with the app), with a rate comparable to the Locust run (about 40–50 requests per second, about 3 searches for every borrow/renew/return journey).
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
The 50 load-test members load-member-001@library.test … load-member-050@library.test exist in test mode (DEMO_TEST_MODE=1 in CI), all with the password in the environment variable DEMO_MEMBER_PASSWORD (set in CI). Each member can hold at most 3 loans and the same book can't be borrowed twice by one member, so a borrow → renew → return journey must return what it borrows. Books bk-0001 … bk-0120 exist with 1 to 4 copies each; GET /api/books?available=true lists books with a copy on the shelf.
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
Thresholds from REQ-001 as SLOs: catalog search p95 < 300 ms; borrow/renew/return p95 < 500 ms; errors 0% — expected business refusals (409 NO_COPIES_AVAILABLE when a copy is gone) must not count as errors.
```

With those answers, the skill settled the profile:

- Model: open, because the answer gives a rate. `ramping-arrival-rate` climbs from 0 to the rate,
  then holds it: the reference's load scenario, `constant-arrival-rate`, gets a ramp for that.
- One iteration is one member's visit: 3 catalog searches, then the journey, which searches once
  for a book on the shelf, then borrows, renews and returns it. That's 7 requests: 3 searches for
  every journey, as asked, and 4 searches for every 3 loan requests, as in the Locust run.
- Rate: 6 iterations per second, so 42 requests per second, close to the Locust run's 42.5.
  "Ramped" comes with no length, so the ramp is 10 s, the Locust run's (50 users at 5 per second),
  then 110 s at the rate: 2 minutes in total. That's about 690 iterations and 4,830 requests, plus
  one sign-in per VU (an estimate from the plan, not a measurement).
- VUs: the skill sizes `preAllocatedVUs` as rate × latency × 2. The
  [Locust run](../demo-app/docs/qa/reports/perf-locust-2026-12-14.html) on the same kind of runner
  measured p95 4 ms for searches and 1 ms for borrowing, renewing and returning, so an iteration
  takes a few hundredths of a second and one VU would do. Here each VU is one member, though (VU n
  signs in as `load-member-00n`), so that REQ-001's 50 members take part: `preAllocatedVUs` and
  `maxVUs` are both 50, the number of members. That leaves room for iterations of up to about 8 s
  before k6 drops any.
- Errors: `http_req_failed` must stay at 0 and every check must pass. k6 decides a failed request
  by its status alone, so only the borrow request treats a 409 as expected, and its check tells
  `NO_COPIES_AVAILABLE` from any other code.

## Steps 2 and 3: plan and preview

Greenfield, so the skill used the reference's layout under the default `tests/load/k6/`:
`api-load.ts`, `profiles.ts` and `tsconfig.json`, next to the Locust files, which stay as they are.
TypeScript, because the project uses it and k6 2.4 runs `.ts` files directly. Nothing had been
written when the skill showed this preview:

````
## Load test plan — REQ-001: catalog search, and borrow, renew and return under the same load   (k6 2.4.0, in CI)

| | |
|---|---|
| Test type | load |
| Target | CI (http://127.0.0.1:3000) — source: your answer |
| Protected? | No: load tests allowed (your answer). The app runs in memory on the CI runner itself and is thrown away after the job: not shared, not production |
| Endpoints | One iteration = one member's visit: 3 × GET /api/books (catalog search), then the journey: GET /api/books?available=true&genre=…, POST /api/loans, POST /api/loans/{id}/renew, POST /api/loans/{id}/return · POST /api/auth/login on each VU's first iteration |
| Model and profile | open · ramping-arrival-rate from 0 to 6 iterations/s over 10 s, then 6/s for 110 s · 2 min in total · 7 requests per iteration: 42 requests/s at 6/s, about 4,830 requests plus one sign-in per VU · preAllocatedVUs 50, maxVUs 50: one VU per load-test member <!-- REVIEW --> |
| Stop rule | None: one steady run |
| SLOs (thresholds) | GET /api/books p95 < 300 ms · POST /api/loans, POST /api/loans/{id}/renew and POST /api/loans/{id}/return p95 < 500 ms each · errors 0 % (http_req_failed rate<=0) · checks 100 % (REQ-001; no p99 or throughput target; p(99) is still measured) |
| Report SLOs | p95 ≤ 300 ms over the whole run, errors 0 %: the report judges with one p95 <!-- REVIEW --> |
| Not errors | 409 NO_COPIES_AVAILABLE on POST /api/loans: another member took the last copy since the search (your answer). Any other refusal counts as an error: the journey never causes one |
| Auth | Bearer token per member from POST /api/auth/login; password from $DEMO_MEMBER_PASSWORD (set here? no; set in CI by the workflow; never printed) |
| Generator | 1 k6 process, on the same runner as the app. VU estimate (rate × latency × 2): about 1; 50 VUs leave room for iterations of up to about 8 s before k6 drops any |
| Estimated duration | 2 min, plus up to 30 s only if an iteration is still running at the end (k6's default gracefulStop); the smoke run adds 10 s |

### Mutating endpoints
| Endpoint | Changes | Data |
|---|---|---|
| POST /api/auth/login | a session per member | VU n signs in as load-member-00n@library.test (n = 1 to 50); password from $DEMO_MEMBER_PASSWORD |
| POST /api/loans | takes a copy off the shelf | { "bookId" } of a book from GET /api/books?available=true&genre=<random genre> that the member doesn't have |
| POST /api/loans/{id}/renew | due date + 14 days | the loan just made |
| POST /api/loans/{id}/return | puts the copy back; no fine (returned the day it was borrowed) | the loan just made; a failed return is retried by the member's next journey |

### Files
| File | New / Edit | What |
|---|---|---|
| tests/load/k6/api-load.ts | New | The visit (default function): sign-in on the VU's first iteration, 3 searches, then borrow, renew and return; a name tag per endpoint (one report row and one threshold each); checks on the status and the field each step needs; setup() stops the run when DEMO_MEMBER_PASSWORD is missing |
| tests/load/k6/profiles.ts | New | The reference's scenarios per test type, driven by -e variables, plus a RAMP for load and soak runs (ramping-arrival-rate); REQ-001's thresholds per endpoint; summaryTrendStats with p(99); defaults that stay within this plan: 6/s, 2 min, 50 VUs |
| tests/load/k6/tsconfig.json | New | The reference's, for type-checking only: k6 ignores it |
| package.json | Edit | devDependencies: "@types/k6": "2.4.1" (exact; typescript 7.0.2 is already there). scripts: "typecheck:k6": "tsc --noEmit -p tests/load/k6" |

Install (in CI, not run here): k6 2.4.0; npm install for @types/k6 and typescript.
Checks once written, no request sent: npm run typecheck:k6; k6 inspect with the run's settings.

### Run commands (not run yet)
```
k6 run tests/load/k6/api-load.ts \
  -e BASE_URL=http://127.0.0.1:3000 -e TEST_TYPE=load -e RATE=6 -e RAMP=10s -e DURATION=110s \
  -e PRE_VUS=50 -e MAX_VUS=50 -e SLO_SEARCH_P95_MS=300 -e SLO_LOANS_P95_MS=500 -e SLO_ERROR_RATE=0 \
  --summary-export "$OUT/load-r6.json" --out json="$OUT/load-r6.points.json.gz"
```
$OUT = a new mktemp -d folder: load-r6.json (the summary), load-r6.points.json.gz (the points: per-endpoint rows, errors, timeline).

### Needs your review
- Model: an open model at a fixed rate, as your answer asks, not 50 users with think time like the Locust run: k6 keeps the pace even if the API slows down. REQ-001's 50 members are the VU pool, one VU per member. <!-- REVIEW -->
- Rate and ramp: 6 iterations per second (42 requests per second, close to the Locust run's 42.5). "Ramped" gives no length: 10 s, like the Locust run's 50 users at 5 per second, then 110 s at the rate. <!-- REVIEW -->
- Mix: 3 catalog searches for each journey. The journey also searches once for a book on the shelf, so there are 4 searches for every 3 loan requests, as in the Locust run. <!-- REVIEW -->
- Searches: each picks one of four kinds at random, all reported as one row, GET /api/books: a word of a title or an author's last name (data/books.json), a genre with a sort order, available books only with a sort order, or a catalog page (1 to 6). The same four as the Locust run. <!-- REVIEW -->
- Two budgets: k6's thresholds judge each endpoint against its own REQ-001 budget, but the report's verdict uses one p95 SLO, so it applies the stricter 300 ms to the whole run and to every endpoint. That never passes what REQ-001 fails, but a borrow, renew or return row between 300 and 500 ms would still be within REQ-001, and within its threshold: the report's notes will say so. REQ-001 says "under 300 ms": the thresholds use <, while the report counts exactly 300 ms as within. <!-- REVIEW -->
- k6 decides a failed request by its status only. On POST /api/loans alone, every 409 is an expected response; its check fails any 409 other than NO_COPIES_AVAILABLE, and the checks threshold (100 %) then fails the run. Such a 409 would show as a failed check, not in the error rate. <!-- REVIEW -->
- Each journey returns its book right after renewing it, so few copies are on loan at any moment, unlike a real library. <!-- REVIEW -->
````

The skill then asked:

```
Load test plan
Does the plan look right? Confirming writes the three files under tests/load/k6/ and the package.json change. It does not start the test.

1. Looks good: write the files
2. Edit something: tell me what to change
```

Answer used: `Looks good`.

## Step 4: files written

The skill wrote the files of the preview, without the REVIEW markers:

- [tests/load/k6/api-load.ts](../demo-app/tests/load/k6/api-load.ts)
- [tests/load/k6/profiles.ts](../demo-app/tests/load/k6/profiles.ts)
- [tests/load/k6/tsconfig.json](../demo-app/tests/load/k6/tsconfig.json), the reference's, unchanged
- [package.json](../demo-app/package.json), two lines added:

```diff
     "test:api": "playwright test --project=api",
+    "typecheck:k6": "tsc --noEmit -p tests/load/k6",
     "cy:open": "cypress open",
@@
     "@playwright/test": "1.66.0",
+    "@types/k6": "2.4.1",
     "@types/node": "26.6.12",
```

That's what `npm install --save-dev --save-exact @types/k6@2.4.1` writes to `package.json`; the
install itself isn't run here. The project keeps no lockfile, and the CI job installs the
dependencies.

Then come the skill's two checks, which send no request: `npm run typecheck:k6`, and `k6 inspect`
on the script with the run's settings. Neither can run on this machine: the project's dependencies
aren't installed here, and neither is k6. Both are the CI job's first commands, before any load,
and a failure there is reported as a failure.

Checks that could run here, which don't replace those two:

- `node --check` with Node 26.5.0, which strips the types, parsed both `.ts` files: exit code 0 for
  each.
- A TypeScript 6.0.3 compiler already on this machine (the project's `typescript` 7.0.2 is the one
  CI uses) type-checked the three files against the published `@types/k6` 2.4.1, unpacked into a
  temporary folder outside the project: no errors. In a scratch copy with a misspelt property, it
  reported the error, so it did read the k6 types. It also showed that `open()` resolves to k6's
  declaration, which returns the file as a string, and not to the browser's `open()` from the
  default DOM library.
- Two behaviours the files rely on were read in the k6 2.4.0 sources rather than tried. `k6 inspect`
  doesn't pass the shell's environment variables to the script, while `k6 run` does: so inspect gets
  the run's `-e` settings, and the password check is in `setup()`, which inspect doesn't run. And k6
  cuts a threshold key at its first `{`, and the tag at its first `:`, so
  `http_req_duration{name:POST /api/loans/{id}/renew}` names the renew endpoint.

## Step 5: confirm the run

```
Run the load test
Target: CI, http://127.0.0.1:3000, the app on the CI runner itself. Open model: from 0 to 6 iterations per second over 10 s, then 6 per second for 110 s (7 requests each, about 42 requests per second): 2 minutes in total, then up to 30 s for iterations under way to finish. 50 VUs, one per load-test member. Mutating endpoints: POST /api/auth/login, POST /api/loans, POST /api/loans/{id}/renew and POST /api/loans/{id}/return, as the 50 load-test members.
This will send real traffic to http://127.0.0.1:3000.

1. Run now
2. Smoke run first: 1 iteration per second, 10 seconds, to prove the script and the connection
3. Not now
```

Answer used: `Smoke run first`.

The run was handed to CI at this point. The app can't run on the machine the skill ran on, so no
request was sent from here and nothing was measured. A `perf-k6` job in the examples workflow runs
the commands below on one runner, from `examples/demo-app`, with the app started in test mode
(`DEMO_TEST_MODE=1`) and k6 2.4.0 installed by `grafana/setup-k6-action`:

```
npm install                                        # @types/k6 and typescript, for the type check
OUT="$(mktemp -d)"                                 # the raw-files folder, kept as the job's results
npm run typecheck:k6
k6 inspect --execution-requirements \
  -e BASE_URL=http://127.0.0.1:3000 -e TEST_TYPE=load -e RATE=6 -e RAMP=10s -e DURATION=110s \
  -e PRE_VUS=50 -e MAX_VUS=50 -e SLO_SEARCH_P95_MS=300 -e SLO_LOANS_P95_MS=500 -e SLO_ERROR_RATE=0 \
  tests/load/k6/api-load.ts
k6 run tests/load/k6/api-load.ts \
  -e BASE_URL=http://127.0.0.1:3000 -e TEST_TYPE=load -e RATE=1 -e DURATION=10s \
  -e PRE_VUS=50 -e MAX_VUS=50 -e SLO_SEARCH_P95_MS=300 -e SLO_LOANS_P95_MS=500 -e SLO_ERROR_RATE=0 \
  --summary-export "$OUT/smoke-r1.json" --out json="$OUT/smoke-r1.points.json.gz"
# only if the smoke run exits 0:
k6 run tests/load/k6/api-load.ts \
  -e BASE_URL=http://127.0.0.1:3000 -e TEST_TYPE=load -e RATE=6 -e RAMP=10s -e DURATION=110s \
  -e PRE_VUS=50 -e MAX_VUS=50 -e SLO_SEARCH_P95_MS=300 -e SLO_LOANS_P95_MS=500 -e SLO_ERROR_RATE=0 \
  --summary-export "$OUT/load-r6.json" --out json="$OUT/load-r6.points.json.gz"
```

`DEMO_MEMBER_PASSWORD` comes from the job's environment, never from a command line. The smoke run is
the reference's: 1 iteration per second for 10 seconds, with no ramp, and the same pool of 50 VUs.
k6 exits with code 99 when a threshold fails: that's a result, not a crash, and a run is valid when
its summary file exists. Other non-zero codes (104 invalid configuration, 107 a script exception,
108 aborted by the script) are real errors. Steps 6 to 8 run later, on the files the job keeps: the
summary and points files of each run, its log and exit code, the inspect output, the type-check log
and the versions used. They are added to this transcript once the run has happened.
