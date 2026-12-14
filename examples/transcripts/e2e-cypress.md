# Transcript: e2e-cypress

What running the skill on the REQ-001 mindmap looks like inside the Demo Library project
(`examples/demo-app/` is the project root, so paths below are relative to it). The project already
had UI tests in Playwright and Selenium; the team wanted a Cypress suite too, so the skill set up
Cypress next to them, in `cypress/`, and wrote the suite there. GitHub Actions runs it against an app
of its own.

## Prompt

```
/qa:e2e-cypress docs/qa/req-001/req-001-mindmap.txt
```

## Step 0: settings and stack

- No `.qa-skills.yml` in the project, so nothing is pinned.
- Cypress: none. No `cypress.config.*`, no `cypress` in `package.json`, no `*.cy.{ts,js}` outside
  `node_modules`.
- Other UI frameworks: Playwright (`playwright.config.ts`, `@playwright/test` 1.66.0, E2E specs in
  `test/e2e/`, API specs in `test/api/`) and Selenium (`selenium-java/pom.xml`,
  `selenium-python/pyproject.toml`). The skill names the matching skills and continues only if the
  user wants Cypress added next to them.
- Installed version: none, and no lockfile in the project. A greenfield setup takes the version the
  reference pins: Cypress 16.5.1. `typescript` 7.0.2 and `@types/node` 26.6.12 are already in
  `package.json`, at the versions the reference names.
- Language and modules: the Playwright suites are TypeScript, `"type": "module"` in `package.json`.
  The root `tsconfig.json` has `"types": ["node"]` and includes only `test/e2e`, `test/api` and
  `playwright.config.ts`, so Cypress needs a tsconfig of its own: its global types (`cy`, Mocha's
  `describe` and `it`, Chai's `expect`) must stay out of the Playwright type check.
- Scripts: `start`, `test:unit`, `test:coverage`, `test:e2e`, `test:api`. No linter. No CI config in
  the project; `playwright.config.ts` says CI starts the app with `DEMO_TEST_MODE=1` and exports
  `BASE_URL` (and `API_URL` for the API project) before the tests.
- Found for setup and sign-in (`README.md`, `.env.example`, `openapi.json`, `src/app.js`): the
  accounts and roles, `POST /api/auth/login` (a token, and the `sid` cookie the pages read), the
  fixed tokens, `POST /api/members` and `DELETE /api/members/{id}` (librarian), the loan endpoints,
  and the two test hooks behind `DEMO_TEST_MODE=1`. `src/views.js` and `public/app.js` hold the pages,
  their `data-testid` attributes and the API call behind each button.

The skill asked four questions at once:

```
Framework
This project already has UI tests in other frameworks: Playwright (playwright.config.ts, @playwright/test 1.66.0, specs in test/e2e/ and test/api/) and Selenium (selenium-java/, selenium-python/). Their skills are e2e-playwright and e2e-selenium. There is no Cypress yet: no cypress.config.*, no cypress in package.json. What should this run do?

1. Add Cypress next to them, in TypeScript: the default architecture in cypress/, with a tsconfig of its own so Cypress's global types stay out of the Playwright type check
2. Add Cypress next to them, in JavaScript
3. Use e2e-playwright instead: extend the Playwright suite
4. Use e2e-selenium instead
```

Answer used: `Add Cypress next to them, in TypeScript`.

```
Environment
Which environment do the tests run against, and who starts the app? playwright.config.ts says CI starts the app (with DEMO_TEST_MODE=1) and exports BASE_URL and API_URL before the tests; README.md starts it on http://127.0.0.1:3000.

1. The same as the Playwright suite: baseUrl from BASE_URL, the app already running (Recommended)
2. Type something else
```

Answer used (typed):

```
One environment, named CI: UI at http://127.0.0.1:3000 (the app runs inside GitHub Actions on Ubuntu with Node 26, Chrome available). CI exports BASE_URL=http://127.0.0.1:3000 and API_URL=http://127.0.0.1:3000/ and starts the app before the tests (no dev server to start). No other environment exists. The Cypress suite runs in its own CI job against its own app instance.
```

```
Accounts and secrets
From README.md and .env.example: role member (member-1@library.test, member-2@library.test, member-3@library.test) and role librarian (librarian@library.test); passwords in DEMO_MEMBER_PASSWORD and DEMO_LIBRARIAN_PASSWORD; fixed API tokens API_TOKEN_LIBRARIAN and API_TOKEN_MEMBER (acts as member-1). Cypress reads secrets with cy.env(), from cypress.env.json for a local run and from CYPRESS_<NAME> variables in CI. Use these, under the same names, with member as the default role?

1. Yes, as found (Recommended)
2. Type something else
```

Answer used (typed):

```
Roles: member (default; member-1@library.test …) and librarian (librarian@library.test). Credentials come only from environment variables, all set in CI: DEMO_MEMBER_PASSWORD, DEMO_LIBRARIAN_PASSWORD, API_TOKEN_LIBRARIAN, API_TOKEN_MEMBER (acts as member-1). Never write a value anywhere.
```

```
Test data
The mindmap's Test data uses the seeded members and resets everything with POST /api/test/reset before each test. How should a test that borrows, renews, returns or builds up fines get a clean member?

1. A member of its own: the librarian creates one with POST /api/members, the test signs in as it, and the spec deletes it afterwards (Recommended)
2. Use the seeded members and reset before each test
3. Type something else
```

Answer used (typed):

```
The seeded members are shared and tests may run in any order, so a test that borrows, renews, returns or builds up fines needs a member of its own: the librarian creates one with POST /api/members (unique email, password from DEMO_MEMBER_PASSWORD), and the test signs in as that member (POST /api/auth/login sets the sid cookie and returns a bearer token). POST /api/test/loans/{id}/age with { "days": n } makes one loan overdue. POST /api/test/reset wipes ALL data: never call it.
```

## Step 1: conventions profile

There are no Cypress specs, so the profile is the reference's default architecture. It was adapted to
what the repo already has: the Playwright E2E suite's areas, numbering and titles
(`test/e2e/loans/01-borrow.spec.ts` …), its API setup against `BASE_URL`, the root tsconfig's
`skipLibCheck`, and the `data-testid` attributes in `src/views.js`. No code was copied from the
Playwright suite: the Cypress suite has a support layer of its own. No testing guide in the project
(no `CONTRIBUTING*`, `docs/**/test*`, `AGENTS.md` or `CLAUDE.md`). The profile is the first table of
the preview.

## Step 2: scope

- Source: `docs/qa/req-001/req-001-mindmap.txt` (the text format wins over `.mm` and `.html`), with
  49 cases: [E2E] 13 · [API] 31 · [E2E-COSTLY] 1 · [UNIT] 2 · [MANUAL] 2.
- Read for how each behaviour looks on screen: `docs/requirements/REQ-001-borrow-renew-return.md`
  (rules and messages), `src/views.js` (pages, test ids, aria-labels) and `public/app.js` (each button
  calls the API; on success the page reloads with a confirmation, on a refusal the alert shows the
  API's message). The mindmap's open questions change what some tests expect.
- Cypress 16.5.1 was checked against its own source for the APIs the plan relies on: `cy.env()`
  yields the keys asked for and `undefined` for a missing one; `cy.press()` focuses the app's frame
  before sending a key; with TypeScript 7 the spec preprocessor transpiles with Babel; a `cy.request`
  that fails on its status prints the request's headers and body.

The skill asked four more questions at once:

```
[E2E-COSTLY] case
The mindmap has one [E2E-COSTLY] case: "Verify a librarian can't borrow from the catalog or a book's page". Include it?

1. Include it (Recommended): one more cached session (the librarian, signed in through the API) and two page loads. Cypress has no built-in tags, so it runs with every run of its spec
2. Leave it out: list it under "Not automated here"
```

Answer used: `Include it`.

```
Open questions
The mindmap leaves these open, and the expected results depend on them. The app's code does this today:
- several refusals at once: checked in the order openapi.json lists (staff, fines, loan limit, same book, availability);
- no copy on the shelf: Borrow is disabled (src/views.js);
- signed-out visitors see a "Sign in to borrow" link; librarians see no Borrow button;
- librarians can return any loan but not renew one;
- My loans shows "Unpaid fines" and a "Pay fines" button;
- "today" is the server's date in UTC (new Date().toISOString()).
Is that the intended behaviour?

1. Yes: test it as it is (Recommended)
2. Type something else
```

Answer used (typed):

```
Rules are checked in the order openapi.json documents; Borrow is disabled when no copy is on the shelf; visitors see "Sign in to borrow" and librarians see no Borrow button; My loans shows unpaid fines and "Pay fines"; librarians may return any loan but not renew one. "Today" in the app is the CI machine's date, UTC.
```

```
Accessibility dependencies
Two accessibility checks need something the project doesn't have for Cypress (@axe-core/playwright only works with Playwright):
- "pass an automated WCAG 2.2 AA scan" needs an accessibility engine: cypress-axe, with axe-core;
- "reached with Tab and Shift+Tab": cy.press sends one key at a time, with no modifier, so Shift+Tab needs native key events with modifiers: cypress-real-events.
Add them as dev dependencies, pinned to exact versions?

1. Add both
2. No new dependency: keep the built-in checks (cy.press for Tab and Space, have.focus, getByRole), list the scan as not automated here, and flag Shift+Tab
```

Answer used: `No new dependency`.

```
Web Vitals
"Verify the catalog and My loans pages meet the 'good' Core Web Vitals thresholds on a desktop browser" is tagged [E2E], but the mindmap's Strategy (item 4) measures Core Web Vitals in a desktop browser apart from the functional suites. Where should it go?

1. Leave it to perf-ui, apart from this suite (Recommended)
2. Automate it here: read LCP, CLS and INP with a PerformanceObserver in the page
```

Answer used: `Leave it to perf-ui`.

## Step 4: preview

````
## E2E plan — REQ-001 - Borrow, renew and return books   (Cypress 16.5.1, to install)

### Conventions detected
| Aspect | Profile |
|---|---|
| Layout and naming | No Cypress specs yet: the default layout. `cypress/e2e/<area>/<NN>-<feature>.cy.ts`, its fixture `cypress/fixtures/e2e/<area>/<NN>-<feature>.json` (same stem), support in `cypress/support/`. Areas and numbers follow the Playwright suite (`loans/01-borrow` …, `accessibility/01-keyboard`) |
| Titles | default: `<N> - <behaviour>`, numbered per spec to match `scenarios.itN`; describe `<Area> - <Feature>`, as in the Playwright suite |
| Test data | default fixture shape, imported by the spec: `scope`, one seed key per entity (`seedMembers`, `seedLoans`), `scenarios.itN`; an array makes a test data-driven, one `it` per row |
| Setup and cleanup | `before`: delete leftovers of an aborted run, then create the spec's members (the librarian, `POST /api/members`) and their loans (`POST /api/loans`, then `/age`, `/renew`, `/return` as the fixture says). `after`: return their books and delete them. Emails are stable and unique to the spec (`e2e-cy-<spec>-…@library.test`) |
| Auth | default: `cy.session` login through the API (`POST /api/auth/login` sets the `sid` cookie), keyed by email, validated with `GET /api/me`. Members use `DEMO_MEMBER_PASSWORD`, the librarian `DEMO_LIBRARIAN_PASSWORD`; the librarian's API calls use `API_TOKEN_LIBRARIAN` |
| Selectors | `data-testid`, all found in `src/views.js`; a book's card by its `data-book-id`; the per-book buttons by role and accessible name (`Borrow <title>`, `Renew <title>`, `Return <title>`, their aria-labels), because their test id repeats on every card and row |
| Abstractions | default: custom commands, one file per domain (`commands/accounts.ts`, `loans.ts`, `keyboard.ts`), each with its own types; API commands named HTTP verb + entity; no page objects |
| Network | one alias per endpoint, registered in `beforeEach`: `@borrow`, `@renew`, `@return`, `@payFines`; no stubbed responses (no stubbed state in scope) |
| Env and config values | secrets with `cy.env()`, under the project's own names: `cypress.env.json` for a local run, `CYPRESS_<NAME>` in CI. `baseUrl` from `BASE_URL`. No `expose` value: the API shares the pages' origin |
| APIs (16.5.1, new files) | `cy.env()`, `cy.getByRole()`, `cy.press()`, typed `cy.wait('@alias')`, `cy.session` with `cacheAcrossSpecs` |
| BDD layer | none |
| Verification | `npx --no-install tsc --noEmit -p cypress/tsconfig.json`; no linter in the repo; CI runs Chrome (`--browser chrome`) |

### Cases → specs
| # | Case (from scope source) | Spec | Test | New / Extends |
|---|---|---|---|---|
| 1 | Verify a signed-in member can borrow a book from the catalog | `loans/01-borrow.cy.ts` | 1 | New |
| 2 | Verify a signed-in member can borrow a book from its page | `loans/01-borrow.cy.ts` | 2 | New |
| 3 | Verify the catalog shows why a borrow is refused | `loans/01-borrow.cy.ts` | 3, data-driven (2 rows: results 1, 2 and 4); 4 (results 3 and 4) | New |
| 4 | [E2E-COSTLY] Verify a librarian can't borrow from the catalog or a book's page | `loans/01-borrow.cy.ts` | 5 | New |
| 5 | Verify the catalog shows how many copies are on the shelf out of the total | `loans/02-availability.cy.ts` | 1 (result 1), 2 (results 2 and 3) | New |
| 6 | Verify a member can renew a loan from My loans | `loans/03-renew.cy.ts` | 1 | New |
| 7 | Verify My loans shows why a renewal is refused | `loans/03-renew.cy.ts` | 2, data-driven (2 rows) | New |
| 8 | Verify a member can return a book from My loans | `loans/04-return-and-fines.cy.ts` | 1 | New |
| 9 | Verify paying the fines lets a blocked member borrow again at once | `loans/04-return-and-fines.cy.ts` | 2 | New |
| 10 | Verify My loans lists the member's books on loan, earliest due date first | `loans/05-my-loans.cy.ts` | 1 | New |
| 11 | Verify My loans marks an overdue loan with the number of days late | `loans/05-my-loans.cy.ts` | 2 | New |
| 12 | Verify a member can borrow, renew, return and pay fines with the keyboard alone | `accessibility/01-keyboard.cy.ts` | 1, data-driven (3 pages: results 1 and 3, Tab only), 2 (result 2) | New |

### Files
| File | New / Edit | What changes |
|---|---|---|
| `package.json` | Edit | dev dependency `cypress` 16.5.1, exact; scripts `cy:open`, `cy:run` |
| `.gitignore` | Edit | `cypress.env.json`, `cypress/downloads/`, `cypress/screenshots/`, `cypress/videos/`, `cypress/results/` |
| `cypress.config.ts` | New | `defineConfig`: `baseUrl` from `BASE_URL`, spec pattern, support file; in CI the JUnit reporter, one file per spec |
| `cypress.env.example.json` | New | the three secret names, with empty values |
| `cypress/tsconfig.json` | New | the reference's settings, plus `skipLibCheck` (as in the root tsconfig) and `../cypress.config.ts` in `include` (the root tsconfig type-checks `playwright.config.ts` the same way) |
| `cypress/support/e2e.ts` | New | imports the three commands files |
| `cypress/support/api.ts` | New | `apiRequest` (checks the status itself), `secret`, `librarianAuth` |
| `cypress/support/dates.ts` | New | `dateFromToday` |
| `cypress/support/commands/accounts.ts`, `loans.ts`, `keyboard.ts` | New | the commands below, with their types |
| `cypress/fixtures/e2e/loans/01-borrow.json` … `05-my-loans.json` | New | members, loans to set up, books, expected texts and dates (as days from today) |
| `cypress/fixtures/e2e/accessibility/01-keyboard.json` | New | the pages to sweep; the books and expected results of each keyboard action |
| `cypress/e2e/loans/01-borrow.cy.ts` … `05-my-loans.cy.ts` | New | 15 tests |
| `cypress/e2e/accessibility/01-keyboard.cy.ts` | New | 4 tests |

### Commands to add
| Name | Purpose | File |
|---|---|---|
| `login(email, role?)` | signs the browser in through the API, cached with `cy.session` and validated with `GET /api/me` | `support/commands/accounts.ts` |
| `postLogin(email, role?)` | `POST /api/auth/login` with no cached session: for API setup, and to sign the browser back in during a test | `support/commands/accounts.ts` |
| `postMembers(members)` | `POST /api/members` as the librarian, each with the password from `DEMO_MEMBER_PASSWORD` | `support/commands/accounts.ts` |
| `deleteMember(email)` | returns the member's books, then `DELETE /api/members/{id}`; a member that does not exist is fine | `support/commands/accounts.ts` |
| `getMe()` | `GET /api/me` | `support/commands/accounts.ts` |
| `postLoans(loans)` | borrows as each loan's member, then ages (`POST /api/test/loans/{id}/age`), renews and returns, as far as the fixture says | `support/commands/loans.ts` |
| `postLoanReturns(email)` | `POST /api/loans/{id}/return` for every active loan of a member | `support/commands/loans.ts` |
| `getLoans(query?)` | `GET /api/loans` as the signed-in account | `support/commands/loans.ts` |
| `tabTo()` | presses Tab (`cy.press`) until the subject has focus; fails when Tab never gets there | `support/commands/keyboard.ts` |

### Not automated here
| Case | Tag | Reason / where it belongs |
|---|---|---|
| Borrow: a member can borrow a book with a copy on the shelf | [API] | api-cypress |
| Availability: borrowing takes one copy off the shelf and returning puts it back | [API] | api-cypress |
| Renew: a renewal sets the due date 14 days after the current due date, not after today | [API] | api-cypress |
| Renew: a loan can be renewed on its due date | [API] | api-cypress |
| Return and fines: a return on or before the due date adds no fine | [API] | api-cypress |
| Return and fines: a late return adds a fine of 0.50 for each day late | [API] | api-cypress |
| Fines block: paying the fines lifts the block at once | [API] | api-cypress |
| My loans: the member's loans are listed earliest due date first | [API] | api-cypress |
| My loans: a loan reports whether it is overdue and by how many days | [API] | api-cypress |
| Borrow: the loan limit stops a member at 3 books on loan | [API] | api-cypress |
| Borrow: returning a book frees a place under the loan limit | [API] | api-cypress |
| Borrow: a member can't borrow a second copy of a book they have on loan | [API] | api-cypress |
| Borrow: the one-copy rule only applies to a book the member has on loan right now | [API] | api-cypress |
| Borrow: borrowing is refused when no copy is on the shelf | [API] | api-cypress |
| Borrow: a signed-out visitor can't borrow a book | [API] | api-cypress |
| Borrow: a librarian can't borrow a book | [API] | api-cypress |
| Availability: only one of two members borrowing the last copy at the same time gets it | [API] | api-cypress |
| Availability: the catalog's available filter follows the last copy being borrowed and returned | [API] | api-cypress |
| Renew: a loan can't be renewed a second time | [API] | api-cypress |
| Renew: an overdue loan can't be renewed | [API] | api-cypress |
| Return and fines: the fine stops at 10.00 per loan | [API] | api-cypress |
| Return and fines: a renewed loan's fine counts the days late from the renewed due date | [API] | api-cypress |
| Return and fines: a loan can't be returned twice | [API] | api-cypress |
| Fines block: a member who owes 5.00 or more can't borrow | [API] | api-cypress |
| Fines block: a member who owes 5.00 or more can't renew | [API] | api-cypress |
| Fines block: a member who owes 4.50 can still borrow and renew | [API] | api-cypress |
| Fines block: fines from several late returns add up toward the block | [API] | api-cypress |
| Fines block: a member who owes 5.00 or more can still return a book | [API] | api-cypress |
| Non-functional: a member can't see, renew or return another member's loan | [API] | api-cypress |
| Non-functional: catalog search under 300 ms at the 95th percentile with 50 members | [API] | a load test: perf-k6 or perf-locust |
| Non-functional: borrowing, renewing and returning under 500 ms at the 95th percentile | [API] | a load test: perf-k6 or perf-locust |
| Non-functional: the catalog and My loans meet the 'good' Core Web Vitals thresholds | [E2E] | perf-ui, as the mindmap's Strategy 4 says (your answer) |
| Non-functional: the catalog, a book's page, My loans and the sign-in page pass an automated WCAG 2.2 AA scan | [E2E] | needs an accessibility engine (cypress-axe), and you chose no new dependency. The same scan runs in the Playwright suite (`test/e2e/accessibility/02-wcag-scan.spec.ts`) <!-- REVIEW --> |
| Borrow: due dates count 14 calendar days across month and year ends | [UNIT] | the existing unit tests (`test/unit/`, Node's test runner) |
| Return and fines: days late count calendar days across month and year ends | [UNIT] | the existing unit tests |
| Non-functional: borrowing, renewing and returning work with a screen reader | [MANUAL] | a manual check |
| Non-functional: the keyboard focus is always visible | [MANUAL] | a manual check |

### Needs your review
- Layout: `cypress/` at the project root, the reference's default, next to the Playwright suite in `test/`. <!-- REVIEW -->
- Test data: the mindmap's Test data (6) resets everything with `POST /api/test/reset` before each test. Per your answer the suite never calls it: each test has a member of its own, created in its spec's `before`. The emails are stable and unique to the spec, with no run-unique suffix, because Cypress runs one spec at a time and CI gives the suite an app of its own. A member left by an aborted run is found by signing in with its email, and deleted before the seed is created. <!-- REVIEW -->
- Every test signs in as its own member as its first step (`cy.login`), not in `beforeEach` as the reference does, because no two tests share a member. <!-- REVIEW -->
- Refusal case, expected result 3: Borrow is disabled when no copy is on the shelf (your answer to open question 2), so the message only shows on a page loaded while a copy was still there. Test 4 opens the catalog, another member of the spec's own takes the last copy through the API, then the member clicks Borrow. Signing that other member in through the API moves the browser's session cookie to it, so the test signs its member back in (`cy.postLogin`) before the click. It is a test of its own, not a row of test 3, because its steps differ. <!-- REVIEW -->
- Two test bodies change data through the API: availability test 2 (the borrow and the return whose effect it checks) and borrow test 4 (the other member's borrow). Everywhere else, `it` only drives the UI and asserts. <!-- REVIEW -->
- Availability case, expected result 1 ("every book on the catalog"): checked on the first page a member sees, 20 books, as the Playwright suite does. <!-- REVIEW -->
- Keyboard case, expected result 1: Tab only. `cy.press` sends one key at a time, with no modifier, so Shift+Tab needs a plugin, and you chose no new dependency. The Playwright suite covers Shift+Tab. <!-- REVIEW -->
- Keyboard case, expected result 2 ("with Enter or Space"): every action uses Space. Cypress's own tests prove that `cy.press(Space)` clicks a focused button; for Enter they only check that the keydown reaches the page, and its key event carries no character, which Chrome needs to click a button. <!-- REVIEW -->
- Keyboard sweep: "every link and button" is found by element type (links, and enabled buttons and form fields, in document order; the app sets no tabindex). The test focuses the first one, the skip link, with `.focus()`, as the reference does, then presses Tab once per control. <!-- REVIEW -->
- Dates: today is the CI machine's date in UTC (your answer to open question 7), so expected due dates count from the browser's UTC date, on the same machine. A run that crosses midnight UTC can be one day off. <!-- REVIEW -->
- Books: each test uses seeded books no other test touches, and expects all their copies on the shelf. The suite needs an app of its own: another suite borrowing on the same app would change the counts. <!-- REVIEW -->
- API calls that carry the password, the librarian's token or the session cookie go through `apiRequest`, which checks the status itself. Cypress's error for a failed status (`failOnStatusCode`) prints the request's headers and body, so `log: false` alone would still print the secret in the error, the JUnit file and the screenshot when a call fails. <!-- REVIEW -->
- No `expose` value: the commands use `baseUrl` (`BASE_URL`) for the API, as the Playwright E2E suite does. `API_URL` is not read. <!-- REVIEW -->

### Test titles
`loans/01-borrow.cy.ts`: Loans - Borrow
- 1 - borrows a book from the catalog: due in 14 days with 1 renewal left, one copy fewer on the shelf: the card goes from 2 of 2 to 1 of 2; My loans shows today + 14 and 1 renewal left
- 2 - borrows a book from its page: one copy fewer on the page, due in 14 days: 4 of 4 to 3 of 4 on the book's page; today + 14 in My loans
- 3 - refuses a borrow when {the member already has 3 books on loan | the member already has this book on loan}, says why and adds no loan: the exact message, then My loans unchanged
- 4 - refuses a borrow when another member took the last copy after the page loaded, says why and adds no loan: 1 of 1 on the loaded page, the exact message, My loans empty
- 5 - shows a librarian no Borrow button on the catalog or a book's page, and creates no loan: no Borrow button on either page, 3 of 3 unchanged, no loan for the librarian

`loans/02-availability.cy.ts`: Loans - Availability
- 1 - shows for every book on the catalog how many copies are on the shelf out of the total: 20 cards, each "N of M available"; the 3-copy example "3 of 3 available"
- 2 - shows one copy fewer after a borrow and every copy again after the return, on the catalog and the book's page: 3 of 3, then 2 of 3, then 3 of 3 on both pages

`loans/03-renew.cy.ts`: Loans - Renew
- 1 - renews a loan from My loans: due 14 days after the previous due date, no renewals left: a loan borrowed 5 days ago goes from today + 9 to today + 23, renewals left 1 to 0
- 2 - refuses to renew a loan {that was already renewed | 1 day past its due date}, says why and keeps its due date and renewals left: the exact message; after a reload, the same due date and renewals left

`loans/04-return-and-fines.cy.ts`: Loans - Return and fines
- 1 - returns a book from My loans: it leaves the list and its copy goes back on the shelf: the row goes; the book's page from 1 of 2 to 2 of 2
- 2 - lets a member who owes 5.00 borrow again right after paying the fines: refused with "Pay your fines first: you owe 5.00.", Pay fines takes 5.00 to 0.00, then the borrow succeeds and shows in My loans

`loans/05-my-loans.cy.ts`: Loans - My loans
- 1 - lists the books on loan earliest due date first, with each due date and the renewals left: three loans borrowed in another order, listed at today + 9, + 14, + 28 with 1, 1, 0 renewals left
- 2 - marks a loan 3 days past its due date as overdue by 3 days, and a loan due today as on time: "Overdue by 3 days"; no Overdue mark and "On time" for the loan due today

`accessibility/01-keyboard.cy.ts`: Accessibility - Keyboard
- 1 - moves through every link and button on {the catalog | a book's page | My loans} with Tab, in order, without trapping focus: each Tab focuses the next control
- 2 - borrows, renews, returns and pays fines with Space, reaching each button with Tab: each button reached with Tab and pressed with Space; each action's result checked

### Setup
Files: `cypress.config.ts`, `cypress/tsconfig.json`, `cypress/support/e2e.ts`, `cypress.env.example.json`, five `.gitignore` entries, the `cy:open` and `cy:run` scripts. Adapted from the default: no `expose` block and no download tasks (nothing in scope needs them), and the JUnit reporter in CI.

    npm install --save-dev --save-exact cypress@16.5.1
    npx --no-install cypress verify

`typescript` 7.0.2 and `@types/node` 26.6.12 are already in package.json, at the versions the reference names.

To run: CI starts the app with DEMO_TEST_MODE=1, exports BASE_URL and the secrets as CYPRESS_DEMO_MEMBER_PASSWORD, CYPRESS_DEMO_LIBRARIAN_PASSWORD and CYPRESS_API_TOKEN_LIBRARIAN, then runs `npx --no-install cypress run --browser chrome`.
````

The skill then asked:

```
E2E plan
Does the plan look right? Confirming writes the files and installs Cypress.

1. Looks good: write the files
2. Edit something: tell me what to change
```

Answer used: `Looks good`.

## Step 5: files written

The files went in the order the skill uses (setup, fixtures, commands, specs), so each import exists
before anything uses it.

The environment this example was generated in could not install Cypress 16.5.1: the npm registry
mirror it uses had not received that release yet. So the install was left to CI: `cypress` went into
`package.json` at the exact version of the preview, with no lockfile. GitHub Actions runs
`npm install`, which also downloads the Cypress binary, and `npx --no-install cypress verify`.

Files written:

- `package.json` (edited): dev dependency `cypress` 16.5.1; scripts `cy:open`, `cy:run`
- `.gitignore` (edited): `cypress.env.json`, `cypress/downloads/`, `cypress/screenshots/`,
  `cypress/videos/`, `cypress/results/`
- `cypress.config.ts`
- `cypress.env.example.json`
- `cypress/tsconfig.json`
- `cypress/fixtures/e2e/loans/01-borrow.json`, `02-availability.json`, `03-renew.json`,
  `04-return-and-fines.json`, `05-my-loans.json`
- `cypress/fixtures/e2e/accessibility/01-keyboard.json`
- `cypress/support/e2e.ts`, `api.ts`, `dates.ts`
- `cypress/support/commands/accounts.ts`, `loans.ts`, `keyboard.ts`
- `cypress/e2e/loans/01-borrow.cy.ts`, `02-availability.cy.ts`, `03-renew.cy.ts`,
  `04-return-and-fines.cy.ts`, `05-my-loans.cy.ts`
- `cypress/e2e/accessibility/01-keyboard.cy.ts`

## Step 6: verify

`npx --no-install tsc --noEmit -p cypress/tsconfig.json` needs the dependencies, so it runs in CI,
with TypeScript 7.0.2, before the suite. The repo has no linter. These checks ran where the example
was generated:

- Type check: TypeScript 6.0.3 (the release TypeScript 7 ports) checked the same `cypress/tsconfig.json`
  in a scratch folder, against Cypress 16.5's type definitions (with 16.5.1's `cypress.d.ts`) and
  `@types/node` 26: no errors in 19 files. A copy with three planted errors (a wrong fixture key, a wrong role, the wrong seed passed
  to a command) failed with exactly those three.
- The root `tsconfig.json` still compiles only `test/e2e`, `test/api` and `playwright.config.ts`: no
  Cypress file and no Cypress type in its program.
- Each `.ts` file passed through Node's TypeScript type stripper, and the JavaScript left parsed as an
  ES module: 13 files, no errors.
- Each test's flow was replayed against the app in-process, with the unit tests' helper, spec after
  spec on one app, through the same API calls as the commands and the buttons. The replay keeps one
  browser cookie, which every API sign-in replaces, as `cy.request` does. The HTML was checked for every
  value the fixtures expect (availability texts, due dates, list order, renewals left, badges, fines,
  refusal messages), then the cleanup (every member gone, every book back on the shelf): 134 checks,
  all passed. The same run passed with today set to 2026-12-30, 2027-02-27 and 2028-02-28, and after a
  simulated aborted run that left every spec's members and loans behind. A copy with two planted
  wrong expectations failed with exactly those two. The replay also showed why borrow test 4 signs its
  member back in: without that, the click borrows as the other member and gets "You already have this
  book on loan."
- The keyboard sweep walks 51 controls on the catalog, 7 on a book's page and 9 on My loans, each
  list starting with the skip link.
- `npm run test:unit`: 35 tests, all passed.

Then the skill asked before running the specs:

```
Run the new specs?
They need the app running at BASE_URL with DEMO_TEST_MODE=1, and the three secrets in cypress.env.json or CYPRESS_* variables.

1. Run them now: npx --no-install cypress run --browser chrome
2. Not now
```

Answer used: `Not now`. The app can't run where this example was generated, so GitHub Actions runs
the suite.

## Step 7: report

```
Wrote the Cypress suite for REQ-001 - Borrow, renew and return books (Cypress 16.5.1, TypeScript): 19 tests in 6 specs.

Setup
- package.json: dev dependency cypress 16.5.1 (exact); scripts cy:open and cy:run.
- .gitignore: cypress.env.json, cypress/downloads/, cypress/screenshots/, cypress/videos/, cypress/results/.
- cypress.config.ts: baseUrl from BASE_URL, cypress/e2e/**/*.cy.ts, the support file; in CI, the JUnit reporter (cypress/results/junit-[hash].xml).
- cypress.env.example.json: DEMO_MEMBER_PASSWORD, DEMO_LIBRARIAN_PASSWORD, API_TOKEN_LIBRARIAN, empty. Copy it to cypress.env.json (git-ignored) for a local run.
- cypress/tsconfig.json: Cypress's types for cypress/ and cypress.config.ts only; the Playwright check is unchanged.

Fixtures: one file per spec in cypress/fixtures/e2e/. Tests share no member and no book.

Support (cypress/support/)
- e2e.ts: registers the commands.
- commands/accounts.ts: login, postLogin, postMembers, deleteMember, getMe.
- commands/loans.ts: postLoans, postLoanReturns, getLoans.
- commands/keyboard.ts: tabTo.
- api.ts, dates.ts: apiRequest, secret, librarianAuth; dateFromToday.

Specs
- loans/01-borrow.cy.ts (6 tests), 02-availability.cy.ts (2), 03-renew.cy.ts (3), 04-return-and-fines.cy.ts (2), 05-my-loans.cy.ts (2).
- accessibility/01-keyboard.cy.ts (4).

Verification
- Type check: not run with the project's TypeScript 7.0.2, because the dependencies could not be installed here. TypeScript 6.0.3 against Cypress 16.5's types: no errors in 19 files. Run npx --no-install tsc --noEmit -p cypress/tsconfig.json first in CI.
- Lint: the repo has no linter.
- Tests: not run (you chose Not now). An in-process replay of every flow passed its 134 checks.

Not automated here
- 29 [API] cases: api-cypress. The 2 response-time [API] cases: a load test (perf-k6 or perf-locust).
- [E2E] Core Web Vitals: perf-ui, as the mindmap's Strategy 4 says.
- [E2E] WCAG 2.2 AA scan: needs cypress-axe, which you declined; the Playwright suite runs that scan.
- 2 [UNIT] cases: the existing unit tests. 2 [MANUAL] cases: screen reader and visible focus.

Test ids the app should expose: none. Every element the specs touch has a data-testid or an accessible name.
Newer Cypress APIs an upgrade would unlock: none. 16.5.1 is the version this skill targets.

Still marked REVIEW: the thirteen points of the preview, and the WCAG scan row. The two keyboard points matter most: Shift+Tab is not covered, and every action is pressed with Space, not Enter.

Next steps:
- CI: npm install, npx --no-install cypress verify, start the app with DEMO_TEST_MODE=1, then npx --no-install tsc --noEmit -p cypress/tsconfig.json and npx --no-install cypress run --browser chrome, with CYPRESS_DEMO_MEMBER_PASSWORD, CYPRESS_DEMO_LIBRARIAN_PASSWORD and CYPRESS_API_TOKEN_LIBRARIAN set.
- api-cypress: the [API] cases.
- bug-report: any failure that shows the app contradicting REQ-001.
```
