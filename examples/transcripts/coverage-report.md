# Transcript: coverage-report

What running the skill looks like inside the Demo Library project (`examples/demo-app/` is the
project root, so paths below are relative to it). The unit tests are the only suite that produces
code coverage. The examples workflow on GitHub Actions runs `npm run test:coverage` and keeps the
`coverage/` folder with its results. The lcov file used here came from run
[49189750825](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49189750825) (commit 46e4e3d,
branch phase-2-examples), and run 49267768405 on commit 58a4862 wrote the same file byte for byte. The
skill read it as cached figures, parsed it with its bundled script, inventoried the three browser
suites, and wrote
[docs/qa/reports/coverage-report-2026-12-14.html](../demo-app/docs/qa/reports/coverage-report-2026-12-14.html).
`coverage/` is git-ignored, as in a real repo, so the lcov file itself isn't kept.

## Prompt

```
/qa:coverage-report
```

## Step 0: settings and discovery

- The skill read `references/discovery.md` before looking at the repo, then the other references as
  each step called for them (`coverage-data.md`, `behavioural-coverage.md`, `report-spec.md`).
  `manual-fallback.md` wasn't needed: Python 3 and both scripts were there.
- No `.qa-skills.yml`, and the message names nothing: values come from the repo.
- Scope: `repo` (no argument), not static.
- Stack map:

| Package | Language | Runner | Coverage command | Artifact | Thresholds |
|---|---|---|---|---|---|
| `demo-library` (one `package.json` at the root, no workspaces) | JavaScript (ES modules), Node 22+ | Node's built-in test runner | `npm run test:coverage`: `node --test --experimental-test-coverage --test-reporter=lcov --test-reporter-destination=coverage/lcov.info ... "test/unit/**/*.test.js"` | `coverage/lcov.info` | none configured |

- What the script really runs: `test:coverage` matches the same files as `test:unit`, the three
  test files in `test/unit/`. `app.test.js` has 14 tests, `catalog.test.js` 6 and `loans.test.js`
  15, so 35 in all. `helpers.js` is a helper, not a test file. This is the whole unit suite and
  the only one that measures code, so the report leads with it.
- Thresholds: none. No `--test-coverage-*` flag in the scripts, no c8 or nyc config, no
  `.qa-skills.yml`, and the CI step runs the script as is. The report uses the skill's stated
  default, 80% of lines, and labels it as a default, not a project rule.
- Behavioural layers (no percentage): Playwright (`playwright.config.ts`, `test/e2e/`), Selenium in
  Java (`selenium-java/`, JUnit) and Selenium in Python (`selenium-python/`, pytest). `tests/load/`
  holds a Locust load test, which measures speed, not coverage: noted, not inventoried.
- Outside the measurement: Node's runner reports only the files the tests load. The unit tests
  never load `server.js` (the start-up script, 43 lines) or `public/app.js` (the browser script,
  100 lines).
- Existing artifact: `coverage/lcov.info` (18,256 bytes). The `app` job of
  `.github/workflows/examples.yml` runs `npm run test:coverage` and publishes `coverage/` with its
  results. The copy published by run 49189750825 is byte-identical to this file (sha256
  `eaf0e8a0...`), and so is the copy from run 49267768405 on commit 58a4862. Between 46e4e3d and
  58a4862, the only change under `src/`, `test/unit/`, `server.js`, `public/` and `package.json` is
  `public/styles.css`, which the unit tests don't measure.
- Discovery wasn't ambiguous (one package, one coverage runner), so the skill didn't stop to ask
  about the stack.

## Step 1: how to get the numbers

An artifact exists, so the skill showed its age and asked:

```
Coverage data
coverage/lcov.info is already there: npm run test:coverage wrote it in GitHub Actions run 49189750825 (commit 46e4e3d), which finished on 2026-12-14 at 01:11 UTC, about 10 hours ago. Since that commit, the only change in the folders it measures is public/styles.css, which the unit tests don't load, and run 49267768405 on the current commit 58a4862 wrote the same file byte for byte. Use these figures, or run the unit tests again?

1. Use the cached CI figures (Recommended)
2. Run npm run test:coverage now
```

Answer used: `Use the cached CI figures`. The report says "figures cached from CI run 49189750825".

## Step 2: parse

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/parse_coverage.py" demo-library=coverage/lcov.info --root . --out "<tmp>/coverage.json"
```

`<tmp>` is a fresh folder outside the repo, deleted at the end. Exit code 0, no warnings, no
unresolved paths. The summary on stdout (the temp path shortened):

```json
{
  "ok": true,
  "schema": "qa-coverage/1",
  "packages": [
    {
      "name": "demo-library",
      "format": "lcov",
      "artifact": "coverage/lcov.info",
      "artifact_modified": "2026-12-14T10:43:11Z",
      "files": 6,
      "unresolved_paths": 0,
      "totals": {
        "lines": {"covered": 755, "total": 971, "pct": 77.75},
        "branches": {"covered": 219, "total": 289, "pct": 75.77},
        "functions": {"covered": 102, "total": 139, "pct": 73.38}
      },
      "zero_coverage_files": 0
    }
  ],
  "largest_gaps": [
    {"package": "demo-library", "path": "src/app.js", "metric": "lines", "pct": 72.07, "uncovered": 124},
    {"package": "demo-library", "path": "src/views.js", "metric": "lines", "pct": 60.5, "uncovered": 79},
    {"package": "demo-library", "path": "src/store.js", "metric": "lines", "pct": 91.34, "uncovered": 9},
    {"package": "demo-library", "path": "src/auth.js", "metric": "lines", "pct": 92.3, "uncovered": 4}
  ],
  "warnings": [],
  "written": "<tmp>/coverage.json"
}
```

Per file, from the normalised JSON:

| File | Lines | Branches | Functions |
|---|---|---|---|
| `src/app.js` | 320/444 (72.07%) | 85/125 (68%) | 41/62 (66.12%) |
| `src/auth.js` | 48/52 (92.3%) | 11/14 (78.57%) | 7/9 (77.77%) |
| `src/catalog.js` | 84/84 (100%) | 48/51 (94.11%) | 10/10 (100%) |
| `src/loans.js` | 87/87 (100%) | 33/33 (100%) | 12/12 (100%) |
| `src/store.js` | 95/104 (91.34%) | 25/30 (83.33%) | 20/28 (71.42%) |
| `src/views.js` | 121/200 (60.5%) | 17/36 (47.22%) | 12/18 (66.66%) |

The skill then read the uncovered lines against the code, to name the behaviour behind each gap:

- `src/app.js`: whole handlers never run: `POST /api/members`, `GET` and `DELETE /api/members/{id}`,
  `PATCH` and `DELETE /api/books/{id}`, `GET /api/loans`, `POST /api/auth/logout`, and the
  `/books/{id}`, `/login` and `/static/{file}` pages. Adding a book only fails in the tests (the 201
  path, 306-307, never runs). Other lines that never run: the 404 for another member's loan
  (141-142), the 403 when staff renew a member's loan (381-382), invalid JSON bodies (85-89), and
  the 500 and HTML error responses (434-440). The lcov function records also show four one-line
  routes that never run, although their one line counts as covered: `GET /health`, `GET /api/me`,
  `GET /api/genres` and `GET /api/loans/{id}`.
- `src/views.js`: every page but the catalog (117-200), and the header and Borrow button for a
  signed-in user (19, 52-53).
- `src/store.js`: the 50 load-test members (32-34), `addBook` (54-56), `updateBook` (59-61).
- `src/auth.js`: `Sessions.delete`, used by sign-out (30-31), and `Sessions.deleteFor`, used when a
  member is deleted (34-35).
- Nothing in any suite checks `MEMBER_HAS_LOANS`, `COPIES_ON_LOAN`, `BOOK_ON_LOAN`,
  `DUPLICATE_EMAIL` or `DUPLICATE_ISBN`, or a member reaching another member's loan. The browser
  suites call `POST` and `DELETE /api/members` (and the Python suite, the book endpoints) only to
  set up their data.

## Step 3: behavioural layers

Repo scope, so this is an inventory only: comparing it with expected scenarios is for feature scope.
The scenarios were counted from the spec files, with data-driven cases expanded from their JSON data
files. Each count matches the runner's own listing in the results that run 49267768405 published.

| Suite | Spec files | Scenarios | How they add up | Runner's listing, run 49267768405 |
|---|---|---|---|---|
| Playwright, `test/e2e/` | 7 (plus `auth.setup.ts`) | 25 | 17 `test()` calls, 5 of them in loops over 3, 3, 2, 3 and 2 data rows: 12 + 13 | `Total: 27 tests in 8 files` (25 and the 2 sign-in setup steps); 27 passed |
| Selenium Java, `selenium-java/` | 7 test classes | 21 | 18 test methods, 2 parameterized over 3 and 2 rows: 16 + 5 | Surefire: 21 run, 0 failures, 0 errors |
| Selenium Python, `selenium-python/` | 6 test files | 18 | 14 test functions, 3 parametrized over 2, 3 and 2 rows: 11 + 7 | `18 tests collected`; 18 passed |

Only committed suites are counted: the inventory reflects commit 58a4862.

## Step 4: the narrative spec

The skill wrote the spec (`references/report-spec.md`) in the temp folder. It holds words only: area
names, the verdict sentence, what works, the risks, next steps, the test to add for each worklist
file (each modelled on an existing test it names), the E2E counts, the unmeasured area and the
notes. It has no `thresholds` key: none is configured, so the renderer applies its default and labels
it. `source.kind` is `ci`.

<details>
<summary>spec.json, as written (the renderer strips the REVIEW markers)</summary>

```json
{
  "title": "Test Coverage Report",
  "project": "Demo Library",
  "scope": "whole repository",
  "source": {"kind": "ci", "note": "figures cached from CI run 49189750825 (2026-12-14)"},
  "areas": {
    "demo-library": {
      "label": "Library app, server side<!-- REVIEW -->",
      "meaning": "A little more than 1 line in 5 never runs in the unit tests, and about 1 decision path in 4 (70 of 289) is never taken. The gaps are the librarian's tools and the web pages; the loan rules and catalog search are fully covered."
    }
  },
  "verdict_sentence": "Just under the bar: the unit tests run 77.75% of the server code's lines against an 80% default target, 22 lines short; the loan rules and catalog search are fully tested, but the librarian's tools, the checks that keep members out of each other's loans and most web pages are not.",
  "working_well": [
    "The REQ-001 loan rules are fully tested: every line, decision path and function behind the loan limit, due dates, the single renewal, overdue fines and the fines block runs in the unit tests.",
    "Catalog search (filters, sorting, paging) runs every line in the tests; only 3 of its 51 decision paths are never taken.",
    "Signing in and sessions: 48 of 52 lines run. Only signing out and ending a deleted member's sessions are untested.",
    "The main member journeys are tested through the real request handler, without starting a server: borrowing, the loan limit, renewing once, the overdue rule, a late return with its fine, and paying fines.",
    "Three browser test suites (Playwright, and Selenium in Java and in Python) walk through the same loan journeys the way a member would, and all three passed in the latest CI run."
  ],
  "risks": [
    {"area": "Librarian tools<!-- REVIEW -->", "text": "Adding, viewing or deleting a member, and changing or deleting a book, have no unit test; adding a book is only tested when it is refused. The browser suites call some of these to prepare their data, but no test checks the rules that protect the data: a member with books on loan can't be deleted, a book's copies can't drop below those on loan, a book on loan can't be deleted, and duplicate emails or ISBNs are refused."},
    {"area": "Privacy between members<!-- REVIEW -->", "text": "No unit test checks that a member can't open, list or return another member's loans, or that staff can't renew a member's loan, and the three browser suites don't check it either. The code has these checks, but today nothing would notice if a change broke them."},
    {"area": "Web pages<!-- REVIEW -->", "text": "The unit tests render only the catalog page, and only for a visitor who is not signed in. The book page, the sign-in page, My loans (fines, overdue badges, the Renew and Return buttons) and the error pages never render in a unit test. The browser suites open these pages, but they check behaviour without measuring code, so this report can't credit them."}
  ],
  "next_steps": [
    {"action": "Test the librarian's tools: add, change and delete books and members, including the refusals that protect the data", "why": "The biggest block of untested business rules, and no other suite checks them. Those handlers alone hold more than the 22 uncovered lines needed to reach the bar.", "effort": "Medium<!-- REVIEW -->"},
    {"action": "Test that members can't reach each other's loans (open, list, return) and that staff can't renew a member's loan", "why": "If a change broke these checks, one member could see another's loans, and nothing would catch it today.", "effort": "Small<!-- REVIEW -->"},
    {"action": "Render every page in a unit test, signed in where it matters: the book page, sign-in, My loans with an overdue loan and a fine, the not-found and error pages", "why": "Only the catalog page is checked today. The page templates hold the second-largest gap (79 uncovered lines); the browser suites see these pages but give no number.", "effort": "Small<!-- REVIEW -->"},
    {"action": "Agree a coverage target with the team and let CI enforce it", "why": "The project sets none, so this report judges against an 80% default. Node's test runner can fail the run below a bar (--test-coverage-lines, --test-coverage-branches).", "effort": "Small<!-- REVIEW -->"}
  ],
  "worklist": {
    "min_zero_lines": 10,
    "tests": {
      "src/app.js": {
        "test": "In test/unit/app.test.js, a 'librarian tools' block modelled on 'only librarians add books, and invalid fields are listed' (LIBRARIAN_TOKEN): add a book with a valid ISBN (201, Location), then again (409 DUPLICATE_ISBN); PATCH it and lower its copies below those on loan (409 COPIES_ON_LOAN); delete it while on loan (409 BOOK_ON_LOAN), then after the return (204); add, read and delete a member (409 DUPLICATE_EMAIL, 409 MEMBER_HAS_LOANS). Modelled on 'a member borrows a book: due in 14 days, one copy fewer on the shelf': GET /api/loans by status and memberId (403 for another member's id), and another member's loan is a 404. Also call GET /api/genres and GET /health: one-line routes that the line figure counts as covered, though no test calls them.<!-- REVIEW -->",
        "effort": "M<!-- REVIEW -->"
      },
      "src/views.js": {
        "test": "In the 'pages' block, modelled on 'the catalog page shows 20 books and the result count': GET /books/bk-0001 signed in as a member (details and the Borrow button); GET /login?next=/loans (the form keeps next); GET /loans for a member with an overdue loan and a 5.00 fine, set up with the test hook as in 'a late return adds a fine; 5.00 or more blocks borrowing until paid' (overdue badge, fines total, blocked notice); GET /loans as the librarian (staff notice); an unknown page (404) and POST / (the HTML error page, 405).<!-- REVIEW -->",
        "effort": "S<!-- REVIEW -->"
      },
      "src/store.js": {
        "test": "Reached by the librarian tests for src/app.js (addBook, updateBook). For lines 32-34, a new test/unit/store.test.js that calls createStore the way makeApp in test/unit/helpers.js does, with loadMembers: 2, and checks that load-member-002@library.test exists.<!-- REVIEW -->",
        "effort": "S<!-- REVIEW -->"
      },
      "src/auth.js": {
        "test": "In 'access and errors', modelled on 'wrong credentials are refused without saying which part was wrong': sign in, POST /api/auth/logout with the token (204), then GET /api/me with the same token is a 401. Deleting a member in the librarian tests reaches the rest (ending that member's sessions).<!-- REVIEW -->",
        "effort": "S<!-- REVIEW -->"
      }
    }
  },
  "e2e_inventory": [
    {"suite": "Browser tests (Playwright)", "framework": "Playwright", "specs": 7, "scenarios": 25, "areas": "Borrowing, availability, renewing, returns and fines, My loans; keyboard-only use and a WCAG 2.2 AA scan (plus 2 sign-in setup steps). All passed in the latest CI run."},
    {"suite": "Browser tests (Selenium, Java)", "framework": "Selenium + JUnit", "specs": 7, "scenarios": 21, "areas": "Borrowing, availability, renewing, returning, fines, My loans; keyboard-only use. All passed in the latest CI run."},
    {"suite": "Browser tests (Selenium, Python)", "framework": "Selenium + pytest", "specs": 6, "scenarios": 18, "areas": "Borrowing, availability, renewals, returns and fines, My loans; keyboard-only use. All passed in the latest CI run."}
  ],
  "unmeasured": [
    {"area": "Library app, browser side<!-- REVIEW -->", "reason": "public/app.js, the script behind the Borrow, Renew, Return, Pay fines and Sign in and out buttons, runs only in the browser. The unit tests can't load it, and the browser suites that click those buttons don't collect code coverage."}
  ],
  "notes": [
    "Figures: the lcov file that npm run test:coverage (Node's built-in test runner, the 35 unit tests in test/unit/) wrote in GitHub Actions run 49189750825, commit 46e4e3d: https://github.com/RaphaelFGomes/qa-skills/actions/runs/49189750825. The measured code hasn't changed since: run 49267768405 on commit 58a4862 wrote the same file byte for byte.",
    "Code and test suites were read at commit 58a4862.",
    "Only files the unit tests load are measured: server.js (the start-up script) and public/app.js (the browser script) are outside the figure.",
    "Node's built-in coverage counts every line of a measured file, comments and blank lines included, so its line figure isn't directly comparable with tools that count statements.",
    "Browser suites, from run 49267768405 on commit 58a4862: Playwright 27 passed (25 scenarios and 2 sign-in setup steps), Selenium Java 21 passed, Selenium Python 18 passed. Scenarios are counted, never turned into a percentage.",
    "tests/load/ holds a Locust load test. It measures speed under load, not coverage, so it isn't counted here."
  ]
}
```

</details>

## Step 5: preview

The figures in the preview come from the parser's JSON, with the renderer's rules: the gate, the gap
to target, the hot spot, the ranking and the line ranges.

````
Needs your review (each item is marked <!-- REVIEW --> below):
1. Area names: "Library app, server side" (package demo-library) and "Library app, browser side" (public/app.js).
2. Listing the browser script as its own "not measured" area: it belongs to the one package, but no run measures it.
3. Risk headings: "Librarian tools", "Privacy between members", "Web pages".
4. Rough efforts of the next steps: Medium, Small, Small, Small.
5. The tests proposed in the worklist, and their efforts (M, S, S, S). Each one names the existing test it is modelled on.

# Test Coverage Report
Demo Library · whole repository · 2026-12-14 · figures cached from CI run 49189750825 (2026-12-14)

## At risk (1 area not measured)
Just under the bar: the unit tests run 77.75% of the server code's lines against an 80% default target, 22 lines short; the loan rules and catalog search are fully tested, but the librarian's tools, the checks that keep members out of each other's loans and most web pages are not.

## At a glance
| Area | Health | How well tested | What it means |
|---|---|---|---|
| Library app, server side <!-- REVIEW --> | Red: At risk | ████████░░ 77.75% of lines (755/971), target 80% | lines coverage 77.75% is below the 80% bar. The bar is a stated default, not a project rule. A little more than 1 line in 5 never runs in the unit tests, and about 1 decision path in 4 (70 of 289) is never taken. The gaps are the librarian's tools and the web pages; the loan rules and catalog search are fully covered. |
| Library app, browser side <!-- REVIEW --> | Grey: Not measured | not measured | public/app.js, the script behind the Borrow, Renew, Return, Pay fines and Sign in and out buttons, runs only in the browser. The unit tests can't load it, and the browser suites that click those buttons don't collect code coverage. |
| Browser tests (Playwright) | Grey: Inventory only | 7 specs, 25 scenarios (no %) | Borrowing, availability, renewing, returns and fines, My loans; keyboard-only use and a WCAG 2.2 AA scan (plus 2 sign-in setup steps). All passed in the latest CI run. |
| Browser tests (Selenium, Java) | Grey: Inventory only | 7 specs, 21 scenarios (no %) | Borrowing, availability, renewing, returning, fines, My loans; keyboard-only use. All passed in the latest CI run. |
| Browser tests (Selenium, Python) | Grey: Inventory only | 6 specs, 18 scenarios (no %) | Borrowing, availability, renewals, returns and fines, My loans; keyboard-only use. All passed in the latest CI run. |

Chart, "Coverage by area (tick = threshold)": one red bar, Library app, server side, 77.75% of lines (755/971), with the tick at 80%. Buttons: Download PNG, Download SVG.

## What is working well
- The REQ-001 loan rules are fully tested: every line, decision path and function behind the loan limit, due dates, the single renewal, overdue fines and the fines block runs in the unit tests.
- Catalog search (filters, sorting, paging) runs every line in the tests; only 3 of its 51 decision paths are never taken.
- Signing in and sessions: 48 of 52 lines run. Only signing out and ending a deleted member's sessions are untested.
- The main member journeys are tested through the real request handler, without starting a server: borrowing, the loan limit, renewing once, the overdue rule, a late return with its fine, and paying fines.
- Three browser test suites (Playwright, and Selenium in Java and in Python) walk through the same loan journeys the way a member would, and all three passed in the latest CI run.

## Where the risk is
- **Librarian tools** <!-- REVIEW -->: Adding, viewing or deleting a member, and changing or deleting a book, have no unit test; adding a book is only tested when it is refused. The browser suites call some of these to prepare their data, but no test checks the rules that protect the data: a member with books on loan can't be deleted, a book's copies can't drop below those on loan, a book on loan can't be deleted, and duplicate emails or ISBNs are refused.
- **Privacy between members** <!-- REVIEW -->: No unit test checks that a member can't open, list or return another member's loans, or that staff can't renew a member's loan, and the three browser suites don't check it either. The code has these checks, but today nothing would notice if a change broke them.
- **Web pages** <!-- REVIEW -->: The unit tests render only the catalog page, and only for a visitor who is not signed in. The book page, the sign-in page, My loans (fines, overdue badges, the Renew and Return buttons) and the error pages never render in a unit test. The browser suites open these pages, but they check behaviour without measuring code, so this report can't credit them.

## Recommended next steps
| Priority | Action | Why it matters | Rough effort |
|---|---|---|---|
| 1 | Test the librarian's tools: add, change and delete books and members, including the refusals that protect the data | The biggest block of untested business rules, and no other suite checks them. Those handlers alone hold more than the 22 uncovered lines needed to reach the bar. | Medium <!-- REVIEW --> |
| 2 | Test that members can't reach each other's loans (open, list, return) and that staff can't renew a member's loan | If a change broke these checks, one member could see another's loans, and nothing would catch it today. | Small <!-- REVIEW --> |
| 3 | Render every page in a unit test, signed in where it matters: the book page, sign-in, My loans with an overdue loan and a fine, the not-found and error pages | Only the catalog page is checked today. The page templates hold the second-largest gap (79 uncovered lines); the browser suites see these pages but give no number. | Small <!-- REVIEW --> |
| 4 | Agree a coverage target with the team and let CI enforce it | The project sets none, so this report judges against an 80% default. Node's test runner can fail the run below a bar (--test-coverage-lines, --test-coverage-branches). | Small <!-- REVIEW --> |

## What the terms mean
- **Coverage**: the share of the code that runs while the automated tests run. Code that never runs has no safety net.
- **Decision paths (branches)**: the different ways the code can go at an if/else or a switch. Untested paths are where surprises hide.
- **End-to-end (E2E)**: tests that drive the real application like a user. They have no percentage: they are counted as scenarios exercised.
- **Threshold (gate)**: the minimum coverage the team agreed on. Below it, the area is marked at risk.

## Where to focus to raise coverage (developer worklist)
### Library app, server side
- Gap to target: ~22 more covered lines, to reach 80% of lines
- Hot spot: src, 216 of 216 uncovered lines

Biggest wins, by uncovered lines:
| File | Now | To gain | Kind | Concrete test to add | Effort |
|---|---|---|---|---|---|
| src/app.js | 72.07% | 124 | deepen | In test/unit/app.test.js, a 'librarian tools' block modelled on 'only librarians add books, and invalid fields are listed' (LIBRARIAN_TOKEN): add a book with a valid ISBN (201, Location), then again (409 DUPLICATE_ISBN); PATCH it and lower its copies below those on loan (409 COPIES_ON_LOAN); delete it while on loan (409 BOOK_ON_LOAN), then after the return (204); add, read and delete a member (409 DUPLICATE_EMAIL, 409 MEMBER_HAS_LOANS). Modelled on 'a member borrows a book: due in 14 days, one copy fewer on the shelf': GET /api/loans by status and memberId (403 for another member's id), and another member's loan is a 404. Also call GET /api/genres and GET /health: one-line routes that the line figure counts as covered, though no test calls them. <!-- REVIEW --> | M <!-- REVIEW --> |
| src/views.js | 60.5% | 79 | deepen | In the 'pages' block, modelled on 'the catalog page shows 20 books and the result count': GET /books/bk-0001 signed in as a member (details and the Borrow button); GET /login?next=/loans (the form keeps next); GET /loans for a member with an overdue loan and a 5.00 fine, set up with the test hook as in 'a late return adds a fine; 5.00 or more blocks borrowing until paid' (overdue badge, fines total, blocked notice); GET /loans as the librarian (staff notice); an unknown page (404) and POST / (the HTML error page, 405). <!-- REVIEW --> | S <!-- REVIEW --> |
| src/store.js | 91.34% | 9 | deepen | Reached by the librarian tests for src/app.js (addBook, updateBook). For lines 32-34, a new test/unit/store.test.js that calls createStore the way makeApp in test/unit/helpers.js does, with loadMembers: 2, and checks that load-member-002@library.test exists. <!-- REVIEW --> | S <!-- REVIEW --> |
| src/auth.js | 92.3% | 4 | deepen | In 'access and errors', modelled on 'wrong credentials are refused without saying which part was wrong': sign in, POST /api/auth/logout with the token (204), then GET /api/me with the same token is a 401. Deleting a member in the librarian tests reaches the rest (ending that member's sessions). <!-- REVIEW --> | S <!-- REVIEW --> |

## Technical appendix (for engineers)
### Numeric coverage versus thresholds
| Package | Lines | Branches | Functions | Statements | Threshold | Gate | Source |
|---|---|---|---|---|---|---|---|
| demo-library | 77.75% | 75.77% | 73.38% | - | lines 80% (default) | Fail: lines | lcov, 2026-12-14 |

### Files under threshold: demo-library
| File | Now | Uncovered | Uncovered lines |
|---|---|---|---|
| src/app.js | 72.07% | 124 | 30, 37-38, 42-44, 85-86, 88-89, 141-142, 163-164, 167-168 (+21 more) |
| src/views.js | 60.5% | 79 | 19, 52-53, 117-132, 135-143, 146-190, 193-195, 198-200 |

### Behavioural E2E inventory
| Suite | Framework | Specs | Scenarios | Areas |
|---|---|---|---|---|
| Browser tests (Playwright) | Playwright | 7 | 25 | Borrowing, availability, renewing, returns and fines, My loans; keyboard-only use and a WCAG 2.2 AA scan (plus 2 sign-in setup steps). All passed in the latest CI run. |
| Browser tests (Selenium, Java) | Selenium + JUnit | 7 | 21 | Borrowing, availability, renewing, returning, fines, My loans; keyboard-only use. All passed in the latest CI run. |
| Browser tests (Selenium, Python) | Selenium + pytest | 6 | 18 | Borrowing, availability, renewals, returns and fines, My loans; keyboard-only use. All passed in the latest CI run. |

---
Scope: whole repository
Source: figures cached from CI run 49189750825 (2026-12-14)
Where no threshold was configured, 80% is used as a stated default, not a project rule.
Light rule: green when every gated metric is at least 10 points above its threshold, amber when it passes within 10 points, red below. Static presence maps use 90% / 60% cut-offs, also defaults.
Figures: the lcov file that npm run test:coverage (Node's built-in test runner, the 35 unit tests in test/unit/) wrote in GitHub Actions run 49189750825, commit 46e4e3d: https://github.com/RaphaelFGomes/qa-skills/actions/runs/49189750825. The measured code hasn't changed since: run 49267768405 on commit 58a4862 wrote the same file byte for byte.
Code and test suites were read at commit 58a4862.
Only files the unit tests load are measured: server.js (the start-up script) and public/app.js (the browser script) are outside the figure.
Node's built-in coverage counts every line of a measured file, comments and blank lines included, so its line figure isn't directly comparable with tools that count statements.
Browser suites, from run 49267768405 on commit 58a4862: Playwright 27 passed (25 scenarios and 2 sign-in setup steps), Selenium Java 21 passed, Selenium Python 18 passed. Scenarios are counted, never turned into a percentage.
tests/load/ holds a Locust load test. It measures speed under load, not coverage, so it isn't counted here.
````

```
Coverage report
Is the report right? Looks good writes docs/qa/reports/coverage-report-2026-12-14.html.

1. Looks good
2. Edit something
```

Answer used: `Looks good`.

## Step 6: write the report

No `paths.reports` is configured, so the file goes to the default folder, `docs/qa/reports`. No
coverage report for this date existed there.

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_report.py" --coverage "<tmp>/coverage.json" --spec "<tmp>/spec.json" --reports-dir "docs/qa/reports"
```

Exit code 0:

```json
{
  "overall": "red",
  "areas": [
    {
      "name": "demo-library",
      "light": "red",
      "weakest_metric": "lines",
      "pct": 77.75,
      "threshold": 80,
      "default_threshold": true,
      "gap_to_target": 22
    }
  ],
  "static_layers": [],
  "unmeasured": 1,
  "missing_narrative": [],
  "ok": true,
  "written": "docs/qa/reports/coverage-report-2026-12-14.html",
  "review_markers_removed": 17
}
```

`missing_narrative` is empty, so no section was left out. The file has no REVIEW marker left, no
local path and no reference to anything outside it. Its text matches the preview. The skill
deleted the temp folder, then reported:

```
Wrote docs/qa/reports/coverage-report-2026-12-14.html, one file that opens offline (the chart has Download PNG and Download SVG).

- Verdict: At risk. The figures are cached, from CI run 49189750825 (commit 46e4e3d, 2026-12-14). Run 49267768405 on commit 58a4862 wrote the same lcov file, so they match the current code. They cover the unit tests only: the 35 tests in test/unit/.
- Library app, server side (package demo-library): red, 77.75% of lines (755/971) against 80%, a stated default because the project sets no threshold. Decision paths 75.77% (219/289), functions 73.38% (102/139).
- Gap to target: about 22 more covered lines. All 216 uncovered lines are in src/.
- Files to test next: src/app.js, 72.07% with 124 uncovered lines (the librarian's book and member tools, the loan list, the checks between members), and src/views.js, 60.5% with 79 (every page but the catalog). Then src/store.js (9) and src/auth.js (4). No file is at 0%. src/loans.js and src/catalog.js run every line.
- Not measured: the browser script, public/app.js, which runs only in the browser. server.js, the start-up script, isn't loaded by the unit tests either.
- Browser suites, counted and never turned into a percentage: Playwright 7 specs and 25 scenarios, Selenium Java 7 and 21, Selenium Python 6 and 18. All passed in CI run 49267768405.
- Nothing is still marked REVIEW in the file (17 markers removed).

Next: /qa:risk-prioritization re-ranks these gaps by risk, and /qa:test-pyramid shows the balance between the test layers.
```

The only question was fresh or cached figures, and that isn't a setting. No value had to be asked,
so there was nothing to offer to save in `.qa-skills.yml`.

## Files written

- `docs/qa/reports/coverage-report-2026-12-14.html`: the report.

## Not done

- No fresh coverage run. The figures are the CI run's, as the report says, and the measured code
  hasn't changed since.
- `public/app.js` and `server.js` have no coverage number. The browser suites run them but don't
  collect coverage.
- No comparison with expected scenarios, because that is for feature scope.
  `/qa:coverage-report feature REQ-001` would compare the suites with the REQ-001 test cases.
- The HTML wasn't opened in a browser here (no browser on this machine). It was checked by reading
  its text, and the chart's download buttons weren't clicked.
- None of the proposed tests was written. The worklist is for the developers.
