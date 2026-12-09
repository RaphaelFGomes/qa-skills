# Manual fallback (no Python 3)

Use only when `python3` is missing or the script cannot be found. Tell the user, because every
number now depends on hand arithmetic. The measurements are still raw collector results: compute
from those, never from memory. Write Markdown instead of HTML.

## 1. Median per metric

Sort the runs of a metric and take the middle value (the mean of the two middle values for an
even count). Ignore `null` runs. If every run is `null`, the median is "—".

## 2. Status against the budget

Pass at or below the "good" limit, warn up to the "poor" limit (or 25% above a single-number
budget), fail above. No budget: no status. A `null` median has no status.

Default limits (web-vitals "good" and "poor"):

| Metric | Good | Poor |
|---|---|---|
| LCP | 2500 ms | 4000 ms |
| INP | 200 ms | 500 ms |
| CLS | 0.1 | 0.25 |
| FCP | 1800 ms | 3000 ms |
| TTFB | 800 ms | 1800 ms |

## 3. Flags

- **Cold first run**: first run divided by the median of the others is 1.8 or more.
- **Noisy**: (max - min) / median above 0.5.
- **Unsupported**: every run reported the metric as unsupported: show "—".
- **Dev server**: any run lists `dev_markers`, or the host is a loopback address.
- **Hidden page**: any run with `hidden: true` is invalid: measure it again.

## 4. Flow steps

Per step: median `result_ms`, median `api_ms`, browser time = median result - median API (at least
0). Total of a flow: median of the per-run sums, not the sum of the step medians. Interaction
latency: the highest `latency_ms` of each run, then the median over runs. A step with a `null`
`result_ms` is inconclusive: say so, and leave it out.

Perceived wait for a step: up to 100 ms instant, up to 300 ms fast, up to 1 s noticeable, above
that slow.

## 5. Markdown report

```markdown
# UI performance - <title>
<generated_at> - <adapter> - <browser> - <viewport> - <throttling or "no throttling"> - <N> runs, median

**Diagnosis**: <one plain sentence: which budgets failed, or that all passed>

| Metric | Median | Budget | Status | Runs |
|---|---|---|---|---|

| Step | Time to result | API | Browser | Interaction latency |
|---|---|---|---|---|

Slowest requests (median run): <top three>

Caveats: <lab data, cold first run, unavailable metrics, no throttling, dev server>
```

Write it to `<paths.reports>/perf-ui-<YYYY-MM-DD>.md` after the user confirmed the preview.
