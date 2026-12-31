# Transcript: a11y-audit

What running the skill on REQ-001's accessibility requirement looks like inside the Demo Library
project (`examples/demo-app/` is the project root, so paths below are relative to it). The session
the skill ran in has no browser and no browser MCP server. So the browser part was handed to the
examples workflow on GitHub Actions, where a script plays the adapter: it drives Chromium with
Playwright, evaluates the skill's three collectors unchanged and presses real Tab keys
([run 52964965139](https://github.com/RaphaelFGomes/qa-skills/actions/runs/52964965139)). Steps 6
and 7 ran here, on the raw results. An earlier run found a defect in the skill's keyboard walk,
fixed before this one: see [The state's keyboard walk](#the-states-keyboard-walk). The report, with
the audit next to it (same name, `.json`):

- [docs/qa/reports/a11y-audit-2026-12-31.html](../demo-app/docs/qa/reports/a11y-audit-2026-12-31.html)

## Prompt

```
/qa:a11y-audit check REQ-001's pages against WCAG 2.2 AA: the catalog, a book's page, My loans and the sign-in page, and the refusal message on My loans --keyboard
```

## Step 0: settings

- The skill read `references/adapters.md`, `references/audit-schema.md`, `references/wcag-map.md`
  and `references/manual-checks.md` when its steps pointed to them.
- `.qa-skills.yml` (written by the [qa-setup example](qa-setup.md)) gives `default_environment: CI`,
  whose `url` is `http://127.0.0.1:3000`. It has no `a11y` keys, so the level, the targets and the
  keyboard walk come from the message.
- Level: AA, from the message and from REQ-001: "Every page works with a keyboard and a screen
  reader (WCAG 2.2 AA)" ([line 53](../demo-app/docs/requirements/REQ-001-borrow-renew-return.md)).
  The four pages are the ones case #46 of the
  [test cases](../demo-app/docs/qa/req-001/req-001-test-cases.md) scans.
- Routes, from the app's router (`src/app.js`): the catalog is `/`, a book's page is
  `/books/:id`, My loans is `/loans` and the sign-in page is `/login`. The book is `bk-0105`.
- The state: My loans showing the refusal REQ-001 gives for renewing an overdue loan. Its step
  clicks the Renew button of an overdue loan. Its done condition, read in the app's source
  (`src/views.js` shows refusals in `<p role="alert" data-testid="alert">`): that element shows
  "Overdue loans cannot be renewed. Return the book instead."
- Viewport: not in the settings, so the browser's own size was kept: 1280x800, the size the CI
  script opens.
- Keyboard walk: on (`--keyboard`), at most 50 Tab presses per page or state (the default
  `a11y.max_tab_stops`). No exceptions.

## Step 1: the browser adapter

The skill looked for browser tools in the session, including the deferred tools listed by name
only. None of the names in its table was there: no `evaluate_script` or `navigate_page` (Chrome
DevTools MCP), no `browser_evaluate` or `browser_navigate` (Playwright MCP), no
`evaluate_javascript` or `navigate_to_url` (Safari MCP). So it scanned nothing, and said:

```
No browser adapter
This session has no browser tools, so I can't run the checks, and I won't guess at results. Two ways on:

- Connect a browser MCP server and restart the session. You add it to your MCP client; I don't change the configuration myself.
  Chrome DevTools MCP, the only one with Lighthouse:
    { "mcpServers": { "chrome-devtools": { "command": "npx", "args": ["-y", "chrome-devtools-mcp@latest"] } } }
  Playwright MCP:
    { "mcpServers": { "playwright": { "command": "npx", "args": ["@playwright/mcp@latest"] } } }
- Manual: you paste the scan into your own browser's developer console and paste back the JSON it returns, once per page. No keyboard walk in that mode.
```

Answer used: neither. The checks were handed to CI, where a script plays the adapter (see
[How the browser was driven](#how-the-browser-was-driven)). That script drives Chromium with
Playwright, so before going on the skill stated the Playwright row of its capability matrix:

```
This browser is a Playwright-driven Chromium: the scan, the reflow check at 320 px and the keyboard walk with real Tab presses all work there. There is no Lighthouse: only Chrome DevTools MCP has it.
```

## Step 2: plan and checks

```
Plan
Level: WCAG 2.2 AA. Adapter: Playwright-driven Chromium, run by a CI script (no MCP session). Lighthouse: no.
Targets, environment CI (http://127.0.0.1:3000):
  1. Catalog: /, signed in as a member
  2. A book's page: /books/bk-0105, signed in as a member
  3. My loans: /loans, signed in as a member with an overdue loan, a loan on time and a fine
  4. Sign-in page: /login, signed out
  5. My loans, renewal refused (a state): /loans, then "Try to renew the overdue loan": click the button named 'Renew Notes from the Last Kitchen' (the overdue book); done when [data-testid="alert"] shows "Overdue loans cannot be renewed. Return the book instead."
Viewport: 1280x800. Reflow: each page and state again at 320 px wide.
Keyboard walk: yes, at most 50 Tab presses per page or state.
```

Two checks fired. First, four targets need a session:

```
Sign in first
The catalog, a book's page and My loans need a signed-in member, with the loans the plan describes: without a session, /loans redirects to /login?next=%2Floans. Sign in as that member in the browser that will be checked, then tell me. I won't type, store or ask for a password. The sign-in page is checked signed out.
```

Answer used: signed in. In CI, the script signed in before the first scan, in place of the user
(see below). The skill typed no password and read no credential.

Second, the state's step sends a request:

```
Data effects
"Try to renew the overdue loan" clicks Renew, which asks the app to renew that loan. REQ-001 refuses renewals of overdue loans, so the app should change nothing and show the refusal. This is CI, not production. Run the step?

1. Run it
2. Leave the state out
```

Answer used: `Run it`. The app refused the renewal, as REQ-001 says. No overlays: the app has no cookie banner and no development toolbar.

## How the browser was driven

- **Where**: GitHub Actions
  [run 52964965139](https://github.com/RaphaelFGomes/qa-skills/actions/runs/52964965139), job
  `a11y-audit`, on `main` at commit `b99004c`, `ubuntu-latest`. The job installed the project's dev
  dependencies (`@playwright/test` 1.66.0) and Playwright's Chromium, started the app with
  `node server.js` (test mode) at http://127.0.0.1:3000, then ran `examples/ci/a11y-collect.mjs` on
  the same runner. The scanning step ran from 12:31:09 to 12:31:13 UTC on 2026-12-31, and every
  job of the run passed.
- **No MCP session**: the script plays the adapter. It drives Chromium 160.0.8195.19, headless,
  with Playwright 1.66.0, in a 1280x800 viewport.
- **Collectors**: `skills/a11y-audit/assets/collectors/a11y-scan.js`, `reflow-probe.js` and
  `focus-probe.js`, read from the files, passed unchanged, wrapped as `(<function>)()` and
  evaluated in the page with `page.evaluate`. For the reflow check, `page.setViewportSize` set
  320x800, the layout got 300 ms to settle, the probe ran, and the 1280x800 viewport came back.
- **Keyboard walk**: a fresh page for each target, reached again the same way (the state's step
  done again), with nothing else clicked. The focus probe was installed, then each Tab was a real
  key press, `page.keyboard.press('Tab')`, followed by `window.__a11yFocus.info()`. The script
  follows Step 5's rules: complete when the walk is back at its first element, or at the page
  itself for a walk that began at the top of the page; stopped if focus stays out of the page;
  Escape tried on a trap; and a cap of 50 presses.
- **Sign-in, in place of the user's own**: before the first scan, the script created a member
  through the API (`POST /api/members`, with the librarian's fixed API token) and signed it in
  (`POST /api/auth/login`). It gave the member three loans: `bk-0109`, aged 15 days through the
  test-mode API so it is overdue; `bk-0111`, on time; and `bk-0119`, aged 15 days and returned,
  which left a fine. The browser got that session as the `sid` cookie. The sign-in page was
  scanned in a separate browser context without it. The token and the member password are
  demo-only values the workflow sets for an app that lives in memory for one job. Nothing was
  typed into a page.
- **Timestamp**: `2026-12-31 12:31:09`, from the page (`new Date().toLocaleString('sv')`), on the
  runner's clock in UTC. That date names the report.
- **Results**: `a11y-raw.json`, `a11y.log` and `app.log`, uploaded as the job's `a11y-audit`
  artifact. This machine can't download artifacts, so the copies used here come from the
  `examples-data` branch, where the run published them (commit `81c573d`). The script's log:

  ```
  Catalog: 0 failing elements, 50 Tab stops (walk stopped), reflow overflow: false
  A book's page: 0 failing elements, 8 Tab stops (walk completed), reflow overflow: false
  My loans: 0 failing elements, 13 Tab stops (walk completed), reflow overflow: true
  Sign-in page: 0 failing elements, 9 Tab stops (walk completed), reflow overflow: false
  My loans, renewal refused: 0 failing elements, 14 Tab stops (walk completed), reflow overflow: true
  wrote /home/runner/work/_temp/a11y-raw.json: 5 targets (Chromium 160.0.8195.19)
  ```

  The app's log has only its start line, `Demo Library on http://127.0.0.1:3000 (test mode)`.

## Steps 3 to 5, as they ran in CI

- Step 3: every result reported `hidden: false` and a 1280x800 viewport.
- Step 4: each scan ran on its target URL: none landed on the sign-in page or an error page. All 23
  rules ran on every target, with no collector errors, in 7 to 34 ms per scan. The contrast check
  passed on every page, including the 34 elements of My loans, where the loan badges are: the
  badge colours that failed on 2026-12-14 (see the [bug-report example](bug-report.md)) were fixed
  in commit `58a4862`. At 320 px, the catalog, the book's page and the sign-in page fit. On My
  loans and in the state, the loans table is 645 px wide (right edge at 665 px), and the probe
  marks it as a table. The refusal was still shown at 320 px, so the state's reflow result was
  kept.
- Step 5: the catalog walk reached the cap: 50 Tab presses, with 51 controls in the page's Tab
  order, so it stopped before the end. A book's page took 8 presses, My loans 13 and the sign-in
  page 9, each starting at the skip link and ending at the page itself. The state took 14
  presses: see the next section.

## The state's keyboard walk

The app shows a refusal without loading a new page, so after the step, the Tab key went on from
the Renew button the step had clicked. The walk started there, not at the top of the page:
Return (row 1), the book link of row 2, Renew (row 2), Return (row 2), then the page itself at
press 5, the end of the page. Its first stop was not the page's first focusable element, so the
walk went on, as Step 5 says: the skip link, the 3 header links, Sign out, Pay fines, then row 1's
book link, Renew and Return. Back at its first stop after 14 presses, it went all the way round
and reached all 12 controls, as the My loans walk did.

An earlier run of this audit,
[run 52872794549](https://github.com/RaphaelFGomes/qa-skills/actions/runs/52872794549), ended this
walk after 4 presses. The collectors then gave every row of the loans table the same selectors, so
row 2's Return button looked like row 1's, and the walk counted as complete, with the 6 controls
above the table never reached. That run's report left the walk out, with a note. The skill was
fixed in commit `b99004c`, and this run collected the walk again; the bullet in
[examples/README.md](../README.md#what-the-runs-found) tells the story.

## Step 6: audit and preview

The skill wrote `<tmpdir>/a11y-audit-2026-12-31/audit.json`: the title, the subtitle, the
timestamp from the page, adapter `playwright`, level `AA`, conditions (environment CI, viewport
1280x800), three notes (the CI stand-in, the sign-in, the state's step), no exceptions, and the
five targets. Their scans, reflow results and walks are inline, as the browser returned them.

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_a11y_report.py" "<tmpdir>/a11y-audit-2026-12-31/audit.json" --check
```

Exit 0, no warnings. The preview, from the script's output:

````
## Accessibility audit — REQ-001 accessibility: the catalog, a book's page, My loans and the sign-in page

Level: WCAG 2.2 AA   Adapter: Playwright MCP   Browser: Chrome (headless) 160
Pages and states: 5   Viewport: 1280x800   Keyboard walk: yes   Lighthouse: no

No automated check failed on 5 pages and states, but 1 finding needs a person to decide.

| Impact | Issues |
|---|---|
| Critical | 0 |
| Serious | 0 |
| Moderate | 0 |
| Minor | 0 |

Needs review: 1. Accepted: 0.

Top issues: none.

| Name | Issues | Needs review | Reflow | Keyboard walk |
|---|---|---|---|---|
| Catalog | 0 | 0 | no sideways scrolling at 320 px | 50 Tab presses, stopped before the end |
| A book's page | 0 | 0 | no sideways scrolling at 320 px | 8 Tab presses, went all the way round |
| My loans | 0 | 1 | scrolls sideways at 320 px (tables, code or diagrams only) | 13 Tab presses, went all the way round |
| Sign-in page | 0 | 0 | no sideways scrolling at 320 px | 9 Tab presses, went all the way round |
| My loans, renewal refused | 0 | 1 | scrolls sideways at 320 px (tables, code or diagrams only) | 14 Tab presses, went all the way round |

WCAG criteria: 0 with issues, 1 to review, 18 with no issues found by the checks, 36 for a person to check

Needs your review:
- The catalog walk stopped at the cap, so controls it did not reach are not judged.

Caveats: automated checks only, not a conformance claim. One browser, headless Chromium 160, at 1280x800. No Lighthouse. Not covered: the librarian's pages, hover and error states other than the refusal, the signed-out catalog.
````

Answer used: `Looks good`.

## Step 7: write the report

The report took its date from the timestamp. A file already had that name: the report of the run
before the fix. The skill asked whether to overwrite it or write `-v2`. Answer used: overwrite, so
the new report replaces the one without the state's walk:

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_a11y_report.py" "<tmpdir>/a11y-audit-2026-12-31/audit.json" --out "docs/qa/reports/a11y-audit-2026-12-31.html"
```

The skill offered to keep the audit next to the report. Answer used: keep it.

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_a11y_report.py" "<tmpdir>/a11y-audit-2026-12-31/audit.json" --out "docs/qa/reports/a11y-audit-2026-12-31.html" --bundle "docs/qa/reports/a11y-audit-2026-12-31.json"
```

What it reported back:

```
Report: docs/qa/reports/a11y-audit-2026-12-31.html (audit: docs/qa/reports/a11y-audit-2026-12-31.json)

No automated check failed on 5 pages and states, but 1 finding needs a person to decide.
Issues by impact: none.
To review: the loans table on My loans is 645 px wide at a 320 px viewport (WCAG 1.4.10 Reflow). Tables may scroll sideways when they need two dimensions; decide whether this one does, or let its rows stack on narrow screens.
A person still has to check 36 success criteria, listed in the report; the 18 with no issues found by the checks still need a person to confirm them.
Caveats: the catalog walk stopped at its cap of 50 Tab presses; one browser and one viewport; no Lighthouse.

Next steps:
- No bug to file from this run. The badge contrast bug of 2026-12-14 is fixed: the contrast check passes on My loans.
- A manual session with a screen reader for REQ-001's cases #47 (borrowing, renewing and returning with a screen reader) and #48 (visible keyboard focus). They have no recorded result yet.
```

## Files written

- `docs/qa/reports/a11y-audit-2026-12-31.html`: the report.
- `docs/qa/reports/a11y-audit-2026-12-31.json`: the audit it was built from, every result inline.

The scratch files stayed in the system temp directory.

## Not done

- No Lighthouse: the Playwright adapter has none.
- No screen reader, and no person checked the 36 criteria the report lists. The report claims no
  conformance.
- The catalog walk stopped at its cap of 50 Tab presses, with 51 controls in the page's Tab order.
- One browser (headless Chromium 160) and one viewport. The reflow check sets a 320 px viewport; it
  is not a phone.
- The librarian's pages, hover states, error messages other than the refusal, and the catalog
  signed out were not audited.
- The report was opened afterwards in headless Chrome, from the file on disk: every section draws,
  from the summary and the chart to the WCAG table, the pages, the checks for a person and the
  caveats. Its Download PNG and Download SVG buttons weren't clicked.
- Nothing was filed, and nothing in the app changed.
