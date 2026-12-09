# Measurements schema

The agent writes one JSON file with the raw results the collectors returned.
`scripts/render_perf_report.py` validates it, computes every median, status, flag and diagnosis
sentence, and renders the HTML. Nothing in the file is a derived number.

```
python3 render_perf_report.py <measurements.json | -> [--out REPORT.html] [--check]
```

- `--check` validates and prints the JSON summary, writing nothing (used for the preview).
- `-` reads from stdin (then `--out` is required unless `--check`).
- Exit codes: `0` ok (warnings possible), `1` validation errors, `2` usage or IO error. Errors and
  warnings are human-readable on stderr; stdout carries the JSON summary.

## Top level

| Key | Type | Required | Meaning |
|---|---|---|---|
| `title` | string | yes | Report title |
| `subtitle` | string | no | One line: what was measured, in which state (for example "STAGING, cart with three items") |
| `generated_at` | string | yes | Date and time taken from the browser, for example `2026-01-15 14:05` |
| `adapter` | `chrome-devtools` \| `playwright` \| `safari` \| `manual` | yes | How the browser was driven |
| `conditions` | object of strings | no | `viewport`, `cpu_throttling`, `network`, anything that shaped the numbers. Only what was really applied |
| `budgets` | object | no | Overrides of the defaults, see below |
| `notes` | string[] | no | Caveats shown in the report (an extra traced load, how state was reset) |
| `targets` | object[] | yes | One target, or two to compare |

## `budgets`

Keys: `ttfb`, `fcp`, `lcp`, `cls`, `inp`, `step`, `dcl`, `load`, `transfer_kb`, `requests`.

| Value | Meaning |
|---|---|
| a number | The "good" limit. Warn up to 25% above, fail beyond |
| `[good, poor]` | Both limits (`good` at most `poor`) |
| `null` | No budget for this metric |

Without an override, `ttfb`, `fcp`, `lcp`, `cls` and `inp` use the web-vitals thresholds (see the
glossary). `step` is the time to result of one flow step.

## `targets[]`

| Key | Type | Meaning |
|---|---|---|
| `label` | string, required | Shown in the report, for example `STAGING · Checkout` |
| `environment` | string | The environment name as in `.qa-skills.yml` |
| `url` | string | Target URL. Query strings and fragments are dropped in the report. Used to detect loads that landed elsewhere |
| `loads` | object[] | At least 3 results of `page-load.js`, in run order |
| `flow` | object | A flow measurement, see below |
| `insights` | `{name, text}[]` | Chrome trace insights, text taken from the tool |

A target needs `loads`, `flow` or both. Compare mode needs two targets measured the same way.

### A load result (`page-load.js`, unchanged)

`ttfb`, `fcp`, `lcp`, `cls`, `dcl`, `load` (numbers or `null`), `transfer_kb`, `requests`, `cached`,
`buffer_full`, `top` (slowest requests: `name`, `type`, `ms`, `size_kb`, `status`), `supported`
(`lcp`, `cls`, `inp`), `dev_markers`, `hidden`, `viewport`, `ua`, `url`, `collector`. A `hidden:
true` run is rejected: measure it again with the window in front.

### `flow`

```json
{
  "name": "Apply a coupon",
  "steps": ["Open the cart drawer", "Apply coupon SAVE10"],
  "runs": [
    [ {"result_ms": 248, "latency_ms": 56, "api_ms": 0, "requests": [], "trusted": true, "hidden": false},
      {"result_ms": 1310, "latency_ms": 64, "api_ms": 980, "requests": [{"url": "https://staging.example.com/api/coupons/validate", "ms": 610, "status": 200}], "trusted": true, "hidden": false} ],
    [ ... one list of results per run, one result per step ... ]
  ]
}
```

At least 3 runs. Each run holds exactly one result per step, as `flow-probe.js` returned it:
`result_ms` (time to the painted result), `latency_ms` (interaction latency, `null` for untrusted
input), `api_ms`, `requests`, `trusted`, `hidden`, `timed_out`. `result_ms: null` marks an
inconclusive step: it is reported as such and left out of the medians. A result with an `error`
key or `hidden: true` is rejected.

## Minimal example

```json
{
  "title": "Password reset page load",
  "generated_at": "2026-01-15 14:05",
  "adapter": "playwright",
  "targets": [
    {
      "label": "STAGING · Password reset",
      "url": "https://staging.example.com/password-reset",
      "loads": [
        {"ttfb": 180, "fcp": 620, "lcp": 910, "cls": 0.02, "dcl": 700, "load": 1150, "transfer_kb": 540.2, "requests": 28},
        {"ttfb": 170, "fcp": 600, "lcp": 880, "cls": 0.02, "dcl": 690, "load": 1120, "transfer_kb": 540.2, "requests": 28},
        {"ttfb": 175, "fcp": 610, "lcp": 890, "cls": 0.02, "dcl": 695, "load": 1130, "transfer_kb": 540.2, "requests": 28}
      ]
    }
  ]
}
```
