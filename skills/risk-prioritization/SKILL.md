---
name: risk-prioritization
description: Re-ranks test coverage gaps by risk so a team tests the dangerous untested code first instead of chasing easy percentage points. Scores each gap on criticality, recent churn from git, blast radius and defect history from the tracker, applies a safety floor for untested irreversible operations, and writes two offline HTML reports - a plain manager view and a developer view. Use when the user asks what to test first, to prioritise coverage gaps, or to rank untested code by risk, after a coverage report.
argument-hint: "[repo | <package> | feature <id or path> | diff]"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/score_risk.py *), Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/render_risk.py *)
---

# Risk-Based Prioritization

A flat coverage report treats an untested audit-log line and an untested refund approval the same.
This skill answers a different question: which gaps are dangerous? It re-ranks existing gaps with
a transparent, explainable score, and writes two reports: a manager view and a developer view.

It never runs tests, never computes a coverage percentage and never writes test code. It consumes
a gap list that already exists; if there is none, it stops.

| Script | Does |
|---|---|
| `score_risk.py` | Gap list plus signals to scores, bands and ranking as JSON ([references/risk-model.md](references/risk-model.md)) |
| `render_risk.py` | That JSON plus a few words to the manager and developer HTML files |

## Ground rules

1. **Preview before writing.** Show the ranked result in the conversation and ask with
   `AskUserQuestion`: **Looks good** / **Edit something**. Looks good means write both HTML files
   now. There is no path that finishes without both files unless the user asks for none.
2. **Never fabricate.** The gap list comes from a real report. Scores come from the script. A
   signal that cannot be collected is dropped and declared, never guessed.
3. **Flag guesses** with `<!-- REVIEW -->` in the preview (a business name, a criticality you
   judged), plus a "Needs your review" list. The renderer strips the markers.
4. **No secrets.** Tracker access uses the user's existing CLI or MCP session. Never ask for a
   token in the chat and never write one to disk.
5. **English output.** Glossary terms stay verbatim.
6. **Report honestly**, including which signals were unavailable, which values were assumed, and
   which gaps the critical floor promoted. Declare any manual fallback.
7. **Settings come from**, in order: the user's message, `.qa-skills.yml`, discovery, asking.

## Step 0 — Settings and the gap list

Read `.qa-skills.yml` if present. Keys used (all optional):

```yaml
paths:
  reports: docs/qa/reports
risk:
  weights: {C: 0.30, H: 0.20, B: 0.35, D: 0.15}
  critical_globs: ["src/payments/**"]       # criticality 1.0
  low_globs: ["**/generated/**"]            # criticality 0.1
  danger_keywords: [refund, purge]          # replaces the built-in danger list
  window_days: 90                           # churn window
  defects:
    source: tracker                         # tracker | git | none
    query: "label:bug"                      # how to find bugs for a file or area
tracker:
  name: GitHub Issues
  how: cli                                  # mcp | cli | manual
  project: my-org/my-repo
```

Resolve the gap list, first match wins:

1. a `qa-coverage/1` JSON from `coverage-report` or `parse_coverage.py` named by the user or found
   in the conversation;
2. a gap list the user points to (a saved coverage report or a JSON list of `path`, `uncovered`,
   `pct`), copied faithfully;
3. otherwise **stop** and say: "No coverage gap list found. Run `/qa:coverage-report` first, then
   run this again. This skill re-ranks existing gaps; it does not measure coverage." Do not run a
   test suite and do not invent gaps.

Scope from the argument: `repo` (default), a package, `feature <id or path>`, or `diff`. Map it to
`--include GLOB` filters, or for `diff` to the files changed against the base branch.

## Step 1 — Collect what the script cannot

The script does git churn, the import scan and the path heuristics itself. You supply, in a
signals file ([references/risk-model.md](references/risk-model.md)):

- **Defects.** If the tracker is reachable (`tracker.how` is `cli` or `mcp`, with the user's own
  session), query it for bugs touching the gap files or areas, using `risk.defects.query` or a
  query you propose and the user confirms. Count per file, set `defects_queried: true`. If it is
  not reachable, say so and either use `--git-defects` (fix commits) or drop the signal.
- **Criticality and blast radius** where the repo tells you more than the path does: a
  requirement that marks a rule as critical, a state machine, an authorization check. Give a value
  and a one-line reason. Mark your own judgement `<!-- REVIEW -->` in the preview.
- **Plain names and reasons** for the HIGH and MEDIUM gaps: `label` (a business name, not a file
  path), `why` (one plain sentence), and optionally `test_first`.

Write the signals file and the narrative to a fresh temp folder outside the repo.

## Step 2 — Score

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/score_risk.py" --gaps "<gaps.json>" --root . \
  --signals "<tmp>/signals.json" --out "<tmp>/scored.json" [--weights C=0.3,H=0.2,B=0.35,D=0.15] \
  [--critical-glob G] [--low-glob G] [--include G] [--diff-base REF] [--git-defects]
```

- If `${CLAUDE_SKILL_DIR}` was not substituted, find the scripts with Glob
  `**/risk-prioritization/scripts/*.py`.
- Exit 1: the input is invalid (empty list, bad weights); fix and retry. Exit 2: usage or IO error.
- Read `signals_dropped`, `assumed_criticality`, `floor_promotions` and the warnings in the
  summary. They go into the preview.
- Weights are not asked for up front; they are adjusted through **Edit something**.
- No Python 3: [references/manual-fallback.md](references/manual-fallback.md).

## Step 3 — Preview and confirm

Show, in this order: a verdict sentence (how many HIGH gaps, start there); the ranked list, each
item with its band, its plain name, its score breakdown (`C .9 · H 1.0 · B .9 · D .7 -> 0.89`),
the uncovered count and the one-line reason; how the score was built (signals used, dropped and
assumed, weights marked default, floor promotions); a "Needs your review" list.

Ask with `AskUserQuestion`: **Looks good** / **Edit something**. For an edit (re-scope, change
weights, add or drop a signal, rename an item, show more rows) apply it, run the script again,
show again, ask again.

## Step 4 — Write both reports

Write the narrative (`title`, `project`, `scope`, `summary_sentence`, `recommendation`, optional
`labels` and `notes`; see the header of `render_risk.py`), then:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/render_risk.py" --scored "<tmp>/scored.json" \
  --narrative "<tmp>/narrative.json" --reports-dir "<paths.reports>"
```

It always writes two files into `<paths.reports>` (default `docs/qa/reports`):
`risk-prioritization-<YYYY-MM-DD>.html` (manager: banner, plain explanation, HIGH cards without file
paths, a chart with PNG and SVG download, collapsed detail) and
`risk-prioritization-<YYYY-MM-DD>-dev.html` (developer: counts, attack cards with paths and raw
signals, the master table, the method and the git commands). Exit 2 with "already exists" means
ask whether to overwrite (`--force`) or use another folder. Never hand-edit the HTML.

Report both paths, remind the user to email the file as an attachment, list dropped and assumed
signals and floor promotions, and suggest `e2e-playwright` or `e2e-cypress`, or the API skills, to
close the top gaps. Delete the temp folder.

## Checklist

- [ ] Gap list came from a real report, or the skill stopped; no suite was run
- [ ] Scope applied; only in-scope gaps ranked
- [ ] Each signal collected or dropped, never guessed; drops and assumed values declared
- [ ] Weights shown as default unless the settings changed them
- [ ] Critical floor applied and its promotions named
- [ ] Every ranked item has its breakdown and a plain reason
- [ ] Preview confirmed; then both HTML files written, no REVIEW markers in them
- [ ] Manager file has no raw file paths in its cards; developer file has paths and commands
- [ ] Temp files removed
