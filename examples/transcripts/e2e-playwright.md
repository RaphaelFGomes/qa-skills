# Transcript: e2e-playwright

What running the skill on the REQ-001 mindmap looks like inside the Demo Library project
(`examples/demo-app/` is the project root, so paths below are relative to it). The project had no UI
test framework, so the skill set up Playwright and wrote the suite into `test/e2e/`, next to the
existing unit tests. GitHub Actions runs it against the app.

## Prompt

```
/qa:e2e-playwright docs/qa/req-001/req-001-mindmap.txt
```

## Step 0: settings and stack

- No `.qa-skills.yml` in the project.
- No UI framework: no `playwright.config.*`, no `@playwright/test`, Cypress, Selenium or
  WebdriverIO in `package.json`. This is a greenfield setup.
- The app is plain JavaScript as ES modules (`"type": "module"`), with no `tsconfig.json`. Unit tests
  live in `test/unit/*.test.js` (Node's test runner: `npm run test:unit`, `npm run test:coverage`).
  No linter is configured. The project has no CI config of its own.
- The app starts with `npm start` (`server.js`) on http://127.0.0.1:3000. `README.md` lists the
  accounts, the environment variables and test mode. `openapi.json` describes the API, and
  `src/views.js` and `public/app.js` hold the pages and their `data-testid` attributes.

The skill asked three questions at once:

```
Playwright setup
This project has no UI test framework: no playwright.config.*, no @playwright/test, Cypress, Selenium or WebdriverIO. Set up Playwright Test with the default architecture (a setup project that saves storage state per role, API fixtures, page objects, data files)?

1. Yes, in TypeScript (Recommended): typescript is added for the type-check only; Playwright runs .ts files itself
2. Yes, in JavaScript: the app's own language
3. No: stop here
```

Answer used: `Yes, in TypeScript`.

```
Environment
Where do the tests run, and who starts the app? It lives in this repo and starts with `npm start` (server.js), on http://127.0.0.1:3000 by default.

1. Playwright starts it with webServer, at http://127.0.0.1:3000 (Recommended)
2. It is already running: the tests read its URL from an environment variable
3. Type something else
```

Answer used (typed):

```
One environment, named CI: UI at http://127.0.0.1:3000 (the app runs inside GitHub Actions on Ubuntu with Node 26). CI exports BASE_URL=http://127.0.0.1:3000 and starts the app before the tests (don't configure webServer). No other environment exists.
```

```
Accounts
From README.md and server.js: role member (member-1@library.test, member-2@library.test, member-3@library.test) and role librarian (librarian@library.test); passwords from DEMO_MEMBER_PASSWORD and DEMO_LIBRARIAN_PASSWORD; fixed API tokens API_TOKEN_LIBRARIAN and API_TOKEN_MEMBER (acts as member-1). Use these, with member as the default role?

1. Yes, as found (Recommended)
2. Type something else
```

Answer used (typed):

```
Roles: member (default; member-1@library.test, member-2@…, member-3@…) and librarian (librarian@library.test). Credentials come only from environment variables, all set in CI: DEMO_MEMBER_PASSWORD (every seeded member), DEMO_LIBRARIAN_PASSWORD; fixed API tokens API_TOKEN_LIBRARIAN and API_TOKEN_MEMBER (acts as member-1). Never write a value anywhere.
```

## Step 1: conventions profile

There are no Playwright specs yet, so the profile is the reference's default architecture. It was
adapted to what the repo already has: the `test/` folder (`test/unit/`), the house style of the unit
tests (two spaces, single quotes, ES modules) and the `data-testid` attributes in `src/views.js`.
The profile is the first table of the preview.

## Step 2: scope

- Source: `docs/qa/req-001/req-001-mindmap.txt`, with 49 cases: [E2E] 13 · [API] 31 ·
  [E2E-COSTLY] 1 · [UNIT] 2 · [MANUAL] 2.
- `docs/requirements/REQ-001-borrow-renew-return.md` was read for how each behaviour looks
  on screen (rules, messages), and `src/views.js` and `public/app.js` for the pages themselves. The
  mindmap's open questions change what some tests expect.

The skill asked four more questions at once:

```
[E2E-COSTLY] case
The mindmap has one [E2E-COSTLY] case: "Verify a librarian can't borrow from the catalog or a book's page". Include it?

1. Include it, tagged @costly (Recommended): it costs one more saved session (librarian) and two page loads; run or skip it with --grep @costly or --grep-invert @costly
2. Leave it out: list it under "Not automated here"
```

Answer used: `Include it, tagged @costly`.

```
Open questions
The mindmap leaves these open, and the expected results depend on them. The app's code does this today:
- several refusals at once: they are checked in the order openapi.json lists (staff, fines, loan limit, same book, availability);
- no copy on the shelf: the Borrow button is disabled (src/views.js);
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
Test data in parallel
The tests run in parallel against one app. The mindmap's Test data resets everything with POST /api/test/reset before each test, which would wipe the data of every other worker. How should a test that borrows, renews, returns or builds up fines get a clean member?

1. A member of its own (Recommended): the librarian creates one with POST /api/members, the test signs in as it, and the fixture deletes it afterwards
2. Run the tests one at a time and reset before each one
3. Type something else
```

Answer used (typed):

```
The three seeded members are shared and tests run in parallel, so a test that borrows, renews, returns or builds up fines needs a member of its own: the librarian creates one with POST /api/members (name, unique email, password from an environment variable — never a literal), and the test signs in as that member (POST /api/auth/login sets the sid cookie and returns a bearer token). POST /api/test/loans/{id}/age with { "days": n } makes one loan overdue (safe in parallel). POST /api/test/reset wipes ALL data for every worker: never call it from parallel tests.
```

```
Accessibility scan
The WCAG 2.2 AA scan case needs @axe-core/playwright, which the project doesn't have. Add it as a dev dependency?

1. Add it, pinned to the exact current version (Recommended)
2. No: skip the rule scan and list the case as not automated
```

Answer used: `Add it, pinned to the exact current version`. The skill looked the version up:

```
$ npm view @axe-core/playwright version
4.14.1
```

## Step 4: preview

````
## E2E plan — REQ-001 - Borrow, renew and return books   (Playwright 1.66.0, to install)

### Conventions detected
| Aspect | Profile |
|---|---|
| Layout and naming | No E2E specs yet: the default layout, under `test/` because the repo keeps its tests there (`test/unit/`): `test/e2e/<area>/<NN>-<feature>.spec.ts`, data in `test/e2e/data/<area>/<NN>-<feature>.json`, support in `test/e2e/support/` <!-- REVIEW --> |
| Titles | default: `<N> - <behaviour>`, numbered per spec to match `scenarios.itN`; describe `<Area> - <Feature>`; the [E2E-COSTLY] case tagged `@costly` |
| Test data | default: one JSON file per spec (`scope`, `seed`, `scenarios`). `package.json` has `"type": "module"`, so the specs import them `with { type: 'json' }` |
| Setup and cleanup | default: no shared records. Each test creates a member of its own (the librarian, `POST /api/members`) and sets up its loans through the API (`POST /api/loans`, then `/age`, `/renew`, `/return` as the data says). Afterwards the fixture returns what is still on loan and deletes the member |
| Auth | default: a setup project signs in through the API (`POST /api/auth/login`) and saves storage state per role: `playwright/.auth/member.json` (member-1, the default role) and `playwright/.auth/librarian.json` |
| Selectors | the app's `data-testid` (`testIdAttribute: 'data-testid'`), all found in `src/views.js`; role and name for the title links inside a card or row and for the buttons' `aria-label`s (`Borrow <title>`, `Renew <title>`) |
| Abstractions | default: `test.extend` fixtures (librarian worker-scoped, members test-scoped), page objects with locators assigned in the constructor and `describe()` names, `test.step` in tests with several phases |
| Network | `waitForResponse` started before the click, for the API call behind each button; no `page.route` (no stubbed state in scope) |
| Assertions | web-first `expect` on texts, dates and counts; an axe scan (new dependency) for WCAG; `toBeFocused` for keyboard order |
| BDD layer | none |
| Verification | `npx --no-install tsc --noEmit`, `npx --no-install playwright test --list`; no linter in the repo; CI runs the `chromium` project |

### Cases → specs
| # | Case (from scope source) | Spec | Test | New / Extends |
|---|---|---|---|---|
| 1 | Verify a signed-in member can borrow a book from the catalog | `loans/01-borrow.spec.ts` | 1 | New |
| 2 | Verify a signed-in member can borrow a book from its page | `loans/01-borrow.spec.ts` | 2 | New |
| 3 | Verify the catalog shows why a borrow is refused | `loans/01-borrow.spec.ts` | 3, data-driven (3 rows) | New |
| 4 | [E2E-COSTLY] Verify a librarian can't borrow from the catalog or a book's page | `loans/01-borrow.spec.ts` | 4, `@costly` | New |
| 5 | Verify the catalog shows how many copies are on the shelf out of the total | `loans/02-availability.spec.ts` | 1 (result 1), 2 (results 2 and 3) | New |
| 6 | Verify a member can renew a loan from My loans | `loans/03-renew.spec.ts` | 1 | New |
| 7 | Verify My loans shows why a renewal is refused | `loans/03-renew.spec.ts` | 2, data-driven (2 rows) | New |
| 8 | Verify a member can return a book from My loans | `loans/04-return-and-fines.spec.ts` | 1 | New |
| 9 | Verify paying the fines lets a blocked member borrow again at once | `loans/04-return-and-fines.spec.ts` | 2 | New |
| 10 | Verify My loans lists the member's books on loan, earliest due date first | `loans/05-my-loans.spec.ts` | 1 | New |
| 11 | Verify My loans marks an overdue loan with the number of days late | `loans/05-my-loans.spec.ts` | 2 | New |
| 12 | Verify a member can borrow, renew, return and pay fines with the keyboard alone | `accessibility/01-keyboard.spec.ts` | 1, data-driven (3 pages: results 1 and 3), 2 (result 2) | New |
| 13 | Verify the catalog, a book's page, My loans and the sign-in page pass an automated WCAG 2.2 AA scan | `accessibility/02-wcag-scan.spec.ts` | 1, data-driven (3 pages), 2, data-driven (2 refusals), 3 (sign-in page) | New |

### Files
| File | New / Edit | What changes |
|---|---|---|
| `package.json` | Edit | `test:e2e` script; dev dependencies at exact versions: `@playwright/test` 1.66.0, `@types/node` 26.6.12, `typescript` 7.0.2, `@axe-core/playwright` 4.14.1 |
| `.gitignore` | Edit | `playwright/.auth/`, `test-results/`, `playwright-report/`, `blob-report/` |
| `tsconfig.json` | New | create-playwright's type-check settings, for `test/e2e` and the config |
| `playwright.config.ts` | New | `testDir: 'test/e2e'`, `baseURL` from `BASE_URL`, `data-testid`, setup and chromium projects; in CI: `forbidOnly`, 2 retries, `failOnFlakyTests`, list, HTML and JSON reports |
| `test/e2e/auth.setup.ts` | New | signs in member-1 and the librarian through the API; saves their storage state |
| `test/e2e/data/auth.json` | New | the two accounts' emails |
| `test/e2e/data/loans/01-borrow.json` | New | members, books, loans to set up, refusal messages |
| `test/e2e/data/loans/02-availability.json` | New | the first page's size, the "N of M available" pattern, two 3-copy books |
| `test/e2e/data/loans/03-renew.json` | New | loans to renew, due dates before and after, refusal messages |
| `test/e2e/data/loans/04-return-and-fines.json` | New | the loan to return, the late return that owes 5.00, amounts |
| `test/e2e/data/loans/05-my-loans.json` | New | three loans in a different order from their due dates; an overdue loan and one due today |
| `test/e2e/data/accessibility/01-keyboard.json` | New | the pages to tab through, and the key for each action |
| `test/e2e/data/accessibility/02-wcag-scan.json` | New | axe tags, the pages to scan, the refusals to put on screen |
| `test/e2e/support/fixtures.ts` | New | `test` and `expect` with every fixture below |
| `test/e2e/support/api/client.ts`, `accounts.ts`, `loans.ts` | New | API helpers |
| `test/e2e/support/members.ts`, `librarian.ts` | New | the test's own members, the librarian's client |
| `test/e2e/support/pages/library-page.ts`, `catalog-page.ts`, `book-page.ts`, `loans-page.ts` | New | page objects |
| `test/e2e/support/env.ts`, `dates.ts`, `keyboard.ts`, `accessibility.ts` | New | helpers |
| `test/e2e/loans/01-borrow.spec.ts` … `05-my-loans.spec.ts` | New | 15 tests |
| `test/e2e/accessibility/01-keyboard.spec.ts`, `02-wcag-scan.spec.ts` | New | 10 tests |

### Helpers to add
| Name | Kind (fixture, page object, helper) | Purpose | File |
|---|---|---|---|
| `test`, `expect` | fixtures index | exports every fixture below; option `memberSeeds` names a spec's members from its data | `support/fixtures.ts` |
| `librarian` | fixture (worker), `Librarian` | API client with `API_TOKEN_LIBRARIAN`: creates and deletes members, sees every loan; `returnLoansOf(bookIds)` puts back copies left on loan by an aborted run | `support/librarian.ts` |
| `member`, `otherMember` | fixtures (test), `TestMember` | a member of the test's own (unique email, password from `DEMO_MEMBER_PASSWORD`); `member` is also signed in in the browser; `setUpLoans(data)`; afterwards loans returned, account deleted | `support/members.ts`, `support/fixtures.ts` |
| `AccountsApi` | API helper | `postLogin`, `getMe`, `postMember`, `deleteMember` | `support/api/accounts.ts` |
| `LoansApi` | API helper | `getLoans`, `postLoan`, `postLoanRenew`, `postLoanReturn`, `postTestLoanAge` | `support/api/loans.ts` |
| `newApiContext` | helper | request context at `BASE_URL`, bearer token, `failOnStatusCode: true` | `support/api/client.ts` |
| `libraryPage` | fixture, `LibraryPage` | the layout every page shares: confirmation and refusal messages, keyboard-reachable controls | `support/pages/library-page.ts` |
| `catalogPage` | fixture, `CatalogPage` and `BookCard` | catalog with query, a book's card by title, Borrow | `support/pages/catalog-page.ts` |
| `bookPage` | fixture, `BookPage` | a book's page, availability, Borrow | `support/pages/book-page.ts` |
| `loansPage` | fixture, `LoansPage` and `LoanRow` | My loans: rows, due dates, renewals left, badges, Renew, Return, unpaid fines, Pay fines | `support/pages/loans-page.ts` |
| `requireEnv` | helper | reads a variable the suite needs, or fails with its name | `support/env.ts` |
| `dateFromToday` | helper | a date N days from the app's today (UTC) | `support/dates.ts` |
| `tabTo` | helper | presses Tab until a control has focus | `support/keyboard.ts` |
| `axeViolations` | helper | axe scan by tags, one readable line per violation | `support/accessibility.ts` |

### Not automated here
| Case | Tag | Reason / where it belongs |
|---|---|---|
| Borrow: a member can borrow a book with a copy on the shelf | [API] | api-playwright |
| Availability: borrowing takes one copy off the shelf and returning puts it back | [API] | api-playwright |
| Renew: a renewal sets the due date 14 days after the current due date, not after today | [API] | api-playwright |
| Renew: a loan can be renewed on its due date | [API] | api-playwright |
| Return and fines: a return on or before the due date adds no fine | [API] | api-playwright |
| Return and fines: a late return adds a fine of 0.50 for each day late | [API] | api-playwright |
| Fines block: paying the fines lifts the block at once | [API] | api-playwright |
| My loans: the member's loans are listed earliest due date first | [API] | api-playwright |
| My loans: a loan reports whether it is overdue and by how many days | [API] | api-playwright |
| Borrow: the loan limit stops a member at 3 books on loan | [API] | api-playwright |
| Borrow: returning a book frees a place under the loan limit | [API] | api-playwright |
| Borrow: a member can't borrow a second copy of a book they have on loan | [API] | api-playwright |
| Borrow: the one-copy rule only applies to a book the member has on loan right now | [API] | api-playwright |
| Borrow: borrowing is refused when no copy is on the shelf | [API] | api-playwright |
| Borrow: a signed-out visitor can't borrow a book | [API] | api-playwright |
| Borrow: a librarian can't borrow a book | [API] | api-playwright |
| Availability: only one of two members borrowing the last copy at the same time gets it | [API] | api-playwright |
| Availability: the catalog's available filter follows the last copy being borrowed and returned | [API] | api-playwright |
| Renew: a loan can't be renewed a second time | [API] | api-playwright |
| Renew: an overdue loan can't be renewed | [API] | api-playwright |
| Return and fines: the fine stops at 10.00 per loan | [API] | api-playwright |
| Return and fines: a renewed loan's fine counts the days late from the renewed due date | [API] | api-playwright |
| Return and fines: a loan can't be returned twice | [API] | api-playwright |
| Fines block: a member who owes 5.00 or more can't borrow | [API] | api-playwright |
| Fines block: a member who owes 5.00 or more can't renew | [API] | api-playwright |
| Fines block: a member who owes 4.50 can still borrow and renew | [API] | api-playwright |
| Fines block: fines from several late returns add up toward the block | [API] | api-playwright |
| Fines block: a member who owes 5.00 or more can still return a book | [API] | api-playwright |
| Non-functional: a member can't see, renew or return another member's loan | [API] | api-playwright |
| Non-functional: catalog search under 300 ms at the 95th percentile with 50 members | [API] | a load test: perf-k6 or perf-locust |
| Non-functional: borrowing, renewing and returning under 500 ms at the 95th percentile | [API] | a load test: perf-k6 or perf-locust |
| Non-functional: the catalog and My loans meet the 'good' Core Web Vitals thresholds | [E2E] | perf-ui: the mindmap's Strategy 4 measures Core Web Vitals apart from the functional suites <!-- REVIEW --> |
| Borrow: due dates count 14 calendar days across month and year ends | [UNIT] | the existing unit tests (`test/unit/`, Node's test runner) |
| Return and fines: days late count calendar days across month and year ends | [UNIT] | the existing unit tests |
| Non-functional: borrowing, renewing and returning work with a screen reader | [MANUAL] | a manual check |
| Non-functional: the keyboard focus is always visible | [MANUAL] | a manual check |

### Needs your review
- Layout: `test/e2e/`, next to `test/unit/`, instead of the default `tests/e2e/`, so the repo keeps one test folder. <!-- REVIEW -->
- The mindmap's Test data (6) resets everything with `POST /api/test/reset` before each test. Per your answer the suite never calls it: each test creates a member of its own and sets up its loans through the API. <!-- REVIEW -->
- Refusal case, expected result 3: Borrow is disabled when no copy is on the shelf (your answer to open question 2), so the message can only show on a page loaded while a copy was still there. The test opens the catalog, another member of the test's own borrows the last copy, then the member clicks Borrow. <!-- REVIEW -->
- Availability case, expected result 1 ("every book on the catalog"): checked on the first page a member sees, 20 books. Every card shows "N of M available", and the 3-copy example shows "3 of 3 available". Checking all 120 books would take 6 pages. <!-- REVIEW -->
- The Core Web Vitals case is tagged [E2E], but the mindmap's Strategy 4 measures Core Web Vitals apart from the functional suites, so it is left to perf-ui. <!-- REVIEW -->
- Keyboard case: "every link and button" means every link and enabled form control, in document order. The app sets no tabindex, so that is the Tab order. This is the only locator by element type, a sweep of the page rather than a business element. <!-- REVIEW -->
- Keyboard case, expected result 2 ("with Enter or Space"): borrow and return use Enter, renew and Pay fines use Space. The keys are in the data file. <!-- REVIEW -->
- Dates: today is the CI machine's date in UTC (your answer to open question 7), so expected due dates count from the UTC date when the test runs. A run that crosses midnight UTC can be one day off. <!-- REVIEW -->
- Books: each test uses seeded books that no other test touches, and expects all their copies on the shelf. Before it starts, the test returns any loan of them left by an aborted run. The suite needs an app of its own, because another suite borrowing on the same app would change the counts. <!-- REVIEW -->
- WCAG scan tags: `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`. axe-core 4.14 has no `wcag22a` tag: WCAG 2.2's new level A criteria have no automated rule. <!-- REVIEW -->

### Test titles
`loans/01-borrow.spec.ts`: Loans - Borrow
- 1 - borrows a book from the catalog: due in 14 days with 1 renewal left, one copy fewer on the shelf: the card goes from 2 of 2 to 1 of 2; My loans shows the due date and 1 renewal left
- 2 - borrows a book from its page: one copy fewer on the page, due in 14 days: 4 of 4 to 3 of 4 on the book's page; due date in My loans
- 3 - refuses a borrow when {the member already has 3 books on loan | the member already has this book on loan | another member borrowed the last copy after the page loaded}, says why and adds no loan: the exact message, then My loans unchanged
- as a librarian › 4 - shows a librarian no Borrow button on the catalog or a book's page, and creates no loan (`@costly`): no Borrow button on either page, availability unchanged, no loan for the librarian

`loans/02-availability.spec.ts`: Loans - Availability
- 1 - shows for every book on the catalog how many copies are on the shelf out of the total: 20 cards, each "N of M available"; the 3-copy example "3 of 3 available"
- 2 - shows one copy fewer after a borrow and every copy again after the return, on the catalog and the book's page: 3 of 3, then 2 of 3, then 3 of 3 on both pages

`loans/03-renew.spec.ts`: Loans - Renew
- 1 - renews a loan from My loans: due 14 days after the previous due date, no renewals left: a loan borrowed 5 days ago goes from today + 9 to today + 23, renewals left 1 to 0
- 2 - refuses to renew a loan {that was already renewed | 1 day past its due date}, says why and keeps its due date and renewals left: the exact message; after a reload, the same due date and renewals left

`loans/04-return-and-fines.spec.ts`: Loans - Return and fines
- 1 - returns a book from My loans: it leaves the list and its copy goes back on the shelf: the row goes; the book's page from 1 of 2 to 2 of 2
- 2 - lets a member who owes 5.00 borrow again right after paying the fines: refused with "Pay your fines first: you owe 5.00.", Pay fines takes 5.00 to 0.00, then the borrow succeeds and shows in My loans

`loans/05-my-loans.spec.ts`: Loans - My loans
- 1 - lists the books on loan earliest due date first, with each due date and the renewals left: three loans borrowed in another order, listed at today + 9, + 14, + 28 with 1, 1, 0 renewals left
- 2 - marks a loan 3 days past its due date as overdue by 3 days, and a loan due today as on time: "Overdue by 3 days"; no Overdue mark and "On time" for the loan due today

`accessibility/01-keyboard.spec.ts`: Accessibility - Keyboard
- 1 - reaches every link and button on {the catalog | a book's page | My loans} with Tab and Shift+Tab, without trapping focus: Tab focuses every control in order, Shift+Tab every one back
- 2 - borrows, renews, returns and pays fines with Enter or Space, without a mouse: each control reached with Tab and pressed; each action's result checked

`accessibility/02-wcag-scan.spec.ts`: Accessibility - WCAG 2.2 AA scan
- 1 - finds no WCAG 2.2 A or AA violations on {the catalog | a book's page | My loans}
- 2 - finds no WCAG 2.2 A or AA violations on {the catalog | My loans} with a refusal message on screen
- signed out › 3 - finds no WCAG 2.2 A or AA violations on the sign-in page

### Setup
Files: `playwright.config.ts`, `tsconfig.json`, `test/e2e/auth.setup.ts`, `test/e2e/support/fixtures.ts`, four `.gitignore` entries, the `test:e2e` script.

    npm install --save-dev --save-exact @playwright/test@1.66.0 @types/node@26.6.12 typescript@7.0.2 @axe-core/playwright@4.14.1
    npx --no-install playwright install --with-deps chromium

To run: CI exports `BASE_URL` and the credentials, starts the app with `DEMO_TEST_MODE=1` (for `POST /api/test/loans/{id}/age`), then runs `npm run test:e2e`.
````

The skill then asked:

```
E2E plan
Does the plan look right? Confirming writes the files and installs the dependencies.

1. Looks good: write the files
2. Edit something: tell me what to change
```

Answer used: `Looks good`.

## Step 5: files written

The files went in the order the skill uses (setup, data, support, specs), so each import exists
before anything uses it.

The environment this example was generated in could not install packages from the public npm
registry. So the install commands were left to CI: the four dev dependencies went into
`package.json` at the exact versions of the preview, with no lockfile. GitHub Actions runs
`npm install` and the browser install.

Files written:

- `package.json` (edited): `test:e2e` script, four dev dependencies at exact versions
- `.gitignore` (edited): `playwright/.auth/`, `test-results/`, `playwright-report/`, `blob-report/`
- `tsconfig.json`
- `playwright.config.ts`
- `test/e2e/auth.setup.ts`
- `test/e2e/data/auth.json`
- `test/e2e/data/loans/01-borrow.json`, `02-availability.json`, `03-renew.json`,
  `04-return-and-fines.json`, `05-my-loans.json`
- `test/e2e/data/accessibility/01-keyboard.json`, `02-wcag-scan.json`
- `test/e2e/support/fixtures.ts`, `members.ts`, `librarian.ts`, `env.ts`, `dates.ts`, `keyboard.ts`,
  `accessibility.ts`
- `test/e2e/support/api/client.ts`, `accounts.ts`, `loans.ts`
- `test/e2e/support/pages/library-page.ts`, `catalog-page.ts`, `book-page.ts`, `loans-page.ts`
- `test/e2e/loans/01-borrow.spec.ts`, `02-availability.spec.ts`, `03-renew.spec.ts`,
  `04-return-and-fines.spec.ts`, `05-my-loans.spec.ts`
- `test/e2e/accessibility/01-keyboard.spec.ts`, `02-wcag-scan.spec.ts`

## Step 6: verify

`npx --no-install tsc --noEmit` and `npx --no-install playwright test --list` need the dependencies,
so they run in CI, before the suite. The repo has no linter. These checks ran where the example was
generated:

- Each `.ts` file was parsed with Node's built-in TypeScript parser, and the JavaScript left after
  stripping the types passed `node --check` as an ES module. Every relative import resolved, to a
  file that exports the names imported: 23 files, no errors.
- Each test's flow was replayed against the app in-process, with the unit tests' helper, through
  the same API calls the pages make. The HTML was checked for every value the data files expect
  (availability texts, due dates, list order, renewals left, badges, fines, refusal messages):
  22 checks, all passed.
- `npm run test:unit`: 35 tests, all passed.

Then the skill asked before running the specs:

```
Run the new specs?
They need the app running at BASE_URL with DEMO_TEST_MODE=1, and the credentials in the environment.

1. Run them now: npx --no-install playwright test --project=chromium
2. Not now
```

Answer used: `Not now`. The app can't run where this example was generated, so GitHub Actions
runs the suite.

## Step 7: report

```
Wrote the Playwright suite for REQ-001 - Borrow, renew and return books (Playwright 1.66.0, TypeScript): 25 tests in 7 specs, plus 2 setup tests.

Setup
- package.json: test:e2e script; dev dependencies at exact versions: @playwright/test 1.66.0, @types/node 26.6.12, typescript 7.0.2, @axe-core/playwright 4.14.1.
- .gitignore: playwright/.auth/, test-results/, playwright-report/, blob-report/.
- tsconfig.json: type-check settings for test/e2e and the config.
- playwright.config.ts: test/e2e, BASE_URL, data-testid, setup and chromium projects; in CI, retries with failOnFlakyTests and list, HTML and JSON (test-results/results.json) reports.
- test/e2e/auth.setup.ts: signs in member-1 and the librarian through the API and saves their storage state.

Data: one file per spec in test/e2e/data/. Tests share no member and no book.

Support (test/e2e/support/)
- fixtures.ts: test and expect, with librarian, member, otherMember and the page objects.
- members.ts, librarian.ts: a member of the test's own (created, signed in, cleaned up), the librarian's API client.
- api/: AccountsApi, LoansApi, newApiContext.
- pages/: LibraryPage, CatalogPage, BookPage, LoansPage.
- env.ts, dates.ts, keyboard.ts, accessibility.ts: requireEnv, dateFromToday, tabTo, axeViolations.

Specs
- loans/01-borrow.spec.ts (6 tests), 02-availability.spec.ts (2), 03-renew.spec.ts (3), 04-return-and-fines.spec.ts (2), 05-my-loans.spec.ts (2).
- accessibility/01-keyboard.spec.ts (4), 02-wcag-scan.spec.ts (6).

Verification
- Type-check and list: not run here, because the dependencies could not be installed. Run npx --no-install tsc --noEmit and npx --no-install playwright test --list first; the list should end with "Total: 27 tests in 8 files".
- Lint: the repo has no linter.
- Tests: not run (you chose Not now).

Not automated here
- 29 [API] cases: api-playwright. The 2 response-time [API] cases: a load test (perf-k6 or perf-locust).
- [E2E] Core Web Vitals: perf-ui, as the mindmap's Strategy 4 says.
- 2 [UNIT] cases: the existing unit tests. 2 [MANUAL] cases: screen reader and visible focus.

Test ids the app should expose: none. Every element the specs touch has a data-testid or an accessible name.
Newer Playwright APIs an upgrade would unlock: none. 1.66.0 is the version this skill targets.

Still marked REVIEW: the ten points of the preview.

Heads-up: the "On time" badge on My loans and the confirmation message use #1a7f37 on #e6f4ea, a contrast of 4.47:1, under the 4.5:1 WCAG AA minimum for their text size. If the WCAG scan of My loans fails on color-contrast, the app contradicts REQ-001 (WCAG 2.2 AA): file it with bug-report, and don't weaken the scan.

Next steps:
- CI: npm install, npx --no-install playwright install --with-deps chromium, start the app with DEMO_TEST_MODE=1, then npm run test:e2e.
- api-playwright: the [API] cases.
- bug-report: any failure that shows the app contradicting REQ-001.
```
