# Browser adapters

The skill does not own a browser. It drives whichever one the session has through an MCP server,
and passes the same three collectors to each. The adapters differ in what they can do, and this
file says exactly how, so the report never promises more than the browser delivered.

The evaluate, key-press, viewport, snapshot, navigation and Lighthouse tools of Chrome DevTools MCP
and Playwright MCP were checked on 2026-12-30 against `docs/tool-reference.md` of
`ChromeDevTools/chrome-devtools-mcp` and the README of `microsoft/playwright-mcp`, both on their
main branch. The click and type tools used for state steps come from the `perf-ui` skill's
reference, checked on 2026-12-09. Tool lists change between releases: if a tool named here is
missing, look for its closest equivalent in the session and say what you used. The Safari MCP facts
come from the WebKit announcement as recorded in the `perf-ui` skill; they were not re-checked.

## Capability matrix

| Capability | Chrome DevTools MCP | Playwright MCP | Safari MCP |
|---|---|---|---|
| Evaluate a collector | `evaluate_script` | `browser_evaluate` | `evaluate_javascript` |
| Collector from its file, not its text | Yes: `sourcePath` | No: pass the text | No: pass the text |
| Save a result to a file | Yes: `filePath` | Yes: `filename` | Not documented |
| Navigate | `navigate_page` | `browser_navigate` | `navigate_to_url` + `wait_for_navigation` |
| Real input for state steps | `click`, `fill`, `type_text`, `press_key` | `browser_click`, `browser_type`, `browser_press_key` | `page_interactions` |
| Real Tab key (keyboard walk) | `press_key` | `browser_press_key` | Only if the session has a key-press tool |
| 320 px viewport (reflow) | `emulate` with `viewport` | `browser_resize` | `set_viewport_size` |
| Lighthouse | `lighthouse_audit` | No | No |
| Check a state's done condition | `take_snapshot` | `browser_snapshot` | a read-only `evaluate_javascript` |

Rules that follow:

- **Lighthouse** comes from Chrome DevTools MCP only. Without it, say "no Lighthouse" in the
  preview; the report simply has no Lighthouse column values.
- **Keyboard walk** only with a real key press. Events dispatched from script do not move focus, so
  a walk built on them would be fiction: skip the walk and say so instead.
- **Never** use Playwright MCP's `browser_run_code_unsafe`. Its own description says it runs
  arbitrary code in the server process and is "RCE-equivalent". Everything this skill needs runs
  in the page.

## Setup is the user's step

When no adapter is connected, show the user the setup for the one they want and where it goes.
They add the server to their MCP client themselves and restart the session. Never add, change or
remove MCP servers, or any other setting, in the agent's configuration yourself.

## How tool calls map

All adapters: a collector is the full text of a file in `assets/collectors/`, passed unchanged as
the evaluated function. Each returns one JSON object. Keep it as it is, inline in the audit or as
the file the adapter saved it to (see [audit-schema.md](audit-schema.md)).

### Chrome DevTools MCP

Project: `ChromeDevTools/chrome-devtools-mcp`. Setup (MCP client config):

```json
{ "mcpServers": { "chrome-devtools": { "command": "npx", "args": ["-y", "chrome-devtools-mcp@latest"] } } }
```

Most tools take a `pageId` from `list_pages` or `new_page`.

1. `list_pages` or `new_page`, then `select_page` with `bringToFront: true`.
2. Viewport: `emulate` with `viewport` as `WIDTHxHEIGHTx1`. Each `emulate` call replaces every
   emulation setting (extra headers excepted), so pass all of them in one call.
3. Scan: `navigate_page` with `type: "url"`, then `evaluate_script` with:
   - `sourcePath`: the absolute path of `assets/collectors/a11y-scan.js`, and `format: "function"`
     (the default). The tool reads the file on the MCP server's machine, so the collector text never
     goes through the conversation. If the tool rejects it (an older server, or a server on another
     machine), pass the file's text as `function` instead;
   - `filePath`: an absolute path in the scratch folder, for example
     `<tmpdir>/a11y-audit-<date>/checkout-scan.json`. The tool saves the output there instead of
     returning it inline;
   - `waitForStableDom: false`: the tool reference recommends it for read-only scripts.
4. Lighthouse: `lighthouse_audit` with `mode: "navigation"` (reloads, then audits) for a page or
   `mode: "snapshot"` (the current state) for a state, and `device` (`desktop` or `mobile`). It
   returns scores, failing audits and the nodes they flag for accessibility, SEO, best practices
   and agentic browsing; copy the accessibility part only. It saves full reports to temporary
   files unless `outputDirPath` is given: never point that at the user's repository.
5. Reflow: `emulate` with `viewport` `320x640x1`, then the reflow probe as in step 3, then `emulate`
   again with the audit viewport (or without `viewport` to clear it). Do not use `resize_page`
   for this: its description warns that Chrome may enforce a minimum window size.
6. Keyboard walk: `press_key` with `key: "Tab"` (and `"Escape"` for the trap check), each followed
   by `evaluate_script` with `function: "() => window.__a11yFocus.info()"`.
7. State steps: `click`, `fill`, `type_text` and `press_key` address elements by `uid` from
   `take_snapshot`.
8. Privacy: the project's README says usage statistics are collected by default and
   `--no-usage-statistics` opts out. Tell the user when the target is not public.

### Playwright MCP

Project: `microsoft/playwright-mcp`, published as `@playwright/mcp`. Pre-1.0: tool names and
options change between releases, so check the session's tool list. Setup:

```json
{ "mcpServers": { "playwright": { "command": "npx", "args": ["@playwright/mcp@latest"] } } }
```

It runs headed by default with a persistent profile (a sign-in done once is kept). `--browser`
picks `chrome`, `firefox`, `webkit` or `msedge`: the report names the browser the scan saw.

1. Viewport: `browser_resize` with `width` and `height`.
2. Scan: `browser_navigate`, then `browser_evaluate` with the collector's text as `function`, and,
   to keep the result out of the conversation, `filename` with an **absolute** path in the scratch
   folder and `format: "json"` (relative names resolve against the workspace root, which is the
   user's repository). If saving fails, drop `filename` and keep the returned object.
3. Reflow: `browser_resize` to 320 by 640, the reflow probe, then `browser_resize` back. Its
   description says it resizes the browser window: the probe reports the width it really saw, and
   the script ignores a result that is not about 320 px wide.
4. Keyboard walk: `browser_press_key` with `key: "Tab"` (and `"Escape"`), each followed by
   `browser_evaluate` with `() => window.__a11yFocus.info()`.
5. State steps: `browser_click` and `browser_type` with the `target` from `browser_snapshot`.

### Safari MCP

Per the WebKit announcement, the server (`safaridriver --mcp`) exposes `navigate_to_url`,
`wait_for_navigation`, `page_info`, `evaluate_javascript`, `page_interactions` (click, type,
scroll, hover), `set_viewport_size` and tab tools. Setup, per the announcement: a Safari build that
includes the MCP server (a beta or Safari Technology Preview), "Show features for web developers"
under Advanced, then "Allow remote automation and external agents" under Developer, and:

```json
{ "mcpServers": { "safari": { "command": "/Applications/Safari.app/Contents/MacOS/safaridriver", "args": ["--mcp"] } } }
```

1. **The Safari window must be frontmost.** In a background tab WebKit freezes rendering. The
   collectors report `hidden: true` and the script rejects those results.
2. Scan and reflow: `evaluate_javascript` with the collector's text; `set_viewport_size` for 320 px
   and back. If the function form returns nothing, wrap the collector as `(<function>)()` and use
   that form for every call.
3. Keyboard walk: only if the session has a tool that presses Tab. Safari moves Tab between form
   fields only, skipping links and buttons, unless "Press Tab to highlight each item on a webpage"
   is on in Safari's Advanced settings: ask the user to turn it on before the walk, or skip it.
   A walk without that setting would report every link as unreachable.
4. No Lighthouse.

### Manual adapter (no MCP)

Use when the session has no browser tools. The user opens the page in their own browser, signs
in, opens the developer console, pastes the scan wrapped as `(<function>)()`, and pastes the JSON
it returns back into the chat, once per page. For reflow, they set the window or the responsive
design mode to 320 px wide and do the same with the reflow probe. Browsers may block pasting into
the console until the user types the allow-pasting confirmation: that is the user's decision. Set
`adapter: "manual"` in the audit. No keyboard walk (focus moves to the console) and no
Lighthouse; the report notes that no tool controlled the browser, and the keyboard criteria stay
on the human checklist.

## Authentication, for every adapter

The skill never scripts credentials and never asks for them in the chat. The user signs in in the
browser the adapter drives, before the first target, and the session persists. If a scan's `url`
is not the target's (a sign-in page, a redirect), the script warns: stop, ask the user to sign
in, and scan again.
