# The checklist and its rules

`scripts/readiness.py` computes every status from the evidence file. This page is the rule book:
what each checklist item looks at, and when it is met, not met, without evidence or not applicable.
The manual fallback applies the same rules by hand.

## Contents

- [Statuses and verdicts](#statuses-and-verdicts)
- [The default checklist](#the-default-checklist)
- [The checks](#the-checks)
- [Your own items](#your-own-items)
- [Does not apply](#does-not-apply)
- [Waivers](#waivers)
- [Stale evidence](#stale-evidence)

## Statuses and verdicts

| Status | Meaning |
|---|---|
| **Met** | The evidence shows the item is satisfied |
| **Not met** | The evidence shows it is not |
| **No evidence** | The evidence needed to decide is missing. Never read as met |
| **Not applicable** | The item does not apply to this requirement, with the reason |
| **Waived** | Not satisfied, and someone accepted that, with a reason and a date. Shown with its underlying status; never counted as met |

A requirement's verdict:

| Verdict | When |
|---|---|
| **Not ready** | At least one item is not met |
| **Incomplete evidence** | No item is not met, and at least one has no evidence |
| **Ready per the Definition of Done** | Every item is met, not applicable or waived |

A release's verdict is the worst verdict among its requirements (Not ready, then Incomplete
evidence, then Ready). Neither verdict is a release decision: the report says that the decision
belongs to the stakeholder.

## The default checklist

The QA Definition of Done of the process, then two Definition of Ready items that can still be
open at release time. `readiness.dod` replaces the list; give built-in items by id.

| Id | Text in the report | From |
|---|---|---|
| `cases-executed` | The test suite exists, and every case has a recorded result. | DoD |
| `automation-traced` | Every [E2E] and [API] case is automated, or listed as not automated with a reason. | DoD |
| `specs-green` | The new specs pass locally and in CI. | DoD |
| `defects-closed` | Every defect found is reported, and the blocking ones are fixed and re-tested. | DoD |
| `perf-checked` | The performance SLOs and budgets were checked, if the mindmap has a non-functional item. | DoD |
| `coverage-threshold` | Coverage did not drop below the threshold (coverage-report diff). | DoD |
| `open-questions` | Every open question is answered, and the answers are in the mindmap. | DoR |
| `signoff` | The stakeholder signed off the test cases. | DoR |

A built-in item can be renamed for the team (`{ id: specs-green, text: "Specs pass in CI" }`): the
rule stays the same.

## The checks

**Cases in scope** are the mindmap cases whose tag is in `settings.include_tags` (default: every
tag except `UNIT`, as `test_management.include`); an untagged case is always in scope. A case has a
**recorded result** when its manual result is passed, failed, blocked or not applicable, when the
latest run that executed one of its traced tests (CI or local) passed, failed or passed on retry,
or when a performance report lists it in `cases` (its verdict is the result). Not run, untested
and skipped are not results.

### `cases-executed`

| Status | When |
|---|---|
| No evidence | No mindmap; or neither manual results nor automated results for any case |
| Not applicable | The mindmap has no case in scope |
| Not met | A case in scope has no recorded result (the reason lists them) |
| Met | Every case in scope has a recorded result |

A failed result is a recorded result: this item is about execution. Failures count against
`specs-green` and `defects-closed`, and a performance report's `fail` against `perf-checked`.

### `automation-traced`

| Status | When |
|---|---|
| No evidence | No mindmap; or the mindmap has `[E2E]` or `[API]` cases and the evidence has no `trace` |
| Not applicable | The mindmap has no `[E2E]` or `[API]` case |
| Not met | An `[E2E]` or `[API]` case has neither traced tests nor a `not_automated` reason |
| Met | Every one has tests, or a reason it is not automated (the reasons are listed) |

A traced id that is not in the results still counts here (with a warning); whether it passes is
`specs-green`'s question.

### `specs-green`

Only CI runs decide this item: a run counts as CI when it was parsed with `--source ci`. Local runs
cannot stand in for CI; they still appear in the traceability matrix and count as executed results.

For every traced test, the outcome is taken from the newest CI run that has it. A trace id without
its ` [project]` suffix matches every project, and the worst outcome among them counts.

| Status | When |
|---|---|
| Not applicable | A `trace` lists no test (every case is listed as not automated), or the mindmap has no `[E2E]` or `[API]` case |
| No evidence | No `trace` (when the mindmap has `[E2E]` or `[API]` cases, or there is no mindmap); no results file; only local runs; or a traced test is in no CI run |
| Not met | A traced test failed, passed only on retry (flaky), or was skipped in the newest CI run that has it |
| Met | Every traced test passed in the newest CI run that has it |

### `defects-closed`

Blocking severities come from `settings.blocking_severities`, compared case-insensitively with the
severity recorded for each bug.

| Status | When |
|---|---|
| No evidence | No `defects` in the evidence (the tracker was not queried) |
| Not met | An open bug at a blocking severity; a closed bug at a blocking or unknown severity recorded as not re-tested (`retested: false`); an unfiled bug at a blocking severity without `retested: true`; or a case whose manual result, or latest automated outcome, failed with no bug linked to it |
| No evidence | Nothing above, but an open or unfiled bug has no known severity, or a closed bug at a blocking or unknown severity has no re-test record |
| Met | Otherwise: no open blocking bug, every closed blocking bug re-tested, every failure linked to a bug. An empty defect list is met when no case failed |

Open bugs below the blocking severities are listed in the details, not counted against the item.
A bug linked from a case but absent from the defect list raises a warning: the query probably
missed it.

An **unfiled** bug was saved by bug-report but never filed, so nothing in the tracker says it was
closed. It counts as an open bug until something records a re-test of its fix (`retested: true`).
The reason or the details name every unfiled bug as not filed in the tracker.

### `perf-checked`

The item applies when the mindmap's Non-functional branch has a **performance** item: one that
mentions performance, latency, response time, throughput, load, a percentile (p95), Web Vitals
(LCP, INP, CLS, FCP, TTFB), requests per second, or a duration in milliseconds or seconds. A
Non-functional branch about accessibility or security alone does not make it apply. An
`applicability` entry overrides the detection either way.

| Status | When |
|---|---|
| Not applicable | No performance item in the mindmap, or an `applicability` entry says so (with its reason) |
| No evidence | It applies and no performance report is recorded; or there is no mindmap to tell |
| Not met | A recorded report's verdict is `fail` |
| Met | Every report passed; with `warn`, the reason says "passed with warnings" and names them |

Map each report's own verdict, as it is written, to `pass`, `warn` or `fail`:

| Report | `pass` | `warn` | `fail` | Not evidence (leave out, say why) |
|---|---|---|---|---|
| perf-k6, perf-locust | Verdict: pass | Verdict: near the limit | Verdict: fail | Verdict: not judged (no SLO) |
| perf-ui | Every budgeted metric good (within budget) | The worst metric needs improvement | A metric is poor | No budgeted metric could be measured |
| Another tool | Within every SLO or budget it states | Within, with a stated warning | Over an SLO or budget | No SLO or budget stated |

Quote the report's headline in `headline`, and give its date. List the cases the report measured in
`cases`: its verdict becomes their recorded result for `cases-executed`.

### `coverage-threshold`

| Status | When |
|---|---|
| No evidence | No coverage report recorded |
| Not met | The report's verdict is `fail` |
| Met | The report's verdict is `pass` |

From coverage-report: **At risk** (a gate below its bar) is `fail`; **Healthy** and **Passing, thin
margins** are `pass`; **Not measured** is not evidence. Prefer its `diff` scope, which measures the
files the change touched. Put the report's own sentence (metric, value, threshold) in `detail`.

### `open-questions`

| Status | When |
|---|---|
| No evidence | No mindmap |
| Not met | The mindmap's `Open questions` branch still lists a question (each is listed) |
| Met | The branch is absent, empty or says N/A |

A question counts as open while it sits in the branch, even with an answer written under it. Once
answered, the answer goes where it belongs in the mindmap (strategy, test data, a case) and the
question leaves the branch.

### `signoff`

| Status | When |
|---|---|
| No evidence | No sign-off recorded |
| Met | `signoff` names who signed off and when |

## Your own items

An item with `check: manual` is decided by the team: give its `id` and `text` in `readiness.dod`,
and record the confirmation in the requirement's `manual_items` (`status` met or not_met, `by`,
`date`, optional `link` and `note`). Without a confirmation it is **No evidence**. Ask the user;
never mark one yourself.

## Does not apply

`applicability: { "<item id>": { "applicable": false, "reason": "..." } }` makes an item **Not
applicable**, and the reason is shown. For `perf-checked`, `applicable: true` also forces the item
to apply when the mindmap has no performance item. Record an entry only when the user says so.

## Waivers

`waivers: [{ "item", "reason", "approved_by", "date" }]` turns a not-met or no-evidence item into
**Waived**. The report keeps the underlying status ("Waived, was: No evidence"), names who approved
it, and never counts it as met. A waiver on an item that is already met or not applicable is not
applied, with a warning. Record one only when the user gives all four fields.

## Stale evidence

Evidence dated more than `max_evidence_age_days` (default 14) before `generated_at` is flagged
**stale** in the checklist, in a sentence of the summary and in "Needs your review". Staleness never
changes a status: old evidence is still evidence, and the reader decides whether to refresh it.

| Can go stale | Never stale |
|---|---|
| Automated runs (their start time), manual results (the oldest result date), the defect query, performance and coverage reports, confirmations of your own items | The mindmap, the traceability, the sign-off |
