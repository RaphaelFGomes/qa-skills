# Transcript: test-strategy-mindmap

What running the skill on REQ-001 looks like inside the Demo Library project
(`examples/demo-app/` is the project root, so paths below are relative to it). The outputs are in
[docs/qa/req-001/](../demo-app/docs/qa/req-001/).

## Prompt

```
/qa:test-strategy-mindmap @docs/requirements/REQ-001-borrow-renew-return.md
```

## Step 0: settings

- No `.qa-skills.yml` in the project.
- Test frameworks: no Cypress, Playwright or Selenium config and no dependencies in `package.json`.
  The unit tests run with Node's built-in test runner (`npm run test:unit`). The Strategy names no
  E2E or API framework.
- Artifacts folder: the default, `docs/qa`.
- Environments: not configured, so the skill asked once, offering what it found in the repo:

```
Environments
Which environments will these tests run in? The names become the Environments branch of the mindmap.

1. Local: http://127.0.0.1:3000, from .env.example and the README (node --env-file=.env server.js)
2. Not applicable: the Environments branch says N/A
3. Type something else
```

Answer used (typed):

```
One environment, named CI: UI and API at http://127.0.0.1:3000. The app runs inside GitHub Actions, and load tests are allowed there. There is no other environment.
```

## Step 1: sources

- `docs/requirements/REQ-001-borrow-renew-return.md`, read in full. ID `REQ-001`, title "Borrow,
  renew and return books", slug `req-001`. No prototype was given.
- Read for entry points and observable outcomes: `README.md` (pages, accounts, test mode),
  `openapi.json` (endpoints, status and error codes) and `src/` (the pages, and the change surface:
  catalog search shares the availability count with loans).

## Step 4: preview

````
## Test strategy mindmap — REQ-001 - Borrow, renew and return books

Test cases: 49 — [E2E] 13 · [API] 31 · [E2E-COSTLY] 1 · [UNIT] 2 · [MANUAL] 2
Areas: Borrow, Availability, Renew, Return and fines, Fines block, My loans

Needs your review:
- The status and error codes in the [API] cases come from openapi.json; REQ-001 states the rules and messages only.
- Risk 5: a member renewing or returning another member's loan is inferred from the loan endpoints, not written in REQ-001.
- Risk 6: two members taking the last copy at once is inferred (error guessing on rule 4 under the 50-member load).
- Risk 7: the catalog search regression risk is inferred from "Related: Catalog search (existing)" and the available filter of GET /api/books.
- Edge case "only one of two members borrowing the last copy at the same time gets it": error guessing, not a stated rule.
- Edge case "the catalog's available filter follows the last copy being borrowed and returned": comes from the change surface (existing catalog search).
- Edge case "a loan can't be returned twice": error guessing; 409 LOAN_NOT_ACTIVE is from openapi.json.
- Edge case "a member who owes 5.00 or more can still return a book": inferred because rule 7 blocks only borrowing and renewing.
- Non-functional "Core Web Vitals": the 'good' thresholds (LCP 2.5 s, CLS 0.1, INP 200 ms) are the published values, not written in REQ-001.
- Non-functional "a member can't see, renew or return another member's loan": implied by the loan endpoints; 404 LOAN_NOT_FOUND is from openapi.json.

Open questions:
- The API description (openapi.json) checks staff, fines, loan limit, same book, then availability: is that the order that decides which message a member sees when several rules refuse at once?
- When no copy is on the shelf, should the borrow action be disabled, or stay available and show 'No copies of this book are available right now.' when used?
- The Messages table has no entry for librarians or signed-out visitors: what should they see where members can borrow (no action, a sign-in link, a refusal message), and with what text?
- Rule 9 only says staff don't borrow, and the API description lets librarians return any loan but not renew one: can staff return or renew a member's loan, for example at the desk?
- Fines are added on return (rule 6), so a member who keeps an overdue book owes nothing and can still borrow: should unreturned overdue loans also block borrowing?
- Rule 8 does not list fines on My loans: where does a member see what they owe, the fine a late return added, and the 'Pay fines' action?
- Which time zone decides the calendar day for due dates, the 'Overdue' mark and fines, and so whether a book returned late in the evening of its due date is fined?
- What load profile should the performance tests use for the 50 members (think time or request rate, ramp-up, duration), and does 'with no errors' also apply to borrowing, renewing and returning?

```
REQ-001 - Borrow, renew and return books
	Strategy
		1- Cover every loan rule and its exact message with API tests, resetting data with POST /api/test/reset and ageing loans with POST /api/test/loans/{id}/age;
		2- Cover the member flows on the catalog, a book's page and My loans, the refusal messages, keyboard use and an automated WCAG 2.2 AA scan with E2E tests;
		3- Keep calendar arithmetic across month and year ends in the existing unit tests (Node's built-in test runner) and re-run all of test/unit, which also covers catalog search, to catch regressions;
		4- Measure response times with a load test of the API in CI and Core Web Vitals in a desktop browser, apart from the functional suites; check screen readers and focus by hand.
	Risks
		1- Availability drifts when books are borrowed and returned (a copy taken or put back twice), so the catalog promises copies that are not on the shelf;
		2- Off-by-one date errors: a loan refused for renewal on its due date, a renewal counted from today instead of from the current due date, or a return on the due date fined;
		3- Wrong fines: the 0.50 daily rate, the 10.00 cap per loan, or days late counted from the original due date of a renewed loan;
		4- The fines block starting at the wrong amount (it starts at exactly 5.00) or not lifting at once after paying, which blocks members who may borrow or lets through members who may not;
		5- Staff accounts or signed-out visitors creating loans, or a member renewing or returning another member's loan by changing the loan id <!-- REVIEW -->;
		6- Two members borrowing the last copy at the same time could both get it, which is likelier with 50 members at once <!-- REVIEW -->;
		7- Catalog search (existing) shows availability and filters on it (the available parameter of GET /api/books), so the loan changes can break search results that work today <!-- REVIEW -->.
	Test data
		1- Seeded accounts: member-1@library.test, member-2@library.test and member-3@library.test (member) and librarian@library.test (librarian), passwords from DEMO_MEMBER_PASSWORD and DEMO_LIBRARIAN_PASSWORD;
		2- Fixed API tokens from API_TOKEN_MEMBER (acts as member-1) and API_TOKEN_LIBRARIAN;
		3- Seeded books (data/books.json, 1 to 4 copies each): one with 3 copies, one with a single copy, and four different books with copies on the shelf for the loan limit;
		4- Loan states made per test by borrowing, then ageing with POST /api/test/loans/{id}/age (14 + N days makes a loan N days late): due today, 1 and 3 days late, renewed once;
		5- Fine balances made by late returns of aged loans: 0.00, 4.50 (9 days late), 5.00 (10 days late, or two returns 5 days late each), 7.50 (15 days late), and the cap at 20 and 21 days late;
		6- Test mode (DEMO_TEST_MODE=1): POST /api/test/reset before each test, and the 50 load-test members load-member-001@library.test to load-member-050@library.test for the load test.
	Environments
		CI
	Scenarios
		Happy path
			Borrow
				[E2E] Verify a signed-in member can borrow a book from the catalog
					Expected results:
						1- The book appears in My loans with a due date 14 days after today and 1 renewal left;
						2- The catalog shows one copy fewer on the shelf for the book.
				[E2E] Verify a signed-in member can borrow a book from its page
					Expected results:
						1- The book appears in My loans with a due date 14 days after today;
						2- The book's page shows one copy fewer on the shelf.
				[API] Verify a member can borrow a book with a copy on the shelf
					Expected results:
						1- POST /api/loans returns 201 with status active, borrowedOn today and dueOn 14 days after today;
						2- renewals is 0 and renewalsLeft is 1;
						3- GET /api/loans lists the new loan.
			Availability
				[E2E] Verify the catalog shows how many copies are on the shelf out of the total
					Expected results:
						1- Every book on the catalog shows 'N of M available', for example '3 of 3 available' for a book with 3 copies and none on loan;
						2- After a member borrows one copy, the catalog and the book's page show '2 of 3 available';
						3- After that copy is returned, both show '3 of 3 available' again.
				[API] Verify borrowing takes one copy off the shelf and returning puts it back
					Expected results:
						1- For a book with 3 copies, GET /api/books/{id} shows available 3, then 2 after a borrow, then 3 after the return;
						2- GET /api/books shows the same available count as GET /api/books/{id} at each step.
			Renew
				[E2E] Verify a member can renew a loan from My loans
					Expected results:
						1- The due date changes to 14 days after the previous due date;
						2- Renewals left changes from 1 to 0.
				[API] Verify a renewal sets the due date 14 days after the current due date, not after today
					Expected results:
						1- For a loan borrowed 5 days ago (due in 9 days), POST /api/loans/{id}/renew returns 200 with dueOn 23 days after today;
						2- renewals is 1 and renewalsLeft is 0.
				[API] Verify a loan can be renewed on its due date
					Expected results:
						1- For a loan due today, POST /api/loans/{id}/renew returns 200;
						2- The new dueOn is 14 days after today.
			Return and fines
				[E2E] Verify a member can return a book from My loans
					Expected results:
						1- The book is no longer listed in My loans;
						2- The book's availability goes back up by one copy.
				[API] Verify a return on or before the due date adds no fine
					Expected results:
						1- POST /api/loans/{id}/return for a loan not yet due returns 200 with status returned, returnedOn today and fine 0;
						2- A loan returned on its due date also gets fine 0;
						3- GET /api/members/me/fines still shows outstanding 0.
				[API] Verify a late return adds a fine of 0.50 for each day late
					Expected results:
						1- A loan returned 1 day late gets fine 0.50;
						2- A loan returned 3 days late gets fine 1.50;
						3- Each fine is added to outstanding in GET /api/members/me/fines.
			Fines block
				[E2E] Verify paying the fines lets a blocked member borrow again at once
					Expected results:
						1- Owing 5.00, trying to borrow shows 'Pay your fines first: you owe 5.00.';
						2- After 'Pay fines', the member owes 0.00;
						3- Borrowing right after succeeds and the book appears in My loans.
				[API] Verify paying the fines lifts the block at once
					Expected results:
						1- Owing 5.00, POST /api/members/me/fines/pay returns 200 with paid 5.00 and outstanding 0;
						2- GET /api/members/me/fines then shows blocked false;
						3- POST /api/loans right after returns 201.
			My loans
				[E2E] Verify My loans lists the member's books on loan, earliest due date first
					Expected results:
						1- Three loans with different due dates are listed earliest due date first;
						2- Each row shows the book, its due date and the renewals left: 1 for a new loan, 0 after a renewal.
				[E2E] Verify My loans marks an overdue loan with the number of days late
					Expected results:
						1- A loan 3 days past its due date shows the 'Overdue' mark with 3 days late;
						2- A loan due today shows no 'Overdue' mark.
				[API] Verify the member's loans are listed earliest due date first
					Expected results:
						1- GET /api/loans as member-1 returns only member-1's books on loan;
						2- Loans with different due dates come earliest dueOn first;
						3- A returned loan is not listed.
				[API] Verify a loan reports whether it is overdue and by how many days
					Expected results:
						1- A loan due today has overdue false and overdueDays 0;
						2- A loan 3 days past its due date has overdue true and overdueDays 3.
		Edge cases
			Borrow
				[E2E] Verify the catalog shows why a borrow is refused
					Expected results:
						1- With 3 books on loan, borrowing a fourth shows 'You already have 3 books on loan. Return one to borrow another.';
						2- Borrowing a book the member already has on loan shows 'You already have this book on loan.';
						3- Borrowing a book with no copy on the shelf shows 'No copies of this book are available right now.';
						4- No loan is added to My loans.
				[API] Verify the loan limit stops a member at 3 books on loan
					Expected results:
						1- With 2 books on loan, POST /api/loans for a third book returns 201;
						2- With 3 books on loan, POST /api/loans returns 409 with error code LOAN_LIMIT_REACHED;
						3- The message is 'You already have 3 books on loan. Return one to borrow another.';
						4- No fourth loan is created.
				[API] Verify returning a book frees a place under the loan limit
					Expected results:
						1- With 3 books on loan, after one is returned, POST /api/loans returns 201;
						2- GET /api/loans lists 3 books on loan again.
				[API] Verify a member can't borrow a second copy of a book they have on loan
					Expected results:
						1- With copies of the book still on the shelf, POST /api/loans returns 409 with error code ALREADY_BORROWED;
						2- The message is 'You already have this book on loan.';
						3- No second loan is created and the book's available count is unchanged.
				[API] Verify the one-copy rule only applies to a book the member has on loan right now
					Expected results:
						1- member-2 can borrow a copy of a book member-1 has on loan (201);
						2- member-1 can borrow the same book again after returning it (201).
				[API] Verify borrowing is refused when no copy is on the shelf
					Expected results:
						1- For a book with 1 copy that another member has on loan, POST /api/loans returns 409 with error code NO_COPIES_AVAILABLE;
						2- The message is 'No copies of this book are available right now.';
						3- No loan is created and available stays 0.
				[API] Verify a signed-out visitor can't borrow a book
					Expected results:
						1- POST /api/loans without a token or session returns 401;
						2- No loan is created and the book's available count is unchanged.
				[API] Verify a librarian can't borrow a book
					Expected results:
						1- POST /api/loans as librarian@library.test returns 403 with error code MEMBERS_ONLY;
						2- No loan is created and the book's available count is unchanged.
				[E2E-COSTLY] Verify a librarian can't borrow from the catalog or a book's page
					Expected results:
						1- No loan is created for librarian@library.test;
						2- The book's availability is unchanged.
				[UNIT] Verify due dates count 14 calendar days across month and year ends
					Expected results:
						1- Borrowed on 2026-12-20: due on 2027-01-03;
						2- Borrowed on 2027-02-20: due on 2027-03-06;
						3- Borrowed on 2028-02-20 (leap year): due on 2028-03-05;
						4- Renewed with a due date of 2026-12-25: new due date 2027-01-08.
			Availability
				[API] Verify only one of two members borrowing the last copy at the same time gets it <!-- REVIEW -->
					Expected results:
						1- Two simultaneous POST /api/loans for a book with 1 copy on the shelf return one 201 and one 409 NO_COPIES_AVAILABLE;
						2- The book's available count is 0, never below;
						3- Exactly one active loan exists for the book.
				[API] Verify the catalog's available filter follows the last copy being borrowed and returned <!-- REVIEW -->
					Expected results:
						1- After the only copy is borrowed, GET /api/books?available=true no longer lists the book and GET /api/books?available=false lists it;
						2- After the return, GET /api/books?available=true lists it again.
			Renew
				[E2E] Verify My loans shows why a renewal is refused
					Expected results:
						1- Renewing a loan that was already renewed shows 'This loan has already been renewed once.';
						2- Renewing a loan 1 day past its due date shows 'Overdue loans cannot be renewed. Return the book instead.';
						3- The due date and renewals left stay the same.
				[API] Verify a loan can't be renewed a second time
					Expected results:
						1- A second POST /api/loans/{id}/renew returns 409 with error code RENEWAL_LIMIT_REACHED;
						2- The message is 'This loan has already been renewed once.';
						3- dueOn stays as the first renewal set it.
				[API] Verify an overdue loan can't be renewed
					Expected results:
						1- For a loan 1 day past its due date, POST /api/loans/{id}/renew returns 409 with error code LOAN_OVERDUE;
						2- The message is 'Overdue loans cannot be renewed. Return the book instead.';
						3- dueOn and renewalsLeft are unchanged.
			Return and fines
				[API] Verify the fine stops at 10.00 per loan
					Expected results:
						1- A loan returned 19 days late gets fine 9.50;
						2- A loan returned 20 days late gets fine 10.00;
						3- A loan returned 21 days late gets fine 10.00.
				[API] Verify a renewed loan's fine counts the days late from the renewed due date
					Expected results:
						1- A renewed loan returned 2 days after its new due date gets fine 1.00, not 8.00.
				[API] Verify a loan can't be returned twice <!-- REVIEW -->
					Expected results:
						1- A second POST /api/loans/{id}/return returns 409 with error code LOAN_NOT_ACTIVE;
						2- The book's available count went up by one copy only;
						3- No second fine is added.
				[UNIT] Verify days late count calendar days across month and year ends
					Expected results:
						1- Due on 2026-12-30 and returned on 2027-01-02: 3 days late, fine 1.50;
						2- Due on 2028-02-28 and returned on 2028-03-01 (leap year): 2 days late, fine 1.00;
						3- Due on 2027-02-28 and returned on 2027-03-01: 1 day late, fine 0.50.
			Fines block
				[API] Verify a member who owes 5.00 or more can't borrow
					Expected results:
						1- Owing exactly 5.00, POST /api/loans returns 403 with error code FINES_UNPAID;
						2- The message is 'Pay your fines first: you owe 5.00.';
						3- Owing 7.50, the message is 'Pay your fines first: you owe 7.50.';
						4- No loan is created.
				[API] Verify a member who owes 5.00 or more can't renew
					Expected results:
						1- Owing 5.00, POST /api/loans/{id}/renew returns 403 with error code FINES_UNPAID and the message 'Pay your fines first: you owe 5.00.';
						2- dueOn and renewalsLeft are unchanged.
				[API] Verify a member who owes 4.50 can still borrow and renew
					Expected results:
						1- Owing 4.50, POST /api/loans returns 201;
						2- Owing 4.50, POST /api/loans/{id}/renew returns 200.
				[API] Verify fines from several late returns add up toward the block
					Expected results:
						1- After two returns 5 days late each, GET /api/members/me/fines shows outstanding 5.00 and blocked true;
						2- POST /api/loans then returns 403 with error code FINES_UNPAID.
				[API] Verify a member who owes 5.00 or more can still return a book <!-- REVIEW -->
					Expected results:
						1- Owing 5.00, POST /api/loans/{id}/return returns 200 with status returned;
						2- The copy goes back on the shelf.
		Non-functional
			[API] Verify catalog search answers in under 300 ms at the 95th percentile with 50 members searching at the same time
				Expected results:
					1- The 95th percentile response time of catalog searches is under 300 ms;
					2- The error rate is 0 %: no search fails or times out.
			[API] Verify borrowing, renewing and returning answer in under 500 ms at the 95th percentile with 50 members at the same time
				Expected results:
					1- POST /api/loans answers in under 500 ms at the 95th percentile;
					2- POST /api/loans/{id}/renew answers in under 500 ms at the 95th percentile;
					3- POST /api/loans/{id}/return answers in under 500 ms at the 95th percentile.
			[E2E] Verify the catalog and My loans pages meet the 'good' Core Web Vitals thresholds on a desktop browser <!-- REVIEW -->
				Expected results:
					1- Largest Contentful Paint is 2.5 s or less on both pages;
					2- Cumulative Layout Shift is 0.1 or less on both pages;
					3- Interaction to Next Paint is 200 ms or less on both pages.
			[E2E] Verify a member can borrow, renew, return and pay fines with the keyboard alone
				Expected results:
					1- Every link and button on the catalog, a book's page and My loans can be reached with Tab and Shift+Tab;
					2- Borrow, renew, return and 'Pay fines' complete with Enter or Space, without a mouse;
					3- Focus is never trapped: Tab always moves on to the next control.
			[E2E] Verify the catalog, a book's page, My loans and the sign-in page pass an automated WCAG 2.2 AA scan
				Expected results:
					1- The scan reports no WCAG 2.2 A or AA violations on any of the four pages;
					2- The scan reports none with a refusal message on screen.
			[MANUAL] Verify borrowing, renewing and returning work with a screen reader
				Expected results:
					1- The availability, due dates, renewals left and the 'Overdue' mark are read out;
					2- Every refusal message is announced when it appears, without moving focus by hand.
			[MANUAL] Verify the keyboard focus is always visible on the catalog, a book's page and My loans
				Expected results:
					1- Every focused link and button shows a visible focus indicator;
					2- The focused control is never hidden behind other content.
			[API] Verify a member can't see, renew or return another member's loan <!-- REVIEW -->
				Expected results:
					1- GET /api/loans/{id} for another member's loan returns 404 with error code LOAN_NOT_FOUND;
					2- POST /api/loans/{id}/renew and POST /api/loans/{id}/return for that loan also return 404 with error code LOAN_NOT_FOUND;
					3- The loan's due date, renewals and status are unchanged.
	Open questions
		1- The API description (openapi.json) checks staff, fines, loan limit, same book, then availability: is that the order that decides which message a member sees when several rules refuse at once?
		2- When no copy is on the shelf, should the borrow action be disabled, or stay available and show 'No copies of this book are available right now.' when used?
		3- The Messages table has no entry for librarians or signed-out visitors: what should they see where members can borrow (no action, a sign-in link, a refusal message), and with what text?
		4- Rule 9 only says staff don't borrow, and the API description lets librarians return any loan but not renew one: can staff return or renew a member's loan, for example at the desk?
		5- Fines are added on return (rule 6), so a member who keeps an overdue book owes nothing and can still borrow: should unreturned overdue loans also block borrowing?
		6- Rule 8 does not list fines on My loans: where does a member see what they owe, the fine a late return added, and the 'Pay fines' action?
		7- Which time zone decides the calendar day for due dates, the 'Overdue' mark and fines, and so whether a book returned late in the evening of its due date is fined?
		8- What load profile should the performance tests use for the 50 members (think time or request rate, ramp-up, duration), and does 'with no errors' also apply to borrowing, renewing and returning?
```
````

The skill then asked:

```
Test strategy mindmap
Does the preview look right? Confirming writes the three files to docs/qa/req-001/.

1. Looks good: write the files
2. Edit something: tell me what to change
```

Answer used: `Looks good`.

## Step 5: files written

The skill wrote the confirmed tree, without the REVIEW markers, to
`docs/qa/req-001/req-001-mindmap.txt` and ran the bundled script on it:

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_mindmap.py" "docs/qa/req-001/req-001-mindmap.txt"
{
  "ok": true,
  "title": "REQ-001 - Borrow, renew and return books",
  "test_cases": 49,
  "by_tag": {
    "E2E": 13,
    "API": 31,
    "E2E-COSTLY": 1,
    "UNIT": 2,
    "MANUAL": 2
  },
  "happy_path_areas": 6,
  "warnings": [],
  "written": [
    "docs/qa/req-001/req-001-mindmap.html",
    "docs/qa/req-001/req-001-mindmap.mm"
  ]
}
```

Its report:

```
Wrote the test strategy for REQ-001 - Borrow, renew and return books:

- docs/qa/req-001/req-001-mindmap.txt: paste into Miro (or Whimsical, XMind); each tab becomes a level. It is the source of truth: after editing it, run the script again.
- docs/qa/req-001/req-001-mindmap.html: open in any browser, offline; Download PNG or SVG, or copy any line.
- docs/qa/req-001/req-001-mindmap.mm: open in Freeplane or FreeMind, or import into XMind.

49 test cases in 6 Happy path areas: [E2E] 13 · [API] 31 · [E2E-COSTLY] 1 · [UNIT] 2 · [MANUAL] 2. The script printed no warnings.
8 open questions are in the mindmap, for the product owner.

Next steps:
- acceptance-criteria: Gherkin acceptance criteria from this mindmap.
- e2e-playwright, e2e-cypress or e2e-selenium: the 13 [E2E] cases. The repo has no E2E framework yet, so pick one.
- api-playwright or api-cypress: the 31 [API] cases. The two response-time cases need a load test (perf-k6 or perf-locust), and the Core Web Vitals case a UI performance run (perf-ui).
- test-suite-export: send the cases to a test-management tool.
```

The skill had asked for the environments, so it offered to save the answer:

```
.qa-skills.yml
I asked you for the environments. Save the answer to .qa-skills.yml so no skill asks again?

    environments:
      - name: CI
        url: http://127.0.0.1:3000
        api_url: http://127.0.0.1:3000
        allow_load_tests: true

1. Save it: create .qa-skills.yml at the project root with these lines
2. Not now
```

Answer used: `Not now`. The Demo Library has no `.qa-skills.yml`, so every example starts from
the same settings.

Files written:

- `docs/qa/req-001/req-001-mindmap.txt`
- `docs/qa/req-001/req-001-mindmap.html`
- `docs/qa/req-001/req-001-mindmap.mm`
