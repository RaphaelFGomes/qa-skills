# Risk model, signals file and output schema

## Formula

```
risk = (wC*C + wH*H + wB*B + wD*D) / sum of the weights of the signals that are available
```

Each signal `C`, `H`, `B`, `D` is in `[0, 1]`. Dividing by the weights of the available signals is
the graceful-degradation mechanism: a signal that cannot be collected is dropped for that gap and
the remaining weights are re-normalised, so scores stay in `[0, 1]` and comparable.

Default weights, labelled "default, not a project rule" in every report:

| Signal | Weight | Why |
|---|---|---|
| B Blast radius | 0.35 | If it breaks, how much is hit. Dangerous or irreversible operations dominate |
| C Criticality | 0.30 | Does this code matter |
| H Churn | 0.20 | Likelihood: recently changed code breaks more |
| D Defect history | 0.15 | Likelihood, and the optional signal |

Weights come from the `risk.weights` settings or the user's message, as `C=0.3,H=0.2,B=0.35,D=0.15`
for `--weights`.

## Bands and the two override rules

| Score | Band |
|---|---|
| 0.66 or more | HIGH |
| 0.33 to below 0.66 | MEDIUM |
| below 0.33 | LOW |

1. **Critical floor.** A gap with blast radius at least 0.8 and coverage at most 5% (`--floor-pct`)
   cannot rank below MEDIUM. The output marks `promoted_by_floor` and the report says so.
2. **Tiebreaker.** Within a band, more uncovered lines come first (then higher score, then path).

## Signal rubrics

**C Criticality.** In order: a value in the signals file; a match with `risk.critical_globs` (1.0)
or `risk.low_globs` (0.1); path words about security, money or accounts (0.9); utility, config or
formatting words (0.2); core-logic words such as service, rule, domain, state (0.7); otherwise 0.5,
flagged "assumed" in the report. The path words are a heuristic. When you can read the code or a
requirement and know better, put the value and a reason in the signals file.

**H Churn.** In the current diff (`git diff <base>...HEAD` plus uncommitted and untracked files)
is 1.0. Otherwise by days since the last change: up to 7 days 0.8, up to 30 days 0.5, up to 90 days
0.3, older 0.1. Plus up to 0.2 for repeated change in the window: 0.04 per commit after the
first. Not a git repository, or no history for the file: dropped.

**B Blast radius.** The higher of two values. Fan-in is how many non-test source files have an
import-like line naming the module (0 files 0.1, 1-2 0.3, 3-5 0.5, 6-10 0.7, more 0.9); it is a
text scan, so it can over-count for common names. Danger class is 0.9 when the path names a
privileged, irreversible or state-changing operation (delete, publish, migrate, auth, payment,
refund, lock, override, and similar; `risk.danger_keywords` replaces the list). A value in the
signals file wins.

**D Defect history.** Defects touching the file in the window: 0 gives 0, 1-2 gives 0.4, 3-5 gives
0.7, 6 or more gives 1.0. Source: counts from the tracker, put in the signals file; or fix commits
in the last 365 days with `--git-defects`; otherwise dropped.

## Signals file (`--signals`)

Written by the skill from what it read in the repo and the tracker. Every key is optional.

```json
{
  "defects_queried": true,
  "files": {
    "src/loans/refund_service.py": {
      "label": "Refund approval",
      "why": "Money leaves the system here and nothing tests it.",
      "criticality": 0.9, "criticality_reason": "handles refunds",
      "blast": 0.9, "blast_reason": "called by every checkout path",
      "defects": 4,
      "test_first": "Approve a refund above the limit and expect a rejection"
    }
  }
}
```

`defects_queried: true` means the tracker was queried successfully, so a file with no entry has
zero defects rather than an unknown count. Leave it out when the tracker was not reachable.
`label`, `why` and `test_first` are words for the reports; the other keys feed the score.

## Output (`qa-risk/1`)

`score_risk.py --out` writes: `source` (where the gaps came from and their date), `weights`,
`weights_are_default`, `bands`, `floor`, `window_days`, `diff_base`, `signal_availability` (per
signal: weight, `available_for`, `of`), `defects_source`, `commands` (the git commands run, shown in
the developer report), `counts`, `total_uncovered`, `warnings`, and `gaps[]`. Each gap has `rank`,
`path`, `package`, `uncovered`, `pct`, `signals` (null when dropped), `basis` (a plain reason per
signal), `assumed`, `raw` (churn details, fan-in, defects), `risk`, `band`, `promoted_by_floor`,
and the optional `label`, `why`, `test_first`.

## Input gap list

A `qa-coverage/1` document (see [coverage-data.md](coverage-data.md)) or a JSON list of
`{"path", "uncovered", "pct"}` items copied from a real report. A gap is a file with uncovered
code. The skill never builds one from memory.
