# Metrics glossary

What each number in the report means, where it comes from, and what it cannot tell you. All values
are **lab data**: one machine, one network, one browser, a few runs. Field data from real users
differs.

Default budgets are the "good" rating thresholds in the `web-vitals` library
(GoogleChrome/web-vitals, version 6.2.3 when verified on 2026-12-09, `src/on*.ts`). "Poor" is the
upper bound of the "needs improvement" band. They are defined for real-user data at the 75th
percentile; the report applies them to lab medians and says so.

| Metric | Key | Good | Poor | Plain meaning |
|---|---|---|---|---|
| Largest Contentful Paint | `lcp` | 2500 ms | 4000 ms | When the biggest thing in view (a hero image, a heading block) has appeared. Core Web Vital |
| Interaction to Next Paint | `inp` | 200 ms | 500 ms | How quickly the page reacts after a click, tap or key press. Core Web Vital. Here: the worst interaction latency in a flow |
| Cumulative Layout Shift | `cls` | 0.1 | 0.25 | How much the layout jumps while loading. Core Web Vital. A score, not a time |
| First Contentful Paint | `fcp` | 1800 ms | 3000 ms | When the first text or image appears. Supporting metric |
| Time to First Byte | `ttfb` | 800 ms | 1800 ms | How long until the server's first byte arrives. Supporting metric |

LCP, INP and CLS are the Core Web Vitals. FCP and TTFB are supporting metrics: they have the same
rating thresholds in the library but are not Core Web Vitals.

## Metrics without a default budget

| Metric | Key | Plain meaning |
|---|---|---|
| DOMContentLoaded | `dcl` | When the HTML is parsed and deferred scripts have run |
| Load event | `load` | When the page and its sub-resources have finished loading |
| Transferred | `transfer_kb` | Kilobytes sent over the network (compressed), including cached entries as zero |
| Requests | `requests` | Number of network requests of the page, including the document |
| Time to result | `step` | One flow step: from the input event to the painted frame showing the result |

Give them a budget in `perf_ui.budgets` or in the user's message when the team has one.

## How the collectors measure

- **Page load** (`page-load.js`). Waits for the load event (at most 15 s), then one second more
  so late LCP candidates and layout shifts are recorded. TTFB, FCP, LCP and the timings are
  relative to the navigation start (or to activation for prerendered pages). LCP and CLS are read
  with a buffered `PerformanceObserver`, since the performance timeline does not list them
  directly. CLS is the largest session window of shifts without recent input (gap under 1 s,
  window under 5 s), the definition web.dev and the web-vitals library use. Requests are capped by
  the Resource Timing buffer at 250 entries: the collector flags `buffer_full`, and request count
  and size are then lower bounds.
- **Flow probe** (`flow-probe.js`). Starts the clock at the timestamp of the first input event of
  the step, stops it after two animation frames following the DOM change that satisfies the done
  condition, so the frame has been painted. API time is the span from the first request start to
  the last request end among the `fetch` and XHR calls of the step (a span, not a sum, since
  requests overlap). Browser time is the rest. Interaction latency comes from Event Timing entries
  and only exists for trusted input.
- **Unsupported metrics.** The collector lists which entry types the browser supports. A metric it
  cannot measure is `null` and shows as "—".

## What the report derives

| Term | Rule |
|---|---|
| Median | Middle of the runs (mean of the two middle values for an even count). At least 3 runs |
| Status | Pass at or below the "good" budget, warn up to the "poor" one, fail above. A single-number budget warns up to 25% over |
| Cold first run | The first run is kept in the median. It is flagged when it is at least 1.8 times the median of the others, or when it had fewer cached resources |
| Noisy runs | (max - min) / median above 0.5: add runs or check for background load |
| API vs browser | A flow's time split into API wait and browser work. 65% or more on one side names that side as the place to look first |
| Perceived wait | Up to 100 ms feels instant, up to 300 ms fast, up to 1 s noticeable, beyond that slow. A rule of thumb, used for the plain-language diagnosis |
| Compare | A delta under 5% counts as "about the same". A worse result inside the run-to-run spread of both targets is labelled "may be noise" |

## Limits to say out loud

- One browser, one machine: not a cross-browser or cross-device benchmark.
- Flow time excludes the time between steps and OS-level input latency, which no page API can see.
- Synthetic input produces no interaction latency.
- This measures one user. Behaviour under load is the job of `perf-k6` and `perf-locust`.
