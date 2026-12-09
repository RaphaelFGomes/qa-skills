# perf-ui

Measure how fast a page loads and how fast a user flow responds, in a real browser, and get one
HTML report that explains the result in plain language.

```
/qa:perf-ui the checkout page on STAGING
/qa:perf-ui the "apply a coupon" flow on STAGING
/qa:perf-ui password reset on DEV vs STAGING
```

(Installed by copying the folder instead of using the plugin? The command is `/perf-ui`.)

## What you get

One self-contained HTML file, `docs/qa/reports/perf-ui-<YYYY-MM-DD>.html`. It opens offline from an
email attachment.

- A **diagnosis** written for someone who does not know what an LCP is: how the page or flow feels,
  where the time goes, which budgets are broken.
- **Page load** against budgets: median of N runs for Largest Contentful Paint, layout shift, First
  Contentful Paint, Time to First Byte, load time, size and requests, with the individual runs and
  the cold first run flagged.
- **Flows**: time from the input to the painted result per step, split between API and browser, plus
  interaction latency.
- **Compare**: two environments, or before and after, side by side with deltas. A difference inside
  the run-to-run noise is labelled as such.
- The slowest requests, and (with Chrome) the insights the browser's trace found.
- Charts as SVG with Download PNG and Download SVG.

## Honest by design

- A metric the browser could not measure shows as "—". It is never estimated.
- Runs measured in a hidden window are rejected, because the numbers would be wrong.
- Every number comes from a script running in the page. A bundled script computes the medians and
  the diagnosis, so the same measurements always give the same report.
- The report names the browser, the adapter and the conditions, and says plainly when there was no
  throttling, or when the target was a hot-reloading dev server.
- Budgets default to the Core Web Vitals "good" thresholds from the web-vitals project. They are
  meant for real-user data; here they are applied to lab medians and the report says so.
- No credentials: you log in to the browser first. The skill never asks for or types a password.

## Which browser tool does it use

It drives whichever MCP server your session has. It finds the tools by name:

| Adapter | Can throttle CPU and network | Trace insights | Notes |
|---|---|---|---|
| Chrome DevTools MCP | Yes | Yes | The most complete. Needs Node.js and Chrome |
| Playwright MCP | No | No | Pre-1.0. Chrome, Firefox, WebKit or Edge; LCP and CLS depend on the engine |
| Safari MCP | No | No | LCP, CLS and INP partial. Safari window must be in front |
| Manual | No | No | You paste a small script into your own browser console and paste the result back |

Full matrix, setup and per-adapter steps: [references/adapters.md](references/adapters.md).

## How it works

1. Finds the browser adapter. If none is connected it prints the setup, or offers the manual route.
2. Builds a plan from your message and `.qa-skills.yml`: targets, runs, budgets, viewport. It warns
   about dev servers and asks before running any flow that creates or changes data.
3. Waits for you to log in, if the target needs it.
4. Loads each page N times (default 5) and runs each flow N times, with real input, measuring from
   the input event to the painted result.
5. Shows a preview with the diagnosis and the tables. You confirm or ask for edits. Then it writes
   the report.

## Configuration (optional)

Add any of these to `.qa-skills.yml`. Anything missing is discovered or asked once. See the
[configuration reference](../../docs/configuration.md).

```yaml
paths:
  reports: docs/qa/reports
environments:
  - name: STAGING
    url: https://staging.example.com
default_environment: STAGING
perf_ui:
  adapter: chrome-devtools
  runs: 5
  viewport: 1366x768
  throttling: { cpu: 4, network: Fast 4G }    # Chrome DevTools MCP only
  budgets: { lcp: 2500, load: 3000, transfer_kb: [1500, 2500] }
  pages:
    - { name: Checkout, path: /checkout }
  flows:
    - name: Apply a coupon
      path: /cart
      steps:
        - label: Apply coupon SAVE10
          do: "type SAVE10 in the coupon field, then click 'Apply'"
          done: { text: "Coupon SAVE10" }
```

## Requirements

- A browser MCP server in your session (Chrome DevTools MCP, Playwright MCP or Safari MCP), or
  willingness to paste a script in your browser console.
- Python 3.9 or later (standard library only) for the bundled script. Without it the skill computes
  by hand and writes Markdown.
- The target must be reachable from your machine. Starting a dev or preview server is up to you.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| "measured while the page was hidden" | The browser window was in the background. Bring it to the front and measure again |
| Loads "ended on /login" | Not logged in. Log in in the driven browser and run again |
| LCP or CLS shows "—" | The browser does not implement it (see the matrix). It is not estimated |
| "dev-server markers found" | The target hot-reloads. Measure a production build or preview server |
| A flow step is "inconclusive" | The done condition never became true. Fix the selector or text and run again |
| Numbers differ a lot between runs | Background load, or state not reset between runs. Add runs, close other apps |
| The first run is much slower | Caches were cold. This is real for first-time visitors; the report flags it |

## Files

| Path | Purpose |
|---|---|
| `SKILL.md` | The instructions Claude follows |
| `references/adapters.md` | Capability matrix and steps per browser tool |
| `references/metrics-glossary.md` | What each metric means and how it is measured |
| `references/measurements-schema.md` | The JSON the script reads |
| `references/manual-fallback.md` | How to compute without Python |
| `assets/collectors/page-load.js` | Script evaluated in the page for each load |
| `assets/collectors/flow-probe.js` | Script that times one flow step |
| `scripts/render_perf_report.py` | Validates the measurements, computes, renders the HTML |
| `assets/template.html` | The report template |
