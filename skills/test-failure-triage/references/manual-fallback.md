# Manual fallback (no Python 3)

Use this only when `python3` is missing or the scripts cannot be found. Tell the user that you
did, because grouping and counting now depend on reading by hand. Write a Markdown report instead
of HTML.

## 1. Read the result files

| Format | Where the failures are |
|---|---|
| JUnit XML | `<testcase>` elements with a `<failure>` or `<error>` child (its `message` attribute and text). `<skipped>` means not run. Surefire's `<flakyFailure>` means it failed, then passed on a rerun |
| Playwright JSON | `suites[].specs[].tests[]` with `status` `unexpected` (failed) or `flaky` (passed on retry). Each `results[]` entry is one attempt, with `error.message` and `error.location` |
| Jest or Vitest JSON | `testResults[].assertionResults[]` with `status: "failed"` and `failureMessages`. A file with `status: "failed"` and no failed assertion could not run: read its `message` |
| `go test -json` | Lines with `"Action":"fail"` and a `Test` field. The `"Action":"output"` lines of the same test hold the message. `build-fail` lines are build errors |
| .NET TRX | `UnitTestResult` elements with `outcome="Failed"`, and their `Output/ErrorInfo/Message` and `StackTrace` |

For each failed test, note: its file and name, the outcome (failed, or flaky when it also passed
in the same run), the first lines of the error, and the failing line when the stack shows it.
Remove secrets as you go: authorization headers, tokens, cookies, passwords.

## 2. Group by signature

Put two failures in the same group when:

1. both are connection or infrastructure errors (`ECONNREFUSED`, DNS, TLS, 502/503/504) to the same
   host; or
2. both wait for the same locator that was never found; or
3. their first error lines are the same once numbers, ids and times are ignored, **and** they fail
   at the same line of the same test file.

Name the groups G1, G2, … in this order: groups in the latest run first, then probable app bugs,
undecided, environment, test problems, then by the number of tests.

## 3. Stability, with several runs

For each failing test, write its outcome per run, oldest first, then apply the rules in
`classification-rules.md` ("Stability across runs"): `flaky`, `single run`, `consistent`,
`intermittent`, `new failure`, `fixed`. Flake rate, only with two or more runs: the runs that were
not a clean pass, divided by the runs where the test executed, as a percentage.

## 4. Decide each group

Follow SKILL.md Step 4 and the rules in `classification-rules.md`. The decision fields are the same
as in `triage-schema.md`.

## 5. Counts, headline and verdict

- Failing tests: the tests whose outcome in the latest run is failed. Retry-only: those whose
  outcome is flaky.
- Per category, over the groups in the latest run: the number of groups and of distinct tests.
- Headline: "N failing tests in the latest run (<label>), and K passed only on retry: A probable
  app bugs, T test problems, E environment problems, U groups to investigate." Leave out the parts
  that are zero.
- Verdict: **Action needed** when there is a probable app bug, a group to investigate, or a
  run-level error. **Some failures** when there are only test or environment problems, or flaky
  tests. **All clear** otherwise.

## 6. Markdown report

```markdown
# Test failure triage: <project>, <latest run>
<date> - <N> runs read - <files and formats> - results from <commit or date>

**<verdict>**: <headline>

<two to four plain sentences: what fails because of the app, the tests, the environment>

## What to do next
- File as bugs (bug-report): <group: test, failing line>
- Fix in the tests: <group: action>
- Environment: <group: action>
- Investigate: <group: action>

## Failures in the latest run, by cause
### G1 - <category> (<confidence>)
<signature> - <tests> tests - runs: <labels> - <stability>
Why: <evidence, one bullet per fact>
Next step: <next step>: <action>
Example: <the error's first lines>

## Flaky and intermittent tests
| Test | Where | Stability | Rate | Runs |

## Appendix
Runs and files read, notes, warnings. "Triaged by hand: no script was available."
```
