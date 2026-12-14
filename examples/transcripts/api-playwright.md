# Transcript: api-playwright

What running the skill on the REQ-001 mindmap looks like inside the Demo Library project
(`examples/demo-app/` is the project root, so paths below are relative to it). The project already
had Playwright (set up by e2e-playwright for the UI suite in `test/e2e/`) but no API tests, so the
skill added an `api` project next to the UI projects and wrote the API suite into `test/api/`.
GitHub Actions runs it against the app, in a job of its own.

## Prompt

```
/qa:api-playwright docs/qa/req-001/req-001-mindmap.txt
```

## Step 0: settings and stack

- No `.qa-skills.yml` in the project.
- Playwright repo: `playwright.config.ts` and `@playwright/test` in `package.json`. Installed version:
  there is no lockfile or `node_modules` where the example was generated, but `package.json` pins
  `@playwright/test` to exactly `1.66.0`, the version the skill's reference targets (the last CI run's
  lockfile resolved 1.66.0 too). Every modern API in the reference's version notes is available.
- No API tests yet: the config has a `setup` and a `chromium` project with `testDir: 'test/e2e'`; no
  project named `api`, no `tests/api`, no spec using the `request` fixture. `test/e2e/support/api/`
  has helpers that call the API with `failOnStatusCode: true` for UI setup.
- No other framework (Cypress, Postman, REST Assured…).
- Language: TypeScript (`tsconfig.json`, `.ts` specs). Data files are imported `with { type: 'json' }`
  (`"type": "module"`). No linter. No CI config inside the project.
- API description: `openapi.json`, OpenAPI 3.1.0. Routes in `src/app.js`, rules in `src/loans.js`,
  search in `src/catalog.js`.
- Schema validator: none in `package.json`.
- Base URL: nothing names one for an API project. The config reads `BASE_URL` for the UI projects, and
  `openapi.json` lists `http://localhost:3000`.

The skill asked four questions at once:

```
Environment
No .qa-skills.yml, and nothing in the repo names an API URL: playwright.config.ts reads BASE_URL for the E2E projects, and openapi.json lists http://localhost:3000. Where does the API run, which variable holds its URL, and may the tests create and delete data there?

1. BASE_URL, like the E2E projects: the app at http://127.0.0.1:3000, started by CI (Recommended)
2. Type something else
```

Answer used (typed):

```
One environment, named CI: API at http://127.0.0.1:3000 (the app runs inside GitHub Actions on Ubuntu with Node 26). CI exports API_URL=http://127.0.0.1:3000/ and BASE_URL=http://127.0.0.1:3000, and starts the app before the tests (don't configure webServer). No other environment exists; it is a throwaway in-memory app, so creating and deleting data there is allowed.
```

```
Roles
From README.md, server.js and openapi.json: librarian (librarian@library.test) and member (member-1@library.test, member-2@…, member-3@…); fixed bearer tokens API_TOKEN_LIBRARIAN and API_TOKEN_MEMBER (acts as member-1); passwords DEMO_MEMBER_PASSWORD and DEMO_LIBRARIAN_PASSWORD. Which role do API calls use when a case names none?

1. librarian: it can create the books and members the tests need (Recommended)
2. member, like the E2E suite
3. Type something else
```

Answer used (typed):

```
librarian is the API default role here (it creates books and members); member (member-1@library.test …). Fixed bearer tokens per role come from API_TOKEN_LIBRARIAN and API_TOKEN_MEMBER (acts as member-1); passwords from DEMO_MEMBER_PASSWORD and DEMO_LIBRARIAN_PASSWORD. All set in CI. Never write a value anywhere.
```

```
Test data in parallel
The mindmap's Test data resets everything with POST /api/test/reset before each test and uses the seeded members and books. Playwright runs the tests in parallel against one app, so a reset would wipe every other worker's data. How should a test that borrows, renews, returns or builds up fines get a clean member and books?

1. Records of its own (Recommended): the librarian creates a member (POST /api/members) and the books the test needs (POST /api/books); the test signs in as that member; afterwards its loans are returned and the records deleted
2. Run the tests one at a time and reset before each one
3. Type something else
```

Answer used (typed):

```
The three seeded members are shared and tests run in parallel, so a test that borrows, renews, returns or builds up fines needs a member of its own: the librarian creates one with POST /api/members (unique email, password from DEMO_MEMBER_PASSWORD), and the test signs in as that member (POST /api/auth/login returns a bearer token). POST /api/test/loans/{id}/age with { "days": n } makes one loan overdue (safe in parallel). POST /api/test/reset wipes ALL data for every worker: never call it from parallel tests. The E2E suite gives each test its own seeded books; the API suite runs in its own CI job against its own app instance, so it doesn't share data with the E2E suite.
```

```
Open questions
The mindmap leaves these open, and some API expectations depend on them. The code does this today (src/app.js, src/loans.js):
- several refusals at once: checked in the order openapi.json lists (staff, fines, loan limit, same book, availability; for a renewal: returned, already renewed, overdue, fines);
- librarians can return any loan but not renew one (403 FORBIDDEN);
- fines are added only when a book is returned, so an overdue loan still out blocks nothing;
- "today" is the server's date in UTC (new Date().toISOString()).
Is that the intended behaviour?

1. Yes: test it as it is (Recommended)
2. Type something else
```

Answer used (typed):

```
Rules are checked in the order openapi.json documents; librarians may return any loan but not renew one; fines are added only on return. "Today" in the app is the CI machine's date, UTC.
```

## Step 1: conventions profile

There are no API specs to copy, so the profile is the reference's default architecture, fitted to
what the repo already does in `test/e2e/`: the `test/` folder, `<area>/<NN>-<feature>.spec.ts` with a
data file of the same stem, `{ "data": { "scope", "seed", "scenarios" } }`, numbered titles, members
of the test's own named in `seed.members`, and the API helpers' method names. The E2E helpers
themselves can't serve API tests: they throw on any error status and return parsed bodies. The
profile is the first table of the preview.

## Step 2: scope

- Source: `docs/qa/req-001/req-001-mindmap.txt`, 49 cases: [API] 31 · [E2E] 13 · [E2E-COSTLY] 1 ·
  [UNIT] 2 · [MANUAL] 2.
- Automated here: 29 [API] cases. The other two [API] cases are response times under load, which the
  mindmap's Strategy 4 measures apart from the functional suites.
- `docs/requirements/REQ-001-borrow-renew-return.md` was read for how each rule works and for the
  exact messages; `openapi.json` and the routes for status codes, error codes and shapes. They agree;
  the gaps are listed in the preview (a 401 without a documented code, messages REQ-001 doesn't give).

## Step 3: research and plan

Every endpoint in scope was read in `openapi.json` and in `src/app.js` (with `src/loans.js` and
`src/catalog.js` for the rules, the filters and the order). The repo has no schema validator, so the
skill looked up the versions it would propose:

```
$ npm view ajv version
8.20.0
$ npm view ajv-formats version
3.0.1
```

## Step 4: preview

````
## API plan — REQ-001 - Borrow, renew and return books   (Playwright 1.66.0)

### Conventions detected
| Aspect | Profile |
|---|---|
| Layout and naming | No API specs yet. The repo keeps its tests in `test/`: `test/unit/`, and `test/e2e/<area>/<NN>-<feature>.spec.ts` with data in `test/e2e/data/<area>/<NN>-<feature>.json` and helpers in `test/e2e/support/`. The API suite mirrors it in `test/api/` <!-- REVIEW --> |
| Titles | as `test/e2e`: describe `<Area> - <Feature>` (here `Loans - Borrow API`), tests `<N> - <behaviour>` numbered per spec to match `scenarios.itN`; data-driven rows put their `case` in the title |
| Test data | as `test/e2e`: one JSON file per spec, `{ "data": { "scope", "seed", "scenarios" } }`, imported `with { type: 'json' }`; members in `seed.members`, used through `test.use({ memberSeeds })` |
| HTTP layer | nothing reusable: `test/e2e/support/api/` throws on any non-2xx (`failOnStatusCode: true`) and returns parsed bodies, so a test could not assert a refusal. Default: an `ApiClient` with one class per domain and one method per endpoint, named as in `test/e2e` (`postLoan`, `postLoanRenew`, `postLoanReturn`, `postTestLoanAge`…), returning the `APIResponse` as it is |
| Setup and cleanup | as `test/e2e`: members of the test's own (the librarian, `POST /api/members`, unique email), loans set up through the API (borrow, then renew, age, return), cleanup returns loans and deletes the member. New: books of the test's own (`POST /api/books`, fixed ISBNs), removed first if an aborted run left them, deleted after the test |
| Auth | default: a bearer token per role from `API_TOKEN_<ROLE>`; `api` calls as the librarian (default role), `apiAs(role)` as another role and `apiAs(null)` with no credentials; a test's own member signs in with `POST /api/auth/login` and sends the token it returns |
| Assertions | default (the E2E suite asserts on pages): status, body values (names over ids), nothing saved after every refusal, and the contract |
| Contract | none in the repo; `openapi.json` is OpenAPI 3.1.0. Proposed below |
| Projects | `setup` and `chromium` (top-level `testDir: 'test/e2e'`). New `api` project: `testDir: 'test/api'`, `baseURL` from `API_URL`, `default: false`, so `playwright test` and `npm run test:e2e` keep running the E2E projects only |
| APIs | new files use the modern forms 1.66.0 has: typed `request.get<T>()` and `post<T>()` (1.63), `default: false` on the project (1.64). Not needed: `webServer` on the project (CI starts the app), test locks (no test shares a record) |
| Verification | `npx --no-install tsc --noEmit` (`tsconfig.json` gets `test/api`), `npx --no-install playwright test --list --project=api`; no linter in the repo |

### Endpoints researched
| Endpoint | Source | Auth | Filters / sort / paging (list endpoints) | Gaps |
|---|---|---|---|---|
| `POST /api/loans` | `openapi.json` (postLoan), `src/app.js`, `src/loans.js` (`checkBorrow`) | bearer or `sid`; members only (staff: 403 `MEMBERS_ONLY`); none: 401 | — | 401 has no documented error code; `src/app.js` sends `UNAUTHENTICATED` <!-- REVIEW --> |
| `GET /api/loans` | getLoans, `src/app.js` | members see their own loans, librarians everyone's | `status` = `active` (default) / `returned` / `all`; `memberId` (librarians; a member may pass only their own, else 403); `page` from 1 (default 1), `pageSize` 1–100 (default 20), else 400 `INVALID_PARAMETER`; `meta` = `page`, `pageSize`, `total`; fixed order: due date, then id (no sort parameter; `dueOn` is never null) | — |
| `GET /api/loans/{id}` | getLoan | the borrower, or any librarian; another member: 404 `LOAN_NOT_FOUND` | — | — |
| `POST /api/loans/{id}/renew` | renewLoan, `checkRenew` | the borrower only: another member 404 `LOAN_NOT_FOUND`, a librarian 403 `FORBIDDEN` | — | — |
| `POST /api/loans/{id}/return` | returnLoan | the borrower, or any librarian; another member: 404 `LOAN_NOT_FOUND` | — | — |
| `GET /api/members/me/fines` | getMyFines | any signed-in account | — | — |
| `POST /api/members/me/fines/pay` | payMyFines (inline schema) | members only (403 otherwise) | — | — |
| `GET /api/books` | getBooks, `src/catalog.js` | none | `q` (title or author contains, any case, up to 100 characters), `genre` (one of 8), `available` = `true` (a copy on the shelf) / `false` (none), `sort` = `title` / `author` / `year`, `-` for descending (default `title`, ties by id, no nullable sort field), `page`, `pageSize` 1–100 (default 20); 400 `INVALID_PARAMETER` names the parameter; `meta` as above | — |
| `GET /api/books/{id}` | getBook | none | — | — |
| `POST /api/books`, `DELETE /api/books/{id}` | postBook, deleteBook (setup only) | librarian | — | a book with copies on loan can't be deleted (409 `BOOK_ON_LOAN`): cleanup returns its loans first |
| `POST /api/members`, `DELETE /api/members/{id}`, `POST /api/auth/login` | postMember, deleteMember, login (setup only) | librarian / none | — | no endpoint lists members: a member left by an aborted run can't be found <!-- REVIEW --> |
| `POST /api/test/loans/{id}/age` | testAgeLoan (setup only) | none; app started with `DEMO_TEST_MODE=1` | — | — |

### Cases → specs
| # | Case (from scope source) | Spec | Test | New / Extends |
|---|---|---|---|---|
| 1 | Verify a member can borrow a book with a copy on the shelf | `loans/01-borrow.spec.ts` | 1 | New |
| 2 | Verify the loan limit stops a member at 3 books on loan | `loans/01-borrow.spec.ts` | 2 | New |
| 3 | Verify returning a book frees a place under the loan limit | `loans/01-borrow.spec.ts` | 3 | New |
| 4 | Verify a member can't borrow a second copy of a book they have on loan | `loans/01-borrow.spec.ts` | 4 | New |
| 5 | Verify the one-copy rule only applies to a book the member has on loan right now | `loans/01-borrow.spec.ts` | 5 | New |
| 6 | Verify borrowing is refused when no copy is on the shelf | `loans/01-borrow.spec.ts` | 6 | New |
| 7 | Verify a signed-out visitor can't borrow a book | `loans/01-borrow.spec.ts` | 7 | New |
| 8 | Verify a librarian can't borrow a book | `loans/01-borrow.spec.ts` | 8 | New |
| 9 | Verify borrowing takes one copy off the shelf and returning puts it back | `loans/02-availability.spec.ts` | 1 | New |
| 10 | Verify only one of two members borrowing the last copy at the same time gets it | `loans/02-availability.spec.ts` | 2 | New |
| 11 | Verify the catalog's available filter follows the last copy being borrowed and returned | `loans/02-availability.spec.ts` | 3 | New |
| 12 | Verify a renewal sets the due date 14 days after the current due date, not after today | `loans/03-renew.spec.ts` | 1, row 1 | New |
| 13 | Verify a loan can be renewed on its due date | `loans/03-renew.spec.ts` | 1, row 2 | New |
| 14 | Verify a loan can't be renewed a second time | `loans/03-renew.spec.ts` | 2, row 1 | New |
| 15 | Verify an overdue loan can't be renewed | `loans/03-renew.spec.ts` | 2, row 2 | New |
| 16 | Verify a return on or before the due date adds no fine | `loans/04-return-and-fines.spec.ts` | 1 | New |
| 17 | Verify a late return adds a fine of 0.50 for each day late | `loans/04-return-and-fines.spec.ts` | 2, data-driven (1 and 3 days late) | New |
| 18 | Verify the fine stops at 10.00 per loan | `loans/04-return-and-fines.spec.ts` | 3, data-driven (19, 20 and 21 days late) | New |
| 19 | Verify a renewed loan's fine counts the days late from the renewed due date | `loans/04-return-and-fines.spec.ts` | 4 | New |
| 20 | Verify a loan can't be returned twice | `loans/04-return-and-fines.spec.ts` | 5 | New |
| 21 | Verify paying the fines lifts the block at once | `loans/05-fines-block.spec.ts` | 1 | New |
| 22 | Verify a member who owes 5.00 or more can't borrow | `loans/05-fines-block.spec.ts` | 2, data-driven (5.00 and 7.50) | New |
| 23 | Verify a member who owes 5.00 or more can't renew | `loans/05-fines-block.spec.ts` | 3 | New |
| 24 | Verify a member who owes 4.50 can still borrow and renew | `loans/05-fines-block.spec.ts` | 4 | New |
| 25 | Verify fines from several late returns add up toward the block | `loans/05-fines-block.spec.ts` | 5 | New |
| 26 | Verify a member who owes 5.00 or more can still return a book | `loans/05-fines-block.spec.ts` | 6 | New |
| 27 | Verify the member's loans are listed earliest due date first | `loans/06-my-loans.spec.ts` | 1 | New |
| 28 | Verify a loan reports whether it is overdue and by how many days | `loans/06-my-loans.spec.ts` | 2, data-driven (due today, 3 days late) | New |
| 29 | Verify a member can't see, renew or return another member's loan | `loans/07-loan-access.spec.ts` | 1 | New |

### Files
| File | New / Edit | What changes |
|---|---|---|
| `package.json` | Edit | `test:api` script; dev dependencies `ajv` 8.20.0 and `ajv-formats` 3.0.1, exact (only if you approve the proposal below) |
| `tsconfig.json` | Edit | `include` adds `test/api` |
| `playwright.config.ts` | Edit | `api` project: `testDir: 'test/api'`, `baseURL: process.env.API_URL`, `default: false` |
| `test/api/data/loans/01-borrow.json` … `07-loan-access.json` | New | 7 files: members, each test's books as full payloads, loans to set up, expected values, codes and messages |
| `test/api/support/fixtures.ts` | New | `test` and `expect`, with the fixtures below |
| `test/api/support/api/client.ts`, `accounts.ts`, `books.ts`, `loans.ts`, `fines.ts`, `test-hooks.ts`, `types.ts` | New | the one HTTP layer, and the payload and response types from `openapi.json` |
| `test/api/support/setup/members.ts`, `catalog.ts`, `loans.ts` | New | seed, cleanup and read helpers that take the `ApiClient` |
| `test/api/support/schema.ts` | New | `expectContract(res, operationId)`: the response against `openapi.json` |
| `test/api/support/env.ts`, `dates.ts` | New | `requireEnv`, `dateFromToday` |
| `test/api/loans/01-borrow.spec.ts` … `07-loan-access.spec.ts` | New | 7 specs, 34 tests |

### Client methods and helpers to add
| Name | Kind (client method, fixture, setup helper) | Endpoint | File |
|---|---|---|---|
| `AccountsApi.postLogin`, `postMember`, `deleteMember` | client methods | `POST /api/auth/login`, `POST /api/members`, `DELETE /api/members/{id}` | `support/api/accounts.ts` |
| `BooksApi.getBooks`, `getBook`, `postBook`, `deleteBook` | client methods | `GET /api/books`, `GET /api/books/{id}`, `POST /api/books`, `DELETE /api/books/{id}` | `support/api/books.ts` |
| `LoansApi.getLoans`, `getLoan`, `postLoan`, `postLoanRenew`, `postLoanReturn` | client methods | `GET` / `POST /api/loans`, `GET /api/loans/{id}`, `POST /api/loans/{id}/renew`, `POST /api/loans/{id}/return` | `support/api/loans.ts` |
| `FinesApi.getMyFines`, `postMyFinesPay` | client methods | `GET /api/members/me/fines`, `POST /api/members/me/fines/pay` | `support/api/fines.ts` |
| `TestHooksApi.postTestLoanAge` | client method | `POST /api/test/loans/{id}/age` (never `POST /api/test/reset`) | `support/api/test-hooks.ts` |
| `ApiClient` | client | composes the five domains | `support/api/client.ts` |
| `api`, `apiAs`, `apiWithToken` | fixtures | the librarian (`API_TOKEN_LIBRARIAN`); a role or no credentials (`null`); a bearer token | `support/fixtures.ts` |
| `member`, `otherMember` | fixtures | `POST /api/members`, then `POST /api/auth/login` without credentials; afterwards their loans returned, `DELETE /api/members/{id}` | `support/fixtures.ts`, `support/setup/members.ts` |
| `seedBooks` | fixture | removes leftovers (`GET /api/books?q=<title>`, same ISBN), `POST /api/books`; afterwards returns their loans and `DELETE /api/books/{id}` | `support/fixtures.ts`, `support/setup/catalog.ts` |
| `setUpLoans` | setup helper | `POST /api/loans`, then `/renew`, `/api/test/loans/{id}/age`, `/return`, as the data says | `support/setup/loans.ts` |
| `listLoans` | setup helper | `GET /api/loans`, every page | `support/setup/loans.ts` |
| `bookTitled`, `availableCopies` | setup helpers | — / `GET /api/books/{id}` | `support/setup/catalog.ts` |
| `expectContract` | contract check | the operation's documented responses in `openapi.json` | `support/schema.ts` |

### Not automated here
| Case | Tag | Reason / where it belongs |
|---|---|---|
| Non-functional: catalog search under 300 ms at the 95th percentile with 50 members | [API] | a load test, apart from the functional suites (Strategy 4): `tests/load/locustfile.py` (perf-locust) <!-- REVIEW --> |
| Non-functional: borrowing, renewing and returning under 500 ms at the 95th percentile | [API] | the same load test <!-- REVIEW --> |
| Borrow: a signed-in member can borrow a book from the catalog | [E2E] | e2e-playwright: `test/e2e/` |
| Borrow: a signed-in member can borrow a book from its page | [E2E] | e2e-playwright |
| Borrow: the catalog shows why a borrow is refused | [E2E] | e2e-playwright |
| Borrow: a librarian can't borrow from the catalog or a book's page | [E2E-COSTLY] | e2e-playwright (`@costly`) |
| Availability: the catalog shows how many copies are on the shelf out of the total | [E2E] | e2e-playwright |
| Renew: a member can renew a loan from My loans | [E2E] | e2e-playwright |
| Renew: My loans shows why a renewal is refused | [E2E] | e2e-playwright |
| Return and fines: a member can return a book from My loans | [E2E] | e2e-playwright |
| Fines block: paying the fines lets a blocked member borrow again at once | [E2E] | e2e-playwright |
| My loans: lists the member's books on loan, earliest due date first | [E2E] | e2e-playwright |
| My loans: marks an overdue loan with the number of days late | [E2E] | e2e-playwright |
| Non-functional: the catalog and My loans meet the 'good' Core Web Vitals thresholds | [E2E] | perf-ui |
| Non-functional: borrow, renew, return and pay fines with the keyboard alone | [E2E] | e2e-playwright |
| Non-functional: the four pages pass an automated WCAG 2.2 AA scan | [E2E] | e2e-playwright |
| Borrow: due dates count 14 calendar days across month and year ends | [UNIT] | the existing unit tests (`test/unit/`) |
| Return and fines: days late count calendar days across month and year ends | [UNIT] | the existing unit tests |
| Non-functional: borrowing, renewing and returning work with a screen reader | [MANUAL] | a manual check |
| Non-functional: the keyboard focus is always visible | [MANUAL] | a manual check |

### Needs your review
- Layout: `test/api/`, next to `test/e2e/` and `test/unit/`, instead of the default `tests/api/`, so the repo keeps one test folder. <!-- REVIEW -->
- HTTP layer: the E2E helpers in `test/e2e/support/api/` are right for UI setup, but they throw on any error status, so the API suite has its own client in `test/api/support/api/`, with the same method names. <!-- REVIEW -->
- Members: the mindmap's member-1 and member-2 (the one-copy rule, the list of my loans) become members of the test's own, as you answered: the librarian creates them with a unique email and `DEMO_MEMBER_PASSWORD`. The seeded members are never used. <!-- REVIEW -->
- Books: each test creates the books it needs with `POST /api/books`, so their copies are known (3 copies, 1 copy…), instead of the seeded books the mindmap's Test data (3) describes. ISBNs use the 979 prefix (every seeded ISBN starts with 978) and titles start with a token unique to the test (`API_BORROW_2 …`). Before creating them, `seedBooks` removes books with the same title and ISBN left by an aborted run, returning their copies first; after the test it deletes them. <!-- REVIEW -->
- Leftovers: no endpoint lists members, so a member left by an aborted run can't be found; it stays until the in-memory app restarts, and unique emails keep it from clashing. Loans can't be deleted: cleanup returns them, and returned loans stay visible to librarians with `status=all`. <!-- REVIEW -->
- The suite never calls `POST /api/test/reset` (your answer). It needs the app started with `DEMO_TEST_MODE=1`, for `POST /api/test/loans/{id}/age`. <!-- REVIEW -->
- Rule order (open question 1): each refusal test breaks exactly one rule, so the order `openapi.json` documents never decides an expected code.
- Open question 4 and principle 10: librarians can return any loan (only the cleanup relies on it) and can't renew one (403 `FORBIDDEN`). The mindmap has no case for either, nor for 401 on renew, return and fines: it covers no credentials and the wrong role for `POST /api/loans`, and another member (404) for `GET`, renew and return. Nothing was added; add cases to the mindmap if you want them. <!-- REVIEW -->
- 401 body: `openapi.json` documents the 401 without an error code; `src/app.js` sends `UNAUTHENTICATED` ("Sign in first."). The signed-out test asserts the status, the contract and that code. <!-- REVIEW -->
- Messages: every refusal with a message in REQ-001 asserts it exactly (`LOAN_LIMIT_REACHED`, `ALREADY_BORROWED`, `NO_COPIES_AVAILABLE`, `RENEWAL_LIMIT_REACHED`, `LOAN_OVERDUE`, `FINES_UNPAID`). `MEMBERS_ONLY`, `UNAUTHENTICATED`, `LOAN_NOT_ACTIVE` and `LOAN_NOT_FOUND` have no message in REQ-001 or the mindmap, so those tests assert the code only.
- Amounts: the API returns fines as JSON numbers (`0.5`, not `"0.50"`), so the data files hold numbers; refusal messages keep the 2-decimal text.
- Dates: "today" is the CI machine's UTC date (your answer to open question 7), so expected dates count from the UTC date when the test runs. A run that crosses midnight UTC can be one day off. <!-- REVIEW -->
- Concurrency case: the two members' borrows go out together (`Promise.all`). The test checks the outcome (one 201, one 409 `NO_COPIES_AVAILABLE`, 0 on the shelf, one active loan); it can't force both requests to reach the server at the same instant. <!-- REVIEW -->
- Parallel runs: every test owns its members and books, so the `api` project keeps `fullyParallel: true`. Copies of one test that `--repeat-each` runs at the same time would share its ISBNs: add `--workers=1` to `--repeat-each`. <!-- REVIEW -->

### Proposed (optional)
- Contract validator: `ajv` 8.20.0 and `ajv-formats` 3.0.1 as dev dependencies, exact versions (from `npm view`; this machine's registry mirror can lag the public registry by a few days). `support/schema.ts` would check every asserted response against the schema `openapi.json` documents for that operation and status: Ajv's 2020-12 mode reads OpenAPI 3.1 schemas as they are, and ajv-formats checks `format: date` and `email`. Without them, the specs assert the required fields and their types with `toMatchObject` and `expect.any(…)`. Nothing is added without your approval.

### Test titles
`loans/01-borrow.spec.ts`: Loans - Borrow API
- 1 - borrows a book with a copy on the shelf: an active loan from today, due in 14 days, 0 renewals and 1 left: 201, `Location`, the body, then the loan in `GET /api/loans`
- 2 - stops a member at 3 books on loan: the third borrow succeeds, the fourth is refused with LOAN_LIMIT_REACHED and not saved: 201, then 409 with the message; 3 loans listed, the fourth book's copies unchanged
- 3 - frees a place under the loan limit when a book is returned: the next borrow succeeds, 3 books on loan again: return one of 3, borrow a fourth (201), 3 loans listed
- 4 - refuses a second copy of a book the member has on loan with ALREADY_BORROWED: no second loan, same copies on the shelf: 3 copies, 2 on the shelf before and after the 409
- 5 - applies the one-copy rule only to a book on loan right now: another member may borrow it, and so may the member after returning it: two 201s
- 6 - refuses a borrow with NO_COPIES_AVAILABLE when another member has the only copy: no loan, still 0 on the shelf: 409 with the message
- 7 - refuses a borrow without credentials with 401: no loan, same copies on the shelf: 401 `UNAUTHENTICATED`, no loan for the book in the librarian's list
- 8 - refuses a borrow by a librarian with MEMBERS_ONLY: no loan, same copies on the shelf: 403, no loan for the book

`loans/02-availability.spec.ts`: Loans - Availability API
- 1 - takes a copy off the shelf on a borrow and puts it back on the return, in the book and in the catalog search alike: 3, 2, 3 in `GET /api/books/{id}` and `GET /api/books?q=`
- 2 - gives the last copy to only one of two members borrowing it at the same time: one 201, one NO_COPIES_AVAILABLE, 0 on the shelf: and exactly one active loan for the book
- 3 - drops a book from available=true and lists it in available=false while its only copy is on loan, then lists it as available again: a second book keeps copies on the shelf, so each filter must exclude one; every row's `available` checked

`loans/03-renew.spec.ts`: Loans - Renew API
- 1 - renews a loan {borrowed 5 days ago, due in 9 days | on its due date}: due 14 days after its current due date, no renewals left: due today + 23 / today + 14, read back
- 2 - refuses to renew a loan {that was already renewed once | 1 day past its due date} with {RENEWAL_LIMIT_REACHED | LOAN_OVERDUE}: due date and renewals left unchanged: 409 with the message, the loan read back as it was

`loans/04-return-and-fines.spec.ts`: Loans - Return and fines API
- 1 - returns a loan before its due date and one on its due date without a fine: returned today, fine 0, nothing owed
- 2 - adds a fine of 0.50 for each day late: {returned 1 day late, fine 0.50 | returned 3 days late, fine 1.50}, added to what the member owes
- 3 - caps the fine at 10.00 a loan: {returned 19 days late, fine 9.50 | returned 20 days late, fine 10.00 | returned 21 days late, fine still 10.00}
- 4 - counts a renewed loan's days late from its renewed due date: 2 days late is a fine of 1.00, not 8.00
- 5 - refuses to return a loan twice with LOAN_NOT_ACTIVE: one copy back on the shelf, one fine: 1 then 2 on the shelf, 1.50 owed, the loan read back as returned

`loans/05-fines-block.spec.ts`: Loans - Fines block API
- 1 - lifts the block as soon as a member pays 5.00: paid 5.00, nothing owed, not blocked, and the next borrow succeeds
- 2 - refuses a borrow with FINES_UNPAID to a member who owes {exactly 5.00 | 7.50}, says how much, and saves no loan
- 3 - refuses a renewal with FINES_UNPAID to a member who owes 5.00: due date and renewals left unchanged
- 4 - still lets a member who owes 4.50 borrow and renew: 201, then 200 with the due date at today + 28
- 5 - adds up the fines of two returns 5 days late each to 5.00, which blocks the next borrow: owed 2.50 (not blocked), then 5.00 (blocked), then 403
- 6 - still lets a member who owes 5.00 return a book: its copy goes back on the shelf: 1 then 2 on the shelf

`loans/06-my-loans.spec.ts`: Loans - My loans API
- 1 - lists only the member's own books on loan, earliest due date first, without the returned loan: three loans borrowed in the opposite order of their due dates (today + 28, + 14, + 9), another member's loan and a returned one left out
- 2 - reports whether a loan {due today | 3 days past its due date} is overdue, and by how many days: false and 0, true and 3

`loans/07-loan-access.spec.ts`: Loans - Another member's loan API
- 1 - hides another member's loan: seeing, renewing and returning it answer 404 LOAN_NOT_FOUND, and the loan stays as it was: three refusals, then the owner reads the loan back unchanged
````

The skill then asked two questions at once:

```
API plan
Does the plan look right? Confirming writes the files. Nothing is installed here: if you add the validator, it goes into package.json and CI installs it.

1. Looks good: write the files
2. Edit something: tell me what to change
```

```
Contract validator
openapi.json is OpenAPI 3.1 and the repo has no JSON-schema validator. Add ajv 8.20.0 and ajv-formats 3.0.1 as dev dependencies, exact versions, for the contract checks?

1. Add them (Recommended): every asserted response is checked against the schema openapi.json documents for it
2. No: assert the required fields and types with toMatchObject only
```

Answers used: `Looks good` and `Add them`.

## Step 5: files written

In the skill's order (setup, data, client and helpers, specs), so each import exists before anything
uses it. As with the E2E suite, the environment this example was generated in installs nothing:
the two dev dependencies went into `package.json` at the exact versions of the preview, with no
lockfile, and GitHub Actions runs `npm install`.

- `package.json` (edited): `test:api` script; `ajv` 8.20.0 and `ajv-formats` 3.0.1, exact
- `tsconfig.json` (edited): `test/api` in `include`
- `playwright.config.ts` (edited): the `api` project
- `test/api/data/loans/01-borrow.json`, `02-availability.json`, `03-renew.json`,
  `04-return-and-fines.json`, `05-fines-block.json`, `06-my-loans.json`, `07-loan-access.json`
- `test/api/support/api/types.ts`, `accounts.ts`, `books.ts`, `loans.ts`, `fines.ts`, `test-hooks.ts`,
  `client.ts`
- `test/api/support/setup/loans.ts`, `catalog.ts`, `members.ts`
- `test/api/support/schema.ts`, `env.ts`, `dates.ts`, `fixtures.ts`
- `test/api/loans/01-borrow.spec.ts`, `02-availability.spec.ts`, `03-renew.spec.ts`,
  `04-return-and-fines.spec.ts`, `05-fines-block.spec.ts`, `06-my-loans.spec.ts`,
  `07-loan-access.spec.ts`

## Step 6: verify

`npx --no-install tsc --noEmit` and `npx --no-install playwright test --list --project=api` need the
dependencies, so they run in CI, before the suite. The repo has no linter. These checks ran where
the example was generated:

- The APIs the suite uses were checked against the published type declarations, read but not run:
  Playwright 1.66.0 (`get<T>()` and `post<T>()` return `APIResponse<T>`, `default` on a project,
  `toBeOK()` on a typed response, the fixture and step signatures) and ajv 8.20.0 and ajv-formats
  3.0.1 (the default export of `ajv/dist/2020.js`, `getSchema`, `compile`, `errorsText`, the plugin
  type). Ajv's source was read for how `getSchema('openapi#/components/schemas/Loan')` resolves.
- Each `.ts` file of the API suite, the E2E suite and the config (44 files) went through Node's
  built-in TypeScript stripper, and the JavaScript left passed `node --check` as an ES module. Every
  relative import resolves to a file that exports the names imported.
- Every value the specs read from a data file exists there, in every row: 190 reads.
- Each test's flow was replayed against the app in-process with the unit tests' helper: the same
  requests, data and expected values, the same fixture lifecycle (leftovers removed, books and members
  created, everything cleaned up), and every contract-checked response validated against
  `openapi.json` by a small schema checker (18 operation and status pairs). All 34 tests passed run
  one by one, passed again all at once on one app (like parallel workers), and passed a third time on
  that app after an aborted run had been faked by leaving two of the tests' books behind, one with a
  copy still on loan: the books were removed first. Afterwards no book, loan or test member was left,
  except the faked run's member, which no endpoint can find.
- `npm run test:unit`: 35 tests, all passed.

Then the skill asked before running the specs:

```
Run the new specs?
They create and delete members, books and loans in the CI environment (the API at http://127.0.0.1:3000), and need the app started with DEMO_TEST_MODE=1, plus API_URL, API_TOKEN_LIBRARIAN and DEMO_MEMBER_PASSWORD in the environment.

1. Run them now: npx --no-install playwright test --project=api
2. Not now
```

Answer used: `Not now`. The app can't run where this example was generated, so GitHub Actions runs
the suite.

## Step 7: report

```
Wrote the Playwright API suite for REQ-001 - Borrow, renew and return books (Playwright 1.66.0, TypeScript): 34 tests in 7 specs, covering 29 [API] cases.

Files
- package.json: test:api script; dev dependencies ajv 8.20.0 and ajv-formats 3.0.1, exact.
- tsconfig.json: test/api in the type check.
- playwright.config.ts: api project (test/api, baseURL from API_URL, default: false, so playwright test still runs the E2E projects alone).
- test/api/data/loans/: one data file per spec; each test's books stored as full payloads.
- test/api/support/api/: ApiClient with AccountsApi, BooksApi, LoansApi, FinesApi and TestHooksApi, one method per endpoint, responses returned as they are; types.ts from openapi.json.
- test/api/support/setup/: members, books and loans of the test's own: created, set up and cleaned up through the client.
- test/api/support/schema.ts: expectContract(res, operationId) checks the status and the body against openapi.json.
- test/api/support/fixtures.ts: api (librarian), apiAs, apiWithToken, member, otherMember, seedBooks. env.ts, dates.ts: requireEnv, dateFromToday.
- test/api/loans/01-borrow … 07-loan-access.spec.ts: 8, 3, 4, 8, 7, 3 and 1 tests.

Endpoints covered: POST and GET /api/loans, GET /api/loans/{id}, its renew and return, GET /api/members/me/fines and its pay, GET /api/books and /api/books/{id}; setup only: books, members, sign-in and the age hook. Every endpoint in the mindmap is in openapi.json.

Verification
- Type check and list: not run here, because the dependencies can't be installed here. Run npx --no-install tsc --noEmit, then npx --no-install playwright test --list --project=api; the list should end with "Total: 34 tests in 7 files", and playwright test --list without a project still with "Total: 27 tests in 8 files".
- Lint: the repo has no linter.
- Tests: not run (you chose Not now). Each flow was replayed in-process against the app: 34 of 34 passed, also all at once and after a faked aborted run.

Not automated here
- 2 [API] response-time cases: the load test (tests/load/locustfile.py, perf-locust).
- 13 [E2E] and 1 [E2E-COSTLY] cases: e2e-playwright (test/e2e/); Core Web Vitals: perf-ui.
- 2 [UNIT] cases: the existing unit tests. 2 [MANUAL] cases: screen reader and visible focus.

Principles and existing tests: the E2E API helpers throw on any error status, which is right for UI setup; the API suite has its own client instead of reusing them.
Newer Playwright APIs an upgrade would unlock: none. 1.66.0 is the version this skill targets.
Still marked REVIEW: the points of the preview.

Next steps:
- CI: npm install, start the app with DEMO_TEST_MODE=1, export API_URL=http://127.0.0.1:3000/, then npm run test:api.
- bug-report: any failure that shows the app contradicting REQ-001 or openapi.json.
```
