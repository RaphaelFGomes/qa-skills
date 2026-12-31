# Manual fallback (no Python 3)

Use this only when `python3` is missing or the scripts cannot be found. Tell the user that you did:
the statuses now depend on applying the rules by hand, and there is no HTML report, only Markdown.
Everything else in the skill still applies: the same evidence, the same preview, the same rules.

## 1. Number the cases

Read the mindmap `.txt`. Under `Scenarios` (whose branches may use the older names `Outlines` for
Edge cases and `Non function requirements` for Non-functional), every line that starts with a tag
(`[E2E]`, `[API]`, `[E2E-COSTLY]`, `[UNIT]`, `[MANUAL]`) is a case; so is an untagged line that has
an `Expected results` child. Number them `#1..#n` from top to bottom. Note:

- the cases in scope: tags in `include_tags` (default every tag except `UNIT`), plus untagged ones;
- the lines under `Open questions` (ignore `N/A`, `None`);
- whether a `Non-functional` item is about performance (latency, response time, throughput, load,
  a percentile, Web Vitals, requests per second, a duration in ms or seconds).

## 2. Results without the parser

Without `parse_results.py`, read the result files directly and write down, per traced test, its
outcome in the newest CI run and in the newest run of any kind: passed, failed, flaky (failed,
then passed on retry) or skipped. Say in the report which files you read. Prefer the runner's
JSON or JUnit XML; an HTML report is a last resort.

## 3. Apply the rules

Go through the checklist in order and apply each rule exactly as
[dod-checks.md](dod-checks.md) states it. For each item write down the status, a one-line reason
naming the cases, tests or bugs involved, and the evidence with its date. Then:

1. Mark evidence dated more than `max_evidence_age_days` before today as stale (never the
   mindmap, the traceability or the sign-off). Staleness does not change a status. List each
   stale report or run once, even when several items cite it.
2. Apply waivers: a not-met or no-evidence item becomes Waived, keeping its underlying status. A
   waiver on a met or not-applicable item is ignored, with a note.
3. Verdict: **Not ready** if any item is not met; else **Incomplete evidence** if any has no
   evidence; else **Ready per the Definition of Done**. A release takes the worst requirement.
4. Summary sentence: "`<met>` of `<items that apply>` checklist items that apply are met;
   `<n>` not met; `<n>` without evidence; `<n>` waived (`<n>` do not apply)." Then "What blocks
   it: ..." and "What is missing: ..." with the reasons.

## 4. Markdown report

Same file names as the script, `.md` only. Use this order:

```markdown
# Readiness — <title>

**<verdict>** · <project> · Evidence collected <date>

<summary sentences>

> The release decision belongs to the stakeholder: this report shows the evidence against the
> Definition of Done, it does not decide.

## Checklist

| # | Checklist item | Status | Evidence | Why |
|---|---|---|---|---|

### Blockers
### Missing evidence
### Waivers
### Stale evidence

### Traceability

| Case | Tag | Title | Automated tests | Latest automated | Latest CI | Manual result | Bugs |
|---|---|---|---|---|---|---|---|

### Defects

Query: <query> (<source>, <date>).

| Bug | Title | State | Severity | Blocking | Re-tested |
|---|---|---|---|---|---|

### Open questions in the mindmap

## Notes

- Computed by hand: Python 3 was not available. <review items and warnings>
```

In Automated tests, follow the test ids with the trace's mapping confidence and its basis. When a
performance report lists cases, add a Performance column before Bugs: the report's verdict and
date for each case it measured. A bug that was never filed has the State `Not filed`.

For a release, put a `## Requirements` table first (requirement, verdict, met, not met, no
evidence, waived, first blocker), then one `## <ID> — <title>: <verdict>` section per requirement
with the parts above. Leave out the sections that would be empty. Escape `|` in table cells as
`\|`.
