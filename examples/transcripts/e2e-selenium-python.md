# Transcript: e2e-selenium (Python)

What running the skill on the REQ-001 mindmap looks like inside the Demo Library project
(`examples/demo-app/` is the project root, so paths below are relative to it). The suite it wrote is
in [selenium-python/](../demo-app/selenium-python/). Another team member writes the Java version in
`selenium-java/`, a separate example.

## Prompt

```
/qa:e2e-selenium docs/qa/req-001/req-001-mindmap.txt — in Python, in a selenium-python/ folder (another team member is writing the Java version in selenium-java/)
```

## Step 0: settings and stack

- From the message: Python, in a new `selenium-python/` folder. The Java suite is someone else's work,
  so the skill leaves `selenium-java/` alone.
- No `.qa-skills.yml` in the project, so nothing is pinned.
- Binding: no Selenium anywhere. `package.json` has no `selenium-webdriver`, and there is no
  `pom.xml`, `build.gradle`, `pyproject.toml`, `requirements*.txt`, `setup.cfg`, `Pipfile`,
  `*.csproj` or `Gemfile`.
- Other UI frameworks: the project also has a Playwright suite (`playwright.config.ts`, specs in
  `test/e2e/`). The skill would normally suggest `e2e-playwright`, but the prompt asks for Selenium
  explicitly, so it adds Selenium in its own folder and leaves the Playwright files alone.
- Test runner: no Python test matches `**/test_*.py` or `**/*_test.py`. The other tests are the unit
  tests (`test/unit/*.test.js`, Node's built-in test runner), the Playwright specs and a Locust load
  test (`tests/load/`), none of them Selenium. Python with no UI tests means a greenfield setup.
- Installed version: none. The default stack from the Python reference: selenium 4.54, pytest 9.2,
  requests 2.34, Python 3.11 or newer.
- Where the browser runs: no `SELENIUM_REMOTE_URL`, no Grid service in a `docker-compose*.yml`, no CI
  configuration in the project. Local Chrome, with `SELENIUM_REMOTE_URL` as the optional switch to a
  Grid.
- Found for setup and sign-in (`README.md`, `.env.example`, `openapi.json`, `src/app.js`): the
  accounts and roles, `POST /api/auth/login` (a token, and the `sid` cookie the pages read), the fixed
  tokens `API_TOKEN_LIBRARIAN` and `API_TOKEN_MEMBER`, `POST /api/members`, `POST` and
  `DELETE /api/books`, the loan endpoints, and the two test hooks behind `DEMO_TEST_MODE=1`. No
  variable for the app's URL: the README starts it on `http://127.0.0.1:3000`.

The skill asked three questions at once:

```
Environment
Which environment do the tests run against, and which variable holds its URL? The repo has no .qa-skills.yml and no E2E config; the README starts the app on http://127.0.0.1:3000.

1. Local: http://127.0.0.1:3000, read from BASE_URL
2. Type something else
```

Answer used (typed):

```
One environment, named CI: UI at http://127.0.0.1:3000. The app runs inside GitHub Actions on Ubuntu with Node 26, with Google Chrome available. CI exports BASE_URL=http://127.0.0.1:3000. No other environment exists. "Today" in the app is the CI machine's date, UTC.
```

```
Test data
The mindmap's test data uses the seeded accounts and POST /api/test/reset before each test. Do the tests run one at a time against the app, or in parallel?

1. One at a time: resetting before each test is safe
2. In parallel: each test makes the data it needs
3. Type something else
```

Answer used (typed):

```
Roles: member (default; member-1@library.test, member-2@library.test, member-3@library.test) and librarian (librarian@library.test). Credentials come only from environment variables, all set in CI: DEMO_MEMBER_PASSWORD (every seeded member), DEMO_LIBRARIAN_PASSWORD; fixed API tokens API_TOKEN_LIBRARIAN and API_TOKEN_MEMBER (acts as member-1). Never write a value anywhere.
The three seeded members are shared and tests may run in parallel, so a test that borrows, renews, returns or builds up fines needs a member of its own: the librarian creates one with POST /api/members (name, unique email, password from an environment variable, never a literal), and the test signs in as that member. POST /api/test/loans/{id}/age with { "days": n } makes one loan overdue (safe in parallel). POST /api/test/reset wipes ALL data for every worker: never call it from tests that run in parallel.
```

```
Set-up
There are no Selenium tests here yet. Set up the default Python architecture in selenium-python/: pytest 9 configured in pyproject.toml, selenium and requests in an e2e dependency group, a browser fixture, API helpers and page objects?

1. Use the default architecture (Recommended)
2. Mirror another pattern: tell me which tests to follow
```

Answer used: `Use the default architecture`.

## Step 1: conventions profile

No UI tests and no testing guide (no `CONTRIBUTING*`, `docs/**/test*`, `AGENTS.md` or `CLAUDE.md` in
the project), so the profile is the default from the Python reference. It is the first table of the
preview below.

## Step 2: scope

- The mindmap: `docs/qa/req-001/req-001-mindmap.txt` (the text format wins over `.mm` and `.html`).
  49 cases: 13 `[E2E]`, 1 `[E2E-COSTLY]`, 31 `[API]`, 2 `[UNIT]`, 2 `[MANUAL]`.
- Read for how each behaviour looks on screen: `REQ-001-borrow-renew-return.md`, `src/views.js`
  (the pages and their `data-testid` attributes) and `public/app.js` (every action calls the API,
  then reloads the page with a status message, or shows the API's message in the alert).

Four things needed a decision before planning, so the skill asked again:

```
E2E-COSTLY
One case is tagged [E2E-COSTLY]: "Verify a librarian can't borrow from the catalog or a book's page". Its expected results are "nothing happens", and the [API] case "Verify a librarian can't borrow a book" already proves the rule (403 MEMBERS_ONLY). Include it?

1. Leave it out (Recommended)
2. Include it: one test signs in as the librarian and checks there is no Borrow button and no loan
```

Answer used: `Leave it out`.

```
No copy on the shelf
"Verify the catalog shows why a borrow is refused", expected result 3, wants the message "No copies of this book are available right now.", but src/views.js renders Borrow disabled when no copy is on the shelf, so a member can't get that message (open question 2 of the mindmap). Which behaviour is right?

1. Borrow is disabled: test the disabled button and "0 of 1 available" instead, as the app does
2. Borrow stays enabled and shows the message: the test asserts the message and fails until the app changes
3. Type something else
```

Answer used (typed):

```
Borrow is disabled when no copy is on the shelf.
```

```
WCAG scan
"Verify the catalog, a book's page, My loans and the sign-in page pass an automated WCAG 2.2 AA scan" needs an accessibility engine. Selenium has none, and the repo has no axe-core. Add axe-core (its axe.min.js, loaded into each page with execute_script) as a new dependency?

1. Add axe-core
2. Don't add a dependency: list the case as not automated
```

Answer used: `Don't add a dependency`.

```
Web Vitals
"Verify the catalog and My loans pages meet the 'good' Core Web Vitals thresholds on a desktop browser" is tagged [E2E], but the mindmap's Strategy (item 4) measures Core Web Vitals apart from the functional suites. Where should it go?

1. Leave it to perf-ui, apart from this suite (Recommended)
2. Automate it here: read LCP, CLS and INP from the browser's PerformanceObserver in a Selenium test
```

Answer used: `Leave it to perf-ui`.

## Steps 3 and 4: plan and preview

No WebDriver BiDi is needed: every case is proven on the page. The preview:

````
## E2E plan — REQ-001 - Borrow, renew and return books   (Selenium 4.54, new; Python + pytest 9)

### Conventions detected
No Selenium or Python tests in the repo (a JavaScript app; its unit tests use Node's built-in test
runner), so this is the default Python architecture, in selenium-python/ as asked.

| Aspect | Profile |
|---|---|
| Layout and naming | default: `selenium-python/tests/e2e/loans/test_<theme>.py`; data in `tests/e2e/data/loans/<theme>.json` (same stem, without `test_`) |
| Names | default: `test_<N>_<behaviour>`, numbered per module to match `scenarios.itN`; parameterized ids from the data's `case`; every module marked `e2e` |
| Driver lifecycle | default: a pytest fixture gives every test a fresh Chrome (`--headless=new` unless `HEADLESS=false`; `webdriver.Remote` when `SELENIUM_REMOTE_URL` is set), screenshots a failure into `test-results/screenshots/`, always quits |
| Test data | default: one JSON file per module, setup payloads stored whole; the member every test creates for itself in `data/members.json` |
| Setup and cleanup | through the API with `requests`: the librarian (`API_TOKEN_LIBRARIAN`) creates each test's own member (`POST /api/members`) and books (`POST /api/books`); loans go through that member's token; `POST /api/test/loans/{id}/age` makes a loan late. Teardown returns the members' loans, deletes the members, then the books. `POST /api/test/reset` is never called |
| Auth | API sign-in (`POST /api/auth/login`) once per member; the session token goes in the `sid` cookie for the pages and in the bearer header for the API. Roles: `member` (default) and `librarian` |
| Locators | the app's `data-testid` attributes (src/views.js), as `By` constants on page objects; a row of My loans is found by its title cell's text |
| Abstractions | default: page objects and page components that return themselves or values, and never assert |
| Waits | default: explicit waits only (`support/waits.py`), the implicit wait stays at 0. Every action waits for the page's answer: the status line after the reload, or the alert |
| Assertions | default: plain `assert`. Dates are worked out from the date My loans states ("Today is ..."), the server's, never from the test machine's clock |
| BDD layer | none |
| Verification | `pytest --collect-only -q`; the repo has no Python linter or type checker |

### Cases → tests
| # | Case (from scope source) | Test module | Test | New / Extends |
|---|---|---|---|---|
| 1 | Verify a signed-in member can borrow a book from the catalog | `loans/test_borrowing.py` | `test_1_borrows_a_book_from_the_catalog_and_lists_it_in_my_loans` | New |
| 2 | Verify a signed-in member can borrow a book from its page | `loans/test_borrowing.py` | `test_2_borrows_a_book_from_its_page_and_lists_it_in_my_loans` | New |
| 3 | Verify the catalog shows how many copies are on the shelf out of the total (result 1, every card) | `loans/test_availability.py` | `test_1_shows_copies_on_the_shelf_out_of_the_total_on_every_card` | New |
| 3 | Same case (results 1 to 3, on one book) | `loans/test_availability.py` | `test_2_shows_one_copy_fewer_after_a_borrow_and_one_more_after_the_return` | New |
| 4 | Verify a member can renew a loan from My loans | `loans/test_renewals.py` | `test_1_renews_a_loan_to_14_days_after_its_due_date` | New |
| 5 | Verify a member can return a book from My loans | `loans/test_returns_and_fines.py` | `test_1_returns_a_book_and_puts_its_copy_back_on_the_shelf` | New |
| 6 | Verify paying the fines lets a blocked member borrow again at once | `loans/test_returns_and_fines.py` | `test_2_lets_a_blocked_member_borrow_again_right_after_paying_the_fines` | New |
| 7 | Verify My loans lists the member's books on loan, earliest due date first | `loans/test_my_loans.py` | `test_1_lists_the_books_on_loan_earliest_due_date_first` | New |
| 8 | Verify My loans marks an overdue loan with the number of days late | `loans/test_my_loans.py` | `test_2_marks_an_overdue_loan_with_its_days_late_and_a_loan_due_today_as_on_time` | New |
| 9 | Verify the catalog shows why a borrow is refused (results 1, 2 and 4) | `loans/test_borrowing.py` | `test_3_shows_why_the_catalog_refuses_a_borrow_and_adds_no_loan` (2 cases) | New |
| 9 | Same case (result 3) <!-- REVIEW --> | `loans/test_borrowing.py` | `test_4_disables_borrow_when_no_copy_is_on_the_shelf` | New |
| 10 | Verify My loans shows why a renewal is refused | `loans/test_renewals.py` | `test_2_shows_why_a_renewal_is_refused_and_keeps_the_loan_unchanged` (2 cases) | New |
| 11 | Verify a member can borrow, renew, return and pay fines with the keyboard alone (results 1 and 3) | `loans/test_keyboard.py` | `test_1_reaches_every_link_and_button_with_tab_and_shift_tab_without_trapping_focus` (3 pages) | New |
| 11 | Same case (result 2) | `loans/test_keyboard.py` | `test_2_borrows_renews_returns_and_pays_fines_with_the_keyboard_alone` | New |

### Files
All new, under selenium-python/.

| File | New / Edit | What changes |
|---|---|---|
| `pyproject.toml` | New | The Python project: Python 3.11+, the `e2e` dependency group, pytest settings |
| `.gitignore` | New | `test-results/`, caches, `.venv/` |
| `tests/e2e/conftest.py` | New | Fixtures: `driver` (screenshot on failure, always quit), `seed` (cleans up), `member` (signed in), `books_api` |
| `tests/e2e/support/__init__.py`, `support/api/__init__.py`, `support/pages/__init__.py` | New | Empty package files |
| `tests/e2e/support/env.py`, `data.py`, `waits.py` | New | Environment variables, the data loader, explicit waits |
| `tests/e2e/support/unique.py` | New | A +tag for every email, a fresh ISBN-13 for every book |
| `tests/e2e/support/seed.py` | New | `Seed` and `Member`: each test's own members, books and loans, and their clean-up |
| `tests/e2e/support/sessions.py` | New | API sign-in, and the `sid` cookie into the browser |
| `tests/e2e/support/keyboard.py` | New | Tab and Shift+Tab walks; Enter or Space on a control |
| `tests/e2e/support/api/client.py`, `members.py`, `books.py`, `loans.py` | New | API helpers |
| `tests/e2e/support/pages/messages.py`, `catalog_page.py`, `book_page.py`, `loans_page.py` | New | Page objects and components |
| `tests/e2e/data/members.json` | New | The member each test creates for itself |
| `tests/e2e/data/loans/borrowing.json`, `availability.json`, `renewals.json`, `returns_and_fines.json`, `my_loans.json`, `keyboard.json` | New | One per test module: books, loan states, expected texts |
| `tests/e2e/loans/test_borrowing.py`, `test_availability.py`, `test_renewals.py`, `test_returns_and_fines.py`, `test_my_loans.py`, `test_keyboard.py` | New | The tests |

### Setup
- Files: `selenium-python/pyproject.toml` (the repo has no Python project), `tests/e2e/conftest.py`,
  `selenium-python/.gitignore`.
- Dependencies, in the `e2e` dependency group: `selenium>=4.54`, `pytest>=9.2`, `requests>=2.34`. No
  driver manager (Selenium Manager finds Chrome and its driver) and no rerun plugin.
- Install, from `selenium-python/`: `pip install --group e2e` (pip 25.1 or newer) or
  `uv sync --group e2e`. Python 3.11 or newer.
- Run, from `selenium-python/`: `pytest`, with the app started in test mode (`DEMO_TEST_MODE=1`) and
  `BASE_URL`, `API_TOKEN_LIBRARIAN` and `DEMO_MEMBER_PASSWORD` set. Optional: `HEADLESS=false` to
  watch, `SELENIUM_REMOTE_URL` for a Grid.

### Page objects and helpers to add
| Name | Kind | Purpose | File |
|---|---|---|---|
| `CatalogPage` | Page object | Open the catalog, searched or not; a card's availability; every card's availability; Borrow and whether it is enabled | `support/pages/catalog_page.py` |
| `BookPage` | Page object | Open a book's page; its availability; Borrow | `support/pages/book_page.py` |
| `LoansPage` | Page object | My loans: today's date, unpaid fines, Pay fines, the loan count, the rows in order | `support/pages/loans_page.py` |
| `LoanRow` | Page component | One row of My loans by title: due date, renewals left, status badge, Renew, Return | `support/pages/loans_page.py` |
| `Messages` | Page component | The status line and alert above every page: wait for an action's answer; the alert's text | `support/pages/messages.py` |
| `Seed`, `Member` | Test-data helper | Each test's own members, books and loans through the API; all deleted afterwards | `support/seed.py` |
| `ApiClient`, `MembersApi`, `BooksApi`, `LoansApi` | API helpers | `post_member`, `delete_member`; `post_book`, `get_book`, `delete_book`; `get_loans`, `post_loan`, `post_renewal`, `post_return`, `post_age` | `support/api/*.py` |
| `sessions` | Helper | API sign-in; the session cookie into the browser | `support/sessions.py` |
| `keyboard` | Helper | Tab and Shift+Tab walks of a page; Enter or Space on a control reached with Tab | `support/keyboard.py` |
| `unique` | Helper | +tagged emails and fresh ISBN-13s, so tests in parallel never share a record | `support/unique.py` |

### Not automated here
| Case | Tag | Reason / where it belongs |
|---|---|---|
| Verify the catalog, a book's page, My loans and the sign-in page pass an automated WCAG 2.2 AA scan | [E2E] | Needs an accessibility engine; you chose not to add one. A manual scan with a browser tool until then |
| Verify the catalog and My loans pages meet the 'good' Core Web Vitals thresholds on a desktop browser | [E2E] | A UI performance run, apart from the functional suites (the Strategy, item 4): perf-ui |
| Verify a librarian can't borrow from the catalog or a book's page | [E2E-COSTLY] | You chose to leave it out; the [API] case "Verify a librarian can't borrow a book" proves the rule |
| Verify a member can borrow a book with a copy on the shelf | [API] | API test: api-playwright or api-cypress (the app is JavaScript) |
| Verify borrowing takes one copy off the shelf and returning puts it back | [API] | API test: api-playwright or api-cypress |
| Verify a renewal sets the due date 14 days after the current due date, not after today | [API] | API test: api-playwright or api-cypress |
| Verify a loan can be renewed on its due date | [API] | API test: api-playwright or api-cypress |
| Verify a return on or before the due date adds no fine | [API] | API test: api-playwright or api-cypress |
| Verify a late return adds a fine of 0.50 for each day late | [API] | API test: api-playwright or api-cypress |
| Verify paying the fines lifts the block at once | [API] | API test: api-playwright or api-cypress |
| Verify the member's loans are listed earliest due date first | [API] | API test: api-playwright or api-cypress |
| Verify a loan reports whether it is overdue and by how many days | [API] | API test: api-playwright or api-cypress |
| Verify the loan limit stops a member at 3 books on loan | [API] | API test: api-playwright or api-cypress |
| Verify returning a book frees a place under the loan limit | [API] | API test: api-playwright or api-cypress |
| Verify a member can't borrow a second copy of a book they have on loan | [API] | API test: api-playwright or api-cypress |
| Verify the one-copy rule only applies to a book the member has on loan right now | [API] | API test: api-playwright or api-cypress |
| Verify borrowing is refused when no copy is on the shelf | [API] | API test: api-playwright or api-cypress |
| Verify a signed-out visitor can't borrow a book | [API] | API test: api-playwright or api-cypress |
| Verify a librarian can't borrow a book | [API] | API test: api-playwright or api-cypress |
| Verify only one of two members borrowing the last copy at the same time gets it | [API] | API test: api-playwright or api-cypress |
| Verify the catalog's available filter follows the last copy being borrowed and returned | [API] | API test: api-playwright or api-cypress |
| Verify a loan can't be renewed a second time | [API] | API test: api-playwright or api-cypress |
| Verify an overdue loan can't be renewed | [API] | API test: api-playwright or api-cypress |
| Verify the fine stops at 10.00 per loan | [API] | API test: api-playwright or api-cypress |
| Verify a renewed loan's fine counts the days late from the renewed due date | [API] | API test: api-playwright or api-cypress |
| Verify a loan can't be returned twice | [API] | API test: api-playwright or api-cypress |
| Verify a member who owes 5.00 or more can't borrow | [API] | API test: api-playwright or api-cypress |
| Verify a member who owes 5.00 or more can't renew | [API] | API test: api-playwright or api-cypress |
| Verify a member who owes 4.50 can still borrow and renew | [API] | API test: api-playwright or api-cypress |
| Verify fines from several late returns add up toward the block | [API] | API test: api-playwright or api-cypress |
| Verify a member who owes 5.00 or more can still return a book | [API] | API test: api-playwright or api-cypress |
| Verify a member can't see, renew or return another member's loan | [API] | API test: api-playwright or api-cypress |
| Verify catalog search answers in under 300 ms at the 95th percentile with 50 members searching at the same time | [API] | Load test: perf-k6 or perf-locust |
| Verify borrowing, renewing and returning answer in under 500 ms at the 95th percentile with 50 members at the same time | [API] | Load test: perf-k6 or perf-locust |
| Verify due dates count 14 calendar days across month and year ends | [UNIT] | The existing unit tests (test/unit, Node's built-in test runner) |
| Verify days late count calendar days across month and year ends | [UNIT] | The existing unit tests |
| Verify borrowing, renewing and returning work with a screen reader | [MANUAL] | By hand |
| Verify the keyboard focus is always visible on the catalog, a book's page and My loans | [MANUAL] | By hand |

### Needs your review
- <!-- REVIEW --> Scope mismatch: "Verify the catalog shows why a borrow is refused", result 3, expects
  "No copies of this book are available right now."; the app disables Borrow when no copy is on the
  shelf (src/views.js, and your answer). `test_4` asserts "0 of 1 available" and a disabled Borrow
  button; the message stays with the [API] case "Verify borrowing is refused when no copy is on the
  shelf". The mindmap's expected result should change to match.
- <!-- REVIEW --> Test data departs from the mindmap's Test data branch (seeded books,
  `POST /api/test/reset` before each test): the tests run in parallel, so each one creates its own
  member and books through the API and never resets. A seeded book's availability can change while
  another test reads it.
- <!-- REVIEW --> Identifiers: each email gets a random +tag and each book a random ISBN-13 starting
  979 (the seeded books' start 978), so tests in parallel never collide, and an aborted run's leftovers
  can't break the next run. That is why setup has no "delete leftovers first" step; leftovers stay
  until the app restarts (it keeps its data in memory).
- <!-- REVIEW --> "Every book on the catalog shows 'N of M available'": checked on the catalog's first
  page, where every card must read "N of M available", with M the book's copies
  (`GET /api/books/{id}`) and N no more than M. The exact N is checked on the test's own book (3 of 3,
  2 of 3, 3 of 3), because other activity can change a seeded book's count at any time.
- <!-- REVIEW --> "Every link and button ... can be reached with Tab and Shift+Tab": every `a[href]`
  and every enabled `button` on the page; a disabled Borrow button is not expected, since browsers
  never focus one. "The catalog" is its first page, as a signed-in member sees it; My loans has a book
  on loan and an unpaid fine of 0.50, so Renew, Return and Pay fines are on it.
- <!-- REVIEW --> The WCAG 2.2 AA scan stays unautomated, although the mindmap's Strategy (item 2)
  puts it in the E2E suite: there is no accessibility engine, and you chose not to add one.

### Test names
loans/test_borrowing.py
- test_1_borrows_a_book_from_the_catalog_and_lists_it_in_my_loans: the card goes from 2 of 2 to 1 of 2 available; My loans shows the book due 14 days after today, 1 renewal left
- test_2_borrows_a_book_from_its_page_and_lists_it_in_my_loans: the page goes from 2 of 2 to 1 of 2 available; My loans shows the book due 14 days after today
- test_3_shows_why_the_catalog_refuses_a_borrow_and_adds_no_loan[a fourth book over the loan limit]: the alert reads the loan-limit message; My loans still lists the same 3 books
- test_3_shows_why_the_catalog_refuses_a_borrow_and_adds_no_loan[a book already on loan]: the alert reads "You already have this book on loan."; My loans still lists the book once
- test_4_disables_borrow_when_no_copy_is_on_the_shelf: another member has the only copy, so the card reads 0 of 1 available and Borrow is disabled

loans/test_availability.py
- test_1_shows_copies_on_the_shelf_out_of_the_total_on_every_card: every card on the first page reads "N of M available", M the book's copies
- test_2_shows_one_copy_fewer_after_a_borrow_and_one_more_after_the_return: the catalog and the book's page read 3 of 3, then 2 of 3, then 3 of 3

loans/test_renewals.py
- test_1_renews_a_loan_to_14_days_after_its_due_date: the due date moves 14 days on from the old one; renewals left goes from 1 to 0
- test_2_shows_why_a_renewal_is_refused_and_keeps_the_loan_unchanged[a loan already renewed once]: the alert reads "This loan has already been renewed once."; the due date and renewals left don't change
- test_2_shows_why_a_renewal_is_refused_and_keeps_the_loan_unchanged[a loan 1 day past its due date]: the alert reads the overdue message; the due date and renewals left don't change

loans/test_returns_and_fines.py
- test_1_returns_a_book_and_puts_its_copy_back_on_the_shelf: the row leaves My loans; the book's page goes from 1 of 2 to 2 of 2 available
- test_2_lets_a_blocked_member_borrow_again_right_after_paying_the_fines: owing 5.00, Borrow shows "Pay your fines first: you owe 5.00."; after Pay fines the member owes 0.00, and the next borrow is listed in My loans

loans/test_my_loans.py
- test_1_lists_the_books_on_loan_earliest_due_date_first: loans due in 12, 14 and 28 days come in that order, with 1, 1 and 0 renewals left
- test_2_marks_an_overdue_loan_with_its_days_late_and_a_loan_due_today_as_on_time: "Overdue by 3 days" for the late loan, "On time" for the loan due today

loans/test_keyboard.py
- test_1_reaches_every_link_and_button_with_tab_and_shift_tab_without_trapping_focus[the catalog], [a book's page], [My loans]: Tab and Shift+Tab each reach every link and enabled button, and the focus always moves on until it leaves the page
- test_2_borrows_renews_returns_and_pays_fines_with_the_keyboard_alone: Enter borrows, Space renews, Enter returns, Space pays the fines
````

The skill then asked:

```
E2E plan
Does the plan look right? Confirming writes the files listed under Files.

1. Looks good: write the files
2. Edit something: tell me what to change
```

Answer used: `Looks good`.

## Step 5: files written

In the skill's order, so that everything a file uses exists first: setup, data, helpers, tests. All
under `selenium-python/`:

1. Setup: `pyproject.toml`, `.gitignore`.
2. Data: `tests/e2e/data/members.json` and `tests/e2e/data/loans/` (`borrowing.json`,
   `availability.json`, `renewals.json`, `returns_and_fines.json`, `my_loans.json`,
   `keyboard.json`).
3. Helpers, page objects and fixtures: `tests/e2e/support/` (`env.py`, `data.py`, `waits.py`,
   `unique.py`, `seed.py`, `sessions.py`, `keyboard.py`, `api/` and `pages/`) and
   `tests/e2e/conftest.py`.
4. Tests: `tests/e2e/loans/` (`test_borrowing.py`, `test_availability.py`, `test_renewals.py`,
   `test_returns_and_fines.py`, `test_my_loans.py`, `test_keyboard.py`).

## Step 6: verify

- Compile: `python -m py_compile` on all 25 Python files passed.
- Lint and types: the repo has no Python linter or type checker, and the skill doesn't add one.
- Collect: `pytest --collect-only -q` could not run on the machine that wrote the suite. pytest,
  selenium and requests aren't installed there, and the package index isn't reachable from it. As a
  stand-in, `conftest.py` and every test module were imported with stub packages: the data files
  load, every data key the tests read exists, and the 18 tests below are collected.
- Data and locators against the app: each test's setup was replayed in-process with the Demo
  Library's own code, the way its unit tests call it (no port, no browser). Then the expected texts
  were checked in the pages it renders, using the page objects' CSS selectors and XPath: 91 checks,
  0 failed. This also covered the generated ISBNs and +tagged emails, and the clean-up order.

```
tests/e2e/loans/test_availability.py::test_1_shows_copies_on_the_shelf_out_of_the_total_on_every_card
tests/e2e/loans/test_availability.py::test_2_shows_one_copy_fewer_after_a_borrow_and_one_more_after_the_return
tests/e2e/loans/test_borrowing.py::test_1_borrows_a_book_from_the_catalog_and_lists_it_in_my_loans
tests/e2e/loans/test_borrowing.py::test_2_borrows_a_book_from_its_page_and_lists_it_in_my_loans
tests/e2e/loans/test_borrowing.py::test_3_shows_why_the_catalog_refuses_a_borrow_and_adds_no_loan[a fourth book over the loan limit]
tests/e2e/loans/test_borrowing.py::test_3_shows_why_the_catalog_refuses_a_borrow_and_adds_no_loan[a book already on loan]
tests/e2e/loans/test_borrowing.py::test_4_disables_borrow_when_no_copy_is_on_the_shelf
tests/e2e/loans/test_keyboard.py::test_1_reaches_every_link_and_button_with_tab_and_shift_tab_without_trapping_focus[the catalog]
tests/e2e/loans/test_keyboard.py::test_1_reaches_every_link_and_button_with_tab_and_shift_tab_without_trapping_focus[a book's page]
tests/e2e/loans/test_keyboard.py::test_1_reaches_every_link_and_button_with_tab_and_shift_tab_without_trapping_focus[My loans]
tests/e2e/loans/test_keyboard.py::test_2_borrows_renews_returns_and_pays_fines_with_the_keyboard_alone
tests/e2e/loans/test_my_loans.py::test_1_lists_the_books_on_loan_earliest_due_date_first
tests/e2e/loans/test_my_loans.py::test_2_marks_an_overdue_loan_with_its_days_late_and_a_loan_due_today_as_on_time
tests/e2e/loans/test_renewals.py::test_1_renews_a_loan_to_14_days_after_its_due_date
tests/e2e/loans/test_renewals.py::test_2_shows_why_a_renewal_is_refused_and_keeps_the_loan_unchanged[a loan already renewed once]
tests/e2e/loans/test_renewals.py::test_2_shows_why_a_renewal_is_refused_and_keeps_the_loan_unchanged[a loan 1 day past its due date]
tests/e2e/loans/test_returns_and_fines.py::test_1_returns_a_book_and_puts_its_copy_back_on_the_shelf
tests/e2e/loans/test_returns_and_fines.py::test_2_lets_a_blocked_member_borrow_again_right_after_paying_the_fines
```

Before running anything, the skill asked:

```
Run the tests
The 18 new tests need the Demo Library running in test mode (DEMO_TEST_MODE=1), Chrome, and BASE_URL, API_TOKEN_LIBRARIAN and DEMO_MEMBER_PASSWORD set. Run them now?

1. Run them now
2. Not now: the CI workflow runs them
```

Answer used: `Not now`. The examples workflow runs the suite in GitHub Actions, against the app
started in test mode.

## Step 7: report

```
Wrote 18 Selenium tests in 6 modules for REQ-001 in selenium-python/, with their data files, page objects and API helpers.

Files (all new, under selenium-python/)
- pyproject.toml: a Python 3.11+ project; the e2e dependency group (selenium, pytest, requests); pytest settings
- .gitignore: test-results/, caches, .venv/
- tests/e2e/conftest.py: a fresh Chrome per test (screenshot on failure, always quit), each test's own data with clean-up, the signed-in member
- tests/e2e/support/: environment, data loader, explicit waits, unique ids, Seed, sessions, keyboard; api/ (client, members, books, loans); pages/ (messages, catalog, book page, My loans)
- tests/e2e/data/: members.json, and one data file per test module in loans/
- tests/e2e/loans/: test_borrowing, test_availability, test_renewals, test_returns_and_fines, test_my_loans, test_keyboard

Checks
- Compile: py_compile on 25 files, OK.
- Lint and types: none in the repo for Python.
- Collect: not run here (pytest isn't installed and the package index isn't reachable). The stand-in collected the 18 tests and found every data key.
- Data and locators, replayed against the app's own code: 91 checks, 0 failed.
- Run: not run here; the CI workflow runs them.

Not automated
- [E2E] WCAG 2.2 AA scan: needs an accessibility engine, which you chose not to add.
- [E2E] Core Web Vitals: perf-ui, apart from the functional suites.
- [E2E-COSTLY] a librarian can't borrow from the UI: left out; the [API] case proves the rule.
- 31 [API] cases: api-playwright or api-cypress, and the two response-time cases a load test (perf-k6 or perf-locust).
- 2 [UNIT]: the existing unit tests. 2 [MANUAL]: by hand.

Test ids the app should expose: none. Every element the tests touch has a data-testid.
Problems in existing tests: none; there were no UI tests.
Newer Selenium APIs: nothing to unlock; the suite starts on the current release.

Still to review: the six REVIEW items of the preview. The first needs the mindmap's expected result changed: with no copy on the shelf, Borrow is disabled and no message appears.
```

Files written (under `selenium-python/`):

- `pyproject.toml`
- `.gitignore`
- `tests/e2e/conftest.py`
- `tests/e2e/support/__init__.py`, `env.py`, `data.py`, `waits.py`, `unique.py`, `seed.py`,
  `sessions.py`, `keyboard.py`
- `tests/e2e/support/api/__init__.py`, `client.py`, `members.py`, `books.py`, `loans.py`
- `tests/e2e/support/pages/__init__.py`, `messages.py`, `catalog_page.py`, `book_page.py`,
  `loans_page.py`
- `tests/e2e/data/members.json`
- `tests/e2e/data/loans/borrowing.json`, `availability.json`, `renewals.json`,
  `returns_and_fines.json`, `my_loans.json`, `keyboard.json`
- `tests/e2e/loans/test_borrowing.py`, `test_availability.py`, `test_renewals.py`,
  `test_returns_and_fines.py`, `test_my_loans.py`, `test_keyboard.py`
