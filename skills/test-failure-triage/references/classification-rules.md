# Classification rules

How `triage.py` groups failures and hints at a cause, and how the agent decides each group from
evidence.

## Categories

| Category | Use it when | Typical evidence |
|---|---|---|
| `app` | The app does something other than what the requirement says, and the test's expectation is right | The requirement and the test agree; the app's code or answer disagrees; the failure reproduces |
| `test` | The test is wrong or fragile; the app behaves as specified | A locator that no longer matches after a harmless change; a missing wait; shared or stale test data; an expectation the requirement no longer supports |
| `environment` | Something the run needed was not there: a service, the network, the machine, the data | Connection errors, 502/503/504, DNS or TLS errors, a browser that could not start, a full disk; many unrelated tests failing the same way |
| `unknown` | The evidence does not settle it | The requirement is silent or ambiguous; the failure could not be reproduced and the logs are missing |

### Hard cases

| Situation | Decision |
|---|---|
| A label or test ID changed, and the behaviour did not | `test`: update the locator |
| A label changed, and the requirement still names the old label | `app`: the requirement is the reference |
| An assertion fails, and the requirement agrees with the test | `app` |
| An assertion fails, the requirement changed, and the test was not updated | `test` (outdated expectation) |
| An assertion fails, and no requirement covers the behaviour | `unknown`: ask the owner which side is right |
| A timeout while waiting for an element that the trace or screenshot shows arriving later | `test` (missing or short wait), unless the requirement sets a time limit the app broke, then `app` |
| The app answered 500 | `app`, unless its logs show a dependency was down, then `environment` |
| A snapshot or screenshot differs | Intended UI change: `test` (update the baseline once the owner confirms). Unintended: `app` |
| Passed on retry, or passes and fails on the same commit | Usually `test` (a race in the test) or `environment`. `app` when the race is in the app: a double submit, responses arriving out of order, a missing lock |
| App code does not compile (a run-level error) | `app` with `investigate`, naming the commit and the error. Not a bug to file: the author fixes it |
| Test code does not compile, or imports a renamed module | `test` with `fix-test` |
| Data the test needs was changed by someone else in a shared environment | `environment` for this run. Also suggest making the test create its own data |
| Login or seed data expired (a password rotated, a token or account expired) | `environment`, `ask-owner` |

## Confidence

| Level | Meaning |
|---|---|
| `high` | Reproduced, or the code and the requirement show the cause directly (a diff, a renamed element, a line that computes the wrong value) |
| `medium` | The evidence agrees, but nothing was reproduced or read at the source |
| `low` | Plausible only. A `low` app decision gets a warning: confirm it before filing |

## Evidence

Each evidence line is one fact and names its source. Good:

- "`src/loans/renew.ts:42` adds 7 days; requirement LIB-12 says a renewal adds 14."
- "Commit 3f2a1c9 renamed the button to 'Borrow this book'; the test still looks for 'Borrow'."
- "The screenshot shows the login page: the session expired before the step ran."
- "Re-ran 10 times locally against DEV: 3 failures, 7 passes."
- "All 14 failures in this run are connection errors to the same database host."

Not evidence: "The error says the expectation failed." "It looks like a bug." "Probably flaky."

## Stability across runs

`analyze` labels every test that failed or was flaky in at least one run. Only runs where the test
executed count (skipped and missing runs are ignored).

| Label | Rule |
|---|---|
| `flaky` | It both failed and passed inside one run (a retry or a repeat) in at least one run |
| `single run` | It executed in one run only |
| `consistent` | It failed in every run where it executed |
| `intermittent` | It passed and failed on the same commit, or flipped between pass and fail at least twice |
| `new failure` | It passed, then failed from some run on, and still fails in the latest run. `since` names the first failing run |
| `fixed` | It failed, then passed from some run on |

`flake_rate` is the share of executed runs that were not a clean pass (failed or flaky). It is
given for `flaky` and `intermittent` tests, and only when the test ran at least twice. `new
failure` points at the changes between the last passing run and `since`: read them first.

## Signatures: how failures are grouped

One group per signature, computed from the last failed attempt's message and stack:

1. **Environment errors** group by the error token and the host (`ECONNREFUSED 127.0.0.1:5432`),
   so one outage is one group however many tests it broke.
2. **A locator that was never found** groups by the locator expression, so one broken selector is
   one group whether the runner wrote JSON or JUnit.
3. **Everything else** groups by the error's first meaningful line plus the failing line in the
   test (`Expected: # Received: # @ src/fines.test.ts:12`), with the locator added when there is
   one.

Before comparing, numbers become `#`, and ids, times, hex values and temporary paths become
placeholders, so the same failure with different values stays one group. Digits inside names stay
(`opentest4j`).

Run-level errors (a build failure, a global setup failure) form their own groups, with `kind:
run-error`. The same error in several runs is one group.

## Hints

`analyze` attaches a hint to every group. It checks, in this order, and stops at the first match:

1. **Environment** (`medium`): network error codes (`ECONNREFUSED`, `ENOTFOUND`, `ETIMEDOUT`…),
   connection refused, `net::ERR_*`, 502/503/504, TLS certificate errors, out of disk or memory,
   a browser or driver that could not start, Docker errors, rate limits, database connection
   errors.
2. **Test** (`medium`): Playwright strict mode violations; an element never found
   (`waiting for getBy…` without `resolved to`).
3. **No category**: a build or compilation failure.
4. **Test**: Cypress or Selenium "element not found" (`medium`), detached or stale elements
   (`medium`), covered or hidden elements (`low`), setup and teardown hooks (`low`), code errors
   such as a missing module or an undefined name (`low`).
5. **No category**: snapshot and screenshot differences; test timeouts.
6. **App**: a 500 response (`medium`); any other failed assertion (`low`).

Then it adds reasons from the history: `intermittent` when every test in the group passed some of
the time (an app hint drops to `low`), `widespread` when 5 or more tests in 3 or more files failed
the same way (an environment hint rises to `high`), and `started failing in <run>` for new
failures.

A hint is where to start reading. Overrule it whenever the evidence disagrees, and write the
`reason`.

## Investigation playbook

| Hint or symptom | Read first | Decides it |
|---|---|---|
| Element never found | Grep the app source for the locator; `git log -S "<old text>"` for when it changed; the screenshot | Renamed or moved without a behaviour change: `test`. The page shows an error or a login screen: `app` or `environment`. The requirement names the old text: `app` |
| Failed assertion | The expected value against the requirement; the code that computes the value; the test data | The requirement backs the test: `app`. The requirement changed: `test`. Silent: `unknown` |
| Timeout | The trace or screenshot; the duration of the same test in passing runs (`duration_ms`) | Waiting for the wrong thing or too briefly: `test`. The app got slower than an agreed limit: `app`. The whole run was slow: `environment` |
| Connection, DNS, TLS, 5xx | Whether other tests that use the same service failed; the CI log | Widespread or infrastructure-level: `environment` |
| Setup or teardown failure | The fixture or hook that failed and what it calls | Credentials or seed data missing: `environment`. A bug in the fixture: `test` |
| Code error (`ReferenceError`, missing module) | Which file the frame points to: test code or app code; renames in `git log` | Test or helper: `test`. App code: `app` |
| Snapshot or screenshot difference | The diff attachment; recent UI changes | Intended: `test`. Unintended: `app` |
| Run-level error | The build or global setup output | Name the cause; say that tests did not run, so the counts are incomplete |

## Causes of flaky tests and the fix to suggest

| Cause | Sign | Fix |
|---|---|---|
| Missing or fixed waits | Sleeps, or reading a value before the page settles | Wait for the state itself (web-first assertions, waiting for the response) |
| Shared test data, order dependence | Fails when run with other tests or in another order; passes alone | Each test creates and cleans up its own data |
| Parallel workers colliding | Fails more with more workers | Unique data per worker, or no shared records |
| Time and dates | Fails near midnight, at month end, in another time zone | Fix the clock in the test, or compute the expectation from the same clock |
| Animations and transitions | Clicks that miss, elements covered for a moment | Wait for the element to be stable, or disable animations in tests |
| Third-party services | Timeouts or errors from a sandbox outside the team's control | Stub them at the boundary in most tests |
| Resource limits in CI | Slower and flakier in CI than locally | Fewer workers or more resources (`environment`) |
| A race in the app | Double submits, out-of-order responses, stale caches | A real bug: `app` |

Retries keep a pipeline green, but they hide all of the above. Recommend fixing the least stable
tests first, not raising the retry count.
