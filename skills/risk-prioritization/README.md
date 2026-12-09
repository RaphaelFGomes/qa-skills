# risk-prioritization

Turn a flat list of untested code into an ordered answer to "what should we test first?"

```
/qa:risk-prioritization
/qa:risk-prioritization feature checkout-coupons
/qa:risk-prioritization diff
```

(Installed by copying the folder instead of using the plugin? The command is `/risk-prioritization`.)

Run `coverage-report` first. This skill re-ranks the gaps it found and never measures coverage
itself.

## What you get

Two offline HTML files in `docs/qa/reports/`, written together:

| File | For | Contains |
|---|---|---|
| `risk-prioritization-<date>.html` | A manager | A verdict banner, a plain explanation, one card per HIGH gap with a business name and a reason (no file paths), MEDIUM items to plan for, a chart with PNG and SVG download, the full table collapsed |
| `risk-prioritization-<date>-dev.html` | The developer | Counts, attack cards with file paths and raw signals, the master table, the method, and the exact git commands used |

## How the score works

Each gap gets four signals between 0 and 1:

| Signal | Question | From |
|---|---|---|
| **C** Criticality | Does this code matter? | Settings, requirements, or the path |
| **H** Churn | Was it changed recently? | `git log` and the current diff |
| **B** Blast radius | If it breaks, how much is hit? | Import scan and operation danger |
| **D** Defect history | Has it broken before? | Your tracker, or fix commits (optional) |

They are combined with weights (B 0.35, C 0.30, H 0.20, D 0.15, shown as defaults) into a score:
0.66 or more is HIGH, 0.33 to 0.66 is MEDIUM, below is LOW. Two rules sit on top: an untested
irreversible or privileged operation cannot rank below MEDIUM, and inside a band larger gaps come
first.

Every item shows its breakdown and a plain reason. A signal that cannot be collected (no git, no
tracker) is dropped, the others are re-normalised, and the report says so. Nothing is guessed.

## Configuration (optional)

```yaml
risk:
  weights: {C: 0.30, H: 0.20, B: 0.35, D: 0.15}
  critical_globs: ["src/payments/**"]
  low_globs: ["**/generated/**"]
  danger_keywords: [refund, purge]
  window_days: 90
  defects: {source: tracker, query: "label:bug"}
tracker:
  name: GitHub Issues
  how: cli
```

See the [configuration reference](../../docs/configuration.md).

## Requirements

- A coverage gap list: the JSON from `coverage-report`, or a list copied from a real report.
- Python 3.9+ (standard library only) and `git` for the churn signal.
- A tracker CLI or MCP session if you want defect history from the tracker.

## Troubleshooting

| Symptom | Fix |
|---|---|
| "No coverage gap list found" | Run `/qa:coverage-report` first |
| Churn is missing | The folder is not a git repository, or the files have no history (shallow clone). Fetch more history |
| Many criticality values are "assumed" | Add `risk.critical_globs` or tell the skill which areas matter |
| Fan-in looks too high | It is a text scan of import lines, so common module names over-count. Give a blast value in the signals file |
| Reports already exist | Choose overwrite or another folder |
