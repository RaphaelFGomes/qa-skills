# test-failure-triage

Find out why the tests failed: which failures are real bugs in the app, which are problems in the
tests themselves, which came from the environment, and which tests are flaky. It reads the result
files your test runner already wrote, groups failures that share a cause, and tells you what to
do next.

```
/qa:test-failure-triage
/qa:test-failure-triage test-results/
/qa:test-failure-triage ci
/qa:test-failure-triage flaky
```

(Installed by copying the folder instead of using the plugin? The command is
`/test-failure-triage`.)

## What you get

One self-contained HTML report, `docs/qa/reports/test-failure-triage-<YYYY-MM-DD>.html`. It opens
offline from an email attachment. The first part is written for anyone on the team:

- a verdict (**Action needed**, **Some failures**, **All clear**), a one-line headline and a
  plain-language summary;
- counts per cause: probable app bugs, test problems, environment problems, groups to investigate,
  flaky tests;
- a chart of the outcomes per run, with Download PNG and Download SVG;
- **what to do next**: the bugs to file, the tests to fix, the re-runs and the owners to ask.

Then one card per group of failures: the decision and its confidence, the evidence behind it, the
next step, what the error text alone suggested, an example error, and the tests with their history.
It ends with the flaky and intermittent tests, failures seen only in earlier runs, and an appendix
of the runs and files read.

## The causes

| Category | What it means | Next step |
|---|---|---|
| Probable app bug | The app does something other than the requirement says | File it with `bug-report`, one bug per group |
| Test problem | The test is wrong or fragile: a locator, a wait, test data, an outdated expectation | Fix the test |
| Environment | A service, the network, the machine or the data was not there | Re-run once it is healthy, or ask its owner |
| Needs investigation | The evidence does not settle it | The action that would settle it |

Each decision comes from evidence the agent read (the test code, the requirement, the changes
since the last passing run, screenshots), never from the error text alone.

## How it works

1. **Finds the results**: the paths you give, your config, the runner's usual output locations, or
   the artifacts of a GitHub Actions run (through `gh`). With no result files, it can work from
   console output you paste.
2. **Parses them with a bundled script**: JUnit XML (Cypress, pytest, Maven, Gradle, Vitest and
   most other runners), Playwright JSON, Jest or Vitest JSON, `go test -json` and .NET TRX. Secrets
   in error messages are redacted, and paths become repo-relative.
3. **Groups and measures**: failures with the same signature form one group (one outage, one broken
   selector). Across several runs, each failing test is labelled flaky, intermittent, new failure,
   consistent or fixed.
4. **Investigates each group** and decides its cause, with a confidence and the evidence.
5. **Shows a preview** in the conversation. You confirm or ask for edits. Only then is the report
   written.

It never files bugs, edits tests, re-runs a pipeline or re-runs tests without asking you first.

## Configuration (optional)

Add any of these to `.qa-skills.yml`. Anything missing is discovered or asked once. See the
[configuration reference](../../docs/configuration.md).

```yaml
paths:
  reports: docs/qa/reports
test_results:
  paths: [test-results/results.json, "**/junit*.xml"]
  ci_workflow: e2e.yml            # GitHub Actions workflow that uploads the results
  ci_artifact: test-results       # a name, a glob ("test-results-*") or a list of them
triage:
  history: 10                     # past CI runs to read for flakiness
```

## Requirements

- Python 3.9 or later (standard library only) for the bundled scripts. Without it, the skill
  works by hand, writes a Markdown report, and tells you.
- Result files from your test runner, or a CI run that saved them as an artifact. The skill
  explains how to turn them on if there are none.
- For CI runs: the GitHub CLI (`gh`), already logged in. Other CI systems: download the artifact
  yourself and give the skill the folder.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| "no test results found" | The files are not a supported format, or are an HTML report. Point the skill at the JSON or XML the runner writes (`references/result-formats.md`) |
| No flaky tests found in one run | Most formats do not record retries. Analyse several runs, or use Playwright's JSON reporter, which does |
| A test looks flaky but never retried | Several browsers wrote one JUnit file, so the same test appears twice. Use Playwright's JSON reporter |
| Paths in the report do not match the repo | The results come from another machine. Run the skill from the repo root so paths can be matched |
| The CI run has no results to download | The workflow does not upload them, or the artifact expired. Add an upload step that runs even when tests fail |
| Counts look low | A run-level error (a build failure, a global setup failure) stopped tests before they ran. The report lists it |

## Files

| Path | Purpose |
|---|---|
| `SKILL.md` | The instructions Claude follows |
| `references/result-formats.md` | How each runner writes results, and how to re-run one test |
| `references/results-schema.md` | The normalized results the parser writes |
| `references/classification-rules.md` | Categories, evidence, stability, signatures, hints, flaky causes |
| `references/triage-schema.md` | `triage.json` and the decision format |
| `references/ci-runs.md` | Reading results from GitHub Actions runs |
| `references/manual-fallback.md` | Working without Python |
| `scripts/parse_results.py` | Reads the result files into one format (shared with `release-readiness`) |
| `scripts/triage.py` | Groups failures, measures stability, validates decisions, renders the HTML |
| `assets/template.html` | The report template |
