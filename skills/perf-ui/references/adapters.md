# Browser adapters

The skill does not own a browser. It drives whichever one the session has through an MCP server,
and passes the same two collector scripts to each. The adapters differ in what they can measure.
This file says exactly how, so the report never promises more than the browser delivered.

Verified on 2026-12-09 against the README and tool reference of each project on GitHub, and the
npm registry (Chrome DevTools MCP `chrome-devtools-mcp` 1.15.0, Playwright MCP `@playwright/mcp`
0.0.86). Tool lists change between releases: if a tool named here is missing, look for its closest
equivalent in the session and say what you used.

## Capability matrix

| Capability | Chrome DevTools MCP | Playwright MCP | Safari MCP |
|---|---|---|---|
| Browsers | Chrome (and Chrome for Testing) officially | `chrome`, `firefox`, `webkit`, `msedge` through `--browser` | Safari |
| Evaluate JavaScript | `evaluate_script` | `browser_evaluate` | `evaluate_javascript` |
| Navigate | `navigate_page` | `browser_navigate` | `navigate_to_url` + `wait_for_navigation` |
| Real (trusted) input | `click`, `fill`, `type_text`, `press_key` | `browser_click`, `browser_type`, `browser_fill_form`, `browser_press_key` | `page_interactions` |
| Network list | `list_network_requests` | `browser_network_requests` | `list_network_requests` |
| Viewport | `emulate` (`viewport`), `resize_page` | `browser_resize` | `set_viewport_size` |
| CPU throttling | Yes: `emulate` `cpuThrottlingRate` | No | No |
| Network throttling | Yes: `emulate` `networkConditions` (Slow 3G, Fast 3G, Slow 4G, Fast 4G, Offline) | No (only online/offline, behind an opt-in capability) | No |
| Performance trace and insights | Yes: `performance_start_trace`, `performance_stop_trace`, `performance_analyze_insight` | No performance insights. `browser_start_tracing` records a Playwright trace, which is not the same thing | No |
| Lighthouse audit | `lighthouse_audit` | No | No |
| JavaScript heap | Heap snapshot tools. This skill does not use them | No | No (per the WebKit announcement) |
| Page-load collector | Full | Full on Chromium. `lcp` and `cls` come back `null` where the engine lacks them | Partial: LCP, CLS and INP may be `null` (per the WebKit announcement) |
| Flow probe | Full, with interaction latency | Full on Chromium. Latency is `null` where Event Timing is missing | Works. Interaction latency is often `null`, and the window must be frontmost |

Rules that follow from the matrix:

- Never write a throttling value into `conditions` unless the adapter applied it.
- With an adapter that cannot throttle, the report says "no CPU or network throttling": numbers
  reflect this machine and network. Say it in the preview too.
- A metric the collector reports as unsupported is `null`. The report shows "—" and says it is not
  available in this browser. Never fill it from another source.
- Trace insights come from Chrome only. They go in `insights`, as text, and are not part of the
  medians.

## Setup is the user's step

When no adapter is connected, show the user the setup for the one they want and where it goes.
They add the server to their MCP client themselves and restart the session. Never add, change or
remove MCP servers, or any other setting, in the agent's configuration yourself.

## How tool calls map

All adapters: the collector is the full text of the file in `assets/collectors/`, passed
unchanged as the evaluated function. Each returns one JSON object.

### Chrome DevTools MCP

Project: `ChromeDevTools/chrome-devtools-mcp`. Setup (MCP client config):

```json
{ "mcpServers": { "chrome-devtools": { "command": "npx", "args": ["-y", "chrome-devtools-mcp@latest"] } } }
```

Requirements per the README: Node.js LTS, current stable Chrome, npm. The project's README shows
where this goes in each MCP client, Claude Code included.

Most tools take a `pageId` from `list_pages` or `new_page`.

1. `list_pages` or `new_page`, then `select_page` with `bringToFront: true`.
2. Viewport and throttling, in **one** `emulate` call (each call replaces all emulation settings
   except extra headers): `viewport` as `WIDTHxHEIGHTxDPR`, `cpuThrottlingRate` (1 = off),
   `networkConditions`. Record what you set under `conditions`.
3. Per load: `navigate_page` with `type: "url"` and the URL, then `evaluate_script` with the
   page-load collector as `function`. For read-only collectors pass `waitForStableDom: false` (the
   tool reference documents it for scripts that only read data).
4. Per flow step: `evaluate_script` for `arm`, then `click` / `fill` / `type_text` / `press_key`
   (elements are addressed by `uid` from `take_snapshot`), then `evaluate_script` for `result`.
5. Insights for a slow load: `navigate_page` to the URL, then `performance_start_trace` with
   `reload: true` and `autoStop: true`, read the "Available insight sets" in the result, then
   `performance_analyze_insight` with the `insightSetId` and an `insightName` it lists (for
   example `LCPBreakdown`, `DocumentLatency`). Copy the findings into `insights[].text`.
6. Privacy: the README says performance tools may send trace URLs to the Chrome UX Report API to
   show field data next to lab data, and that the `--no-performance-crux` flag disables it. It
   also says usage statistics are collected by default and `--no-usage-statistics` opts out. Tell
   the user, and use the flag if the target is not public.

### Playwright MCP

Project: `microsoft/playwright-mcp`, published as `@playwright/mcp`. It is pre-1.0 (0.0.x): tool
names and options change between releases, so check the session's tool list. Setup:

```json
{ "mcpServers": { "playwright": { "command": "npx", "args": ["@playwright/mcp@latest"] } } }
```

It runs headed by default, with a persistent profile on disk (so a login done once is kept).
`--browser` picks `chrome`, `firefox`, `webkit` or `msedge`: say which one in the report, because
LCP and CLS support differs per engine. `--isolated` keeps the profile in memory.

1. `browser_resize` for the viewport.
2. Per load: `browser_navigate`, then `browser_evaluate` with the collector as `function`.
3. Per flow step: `browser_evaluate` for `arm`; `browser_click`, `browser_type` or
   `browser_press_key` with the `target` from `browser_snapshot`; then `browser_evaluate` for
   `result`.
4. No throttling, no performance trace. `browser_network_requests` lists requests, but the flow
   probe already attributes API time from Resource Timing.

### Safari MCP

Facts in this section are **per the WebKit announcement** for the Safari MCP server
(`safaridriver --mcp`) as recorded when this skill was written. WebKit's site is not reachable
from the verification environment, so they were not re-checked on 2026-12-09: confirm against the
current announcement before relying on the version or tool list.

Per the announcement the server exposes 16 tools. The ones this skill uses:

| Tool | Used for |
|---|---|
| `navigate_to_url`, `wait_for_navigation`, `page_info` | Load a page and know it finished |
| `evaluate_javascript` | Run the collectors |
| `list_network_requests`, `get_network_request` | Waterfall summaries and detail of one request |
| `page_interactions` | Click, type, scroll, hover |
| `set_viewport_size`, `set_emulated_media` | Viewport and media emulation |
| `screenshot`, `browser_console_messages` | Evidence and warnings |
| `create_tab`, `switch_tab`, `close_tab`, `list_tabs` | Tabs |

Setup, per the announcement: use a Safari build that includes the MCP server (a beta or Safari
Technology Preview); in Safari settings enable "Show features for web developers" under Advanced,
then "Allow remote automation and external agents" under Developer. The server runs from Safari's
own `safaridriver` (MCP client config):

```json
{ "mcpServers": { "safari": { "command": "/Applications/Safari.app/Contents/MacOS/safaridriver", "args": ["--mcp"] } } }
```

(for Technology Preview use the `safaridriver` inside that app), then restart the session or run
`/mcp`.

What it can and cannot measure, per the announcement:

- Reliable: TTFB, DNS, TCP, DOMContentLoaded, load, First Contentful Paint, per-resource time and
  transfer size, request count, total bytes.
- Partial, may be `null`: LCP, CLS, INP. Report "—" and "not available in WebKit". Never estimate.
- Not available: Lighthouse, CPU profiler or flame charts, tracing timeline, `performance.memory`
  (WebKit does not implement it, so there is no heap measurement), network or CPU throttling.
- Safari only: this is not a cross-browser benchmark.

Practical rules learned with it:

1. **The Safari window must be frontmost.** `switch_tab` activates the tab, not the macOS window.
   In a background tab WebKit throttles timers and freezes animations, and every timing is wrong.
   The collectors report `hidden: true` and the script rejects those runs: ask the user to bring
   the window to the front, and check again between runs.
2. An evaluate call is capped at about 30 seconds: never loop runs inside one call. The collectors
   stay under about 16 seconds.
3. Input through `page_interactions` can land off the requested point on custom widgets. When it
   cannot operate a control, use `window.__perfUi.click(selector)`, and say that the events are
   synthetic and the interaction latency is not available for that step.
4. If `evaluate_javascript` returns nothing for the function form, wrap the collector as an
   immediately-invoked function (`(<function>)()`), and use the form that works for every call.

### Manual adapter (no MCP)

Use when the session has no browser tools. The user opens the page in their own browser, logs in,
opens the developer console, pastes the collector wrapped as `(<function>)()`, and pastes the JSON
it returns back into the chat, once per run. Browsers may block pasting into the console until the
user types the allow-pasting confirmation: that is the user's decision. Set `adapter: "manual"`
in the measurements. The flow probe needs several calls per step and the user's own clicks, so
offer page loads in manual mode, and flows only when the user is willing to do the steps by hand.
The report notes that no tool controlled the browser.

## Authentication, for every adapter

The skill never scripts credentials and never asks for them in the chat. The user logs in in the
browser the adapter drives, before the first run, and the session persists. If a load lands on a
login page (the collector's `url` differs from the target), the script warns: stop, ask the user
to log in, and measure again.

## Dev servers

A hot-reloading development server serves unbundled modules and keeps a live-reload connection:
load timings do not represent what users get. The page-load collector reports `dev_markers` for the
Vite client and webpack hot updates. A loopback host is a strong hint too. Warn, ask for a
production build or a preview server, and if the user insists, keep the warning in the report.
