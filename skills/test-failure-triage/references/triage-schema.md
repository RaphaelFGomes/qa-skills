# `triage.json` — format `triage/1`

`triage.py analyze` writes this file. The agent then fills in `title`, `generated_at`, a
`decision` for every group seen in the latest run, and optional `subtitle` and `notes`.
`triage.py render` validates it, computes the counts, the headline and the hand-offs, and draws the
report. Everything else in the file comes from the results: do not edit it.

## Top level

| Field | Who writes it | Meaning |
|---|---|---|
| `schema` | analyze | Always `triage/1` |
| `title` | agent, required | `Test failure triage: <project.name>, <latest run label>` |
| `subtitle` | agent, optional | The scope, in one line |
| `generated_at` | agent, required | Today's date, `YYYY-MM-DD` |
| `latest` | analyze | The label of the latest run: the one the report is about |
| `runs` | analyze | Per run: `label`, `source`, `commit`, `branch`, `started_at`, `url`, `counts` (passed, failed, flaky, skipped), `errors` (how many run-level errors), `files` |
| `groups` | analyze, plus the agent's `decision` | Below |
| `tests` | analyze | Every test that failed or was flaky in at least one run, by id: `file`, `line`, `title`, `full_title`, `project`, `history` (one outcome per run, `null` when it did not run), `failing_runs`, `since`, `latest`, `stability`, `runs_executed`, `runs_failed`, `runs_flaky`, `flake_rate` |
| `warnings` | analyze | Warnings from the parser |
| `notes` | agent, optional | Sentences for the report's appendix: freshness, what was not checked, anything transcribed by hand |

## A group

```json
{
  "key": "G2",
  "kind": "test",
  "signature": "locator getByRole('button', { name: 'Borrow' })",
  "in_latest": true,
  "runs": ["CI #41", "CI #42"],
  "occurrences": 3,
  "tests": ["test/e2e/loans/01-borrow.spec.ts::Borrow › borrows a book [chromium]"],
  "files": ["test/e2e/loans/01-borrow.spec.ts"],
  "hint": {
    "category": "test",
    "confidence": "medium",
    "reasons": ["the element was never found or never became actionable: …"]
  },
  "example": {
    "run": "CI #42", "test": "…", "outcome": "failed",
    "message": "Error: locator.click: Test timeout of 30000ms exceeded. …",
    "stack": "…", "error_type": null,
    "location": "test/e2e/loans/01-borrow.spec.ts:14",
    "attachments": [{ "name": "trace", "path": "test-results/…/trace.zip" }]
  },
  "decision": null
}
```

- `kind`: `test` for test failures, `run-error` for run-level errors (no tests).
- `in_latest`: the group occurred in the latest run. Only these need a decision.
- `occurrences`: failures across all runs (one per test per run).
- `hint.category`: `app`, `test`, `environment` or `null` (no suggestion).
- `example`: the newest occurrence's last failed attempt.

## The decision

```json
{
  "category": "test",
  "confidence": "high",
  "evidence": [
    "Commit 3f2a1c9 renamed the button to 'Borrow this book' (src/catalog/BookCard.tsx:31).",
    "The requirement LIB-7 asks for a borrow action, not for a label."
  ],
  "next_step": "fix-test",
  "action": "Change the locator in test/e2e/loans/01-borrow.spec.ts:14 to the name 'Borrow this book'."
}
```

| Field | Rule |
|---|---|
| `category` | `app`, `test`, `environment` or `unknown` |
| `confidence` | `high`, `medium` or `low` |
| `evidence` | A list of sentences, each naming its source. At least one, except for `unknown` |
| `next_step` | `app`: `bug-report` or `investigate`. `test`: `fix-test` or `investigate`. `environment`: `rerun`, `ask-owner` or `investigate`. `unknown`: `investigate`, `rerun` or `ask-owner` |
| `action` | What exactly to do. Required for every next step except `bug-report` |
| `reason` | Why the hint was wrong. Required when `hint.category` is set and differs from `category` |

`render` rejects the file (exit 1) when `title` or `generated_at` is missing, when a group in the
latest run has no decision, or when a decision breaks a rule above. It warns about an `app`
decision with `low` confidence.

## What `render` computes

- **Counts per category** over the groups in the latest run: groups, distinct tests, occurrences.
- **Headline**: how many tests failed in the latest run, how many passed only on retry, the groups
  per category, and, with several runs, how many tests were flaky across them.
- **Verdict**: `bad` ("Action needed") when there is an `app` or `unknown` group or a run-level
  error in the latest run; `warn` ("Some failures") when there are only test or environment
  groups, or flaky tests; `good` ("All clear") otherwise. The label is shown next to the headline.
- **Hand-offs**: the groups per next step (`bug-report`, `fix-test`, environment, investigate).
- **Unstable tests**: `flaky` and `intermittent` tests, least stable first.

Groups seen only in earlier runs are listed apart in the report, with their decision when one was
given.
