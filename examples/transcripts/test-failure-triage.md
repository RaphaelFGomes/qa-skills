# Transcript: test-failure-triage

What running the skill on a red CI run looks like inside the Demo Library project
(`examples/demo-app/` is the project root, so paths below are relative to it). The examples workflow
failed twice in a row on branch phase-2-examples:
[run 49188964641](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49188964641) (CI #9,
commit a0f4fa1) and [run 49189750825](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49189750825)
(CI #10, commit 46e4e3d). The skill was asked why CI #10 is red, and read CI #9 as its history.

The session's network sandbox blocked the host GitHub serves artifact downloads from. So the skill
read the same files from the commits that the workflow's `publish-results` job pushes for every run
to the `examples-data` branch. That job downloads every artifact of the run and commits it
unchanged. Everything else ran as written. The report, and the model behind it (same name, `.json`):

- [docs/qa/reports/test-failure-triage-2026-12-30.html](../demo-app/docs/qa/reports/test-failure-triage-2026-12-30.html)
- [docs/qa/reports/test-failure-triage-2026-12-30.json](../demo-app/docs/qa/reports/test-failure-triage-2026-12-30.json)

## Prompt

```
/qa:test-failure-triage ci 49189750825 — why is this run red?
```

## Step 0: settings

The project's `.qa-skills.yml` (written by the [qa-setup example](qa-setup.md)) gives:

- `project.name`: Demo Library, for the report title.
- `paths.requirements`: `docs/requirements`, where to read what a test is supposed to check.
- `environments`: one, CI, at `http://127.0.0.1:3000`, to name the environment a failing host
  belongs to.
- No `test_results`, `triage` or `paths.reports` keys: the results are found in the repo and in
  CI, `triage.history` takes its default, 10, and the report goes to the default folder,
  `docs/qa/reports/`.
- No `e2e.run_command` or `api.run_command`: no re-run command is pinned.

Scope: **CI**, from the `ci` argument: run 49189750825, plus up to `triage.history` earlier runs of
the same workflow and branch.

Nothing had to be asked.

## Step 1: the results

**Access.** `gh auth status`: logged in to github.com.

**The workflow and the artifacts.** The repo has one workflow, `.github/workflows/examples.yml`.
Each test job copies its result files into a `results/` folder and uploads it as an artifact named
after the job. The run's jobs, from `gh run view 49189750825 --json jobs`:

| Job | Conclusion |
|---|---|
| app | success |
| perf-locust | success |
| perf-ui | success |
| e2e-selenium-python | success |
| e2e-playwright | **failure** |
| publish-results | success |

Two artifacts hold test result files: `e2e-playwright` (`test-results/results.json`, the Playwright
JSON reporter that `playwright.config.ts` turns on in CI) and `e2e-selenium-python`
(`test-results/junit.xml`, from `pytest --junitxml` in the workflow). The others hold logs, a
coverage file, page-load measurements and load-test numbers.

**History.** `gh run list --workflow examples.yml --branch phase-2-examples --status completed`
lists nine runs before CI #10. Only CI #9 has an `e2e-playwright` artifact: the Playwright suite was
added in CI #9's commit. CI #2 to CI #8 uploaded only `app` (the app's log, a coverage file and a
smoke check) and, in CI #8, `perf-locust` (load-test numbers): no test result files. CI #1 uploaded
nothing. So the history is one run.

**Download.** `gh run download 49189750825 --name e2e-playwright --name e2e-selenium-python --dir
<tmpdir>/test-failure-triage/runs/49189750825` failed with `403 Forbidden`: the session's network
sandbox doesn't allow the storage host that GitHub redirects artifact downloads to. Widening the
sandbox is the user's call, so the skill looked for another copy of the same files instead:

1. `gh api repos/RaphaelFGomes/qa-skills/events` lists the pushes to `examples-data`. The two
   pushed at 01:05 and 01:11 UTC on 2026-12-14 are `c52e245`, "Example results: run 49188964641
   (phase-2-examples, a0f4fa1)", and `b817d59`, "Example results: run 49189750825
   (phase-2-examples, 46e4e3d)".
2. From each commit's tree, only what triage needs was fetched through the GitHub API: the result
   files, the page snapshot Playwright saved with each failed attempt (`error-context.md`), and the
   jobs' logs and statuses. Not the traces, not the HTML report.
3. Each run went into its own new, empty folder under the temp directory. Nothing in those folders
   was run: the parser read them as data.

**Freshness.** The results belong to a0f4fa1 and 46e4e3d, both from 2026-12-14. HEAD has moved on
since, and the app changed: commit 58a4862 changed the badge colours. So the code read in Step 4 is
the code at 46e4e3d (`git show 46e4e3d:<path>`), not HEAD.

## Step 2: parse

The manifest, one entry per run (labels from the run numbers, times from `createdAt`):

```json
{"runs": [
  {"label": "CI #9", "source": "ci", "commit": "a0f4fa1", "branch": "phase-2-examples",
   "started_at": "2026-12-14T01:02:18Z", "url": "https://github.com/RaphaelFGomes/qa-skills/actions/runs/49188964641",
   "paths": ["<tmpdir>/test-failure-triage/runs/49188964641"]},
  {"label": "CI #10", "source": "ci", "commit": "46e4e3d", "branch": "phase-2-examples",
   "started_at": "2026-12-14T01:09:10Z", "url": "https://github.com/RaphaelFGomes/qa-skills/actions/runs/49189750825",
   "paths": ["<tmpdir>/test-failure-triage/runs/49189750825"]}
]}
```

```bash
$ python3 "${CLAUDE_SKILL_DIR}/scripts/parse_results.py" --manifest "<tmpdir>/test-failure-triage/manifest.json" --root . --out "<tmpdir>/test-failure-triage/runs.json"
```

Exit 0, no skipped files and no warnings:

| Run | Tests | Passed | Failed | Flaky | Skipped | Files |
|---|---|---|---|---|---|---|
| CI #9 | 27 | 26 | 1 | 0 | 0 | `results.json` (playwright-json, 27) |
| CI #10 | 45 | 44 | 1 | 0 | 0 | `results.json` (playwright-json, 27), `junit.xml` (junit-xml, 18) |

The Playwright JSON keeps every retry. The Selenium Python JUnit file holds the final result only,
so a Selenium test that passed on retry would look like a plain pass. That suite runs without
retries anyway.

## Step 3: group and measure

```bash
$ python3 "${CLAUDE_SKILL_DIR}/scripts/triage.py" analyze "<tmpdir>/test-failure-triage/runs.json" --out "<tmpdir>/test-failure-triage/triage.json"
```

One group, seen in both runs:

- **G1**: `Error: expect(received).toEqual(expected) // deep equality @
  test/e2e/accessibility/02-wcag-scan.spec.ts:15`. One test, "Accessibility - WCAG 2.2 AA scan ›
  1 - finds no WCAG 2.2 A or AA violations on My loans [chromium]", failed in CI #9 and CI #10:
  **consistent**. Hint: app, low confidence ("an assertion failed: the app did something else, or
  the expectation is outdated; check it against the requirement").
- No flaky or intermittent tests, and no run-level errors.

## Step 4: investigate G1

- **The test.** `test/e2e/accessibility/02-wcag-scan.spec.ts:15` expects
  `axeViolations(page, tags)` to be an empty list. The tags, in
  `test/e2e/data/accessibility/02-wcag-scan.json`, are `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`
  and `wcag22aa`: WCAG rules only, no best practices. The page is My loans, with one overdue loan,
  one loan on time and one returned book.
- **The failure.** On all three attempts of both runs, axe returned one violation: `color-contrast
  (serious): Elements must meet minimum color contrast ratio thresholds. Elements:
  span[data-testid="on-time-badge"]`. That is the "On time" badge, rendered by `src/views.js:153`.
- **The requirement.** REQ-001 says "Every page works with a keyboard and a screen reader (WCAG 2.2
  AA)" ([REQ-001](../demo-app/docs/requirements/REQ-001-borrow-renew-return.md), line 53). AC 46
  in `docs/qa/req-001/req-001-acceptance-criteria.md` expects "no WCAG 2.2 A or AA violations on
  any of the four pages", My loans among them. The test checks what the requirement asks.
- **The code.** At 46e4e3d, `.badge` in `public/styles.css` (line 51) draws `var(--ok)`, which is
  `#1a7f37` (line 3), on `#e6f4ea`, at 0.85rem (13.6px), normal weight. The skill computed the
  ratio with the WCAG relative luminance formula: L = 0.1567 for the text and 0.8746 for the
  background, so (0.8746 + 0.05) / (0.1567 + 0.05) = **4.47:1**. Text of that size needs 4.5:1.
- **What changed.** Nothing to blame on a change. `styles.css` was last changed in d6ddb3f, the
  app's first commit, and `git diff --stat a0f4fa1 46e4e3d` shows no change under `src/`,
  `public/`, `server.js` or `test/e2e/`. The failure is as old as the test: CI #9 was the suite's
  first run.
- **The artifacts.** The page snapshot of the last attempt shows My loans as expected: the heading,
  the fines and the two loans, one "Overdue by 1 day". So the setup worked, and the scan ran on the
  right page. The snapshot is identical in both runs. The traces were not opened.
- **The history.** Six attempts out of six failed the same way: not flaky.
- **The environment.** The run used the app CI starts on `http://127.0.0.1:3000`, the CI
  environment in `.qa-skills.yml`. Every other test in both runs passed, against the same app. Not
  an environment problem.
- **The other suite.** The Selenium Python suite passed 18 of 18 in CI #10. It checks keyboard
  use, not colour contrast, so it doesn't contradict the scan.

No re-run was offered: every attempt in both runs failed the same way, so a re-run would add
nothing.

The decision:

```json
{
  "category": "app",
  "confidence": "high",
  "evidence": [
    "The test expects no WCAG 2.2 A or AA violations on My loans (test/e2e/accessibility/02-wcag-scan.spec.ts:15, tags in test/e2e/data/accessibility/02-wcag-scan.json). REQ-001 asks for WCAG 2.2 AA on every page (docs/requirements/REQ-001-borrow-renew-return.md:53), and AC 46 expects no violations on My loans.",
    "axe flagged one element, the \"On time\" badge (span[data-testid=\"on-time-badge\"], rendered by src/views.js:153), on all three attempts of both runs. The page snapshot shows My loans loaded with its loans, so the setup worked.",
    "At 46e4e3d, .badge in public/styles.css:51 draws #1a7f37 (--ok, line 3) on #e6f4ea at 0.85rem. The WCAG formula gives 4.47:1, under the 4.5:1 that text of that size needs.",
    "The colours date from the app's first commit (d6ddb3f), and nothing under src/, public/ or test/e2e/ changed between the two runs (a0f4fa1..46e4e3d): the failure is as old as the test."
  ],
  "next_step": "bug-report"
}
```

Confidence is high because the code and the requirement show the cause directly. The category
agrees with the hint, so no `reason` was needed.

## Step 5: complete triage.json and check it

The skill filled in `title` ("Test failure triage: Demo Library, CI #10"), `subtitle`,
`generated_at` (2026-12-30), the decision, and six notes for the appendix: the freshness, the
one-run history, where the files came from, the Selenium suite, the existing bug report (below) and
why there was no re-run.

```bash
$ python3 "${CLAUDE_SKILL_DIR}/scripts/triage.py" render "<tmpdir>/test-failure-triage/triage.json" --check
```

Exit 0: headline "1 failing test in the latest run (CI #10): 1 probable app bug.", verdict `bad`
(Action needed), one `bug-report` hand-off, no unstable tests, no warnings.

## Step 6: preview

````
## Test failure triage — Demo Library, CI #10 (2 runs, 3 result files, results from 46e4e3d)

**Action needed**: 1 failing test in the latest run (CI #10): 1 probable app bug.

| Group | Decision | Tests | Next step | Evidence (short) |
|---|---|---|---|---|
| G1 | Probable app bug (high) | 1 | File a bug | "On time" badge text #1a7f37 on #e6f4ea is 4.47:1, under 4.5:1; REQ-001 asks for WCAG 2.2 AA |

Flaky across runs: none
Seen only in earlier runs: none

Needs your review:
- nothing: no low-confidence decision, and the hint agreed

What was read: CI #9 (a0f4fa1) and CI #10 (46e4e3d) on phase-2-examples, 2026-12-14; 3 result
files (2 Playwright JSON, 1 JUnit XML), from the runs' examples-data commits. HEAD has moved on:
58a4862 changed the badge colours after these runs.
Blind spots: the JUnit file shows no retries; earlier runs have no results, so the history is one run
````

```
Triage
Write the report to docs/qa/reports/test-failure-triage-2026-12-30.html?

1. Looks good
2. Edit something
```

Answer used: `Looks good`.

## Step 7: write the report and hand off

```bash
$ python3 "${CLAUDE_SKILL_DIR}/scripts/triage.py" render "<tmpdir>/test-failure-triage/triage.json" --out "docs/qa/reports/test-failure-triage-2026-12-30.html"
```

The first render said "1 test fail because the app seems to behave differently…". The singular was
fixed in `triage.py` (now "1 test fails"), and the report was rendered again from the same
`triage.json`.

```
Keep the model
Keep triage.json next to the report, as docs/qa/reports/test-failure-triage-2026-12-30.json, so a later triage can compare? It holds the redacted error messages.

1. Keep it
2. Don't keep it
```

Answer used: `Keep it`. The file was copied, unchanged, from the temp directory.

**Hand-offs**, listed and not run:

- `bug-report` for G1, one bug for the group. A report for this failure already exists:
  [docs/qa/bugs/on-time-badge-contrast-bug.md](../demo-app/docs/qa/bugs/on-time-badge-contrast-bug.md),
  written from CI #9 by the [bug-report example](bug-report.md). The fix landed afterwards in
  58a4862 (#116329 gives 6.51:1 on the same background), and the next run, CI #11, passed. So there
  was nothing left to file.

## Files written

- `docs/qa/reports/test-failure-triage-2026-12-30.html`
- `docs/qa/reports/test-failure-triage-2026-12-30.json`

Nothing else in the project changed.

## Not done

- No re-run, here or in CI, and nothing filed.
- The traces were not opened: the error message and the page snapshot settled the group.
- The artifacts themselves weren't downloaded (the sandbox blocked their host). The same files were
  read from the `examples-data` commits of the two runs.
