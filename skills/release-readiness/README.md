# release-readiness

Find out whether a requirement, or a whole release, meets your QA Definition of Done, from the
evidence your team already has: the test-strategy mindmap, CI and local test results, manual
results, the bugs in your tracker, the performance and coverage reports, and the stakeholder's
sign-off. You get a one-page readiness report with a traceability matrix.

```
/qa:release-readiness LIB-12
/qa:release-readiness release 1.4 LIB-12 LIB-15 LIB-21
```

(Installed by copying the folder instead of using the plugin? The command is `/release-readiness`.)

## What you get

A self-contained HTML report and the same content in Markdown, for a pull request or a wiki:

- one requirement: `docs/qa/<id>/<id>-readiness.html` and `.md`;
- a release: `docs/qa/reports/release-readiness-<YYYY-MM-DD>.html` and `.md`.

The HTML opens offline from an email attachment. It shows:

- the verdict: **Ready per the Definition of Done**, **Not ready** or **Incomplete evidence**, with
  a plain summary of what blocks it and what is missing;
- a chart of the checklist statuses, with Download PNG and Download SVG;
- the checklist: each item's status, the evidence behind it (with its date) and why;
- the traceability matrix: every mindmap case, the automated tests that prove it and how that was
  confirmed, their latest result locally and in CI, the manual result, the verdict of a
  performance report that measured it, and the linked bugs;
- the defects, the performance and coverage verdicts, and the open questions;
- an appendix with the settings, what needs your review, and the warnings.

The report never says go or no-go. It shows the evidence; the decision belongs to the stakeholder.

## The checklist

By default, the QA Definition of Done of the process plus two Definition of Ready items:

| Item | Met when |
|---|---|
| Every case has a recorded result | Each case in scope has a manual result, an automated result, or the verdict of a performance report that measured it |
| `[E2E]` and `[API]` cases are automated | Each has traced tests, or a reason it is not automated |
| The specs pass in CI | Every traced test passed in the latest CI run that has it |
| Defects are reported, fixed and re-tested | No open blocking bug; every closed blocking bug re-tested; a blocking bug that was never filed has a re-tested fix; every failure has a bug |
| Performance was checked | The performance reports pass, when the mindmap has a performance item |
| Coverage did not drop below the threshold | The coverage report passes |
| Open questions are answered | The mindmap has no open question left |
| The cases were signed off | Someone signed off, with a date |

Each item is **Met**, **Not met**, **No evidence**, **Not applicable** or **Waived**. Replace or
extend the list in `.qa-skills.yml`, including items only your team can confirm.

## How it works

1. **Gathers the evidence**: the mindmap's cases, the CI run's results (downloaded with the `gh`
   CLI on GitHub Actions, or files you give), local results, manual results from your
   test-management tool, the bugs from your tracker, and the latest performance and coverage
   reports.
2. **Traces each case to its tests.** A script suggests candidates; Claude confirms each one by
   reading the spec, and asks you about cases no test covers.
3. **Computes every status with a bundled script**, so the same evidence always gives the same
   report.
4. **Shows a preview** in the conversation. You confirm or ask for edits. Only then is the report
   written.

## Honest by design

- Missing evidence is shown as **No evidence**, never assumed met.
- A bug counts as re-tested only when something records the re-test.
- A waiver is shown as a waiver, with who approved it and when, never as met.
- Evidence older than two weeks (configurable) is flagged stale.
- Only real CI runs count as "passes in CI"; a test that passed only on retry does not pass.
- It is read-only: it never runs your suite, re-runs CI, or changes anything in your tracker or
  test-management tool, and it uses your existing CLI or MCP login, never a pasted token.

## Configuration (optional)

Add any of these to `.qa-skills.yml`. Anything missing is discovered or asked once. See the
[configuration reference](../../docs/configuration.md).

```yaml
paths:
  artifacts: docs/qa
  reports: docs/qa/reports
test_results:
  paths: [test-results/results.json, "**/junit*.xml"]
  ci_workflow: e2e.yml
  ci_artifact: test-results       # a name, a glob ("test-results-*") or a list of them
readiness:
  dod:
    - cases-executed
    - automation-traced
    - specs-green
    - defects-closed
    - { id: security-review, text: "The security review is recorded", check: manual }
  blocking_severities: [Critical, Major]
  max_evidence_age_days: 14
```

It also reads `project.name`, `project.glossary`, `tracker.*`, `bug_report.severity` and
`test_management.*`.

## Requirements

- Python 3.9 or later (standard library only) for the bundled scripts. Without it the skill
  applies the rules by hand, writes Markdown only, and tells you.
- The requirement's mindmap (`test-strategy-mindmap`). Without it, the items that need the cases
  show No evidence.
- For CI results on GitHub Actions: the `gh` CLI, logged in. Other CI systems: the result files of
  the run.
- For defects: access to your tracker through its CLI or an MCP server, or a list you paste.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| "The specs pass in CI" shows No evidence: only local runs | No run was parsed as a CI run. Give the CI run's result files, or let the skill download them |
| "no traced test id matches the results" | The ids in the trace do not match `runs.json`. Copy them from the parsed results; the ` [project]` suffix may be dropped |
| A manual result "matches no mindmap case" | Its title differs from the mindmap's. Fix the title, or give the case number |
| "Defects" shows No evidence | The tracker was not queried. Give the tracker access or paste the list of bugs |
| A closed blocking bug shows No evidence | Nothing records its re-test. Add the record (a comment, a result after the fix), or say who re-tested it and when |
| Performance shows Not applicable but you have SLOs | The mindmap's Non-functional branch has no performance item. Add it to the mindmap, or say that the item applies |
| Evidence is flagged stale | It is older than `max_evidence_age_days`. Refresh it (a new CI run, a new report), or accept it as it is |

## Files

| Path | Purpose |
|---|---|
| `SKILL.md` | The instructions Claude follows |
| `references/dod-checks.md` | The checklist, and the rule behind every status and verdict |
| `references/evidence-schema.md` | The evidence file the script reads |
| `references/results-schema.md` | The normalized test results format, shared with test-failure-triage |
| `references/tracker-queries.md` | How to find the bugs of a requirement, read-only, per tracker |
| `references/manual-fallback.md` | How to apply the rules without Python |
| `scripts/readiness.py` | Lists the cases, suggests traces, computes the checklist, renders the reports |
| `scripts/parse_results.py` | Turns test result files into the normalized format, shared with test-failure-triage |
| `assets/template.html` | The report template |
