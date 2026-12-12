---
name: perf-ui
description: Measures how fast a web page loads and how fast a user flow responds, in a real browser driven through an MCP server (Chrome DevTools MCP, Playwright MCP or Safari MCP, whichever the session has). Runs each target several times, reports medians against budgets that default to the Core Web Vitals good thresholds, flags the cold first run, splits flow time between API and browser, can compare two environments, and writes a self-contained HTML report with a plain-language diagnosis. Never invents a metric the browser did not return. Use when the user asks how fast a page or flow is, wants a page-load or Web Vitals check, a performance budget check, a before-and-after or environment comparison, or UI performance numbers for a feature.
argument-hint: "<page or URL, or flow description> [vs <second target>]"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/render_perf_report.py *)
---

# UI Performance

Measures the performance a user sees in a real browser, then writes one HTML report that a person
who does not know what an LCP is can still read. Three modes:

- **load**: one page, N loads, medians against budgets, slowest requests.
- **flow**: a user interaction or journey (filter a table, apply a coupon), timed from the input
  event to the painted result, with the time split between API and browser.
- **compare**: two targets side by side (two environments, or before and after a change).

The browser is driven through whichever **adapter** the session offers. The skill never assumes
one: see [references/adapters.md](references/adapters.md) for the capability matrix and the steps
per adapter. The numbers come from two small scripts evaluated in the page
(`assets/collectors/page-load.js`, `assets/collectors/flow-probe.js`). A bundled script computes
every median, status and diagnosis. Metric definitions:
[references/metrics-glossary.md](references/metrics-glossary.md). Measurement file format:
[references/measurements-schema.md](references/measurements-schema.md).

## Ground rules

1. **Preview before writing.** The report is written only after the user confirms the preview.
   Scratch files go to the system temp directory.
2. **Never fabricate.** Every number is a value a collector or tool returned. A metric the browser
   cannot measure stays `null` and renders as "—". Never estimate, never fill a gap with a typical
   value. A step that never reached its done condition is inconclusive, not a number.
3. **Flag guesses.** Anything inferred (a done condition, a page route, a budget) gets
   `<!-- REVIEW -->` in the preview and a line in "Needs your review". Markers never reach the
   report.
4. **No secrets.** The skill never scripts credentials and never asks for a password in the chat.
   The user logs in to the browser the adapter drives before the run. Never type a password or a
   token into a field.
5. **Honest conditions.** Say which browser, which adapter, which viewport and which throttling
   (or none) produced the numbers. Lab numbers from one machine are not field data: the report
   says so.
6. **Report failures as failures.** A navigation that landed on a login page, a hidden window, a
   dev server: say so, with the evidence, and offer to re-measure.
7. **English output.** Glossary terms (`project.glossary`) stay verbatim.
8. **Settings come from**, in order: the user's message, `.qa-skills.yml`, discovery, asking the
   user. Never invent a URL or hostname.

## Step 0 — Settings

Read `.qa-skills.yml` if it exists. Keys this skill uses (all optional):

```yaml
paths:
  reports: docs/qa/reports          # the HTML goes to <reports>/perf-ui-<YYYY-MM-DD>.html
environments:                       # targets come from environments[].url
  - name: STAGING
    url: https://staging.example.com
default_environment: STAGING
perf_ui:
  adapter: chrome-devtools          # preferred: chrome-devtools | playwright | safari
  runs: 5                           # loads or flow runs per target, at least 3
  viewport: 1366x768                # width x height
  throttling:                       # only the Chrome DevTools adapter can apply it
    cpu: 4                          # slowdown factor, 1 = none
    network: Fast 4G                # Slow 3G | Fast 3G | Slow 4G | Fast 4G
  budgets:                          # a number is the "good" limit; [good, poor] sets both; null drops it
    lcp: 2500
    fcp: 1800
    ttfb: 800
    cls: 0.1
    inp: 200                        # interaction latency in flows
    step: 1000                      # time to result of one flow step, in ms
    load: 3000
    transfer_kb: [1500, 2500]
    requests: 80
  pages:
    - name: Checkout
      path: /checkout               # joined to the environment's url
  flows:
    - name: Apply a coupon
      path: /cart
      writes_data: false            # true: the flow creates or changes records
      steps:
        - label: Open the cart drawer
          do: "click the button named 'Cart'"
          done: { selector: "[data-testid=cart-drawer]" }
        - label: Apply coupon SAVE10
          do: "type SAVE10 in the coupon field, then click 'Apply'"
          done: { text: "Coupon SAVE10" }
```

`done` is what the user sees when the step has finished: a CSS `selector` (visible), a `text` (alone,
or inside the selector's elements), and optionally `gone` (a selector that must have disappeared).
It must be false before the action. Only values the user gave, or that you read in the app's
source, belong there: otherwise ask, or mark them `<!-- REVIEW -->`.

Resolve what is missing:

- **Targets.** For each target, an environment name from `environments[]` (or the user's URL) plus
  a page path. If the user named a page but not a route, look for it in the app's router or
  sitemap, or ask. Never guess a hostname. For `compare`, two targets: two environments with the
  same path, or two URLs.
- **Default environment.** If the user named none and there is no `default_environment`, ask,
  offering the configured names.
- **Runs.** Default 5, at least 3 (a median needs three samples).
- **Budgets.** The defaults are the web-vitals "good" thresholds: LCP 2500 ms, INP 200 ms, CLS
  0.1, FCP 1800 ms, TTFB 800 ms. Warn up to the "poor" threshold (4000, 500, 0.25, 3000,
  1800). Metrics without a default budget (DOMContentLoaded, load, transfer size, requests, step
  time) are shown without a status unless the user or the config gives one. A single number
  sets the "good" limit and warns up to 25% above it.
- **Anything you asked for**, offer to save to `.qa-skills.yml` at the end.

## Step 1 — Find the browser adapter

Look at the MCP tools the session has (search the deferred tools if the session lists them by
name only). Match on tool names, since the server name is the user's choice:

| If the session has tools such as | Adapter |
|---|---|
| `performance_start_trace`, `evaluate_script`, `navigate_page`, `emulate` | `chrome-devtools` (Chrome DevTools MCP) |
| `browser_evaluate`, `browser_navigate`, `browser_network_requests` | `playwright` (Playwright MCP) |
| `navigate_to_url`, `evaluate_javascript`, `page_interactions` | `safari` (Safari MCP) |

Then choose:

- One adapter found: use it. Several found: use `perf_ui.adapter` or the user's choice, else ask,
  and mention which one can throttle (see the matrix in
  [references/adapters.md](references/adapters.md)).
- None found: do not pretend. Show the setup from the reference for the user to apply (never
  change the agent's MCP configuration yourself), or offer the **manual** adapter: the user pastes
  a collector into their own browser's console and pastes the JSON back. The skill can still build
  the report from that.

Tell the user, in two or three lines, what this adapter can and cannot measure (the matrix row),
before measuring. For example, with Playwright MCP: "No CPU or network throttling, so numbers
reflect this machine and network."

Never fake a measurement without a browser.

## Step 2 — Plan, and the checks that can invalidate the run

Resolve the plan and echo it: mode, targets (environment and full URL), runs, budgets, viewport,
throttling, adapter, and the steps for a flow. Then check:

1. **Dev servers.** Warn when a target looks like a hot-reload development server: a loopback host
   (`localhost`, `127.0.0.1`, `[::1]`), an environment named like DEV that serves unbundled
   modules, or, after the first load, `dev_markers` in the collector's output. Unbundled modules
   and live reload make load timings meaningless. Ask the user to point at a production build or a
   preview server, or to confirm they want the numbers anyway (they are then labelled). The skill
   cannot start a server: do not try.
2. **Data effects.** If a flow creates, edits or deletes records (`writes_data: true`, or the
   steps say so), tell the user what each run will create, how many times (the run count), and
   whether it can be cleaned up. Never run a flow that writes data against a shared environment
   without an explicit go-ahead on the number of runs.
3. **Login.** If the target needs a session, tell the user to log in in the browser the adapter
   drives, and wait. Do not script the login, do not read credentials.
4. **Production.** If an environment looks like production, say that load tests are not the same as
   this single-user check, and that a write flow must not run there.

Ask with `AskUserQuestion` only when a check fires (dev server, writes data, login needed): offer
the safe option first. Otherwise just state the plan and go on.

## Step 3 — Prepare the browser

Per adapter, from [references/adapters.md](references/adapters.md):

1. **Window in front.** A hidden tab throttles timers and freezes paint, so every number would be
   wrong. The collectors report `hidden: true` and the script rejects those runs. Verify before
   the first run and again between runs.
2. **Viewport**, from `perf_ui.viewport` or the user. Record it.
3. **Throttling**, only if the adapter supports it and the user wants it. Apply CPU and network
   together in one call where the adapter says each call replaces the previous settings. Record
   what you set under `conditions`. Without throttling, say so in `conditions` or the notes.
4. **Timestamp.** Get the date and time from the browser (evaluate
   `() => new Date().toLocaleString('sv')`), never from memory.

## Step 4 — Measure page loads

For each target, repeat N times:

1. Navigate to the URL (a fresh navigation each run, not a click).
2. Read `assets/collectors/page-load.js` once and pass its full text, unchanged, to the adapter's
   evaluate tool. It waits for the load event, then one second more for late paint and layout
   shift entries, and returns one JSON object.
3. Append that object to the target's `loads`, untouched. Do not round, rename or fill in missing
   fields.

The first run is kept in the median and flagged by the report as cold when it is much slower than
the rest. If the collector reports `hidden: true`, `supported.lcp: false` or similar, keep what it
returned: unsupported metrics show as "—". Check `url` against the requested path: a load that
landed elsewhere (a login page, an error page) is reported, not hidden.

With the Chrome DevTools adapter, after the N loads, you may record one extra traced load and
read the insights; see Step 6.

## Step 5 — Measure flows

Per run, per step, with real input from the adapter (see the reference for the tools):

1. **Once after each page load:** evaluate `assets/collectors/flow-probe.js` to install
   `window.__perfUi`.
2. **Per step:** arm, act, read:
   - evaluate `() => window.__perfUi.arm({ selector, text, gone })` with the step's done
     condition. If `armed` is not true, read `error` (hidden page, done condition already true,
     invalid selector), fix it, and arm again;
   - perform the action with the adapter's own click, type or key tool: that is trusted input, so
     the browser can report interaction latency;
   - evaluate `async () => window.__perfUi.result()` and keep the object as is.
3. **Between runs**, restore the starting state the same way every run (reload, close the drawer,
   undo the change) and verify it. State drift between runs shows as a slow first run or noise.
4. Put the results in `flow.runs[run][step]`.

The clock starts at the input event's own timestamp and stops after the frame showing the done
condition is painted, so the time the agent spends between calls is never counted. One evaluate
call is capped by some adapters at about 30 seconds: never loop several runs in one call. The
synthetic `window.__perfUi.click(selector)` exists for widgets the adapter cannot operate: it
produces untrusted events, no interaction latency, and the report says so. Use it only as a
fallback and tell the user.

A step with `result_ms: null` is inconclusive (the result never appeared): the report says so.
Fix the done condition and measure again instead of editing the numbers.

## Step 6 — Insights (Chrome DevTools adapter only)

For a page load that is outside budget, record one extra traced load (reload with trace) and
read the insights the tool lists, for example LCP breakdown and render-blocking requests, with
the adapter's insight tool. Add each as `{ "name", "text" }` to the target's `insights`, with the
text taken from the tool's output and shortened, never reworded into a claim the tool did not make.
Record in `notes` that the traced load is extra and not part of the medians. The trace tools may
send URLs to the Chrome UX Report API: tell the user, and see the reference for the flag that
turns it off.

## Step 7 — Build the measurements and preview

1. Write the measurements as JSON in the system temp directory, for example
   `<tmpdir>/perf-ui-<date>.json`, following
   [references/measurements-schema.md](references/measurements-schema.md): `title`, `subtitle`,
   `generated_at`, `adapter`, `conditions`, `budgets` (only the ones that differ from the
   defaults), `notes` and `targets`.
2. Validate and compute:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/render_perf_report.py" "<tmpdir>/perf-ui-<date>.json" --check
   ```

   - If `${CLAUDE_SKILL_DIR}` was not substituted, find the script with Glob
     `**/perf-ui/scripts/render_perf_report.py`.
   - **Exit 1**: the measurements have errors (too few runs, a hidden page, a probe error, a step
     count that does not match). Fix the cause and measure again where needed. Never edit a
     number to make the file valid.
   - **No Python 3, or the script cannot be found**: compute by hand with
     [references/manual-fallback.md](references/manual-fallback.md), write Markdown, and tell the
     user you did.
3. Show the preview, using only the script's output:

````
## UI performance — <title>

Mode: <load | flow | compare>   Adapter: <name>   Browser: <name and version>
Conditions: <viewport, throttling or "no throttling", runs per target, median reported>

<for each diagnosis headline: the headline and its first line>

| Metric | Median | Budget | Status |
(first run flagged if cold; unavailable metrics shown as "—")

Flow steps: | Step | Time to result | API | Browser | Interaction latency |
Slowest requests: top three.

Needs your review:
- <each guessed value, each warning from the script, each inconclusive step>

Caveats: <dev server, unsupported metrics, no throttling, lab data>
````

4. Ask with `AskUserQuestion`:
   - **Looks good**: write the report now (Step 8). Never wait for a separate save request.
   - **Edit something**: ask what to change (more runs, different budgets, another target or
     viewport, an extra step). Re-measure only what the change affects, re-run `--check`, and
     show the preview again.

## Step 8 — Write the report

1. **Path**: `<paths.reports>/perf-ui-<YYYY-MM-DD>.html`, default folder `docs/qa/reports/`,
   with the date from the `generated_at` you recorded. If the file exists, ask whether to
   overwrite it or write `-v2`.
2. **Render**:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/render_perf_report.py" "<tmpdir>/perf-ui-<date>.json" --out "<paths.reports>/perf-ui-<date>.html"
   ```

   One self-contained file: no network, charts drawn as SVG with Download PNG and Download SVG.
   Never edit it by hand: fix the measurements and run again.
3. **Offer the measurements.** Ask whether to keep the JSON next to the report as
   `perf-ui-<date>.json`, so a later run can be compared against it. Copy it only on a yes.
4. **Report back**: the path, the diagnosis headline, the budgets passed, warned and failed, the
   slowest request, and every caveat: cold first run, unavailable metrics, no throttling, dev
   server, local-machine variance. For `compare`, whether both targets were measured back to back
   under the same conditions. Then suggest next steps: `perf-k6` or `perf-locust` for load under
   many users (this skill measures one user), `e2e-playwright` for a functional check of the flow,
   `bug-report` for a regression you want to file.

## Checklist

- [ ] Adapter found from the session's tools (or manual adapter offered); capabilities stated
- [ ] Targets from `environments[].url` or the user; no invented hostname
- [ ] Dev-server, write-data and login checks done; the user's go-ahead for any write flow
- [ ] Browser window in front, viewport and throttling recorded in `conditions`
- [ ] Collectors passed unchanged; results appended untouched; at least 3 runs per target
- [ ] Unavailable metrics left as `null` ("—"); inconclusive steps reported, not quoted
- [ ] No credential typed, stored or asked for
- [ ] Timestamp taken from the browser, not invented
- [ ] Preview built from the script's output only, then confirmed before anything was written
- [ ] HTML generated by the script (or Markdown by hand with a note to the user)
- [ ] Caveats stated: lab data, cold first run, no throttling, unsupported metrics, dev server
