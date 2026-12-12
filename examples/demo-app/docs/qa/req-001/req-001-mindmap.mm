<map version="freeplane 1.9.0">
<node TEXT="REQ-001 - Borrow, renew and return books">
<node TEXT="Strategy" POSITION="right">
<node TEXT="1- Cover every loan rule and its exact message with API tests, resetting data with POST /api/test/reset and ageing loans with POST /api/test/loans/{id}/age;"/>
<node TEXT="2- Cover the member flows on the catalog, a book's page and My loans, the refusal messages, keyboard use and an automated WCAG 2.2 AA scan with E2E tests;"/>
<node TEXT="3- Keep calendar arithmetic across month and year ends in the existing unit tests (Node's built-in test runner) and re-run all of test/unit, which also covers catalog search, to catch regressions;"/>
<node TEXT="4- Measure response times with a load test of the API in CI and Core Web Vitals in a desktop browser, apart from the functional suites; check screen readers and focus by hand."/>
</node>
<node TEXT="Risks" POSITION="left">
<node TEXT="1- Availability drifts when books are borrowed and returned (a copy taken or put back twice), so the catalog promises copies that are not on the shelf;"/>
<node TEXT="2- Off-by-one date errors: a loan refused for renewal on its due date, a renewal counted from today instead of from the current due date, or a return on the due date fined;"/>
<node TEXT="3- Wrong fines: the 0.50 daily rate, the 10.00 cap per loan, or days late counted from the original due date of a renewed loan;"/>
<node TEXT="4- The fines block starting at the wrong amount (it starts at exactly 5.00) or not lifting at once after paying, which blocks members who may borrow or lets through members who may not;"/>
<node TEXT="5- Staff accounts or signed-out visitors creating loans, or a member renewing or returning another member's loan by changing the loan id;"/>
<node TEXT="6- Two members borrowing the last copy at the same time could both get it, which is likelier with 50 members at once;"/>
<node TEXT="7- Catalog search (existing) shows availability and filters on it (the available parameter of GET /api/books), so the loan changes can break search results that work today."/>
</node>
<node TEXT="Test data" POSITION="right">
<node TEXT="1- Seeded accounts: member-1@library.test, member-2@library.test and member-3@library.test (member) and librarian@library.test (librarian), passwords from DEMO_MEMBER_PASSWORD and DEMO_LIBRARIAN_PASSWORD;"/>
<node TEXT="2- Fixed API tokens from API_TOKEN_MEMBER (acts as member-1) and API_TOKEN_LIBRARIAN;"/>
<node TEXT="3- Seeded books (data/books.json, 1 to 4 copies each): one with 3 copies, one with a single copy, and four different books with copies on the shelf for the loan limit;"/>
<node TEXT="4- Loan states made per test by borrowing, then ageing with POST /api/test/loans/{id}/age (14 + N days makes a loan N days late): due today, 1 and 3 days late, renewed once;"/>
<node TEXT="5- Fine balances made by late returns of aged loans: 0.00, 4.50 (9 days late), 5.00 (10 days late, or two returns 5 days late each), 7.50 (15 days late), and the cap at 20 and 21 days late;"/>
<node TEXT="6- Test mode (DEMO_TEST_MODE=1): POST /api/test/reset before each test, and the 50 load-test members load-member-001@library.test to load-member-050@library.test for the load test."/>
</node>
<node TEXT="Environments" POSITION="left">
<node TEXT="CI"/>
</node>
<node TEXT="Scenarios" POSITION="right">
<node TEXT="Happy path">
<node TEXT="Borrow">
<node TEXT="[E2E] Verify a signed-in member can borrow a book from the catalog" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- The book appears in My loans with a due date 14 days after today and 1 renewal left;"/>
<node TEXT="2- The catalog shows one copy fewer on the shelf for the book."/>
</node>
</node>
<node TEXT="[E2E] Verify a signed-in member can borrow a book from its page" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- The book appears in My loans with a due date 14 days after today;"/>
<node TEXT="2- The book's page shows one copy fewer on the shelf."/>
</node>
</node>
<node TEXT="[API] Verify a member can borrow a book with a copy on the shelf" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- POST /api/loans returns 201 with status active, borrowedOn today and dueOn 14 days after today;"/>
<node TEXT="2- renewals is 0 and renewalsLeft is 1;"/>
<node TEXT="3- GET /api/loans lists the new loan."/>
</node>
</node>
</node>
<node TEXT="Availability">
<node TEXT="[E2E] Verify the catalog shows how many copies are on the shelf out of the total" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- Every book on the catalog shows 'N of M available', for example '3 of 3 available' for a book with 3 copies and none on loan;"/>
<node TEXT="2- After a member borrows one copy, the catalog and the book's page show '2 of 3 available';"/>
<node TEXT="3- After that copy is returned, both show '3 of 3 available' again."/>
</node>
</node>
<node TEXT="[API] Verify borrowing takes one copy off the shelf and returning puts it back" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- For a book with 3 copies, GET /api/books/{id} shows available 3, then 2 after a borrow, then 3 after the return;"/>
<node TEXT="2- GET /api/books shows the same available count as GET /api/books/{id} at each step."/>
</node>
</node>
</node>
<node TEXT="Renew">
<node TEXT="[E2E] Verify a member can renew a loan from My loans" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- The due date changes to 14 days after the previous due date;"/>
<node TEXT="2- Renewals left changes from 1 to 0."/>
</node>
</node>
<node TEXT="[API] Verify a renewal sets the due date 14 days after the current due date, not after today" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- For a loan borrowed 5 days ago (due in 9 days), POST /api/loans/{id}/renew returns 200 with dueOn 23 days after today;"/>
<node TEXT="2- renewals is 1 and renewalsLeft is 0."/>
</node>
</node>
<node TEXT="[API] Verify a loan can be renewed on its due date" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- For a loan due today, POST /api/loans/{id}/renew returns 200;"/>
<node TEXT="2- The new dueOn is 14 days after today."/>
</node>
</node>
</node>
<node TEXT="Return and fines">
<node TEXT="[E2E] Verify a member can return a book from My loans" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- The book is no longer listed in My loans;"/>
<node TEXT="2- The book's availability goes back up by one copy."/>
</node>
</node>
<node TEXT="[API] Verify a return on or before the due date adds no fine" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- POST /api/loans/{id}/return for a loan not yet due returns 200 with status returned, returnedOn today and fine 0;"/>
<node TEXT="2- A loan returned on its due date also gets fine 0;"/>
<node TEXT="3- GET /api/members/me/fines still shows outstanding 0."/>
</node>
</node>
<node TEXT="[API] Verify a late return adds a fine of 0.50 for each day late" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- A loan returned 1 day late gets fine 0.50;"/>
<node TEXT="2- A loan returned 3 days late gets fine 1.50;"/>
<node TEXT="3- Each fine is added to outstanding in GET /api/members/me/fines."/>
</node>
</node>
</node>
<node TEXT="Fines block">
<node TEXT="[E2E] Verify paying the fines lets a blocked member borrow again at once" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- Owing 5.00, trying to borrow shows 'Pay your fines first: you owe 5.00.';"/>
<node TEXT="2- After 'Pay fines', the member owes 0.00;"/>
<node TEXT="3- Borrowing right after succeeds and the book appears in My loans."/>
</node>
</node>
<node TEXT="[API] Verify paying the fines lifts the block at once" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- Owing 5.00, POST /api/members/me/fines/pay returns 200 with paid 5.00 and outstanding 0;"/>
<node TEXT="2- GET /api/members/me/fines then shows blocked false;"/>
<node TEXT="3- POST /api/loans right after returns 201."/>
</node>
</node>
</node>
<node TEXT="My loans">
<node TEXT="[E2E] Verify My loans lists the member's books on loan, earliest due date first" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- Three loans with different due dates are listed earliest due date first;"/>
<node TEXT="2- Each row shows the book, its due date and the renewals left: 1 for a new loan, 0 after a renewal."/>
</node>
</node>
<node TEXT="[E2E] Verify My loans marks an overdue loan with the number of days late" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- A loan 3 days past its due date shows the 'Overdue' mark with 3 days late;"/>
<node TEXT="2- A loan due today shows no 'Overdue' mark."/>
</node>
</node>
<node TEXT="[API] Verify the member's loans are listed earliest due date first" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- GET /api/loans as member-1 returns only member-1's books on loan;"/>
<node TEXT="2- Loans with different due dates come earliest dueOn first;"/>
<node TEXT="3- A returned loan is not listed."/>
</node>
</node>
<node TEXT="[API] Verify a loan reports whether it is overdue and by how many days" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- A loan due today has overdue false and overdueDays 0;"/>
<node TEXT="2- A loan 3 days past its due date has overdue true and overdueDays 3."/>
</node>
</node>
</node>
</node>
<node TEXT="Edge cases">
<node TEXT="Borrow">
<node TEXT="[E2E] Verify the catalog shows why a borrow is refused" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- With 3 books on loan, borrowing a fourth shows 'You already have 3 books on loan. Return one to borrow another.';"/>
<node TEXT="2- Borrowing a book the member already has on loan shows 'You already have this book on loan.';"/>
<node TEXT="3- Borrowing a book with no copy on the shelf shows 'No copies of this book are available right now.';"/>
<node TEXT="4- No loan is added to My loans."/>
</node>
</node>
<node TEXT="[API] Verify the loan limit stops a member at 3 books on loan" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- With 2 books on loan, POST /api/loans for a third book returns 201;"/>
<node TEXT="2- With 3 books on loan, POST /api/loans returns 409 with error code LOAN_LIMIT_REACHED;"/>
<node TEXT="3- The message is 'You already have 3 books on loan. Return one to borrow another.';"/>
<node TEXT="4- No fourth loan is created."/>
</node>
</node>
<node TEXT="[API] Verify returning a book frees a place under the loan limit" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- With 3 books on loan, after one is returned, POST /api/loans returns 201;"/>
<node TEXT="2- GET /api/loans lists 3 books on loan again."/>
</node>
</node>
<node TEXT="[API] Verify a member can't borrow a second copy of a book they have on loan" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- With copies of the book still on the shelf, POST /api/loans returns 409 with error code ALREADY_BORROWED;"/>
<node TEXT="2- The message is 'You already have this book on loan.';"/>
<node TEXT="3- No second loan is created and the book's available count is unchanged."/>
</node>
</node>
<node TEXT="[API] Verify the one-copy rule only applies to a book the member has on loan right now" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- member-2 can borrow a copy of a book member-1 has on loan (201);"/>
<node TEXT="2- member-1 can borrow the same book again after returning it (201)."/>
</node>
</node>
<node TEXT="[API] Verify borrowing is refused when no copy is on the shelf" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- For a book with 1 copy that another member has on loan, POST /api/loans returns 409 with error code NO_COPIES_AVAILABLE;"/>
<node TEXT="2- The message is 'No copies of this book are available right now.';"/>
<node TEXT="3- No loan is created and available stays 0."/>
</node>
</node>
<node TEXT="[API] Verify a signed-out visitor can't borrow a book" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- POST /api/loans without a token or session returns 401;"/>
<node TEXT="2- No loan is created and the book's available count is unchanged."/>
</node>
</node>
<node TEXT="[API] Verify a librarian can't borrow a book" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- POST /api/loans as librarian@library.test returns 403 with error code MEMBERS_ONLY;"/>
<node TEXT="2- No loan is created and the book's available count is unchanged."/>
</node>
</node>
<node TEXT="[E2E-COSTLY] Verify a librarian can't borrow from the catalog or a book's page" COLOR="#E5A94A">
<node TEXT="Expected results:">
<node TEXT="1- No loan is created for librarian@library.test;"/>
<node TEXT="2- The book's availability is unchanged."/>
</node>
</node>
<node TEXT="[UNIT] Verify due dates count 14 calendar days across month and year ends" COLOR="#8B5CF6">
<node TEXT="Expected results:">
<node TEXT="1- Borrowed on 2026-12-20: due on 2027-01-03;"/>
<node TEXT="2- Borrowed on 2027-02-20: due on 2027-03-06;"/>
<node TEXT="3- Borrowed on 2028-02-20 (leap year): due on 2028-03-05;"/>
<node TEXT="4- Renewed with a due date of 2026-12-25: new due date 2027-01-08."/>
</node>
</node>
</node>
<node TEXT="Availability">
<node TEXT="[API] Verify only one of two members borrowing the last copy at the same time gets it" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- Two simultaneous POST /api/loans for a book with 1 copy on the shelf return one 201 and one 409 NO_COPIES_AVAILABLE;"/>
<node TEXT="2- The book's available count is 0, never below;"/>
<node TEXT="3- Exactly one active loan exists for the book."/>
</node>
</node>
<node TEXT="[API] Verify the catalog's available filter follows the last copy being borrowed and returned" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- After the only copy is borrowed, GET /api/books?available=true no longer lists the book and GET /api/books?available=false lists it;"/>
<node TEXT="2- After the return, GET /api/books?available=true lists it again."/>
</node>
</node>
</node>
<node TEXT="Renew">
<node TEXT="[E2E] Verify My loans shows why a renewal is refused" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- Renewing a loan that was already renewed shows 'This loan has already been renewed once.';"/>
<node TEXT="2- Renewing a loan 1 day past its due date shows 'Overdue loans cannot be renewed. Return the book instead.';"/>
<node TEXT="3- The due date and renewals left stay the same."/>
</node>
</node>
<node TEXT="[API] Verify a loan can't be renewed a second time" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- A second POST /api/loans/{id}/renew returns 409 with error code RENEWAL_LIMIT_REACHED;"/>
<node TEXT="2- The message is 'This loan has already been renewed once.';"/>
<node TEXT="3- dueOn stays as the first renewal set it."/>
</node>
</node>
<node TEXT="[API] Verify an overdue loan can't be renewed" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- For a loan 1 day past its due date, POST /api/loans/{id}/renew returns 409 with error code LOAN_OVERDUE;"/>
<node TEXT="2- The message is 'Overdue loans cannot be renewed. Return the book instead.';"/>
<node TEXT="3- dueOn and renewalsLeft are unchanged."/>
</node>
</node>
</node>
<node TEXT="Return and fines">
<node TEXT="[API] Verify the fine stops at 10.00 per loan" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- A loan returned 19 days late gets fine 9.50;"/>
<node TEXT="2- A loan returned 20 days late gets fine 10.00;"/>
<node TEXT="3- A loan returned 21 days late gets fine 10.00."/>
</node>
</node>
<node TEXT="[API] Verify a renewed loan's fine counts the days late from the renewed due date" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- A renewed loan returned 2 days after its new due date gets fine 1.00, not 8.00."/>
</node>
</node>
<node TEXT="[API] Verify a loan can't be returned twice" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- A second POST /api/loans/{id}/return returns 409 with error code LOAN_NOT_ACTIVE;"/>
<node TEXT="2- The book's available count went up by one copy only;"/>
<node TEXT="3- No second fine is added."/>
</node>
</node>
<node TEXT="[UNIT] Verify days late count calendar days across month and year ends" COLOR="#8B5CF6">
<node TEXT="Expected results:">
<node TEXT="1- Due on 2026-12-30 and returned on 2027-01-02: 3 days late, fine 1.50;"/>
<node TEXT="2- Due on 2028-02-28 and returned on 2028-03-01 (leap year): 2 days late, fine 1.00;"/>
<node TEXT="3- Due on 2027-02-28 and returned on 2027-03-01: 1 day late, fine 0.50."/>
</node>
</node>
</node>
<node TEXT="Fines block">
<node TEXT="[API] Verify a member who owes 5.00 or more can't borrow" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- Owing exactly 5.00, POST /api/loans returns 403 with error code FINES_UNPAID;"/>
<node TEXT="2- The message is 'Pay your fines first: you owe 5.00.';"/>
<node TEXT="3- Owing 7.50, the message is 'Pay your fines first: you owe 7.50.';"/>
<node TEXT="4- No loan is created."/>
</node>
</node>
<node TEXT="[API] Verify a member who owes 5.00 or more can't renew" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- Owing 5.00, POST /api/loans/{id}/renew returns 403 with error code FINES_UNPAID and the message 'Pay your fines first: you owe 5.00.';"/>
<node TEXT="2- dueOn and renewalsLeft are unchanged."/>
</node>
</node>
<node TEXT="[API] Verify a member who owes 4.50 can still borrow and renew" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- Owing 4.50, POST /api/loans returns 201;"/>
<node TEXT="2- Owing 4.50, POST /api/loans/{id}/renew returns 200."/>
</node>
</node>
<node TEXT="[API] Verify fines from several late returns add up toward the block" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- After two returns 5 days late each, GET /api/members/me/fines shows outstanding 5.00 and blocked true;"/>
<node TEXT="2- POST /api/loans then returns 403 with error code FINES_UNPAID."/>
</node>
</node>
<node TEXT="[API] Verify a member who owes 5.00 or more can still return a book" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- Owing 5.00, POST /api/loans/{id}/return returns 200 with status returned;"/>
<node TEXT="2- The copy goes back on the shelf."/>
</node>
</node>
</node>
</node>
<node TEXT="Non-functional">
<node TEXT="[API] Verify catalog search answers in under 300 ms at the 95th percentile with 50 members searching at the same time" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- The 95th percentile response time of catalog searches is under 300 ms;"/>
<node TEXT="2- The error rate is 0 %: no search fails or times out."/>
</node>
</node>
<node TEXT="[API] Verify borrowing, renewing and returning answer in under 500 ms at the 95th percentile with 50 members at the same time" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- POST /api/loans answers in under 500 ms at the 95th percentile;"/>
<node TEXT="2- POST /api/loans/{id}/renew answers in under 500 ms at the 95th percentile;"/>
<node TEXT="3- POST /api/loans/{id}/return answers in under 500 ms at the 95th percentile."/>
</node>
</node>
<node TEXT="[E2E] Verify the catalog and My loans pages meet the 'good' Core Web Vitals thresholds on a desktop browser" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- Largest Contentful Paint is 2.5 s or less on both pages;"/>
<node TEXT="2- Cumulative Layout Shift is 0.1 or less on both pages;"/>
<node TEXT="3- Interaction to Next Paint is 200 ms or less on both pages."/>
</node>
</node>
<node TEXT="[E2E] Verify a member can borrow, renew, return and pay fines with the keyboard alone" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- Every link and button on the catalog, a book's page and My loans can be reached with Tab and Shift+Tab;"/>
<node TEXT="2- Borrow, renew, return and 'Pay fines' complete with Enter or Space, without a mouse;"/>
<node TEXT="3- Focus is never trapped: Tab always moves on to the next control."/>
</node>
</node>
<node TEXT="[E2E] Verify the catalog, a book's page, My loans and the sign-in page pass an automated WCAG 2.2 AA scan" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- The scan reports no WCAG 2.2 A or AA violations on any of the four pages;"/>
<node TEXT="2- The scan reports none with a refusal message on screen."/>
</node>
</node>
<node TEXT="[MANUAL] Verify borrowing, renewing and returning work with a screen reader" COLOR="#111827">
<node TEXT="Expected results:">
<node TEXT="1- The availability, due dates, renewals left and the 'Overdue' mark are read out;"/>
<node TEXT="2- Every refusal message is announced when it appears, without moving focus by hand."/>
</node>
</node>
<node TEXT="[MANUAL] Verify the keyboard focus is always visible on the catalog, a book's page and My loans" COLOR="#111827">
<node TEXT="Expected results:">
<node TEXT="1- Every focused link and button shows a visible focus indicator;"/>
<node TEXT="2- The focused control is never hidden behind other content."/>
</node>
</node>
<node TEXT="[API] Verify a member can't see, renew or return another member's loan" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- GET /api/loans/{id} for another member's loan returns 404 with error code LOAN_NOT_FOUND;"/>
<node TEXT="2- POST /api/loans/{id}/renew and POST /api/loans/{id}/return for that loan also return 404 with error code LOAN_NOT_FOUND;"/>
<node TEXT="3- The loan's due date, renewals and status are unchanged."/>
</node>
</node>
</node>
</node>
<node TEXT="Open questions" POSITION="left">
<node TEXT="1- The API description (openapi.json) checks staff, fines, loan limit, same book, then availability: is that the order that decides which message a member sees when several rules refuse at once?"/>
<node TEXT="2- When no copy is on the shelf, should the borrow action be disabled, or stay available and show 'No copies of this book are available right now.' when used?"/>
<node TEXT="3- The Messages table has no entry for librarians or signed-out visitors: what should they see where members can borrow (no action, a sign-in link, a refusal message), and with what text?"/>
<node TEXT="4- Rule 9 only says staff don't borrow, and the API description lets librarians return any loan but not renew one: can staff return or renew a member's loan, for example at the desk?"/>
<node TEXT="5- Fines are added on return (rule 6), so a member who keeps an overdue book owes nothing and can still borrow: should unreturned overdue loans also block borrowing?"/>
<node TEXT="6- Rule 8 does not list fines on My loans: where does a member see what they owe, the fine a late return added, and the 'Pay fines' action?"/>
<node TEXT="7- Which time zone decides the calendar day for due dates, the 'Overdue' mark and fines, and so whether a book returned late in the evening of its due date is fined?"/>
<node TEXT="8- What load profile should the performance tests use for the 50 members (think time or request rate, ramp-up, duration), and does 'with no errors' also apply to borrowing, renewing and returning?"/>
</node>
</node>
</map>
