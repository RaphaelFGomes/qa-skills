---
name: a11y-audit
description: Audits web pages and UI states for accessibility against WCAG 2.2 level A or AA, in a real browser driven through an MCP server (Chrome DevTools MCP, Playwright MCP or Safari MCP, whichever the session has). Runs automated checks in the page (accessible names, contrast, ARIA, target size, focus, zoom), a reflow check at 320 px, an optional keyboard walk with real Tab presses and, with Chrome, Lighthouse. Writes a self-contained HTML report that ranks issues by impact, lists an issue repeated across pages once, maps every finding to WCAG success criteria and lists what a person still has to check. Never claims conformance and never invents a finding the browser did not return. Use when the user asks for an accessibility or a11y audit, a WCAG or colour contrast check, keyboard or screen reader readiness of a page or flow, or wants accessibility issues found before a release.
argument-hint: "<page, URL or flow> [on <environment>] [--keyboard]"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/render_a11y_report.py *)
---

# Accessibility Audit

Checks pages and UI states against WCAG 2.2 in a real browser, then writes one HTML report that a
product manager can read and a developer can fix from. What runs on each page or state:

- **scan**: automated checks evaluated in the page (`assets/collectors/a11y-scan.js`).
- **reflow**: the page at 320 CSS px wide, looking for sideways scrolling
  (`assets/collectors/reflow-probe.js`).
- **keyboard walk** (optional): real Tab presses, reading where focus lands each time
  (`assets/collectors/focus-probe.js`).
- **Lighthouse** (Chrome DevTools MCP only): its accessibility score and failing audits, merged
  with the scan.

The browser is driven through whichever **adapter** the session offers; see
[references/adapters.md](references/adapters.md). A bundled script merges the results, counts
issues and builds the WCAG table, so the same audit always gives the same report. Rules and the
success criteria they map to: [references/wcag-map.md](references/wcag-map.md). Audit file format:
[references/audit-schema.md](references/audit-schema.md). Human checks:
[references/manual-checks.md](references/manual-checks.md).

Automated checks find only part of the problems. The report says so on every page, and never
calls a page "accessible" or "conformant".

## Ground rules

1. **Preview before writing.** The report is written only after the user confirms the preview.
   Scratch files go to the system temp directory, never to the user's repository.
2. **Never fabricate.** Every finding is something a collector or tool returned. Never add an issue
   you believe exists without evidence, never edit a result, never mark a criterion as passed.
   What no check covered is listed for a person to check.
3. **Flag guesses.** Anything inferred (a route, a state's steps, a done condition) gets
   `<!-- REVIEW -->` in the preview and a line in "Needs your review". Markers never reach the
   report.
4. **No secrets.** Never script credentials, never ask for a password in the chat, never type one
   into a field. The user signs in to the browser the adapter drives before the run.
5. **Read-only.** The collectors only read the page (the scan moves focus, then puts it back). A
   state's steps may open, expand and type; a step that submits, saves or deletes needs the user's
   explicit go-ahead, and never runs against production.
6. **Real input only.** The keyboard walk uses the adapter's key-press tool. Never dispatch
   synthetic key events (they do not move focus), and never use a tool that runs code outside the
   page, such as Playwright MCP's `browser_run_code_unsafe`.
7. **Honest conditions.** Say which browser, adapter, viewport and WCAG level produced the
   results, and which pages and states were not covered.
8. **Report failures as failures.** A scan that landed on a sign-in page, a hidden window, a
   collector error: say so, with the evidence, and offer to run it again.
9. **English output.** Glossary terms (`project.glossary`) stay verbatim.
10. **Settings come from**, in order: the user's message, `.qa-skills.yml`, discovery, asking the
    user. Never invent a URL or hostname.

## Step 0 — Settings

Read `.qa-skills.yml` if it exists. Keys this skill uses (all optional):

```yaml
paths:
  reports: docs/qa/reports          # the HTML goes to <reports>/a11y-audit-<YYYY-MM-DD>.html
environments:                       # targets come from environments[].url
  - name: STAGING
    url: https://staging.example.com
default_environment: STAGING
a11y:
  adapter: chrome-devtools          # preferred: chrome-devtools | playwright | safari
  level: AA                         # A | AA
  viewport: 1280x800                # width x height for the scan
  pages:
    - name: Checkout
      path: /checkout               # joined to the environment's url
  states:                           # UI states reached by steps from a page
    - name: Checkout, coupon form open
      path: /checkout
      steps:
        - label: Open the coupon form
          do: "click the button named 'Have a coupon?'"
          done: { selector: "#coupon-code" }
  keyboard: false                   # true: walk every page with the Tab key
  max_tab_stops: 50                 # Tab presses per page before the walk stops
  exceptions:                       # known issues accepted for now
    - rule: color-contrast          # a rule id from references/wcag-map.md
      selector: "#promo-banner"     # optional: one element; without it, the whole rule
      page: Home                    # optional: one page or state, by name
      reason: Brand colours under review, fix planned
      until: 2027-03-31             # optional: after this date the issue is reported again
```

`done` is what the user sees when the step has finished: a CSS `selector` (visible), a `text`, and
optionally `gone` (a selector that must have disappeared). Only values the user gave, or that you
read in the app's source, belong there: otherwise ask, or mark them `<!-- REVIEW -->`.

Resolve what is missing:

- **Targets.** For each page, an environment name from `environments[]` (or the user's URL) plus a
  path. If the user named a page but not a route, look for it in the app's router or sitemap, or
  ask. Never guess a hostname. A flow the user describes ("the checkout") becomes one page per
  screen, plus a state for each dialog, drawer or error message worth checking.
- **Default environment.** If the user named none and there is no `default_environment`, ask,
  offering the configured names.
- **Level.** Default AA.
- **Viewport.** Default: keep the browser's current size and record what the scan reports.
- **Keyboard walk.** On with `--keyboard`, `a11y.keyboard: true`, or when the user asks about
  keyboard use. It costs about two tool calls per Tab stop, so say so before a long page.
- **Exceptions** are copied from the settings into the audit as they are; never invent one.
- **Anything you asked for**, offer to save to `.qa-skills.yml` at the end.

## Step 1 — Find the browser adapter

Look at the MCP tools the session has (search the deferred tools if the session lists them by
name only). Match on tool names, since the server name is the user's choice:

| If the session has tools such as | Adapter |
|---|---|
| `evaluate_script`, `navigate_page`, `press_key`, `lighthouse_audit` | `chrome-devtools` (Chrome DevTools MCP) |
| `browser_evaluate`, `browser_navigate`, `browser_press_key` | `playwright` (Playwright MCP) |
| `navigate_to_url`, `evaluate_javascript`, `page_interactions` | `safari` (Safari MCP) |

Then choose:

- One adapter found: use it. Several: use `a11y.adapter` or the user's choice, else ask, and
  mention that only Chrome DevTools MCP adds Lighthouse.
- None found: do not pretend. Show the setup from the reference for the user to apply (never
  change the agent's MCP configuration yourself), or offer the **manual** adapter: the user pastes
  the scan into their own browser's console and pastes the JSON back. No keyboard walk in that
  mode.

Tell the user, in two or three lines, what this adapter can and cannot do (the matrix in the
reference). For example, with Safari MCP: "No Lighthouse, and the keyboard walk needs Safari's
'Press Tab to highlight each item' setting."

## Step 2 — Plan, and the checks that can invalidate the run

Echo the plan: level, adapter, targets (name and full URL), each state's steps, viewport, keyboard
walk (yes or no, and the cap), Lighthouse (yes or no). Then check:

1. **Sign-in.** If a target needs a session, tell the user to sign in in the browser the adapter
   drives, and wait. Do not script the sign-in.
2. **Data effects.** If a state's steps submit, save or delete, say what they change and ask. Never
   run them against production.
3. **Overlays.** Development servers often add overlays or debug toolbars, and many sites show a
   cookie banner first. They are scanned like the rest: ask the user to close them, or note them.

Ask with `AskUserQuestion` only when a check fires (sign-in, data effects): offer the safe option
first. Otherwise state the plan and go on.

## Step 3 — Prepare the browser

Per adapter, from [references/adapters.md](references/adapters.md):

1. **Window in front.** A hidden tab freezes rendering, so focus and layout checks are wrong. The
   collectors report `hidden: true` and the script rejects those results. Verify before the first
   target.
2. **Viewport**, from `a11y.viewport` or the user. Record it under `conditions.viewport`.
3. **Timestamp.** Get the date and time from the browser (evaluate
   `() => new Date().toLocaleString('sv')`), never from memory.
4. **Scratch folder**: `<tmpdir>/a11y-audit-<YYYY-MM-DD>/` for the result files and the audit.

## Step 4 — Scan each page and state

For each target, in order:

1. **Reach it.** A page: navigate to its URL. A state: navigate to its page, then perform each step
   with the adapter's own click, type or key tools, and check its `done` condition with a snapshot
   or a read-only evaluate. If a step cannot be done, stop and say which one; do not scan a
   different state.
2. **Let it settle.** Wait until the content is rendered (the adapter's wait tool, or a snapshot
   that shows the expected content). Close nothing the user did not ask you to close.
3. **Scan.** Pass `assets/collectors/a11y-scan.js` to the adapter's evaluate tool, unchanged (the
   reference says how per adapter: from the file path where the tool accepts one, else the file's
   full text). Save the result to a file in the scratch folder where the tool can (Chrome
   DevTools MCP `filePath`; Playwright MCP `filename` with `format: "json"` and an absolute path),
   and put that path in the target's `scan`. Otherwise put the returned object there, untouched.
4. **Check the result.** `hidden: true`: bring the window to the front and scan again. A `url` that
   is not the target (a sign-in page, an error page): stop, tell the user, and do not keep it.
   Entries in `errors` are kept; the report says those checks did not run on that target.
5. **Lighthouse** (Chrome DevTools MCP only, unless the user declines): run `lighthouse_audit`
   with `mode: "navigation"` for a page (it reloads the page) or `mode: "snapshot"` for a state,
   and `device` matching the viewport (`desktop` unless the viewport is phone-sized). From its
   output, copy into the target's `lighthouse` only the accessibility score and each failing
   accessibility audit (id, title, flagged nodes with selector, snippet and explanation). Never
   copy other categories, and never fill an audit from memory.
6. **Reflow.** Set the viewport to 320 CSS px wide (the reference says how; Chrome may refuse to
   make a window that narrow, so use viewport emulation where the adapter has it), let the layout
   settle, then evaluate `assets/collectors/reflow-probe.js` into the target's `reflow` (object or
   file path). Restore the audit viewport right after. For a state, check its `done` condition
   again at 320 px: if the state closed, leave `reflow` out and add a note. The script ignores a
   probe that did not see a viewport about 320 px wide.

## Step 5 — Keyboard walk (optional)

Only with a real key-press tool (Chrome DevTools MCP `press_key`, Playwright MCP
`browser_press_key`, or a Safari MCP tool that can press Tab). For each page or state:

1. Reach it fresh (navigate, or redo the state's steps) and click nothing else. Focus starts at the
   top of the document, or, in a state, wherever its steps left it.
2. Evaluate `assets/collectors/focus-probe.js` once and keep the result as `keyboard.install`. Its
   `focusables` list tells you how long the walk will be.
3. Repeat, at most `max_tab_stops` times: press Tab, then evaluate
   `() => window.__a11yFocus.info()` and append the object to `keyboard.stops`, untouched.
   - **Complete**: the walk's first element comes back after other stops. Set
     `keyboard.completed: true` and stop. When that first element is `install.focusables[0]` (the
     walk began at the top of the page), a stop with `is_body: true` (the end of the page) also
     completes it. A walk that began further down goes on past the end of the page.
   - **Focus left the page**: two stops in a row with `is_body: true`. Stop with
     `completed: false`.
   - **Trap**: the last three stops have the same `selector`. Press Escape, then Tab, read
     `info()` again and append it. If focus moved on, add that selector to
     `keyboard.escape_released` and go on; if not, stop with `completed: false`.
   - **Cap reached**: stop with `completed: false`. Unreachable controls are then not judged.
4. Leave the page as you found it: press nothing else, submit nothing.

The script derives keyboard traps, focus order jumps, missing focus indicators, focus hidden under
sticky content and controls the walk never reached. Never add or remove a stop by hand.

## Step 6 — Build the audit and preview

1. Write the audit as JSON in the scratch folder, `audit.json`, following
   [references/audit-schema.md](references/audit-schema.md): `title`, `subtitle`,
   `generated_at`, `adapter`, `level`, `conditions`, `notes`, `exceptions` and `targets`.
2. Validate and compute:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/render_a11y_report.py" "<tmpdir>/a11y-audit-<date>/audit.json" --check
   ```

   - If `${CLAUDE_SKILL_DIR}` was not substituted, find the script with Glob
     `**/a11y-audit/scripts/render_a11y_report.py`.
   - **Exit 1**: the audit has errors (a hidden page, a missing scan, a result file that cannot be
     read, duplicate target names). Fix the cause and scan again where needed. Never edit a result
     to make the file valid.
   - **No Python 3, or the script cannot be found**: build the report by hand with
     [references/manual-fallback.md](references/manual-fallback.md), write Markdown, and tell the
     user you did.
3. Show the preview, using only the script's output:

````
## Accessibility audit — <title>

Level: WCAG 2.2 <A | AA>   Adapter: <name>   Browser: <name and version>
Pages and states: <n>   Viewport: <WxH>   Keyboard walk: <yes | no>   Lighthouse: <yes | no>

<headline>

| Impact | Issues |
(critical, serious, moderate, minor; then "Needs review: <n>", "Accepted: <n>")

Top issues: | Rule | Where | Elements | First element |
Per page or state: | Name | Issues | Needs review | Reflow | Keyboard walk |
WCAG criteria: <n> with issues, <n> to review, <n> with no issues found by the checks,
<n> for a person to check

Needs your review:
- <each guessed value, each warning from the script>

Caveats: <automated checks only, not a conformance claim, pages and states not covered>
````

4. Ask with `AskUserQuestion`:
   - **Looks good**: write the report now (Step 7). Never wait for a separate save request.
   - **Edit something**: ask what to change (another page or state, the level, a keyboard walk, an
     exception). Re-scan only what the change affects, re-run `--check`, and show the preview
     again.

## Step 7 — Write the report

1. **Path**: `<paths.reports>/a11y-audit-<YYYY-MM-DD>.html`, default folder `docs/qa/reports/`,
   with the date from the `generated_at` you recorded. If the file exists, ask whether to
   overwrite it or write `-v2`.
2. **Render**:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/render_a11y_report.py" "<tmpdir>/a11y-audit-<date>/audit.json" --out "<paths.reports>/a11y-audit-<date>.html"
   ```

   One self-contained file: no network, the chart drawn as SVG with Download PNG and Download SVG,
   every chart with a table view. Never edit it by hand: fix the audit and run again.
3. **Offer the audit.** Ask whether to keep the audit next to the report. On a yes, render again
   with `--bundle "<paths.reports>/a11y-audit-<date>.json"`, which writes it with every result
   file inlined.
4. **Report back**: the path, the headline, the issues by impact, the three most serious issues
   with where they are, the number of criteria a person still has to check, and every caveat
   (pages and states not covered, no keyboard walk, checks that did not run, accepted exceptions
   that expired). Then suggest next steps: `bug-report` for each issue worth filing, one bug per
   rule and component, with the evidence from the report, for example
   `[BUG][FRONT][CHECKOUT] "Apply" button text fails WCAG 2.2 AA colour contrast (3.9:1)`;
   `acceptance-criteria` to add accessibility criteria to upcoming stories; a manual session with
   a screen reader for the criteria the report lists.

## Checklist

- [ ] Adapter found from the session's tools (or manual adapter offered); capabilities stated
- [ ] Targets from `environments[].url` or the user; no invented hostname
- [ ] Sign-in done by the user; no credential typed, stored or asked for
- [ ] State steps read-only, or the user's go-ahead for any step that writes
- [ ] Window in front; viewport and level recorded
- [ ] Collectors passed unchanged; results kept untouched (inline or as saved files)
- [ ] Reflow probed at 320 px and the viewport restored
- [ ] Keyboard walk with real Tab presses only, if done; never synthetic events
- [ ] Lighthouse copied only from the tool's output, accessibility category only
- [ ] Timestamp taken from the browser, not invented
- [ ] Preview built from the script's output only, then confirmed before anything was written
- [ ] HTML generated by the script (or Markdown by hand with a note to the user)
- [ ] No conformance claim; criteria a person must check listed; caveats stated
