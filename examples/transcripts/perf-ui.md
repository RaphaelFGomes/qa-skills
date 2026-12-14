# Transcript: perf-ui

What running the skill on REQ-001's Core Web Vitals requirement looks like inside the Demo Library
project (`examples/demo-app/` is the project root, so paths below are relative to it). The session
the skill ran in has no browser and no browser MCP server. So the browser part was handed to the
examples workflow on GitHub Actions, where a script plays the adapter: it drives Chromium with
Playwright and evaluates the skill's page-load collector unchanged. Steps 7 and 8 ran here, on the
raw results. The pages were measured twice. The first run's search target matched no book, so the
CI script was fixed and the pages were measured again
([run 49271816751](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49271816751)): see
[The first measurement](#the-first-measurement-and-why-the-pages-were-measured-again). The reports
come from the second run, one per page, each with its measurements next to it (same name, `.json`):

- [docs/qa/reports/perf-ui-2026-12-14-catalog.html](../demo-app/docs/qa/reports/perf-ui-2026-12-14-catalog.html)
- [docs/qa/reports/perf-ui-2026-12-14-catalog-search.html](../demo-app/docs/qa/reports/perf-ui-2026-12-14-catalog-search.html)
- [docs/qa/reports/perf-ui-2026-12-14-my-loans.html](../demo-app/docs/qa/reports/perf-ui-2026-12-14-my-loans.html)

## Prompt

```
/qa:perf-ui how fast do the catalog and My loans load? Check them against REQ-001's Core Web Vitals budgets
```

## Step 0: settings

- The skill read `references/adapters.md`, `references/measurements-schema.md` and
  `references/metrics-glossary.md` when its steps pointed to them.
- No `.qa-skills.yml` in the project: values come from the message, the repo, then questions.
- Mode: `load`, for the two pages the message names. No comparison was asked for.
- Routes, from the app's router (`src/app.js`) and its navigation (`src/views.js`): the catalog is
  `/`, which also takes the search filters (`q`, `genre`, `available`, `sort`, `page`). My loans
  is `/loans`, and without a session it redirects to `/login?next=%2Floans`.
- Budgets: REQ-001 (Non-functional) says `The catalog and "My loans" pages meet the "good" Core Web
  Vitals thresholds on a desktop browser.` Those thresholds are the skill's defaults, so nothing
  overrides them: LCP 2500 ms, CLS 0.1 and INP 200 ms, plus the supporting FCP 1800 ms and TTFB
  800 ms. Each warns up to its "poor" threshold (4000 ms, 0.25, 500 ms, 3000 ms, 1800 ms).
- Runs: the default, 5 per page.
- Target: the message names no environment or URL, nothing configures one, and the skill never
  guesses a host. It asked:

```
Target environment
Your message names no environment or URL, and there is no .qa-skills.yml. The skill never guesses a host. Where should the catalog and My loans be measured?

1. http://127.0.0.1:3000: the app's default address, from README.md and server.js (HOST and PORT)
2. Type something else
```

Answer used (typed): `CI, at http://127.0.0.1:3000`.

## Step 1: the browser adapter

The skill looked for browser tools in the session, including the deferred tools listed by name
only. None of the names in its table was there: no `navigate_page` or `evaluate_script` (Chrome
DevTools MCP), no `browser_navigate` or `browser_evaluate` (Playwright MCP), no `navigate_to_url`
or `evaluate_javascript` (Safari MCP). So it measured nothing, and said:

```
No browser adapter
This session has no browser tools: no Chrome DevTools MCP, Playwright MCP or Safari MCP server is connected, so I can't measure from here, and I won't estimate. Two ways on:

- Connect a browser MCP server and restart the session. You add it to your MCP client; I don't change the configuration myself.
  Chrome DevTools MCP, which can throttle CPU and network and has trace insights:
    { "mcpServers": { "chrome-devtools": { "command": "npx", "args": ["-y", "chrome-devtools-mcp@latest"] } } }
  Playwright MCP, without throttling or trace:
    { "mcpServers": { "playwright": { "command": "npx", "args": ["@playwright/mcp@latest"] } } }
- Manual: you open each page in your own browser, paste the page-load collector into the developer console and paste back the JSON it returns, once per load: 5 loads per page.
```

Answer used: neither. The measurement was handed to CI, where a script plays the adapter (see
[How the browser was driven](#how-the-browser-was-driven)). That script drives Chromium with
Playwright, so before going on the skill stated the Playwright row of its capability matrix:

```
This browser is a Playwright-driven Chromium: the page-load collector works in full there, LCP and CLS included. There is no CPU or network throttling and no performance trace, so the numbers reflect the CI runner, with the app on the same machine.
```

## Step 2: plan and checks

The plan, as the skill stated it for the first measurement. The targets, states, runs and viewport
are the ones the CI script measured then:

```
Plan
Mode: load. No flow: every action in the app (search, borrow, renew, return, pay fines) ends in a full page load, and the flow probe lives in the page, so it can't time them. INP, the Core Web Vital for interactions, can't be measured this way.
Targets, environment CI (http://127.0.0.1:3000):
  1. Catalog: /, signed out <!-- REVIEW -->
  2. Catalog search: /?q=harbor&genre=poetry, signed out <!-- REVIEW -->
  3. My loans: /loans, signed in as a member with 2 books on loan <!-- REVIEW -->
Runs: 5 per page, each a fresh navigation, in one browser session per page: load 1 with an empty cache, loads 2 to 5 with it
Budgets: the defaults, which are what REQ-001 asks for: LCP 2500 ms and CLS 0.1 (INP 200 ms needs a flow), supporting FCP 1800 ms and TTFB 800 ms. DOMContentLoaded, load, transfer size and requests are shown without a status.
Viewport: 1280x800, a desktop size <!-- REVIEW -->
Throttling: none: this adapter can't throttle
Adapter: Playwright-driven Chromium, run by a CI script (no MCP session)
```

Two checks fired. First, the target is a loopback host:

```
Dev server?
http://127.0.0.1:3000 is a loopback address, which often means a hot-reloading development server, and unbundled modules and live reload make load timings meaningless. This app has no build step (server.js serves public/ as it is), but I can't see how the server being measured was started. Measure a production build or a preview server instead, or this one?

1. A production build or a preview server: give me its URL
2. Measure http://127.0.0.1:3000 anyway: the numbers are labelled as measured on a loopback host
```

Answer used: `Measure http://127.0.0.1:3000 anyway`. CI is the only environment, and the app has no
production build: `npm start` and the examples workflow both run `node server.js`. The label is in
each report's notes. The collector's `dev_markers` came back empty on the first load, and on all
the others.

Second, My loans needs a session:

```
Log in first
My loans needs a signed-in member: without a session, /loans redirects to /login?next=%2Floans. Before the first load, log in as a member in the browser that will be measured, then tell me. I won't type, store or ask for a password.
```

Answer used: logged in. In CI, the script signed in before the first load, in place of the user
(see below). The skill typed no password and read no credential.

No flow is measured, so the data-effects check has nothing to check (the setup data behind the
sign-in is described below). CI is not production.

## How the browser was driven

- **Where**: GitHub Actions
  [run 49271816751](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49271816751), job
  `perf-ui`, on branch `phase-2-examples` at commit `59503e2`, `ubuntu-latest`. The job installed
  the project's dev dependencies (`@playwright/test` 1.66.0) and Playwright's Chromium, started the
  app with `node server.js` (Node 26, test mode) at http://127.0.0.1:3000, then ran
  `examples/ci/perf-ui-collect.mjs` on the same runner. The measuring step ran from 11:06:20 to
  11:06:38 UTC, and every job of the run passed. The first measurement used the same job; only the
  script's targets differed (see the next section).
- **No MCP session**: the script plays the adapter. It drives Chromium 160.0.8195.19, headless,
  with Playwright 1.66.0, in a 1280x800 viewport, with no CPU or network throttling.
- **Loads**: one new browser context per page (empty cache), kept for that page's 5 loads. Each
  load is `page.goto(url)`, a fresh navigation that returns once it commits, followed by
  `page.evaluate` of the skill's collector, `skills/perf-ui/assets/collectors/page-load.js`. The
  collector is read from the file, passed unchanged and wrapped as `(<function>)()`, and it waits
  for the load event, plus one second, on its own. Results are kept in run order, untouched.
- **Sign-in, in place of the user's own log-in**: before the first load, the script created a
  member through the API (`POST /api/members`, with the librarian's fixed API token), signed it in
  (`POST /api/auth/login`) and borrowed two books with a copy on the shelf for it
  (`GET /api/books?available=true&pageSize=2`, then `POST /api/loans` twice). Each page's browser
  context got that session, as the `sid` cookie. The librarian token and the member password are
  demo-only values the workflow sets for an app that lives in memory for one job. Nothing was
  typed into a page.
- **Timestamp**: `2026-12-14 11:06`, the runner's clock in UTC, recorded by the script just after
  it started the browser. The skill reads the time from the page
  (`new Date().toLocaleString('sv')`). Here it came from the same machine, but not from the page.
- **Results**: `perf-ui-raw.json`, `perf-ui.log` and `app.log`, uploaded as the job's `perf-ui`
  artifact. The copies used here match the files the run published, byte for byte. The 15 load
  results are also kept, unchanged, in the three measurement files next to the reports. The
  script's log line is `wrote .../perf-ui-raw.json: 3 targets x 5 loads (Chromium 160.0.8195.19)`.
  The app's log has only its start line, `Demo Library on http://127.0.0.1:3000 (test mode)`.

## The first measurement, and why the pages were measured again

The first pass of Steps 3 to 8 used
[run 49189750825](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49189750825) (commit
`46e4e3d`), with the targets of the plan above. Before its preview, the skill found that the search
matched no book. Once cached, the search page's document was 2.5 KB, against 12.9 KB for the
catalog. In `data/books.json`, the three books with "harbor" in the title are a mystery, a cooking
and a children's book, and none is poetry. That preview labelled the target "Catalog search, no
matches" and flagged it for review. It also flagged that the catalog had been measured signed out,
while REQ-001's acceptance criterion 44 measures it signed in. After "Looks good", the skill wrote
three reports from that run.

Then the CI script was fixed (commit `59503e2`): every page is now loaded signed in as the member,
and the search is `/?q=harbor`, which matches 3 of the 120 books. The pages were measured again in
[run 49271816751](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49271816751). That run's
app already has the colour-contrast fix (commit `58a4862`), which changed one colour in the
stylesheet and nothing else. Its reports replaced the first three under the same names. The first
run's raw results were uploaded as that run's `perf-ui` artifact. The targets for the second run:

```
Targets, environment CI (http://127.0.0.1:3000), all signed in as the member, who has 2 books on loan:
  1. Catalog: /
  2. Catalog search: /?q=harbor <!-- REVIEW -->
  3. My loans: /loans
```

## Steps 3 to 6, as they ran in CI

- Step 3: every load reported `hidden: false` and the viewport `1280x800@1x`. No throttling was
  applied, and the conditions say so.
- Step 4: 5 loads per page, 15 in all. Each ended on the requested path (`/` for the catalog and
  the search, `/loans` for My loans): none landed on the login page. LCP and CLS were supported on
  every load, `dev_markers` was always empty, and the Resource Timing buffer never filled.
- Step 5: no flow (see the plan).
- Step 6: trace insights need Chrome DevTools MCP, so there are none.

## Step 7: measurements and preview

The report script takes one page per report, or two to compare (`targets`: "one target, or two to
compare"). Comparing the catalog with My loans would mean nothing, so the skill wrote one
measurements file per page in the system temp directory:
`<tmpdir>/perf-ui-2026-12-14-catalog.json`, `<tmpdir>/perf-ui-2026-12-14-catalog-search.json` and
`<tmpdir>/perf-ui-2026-12-14-my-loans.json`. Each holds that page's 5 load results exactly as the
collector returned them (checked: equal to the raw results). It also has `title`, `subtitle`,
`generated_at` (`2026-12-14 11:06 UTC`), `adapter: "playwright"` (the schema's value for a
Playwright-driven browser), `conditions` (viewport, no CPU or network throttling, the cache state)
and `notes`. There is no `budgets` key, because the defaults apply. The labels are the CI script's.

Before the preview, the skill checked what each page had shown. It rendered the pages in-process
with the app's own unit-test helper (no port opened), signed in as a member with 2 books on loan.
The documents agree with the CI loads, which transferred 15.3 KB, 4.4 KB and 3.7 KB once cached:

| Page | Document | Shows |
|---|---|---|
| `/` | 15,410 bytes | "Showing 1–20 of 120 books", with a Borrow button on each |
| `/?q=harbor` | 4,223 bytes | "Showing 1–3 of 3 books" |
| `/loans` | 3,521 bytes | "(2 of 3)" |

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_perf_report.py" "<tmpdir>/perf-ui-2026-12-14-catalog.json" --check
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_perf_report.py" "<tmpdir>/perf-ui-2026-12-14-catalog-search.json" --check
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_perf_report.py" "<tmpdir>/perf-ui-2026-12-14-my-loans.json" --check
```

Exit code 0 for all three, and nothing on stderr: no errors, no warnings. `${CLAUDE_SKILL_DIR}` is
the installed skill folder; this example used the repository's copy, `skills/perf-ui`. The three
summaries, shortened (the medians are in the preview):

```
catalog          ok: true  mode: load  diagnosis: "Diagnosis: page load is within every budget"  budget: pass 4, warn 0, fail 0, na 0  first_run_slow: true  warnings: []
catalog-search   ok: true  mode: load  diagnosis: "Diagnosis: page load is within every budget"  budget: pass 4, warn 0, fail 0, na 0  first_run_slow: true  warnings: []
my-loans         ok: true  mode: load  diagnosis: "Diagnosis: page load is within every budget"  budget: pass 4, warn 0, fail 0, na 0  first_run_slow: true  warnings: []
```

The preview, built only from the script's output (its summaries, and the diagnosis lines it
computes):

````
## UI performance — REQ-001 Core Web Vitals: catalog, catalog search and My loans page loads

Mode: load   Adapter: Playwright MCP, as the report labels it (here a CI script driving Playwright, no MCP session)   Browser: Chrome (headless) 160
Conditions: viewport 1280x800, no CPU or network throttling, app on the same machine; 5 runs per page, the first with an empty cache; median reported

### Catalog (signed in as a member: the first page of the catalog, 20 of 120 books)

Diagnosis: page load is within every budget
All 4 budgeted metrics are inside their budget in this lab run.

| Metric | Median | Budget | Status |
|---|---|---|---|
| Time to First Byte | 4 ms | 800 ms | pass |
| First Contentful Paint | 28 ms | 1,800 ms | pass |
| Largest Contentful Paint | 28 ms | 2,500 ms | pass |
| Cumulative Layout Shift | 0 | 0.1 | pass |
| DOMContentLoaded | 18 ms | — | no budget |
| Load event | 20 ms | — | no budget |
| Transferred | 15.3 KB | — | no budget |
| Requests | 3 | — | no budget |

First run: flagged. The first load ran with an empty cache: Load event 50 ms, against 19 ms once cached (2.63×). First-time visitors pay that cost.
Runs vary a lot (spread 165% of the median): add runs or check for background load before trusting small differences.
Slowest requests (median run): http://127.0.0.1:3000/static/styles.css (link) 0 ms, 0 KB, 200 · http://127.0.0.1:3000/static/app.js (script) 0 ms, 0 KB, 200. Both came from the cache; the page makes no other request.

### Catalog search "harbor" (signed in as a member: /?q=harbor, 3 of 120 books)

Diagnosis: page load is within every budget
All 4 budgeted metrics are inside their budget in this lab run.

| Metric | Median | Budget | Status |
|---|---|---|---|
| Time to First Byte | 2 ms | 800 ms | pass |
| First Contentful Paint | 20 ms | 1,800 ms | pass |
| Largest Contentful Paint | 20 ms | 2,500 ms | pass |
| Cumulative Layout Shift | 0 | 0.1 | pass |
| DOMContentLoaded | 13 ms | — | no budget |
| Load event | 15 ms | — | no budget |
| Transferred | 4.4 KB | — | no budget |
| Requests | 3 | — | no budget |

First run: flagged. The first load ran with an empty cache: Load event 28 ms, against 14 ms once cached (1.93×). First-time visitors pay that cost.
Runs vary a lot (spread 107% of the median): add runs or check for background load before trusting small differences.
Slowest requests (median run): http://127.0.0.1:3000/static/styles.css (link) 0 ms, 0 KB, 200 · http://127.0.0.1:3000/static/app.js (script) 0 ms, 0 KB, 200. Both came from the cache.

### My loans (signed in as a member with 2 books on loan)

Diagnosis: page load is within every budget
All 4 budgeted metrics are inside their budget in this lab run.

| Metric | Median | Budget | Status |
|---|---|---|---|
| Time to First Byte | 2 ms | 800 ms | pass |
| First Contentful Paint | 20 ms | 1,800 ms | pass |
| Largest Contentful Paint | 20 ms | 2,500 ms | pass |
| Cumulative Layout Shift | 0 | 0.1 | pass |
| DOMContentLoaded | 11 ms | — | no budget |
| Load event | 12 ms | — | no budget |
| Transferred | 3.7 KB | — | no budget |
| Requests | 3 | — | no budget |

First run: flagged. The first load ran with an empty cache: Load event 29 ms, against 12 ms once cached (2.42×). First-time visitors pay that cost.
Runs vary a lot (spread 150% of the median): add runs or check for background load before trusting small differences.
Slowest requests (median run): http://127.0.0.1:3000/static/styles.css (link) 0 ms, 0 KB, 200 · http://127.0.0.1:3000/static/app.js (script) 0 ms, 0 KB, 200. Both came from the cache.

Flow steps: none (load mode; see Caveats).

Needs your review:
- The search term "harbor" was chosen by the CI script, not by your message. It matches 3 of the 120 books. <!-- REVIEW -->
- Every page was measured as one member, created by the CI script, with 2 books on loan, both on time. REQ-001 names no loan count. <!-- REVIEW -->
- Viewport 1280x800: REQ-001 says desktop but gives no size. <!-- REVIEW -->
- Three reports, one per page, because the report script takes one page per report (two only to compare): docs/qa/reports/perf-ui-2026-12-14-catalog.html, perf-ui-2026-12-14-catalog-search.html and perf-ui-2026-12-14-my-loans.html. These names hold the first measurement's reports, which these would replace. <!-- REVIEW -->
- Warnings from the script: none. Inconclusive steps: none (no flow).

Caveats:
- Lab data from one CI runner and one headless Chromium, 5 loads per page: not field data. The budgets are the web-vitals "good" thresholds, defined for real users at the 75th percentile, applied here to lab medians.
- No CPU or network throttling, and the app on the same machine as the browser: there was no network latency, so members over a network will see a longer TTFB, and FCP and LCP with it.
- Dev server: 127.0.0.1 is a loopback host, but not a hot-reload dev server (no build step or live reload, no dev-server markers). Each report says so.
- INP not measured: there's no flow, because every action in the app ends in a full page load, which the flow probe can't survive. Of REQ-001's Core Web Vitals, only LCP and CLS are checked.
- Unsupported metrics: none. LCP and CLS came back on every load.
- Each page's cold first load is kept in its median and flagged. The Load event of loads 2 to 5 was 17 to 20 ms on the catalog, 12 to 15 ms on the search and 11 to 12 ms on My loans: most of each spread is that first load.
````

The skill then asked:

```
UI performance reports
Write the three reports to docs/qa/reports/: perf-ui-2026-12-14-catalog.html, perf-ui-2026-12-14-catalog-search.html and perf-ui-2026-12-14-my-loans.html?

1. Looks good: write the reports now
2. Edit something: more runs, other budgets, another page, state or viewport
```

Answer used: `Looks good`.

## Step 8: write the reports

The reports of the first measurement were in `docs/qa/reports/` under these names, so the skill
asked:

```
Reports already exist
docs/qa/reports/ already has perf-ui-2026-12-14-catalog.html, perf-ui-2026-12-14-catalog-search.html and perf-ui-2026-12-14-my-loans.html, with their .json files, from the first measurement. Overwrite them, or write the new reports as -v2?

1. Overwrite
2. Write -v2
```

Answer used: `Overwrite`. The first measurement's search matched no book and its catalog wasn't
signed in, so the new reports replace it. The six old files were deleted, then, from the project
root:

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_perf_report.py" "<tmpdir>/perf-ui-2026-12-14-catalog.json" --out "docs/qa/reports/perf-ui-2026-12-14-catalog.html"
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_perf_report.py" "<tmpdir>/perf-ui-2026-12-14-catalog-search.json" --out "docs/qa/reports/perf-ui-2026-12-14-catalog-search.html"
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_perf_report.py" "<tmpdir>/perf-ui-2026-12-14-my-loans.json" --out "docs/qa/reports/perf-ui-2026-12-14-my-loans.html"
```

Exit code 0 each time, with no warnings, and each summary's `written` lists its report. Then the
skill asked:

```
Keep the measurements?
Keep each page's measurements next to its report, as docs/qa/reports/perf-ui-2026-12-14-catalog.json, perf-ui-2026-12-14-catalog-search.json and perf-ui-2026-12-14-my-loans.json, so a later run can be compared against them?

1. Keep them
2. No: the reports are enough
```

Answer used: `Keep them`. The three files were copied, unchanged, from the temp directory. The
report back:

```
Wrote three UI performance reports, one per page. Each is one file that opens offline, with its measurements next to it. They replace the first measurement's reports, under the same names:
- docs/qa/reports/perf-ui-2026-12-14-catalog.html and .json
- docs/qa/reports/perf-ui-2026-12-14-catalog-search.html and .json
- docs/qa/reports/perf-ui-2026-12-14-my-loans.html and .json
Measured in CI, run https://github.com/RaphaelFGomes/qa-skills/actions/runs/49271816751 (commit 59503e2): headless Chromium 160 driven by Playwright from a CI script, signed in as a member on every page, 1280x800, no throttling, 5 loads per page.

- Diagnosis, on all three pages: page load is within every budget. On each, 4 budgets passed, 0 warned and 0 failed.
- Catalog: LCP 28 ms, CLS 0, FCP 28 ms, TTFB 4 ms.
- Catalog search "harbor", 3 results: LCP 20 ms, CLS 0, FCP 20 ms, TTFB 2 ms.
- My loans, 2 books on loan: LCP 20 ms, CLS 0, FCP 20 ms, TTFB 2 ms.
- REQ-001: LCP and CLS meet the "good" thresholds on both pages, with a wide margin (LCP at most 28 ms, against 2,500 ms). INP wasn't measured, so the Core Web Vitals line is only partly checked: every action in the app reloads the page, which the flow probe can't survive.
- Slowest request: none stands out. Besides the document, each page loads only styles.css and app.js: 8 to 12 ms each on the cold first load, then 0 ms from the cache.
- Caveats: each page's first load was cold, 1.93 to 2.63 times slower than the cached ones, and stays in the median. Runs vary a lot relative to medians of a few milliseconds. There was no CPU or network throttling, and the app ran on the same machine as the browser, so there was no network latency. 127.0.0.1 is a loopback host, but the app has no dev server or live reload. This is lab data from one runner, not field data. No metric was unavailable.

Next steps:
- perf-locust or perf-k6 for behaviour under many users: this skill measures one. perf-locust has already covered REQ-001's load requirement (docs/qa/reports/perf-locust-2026-12-14.html).
- e2e-playwright for a functional check of the pages, and bug-report for a regression you want to file.
```

Last, the offer from Step 0, for the one setting the skill had to ask for:

```
Save the answer you gave into .qa-skills.yml, so that the next run skips the question? Nothing secret goes in it:

environments:
  - name: CI
    url: http://127.0.0.1:3000
default_environment: CI

1. Save
2. Not now
```

Answer used: `Not now`. No `.qa-skills.yml` was written.

## Files written

From the second measurement, replacing the first measurement's files of the same names:

- `docs/qa/reports/perf-ui-2026-12-14-catalog.html` and `docs/qa/reports/perf-ui-2026-12-14-catalog.json`
- `docs/qa/reports/perf-ui-2026-12-14-catalog-search.html` and `docs/qa/reports/perf-ui-2026-12-14-catalog-search.json`
- `docs/qa/reports/perf-ui-2026-12-14-my-loans.html` and `docs/qa/reports/perf-ui-2026-12-14-my-loans.json`

Nothing else in the project changed.

## Not done

- No browser was opened where the skill ran, and nothing was measured here. Every number comes
  from the collector results of the CI runs.
- INP wasn't measured, so REQ-001's Core Web Vitals line is checked for LCP and CLS only. The INP
  part of acceptance criterion 44 and test case 42 stays open.
- The reports were checked as files (script exit codes, no network references) but not opened in a
  browser here.
