# Transcript: e2e-selenium (Java)

What running the skill on the REQ-001 mindmap looks like inside the Demo Library project
(`examples/demo-app/` is the project root, so paths below are relative to it). The output is the
Maven project in [selenium-java/](../demo-app/selenium-java/). Another team member writes the Python
version in `selenium-python/` at the same time.

## Prompt

```
/qa:e2e-selenium docs/qa/req-001/req-001-mindmap.txt — in Java, in a selenium-java/ folder (another team member is writing the Python version in selenium-python/)
```

## Step 0: settings and stack

- No `.qa-skills.yml` in the project. The prompt sets the language (Java) and the folder
  (`selenium-java/`). Everything else comes from discovery.
- Binding: there is no `pom.xml`, `build.gradle(.kts)` or `.java` file anywhere in the project.
  Selenium appears only in `selenium-python/pyproject.toml`, which is the Python suite another team
  member is writing. `package.json` has `@playwright/test` 1.66.0 and `@axe-core/playwright`, and
  `playwright.config.ts` runs `test/e2e/`.
- Installed version: none for Java, so this is a greenfield setup on Selenium 4.54.0, the release the
  skill's references are written for. No newer API is left to unlock.
- Browser: local Chrome. There is no Grid anywhere: no `SELENIUM_REMOTE_URL`, no `RemoteWebDriver`,
  no `docker-compose*.yml`.
- App and environment: `README.md` and `.env.example` give the address (http://127.0.0.1:3000) and
  the variables (`DEMO_MEMBER_PASSWORD`, `DEMO_LIBRARIAN_PASSWORD`, `API_TOKEN_LIBRARIAN`,
  `API_TOKEN_MEMBER`, `DEMO_TEST_MODE`). The mindmap's Environments branch says `CI`, and
  `playwright.config.ts` notes that CI starts the app with `DEMO_TEST_MODE=1` and exports `BASE_URL`.

The project already has another UI framework and no Java tests, so the skill asked before planning:

```
Selenium setup
This project has Playwright tests (playwright.config.ts, test/e2e/) and Python Selenium tests in selenium-python/, but no Java UI tests. e2e-playwright writes Playwright tests. Set up the default Java architecture (Maven, JUnit 6, AssertJ, Jackson 3, Selenium 4.54.0) in selenium-java/?

1. Set it up in selenium-java/ (Recommended): you asked for Java
2. Use e2e-playwright instead
3. Type something else
```

Answer used: `1. Set it up in selenium-java/`.

## Step 1: conventions profile

- No Java tests exist, so the profile is the default from `references/java.md`.
- No testing guide: no `CONTRIBUTING*`, `docs/**/test*`, `**/e2e/**/README*`, `CLAUDE.md` or
  `AGENTS.md`.
- Read for hooks:
  - `src/views.js` and `public/app.js`: every element the tests touch has a `data-testid`. Actions
    call the API and either reload the page (success) or show the reason in `[data-testid="alert"]`.
  - `src/app.js` and `openapi.json`: the routes, the error codes, the `sid` session cookie and the
    test hooks.
  - `README.md`: the accounts and test mode.
- Not mirrored: `test/e2e/` (Playwright, TypeScript) and `selenium-python/` (another binding).

## Step 2: scope

- `docs/qa/req-001/req-001-mindmap.txt`, read in full: 49 cases, tagged [E2E] 13 · [API] 31 ·
  [E2E-COSTLY] 1 · [UNIT] 2 · [MANUAL] 2.
- Every [E2E] case is in scope. Two of the 13 can't be proven by a functional Selenium test: the
  Core Web Vitals case (Strategy 4 measures performance apart from the functional suites) and the
  automated WCAG scan, which needs a scan engine. The [E2E-COSTLY] case needs an answer.
- `docs/requirements/REQ-001-borrow-renew-return.md` gives the behaviour and the messages, and the
  views show how each behaviour looks on screen. The mindmap's open questions that the tests touch
  are answered by the app's code. The skill asked to confirm those answers, together with the
  other decisions:

```
[E2E-COSTLY] case
"Verify a librarian can't borrow from the catalog or a book's page" is tagged [E2E-COSTLY]: automatable, but the mindmap rates its cost above its value. Include it?

1. Leave it out (Recommended): nothing happens on screen, and the [API] case "Verify a librarian can't borrow a book" proves the rule
2. Include it: sign in as the librarian, check that the catalog and the book's page show no Borrow button and that the availability does not change
```

```
Test data
The mindmap resets all data before each test (POST /api/test/reset) and uses the seeded members. These test classes run in parallel, and a reset wipes the data of every test running at that moment. How should each test get its data?

1. Each test creates a member of its own (the librarian's POST /api/members, password from DEMO_MEMBER_PASSWORD), uses seeded books no other test here touches, ages loans with POST /api/test/loans/{id}/age, and never resets (Recommended)
2. Run the test classes one at a time and reset before each test
3. Type something else
```

```
Open questions
The mindmap leaves 8 questions open. The app's code answers the ones these tests touch, and the tests will assert that behaviour. Is it the intended one?
- 1: when several rules refuse a borrow, they are checked in the order openapi.json documents (staff, fines, loan limit, same book, availability)
- 2: Borrow is disabled when no copy is on the shelf
- 3: visitors see "Sign in to borrow"; librarians see no Borrow button
- 4: librarians may return any loan, but not renew one
- 6: My loans shows the unpaid fines and "Pay fines"

1. Yes, that is the intended behaviour (Recommended)
2. No: tell me what differs
```

```
Accessibility scan
"Verify the catalog, a book's page, My loans and the sign-in page pass an automated WCAG 2.2 AA scan" needs a scan engine, and the Java side has none. Add com.deque.html.axe-core:selenium (axe-core for Selenium) as a test dependency?

1. Add it
2. Don't add it: list the case as not automated
```

Answers used:

- [E2E-COSTLY] case: `1. Leave it out`.
- Test data: `1. Each test creates a member of its own`. POST /api/test/reset is never called.
- Open questions: `1. Yes, that is the intended behaviour`.
- Accessibility scan: `2. Don't add it`. The scan is skipped and flagged.

## Step 4: preview

````
## E2E plan — REQ-001 - Borrow, renew and return books   (Selenium 4.54.0, new; Java 25 + JUnit 6.1.3)

### Conventions detected
| Aspect | Profile |
|---|---|
| Layout and naming | default: a Maven project in `selenium-java/`; tests in `src/test/java/com/example/library/e2e/<area>/<Theme>Test.java`, data in `src/test/resources/e2e/<area>/<theme>.json` |
| Names | default: `@DisplayName("<N> - <behaviour>")`, numbered from 1 to match `scenarios.itN`; camelCase method names; `@Tag("e2e")` |
| Driver lifecycle | default: `BrowserExtension` starts a fresh Chrome for each test (`--headless=new` unless `HEADLESS=false`), takes a screenshot when a test fails and always quits; `RemoteWebDriver` only when `SELENIUM_REMOTE_URL` is set (no Grid in the repo) |
| Test data | default: one JSON file per test class: `scope` (shared values) and `scenarios.itN` (one test's values, with its `seed`: the payloads sent as they are), read with Jackson 3 |
| Setup and cleanup | from openapi.json: the librarian creates each test's member (`POST /api/members`); loans through `POST /api/loans`, `/renew`, `/return`; overdue loans through `POST /api/test/loans/{id}/age` (test mode). Cleanup returns the member's books and deletes it (`DELETE /api/members/{id}`) |
| Auth | API login (`POST /api/auth/login`) once per member; its `sid` session cookie is added to the browser. Roles `member` and `librarian`; credentials only from environment variables |
| Locators | `data-testid`, from src/views.js, on every element the tests touch; the keyboard check selects links and buttons by element type |
| Abstractions | default: page objects with `By` constants (`CatalogPage`, `BookPage`, `MyLoansPage`) and a `Messages` component |
| Waits | default: explicit `WebDriverWait` (10 s) only, no implicit wait |
| Assertions | default: AssertJ |
| BDD layer | none |
| Verification | default: `mvn -q test-compile`; run with `mvn test -Dgroups=e2e`; no lint configured |

Not mirrored: the Playwright suite in `test/e2e/` (another framework) and the Python suite in `selenium-python/` (another binding).
APIs: the 4.54 forms in every new file: Selenium Manager (no driver manager), `--headless=new`, `Duration` waits, `getDomAttribute`, `By` constants (no `@FindBy`), `quit()` in the extension. Nothing beta (no BiDi) and no CDP.

### Cases → tests
| # | Case (from scope source) | Test class / module | Test | New / Extends |
|---|---|---|---|---|
| 1 | [E2E] Verify a signed-in member can borrow a book from the catalog | `loans/BorrowingTest` | 1 - borrows a book from the catalog: it appears in My loans and the catalog shows one copy fewer | New |
| 2 | [E2E] Verify a signed-in member can borrow a book from its page | `loans/BorrowingTest` | 2 - borrows a book from its page: it appears in My loans and the page shows one copy fewer | New |
| 3 | [E2E] Verify the catalog shows how many copies are on the shelf out of the total | `loans/AvailabilityTest` | 1 - shows the copies on the shelf out of the total for every book in the catalog (result 1) | New |
| 3 | (same case) | `loans/AvailabilityTest` | 2 - shows one copy fewer while a copy is on loan, and the copy back once it is returned (results 2 and 3) | New |
| 4 | [E2E] Verify a member can renew a loan from My loans | `loans/RenewingTest` | 1 - renews a loan from My loans: due 14 days after the previous due date, with no renewal left | New |
| 5 | [E2E] Verify a member can return a book from My loans | `loans/ReturningTest` | 1 - returns a book from My loans: it leaves the list and its copy is back on the shelf | New |
| 6 | [E2E] Verify paying the fines lets a blocked member borrow again at once | `loans/FinesTest` | 1 - lets a member who owes 5.00 borrow again as soon as the fines are paid | New |
| 7 | [E2E] Verify My loans lists the member's books on loan, earliest due date first | `loans/MyLoansTest` | 1 - lists the member's books on loan earliest due date first, with the due date and renewals left | New |
| 8 | [E2E] Verify My loans marks an overdue loan with the number of days late | `loans/MyLoansTest` | 2 - marks a loan 3 days past its due date as overdue by 3 days, and not a loan due today | New |
| 9 | [E2E] Verify the catalog shows why a borrow is refused | `loans/BorrowingTest` | 3 - refuses {case} with the reason, and adds no loan (2 rows: results 1, 2 and 4) | New |
| 9 | (same case) | `loans/BorrowingTest` | 4 - refuses the last copy once another member has taken it, with the reason, and adds no loan (results 3 and 4) <!-- REVIEW --> | New |
| 10 | [E2E] Verify My loans shows why a renewal is refused | `loans/RenewingTest` | 2 - refuses a second renewal with the reason, and keeps the due date and renewals left (results 1 and 3) | New |
| 10 | (same case) | `loans/RenewingTest` | 3 - refuses to renew a loan 1 day past its due date with the reason, and keeps the due date and renewals left (results 2 and 3) | New |
| 11 | [E2E] Verify a member can borrow, renew, return and pay fines with the keyboard alone | `accessibility/KeyboardTest` | 1 - reaches every link and button on {page} with Tab and Shift+Tab, and never traps the focus (3 rows: results 1 and 3) | New |
| 11 | (same case) | `accessibility/KeyboardTest` | 2 - borrows / 3 - renews / 4 - returns / 5 - pays the fines, each with the Enter or the Space key (result 2) | New |

### Files
| File | New / Edit | What changes |
|---|---|---|
| `selenium-java/pom.xml` | New | Maven build: Java 25, Selenium, JUnit (BOM), AssertJ, Jackson, Surefire |
| `selenium-java/.gitignore` | New | `target/` (reports and failure screenshots) |
| `selenium-java/src/test/resources/junit-platform.properties` | New | Test classes in parallel; the tests of one class one after another |
| `selenium-java/src/test/resources/e2e/loans/borrowing.json` | New | Data for `BorrowingTest` |
| `selenium-java/src/test/resources/e2e/loans/availability.json` | New | Data for `AvailabilityTest` |
| `selenium-java/src/test/resources/e2e/loans/renewing.json` | New | Data for `RenewingTest` |
| `selenium-java/src/test/resources/e2e/loans/returning.json` | New | Data for `ReturningTest` |
| `selenium-java/src/test/resources/e2e/loans/fines.json` | New | Data for `FinesTest` |
| `selenium-java/src/test/resources/e2e/loans/my-loans.json` | New | Data for `MyLoansTest` |
| `selenium-java/src/test/resources/e2e/accessibility/keyboard.json` | New | Data for `KeyboardTest` |
| `selenium-java/src/test/java/com/example/library/e2e/support/…` | New | 16 support classes (next table) |
| `selenium-java/src/test/java/com/example/library/e2e/loans/BorrowingTest.java` | New | 4 tests |
| `selenium-java/src/test/java/com/example/library/e2e/loans/AvailabilityTest.java` | New | 2 tests |
| `selenium-java/src/test/java/com/example/library/e2e/loans/RenewingTest.java` | New | 3 tests |
| `selenium-java/src/test/java/com/example/library/e2e/loans/ReturningTest.java` | New | 1 test |
| `selenium-java/src/test/java/com/example/library/e2e/loans/FinesTest.java` | New | 1 test |
| `selenium-java/src/test/java/com/example/library/e2e/loans/MyLoansTest.java` | New | 2 tests |
| `selenium-java/src/test/java/com/example/library/e2e/accessibility/KeyboardTest.java` | New | 5 tests |

### Page objects and helpers to add
| Name | Kind | Purpose | File |
|---|---|---|---|
| `BrowserExtension` | JUnit extension | A fresh Chrome per test, injected as `WebDriver`; screenshot on failure; quit | `support/BrowserExtension.java` |
| `Env` | Helper | Required and optional environment variables; `BASE_URL` | `support/Env.java` |
| `Waits` | Helper | Explicit waits; "wait for this text, return the actual one" | `support/Waits.java` |
| `TestData` | Helper | Loads a class's JSON data file | `support/TestData.java` |
| `Keyboard` | Helper | Tab, Shift+Tab, Enter, Space; walks a page and reports the links and buttons it never reached and where the focus got stuck | `support/Keyboard.java` |
| `TestMembers`, `TestMember` | Fixture | Creates a test's member through the API (deleting a leftover with the same email first), signs it in, returns its books and deletes it after the test | `support/TestMembers.java`, `support/TestMember.java` |
| `ApiClient` | API helper | JSON over the JDK HttpClient against `BASE_URL`, with no token, the librarian's token or a member's | `support/api/ApiClient.java` |
| `Sessions` | API helper | `postLogin`, `postLoginIfExists`; adds the `sid` cookie to the browser | `support/api/Sessions.java` |
| `MembersApi` | API helper | `postMember`, `deleteMember` (librarian) | `support/api/MembersApi.java` |
| `LoansApi` | API helper | `postLoan`, `postRenewal`, `postReturn`, `getLoanIds`, `postLoanAge` (test hook) | `support/api/LoansApi.java` |
| `BooksApi` | API helper | `getCopiesById` (GET /api/books, every page) | `support/api/BooksApi.java` |
| `CatalogPage` | Page object | Search, a book's availability, Borrow, the availability of every book (page by page with Next) | `support/pages/CatalogPage.java` |
| `BookPage` | Page object | Availability, Borrow by click or by key | `support/pages/BookPage.java` |
| `MyLoansPage` | Page object | Today's date, fines, Pay fines, the loan rows, Renew and Return by click or by key | `support/pages/MyLoansPage.java` |
| `Messages` | Page component | The alert where every page shows why an action was refused | `support/pages/Messages.java` |

### Not automated here
| Case | Tag | Reason / where it belongs |
|---|---|---|
| Verify a librarian can't borrow from the catalog or a book's page | E2E-COSTLY | Left out, as you chose: nothing happens on screen, and the [API] case "a librarian can't borrow a book" proves the rule |
| Verify the catalog and My loans pages meet the 'good' Core Web Vitals thresholds on a desktop browser | E2E | A performance measurement, which Strategy 4 keeps apart from the functional suites: `perf-ui` |
| Verify the catalog, a book's page, My loans and the sign-in page pass an automated WCAG 2.2 AA scan | E2E | Needs a scan engine (axe-core for Selenium), which you chose not to add <!-- REVIEW --> |
| Verify a member can borrow a book with a copy on the shelf | API | API test: `api-cypress` or `api-playwright` |
| Verify borrowing takes one copy off the shelf and returning puts it back | API | API test |
| Verify a renewal sets the due date 14 days after the current due date, not after today | API | API test |
| Verify a loan can be renewed on its due date | API | API test |
| Verify a return on or before the due date adds no fine | API | API test |
| Verify a late return adds a fine of 0.50 for each day late | API | API test |
| Verify paying the fines lifts the block at once | API | API test |
| Verify the member's loans are listed earliest due date first | API | API test |
| Verify a loan reports whether it is overdue and by how many days | API | API test |
| Verify the loan limit stops a member at 3 books on loan | API | API test |
| Verify returning a book frees a place under the loan limit | API | API test |
| Verify a member can't borrow a second copy of a book they have on loan | API | API test |
| Verify the one-copy rule only applies to a book the member has on loan right now | API | API test |
| Verify borrowing is refused when no copy is on the shelf | API | API test |
| Verify a signed-out visitor can't borrow a book | API | API test |
| Verify a librarian can't borrow a book | API | API test |
| Verify only one of two members borrowing the last copy at the same time gets it | API | API test |
| Verify the catalog's available filter follows the last copy being borrowed and returned | API | API test |
| Verify a loan can't be renewed a second time | API | API test |
| Verify an overdue loan can't be renewed | API | API test |
| Verify the fine stops at 10.00 per loan | API | API test |
| Verify a renewed loan's fine counts the days late from the renewed due date | API | API test |
| Verify a loan can't be returned twice | API | API test |
| Verify a member who owes 5.00 or more can't borrow | API | API test |
| Verify a member who owes 5.00 or more can't renew | API | API test |
| Verify a member who owes 4.50 can still borrow and renew | API | API test |
| Verify fines from several late returns add up toward the block | API | API test |
| Verify a member who owes 5.00 or more can still return a book | API | API test |
| Verify a member can't see, renew or return another member's loan | API | API test |
| Verify catalog search answers in under 300 ms at the 95th percentile with 50 members searching at the same time | API | Load test: `perf-k6` or `perf-locust` |
| Verify borrowing, renewing and returning answer in under 500 ms at the 95th percentile with 50 members at the same time | API | Load test: `perf-k6` or `perf-locust` |
| Verify due dates count 14 calendar days across month and year ends | UNIT | Unit test in `test/unit` (Strategy 3) |
| Verify days late count calendar days across month and year ends | UNIT | Unit test in `test/unit` (Strategy 3) |
| Verify borrowing, renewing and returning work with a screen reader | MANUAL | Manual check (Strategy 4) |
| Verify the keyboard focus is always visible on the catalog, a book's page and My loans | MANUAL | Manual check (Strategy 4) |

### Needs your review
- <!-- REVIEW --> Case 9, result 3: the app disables Borrow when no copy is on the shelf (open question 2), so "No copies of this book are available right now." only appears when the last copy goes after the page has loaded. In test 4, another member takes the copy through the API between page load and click. A freshly loaded page shows a disabled button instead, and no case asks to check that.
- <!-- REVIEW --> Scope source vs these tests: Strategy 1 and Test data 6 reset the data before each test, and Test data 1 uses the seeded members. These tests run in parallel, so none of them resets anything or borrows as a seeded member. Each test creates its own member (stable email `selenium-java-<class>-<NN>@library.test`, password from `DEMO_MEMBER_PASSWORD`) and uses seeded books that no other test in this suite touches.
- <!-- REVIEW --> The suite needs an app instance of its own, in test mode (`DEMO_TEST_MODE=1`, no `DEMO_BUG`). The Playwright and Python suites borrow and add books too, so running them against the same app at the same time would change the counts these tests assert.
- <!-- REVIEW --> Case 3, result 1: "every book" means every card on every catalog page (Next until the last page). Each card must show "N of M available", where M is the copies GET /api/books reports and N is between 0 and M. Other test classes borrow at the same time, so the exact count is checked only for Winter Bridge, which no test borrows.
- <!-- REVIEW --> Case 11: "every link and button" means every `a[href]` and every enabled `button` on the page. Form fields are tabbed past but not counted, and disabled Borrow buttons can't take the focus. Each action is proven with one key: Enter for borrow and return, Space for renew and Pay fines.
- <!-- REVIEW --> Dates: expected due dates are counted from the "Today is" date that My loans shows (the app's clock, UTC), not from the test machine's clock (open question 7).
- <!-- REVIEW --> Leftovers from an aborted run: the API can't find a member by email, so the setup first signs in with the member's email. If that works, it returns that member's books and deletes it before creating it again.
- <!-- REVIEW --> Rule 8 doesn't mention fines on My loans, but the app shows them there with "Pay fines" (open question 6). The Fines block test and keyboard test 5 pay from there.
- <!-- REVIEW --> Java package `com.example.library.e2e` and Maven coordinates `com.example.library:demo-library-selenium-java` were chosen here, because the project has no Java code to take them from.

### Test names
`loans/BorrowingTest` — Loans - Borrowing
- 1 - borrows a book from the catalog: it appears in My loans and the catalog shows one copy fewer — Lantern Map, 3 of 3 then 2 of 3; due today + 14 with 1 renewal left
- 2 - borrows a book from its page: it appears in My loans and the page shows one copy fewer — Golden Archive, 2 of 2 then 1 of 2; due today + 14
- 3 - refuses {case} with the reason, and adds no loan — a fourth book while 3 are on loan; a second copy of a book already on loan
- 4 - refuses the last copy once another member has taken it, with the reason, and adds no loan — Glass Atlas, 1 copy

`loans/AvailabilityTest` — Loans - Availability
- 1 - shows the copies on the shelf out of the total for every book in the catalog — all 6 pages; Winter Bridge shows 3 of 3 available
- 2 - shows one copy fewer while a copy is on loan, and the copy back once it is returned — Hollow Map on the catalog and on its page

`loans/RenewingTest` — Loans - Renewing
- 1 - renews a loan from My loans: due 14 days after the previous due date, with no renewal left
- 2 - refuses a second renewal with the reason, and keeps the due date and renewals left
- 3 - refuses to renew a loan 1 day past its due date with the reason, and keeps the due date and renewals left

`loans/ReturningTest` — Loans - Returning
- 1 - returns a book from My loans: it leaves the list and its copy is back on the shelf — Painted Bridge, 1 of 2 then 2 of 2

`loans/FinesTest` — Loans - Fines block
- 1 - lets a member who owes 5.00 borrow again as soon as the fines are paid — refused with "Pay your fines first: you owe 5.00.", pays, borrows

`loans/MyLoansTest` — Loans - My loans
- 1 - lists the member's books on loan earliest due date first, with the due date and renewals left — due in 9, 14 and 28 days (the last one renewed)
- 2 - marks a loan 3 days past its due date as overdue by 3 days, and not a loan due today

`accessibility/KeyboardTest` — Accessibility - Keyboard
- 1 - reaches every link and button on {page} with Tab and Shift+Tab, and never traps the focus — the catalog, a book's page, My loans
- 2 - borrows a book from its page with the Enter key
- 3 - renews a loan from My loans with the Space key
- 4 - returns a book from My loans with the Enter key
- 5 - pays the fines from My loans with the Space key

### Setup
- `selenium-java/pom.xml`: `maven.compiler.release` 25; test dependencies `org.seleniumhq.selenium:selenium-java:4.54.0`, `org.junit.jupiter:junit-jupiter` through `org.junit:junit-bom:6.1.3`, `org.assertj:assertj-core:3.27.7`, `tools.jackson.core:jackson-databind:3.3.0`; plugin `maven-surefire-plugin:3.6.1`. No driver manager: Selenium Manager finds Chrome and its driver.
- `selenium-java/src/test/resources/junit-platform.properties`: test classes in parallel, the tests of one class one after another.
- `selenium-java/.gitignore`: `target/`.
- Environment: `BASE_URL`, `API_TOKEN_LIBRARIAN` and `DEMO_MEMBER_PASSWORD` (required); `HEADLESS`, `SELENIUM_REMOTE_URL` (optional). The app runs with `DEMO_TEST_MODE=1`.
````

```
Plan
Write these files?

1. Looks good: write the files
2. Edit something: change the plan and show it again
```

Answer used: `1. Looks good`.

## Step 5: files written

In order: setup, data, support layer, tests. All paths are under `selenium-java/`.

- Setup: `pom.xml`, `.gitignore`, `src/test/resources/junit-platform.properties`
- Data (`src/test/resources/e2e/`): `loans/borrowing.json`, `loans/availability.json`,
  `loans/renewing.json`, `loans/returning.json`, `loans/fines.json`, `loans/my-loans.json`,
  `accessibility/keyboard.json`
- Support (`src/test/java/com/example/library/e2e/support/`): `BrowserExtension.java`, `Env.java`,
  `Waits.java`, `TestData.java`, `Keyboard.java`, `TestMember.java`, `TestMembers.java`,
  `api/ApiClient.java`, `api/Sessions.java`, `api/MembersApi.java`, `api/LoansApi.java`,
  `api/BooksApi.java`, `pages/CatalogPage.java`, `pages/BookPage.java`, `pages/MyLoansPage.java`,
  `pages/Messages.java`
- Tests (`src/test/java/com/example/library/e2e/`): `loans/BorrowingTest.java`,
  `loans/AvailabilityTest.java`, `loans/RenewingTest.java`, `loans/ReturningTest.java`,
  `loans/FinesTest.java`, `loans/MyLoansTest.java`, `accessibility/KeyboardTest.java`

## Step 6: verify

`mvn -q test-compile` could not run on the machine that generated the tests: it has no JDK and
can't reach Maven Central. GitHub Actions compiles and runs the suite. The checks that did run here:

- Every JSON data file parses, and `pom.xml` is well-formed XML.
- Every type used in the 23 Java files is imported, declared in the same package, or in
  `java.lang`. There are no unused imports, braces balance, and each package matches its folder.
- All 140 data-file reads in the tests (`DATA.at(...)`, `itN.at(...)`, `itN.required(...)`, the
  parameterized rows) resolve in the class's data file.
- All 19 test ids the page objects use exist in `src/views.js`.
- Each test's books exist in `data/books.json` with the same title. Every expected "N of M available"
  matches the book's copies. No book is used by two tests or by the Playwright and Python suites, and
  no email is used twice.

```
Run the tests
The new tests need the app running in test mode, Chrome, and BASE_URL, API_TOKEN_LIBRARIAN and DEMO_MEMBER_PASSWORD. Run them now (18 tests, 21 runs)?

1. Run them
2. Not now
```

Answer used: `2. Not now`. This machine can't start the app or a browser, so the
[examples workflow](../../.github/workflows/examples.yml) runs them in CI.

## Step 7: report

```
Files: 33 created in selenium-java/ (3 setup, 7 data files, 16 support classes, 7 test classes; 18 tests, 21 runs).

Checks: compile, collection and run not done here (no JDK, no Maven Central, no app or browser on this machine): GitHub Actions does them. Static checks passed: imports, data keys, test ids, JSON, POM.

Not automated: [E2E-COSTLY] librarian case (left out); Core Web Vitals (perf-ui); WCAG 2.2 AA scan (the axe-core dependency was declined); 31 [API] cases (api-playwright, or perf-k6 / perf-locust for the two load cases); 2 [UNIT]; 2 [MANUAL].

Test ids the app should expose: none; every element the tests touch has one.
Problems in existing tests: none (no Java tests existed).
Newer Selenium APIs an upgrade would unlock: none; 4.54.0 is the current release.

Still marked <!-- REVIEW -->: the last-copy refusal through a stale page; no reset and a member per test; an app instance of its own; "every book" and "every link and button"; dates from the page; leftover cleanup by sign-in; fines on My loans; the WCAG scan; the package name.
```
