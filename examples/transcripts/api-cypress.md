# Transcript: api-cypress

What running the skill on the REQ-001 mindmap looks like inside the Demo Library project
(`examples/demo-app/` is the project root, so paths below are relative to it). The project already
had Cypress, set up by e2e-cypress for the UI suite in `cypress/e2e/`, and a Playwright API suite in
`test/api/`. The skill added a second Cypress config for API specs, `cypress.api.config.ts`, and wrote
the suite into `cypress/api/`, with a support layer of its own built on the UI suite's HTTP helper.
GitHub Actions runs it against an app of its own.

## Prompt

```
/qa:api-cypress docs/qa/req-001/req-001-mindmap.txt
```

## Step 0: settings and stack

- No `.qa-skills.yml` in the project, so nothing is pinned.
- Cypress repo: `cypress.config.ts`, and `cypress` in `package.json` pinned to exactly `16.5.1`.
  There is no lockfile or `node_modules` where the example was generated; the e2e-cypress CI run
  installed 16.5.1 from that pin. 16.5.1 is the version the skill's reference targets, so every
  modern API in its version notes is available (`cy.env()`, `Cypress.expose()`, `QUERY` in
  `cy.request`, `.mts` and `.cts` configs found automatically).
- No Cypress API layout yet: one config, with `specPattern: 'cypress/e2e/**/*.cy.ts'` and the support
  file `cypress/support/e2e.ts`; no `cypress.api.config.*`, no `cypress/api/`, no spec that calls
  `cy.request`. The UI suite's commands reach the API through `cypress/support/api.ts`: `apiRequest`
  (it checks the status itself, without `failOnStatusCode`), `secret` and `librarianAuth`. They are
  setup commands: they sign the browser in with the `sid` cookie, fail on any status they don't
  expect, and yield bodies.
- Another framework: Playwright, with an API suite for the same mindmap in `test/api/`
  (`npm run test:api`, written by api-playwright), and Selenium for the UI. The skill names
  api-playwright and continues only if the user wants Cypress API specs next to it.
- Language and modules: TypeScript, `"type": "module"`. `cypress/tsconfig.json` (strict,
  `resolveJsonModule`, `skipLibCheck`, types `cypress` and `node`) includes `**/*.ts` and
  `../cypress.config.ts`: one type check for every Cypress file. The UI suite's commands declare
  `login`, `postLogin`, `postMembers`, `deleteMember`, `getMe`, `postLoans`, `postLoanReturns`,
  `getLoans` and `tabTo` on the global `Cypress.Chainable`.
- API description: `openapi.json`, OpenAPI 3.1.0. Routes in `src/app.js`, rules in `src/loans.js`,
  search in `src/catalog.js`, data in `src/store.js`.
- Schema validator: `ajv` 8.20.0 and `ajv-formats` 3.0.1 in `package.json`, used by the Playwright
  suite: `test/api/support/schema.ts` checks a response against the schema `openapi.json` documents
  for its operation and status. It reads `openapi.json` from disk; Cypress specs are bundled for the
  browser, so a Cypress check must import it. Ajv's 2020 build loads nothing that needs Node
  (`require-from-string` is only used by its standalone code).
- Base URL: no `.qa-skills.yml`; `cypress.config.ts` reads `BASE_URL`, the Playwright API project
  reads `API_URL`, `openapi.json` lists `http://localhost:3000`.
- Roles and keys: `README.md`, `server.js` and `.env.example` give the librarian and the members,
  the passwords `DEMO_MEMBER_PASSWORD` and `DEMO_LIBRARIAN_PASSWORD`, and the fixed tokens
  `API_TOKEN_LIBRARIAN` and `API_TOKEN_MEMBER` (member-1). The UI specs read `DEMO_MEMBER_PASSWORD`,
  `DEMO_LIBRARIAN_PASSWORD` and `API_TOKEN_LIBRARIAN` with `cy.env()` (`cypress.env.example.json`).
- Scripts: `cy:open` and `cy:run` (the Cypress UI suite), `test:api` (Playwright's API project),
  `test:unit`, `test:coverage`, `test:e2e`, `typecheck:k6`. No linter. No CI config inside the
  project.

The skill asked four questions at once:

```
Framework
This project already has API tests for REQ-001 in Playwright: test/api/ (npm run test:api), the output of api-playwright. Cypress is set up for the UI suite only (cypress.config.ts, cypress/e2e/), with no API config or spec. What should this run do?

1. Add Cypress API specs next to the UI specs, in TypeScript (Recommended): a config of their own (cypress.api.config.ts) and specs in cypress/api/, so cy:run keeps running the UI specs alone
2. Use api-playwright instead: extend the Playwright API suite
```

Answer used: `Add Cypress API specs next to the UI specs, in TypeScript`.

```
Environment
No .qa-skills.yml. cypress.config.ts reads BASE_URL for the UI specs, the Playwright API project reads API_URL, and openapi.json lists http://localhost:3000. Where does the API run, which variable holds its URL, and may the tests create and delete data there?

1. API_URL, like the Playwright API suite: the app at http://127.0.0.1:3000, started by CI (Recommended)
2. Type something else
```

Answer used (typed):

```
One environment, named CI: API at http://127.0.0.1:3000 (the app runs inside GitHub Actions on Ubuntu with Node 26). CI exports API_URL=http://127.0.0.1:3000/ and BASE_URL=http://127.0.0.1:3000 and starts the app before the tests. It is a throwaway in-memory app, so creating and deleting data there is allowed. No other environment exists.
```

```
Roles and secrets
From README.md, server.js, .env.example and the keys the UI specs read with cy.env() (cypress.env.example.json): librarian (librarian@library.test) and member (member-1@library.test …); passwords DEMO_MEMBER_PASSWORD and DEMO_LIBRARIAN_PASSWORD; fixed bearer tokens API_TOKEN_LIBRARIAN and API_TOKEN_MEMBER (acts as member-1). Which role do API calls use when a case names none?

1. librarian: it can create the members and books the tests need (Recommended)
2. member
3. Type something else
```

Answer used (typed):

```
librarian is the API default role here (it creates books and members); member (member-1@library.test …). Credentials come only from environment variables, all set in CI: DEMO_MEMBER_PASSWORD, DEMO_LIBRARIAN_PASSWORD, API_TOKEN_LIBRARIAN, API_TOKEN_MEMBER (acts as member-1). The e2e-cypress setup reads them with cy.env() from CYPRESS_<NAME> variables in CI; follow the same pattern. Never write a value anywhere.
```

```
Test data
The mindmap's Test data resets everything with POST /api/test/reset before each test and uses the seeded members and books. How should a test that borrows, renews, returns or builds up fines get a clean member and books?

1. Records of its own (Recommended): the librarian creates each spec's members (POST /api/members) and books (POST /api/books) in before; each test signs in as members of its own; after: their loans returned, the records deleted
2. The seeded members and books, reset before each test
3. Type something else
```

Answer used (typed):

```
The seeded members are shared, so a test that borrows, renews, returns or builds up fines needs a member of its own: the librarian creates one with POST /api/members (unique email, password from DEMO_MEMBER_PASSWORD), and the test signs in as that member (POST /api/auth/login returns a bearer token). POST /api/test/loans/{id}/age with { "days": n } makes one loan overdue. POST /api/test/reset wipes ALL data: never call it. The Cypress API suite runs in its own CI job against its own app instance.
```

## Step 1: conventions profile

There are no Cypress API specs, so the profile is the reference's default architecture, fitted to
what the Cypress UI suite already does: its areas and numbering (`loans/01-borrow` …), its fixture
shape (`scope`, `seedMembers`, `scenarios.itN`, imported by the spec), its titles, its stable
emails unique to a spec, leftovers found by signing in, its `cy.env()` keys, `baseUrl`, the JUnit
reporter in CI, and its HTTP helper `apiRequest`. The UI suite's commands can't serve API tests (they
fail on any status they don't expect, yield bodies and sign in with the session cookie), and four of
their names would clash with the reference's (`getLoans`, `deleteMember`, `getMe`, `postLogin`) in
the one type check both suites share. No testing guide in the project (no `CONTRIBUTING*`,
`docs/**/test*`, `AGENTS.md` or `CLAUDE.md`). The profile is the first table of the preview.

## Step 2: scope

- Source: `docs/qa/req-001/req-001-mindmap.txt` (the text format wins over `.mm` and `.html`), with
  49 cases: [API] 31 · [E2E] 13 · [E2E-COSTLY] 1 · [UNIT] 2 · [MANUAL] 2.
- Automated here: 29 [API] cases. The other two [API] cases are response times with 50 members at
  once, which need a load tool; the mindmap's Strategy 4 measures them apart from the functional
  suites.
- `docs/requirements/REQ-001-borrow-renew-return.md` was read for how each rule works and for the
  exact messages, `openapi.json` and the routes for status codes, error codes and shapes. They agree;
  the gaps are in the preview.
- One case needs two requests in flight at once, which `cy.request` can't do.

The skill asked two more questions at once:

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

```
Simultaneous borrows
"Verify only one of two members borrowing the last copy at the same time gets it" needs two POST /api/loans in flight together. Cypress runs commands one at a time, so two cy.request calls always go one after the other. How should this case be covered?

1. A Node task (Recommended): the API commands hand both borrows, with their tokens, to a cy.task in cypress.api.config.ts, which sends them together with Node's fetch and returns only the statuses, headers and bodies; the task is not logged
2. Leave it out of the Cypress suite: list it under "Not automated here" (the Playwright API suite covers it)
```

Answer used: `A Node task`.

## Step 3: research and plan

Every endpoint in scope was read in `openapi.json` and in `src/app.js` (with `src/loans.js`,
`src/catalog.js` and `src/store.js` for the rules, the filter and the order). The Cypress APIs the
plan relies on were checked in Cypress 16.5.1's type definitions (`cli/types/cypress.d.ts` at the
`v16.5.1` tag): `cy.env(keys, { log })`, `cy.task<S>(event, arg, { log })`, `cy.clearAllCookies()`,
typed `cy.request<T>()`. Ajv 8.20.0 was checked on real answers of the app: a reference such as
`openapi#/paths/~1api~1loans/post/responses/201/content/application~1json/schema` resolves, so one
helper checks both a `$ref` schema and an inline one (`POST /api/members/me/fines/pay`), and a wrong
date format, a wrong constant and an extra property are all rejected. No dependency is missing.

## Step 4: preview

````
## API plan — REQ-001 - Borrow, renew and return books   (Cypress 16.5.1)

### Conventions detected
| Aspect | Profile |
|---|---|
| Layout and naming | No Cypress API specs yet: the reference's layout, next to the UI suite. `cypress.api.config.ts` beside `cypress.config.ts`; specs `cypress/api/<area>/<NN>-<feature>.cy.ts`, data `cypress/fixtures/api/<area>/<NN>-<feature>.json` (same stem); support in `cypress/support/api-client/`, because `cypress/support/api.ts` already holds the UI suite's HTTP helpers <!-- REVIEW --> |
| Titles | as `cypress/e2e`: describe `<Area> - <Feature>` (here `Loans - Borrow API`), tests `<N> - <behaviour>`, numbered per spec to match `scenarios.itN`; data-driven rows put their `case` in the title |
| Test data | as `cypress/e2e`: one JSON file per spec, imported, `{ "data": { "scope", "seedMembers", "seedBooks", "scenarios" } }`; books as full `POST /api/books` payloads; the loans a test starts from listed in its scenario |
| HTTP layer | reused: `apiRequest` in `cypress/support/api.ts`, the one function that calls `cy.request` (always with `failOnStatusCode: false`; its error names the call and the API's error code, never the request), with `secret` and `librarianAuth`. New: `send()` in `support/api-client/request.ts` adds the caller's credentials and yields the response whatever its status; one command per endpoint, named `api` + HTTP verb + entity (`apiPostLoan`, `apiPostLoanRenew` …) <!-- REVIEW --> |
| Setup and cleanup | as `cypress/e2e`: `before` removes leftovers of an aborted run, then creates the spec's members and books; `after` returns their loans and deletes them. Stable identifiers unique to the spec: emails `api-cy-<spec>-<n>@library.test`, titles starting with `API_CY_<SPEC>_<N>`, ISBNs 979-103… A test sets up the loans it starts from itself |
| Auth | bearer tokens: the librarian's `API_TOKEN_LIBRARIAN` (the default role); for a member, the token `POST /api/auth/login` returns (`DEMO_MEMBER_PASSWORD`); no credentials with `as: null`. Read with `cy.env()`, as the UI specs do. No `cy.session`: the API specs don't use the session cookie |
| Assertions | default (the UI suite asserts on pages): status, body values (names over ids), nothing saved after every refusal, and the contract |
| Contract | reused: `ajv` 8.20.0 and `ajv-formats` 3.0.1, as the Playwright suite uses them: `expectContract(response, operationId)` fails when the status is not one the operation documents or the body does not match its schema. `openapi.json` is imported, since the specs run in the browser |
| Config | new `cypress.api.config.ts`: `baseUrl` from `API_URL` (its trailing `/` removed), `specPattern: 'cypress/api/**/*.cy.ts'`, its support file, `screenshotOnRunFailure: false`, the JUnit reporter in CI (`cypress/results/api/`), the `sendAtOnce` task. `cypress.config.ts` is untouched, so `cy:run` still runs the UI specs alone |
| APIs (16.5.1, new files) | `cy.env()` with `log: false`, typed `cy.request<T>()`, `cy.clearAllCookies()`, `cy.task()`. Not used: `Cypress.expose()` (the API's URL is `baseUrl`), the `QUERY` method (no case needs it) |
| Verification | `npx --no-install tsc --noEmit -p cypress/tsconfig.json` (its `include` gets `../cypress.api.config.ts`); no linter in the repo; CI runs Chrome (`--browser chrome`) |

### Endpoints researched
| Endpoint | Source | Auth | Filters / sort / paging (list endpoints) | Gaps |
|---|---|---|---|---|
| `POST /api/loans` | `openapi.json` (postLoan), `src/app.js`, `src/loans.js` (`checkBorrow`) | bearer or `sid`; members only (staff: 403 `MEMBERS_ONLY`); none: 401 | — | the 401 has no documented error code; `src/app.js` sends `UNAUTHENTICATED` <!-- REVIEW --> |
| `GET /api/loans` | getLoans, `src/app.js` | members see their own loans, librarians everyone's | `status` = `active` (default) / `returned` / `all`; `memberId` (librarians; a member may pass only their own, else 403); `page` from 1 (default 1), `pageSize` 1–100 (default 20), else 400 `INVALID_PARAMETER`; `meta` = `page`, `pageSize`, `total`; fixed order: due date, then id; no sort parameter (`dueOn` is never null) | no filter by book: "no loan for this book" reads every loan as the librarian <!-- REVIEW --> |
| `GET /api/loans/{id}` | getLoan | the borrower or a librarian; another member: 404 `LOAN_NOT_FOUND` | — | — |
| `POST /api/loans/{id}/renew` | renewLoan, `checkRenew` | the borrower only: another member 404 `LOAN_NOT_FOUND`, a librarian 403 `FORBIDDEN` | — | — |
| `POST /api/loans/{id}/return` | returnLoan | the borrower or a librarian; another member: 404 `LOAN_NOT_FOUND` | — | — |
| `GET /api/members/me/fines` | getMyFines | any signed-in account | — | — |
| `POST /api/members/me/fines/pay` | payMyFines (inline schema) | members only | — | — |
| `GET /api/books` | getBooks, `src/catalog.js` | none | `q` (title or author contains, any case, up to 100 characters), `genre` (one of 8), `available` = `true` (a copy on the shelf) / `false` (none), `sort` = `title` / `author` / `year`, `-` for descending (default `title`, ties by id), `page`, `pageSize` 1–100 (default 20); 400 `INVALID_PARAMETER` names the parameter; `meta` as above | — |
| `GET /api/books/{id}` | getBook | none | — | — |
| `POST /api/books`, `DELETE /api/books/{id}` | postBook, deleteBook (setup only) | librarian | — | a book with copies on loan can't be deleted (409 `BOOK_ON_LOAN`): cleanup runs after the members' loans are returned |
| `POST /api/members`, `DELETE /api/members/{id}`, `POST /api/auth/login` | postMember, deleteMember, login (setup only) | librarian / none | — | no endpoint lists members: a leftover member is found by signing in with its email; one with books on loan can't be deleted (409 `MEMBER_HAS_LOANS`) |
| `POST /api/test/loans/{id}/age` | testAgeLoan (setup only) | none; the app started with `DEMO_TEST_MODE=1` | — | — |

### Cases → specs
| # | Case (from scope source) | Spec | Test | New / Extends |
|---|---|---|---|---|
| 1 | Verify a member can borrow a book with a copy on the shelf | `loans/01-borrow.cy.ts` | 1 | New |
| 2 | Verify the loan limit stops a member at 3 books on loan | `loans/01-borrow.cy.ts` | 2 | New |
| 3 | Verify returning a book frees a place under the loan limit | `loans/01-borrow.cy.ts` | 3 | New |
| 4 | Verify a member can't borrow a second copy of a book they have on loan | `loans/01-borrow.cy.ts` | 4 | New |
| 5 | Verify the one-copy rule only applies to a book the member has on loan right now | `loans/01-borrow.cy.ts` | 5, data-driven (another member; the same member after returning it) | New |
| 6 | Verify borrowing is refused when no copy is on the shelf | `loans/01-borrow.cy.ts` | 6 | New |
| 7 | Verify a signed-out visitor can't borrow a book | `loans/01-borrow.cy.ts` | 7 | New |
| 8 | Verify a librarian can't borrow a book | `loans/01-borrow.cy.ts` | 8 | New |
| 9 | Verify borrowing takes one copy off the shelf and returning puts it back | `loans/02-availability.cy.ts` | 1 | New |
| 10 | Verify only one of two members borrowing the last copy at the same time gets it | `loans/02-availability.cy.ts` | 2 | New |
| 11 | Verify the catalog's available filter follows the last copy being borrowed and returned | `loans/02-availability.cy.ts` | 3 | New |
| 12 | Verify a renewal sets the due date 14 days after the current due date, not after today | `loans/03-renew.cy.ts` | 1, row 1 | New |
| 13 | Verify a loan can be renewed on its due date | `loans/03-renew.cy.ts` | 1, row 2 | New |
| 14 | Verify a loan can't be renewed a second time | `loans/03-renew.cy.ts` | 2, row 1 | New |
| 15 | Verify an overdue loan can't be renewed | `loans/03-renew.cy.ts` | 2, row 2 | New |
| 16 | Verify a return on or before the due date adds no fine | `loans/04-return-and-fines.cy.ts` | 1 | New |
| 17 | Verify a late return adds a fine of 0.50 for each day late | `loans/04-return-and-fines.cy.ts` | 2, data-driven (1 and 3 days late) | New |
| 18 | Verify the fine stops at 10.00 per loan | `loans/04-return-and-fines.cy.ts` | 3, data-driven (19, 20 and 21 days late) | New |
| 19 | Verify a renewed loan's fine counts the days late from the renewed due date | `loans/04-return-and-fines.cy.ts` | 4 | New |
| 20 | Verify a loan can't be returned twice | `loans/04-return-and-fines.cy.ts` | 5 | New |
| 21 | Verify paying the fines lifts the block at once | `loans/05-fines-block.cy.ts` | 1 | New |
| 22 | Verify a member who owes 5.00 or more can't borrow | `loans/05-fines-block.cy.ts` | 2, data-driven (5.00 and 7.50) | New |
| 23 | Verify a member who owes 5.00 or more can't renew | `loans/05-fines-block.cy.ts` | 3 | New |
| 24 | Verify a member who owes 4.50 can still borrow and renew | `loans/05-fines-block.cy.ts` | 4 | New |
| 25 | Verify fines from several late returns add up toward the block | `loans/05-fines-block.cy.ts` | 5 | New |
| 26 | Verify a member who owes 5.00 or more can still return a book | `loans/05-fines-block.cy.ts` | 6 | New |
| 27 | Verify the member's loans are listed earliest due date first | `loans/06-my-loans.cy.ts` | 1 | New |
| 28 | Verify a loan reports whether it is overdue and by how many days | `loans/06-my-loans.cy.ts` | 2, data-driven (due today, 3 days late) | New |
| 29 | Verify a member can't see, renew or return another member's loan | `loans/07-loan-access.cy.ts` | 1 | New |

### Files
| File | New / Edit | What changes |
|---|---|---|
| `package.json` | Edit | scripts `cy:api:open` and `cy:api:run` (`test:api` is Playwright's) |
| `cypress.api.config.ts` | New | the API config described above, with the `sendAtOnce` task |
| `cypress/tsconfig.json` | Edit | `include` adds `../cypress.api.config.ts` |
| `cypress/support/api.ts` | Edit | `apiRequest`'s `expected` becomes optional: without it, the response is yielded whatever its status. The header comment names both suites. Every existing call passes `expected`, so the UI suite behaves as before |
| `cypress/fixtures/api/loans/01-borrow.json` … `07-loan-access.json` | New | 7 files: members, books as full payloads, each test's loans to set up, expected values, codes and messages |
| `cypress/support/api-client/index.ts` | New | the support file: registers the commands |
| `cypress/support/api-client/request.ts` | New | `send()`, `sendAtOnce()` and the members' tokens |
| `cypress/support/api-client/types.ts` | New | `Book`, `BookInput`, `Page`, `Login`, `Fines`, `FinesPayment`; `Loan`, `Member` and `MemberSeed` re-exported from the UI suite's commands (types only) |
| `cypress/support/api-client/schema.ts` | New | `expectContract(response, operationId)` |
| `cypress/support/api-client/commands/accounts.ts`, `books.ts`, `loans.ts`, `fines.ts`, `test-hooks.ts` | New | the commands below, with their types |
| `cypress/support/api-client/setup/members.ts`, `books.ts`, `loans.ts` | New | the seed, cleanup and list helpers below |
| `cypress/api/loans/01-borrow.cy.ts` … `07-loan-access.cy.ts` | New | 7 specs, 35 tests |

### Commands and helpers to add
| Name | Kind (API command, setup helper) | Endpoint | File |
|---|---|---|---|
| `apiPostLogin` | API command | `POST /api/auth/login`, as a member with `DEMO_MEMBER_PASSWORD`; keeps the token for calls `as` that email | `support/api-client/commands/accounts.ts` |
| `apiPostMember`, `apiDeleteMember` | API commands | `POST /api/members` (password from `DEMO_MEMBER_PASSWORD`), `DELETE /api/members/{id}` | `support/api-client/commands/accounts.ts` |
| `apiGetBooks`, `apiGetBook`, `apiPostBook`, `apiDeleteBook` | API commands | `GET /api/books`, `GET /api/books/{id}`, `POST /api/books`, `DELETE /api/books/{id}` | `support/api-client/commands/books.ts` |
| `apiGetLoans`, `apiGetLoan`, `apiPostLoan`, `apiPostLoanRenew`, `apiPostLoanReturn` | API commands | `GET` / `POST /api/loans`, `GET /api/loans/{id}`, `POST /api/loans/{id}/renew`, `POST /api/loans/{id}/return` | `support/api-client/commands/loans.ts` |
| `apiPostLoansAtOnce` | API command | `POST /api/loans`, several at the same time (the `sendAtOnce` task) | `support/api-client/commands/loans.ts` |
| `apiGetMyFines`, `apiPostMyFinesPay` | API commands | `GET /api/members/me/fines`, `POST /api/members/me/fines/pay` | `support/api-client/commands/fines.ts` |
| `apiPostTestLoanAge` | API command | `POST /api/test/loans/{id}/age` (never `POST /api/test/reset`) | `support/api-client/commands/test-hooks.ts` |
| `send`, `sendAtOnce` | request layer | every call: the caller's credentials, one log line without them, the status left to the test | `support/api-client/request.ts` |
| `seedMembers`, `cleanupMembers` | setup helpers | `POST /api/members` then `POST /api/auth/login`; a leftover found by signing in, its loans returned, `DELETE /api/members/{id}` | `support/api-client/setup/members.ts` |
| `seedBooks`, `cleanupBooks`, `seeded` | setup helpers | `POST /api/books`; `GET /api/books?q=<title>` with the same ISBN, `DELETE /api/books/{id}`; a seeded book by title | `support/api-client/setup/books.ts` |
| `setUpLoans`, `listLoans` | setup helpers | `POST /api/loans`, then renew, `/api/test/loans/{id}/age` and return as the data says; `GET /api/loans`, every page | `support/api-client/setup/loans.ts` |
| `expectContract` | contract check | the operation's documented responses in `openapi.json` | `support/api-client/schema.ts` |

### Not automated here
| Case | Tag | Reason / where it belongs |
|---|---|---|
| Non-functional: catalog search under 300 ms at the 95th percentile with 50 members | [API] | a load test, apart from the functional suites (Strategy 4): perf-k6 or perf-locust (`tests/load/`) <!-- REVIEW --> |
| Non-functional: borrowing, renewing and returning under 500 ms at the 95th percentile | [API] | the same load test <!-- REVIEW --> |
| Borrow: a signed-in member can borrow a book from the catalog | [E2E] | e2e-cypress: `cypress/e2e/` |
| Borrow: a signed-in member can borrow a book from its page | [E2E] | e2e-cypress |
| Borrow: the catalog shows why a borrow is refused | [E2E] | e2e-cypress |
| Borrow: a librarian can't borrow from the catalog or a book's page | [E2E-COSTLY] | e2e-cypress |
| Availability: the catalog shows how many copies are on the shelf out of the total | [E2E] | e2e-cypress |
| Renew: a member can renew a loan from My loans | [E2E] | e2e-cypress |
| Renew: My loans shows why a renewal is refused | [E2E] | e2e-cypress |
| Return and fines: a member can return a book from My loans | [E2E] | e2e-cypress |
| Fines block: paying the fines lets a blocked member borrow again at once | [E2E] | e2e-cypress |
| My loans: lists the member's books on loan, earliest due date first | [E2E] | e2e-cypress |
| My loans: marks an overdue loan with the number of days late | [E2E] | e2e-cypress |
| Non-functional: the catalog and My loans meet the 'good' Core Web Vitals thresholds | [E2E] | perf-ui |
| Non-functional: borrow, renew, return and pay fines with the keyboard alone | [E2E] | e2e-cypress |
| Non-functional: the four pages pass an automated WCAG 2.2 AA scan | [E2E] | e2e-cypress |
| Borrow: due dates count 14 calendar days across month and year ends | [UNIT] | the existing unit tests (`test/unit/`) |
| Return and fines: days late count calendar days across month and year ends | [UNIT] | the existing unit tests |
| Non-functional: borrowing, renewing and returning work with a screen reader | [MANUAL] | a manual check |
| Non-functional: the keyboard focus is always visible | [MANUAL] | a manual check |

### Needs your review
- Framework: Cypress API specs next to the Playwright API suite (your answer). The two cover the same 29 cases, share no file, and each runs against an app of its own in CI. <!-- REVIEW -->
- Layout: `cypress/support/api-client/` instead of the reference's `cypress/support/api/` and `support/api.ts`, because `cypress/support/api.ts` is the UI suite's HTTP helper module, which its commands import as `../api`. <!-- REVIEW -->
- Command names: an `api` prefix (`apiPostLoan`, `apiGetLoans` …). Both suites declare their commands on the one global `Cypress.Chainable` that `cypress/tsconfig.json` checks, and the UI suite already declares `getLoans`, `deleteMember`, `getMe` and `postLogin` with other signatures: a second declaration would be an overload, and `Cypress.Commands.add` types a command by its last one. <!-- REVIEW -->
- HTTP layer: `apiRequest` stays the one function that calls `cy.request`. Its `expected` becomes optional: without it, the response is yielded whatever its status, which is what an API test needs; the UI suite always passes it. Setup calls pass `expected`, so a failed seed names the call and the API's error code, never the request's headers or body. <!-- REVIEW -->
- Base URL: `baseUrl` is `API_URL` with its trailing `/` removed, so every path keeps its leading `/` and the shared `apiRequest` works unchanged. No `expose` value; `BASE_URL` is not read. <!-- REVIEW -->
- Auth: the librarian sends `API_TOKEN_LIBRARIAN`; a member sends the bearer token `POST /api/auth/login` returned, kept in `request.ts` and never logged; `as: null` sends nothing. `cy.request` also sends the browser's cookies, and every sign-in sets the `sid` cookie, so a call without credentials clears the cookies first. `API_TOKEN_MEMBER` and `DEMO_LIBRARIAN_PASSWORD` are not read: every member is one of the spec's own, and the librarian uses its token. <!-- REVIEW -->
- Members: the mindmap's member-1 and member-2 become members of the spec's own (your answer). Emails are stable and unique to the spec, with no run-unique suffix: Cypress runs one spec at a time and CI gives the suite an app of its own. A member left by an aborted run is found by signing in with its email; its loans are returned, then it is deleted. <!-- REVIEW -->
- Books: each test uses books of its own, created in `before` with `POST /api/books` so that their copies are known, instead of the seeded books the mindmap's Test data (3) describes. ISBNs start with 979-103 (the seeded ones with 978, the Playwright suite's with 979-101); titles start with a token unique to the test (`API_CY_BORROW_2 …`). Leftovers with the same title and ISBN are deleted, after their members' loans are returned. <!-- REVIEW -->
- Loans: a test sets up the loans it starts from at its start (borrow, then renew, age, return as its data says), as the reference's tests create the records of their own; the UI suite seeds them in `before` because its pages must show them on load. <!-- REVIEW -->
- The suite never calls `POST /api/test/reset` (your answer). It needs the app started with `DEMO_TEST_MODE=1`, for `POST /api/test/loans/{id}/age`. <!-- REVIEW -->
- Simultaneous borrows (your answer): `apiPostLoansAtOnce` adds both members' tokens and hands both calls to the `sendAtOnce` task, which sends them with Node's `fetch` at once and returns statuses, headers and bodies. The task runs with `log: false`, because its argument carries the tokens; it is the one call that doesn't go through `cy.request`. The test checks the outcome (one 201, one 409 `NO_COPIES_AVAILABLE`, 0 on the shelf, one active loan); it can't force both requests to reach the server at the same instant. <!-- REVIEW -->
- Rule order (open question 1): each refusal test breaks exactly one rule, so the documented order never decides an expected code.
- Open question 4 and principle 10: the mindmap has no case for a librarian returning (allowed) or renewing (403 `FORBIDDEN`) a member's loan, nor for 401 on renew, return and fines. Auth is tested both ways for `POST /api/loans` (none: 401, a librarian: 403, a member: 201) and for another member (404) on `GET`, renew and return. Nothing was added; add cases to the mindmap if you want them. <!-- REVIEW -->
- 401 body: `openapi.json` documents the 401 without an error code; `src/app.js` sends `UNAUTHENTICATED` ("Sign in first."). The signed-out test asserts the status, the contract and that code. <!-- REVIEW -->
- Messages: every refusal whose message REQ-001 gives asserts it exactly (`LOAN_LIMIT_REACHED`, `ALREADY_BORROWED`, `NO_COPIES_AVAILABLE`, `RENEWAL_LIMIT_REACHED`, `LOAN_OVERDUE`, `FINES_UNPAID`). `MEMBERS_ONLY`, `UNAUTHENTICATED`, `LOAN_NOT_ACTIVE` and `LOAN_NOT_FOUND` have no message in REQ-001 or the mindmap, so those tests assert the code.
- Amounts: the API returns fines as JSON numbers (`0.5`, not `"0.50"`), so the data files hold numbers; refusal messages keep the 2-decimal text.
- Dates: "today" is the CI machine's UTC date (your answer to open question 7), and in CI the browser runs on the same machine as the app, so expected dates count from the browser's UTC date (`cypress/support/dates.ts`). A run that crosses midnight UTC can be one day off. <!-- REVIEW -->
- Preconditions: the fines tests read `GET /api/members/me/fines` before they act, and the renew and return tests check the due date their setup left, so a setup that went wrong fails as such. <!-- REVIEW -->

### Proposed (optional)
- None. The contract checks use `ajv` and `ajv-formats`, already in `package.json`.

### Test titles
`loans/01-borrow.cy.ts`: Loans - Borrow API
- 1 - borrows a book with a copy on the shelf: an active loan from today, due in 14 days, with 0 renewals and 1 left: 201, the contract, `Location`, the body, then the loan read back in `GET /api/loans`
- 2 - stops a member at 3 books on loan: the third borrow succeeds, the fourth is refused with LOAN_LIMIT_REACHED and not saved: 201, then 409 with the message; 3 loans listed, the fourth book's copies unchanged
- 3 - frees a place under the loan limit when a book is returned: the next borrow succeeds, 3 books on loan again: return one of 3, borrow a fourth (201), 3 listed
- 4 - refuses a second copy of a book the member has on loan with ALREADY_BORROWED: no second loan, same copies on the shelf: 3 copies, 2 on the shelf before and after the 409, one loan listed
- 5 - lets {another member borrow a copy of a book a member has on loan | a member borrow a book again after returning it}: the one-copy rule only counts the books on loan right now: 201 each
- 6 - refuses a borrow with NO_COPIES_AVAILABLE when another member has the only copy: no loan, still 0 on the shelf: 409 with the message
- 7 - refuses a borrow without credentials with 401: no loan, same copies on the shelf: 401 `UNAUTHENTICATED`, no loan for the book among every loan
- 8 - refuses a borrow by a librarian with MEMBERS_ONLY: no loan, same copies on the shelf: 403, no loan for the book

`loans/02-availability.cy.ts`: Loans - Availability API
- 1 - takes a copy off the shelf on a borrow and puts it back on the return, in the book and in the catalog search alike: 3, 2, 3 in `GET /api/books/{id}` and `GET /api/books?q=`
- 2 - gives the last copy to only one of two members borrowing it at the same time: one 201, one NO_COPIES_AVAILABLE, 0 on the shelf: both borrows sent together; exactly one active loan for the book, the winner's
- 3 - leaves a book out of available=true and lists it in available=false while its only copy is on loan, then lists it again after the return: the search is scoped to the test's two books, one with copies to spare, so each filter must exclude one; every row's `available` checked

`loans/03-renew.cy.ts`: Loans - Renew API
- 1 - renews a loan {borrowed 5 days ago, due in 9 days | on its due date}: due 14 days after its current due date, no renewals left: today + 23 / today + 14, read back
- 2 - refuses to renew a loan {that was already renewed once | 1 day past its due date} with {RENEWAL_LIMIT_REACHED | LOAN_OVERDUE}: due date and renewals left unchanged: 409 with the message, the loan read back as it was

`loans/04-return-and-fines.cy.ts`: Loans - Return and fines API
- 1 - returns a loan before its due date and another on its due date without a fine: returned today, fine 0, nothing owed
- 2 - adds a fine of 0.50 for each day late: {returned 1 day late, a fine of 0.50 | returned 3 days late, a fine of 1.50}, added to what the member owes
- 3 - caps the fine at 10.00 a loan: {returned 19 days late, a fine of 9.50 | returned 20 days late, a fine of 10.00 | returned 21 days late, still a fine of 10.00}
- 4 - counts a renewed loan's days late from its renewed due date: 2 days late is a fine of 1.00, not 8.00
- 5 - refuses to return a loan twice with LOAN_NOT_ACTIVE: one copy back on the shelf, one fine: 1 then 2 on the shelf, 1.50 owed after the 409

`loans/05-fines-block.cy.ts`: Loans - Fines block API
- 1 - lifts the block as soon as a member who owes 5.00 pays: paid 5.00, nothing owed, not blocked, and the next borrow succeeds
- 2 - refuses a borrow with FINES_UNPAID to a member who owes {exactly 5.00 | 7.50}, says how much, and saves no loan
- 3 - refuses a renewal with FINES_UNPAID to a member who owes 5.00: due date and renewals left unchanged
- 4 - still lets a member who owes 4.50 borrow and renew: 201, then 200 with the due date at today + 28
- 5 - adds up the fines of two returns 5 days late each to 5.00, which blocks the next borrow: owed 2.50 (not blocked), then 5.00 (blocked), then 403
- 6 - still lets a member who owes 5.00 return a book: its copy goes back on the shelf: 1 then 2 on the shelf

`loans/06-my-loans.cy.ts`: Loans - My loans API
- 1 - lists only the member's own books on loan, earliest due date first, without the returned loan: three loans borrowed in the opposite order of their due dates (today + 28, + 14, + 9), after a returned one; another member's loan left out; every row's `memberId` and status checked
- 2 - reports whether a loan {due today | 3 days past its due date} is overdue, and by how many days: false and 0, true and 3

`loans/07-loan-access.cy.ts`: Loans - Another member's loan API
- 1 - hides another member's loan: seeing, renewing and returning it answer 404 LOAN_NOT_FOUND, and the loan stays as it was: three refusals, then the owner reads the loan back unchanged
````

The skill then asked:

```
API plan
Does the plan look right? Confirming writes the files. Nothing is installed: every dependency the suite uses is already in package.json.

1. Looks good: write the files
2. Edit something: tell me what to change
```

Answer used: `Looks good`.

## Step 5: files written

In the skill's order (setup, data, the support layer, specs), so each import exists before anything
uses it. Nothing was installed: the suite uses only what `package.json` already has.

- `package.json` (edited): scripts `cy:api:open` and `cy:api:run`
- `cypress.api.config.ts`
- `cypress/tsconfig.json` (edited): `../cypress.api.config.ts` in `include`
- `cypress/support/api.ts` (edited): `expected` optional in `apiRequest`; the header comment
- `cypress/fixtures/api/loans/01-borrow.json`, `02-availability.json`, `03-renew.json`,
  `04-return-and-fines.json`, `05-fines-block.json`, `06-my-loans.json`, `07-loan-access.json`
- `cypress/support/api-client/types.ts`, `request.ts`, `schema.ts`, `index.ts`
- `cypress/support/api-client/commands/accounts.ts`, `books.ts`, `loans.ts`, `fines.ts`,
  `test-hooks.ts`
- `cypress/support/api-client/setup/members.ts`, `books.ts`, `loans.ts`
- `cypress/api/loans/01-borrow.cy.ts`, `02-availability.cy.ts`, `03-renew.cy.ts`,
  `04-return-and-fines.cy.ts`, `05-fines-block.cy.ts`, `06-my-loans.cy.ts`, `07-loan-access.cy.ts`

## Step 6: verify

`npx --no-install tsc --noEmit -p cypress/tsconfig.json` needs the dependencies, so it runs in CI,
before the suite. The repo has no linter. These checks ran where the example was generated:

- Type check: TypeScript 7.0.2, the version `package.json` pins (its macOS compiler, from the npm
  registry mirror), checked a copy of the project's `cypress/tsconfig.json` in a scratch folder,
  against Cypress 16.5.1's type definitions (the 16.5.0 package, with `cypress.d.ts` and
  `experimental-driver.d.ts` from the `v16.5.1` tag; the other type files are identical),
  `@types/node` 26.6.11 (26.6.12 had not reached the mirror), ajv 8.20.0 and ajv-formats 3.0.1. The
  first run found one error the skill had introduced: a response type with only optional properties
  in `schema.ts` (TS2322), fixed by typing `description`, which OpenAPI requires on every response.
  Then no errors in 47 files, the UI suite's included. A copy with three planted errors (a wrong
  fixture key, a misspelled command, a wrong option) failed with exactly those three.
- The root `tsconfig.json` still compiles only `test/e2e`, `test/api` and `playwright.config.ts`, and
  `cypress.config.ts` still matches only `cypress/e2e/**/*.cy.ts`: `cy:run` runs the UI specs alone.
- Each spec ran as written, its types stripped by Node, on a small stand-in for Cypress: the command
  queue with Cypress's subject rules, custom commands, `cy.env`, `cy.task`, `cy.clearAllCookies`,
  `cy.request` with the browser's cookie jar, test isolation, Mocha's hooks and chai 4.5.0. It loaded
  the real support file and `cypress.api.config.ts` (its `baseUrl`, reporter and `sendAtOnce` task),
  and called the app in-process with the unit tests' helper. 35 of 35 tests passed in file order;
  again with each test alone; with each spec's tests shuffled; twice on one app; after a faked aborted
  run that had left 56 books, 28 loans and 38 members behind, all removed by the next run's `before`
  hooks; and with today set to 2026-12-30, 2026-12-31, 2027-01-01, 2027-02-27, 2028-02-28, 2028-02-29
  and 2027-03-14. Every run left no test book, loan or member. No password or token appeared in a
  failure message or a log line, and every call that carried one went out unlogged, with
  `failOnStatusCode: false`.
- Planted bugs: 14 one-line bugs, planted one at a time in a copy of the app. Each one failed exactly
  the tests expected: no fine cap (return and fines 3, 21 days late), the block only above 5.00
  (fines block 2 at 5.00, 3 and 5), renewal counted from today (renew 1 and 2, return and fines 4,
  fines block 4, my loans 1), renewal allowed 1 day late (renew 2), the available filter inverted
  (availability 3), an await between the copy check and the new loan (availability 2: both borrows
  got 201), other members' loans visible (loan access 1), another limit message (borrow 2), loans
  listed by id (my loans 1), a second return accepted (return and fines 5), no `Location` header
  (borrow 1), staff allowed to borrow (borrow 8), the same book twice (borrow 4). An extra field on
  every loan failed the contract in 21 tests. The first round showed a gap: with staff allowed to
  borrow, test 8 failed as it should, but the `after` hook could not delete the book the librarian
  now had on loan (409 `BOOK_ON_LOAN`), which would have broken a rerun on the same app.
  `cleanupBooks` now returns any copy still out (the librarian may return any loan) before it deletes
  the book; the round passed after that.
- `npm run test:unit`: 35 tests, all passed.

Then the skill asked before running the specs:

```
Run the new specs?
They create and delete members, books and loans in the CI environment (the API at http://127.0.0.1:3000), and need the app started with DEMO_TEST_MODE=1, API_URL, and DEMO_MEMBER_PASSWORD and API_TOKEN_LIBRARIAN in cypress.env.json or CYPRESS_* variables.

1. Run them now: npx --no-install cypress run --config-file cypress.api.config.ts --browser chrome
2. Not now
```

Answer used: `Not now`. The app can't run where this example was generated, so GitHub Actions runs
the suite.

## Step 7: report

```
Wrote the Cypress API suite for REQ-001 - Borrow, renew and return books (Cypress 16.5.1, TypeScript): 35 tests in 7 specs, covering 29 [API] cases.

Files
- package.json: scripts cy:api:open and cy:api:run.
- cypress.api.config.ts: baseUrl from API_URL, cypress/api/**/*.cy.ts, its support file, no screenshots, the JUnit reporter in CI (cypress/results/api/junit-[hash].xml), the sendAtOnce task for borrows sent at the same time.
- cypress/tsconfig.json: the API config in the type check. cypress.config.ts is unchanged, so cy:run still runs the UI specs alone.
- cypress/support/api.ts: apiRequest's expected is optional, so the API commands get every response as it is; the UI suite always passes it.
- cypress/fixtures/api/loans/: one data file per spec; members, books as full payloads, each test's loans and expected values.
- cypress/support/api-client/: the support file, request.ts (send, sendAtOnce, the members' tokens), types.ts, schema.ts (expectContract against openapi.json with ajv), commands/ (16 commands in 5 domains), setup/ (members, books and loans; the cleanup returns every loan still out before it deletes a book).
- cypress/api/loans/01-borrow … 07-loan-access.cy.ts: 9, 3, 4, 8, 7, 3 and 1 tests.

Endpoints covered: POST and GET /api/loans, GET /api/loans/{id}, its renew and return, GET /api/members/me/fines and its pay, GET /api/books and /api/books/{id}; setup only: books, members, sign-in and the age hook. Every endpoint in the mindmap is in openapi.json.

Verification
- Type check: TypeScript 7.0.2 against Cypress 16.5.1's types, in a scratch copy: no errors in 47 files (UI suite included). Run npx --no-install tsc --noEmit -p cypress/tsconfig.json first in CI.
- Lint: the repo has no linter.
- Tests: not run (you chose Not now). The specs ran as written on a stand-in for Cypress against the app in-process: 35 of 35 passed in order, alone, shuffled, twice, after a faked aborted run and on seven month, year and leap-day edges; 14 planted app bugs each failed exactly the tests expected.

Not automated here
- 2 [API] response-time cases: a load test (perf-k6 or perf-locust).
- 13 [E2E] and 1 [E2E-COSTLY] cases: e2e-cypress (cypress/e2e/); Core Web Vitals: perf-ui.
- 2 [UNIT] cases: the existing unit tests. 2 [MANUAL] cases: screen reader and visible focus.

Principles and existing tests: nothing in the UI suite breaks them for API use. Its commands fail on unexpected statuses and yield bodies, which is right for UI setup; the API suite reuses its apiRequest instead of those commands.
Newer Cypress APIs an upgrade would unlock: none. 16.5.1 is the version this skill targets.
Still marked REVIEW: the points of the preview. The simultaneous borrows matter most: they go out from Node through a task, the one call that skips cy.request.

Next steps:
- CI: npm install, npx --no-install cypress verify, start the app with DEMO_TEST_MODE=1 and API_URL set, then npx --no-install tsc --noEmit -p cypress/tsconfig.json and npx --no-install cypress run --config-file cypress.api.config.ts --browser chrome, with CYPRESS_DEMO_MEMBER_PASSWORD and CYPRESS_API_TOKEN_LIBRARIAN set.
- bug-report: any failure that shows the app contradicting REQ-001 or openapi.json.
```
