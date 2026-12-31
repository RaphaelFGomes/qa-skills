# The evidence file — `readiness/1`

The agent gathers the evidence into one JSON file; `scripts/readiness.py build` reads it, computes
the checklist and writes the reports. Everything the report says comes from this file, so it is a
contract. Paths inside it are relative to `--root` (the repo root).

## Contents

- [Layout](#layout)
- [Top level](#top-level)
- [Requirement](#requirement)
- [Errors and warnings](#errors-and-warnings)
- [Commands](#commands)

## Layout

```json
{
  "schema": "readiness/1",
  "generated_at": "2026-12-16 14:05",
  "scope": "requirement",
  "project": "Demo Library",
  "settings": { "blocking_severities": ["Critical", "Major"], "max_evidence_age_days": 14 },
  "notes": ["Manual results exported from the test-management tool on 2026-12-15."],
  "requirements": [
    {
      "id": "LIB-12",
      "title": "Reserve a book that is on loan",
      "slug": "lib-12",
      "mindmap": "docs/qa/lib-12/lib-12-mindmap.txt",
      "results": "/tmp/readiness-lib-12/runs.json",
      "trace": [
        { "case": 1, "tests": ["tests/e2e/reservations.spec.ts::Reservations › reserves a book that has no copy on the shelf"],
          "basis": "the spec reserves the book and asserts the Reserved button and My reservations", "confidence": "high" },
        { "case": 8, "not_automated": "Measured by the load test; its verdict is under performance" }
      ],
      "manual_results": [
        { "case": 6, "status": "Passed", "date": "2026-12-15", "source": "Test-management export, run 88" },
        { "title": "Verify the reservation flow works with a screen reader", "status": "Failed",
          "date": "2026-12-15", "bug": "#44", "source": "Test-management export, run 88" }
      ],
      "defects": {
        "query": "gh issue list --search \"LIB-12\" --state all --json number,title,state,stateReason,labels,url,body,closedAt --limit 200",
        "source": "gh CLI",
        "date": "2026-12-16",
        "items": [
          { "id": "#41", "title": "Queue position skips a member after a cancellation", "url": "https://tracker.example.com/issues/41",
            "state": "closed", "severity": "Major", "retested": true },
          { "id": "#44", "title": "Queue position is not read out by a screen reader", "state": "open", "severity": "Major" }
        ]
      },
      "perf": [
        { "tool": "perf-k6", "report": "docs/qa/reports/perf-k6-2026-12-15.html", "date": "2026-12-15",
          "verdict": "pass", "headline": "Holds 50 members within the SLOs: p95 310 ms, no errors",
          "cases": [8] }
      ],
      "coverage": { "report": "docs/qa/reports/coverage-report-2026-12-14.html", "date": "2026-12-14",
                    "verdict": "pass", "detail": "Lines 86% on the changed files (threshold 80%)" },
      "signoff": { "by": "Product owner", "date": "2026-12-01", "link": "https://tracker.example.com/issues/12" }
    }
  ]
}
```

A release has `"scope": "release"`, `"release": { "name": "1.4" }` and one entry per requirement
in `requirements`.

## Top level

| Field | Required | Meaning |
|---|---|---|
| `schema` | yes | `readiness/1` |
| `generated_at` | yes | When the evidence was collected: `YYYY-MM-DD`, a time may follow. Evidence age is counted from this day |
| `scope` | yes | `requirement` (exactly one requirement) or `release` |
| `release` | for a release | `name`, and optionally `date` (the planned release date, shown in the header) |
| `title` | no | Report title. Default: `<id> - <title>` of the requirement, or `Release <name>` |
| `project` | no | Shown in the header (`project.name`) |
| `settings` | no | Below |
| `dod` | no | The checklist, in order. Default: the built-in list in [dod-checks.md](dod-checks.md) |
| `notes` | no | Strings shown under Notes, for anything the reader should know about the evidence |
| `requirements` | yes | A non-empty list (below) |

**`settings`**

| Field | Default | Meaning |
|---|---|---|
| `blocking_severities` | `["Critical", "Major"]` | Severities that block, in the tracker's own words; compared case-insensitively |
| `max_evidence_age_days` | `14` | Evidence older than this is flagged stale (a whole number, at least 1) |
| `include_tags` | `["E2E", "API", "E2E-COSTLY", "MANUAL"]` | Tags whose cases must have a recorded result; untagged cases always count |

**`dod`** entries are a built-in id as a string (`"specs-green"`), or an object: `{ "id":
"specs-green", "text": "Specs pass in CI" }` renames a built-in item; `{ "id": "security-review",
"text": "The security review is recorded", "check": "manual" }` adds an item the team decides.

## Requirement

| Field | Meaning |
|---|---|
| `id`, `title` | At least one; a missing one is taken from the mindmap's root (`ID - Title`) |
| `slug` | The lowercase ID used in file names (informational) |
| `mindmap` | Path to the mindmap `.txt` |
| `results` | Path to the `runs.json` written by `parse_results.py` (`test-results/1`); absolute when it sits in the temp directory |
| `trace` | The traceability: which automated tests prove which case (below) |
| `manual_results` | Results from the test-management tool or the user (below) |
| `defects` | The tracker query and the bugs it found (below). Left out: the tracker was not queried |
| `perf` | Performance reports: a list, or one object (below) |
| `coverage` | The one coverage report that decides the item (below) |
| `signoff` | `by` and `date` of the stakeholder's sign-off, and a `link` when there is one |
| `manual_items` | Confirmations of the team's own items, keyed by item id: `status` (`met` or `not_met`), `by`, `date`, optional `link` and `note` |
| `applicability` | Items that do not apply, keyed by item id: `{ "applicable": false, "reason": "..." }`. For `perf-checked`, `applicable: true` forces it to apply |
| `waivers` | A list of `{ "item", "reason", "approved_by", "date" }`, all four required |

A requirement can leave out anything it has no evidence for: the items that need it become **No
evidence**. `trace` and `manual_results` need the mindmap, which gives the case numbers.

**`trace` entries**

| Field | Meaning |
|---|---|
| `case` | The case number printed by `readiness.py cases` |
| `tests` | Test ids as `runs.json` writes them. Without the ` [project]` suffix, an id matches the test in every project |
| `not_automated` | Instead of `tests`: why the case is not automated, in the team's words |
| `basis` | How the match was confirmed, shown in the traceability matrix (a warning when missing) |
| `confidence` | `high`, `medium` or `low` (a warning when missing). `medium` and `low` go to "Needs your review", with the basis |
| `bug` | Optional: the bug that a failure of these tests is linked to |

Two entries for one case are merged, with a warning. A case with both `tests` and
`not_automated` is an error.

**`manual_results` entries**

| Field | Meaning |
|---|---|
| `case` or `title` | The case number, or the case title as in the mindmap (without its tag; case, spacing and a final period are ignored). Use the title for exports from a test-management tool: its numbers are not the mindmap's |
| `status` | As the tool writes it. Known: Passed, Pass, Failed, Fail, Blocked, Not applicable, N/A, Untested, Not run, Not executed, Retest, In progress, Active, Paused, To do, Executing, Aborted, Skipped, Invalid, in any case. Unknown values count as not run, with a warning |
| `date` | When the result was recorded. For several results of one case, the latest date wins (the later entry when dates tie or are missing) |
| `source` | Where it came from: the tool and run, an export file, "the user" |
| `bug` | The bug linked to a failure |

Statuses count as: passed; failed; blocked; not applicable; and not run (untested, not run, not
executed, retest, in progress, active, paused, to do, executing, aborted, skipped, invalid). Only
not run means "no recorded result".

**`defects`**

| Field | Meaning |
|---|---|
| `query` | The exact query that was run (a warning when missing) |
| `source` | The tool: `gh CLI`, `Jira MCP`, `the user` |
| `date` | When the query was run (a warning when missing) |
| `items` | The bugs found; an empty list when the query found none. A bug bug-report saved but nobody filed goes here too, with `state: unfiled` |

Each item: `id` (required), `title`, `url` (kept only when it starts with `http://` or
`https://`), `state` (`open` or `closed`, any case; `unfiled` for a bug that is not in the tracker,
with its file's path as `id`), `severity` (as the tracker or the bug's file writes it; leave it
out when nothing says), `retested` (`true` or `false` only when something records it; otherwise
leave it out).

**`perf` entries**: `report` (required: the report it was read from), `verdict` (`pass`, `warn` or
`fail`, mapped from the report as [dod-checks.md](dod-checks.md#perf-checked) explains), `tool`,
`date`, `headline` (the report's own sentence) and `cases` (optional: the numbers of the cases the
report measured; its verdict is their recorded result).

**`coverage`**: one object with `report` (required), `verdict` (`pass` or `fail`), `date` and
`detail` (the report's own sentence: metric, value, threshold).

## Errors and warnings

The script stops with exit 1 on an error, and lists warnings without stopping.

| Errors (fix the file) | Warnings (shown in the report) |
|---|---|
| Wrong `schema`; missing or unreadable `generated_at`; `scope` not `requirement` or `release`; several requirements with scope `requirement`; a release without `release.name`; a `settings` value of the wrong type | A traced test id not found in the results (when some other id is found) |
| A requirement listed twice, or with neither `id` nor `title` | A trace without `confidence` or `basis` |
| A mindmap that is not a `.txt`, cannot be read, or has a broken indentation | A manual result whose title matches no case (the result is left out) |
| A results file that is not `test-results/1` | A manual status the script does not know (counted as not run) |
| `trace` or `manual_results` without a mindmap; a case number that is not in the mindmap; a trace with neither tests nor a reason, or with both | A bug linked from a case but missing from the defect list |
| No traced test id at all matches the results | A defect list without `query` or `date` |
| `defects` without an `items` list; a defect without `id`, with a `state` other than open, closed or unfiled, or a non-boolean `retested` | A perf or coverage entry without `date`; a perf entry without `headline` |
| A perf or coverage `verdict` outside its values, or without `report`; `coverage` given as a list; perf `cases` that are not case numbers of the mindmap, or given without a mindmap | A waiver on an item that is already met or not applicable (not applied) |
| A `dod` entry that is unknown, duplicated, or a manual item without text | `manual_items` naming an item that is not a manual item of the checklist |
| `applicability` or `waivers` naming an item that is not in the checklist; `manual_items`, `applicability` or `waivers` missing a required field | |

## Commands

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/readiness.py" cases <mindmap.txt> [--include E2E,API,E2E-COSTLY,MANUAL]
python3 "${CLAUDE_SKILL_DIR}/scripts/readiness.py" suggest <mindmap.txt> <runs.json> [--tags E2E,API] [--top 3]
python3 "${CLAUDE_SKILL_DIR}/scripts/readiness.py" build <evidence.json> [--root <repo>] --check
python3 "${CLAUDE_SKILL_DIR}/scripts/readiness.py" build <evidence.json> [--root <repo>] --html <out.html> --md <out.md>
```

Exit codes: `0` ok (read the warnings), `1` validation errors, `2` usage or IO error (a missing
file, no `--check`, `--html` or `--md`). stdout is a JSON summary: the verdict, each item's status
per requirement, blockers, missing and stale evidence, review items and warnings.
