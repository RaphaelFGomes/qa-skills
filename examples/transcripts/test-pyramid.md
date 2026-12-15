# Transcript: test-pyramid

What running the skill looks like inside the Demo Library project (`examples/demo-app/` is the
project root, so paths below are relative to it). The skill reads and classifies test code and runs
no suite. It found seven suites for REQ-001: unit tests, two API suites and four E2E suites, the
same behaviour written once per framework. It counted each scenario once and wrote
[docs/qa/reports/test-pyramid-2026-12-15.html](../demo-app/docs/qa/reports/test-pyramid-2026-12-15.html),
with its inventory kept next to it as
[docs/qa/reports/test-pyramid-2026-12-15.json](../demo-app/docs/qa/reports/test-pyramid-2026-12-15.json).
The case counts it read from the code match what the CI jobs of the examples workflow report (run
[49528028144](https://github.com/RaphaelFGomes/qa-skills/actions/runs/49528028144) and the newer
api-cypress job): 35 unit, 34 Playwright API, 35 Cypress API, 27 Playwright E2E (25 tests and 2
sign-in set-up steps), 19 Cypress E2E, 18 Selenium Java tests in 21 runs, 18 Selenium Python.

## Prompt

```
/qa:test-pyramid
```

## Step 0: settings and scope

- The skill read `SKILL.md`, then `references/classification-rules.md` (Step 1) and
  `references/inventory-schema.md` (Step 5). `references/manual-fallback.md` wasn't needed:
  Python 3.13 and the bundled script were there.
- No `.qa-skills.yml` at the project root when the run started, and the message names nothing, so
  values come from the repo and from one question. (Another example run wrote a `.qa-skills.yml`
  at the project root while this one was in progress. It has no `paths.reports` and no `pyramid`
  keys, and its `project.name` is the name used here, so it changes nothing in this report. It
  wasn't touched.)
- Scope: `repo` (no argument): every feature, plus the whole-suite picture.
- Report: the default folder `docs/qa/reports/`, dated with the session's date, 2026-12-15.
  Project name from `README.md`: Demo Library.

## Step 1: stack, layer rule and the question

The skill globbed for manifests and runner configs (`package.json`, `playwright.config.ts`,
`cypress.config.ts`, `cypress.api.config.ts`, `selenium-java/pom.xml`,
`selenium-python/pyproject.toml`, `conftest.py`), read the examples workflow to see what CI runs,
read every spec and its data file, and read `src/` to learn how code maps to features. Discovery
left two decisions it could not make from the code, so it showed what it found and asked:

```
Stack found in the repo (nothing assumed):

| Runner and config | Test files | Cases | CI job |
|---|---|---|---|
| Node's built-in test runner: npm run test:unit (node --test "test/unit/**/*.test.js") | test/unit/loans.test.js, catalog.test.js, app.test.js | 15 + 6 + 14 = 35 | app |
| Playwright, project api (playwright.config.ts, testDir test/api) | test/api/loans/01-borrow to 07-loan-access.spec.ts | 34 | api-playwright |
| Playwright, projects setup and chromium (testDir test/e2e) | test/e2e/loans/01-borrow to 05-my-loans.spec.ts, test/e2e/accessibility/01-keyboard and 02-wcag-scan.spec.ts | 25, plus 2 sign-in steps in auth.setup.ts | e2e-playwright |
| Cypress, cypress.api.config.ts (cypress/api/**/*.cy.ts) | cypress/api/loans/01-borrow to 07-loan-access.cy.ts | 35 | api-cypress |
| Cypress, cypress.config.ts (cypress/e2e/**/*.cy.ts) | cypress/e2e/loans/01-borrow to 05-my-loans.cy.ts, cypress/e2e/accessibility/01-keyboard.cy.ts | 19 | e2e-cypress |
| Selenium with JUnit 6 (selenium-java/pom.xml, mvn test -Dgroups=e2e) | selenium-java/src/test/java/com/example/library/e2e/loans/*Test.java and accessibility/KeyboardTest.java | 18 tests, 21 runs | e2e-selenium-java |
| Selenium with pytest (selenium-python/pyproject.toml, testpaths tests/e2e) | selenium-python/tests/e2e/loans/test_*.py | 18 | e2e-selenium-python |
| Locust and k6 | tests/load/locustfile.py, tests/load/k6/api-load.ts | load scripts | perf-locust, perf-k6 |

Not tests (left out): test/unit/helpers.js (the in-process harness), test/e2e/auth.setup.ts (signs in once per role), every support folder (page objects, API clients, custom commands), the data and fixtures folders, selenium-python's conftest.py, and the load scripts, which measure response times.
Skip and focus markers: none in any suite. Playwright also sets forbidOnly in CI.
Data-driven tests: one case per data row. Every data file was read.

Layer rule, written down before classifying anything:
- Unit [UNIT]: Node test runner files in test/unit that import functions from one module of src/ (src/loans.js, src/catalog.js) and call them directly: no app, no HTTP, no browser.
- API [API]: tests that call the API without a browser: test/api over HTTP against the running app, and test/unit/app.test.js, which calls the whole app's request handler in-process through helpers.js (routes, store and sessions wired together, no port opened).
- E2E [E2E]: specs that drive the running app's pages in a browser: test/e2e, cypress/e2e, selenium-java and selenium-python.
Confidence: medium. test/unit holds two layers under one runner: app.test.js counts as API/integration by what it wires, although the README and the test:unit script call it a unit test. Every other call is clear.

Counting unit: test cases, for all three layers.

Two things the code doesn't settle:

1. Features. The REQ-001 mindmap names six areas (Borrow, Availability, Renew, Return and fines, Fines block, My loans), and the loan specs follow them (01-borrow to 07-loan-access). Outside REQ-001, src/catalog.js is catalog search and src/auth.js is accounts. src/loans.js holds the rules of all six areas, so its unit tests would be split rule by rule. Left over: the accessibility specs (keyboard, WCAG scan) check pages that serve every feature, two in-process tests check HTTP plumbing (404/405, 415), and one checks catalog administration by librarians.

2. Parallel suites. The same REQ-001 scenarios are written four times at E2E and twice at API. Of the 25 Playwright E2E scenarios, Cypress repeats 19, Selenium Java 18 and Selenium Python 17 (plus one of its own), and cypress/api repeats all 34 API scenarios. Adding them up would measure how many frameworks there are, not the shape. I'll count each scenario once, from the fullest suites (the Playwright ones), and record the others as mirrors.
```

```
Features
Which features should the report group the tests by?

1. REQ-001 areas, Catalog search and Accounts (Recommended): the six mindmap areas, verbatim, plus Catalog search (src/catalog.js) and Accounts (src/auth.js). The accessibility specs and the catalog-administration test stay unattributed; the date and HTTP helpers go to a shared bucket.
2. Test folders: Loans and Accessibility, as the spec folders name them.
3. Source modules: one feature per file in src/ (loans, catalog, auth, store, views).

Parallel suites
Why is the same REQ-001 behaviour covered by suites in several frameworks?

1. Deliberate, one per framework: count each scenario once and say the copies are kept on purpose.
2. A migration in progress: count once and plan the removal of the suites being replaced.
3. Not deliberate: count once and recommend one suite per layer.
```

Answers used:

- Features: `REQ-001 areas, Catalog search and Accounts`, in the user's words: "the REQ-001 areas
  (Borrow, Availability, Renew, Return and fines, Fines block, My loans) plus catalog search and
  accounts, as the code and tests name them".
- Parallel suites (typed as "Other"): "The Demo Library is a showcase project: it deliberately keeps
  the same REQ-001 behaviour covered by parallel suites in several frameworks (Playwright, Cypress,
  Selenium Java, Selenium Python), one per framework, to demonstrate each." The skill read it as
  option 1: the mirrors are counted once and the report says they are deliberate.

## Step 2: enumerate and classify

File by file, with the written rule. Every count comes from a `test(`, `it(`, `@Test`,
`@ParameterizedTest` or `def test_` the skill read, and data-driven tests count one case per row
of their data file.

| Suite | Layer | Cases written | Counted | Why |
|---|---|---|---|---|
| `test/unit/loans.test.js` | unit | 15 | 15 | Pure functions of `src/loans.js`, called directly |
| `test/unit/catalog.test.js` | unit | 6 | 6 | Pure functions of `src/catalog.js` |
| `test/unit/app.test.js` | API, medium confidence | 14 | 14 | `createApp` with the real store and sessions, called in-process |
| `test/api/loans/` (Playwright) | API | 34 | 34 | The fullest API suite |
| `cypress/api/loans/` | API | 35 | 0 | The same 34 scenarios: the one-copy rule is split into two cases |
| `test/e2e/` (Playwright) | E2E | 25 | 25 | The fullest E2E suite: the only one with the WCAG scan |
| `cypress/e2e/` | E2E | 19 | 0 | All 19 are Playwright scenarios |
| `selenium-java/` | E2E | 21 runs | 0 | 18 Playwright scenarios: the keyboard journey is split into 4 tests |
| `selenium-python/` | E2E | 18 | 1 | 17 are Playwright scenarios. `test_4_disables_borrow_when_no_copy_is_on_the_shelf` exists in no other suite, so it is counted |
| Total | | 187 | 95 | |

Skipped: 0. Focus markers: 0. No file was left as `unknown`.

## Step 3: group by feature

One rollup map, applied to both sides:

- `src/loans.js` holds the rules of all six REQ-001 areas, so `test/unit/loans.test.js` is split
  test by test: 7 to Borrow, 3 to Renew, 2 to Return and fines, 1 to Fines block ("unpaid fines of
  5.00 or more block borrowing"), 1 to My loans ("a loan is not overdue on its due date") and 1 to
  a shared bucket ("days are counted in whole days, either way"). `test/unit/app.test.js` is split
  the same way.
- `test/e2e/loans/04-return-and-fines.spec.ts` has one Return and fines test and one Fines block
  test (a blocked member pays and borrows again), as the mindmap groups them.
- My loans also takes `test/api/loans/07-loan-access.spec.ts` (another member's loan answers 404)
  and "My loans asks visitors to sign in first".
- Shared helpers (`kind: shared`): the date arithmetic of `src/loans.js` and the HTTP plumbing of
  `src/app.js` ("a body that is not JSON is a 415", "unknown endpoints and methods").
- Unattributed, reported and not dropped: the two accessibility specs (10 cases), which check pages
  that serve every feature, and "only librarians add books, and invalid fields are listed", catalog
  administration, which no feature in the map covers.

## Step 4: structural risks

All candidates, for a human to confirm:

- **Rules checked only in E2E** (2, Borrow), found by reading the rule-like code of `src/views.js`
  and grepping every suite for a lower-layer test:
  - "The Borrow button is disabled while no copy of the book is on the shelf": only
    `selenium-python/tests/e2e/loans/test_borrowing.py > test_4_disables_borrow_when_no_copy_is_on_the_shelf`.
  - "Staff accounts get no Borrow button on the catalog or on a book's page": only
    `test/e2e/loans/01-borrow.spec.ts > 4 - shows a librarian no Borrow button ...` (tagged
    `@costly`) and its Cypress copy. That staff can't borrow is checked at unit and API level.
- **Cross-layer redundancy** (4), by matching the distinctive phrase of the titles inside each
  feature: the loan limit and a second copy of the same book (Borrow), a second renewal and an
  overdue renewal (Renew). Each is checked at unit, API and E2E, and three of them twice at the API
  layer (in-process and over HTTP). `public/app.js` shows whatever message the API returns, so one
  E2E refusal row per spec proves the page shows the messages that `test/api` checks word for word.
  Keep: the API test.
- Considered and not listed: the E2E happy paths (borrow, renew, return, pay fines, the
  availability text, the order of My loans, the Overdue mark) also match API titles, but they check
  what the page shows. They are the thin top a pyramid wants.
- **Permutation specs**: none. The largest data-driven E2E loop runs 3 rows.
- **Skipped and focused tests**: none.
- **Mirrors** (4): `cypress/e2e`, `selenium-java` and `selenium-python` repeat `test/e2e`, and
  `cypress/api` repeats `test/api`. Each is recorded under `findings.mirrored` as deliberate.
- **Attribution gaps**: 11 unattributed cases. Catalog search and Accounts get their API layer only
  from the in-process file, so the script rates their split at medium confidence.

## Step 5: the inventory and the shapes

The inventory went to the system temp folder as `<tmpdir>/test-pyramid-2026-12-15.json` (the kept
copy is [docs/qa/reports/test-pyramid-2026-12-15.json](../demo-app/docs/qa/reports/test-pyramid-2026-12-15.json)).
Its first check ran with a placeholder summary. The four summary sentences were then written from
the script's numbers, a few wordings were checked against the code and corrected, and the check
ran again. Before the preview, a script checked that every path in the inventory exists (39 paths)
and every quoted test title appears in its file. The 6 titles built from data rows were generated
from their data files.

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_pyramid.py" "<tmpdir>/test-pyramid-2026-12-15.json" --check
warning: 11 of 95 test cases are unattributed; the per-feature slice is not clean
```

Exit code 0. Every shape, percentage and the headline below come from this output:

<details>
<summary>The script's JSON summary</summary>

```json
{
  "ok": true,
  "project": "Demo Library",
  "date": "2026-12-15",
  "scope": "repo",
  "counting_unit": "case",
  "verdict": {
    "light": "red",
    "label": "Needs rebalancing",
    "headline": "2 of 8 features need rebalancing: Availability and My loans are inverted. 5 more need attention: Borrow, Renew, Fines block and 2 others are diamond-shaped.",
    "changes": []
  },
  "portfolio": {
    "counts": {
      "unit": 21,
      "api": 48,
      "e2e": 26
    },
    "percent": {
      "unit": 22,
      "api": 51,
      "e2e": 27
    },
    "total": 95,
    "skipped": 0,
    "unknown": 0,
    "shape": "inverted"
  },
  "features": [
    {
      "name": "Availability",
      "kind": "feature",
      "shape": "inverted",
      "light": "red",
      "counts": {
        "unit": 0,
        "api": 3,
        "e2e": 2
      },
      "percent": {
        "unit": 0,
        "api": 60,
        "e2e": 40
      },
      "skipped": 0,
      "unknown": 0,
      "confidence": "high",
      "gloss": "More E2E tests (2) than unit tests (0): the pyramid is upside down, so feedback is slow, failures are vague and the suite is costly to keep green.",
      "flags": []
    },
    {
      "name": "My loans",
      "kind": "feature",
      "shape": "inverted",
      "light": "red",
      "counts": {
        "unit": 1,
        "api": 5,
        "e2e": 2
      },
      "percent": {
        "unit": 13,
        "api": 62,
        "e2e": 25
      },
      "skipped": 0,
      "unknown": 0,
      "confidence": "high",
      "gloss": "More E2E tests (2) than unit tests (1): the pyramid is upside down, so feedback is slow, failures are vague and the suite is costly to keep green.",
      "flags": []
    },
    {
      "name": "Borrow",
      "kind": "feature",
      "shape": "diamond",
      "light": "amber",
      "counts": {
        "unit": 7,
        "api": 11,
        "e2e": 7
      },
      "percent": {
        "unit": 28,
        "api": 44,
        "e2e": 28
      },
      "skipped": 0,
      "unknown": 0,
      "confidence": "high",
      "gloss": "More API/integration tests (11) than unit tests (7): most checks need wiring or a running service. Fine for a thin pass-through service, costly where the feature has real logic.",
      "flags": [
        "2 rules checked only in E2E (candidate)",
        "2 scenarios checked at several layers (candidate)"
      ]
    },
    {
      "name": "Renew",
      "kind": "feature",
      "shape": "diamond",
      "light": "amber",
      "counts": {
        "unit": 3,
        "api": 6,
        "e2e": 3
      },
      "percent": {
        "unit": 25,
        "api": 50,
        "e2e": 25
      },
      "skipped": 0,
      "unknown": 0,
      "confidence": "high",
      "gloss": "More API/integration tests (6) than unit tests (3): most checks need wiring or a running service. Fine for a thin pass-through service, costly where the feature has real logic.",
      "flags": [
        "2 scenarios checked at several layers (candidate)"
      ]
    },
    {
      "name": "Fines block",
      "kind": "feature",
      "shape": "diamond",
      "light": "amber",
      "counts": {
        "unit": 1,
        "api": 8,
        "e2e": 1
      },
      "percent": {
        "unit": 10,
        "api": 80,
        "e2e": 10
      },
      "skipped": 0,
      "unknown": 0,
      "confidence": "high",
      "gloss": "More API/integration tests (8) than unit tests (1): most checks need wiring or a running service. Fine for a thin pass-through service, costly where the feature has real logic.",
      "flags": []
    },
    {
      "name": "Return and fines",
      "kind": "feature",
      "shape": "diamond",
      "light": "amber",
      "counts": {
        "unit": 2,
        "api": 8,
        "e2e": 1
      },
      "percent": {
        "unit": 18,
        "api": 73,
        "e2e": 9
      },
      "skipped": 0,
      "unknown": 0,
      "confidence": "high",
      "gloss": "More API/integration tests (8) than unit tests (2): most checks need wiring or a running service. Fine for a thin pass-through service, costly where the feature has real logic.",
      "flags": []
    },
    {
      "name": "Accounts",
      "kind": "feature",
      "shape": "diamond",
      "light": "amber",
      "counts": {
        "unit": 0,
        "api": 1,
        "e2e": 0
      },
      "percent": {
        "unit": 0,
        "api": 100,
        "e2e": 0
      },
      "skipped": 0,
      "unknown": 0,
      "confidence": "medium",
      "gloss": "More API/integration tests (1) than unit tests (0): most checks need wiring or a running service. Fine for a thin pass-through service, costly where the feature has real logic.",
      "flags": [
        "medium confidence in the layer split"
      ]
    },
    {
      "name": "Catalog search",
      "kind": "feature",
      "shape": "healthy",
      "light": "green",
      "counts": {
        "unit": 6,
        "api": 3,
        "e2e": 0
      },
      "percent": {
        "unit": 67,
        "api": 33,
        "e2e": 0
      },
      "skipped": 0,
      "unknown": 0,
      "confidence": "medium",
      "gloss": "Wide base of fast unit tests (6), 3 API/integration and 0 E2E on top: fast, cheap and precise feedback.",
      "flags": [
        "medium confidence in the layer split"
      ]
    },
    {
      "name": "Shared helpers",
      "kind": "shared",
      "shape": "diamond",
      "light": "amber",
      "counts": {
        "unit": 1,
        "api": 2,
        "e2e": 0
      },
      "percent": {
        "unit": 33,
        "api": 67,
        "e2e": 0
      },
      "skipped": 0,
      "unknown": 0,
      "confidence": "medium",
      "gloss": "More API/integration tests (2) than unit tests (1): most checks need wiring or a running service. Fine for a thin pass-through service, costly where the feature has real logic.",
      "flags": [
        "medium confidence in the layer split"
      ]
    }
  ],
  "unattributed": 11,
  "focused_files": 0,
  "show_skipped_column": false,
  "warnings": [
    "11 of 95 test cases are unattributed; the per-feature slice is not clean"
  ],
  "written": []
}
```

</details>

## Step 6: preview

````
## Test pyramid — Demo Library, whole repo (8 features + 1 shared bucket, counted by case, active tests only; 0 skipped, not counted)

**Needs rebalancing**: 2 of 8 features need rebalancing: Availability and My loans are inverted. 5 more need attention: Borrow, Renew, Fines block and 2 others are diamond-shaped.

- About half of the 95 counted tests go through the API, a quarter through a browser and a fifth are fast unit tests: every loan rule is checked, but most checks need the whole app wired up, so feedback is slower and less precise than it could be.
- Availability and My loans have no or one unit test: the count of copies on the shelf and the order of My loans are checked only through the API and the browser, so a fault there shows up late and points nowhere precise.
- Accounts has a single test (a wrong password is refused): sign-in and sessions are exercised only because every suite signs in before it starts, so a fault there would stop whole suites at once without saying why.
- The same browser scenarios are written in four frameworks and the API scenarios in two, and each is counted once here. That is deliberate in this showcase; in a product team every copy would be more upkeep, not more coverage.

Whole suite: 21 / 48 / 26 (22% / 51% / 27%, reference 70 / 20 / 10): Inverted.

| Feature | Shape | Unit / API / E2E | What it means |
|---|---|---|---|
| Availability | Inverted | 0 / 3 / 2 | More E2E tests (2) than unit tests (0): the pyramid is upside down, so feedback is slow, failures are vague and the suite is costly to keep green. |
| My loans | Inverted | 1 / 5 / 2 | More E2E tests (2) than unit tests (1): the pyramid is upside down, so feedback is slow, failures are vague and the suite is costly to keep green. <!-- REVIEW: holds the loan-access spec and the sign-in redirect --> |
| Borrow | Diamond | 7 / 11 / 7 | More API/integration tests (11) than unit tests (7): most checks need wiring or a running service. Fine for a thin pass-through service, costly where the feature has real logic. Flags: 2 rules checked only in E2E (candidate); 2 scenarios checked at several layers (candidate). <!-- REVIEW: 1 of its E2E cases is from selenium-python --> |
| Renew | Diamond | 3 / 6 / 3 | More API/integration tests (6) than unit tests (3): most checks need wiring or a running service. Fine for a thin pass-through service, costly where the feature has real logic. Flag: 2 scenarios checked at several layers (candidate). |
| Fines block | Diamond | 1 / 8 / 1 | More API/integration tests (8) than unit tests (1): most checks need wiring or a running service. Fine for a thin pass-through service, costly where the feature has real logic. <!-- REVIEW: its E2E test is test 2 of the return-and-fines spec --> |
| Return and fines | Diamond | 2 / 8 / 1 | More API/integration tests (8) than unit tests (2): most checks need wiring or a running service. Fine for a thin pass-through service, costly where the feature has real logic. |
| Accounts | Diamond | 0 / 1 / 0 | More API/integration tests (1) than unit tests (0): most checks need wiring or a running service. Fine for a thin pass-through service, costly where the feature has real logic. Flag: medium confidence in the layer split. |
| Catalog search | Healthy | 6 / 3 / 0 | Wide base of fast unit tests (6), 3 API/integration and 0 E2E on top: fast, cheap and precise feedback. Flag: medium confidence in the layer split. |
| Shared helpers (shared) | Diamond | 1 / 2 / 0 | More API/integration tests (2) than unit tests (1): most checks need wiring or a running service. Fine for a thin pass-through service, costly where the feature has real logic. Shared code: scored, doesn't set the verdict. Flag: medium confidence in the layer split. <!-- REVIEW: what goes in the shared bucket --> |
| Not attributed | — | 0 / 1 / 10 | 11 cases: the two accessibility specs and one catalog-administration test. <!-- REVIEW --> |

Pyramids (worst first), one text pyramid per feature:
  Availability   Inverted (U:API:E2E = 0:3:2, reference 70:20:10)
    E2E  ##            2   <- wider than the base
    API  ###           3
    Unit .             0   <- no base

  My loans   Inverted (U:API:E2E = 1:5:2, reference 70:20:10)
    E2E  ##            2   <- wider than the base
    API  #####         5
    Unit #             1   <- base too thin

  Borrow   Diamond (U:API:E2E = 7:11:7, reference 70:20:10)
    E2E  #######       7
    API  ###########  11   <- the widest layer
    Unit #######       7   <- base thinner than the middle

  Renew   Diamond (U:API:E2E = 3:6:3, reference 70:20:10)
    E2E  ###           3
    API  ######        6   <- the widest layer
    Unit ###           3

  Fines block   Diamond (U:API:E2E = 1:8:1, reference 70:20:10)
    E2E  #             1
    API  ########      8   <- the widest layer
    Unit #             1   <- base too thin

  Return and fines   Diamond (U:API:E2E = 2:8:1, reference 70:20:10)
    E2E  #             1
    API  ########      8   <- the widest layer
    Unit ##            2   <- base too thin

  Accounts   Diamond (U:API:E2E = 0:1:0, reference 70:20:10)
    E2E  .             0
    API  #             1   <- the only test
    Unit .             0   <- no base

  Catalog search   Healthy (U:API:E2E = 6:3:0, reference 70:20:10)
    E2E  .             0
    API  ###           3
    Unit ######        6   <- widest, as it should be

  Shared helpers (shared)   Diamond (U:API:E2E = 1:2:0, reference 70:20:10)
    E2E  .             0
    API  ##            2   <- the widest layer
    Unit #             1

Where the suite is mis-shaped:
- Inverted: Availability and My loans. The count of copies on the shelf (available() in src/store.js) and the order of My loans (byDueDate in src/app.js) have no unit test: they are checked only through the API and the pages.
- Diamond: Borrow, Renew, Fines block, Return and fines, Accounts. The loan rules are pure functions in src/loans.js, so some API tests do work a unit test could do faster: the fine boundaries, the renewal date, the fines block on renewing. The sign-in code (src/auth.js) has no unit test and one API test.
- Rules checked only in E2E (candidates), both in Borrow: "The Borrow button is disabled while no copy of the book is on the shelf" (src/views.js), checked only by selenium-python test_4_disables_borrow_when_no_copy_is_on_the_shelf; "Staff accounts get no Borrow button on the catalog or on a book's page" (src/views.js), checked only by test 4 of test/e2e/loans/01-borrow.spec.ts (@costly) and its Cypress copy.
- The same scenario at several layers (candidates, keep the API test): the loan limit and a second copy of the same book (Borrow), a second renewal and an overdue renewal (Renew). Each is checked at unit, API and E2E, three of them twice at the API layer. public/app.js shows whatever message the API returns, so one E2E refusal row per spec proves the page shows them.
- Not flagged: the E2E happy paths match API titles too, but they check what the page shows.
- Permutation specs: none. Skipped and focused tests: none.
- Mirrors, counted once and deliberate (your answer): cypress/e2e (19 scenarios), selenium-java (18 scenarios in 21 runs), selenium-python (17, plus one of its own counted under Borrow), cypress/api (34 scenarios in 35 cases).

Recommended rebalancing (effort is a rough guess: S = hours):
| # | Feature | Move | Why | Effort |
|---|---|---|---|---|
| 1 | Availability | Unit-test the copy count of src/store.js: available() after addLoan and returnLoan, for a book with one copy and one with three, never below 0, by calling createStore() directly as test/unit/helpers.js already does, without the app or HTTP. | The first risk the REQ-001 mindmap lists (the catalog promising copies that are not on the shelf) gets a check that runs in milliseconds and names the cause, instead of only API and browser tests. | S |
| 2 | My loans | Move byDueDate out of createApp in src/app.js (it orders both GET /api/loans and the My loans page) into src/loans.js, and unit-test the order, ties included, next to the overdue test in test/unit/loans.test.js. | The order the page and the API share gets a fast check of its own; the 2 E2E tests then only need to show that the page renders the list. | S |
| 3 | Borrow | Unit-test the Borrow control of src/views.js: bookPage() and catalogPage() are pure functions, so a test can render them for the librarian (no Borrow button) and with no copy on the shelf (Borrow disabled) and check the HTML. | Two rules of the page are checked only in a browser, one of them only by the Selenium Python suite: a regression would surface late, in one suite of four. | S |
| 4 | Accounts | Unit-test src/auth.js (requestToken reads the bearer token before the sid cookie, parseCookies, verifyPassword, Sessions), and add in-process tests of a successful sign-in and of sign-out next to 'wrong credentials are refused without saying which part was wrong' in test/unit/app.test.js. | Every suite signs in before it starts, so a broken session or cookie would stop whole suites at once, with no test pointing at the cause. | S |
| 5 | Renew | Unit-test renewLoan in src/store.js: the new due date is 14 days after the current due date, not after today, including the mindmap's [UNIT] case of a due date of 2026-12-25 renewed to 2027-01-08. | The off-by-one risk the REQ-001 mindmap lists (a renewal counted from today) is checked today only over HTTP and through the page. | S |
| 6 | Fines block | Add unit tests of checkRenew in src/loans.js for the fines block (5.00 refuses a renewal, 4.50 does not): today only the API tests check it (test/api/loans/05-fines-block.spec.ts), while borrowing has both. | The block on renewing gets the same fast, precise check as the block on borrowing. | S |
| 7 | Return and fines | Add the [UNIT] case the REQ-001 mindmap plans for days late across month and year ends and in a leap year to test/unit/loans.test.js, and move the fine boundaries that test/api/loans/04-return-and-fines.spec.ts runs over HTTP (19, 20 and 21 days late) down to fineFor, keeping one API test of the cap. | fineFor is a pure function: its edge cases run in milliseconds at unit level, and the API layer keeps the checks only it can make (the amount owed and the response). | S |
| 8 | Borrow | Cut the refusal loop of test/e2e/loans/01-borrow.spec.ts (test 3, rows in test/e2e/data/loans/01-borrow.json) from 3 rows to 1, keeping the last copy taken after the page loaded: public/app.js shows whatever message the API returns, and test/api/loans/01-borrow.spec.ts checks each message word for word. | 2 fewer browser tests to run and keep green in each E2E suite, with every refusal rule still checked at unit and API level. | S |
| 9 | Renew | Cut the refusal loop of test/e2e/loans/03-renew.spec.ts (test 2, rows in test/e2e/data/loans/03-renew.json) from 2 rows to 1: test/api/loans/03-renew.spec.ts checks both messages word for word. | 1 fewer browser test in each E2E suite, with both renewal refusals still checked at unit and API level. | S |

Needs your review:
1. test/unit/app.test.js (14 cases) counts as API/integration: it wires the whole app in-process, though the README and test:unit call it a unit test.
2. My loans holds test/api/loans/07-loan-access.spec.ts (the mindmap lists it under Non-functional) and "My loans asks visitors to sign in first" (it could go to Accounts).
3. "a loan is not overdue on its due date" goes to My loans (the Overdue mark), although Renew and the fines use the same function.
4. "a late return adds a fine; 5.00 or more blocks borrowing until paid" goes to Fines block, not Return and fines.
5. Unattributed: the accessibility specs (10 cases) and "only librarians add books, and invalid fields are listed" (1).
6. Shared helpers holds "days are counted in whole days, either way", "a body that is not JSON is a 415" and "unknown endpoints and methods".
7. selenium-python's test_4 is counted as the one scenario no other suite has; the other mirror cases are not counted.
8. The two rules checked only in E2E and the four redundancy candidates come from matching titles and reading src/views.js and public/app.js: confirm before acting.
9. All nine efforts (S) are rough guesses.

Layer rule used (confidence medium): Unit, Node test runner files in test/unit that call the functions of one src/ module directly. API, test/api over HTTP and test/unit/app.test.js in-process, no browser. E2E, the browser specs of test/e2e and their copies in cypress/e2e, selenium-java and selenium-python.

Blind spots: 11 of 95 cases are unattributed, and the script warns that the per-feature slice is not clean; 10 of them are cross-cutting accessibility checks, by design. Catalog search and Accounts get their API layer only from the in-process file (medium confidence). Shared helpers is scored but doesn't set the verdict. Four mirrored suites are counted once. The load scripts in tests/load are not counted. No feature is marked critical: nothing in the repo or your answers says which.
````

```
Write the report?

1. Looks good: write docs/qa/reports/test-pyramid-2026-12-15.html
2. Edit something: re-scope, change the layer rule, accept or reject a finding, reclassify a file, or move a test to another feature
```

Answer used: `Looks good`.

## Step 7: write the report

`docs/qa/reports/test-pyramid-2026-12-15.html` didn't exist, so there was no overwrite question.

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_pyramid.py" "<tmpdir>/test-pyramid-2026-12-15.json" --out "docs/qa/reports/test-pyramid-2026-12-15.html"
warning: 11 of 95 test cases are unattributed; the per-feature slice is not clean
```

Exit code 0. The end of its JSON:

```json
  "unattributed": 11,
  "focused_files": 0,
  "show_skipped_column": false,
  "warnings": [
    "11 of 95 test cases are unattributed; the per-feature slice is not clean"
  ],
  "written": [
    "docs/qa/reports/test-pyramid-2026-12-15.html"
  ]
```

Checks on the written file: no local path, no REVIEW marker, no password or token, and no URL but
the SVG namespace, so it makes no network call. The embedded script passes `node --check`, and it
ran to the end, both drawings included, against a minimal fake DOM (a scratch harness in the temp
folder). Proofreading that rendered text found one awkward line, the cypress/api mirror, with two
parentheses in a row. The skill reworded it in the inventory and ran the script again: it never
edits the generated file by hand.

```
Keep the inventory next to the report as docs/qa/reports/test-pyramid-2026-12-15.json, so a later run can compare against it?

1. Keep it (Recommended)
2. Don't keep it
```

Answer used: `Keep it`. The inventory was copied as is; it passes `--check` from its new place.

The skill reported:

```
Wrote docs/qa/reports/test-pyramid-2026-12-15.html: one self-contained file, with Download PNG and Download SVG on each drawing. The inventory is kept next to it as docs/qa/reports/test-pyramid-2026-12-15.json.

Needs rebalancing: 2 of 8 features need rebalancing: Availability and My loans are inverted. 5 more need attention: Borrow, Renew, Fines block and 2 others are diamond-shaped.

Counted by test case, active tests only, each scenario once: 95 cases (21 unit, 48 API, 26 E2E) out of 187 written across the seven suites. Nothing is skipped and there is no focus marker.

- Availability: Inverted, 0 / 3 / 2. The copy count in src/store.js has no unit test.
- My loans: Inverted, 1 / 5 / 2. The order of the list (byDueDate in src/app.js) has no unit test.
- Borrow: Diamond, 7 / 11 / 7. Two page rules are checked only in E2E, and two refusals at three layers (candidates).
- Renew: Diamond, 3 / 6 / 3. Two refusals are checked at three layers (candidates), and the renewal date has no unit test.
- Fines block: Diamond, 1 / 8 / 1. The block on renewing is checked only by API tests.
- Return and fines: Diamond, 2 / 8 / 1. The fine boundaries run over HTTP, though fineFor is a pure function.
- Accounts: Diamond, 0 / 1 / 0. One test, and none for src/auth.js.
Catalog search is healthy (6 / 3 / 0).

Top three moves (all S):
1. Availability: unit-test the copy count of src/store.js (available() after addLoan and returnLoan), through createStore().
2. My loans: move byDueDate from src/app.js into src/loans.js and unit-test the order.
3. Borrow: unit-test the Borrow control of src/views.js (no button for the librarian, disabled with no copy on the shelf).

Warning from the script: 11 of 95 test cases are unattributed; the per-feature slice is not clean. 10 of them are the accessibility checks (keyboard and WCAG scan), which serve every feature; 1 is catalog administration.

The Cypress and Selenium suites are recorded as mirrors, counted once and deliberate here.

Next:
- /qa:coverage-report for depth on the files behind the red and amber features (src/store.js, src/app.js, src/auth.js, src/views.js);
- /qa:risk-prioritization to rank the mis-shaped features by business risk;
- /qa:e2e-playwright to trim the refusal rows of moves 8 and 9 and keep one E2E refusal per spec.
No feature lacks an API layer and none is untested, so neither an API skill nor test-strategy-mindmap is needed for this plan.
```

The feature map was the one value the skill had to ask for, so it offered to save it:

```
Save the feature map, the layer rule and the folders that aren't tests to .qa-skills.yml, so the next run doesn't ask?

pyramid:
  counting_unit: case
  layers:
    unit: "Node test runner files in test/unit that call the functions of one src/ module directly"
    api: "test/api over HTTP, and test/unit/app.test.js in-process"
    e2e: "test/e2e; cypress/e2e, selenium-java and selenium-python mirror it"
  features:
    - name: Borrow
    - name: Availability
    - name: Renew
    - name: Return and fines
    - name: Fines block
    - name: My loans
    - name: Catalog search
    - name: Accounts
    - name: Shared helpers
      kind: shared
  exclude: ["test/e2e/auth.setup.ts", "test/unit/helpers.js", "**/support/**", "test/*/data/**", "cypress/fixtures/**", "tests/load/**"]

(test/unit/loans.test.js and test/unit/app.test.js are split test by test, which globs can't express: the next run redoes that split.)

1. Save to .qa-skills.yml
2. Not now
```

Answer used: `Not now`. Nothing was written to `.qa-skills.yml`.

## Files written

- `docs/qa/reports/test-pyramid-2026-12-15.html`: the report.
- `docs/qa/reports/test-pyramid-2026-12-15.json`: the inventory, kept for a later comparison.
- `examples/transcripts/test-pyramid.md`: this transcript.

The scratch files (the temp inventory, the check output and the fake-DOM harness) stayed in the
system temp folder.

## Not done

- No suite was run: the skill reads test code. The case counts match the ones the CI jobs report.
- The HTML wasn't opened in a browser (no browser on this machine). It was checked by reading its
  text, a syntax check of its script, and a run of that script against a minimal fake DOM. Nobody
  looked at the drawings, and the Download PNG and Download SVG buttons weren't clicked.
- No feature is marked `critical`: no setting or answer said which one is.
- None of the nine rebalancing moves was made. They are proposals for the team.
