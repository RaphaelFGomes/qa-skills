# Transcript: release-readiness

What running the skill on REQ-001 looks like inside the Demo Library project (`examples/demo-app/`
is the project root, so paths below are relative to it). The skill runs nothing. It reads the
evidence the other examples left behind: the mindmap, the results of the newest CI run on `main`
([run 50399159798](https://github.com/RaphaelFGomes/qa-skills/actions/runs/50399159798), #23,
commit 3fe3a1d), the tracker, and the performance and coverage reports. Then it checks that
evidence against the QA Definition of Done. Its verdict is **Not ready**. Every [E2E] and [API] case
is automated or has a reason, all 59 traced tests passed in CI, the tracker has no bug, and every
performance report passed. Three items are not met: five cases have no recorded result, the coverage
report is under its bar, and the mindmap still lists 8 open questions. No sign-off is recorded. It
wrote [docs/qa/req-001/req-001-readiness.html](../demo-app/docs/qa/req-001/req-001-readiness.html)
and [docs/qa/req-001/req-001-readiness.md](../demo-app/docs/qa/req-001/req-001-readiness.md).

## Prompt

```
/qa:release-readiness REQ-001
```

## Step 0: settings and scope

- The skill read `SKILL.md`, then `references/dod-checks.md`, `references/results-schema.md`,
  `references/tracker-queries.md` and `references/evidence-schema.md` when its steps pointed to
  them. `references/manual-fallback.md` wasn't needed: Python 3 and the bundled scripts were there.
- `.qa-skills.yml` (written by qa-setup) gives `project.name: Demo Library`, and a tracker: GitHub
  Issues, project `RaphaelFGomes/qa-skills`, `how: manual`. It has no `paths.artifacts`, no
  `test_results`, no `readiness`, no `bug_report` and no `test_management` keys. So the defaults
  apply: the mindmap and the report live in `docs/qa/req-001/`, and the reports folder is
  `docs/qa/reports/`. The checklist is the default eight items. Bugs block at Critical and Major
  (the script's default, since no severity scale is configured). Evidence goes stale after 14
  days, and every tag except `[UNIT]` is in scope.
- Scope: one requirement, `REQ-001`, slug `req-001`.
- `generated_at`: the session's date, 2026-12-30.

## Step 1: gather the evidence

### Mindmap

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/readiness.py" cases "docs/qa/req-001/req-001-mindmap.txt"
```

The output, shortened:

```json
{
  "ok": true,
  "id": "REQ-001",
  "title": "Borrow, renew and return books",
  "by_tag": { "E2E": 13, "API": 31, "E2E-COSTLY": 1, "UNIT": 2, "MANUAL": 2 },
  "include": ["E2E", "API", "E2E-COSTLY", "MANUAL"],
  "perf_applicable": true,
  "open_questions": ["The API description (openapi.json) checks staff, fines, ...", "... 8 in all"],
  "warnings": []
}
```

There are 49 cases, numbered #1 to #49, and 47 are in scope (the two `[UNIT]` cases, #27 and #36,
are not). The `Open questions` branch lists 8 questions. Three of the eight Non-functional items are
about performance (#42 and #43 are response times under load, #44 is Core Web Vitals), so the
performance item applies.

### Automated results

No `test_results` keys are set. The repository has two workflows. `examples.yml` starts the Demo
Library and runs its suites, and `examples/README.md` says that everything that needs the app runs
there. `validate.yml` checks the skills and tests their scripts, but runs no app test. The skill
asked:

```
CI run
No test_results.ci_workflow or ci_artifact is set. Two workflows exist: examples.yml starts the Demo Library and runs its suites; validate.yml checks the skills and tests their scripts, but runs no app test. Which run holds REQ-001's results?

1. examples.yml on main, its newest completed run (#23, commit 3fe3a1d, 2026-12-18, success), with its six test-result artifacts: e2e-playwright, api-playwright, e2e-cypress, api-cypress, e2e-selenium-python, e2e-selenium-java (Recommended)
2. Another run or branch
3. Type something else
```

Answer used: `1`. `main` is the branch the examples ship from, and `examples/README.md` names this
workflow as the place the suites run.

```
$ gh run list --repo RaphaelFGomes/qa-skills --workflow examples.yml --branch main --status completed --limit 5 --json databaseId,number,headSha,conclusion,createdAt,url
[{"conclusion":"success","createdAt":"2026-12-18T22:11:40Z","databaseId":50399159798,"headSha":"3fe3a1d7369323e1064d552fcce1254621b83669","number":23,"url":"https://github.com/RaphaelFGomes/qa-skills/actions/runs/50399159798"},
 {"conclusion":"success","createdAt":"2026-12-15T15:19:16Z","databaseId":49574258379,"headSha":"8dd393fa89c72027283450c442e09b6c2d10e902","number":22,"url":"https://github.com/RaphaelFGomes/qa-skills/actions/runs/49574258379"}]
```

The demo app hasn't changed since that commit (`git diff --stat 3fe3a1d HEAD -- examples/demo-app`
prints nothing), so run #23 tested the code as it is today.

**The download, and its stand-in.** `gh run download 50399159798 --name e2e-playwright --dir
<tmpdir>/ci-50399159798/e2e-playwright` failed with `Forbidden` for all six artifacts. GitHub
redirects artifact downloads to its storage host, and the network sandbox of the machine where
the skill ran refuses that host. The workflow's last job, `publish-results`, downloads every
artifact of the run and pushes them, unchanged, to the `examples-data` branch. Its only commit is
3b46ce8, `Example results: run 50399159798 (main, 3fe3a1d)`, and its `run.json` repeats the run id,
the commit and the branch. The skill read the six artifacts' result files from that commit through
the GitHub API (`gh api repos/RaphaelFGomes/qa-skills/git/blobs/<sha>`, one call per file). Each
artifact went into a new, empty folder of its own under `<tmpdir>/ci-50399159798/`:

| Artifact | Result files |
|---|---|
| `e2e-playwright` | `test-results/results.json` (Playwright JSON) |
| `api-playwright` | `test-results/results.json` (Playwright JSON) |
| `e2e-cypress` | `results/junit-*.xml`, 6 files |
| `api-cypress` | `junit/junit-*.xml`, 7 files |
| `e2e-selenium-python` | `test-results/junit.xml` |
| `e2e-selenium-java` | `surefire-reports/TEST-*.xml`, 7 files |

They were parsed as one CI run. The scripts ran with Python's isolated mode (`python3 -I`), because
they read downloaded files.

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/parse_results.py" <tmpdir>/ci-50399159798/e2e-playwright <tmpdir>/ci-50399159798/api-playwright <tmpdir>/ci-50399159798/e2e-cypress <tmpdir>/ci-50399159798/api-cypress <tmpdir>/ci-50399159798/e2e-selenium-python <tmpdir>/ci-50399159798/e2e-selenium-java --source ci --label "CI #23" --commit 3fe3a1d --branch main --url https://github.com/RaphaelFGomes/qa-skills/actions/runs/50399159798 --started-at 2026-12-18T22:11:40Z --out <tmpdir>/readiness-req-001/runs.json
```

The summary, shortened:

```json
{
  "schema": "test-results/1",
  "runs": [
    { "label": "CI #23", "source": "ci", "started_at": "2026-12-18T22:11:40Z",
      "tests": 154, "passed": 154, "failed": 0, "flaky": 0, "skipped": 0, "errors": 0,
      "files": ["23 files: 2 playwright-json (27 and 34 tests), 21 junit-xml"] }
  ],
  "skipped_files": [],
  "warnings": []
}
```

The 154 tests are: 27 Playwright E2E (25 tests and 2 sign-in set-up steps), 34 Playwright API,
19 Cypress E2E, 35 Cypress API, 18 Selenium Python and 21 Selenium Java runs. Playwright tests
get ids such as `test/e2e/loans/01-borrow.spec.ts::Loans - Borrow › 1 - borrows a book from the
catalog: … [chromium]`. JUnit tests get `classname::name` ids. Cypress's JUnit reporter puts the test
title in `classname`, so its ids read `<title>::<describe> <title>`.

**Local results: none.** The machine where the skill ran can't start the app (`listen EPERM`),
which is why every suite runs in CI. `test_results.paths` isn't set, and the project holds no result
file: `test-results/`, `playwright-report/` and `cypress/results/` are git-ignored and absent.

### Manual results

```
Manual results
No test_management settings are set. test-suite-export wrote REQ-001's 47 cases for TestRail as files (docs/qa/req-001/req-001-test-cases.csv, .md and .json). Where are their results?

1. An export from the tool (CSV or JSON): give me the file
2. Tell me the results
3. None recorded yet
4. Type something else
```

Answer used: `None recorded yet`. The test-suite-export run created nothing in TestRail (its report
says `Created in TestRail: not created ... files only`), and no execution is recorded anywhere in
the repo. The evidence has no `manual_results`, so the two `[MANUAL]` cases (#47 and #48) have no
result.

### Defects

`tracker.how` is `manual`. The comment qa-setup wrote next to it says why: `no tracker MCP tools, no
gh`. gh is installed and logged in now (the `gh run list` above worked), so the skill proposed the
CLI path, read-only:

```
Defect query
tracker.how is manual in .qa-skills.yml (qa-setup found no gh then), but gh is installed and logged in now. Run this read-only search for REQ-001's bugs, open and closed? It finds issues that name REQ-001 in the title or the body, where bug-report puts the requirement.

gh issue list --repo RaphaelFGomes/qa-skills --search "REQ-001" --state all --limit 200 --json number,title,state,stateReason,labels,url,body,closedAt

1. Run it (Recommended)
2. Change the query
3. I'll paste the list myself
```

Answer used: `Run it`.

```
$ gh issue list --repo RaphaelFGomes/qa-skills --search "REQ-001" --state all --limit 200 --json number,title,state,stateReason,labels,url,body,closedAt
[]
```

The result is not truncated: the same command without `--search` lists 0 issues, so the repository
has no issue at all, open or closed. The query, `gh CLI` as its source, the date 2026-12-30 and an
empty list went into the evidence.

**The bug that was never filed.** bug-report's example saved one bug for REQ-001,
`docs/qa/bugs/on-time-badge-contrast-bug.md`, on the manual path. The file says `Not filed yet`, so
the query can't find it. What the repo records about it:

- `SEVERITY: Minor`, in the bug's body.
- It was found on 2026-12-14, in CI run 49188964641 (#9, commit a0f4fa1). The WCAG scan of My loans
  failed there. That scan is one of case #46's traced tests.
- Commit 58a4862 (2026-12-14), `Demo app: fix the colour contrast of the "On time" badge and
  messages`, changed the badge colours and names the bug file.
- [CI #11](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49267768405), on that commit:
  every job succeeded, including `e2e-playwright`. That job fails on any failed test (`set -o
  pipefail` on `playwright test`), and `failOnFlakyTests` fails it on any test that passed only on
  retry. Its result files can't be read today: only the newest run's results are on
  `examples-data`, and artifact downloads are blocked here.
- In CI #23, the traced scan of My loans passed.

```
Unfiled bug
The query found no issue, but bug-report saved one for REQ-001 without filing it: docs/qa/bugs/on-time-badge-contrast-bug.md, "On time" badge fails WCAG 2.2 AA colour contrast, SEVERITY: Minor. Commit 58a4862 changed the badge colours, the e2e-playwright job passed in CI #11 on that commit, and case #46's scan of My loans passed in CI #23. The defect list takes bugs with a tracker state (open or closed), and this one has none. How should it count?

1. Leave it out of the defect list, and say so in the report's notes (Recommended)
2. File it first (this skill never creates issues), then run the query again
3. Type something else
```

Answer used: `Leave it out of the defect list, and say so in the report's notes`. Nothing in the
examples is filed in a tracker: bug-report's run handed over the text and stopped. So the bug has no
tracker id or state to record. Had it been in the list, the passing traced test in CI #11, after
the fix, is the kind of record `tracker-queries.md` accepts as a re-test. As a Minor bug it wouldn't
block either way.

### Performance

Five reports in `docs/qa/reports/` cover REQ-001. The pages draw their verdicts with JavaScript and
there is no browser here, so the skill read the data each report embeds:

| Report | Date | As the report writes it | Recorded as |
|---|---|---|---|
| `perf-k6-2026-12-15.html` | 2026-12-15 | Verdict: pass. "Within its SLOs at this load, with headroom." p95 3.2 ms against an SLO of 300 ms, error rate 0.00%, k6 thresholds 6 of 6 | `pass` |
| `perf-locust-2026-12-14.html` | 2026-12-14 | Verdict: pass. The same headline, p95 4.0 ms | Left out: perf-k6's run of the same load test is newer |
| `perf-ui-2026-12-14-catalog.html` | 2026-12-14 | "Diagnosis: page load is within every budget". "All 4 budgeted metrics are inside their budget in this lab run." | `pass` |
| `perf-ui-2026-12-14-catalog-search.html` | 2026-12-14 | The same | `pass` |
| `perf-ui-2026-12-14-my-loans.html` | 2026-12-14 | The same | `pass` |

perf-ui measured LCP, CLS, FCP and TTFB. INP isn't in its reports, and their caveat says why: it
needs a measured interaction. So case #44's third threshold (INP 200 ms or less) was not measured.
The mapping rule still turns "every budgeted metric good" into `pass`, so the INP gap goes in the
evidence notes.

### Coverage

`coverage-report-2026-12-14.html` covers the whole repository, with figures from CI run
49189750825. It says `At risk (1 area not measured)`, and for the server code: "lines coverage
77.75% is below the 80% bar. The bar is a stated default, not a project rule." `At risk` is `fail`
by the rule. No `diff` report exists, so this one is used, and the notes say it isn't diff-scoped.

### Sign-off

```
Sign-off
I found no record of the stakeholder signing off REQ-001's test cases: nothing in docs/, the requirement or the mindmap, and the tracker has no issue. Who signed them off, when, and where is it recorded?

1. It isn't signed off, or it isn't recorded
2. Type who, when and where
```

Answer used: `It isn't signed off, or it isn't recorded`. The repo records no sign-off. The evidence
has no `signoff`, so the item has no evidence.

The default checklist has no `check: manual` items. Nobody gave a waiver or a "does not apply", so
the evidence has none.

## Step 2: trace cases to tests

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/readiness.py" suggest "docs/qa/req-001/req-001-mindmap.txt" "<tmpdir>/readiness-req-001/runs.json" --tags E2E,API --top 3
```

It gave three candidates for each of the 44 [E2E] and [API] cases, from 154 tests. They are
word-overlap guesses, and several were wrong. For #3, #23, #24, #29 and #31, no test that proves the
case made the top three. For #3, the top candidate was the `ALREADY_BORROWED` refusal, and for #23
it was the 401 test.

The skill read the 7 Playwright E2E specs and the 7 Playwright API specs with their data files.
Then it matched each case to the tests that drive its flow and assert its expected results. The
traces point at the Playwright suites, because `.qa-skills.yml` names Playwright for both E2E and
API. The Cypress and Selenium suites mirror them (test-pyramid recorded them as mirrors). Their 93
tests passed in the same run, so tracing them too would change no status. The two sign-in set-up
steps prove no case.

| Spec | Cases it proves |
|---|---|
| `test/e2e/loans/01-borrow.spec.ts` | #1 (test 1), #2 (test 2), #18 (test 3, three rows), #26 (test 4, `@costly`) |
| `test/e2e/loans/02-availability.spec.ts` | #4 (tests 1 and 2), medium confidence |
| `test/e2e/loans/03-renew.spec.ts` | #6 (test 1), #30 (test 2, two rows) |
| `test/e2e/loans/04-return-and-fines.spec.ts` | #9 (test 1), #12 (test 2) |
| `test/e2e/loans/05-my-loans.spec.ts` | #14 (test 1), #15 (test 2) |
| `test/e2e/accessibility/01-keyboard.spec.ts` | #45 (test 1 on three pages, and test 2) |
| `test/e2e/accessibility/02-wcag-scan.spec.ts` | #46 (tests 1 to 3, six scans) |
| `test/api/loans/01-borrow.spec.ts` | #3, #19, #20, #21, #22, #23, #24, #25 (tests 1 to 8) |
| `test/api/loans/02-availability.spec.ts` | #5, #28, #29 (tests 1 to 3) |
| `test/api/loans/03-renew.spec.ts` | #7 and #8 (test 1, two rows), #31 and #32 (test 2, two rows) |
| `test/api/loans/04-return-and-fines.spec.ts` | #10, #11 (two rows), #33 (three rows), #34, #35 (tests 1 to 5) |
| `test/api/loans/05-fines-block.spec.ts` | #13, #37 (two rows), #38, #39, #40, #41 (tests 1 to 6) |
| `test/api/loans/06-my-loans.spec.ts` | #16 (test 1), #17 (test 2, two rows) |
| `test/api/loans/07-loan-access.spec.ts` | #49 (test 1) |

That is 42 cases traced to 59 tests: every Playwright E2E test except the two set-up steps, and
every Playwright API test. 41 traces are high confidence. #4 is medium: test 2 checks "2 of 3
available" after a borrow and "3 of 3 available" after the return, on the catalog and the book's
page. But test 1 checks the "N of M available" text on the first catalog page only, 20 of 120
books, and the case says every book.

Three [E2E] and [API] cases have no functional test:

```
Cases without a test
3 [E2E] and [API] cases have no functional test in CI #23:
#42 [API] catalog search under 300 ms at the 95th percentile with 50 members
#43 [API] borrowing, renewing and returning under 500 ms at the 95th percentile with 50 members
#44 [E2E] the catalog and My loans meet the 'good' Core Web Vitals thresholds on a desktop browser
The mindmap's Strategy 4 measures response times with a load test and Core Web Vitals in a desktop browser, apart from the functional suites. Are they not automated on purpose, or is the automation missing?

1. Not automated on purpose: #42 and #43 are measured by the load test (perf-k6, perf-locust), #44 by perf-ui (Recommended)
2. Missing: leave them untraced
3. Type something else
```

Answer used: `1`. It comes from the mindmap's Strategy 4. api-playwright and e2e-playwright also
listed these cases under "Not automated here", for that reason. The two `[MANUAL]` cases have no
test, so they get no trace entry.

## Step 3: the evidence file

The skill wrote `<tmpdir>/readiness-req-001/evidence.json` (the scratch folder was
`/tmp/readiness-req-001/`). Shortened:

```json
{
  "schema": "readiness/1",
  "generated_at": "2026-12-30",
  "scope": "requirement",
  "project": "Demo Library",
  "notes": ["… 7 notes: the CI run and its stand-in, no local results, no manual results, the unfiled bug, perf-locust and INP, the coverage scope, the open questions answered elsewhere"],
  "requirements": [
    {
      "id": "REQ-001",
      "title": "Borrow, renew and return books",
      "slug": "req-001",
      "mindmap": "docs/qa/req-001/req-001-mindmap.txt",
      "results": "/tmp/readiness-req-001/runs.json",
      "trace": [
        { "case": 4,
          "tests": ["test/e2e/loans/02-availability.spec.ts::Loans - Availability › 1 - shows for every book on the catalog how many copies are on the shelf out of the total",
                    "test/e2e/loans/02-availability.spec.ts::Loans - Availability › 2 - shows one copy fewer after a borrow and every copy again after the return, on the catalog and the book's page"],
          "basis": "test 2 asserts '2 of 3' after a borrow and '3 of 3' after the return, on the catalog and the book's page; test 1 checks the 'N of M available' text on the first catalog page only (20 of 120 books), not on every book",
          "confidence": "medium" },
        { "case": 42, "not_automated": "Measured by the load test, apart from the functional suites (mindmap Strategy 4): perf-k6 and perf-locust. Its verdict is under performance" },
        "… 45 entries in all"
      ],
      "defects": {
        "query": "gh issue list --repo RaphaelFGomes/qa-skills --search \"REQ-001\" --state all --limit 200 --json number,title,state,stateReason,labels,url,body,closedAt",
        "source": "gh CLI", "date": "2026-12-30", "items": []
      },
      "perf": [
        { "tool": "perf-k6", "report": "docs/qa/reports/perf-k6-2026-12-15.html", "date": "2026-12-15", "verdict": "pass",
          "headline": "Within its SLOs at this load, with headroom. p95: 3.2 ms, within the SLO of 300 ms (1% of it)" },
        { "tool": "perf-ui", "report": "docs/qa/reports/perf-ui-2026-12-14-catalog.html", "date": "2026-12-14", "verdict": "pass",
          "headline": "Diagnosis: page load is within every budget. All 4 budgeted metrics are inside their budget in this lab run" },
        "… the catalog-search and my-loans reports, the same way"
      ],
      "coverage": { "report": "docs/qa/reports/coverage-report-2026-12-14.html", "date": "2026-12-14", "verdict": "fail",
                    "detail": "At risk: lines coverage 77.75% is below the 80% bar" }
    }
  ]
}
```

The first check printed `...below the 80% bar. The bar is a stated default, not a project rule.;
the mindmap still lists...`. The coverage `detail` had two of the report's sentences, and the script
joins reasons with `; `. The skill changed the evidence, not the output. The detail now keeps the
report's one sentence with the metric, the value and the bar, as the schema's example does. The
"stated default" sentence moved to the notes, and the perf headlines lost their final full stop.
The check that counts:

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/readiness.py" build "<tmpdir>/readiness-req-001/evidence.json" --root "." --check
```

The output, shortened:

```json
{
  "ok": true,
  "verdict_label": "Not ready",
  "sentences": [
    "4 of 8 checklist items that apply are met; 3 not met; 1 without evidence.",
    "What blocks it: 42 of 47 cases in scope have a recorded result; no result for #42, #43, #44, #47 and #48; the coverage report says the threshold is not met: At risk: lines coverage 77.75% is below the 80% bar; the mindmap still lists 8 open questions.",
    "What is missing: no sign-off was recorded.",
    "Some evidence is older than the agreed age: perf-k6: docs/qa/reports/perf-k6-2026-12-15.html (2026-12-15, 15 days old); perf-ui: docs/qa/reports/perf-ui-2026-12-14-catalog.html (2026-12-14, 16 days old); perf-ui: docs/qa/reports/perf-ui-2026-12-14-catalog-search.html (2026-12-14, 16 days old); and 2 more."
  ],
  "items": {
    "cases-executed": "not_met", "automation-traced": "met", "specs-green": "met", "defects-closed": "met",
    "perf-checked": "met", "coverage-threshold": "not_met", "open-questions": "not_met", "signoff": "no_evidence"
  },
  "cases": { "total": 49, "in_scope": 47, "recorded": 42, "trace_targets": 44, "automated": 42, "not_automated": 3 },
  "review": ["5 stale-evidence lines"],
  "warnings": []
}
```

Exit 0, no warnings.

## Step 4: preview

The preview uses the script's words. Three long cells are shortened here, marked with `…`. The
report has them in full.

````
## Readiness — REQ-001 - Borrow, renew and return books (evidence collected 2026-12-30)

**Not ready**: 4 of 8 checklist items that apply are met; 3 not met; 1 without evidence. What blocks it: 42 of 47 cases in scope have a recorded result; no result for #42, #43, #44, #47 and #48; the coverage report says the threshold is not met: At risk: lines coverage 77.75% is below the 80% bar; the mindmap still lists 8 open questions. What is missing: no sign-off was recorded. Some evidence is older than the agreed age: perf-k6: docs/qa/reports/perf-k6-2026-12-15.html (2026-12-15, 15 days old); perf-ui: docs/qa/reports/perf-ui-2026-12-14-catalog.html (2026-12-14, 16 days old); perf-ui: docs/qa/reports/perf-ui-2026-12-14-catalog-search.html (2026-12-14, 16 days old); and 2 more.
The release decision belongs to the stakeholder.

| # | Checklist item | Status | Evidence | Why |
|---|---|---|---|---|
| 1 | The test suite exists, and every case has a recorded result. | Not met | Automated results: CI #23 — ci run (2026-12-18T22:11:40Z) | 42 of 47 cases in scope have a recorded result; no result for #42, #43, #44, #47 and #48 |
| 2 | Every [E2E] and [API] case is automated, or listed as not automated with a reason. | Met | Traceability — 45 cases mapped | 41 of 44 [E2E] and [API] cases are automated; 3 listed as not automated with a reason — #42 not automated: Measured by the load test, … |
| 3 | The new specs pass locally and in CI. | Met | Automated results: CI #23 — ci run (2026-12-18T22:11:40Z) | all 59 traced tests passed in the latest CI run that has them |
| 4 | Every defect found is reported, and the blocking ones are fixed and re-tested. | Met | Defects: gh CLI — gh issue list --repo RaphaelFGomes/qa-skills --search "REQ-001" --state all --limit 200 --json number,title,state,stateReason,labels,url,body,closedAt (2026-12-30) | the tracker query found no bug for this requirement, and no case failed without one |
| 5 | The performance SLOs and budgets were checked, if the mindmap has a non-functional item. | Met | perf-k6: docs/qa/reports/perf-k6-2026-12-15.html — Within its SLOs at this load, with headroom. p95: 3.2 ms, within the SLO of 300 ms (1% of it) (2026-12-15) STALE: 15 days old; perf-ui: … (2026-12-14) STALE: 16 days old | every performance report passed — perf-k6: Within its SLOs at this load, with headroom. …; perf-ui: Diagnosis: page load is within every budget. … |
| 6 | Coverage did not drop below the threshold (coverage-report diff). | Not met | Coverage: docs/qa/reports/coverage-report-2026-12-14.html — At risk: lines coverage 77.75% is below the 80% bar (2026-12-14) STALE: 16 days old | the coverage report says the threshold is not met: At risk: lines coverage 77.75% is below the 80% bar |
| 7 | Every open question is answered, and the answers are in the mindmap. (Definition of Ready) | Not met | Mindmap — docs/qa/req-001/req-001-mindmap.txt | the mindmap still lists 8 open questions — … |
| 8 | The stakeholder signed off the test cases. (Definition of Ready) | No evidence | — | no sign-off was recorded |

Traceability: 47 cases in scope, 42 with a recorded result; 42 automated, 3 listed as not automated. Cases without a result: #42, #43, #44, #47, #48.
Defects: no open bug, no closed bug; the query found no bug for REQ-001.

Needs your review:
- Stale evidence: perf-k6 (2026-12-15, 15 days old); the three perf-ui reports and the coverage report (2026-12-14, 16 days old).
- #4 is traced at medium confidence: the "N of M available" text is checked on the first catalog page only (20 of 120 books). <!-- REVIEW -->
- #42, #43 and #44 are listed as not automated, so they have no recorded result for item 1, although their performance reports passed. A result for them has to come from a manual result. <!-- REVIEW -->
- The unfiled bug docs/qa/bugs/on-time-badge-contrast-bug.md (Minor) is left out of the defect list and described in the notes. <!-- REVIEW -->
- Coverage: the only report covers the whole repository, not the diff, and its 80% bar is a default, not a project rule. <!-- REVIEW -->
- perf-ui doesn't measure INP, one of case #44's three thresholds; perf-locust's report is left out as older than perf-k6's run of the same test. <!-- REVIEW -->

Warnings: none
````

```
Readiness preview
Write the report to docs/qa/req-001/req-001-readiness.html and .md?

1. Looks good (Recommended)
2. Edit something
```

Answer used: `Looks good`.

## Step 5: write the report

Neither file existed, so nothing was overwritten.

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/readiness.py" build "<tmpdir>/readiness-req-001/evidence.json" --root "." --html "docs/qa/req-001/req-001-readiness.html" --md "docs/qa/req-001/req-001-readiness.md"
```

```json
{
  "ok": true,
  "verdict_label": "Not ready",
  "written": ["docs/qa/req-001/req-001-readiness.html", "docs/qa/req-001/req-001-readiness.md"]
}
```

```
Keep the evidence file
Keep the evidence file next to the report as docs/qa/req-001/req-001-readiness-evidence.json, so the next run can start from it?

1. Yes, keep it
2. No
```

Answer used: `No`. Its `results` field names the runs file by its temp path, and that file is deleted
at the end of the run. A copy in the repo couldn't rebuild this report, and it would carry a local
path. Every trace, query and verdict it holds is in the report.

The report back:

```
Readiness - REQ-001 - Borrow, renew and return books: Not ready
  Report: docs/qa/req-001/req-001-readiness.html
          docs/qa/req-001/req-001-readiness.md
  What blocks it:
    - 5 of 47 cases in scope have no recorded result: #42, #43 and #44 (measured by perf-k6 and perf-ui, with no result as cases) and #47 and #48 ([MANUAL], never run)
    - coverage: At risk: lines coverage 77.75% is below the 80% bar (whole repository, 2026-12-14)
    - the mindmap still lists 8 open questions
  Missing: the stakeholder's sign-off of the test cases
  Stale (older than 14 days): perf-k6 (2026-12-15), the three perf-ui reports and the coverage report (2026-12-14)
  Met: every [E2E] and [API] case is traced or has a reason; all 59 traced tests passed in CI #23; the tracker has no bug for REQ-001 and no case failed; every performance report passed
  Warnings: none
The release decision belongs to the stakeholder.

Next:
- test-suite-export: the suite isn't in TestRail yet (files only). Import it, run the 2 [MANUAL] cases, and record the results. #42 to #44 need a result too: the team can record one from their performance reports.
- coverage-report diff: the checklist names the diff scope, and the only report is the whole repository's, 16 days old.
- test-strategy-mindmap: write the answers to the open questions into the mindmap, and take the answered ones out of the branch. Other runs already answered some (2 and 7 for the E2E and API suites, 8 for the load tests).
- docs/qa/bugs/on-time-badge-contrast-bug.md was never filed: file it if the team tracks fixed bugs too.
No traced test failed or was flaky, and no case lacks automation or a reason, so test-failure-triage, bug-report and the E2E and API skills have nothing to do here.
```

The skill had asked where the CI results are and how to reach the tracker, so it offered to save
the answers:

```
Save settings
I had to ask for the CI run and the tracker path. Save them to .qa-skills.yml, so the next run doesn't ask?

test_results:
  ci_workflow: examples.yml
tracker:
  how: cli        # was manual; gh is installed and logged in now

(The six result artifacts can't go in test_results.ci_artifact, which takes one name: the next run asks for them again.)

1. Save to .qa-skills.yml
2. Not now
```

Answer used: `Not now`. The example keeps the `.qa-skills.yml` that qa-setup wrote.

## Files written

- `docs/qa/req-001/req-001-readiness.html`: the report, one file that opens offline.
- `docs/qa/req-001/req-001-readiness.md`: the same content in Markdown.
- `examples/transcripts/release-readiness.md`: this transcript.

The downloads, `runs.json` and the evidence file stayed in the temp folder and were deleted at the
end.

## Not done

- No suite or pipeline ran, and nothing was created or changed in the tracker or TestRail. The
  skill read what exists.
- `gh run download` was blocked on this machine. The result files came from the `examples-data`
  branch, where the run published its own artifacts. CI #11's results couldn't be read: only its
  job conclusions were.
- Only the Playwright suites are traced. The Cypress and Selenium mirrors are counted in the run
  (all passed) but don't appear in the matrix.
- Nobody opened the HTML in a browser during the run. It was opened afterwards in headless
  Chrome, from the file on disk. Every section draws, from the verdict and the chart to the
  matrix, the appendix and the footer, and the page logs no error. The Download PNG and Download
  SVG buttons each save the chart. Two layout slips show: the run's start time is printed raw
  (`2026-12-18T22:11:40Z`), and the dates in the performance and coverage table wrap onto two
  lines.
- The HTML embeds the data it draws, and that data includes the temp path of the runs file,
  `/tmp/readiness-req-001/runs.json`. No part of the page shows it.
- No manual result, sign-off, waiver or "does not apply" was invented. Where the repo records
  nothing, the report says No evidence.
