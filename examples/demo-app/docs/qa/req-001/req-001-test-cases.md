# REQ-001 - Borrow, renew and return books

- Environments: CI
- Test cases: 47

## Test data

1. Seeded accounts: member-1@library.test, member-2@library.test and member-3@library.test (member) and librarian@library.test (librarian), passwords from DEMO_MEMBER_PASSWORD and DEMO_LIBRARIAN_PASSWORD
2. Fixed API tokens from API_TOKEN_MEMBER (acts as member-1) and API_TOKEN_LIBRARIAN
3. Seeded books (data/books.json, 1 to 4 copies each): one with 3 copies, one with a single copy, and four different books with copies on the shelf for the loan limit
4. Loan states made per test by borrowing, then ageing with POST /api/test/loans/{id}/age (14 + N days makes a loan N days late): due today, 1 and 3 days late, renewed once
5. Fine balances made by late returns of aged loans: 0.00, 4.50 (9 days late), 5.00 (10 days late, or two returns 5 days late each), 7.50 (15 days late), and the cap at 20 and 21 days late
6. Test mode (DEMO_TEST_MODE=1): POST /api/test/reset before each test, and the 50 load-test members load-member-001@library.test to load-member-050@library.test for the load test

## Test cases

### 1. Verify a signed-in member can borrow a book from the catalog

[E2E] UI · Happy path > Borrow

Steps:

1. Sign in as member-1
2. Open the catalog and note the availability of the seeded book with 3 copies
3. Click [Borrow] on that book's card
4. Open My loans

Expected results:

1. The book appears in My loans with a due date 14 days after today and 1 renewal left
2. The catalog shows one copy fewer on the shelf for the book

### 2. Verify a signed-in member can borrow a book from its page

[E2E] UI · Happy path > Borrow

Steps:

1. Sign in as member-1
2. Open the page of the seeded book with 3 copies and note its availability
3. Click [Borrow] on the book's page
4. Open My loans

Expected results:

1. The book appears in My loans with a due date 14 days after today
2. The book's page shows one copy fewer on the shelf

### 3. Verify a member can borrow a book with a copy on the shelf

[API] API · Happy path > Borrow

Steps:

1. Authenticate as member-1
2. Send POST /api/loans with the bookId of the seeded book with 3 copies
3. Send GET /api/loans

Expected results:

1. POST /api/loans returns 201 with status active, borrowedOn today and dueOn 14 days after today
2. renewals is 0 and renewalsLeft is 1
3. GET /api/loans lists the new loan

### 4. Verify the catalog shows how many copies are on the shelf out of the total

[E2E] UI · Happy path > Availability

Steps:

1. Sign in as member-1
2. Open the catalog
3. Click [Borrow] on the card of the seeded book with 3 copies
4. Open the book's page
5. Click [Return] for the book on My loans
6. Open the catalog
7. Open the book's page

Expected results:

1. Every book on the catalog shows 'N of M available', for example '3 of 3 available' for a book with 3 copies and none on loan
2. After a member borrows one copy, the catalog and the book's page show '2 of 3 available'
3. After that copy is returned, both show '3 of 3 available' again

### 5. Verify borrowing takes one copy off the shelf and returning puts it back

[API] API · Happy path > Availability

Steps:

1. Authenticate as member-1
2. Send GET /api/books/{id} for the seeded book with 3 copies
3. Send GET /api/books with q set to the book's title
4. Send POST /api/loans with the book's bookId and keep the loan id
5. Send both GET requests again
6. Send POST /api/loans/{id}/return for the loan
7. Send both GET requests again

Expected results:

1. For a book with 3 copies, GET /api/books/{id} shows available 3, then 2 after a borrow, then 3 after the return
2. GET /api/books shows the same available count as GET /api/books/{id} at each step

### 6. Verify a member can renew a loan from My loans

[E2E] UI · Happy path > Renew

Steps:

1. Sign in as member-1
2. Borrow a book from the catalog
3. Open My loans and note the book's due date and renewals left
4. Click [Renew] for the book

Expected results:

1. The due date changes to 14 days after the previous due date
2. Renewals left changes from 1 to 0

### 7. Verify a renewal sets the due date 14 days after the current due date, not after today

[API] API · Happy path > Renew

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for a book with copies on the shelf and keep the loan id
3. Age the loan 5 days with POST /api/test/loans/{id}/age, so it is due in 9 days
4. Send POST /api/loans/{id}/renew

Expected results:

1. For a loan borrowed 5 days ago (due in 9 days), POST /api/loans/{id}/renew returns 200 with dueOn 23 days after today
2. renewals is 1 and renewalsLeft is 0

### 8. Verify a loan can be renewed on its due date

[API] API · Happy path > Renew

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for a book with copies on the shelf and keep the loan id
3. Age the loan 14 days with POST /api/test/loans/{id}/age, so it is due today
4. Send POST /api/loans/{id}/renew

Expected results:

1. For a loan due today, POST /api/loans/{id}/renew returns 200
2. The new dueOn is 14 days after today

### 9. Verify a member can return a book from My loans

[E2E] UI · Happy path > Return and fines

Steps:

1. Sign in as member-1
2. Borrow the seeded book with 3 copies from the catalog
3. Click [Return] for the book on My loans
4. Open the catalog

Expected results:

1. The book is no longer listed in My loans
2. The book's availability goes back up by one copy

### 10. Verify a return on or before the due date adds no fine

[API] API · Happy path > Return and fines

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for two different books with copies on the shelf and keep both loan ids
3. Send POST /api/loans/{id}/return for the first loan
4. Age the second loan 14 days with POST /api/test/loans/{id}/age, so it is due today
5. Send POST /api/loans/{id}/return for the second loan
6. Send GET /api/members/me/fines

Expected results:

1. POST /api/loans/{id}/return for a loan not yet due returns 200 with status returned, returnedOn today and fine 0
2. A loan returned on its due date also gets fine 0
3. GET /api/members/me/fines still shows outstanding 0

### 11. Verify a late return adds a fine of 0.50 for each day late

[API] API · Happy path > Return and fines

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for two different books with copies on the shelf and keep both loan ids
3. Age the first loan 15 days with POST /api/test/loans/{id}/age, so it is 1 day late
4. Send POST /api/loans/{id}/return for the first loan
5. Send GET /api/members/me/fines
6. Age the second loan 17 days, so it is 3 days late
7. Send POST /api/loans/{id}/return for the second loan
8. Send GET /api/members/me/fines again

Expected results:

1. A loan returned 1 day late gets fine 0.50
2. A loan returned 3 days late gets fine 1.50
3. Each fine is added to outstanding in GET /api/members/me/fines

### 12. Verify paying the fines lets a blocked member borrow again at once

[E2E] UI · Happy path > Fines block

Steps:

1. As member-1, send POST /api/loans for a book with copies on the shelf and keep the loan id
2. Age the loan 24 days with POST /api/test/loans/{id}/age, so it is 10 days late
3. As member-1, send POST /api/loans/{id}/return for the loan, so member-1 owes 5.00
4. Sign in as member-1
5. Click [Borrow] on another book's card in the catalog
6. Click [Pay fines] on My loans
7. Click [Borrow] on the same book's card in the catalog again
8. Open My loans

Expected results:

1. Owing 5.00, trying to borrow shows 'Pay your fines first: you owe 5.00.'
2. After 'Pay fines', the member owes 0.00
3. Borrowing right after succeeds and the book appears in My loans

### 13. Verify paying the fines lifts the block at once

[API] API · Happy path > Fines block

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for a book with copies on the shelf and keep the loan id
3. Age the loan 24 days with POST /api/test/loans/{id}/age, so it is 10 days late
4. Send POST /api/loans/{id}/return, so member-1 owes 5.00
5. Send POST /api/members/me/fines/pay
6. Send GET /api/members/me/fines
7. Send POST /api/loans for another book with copies on the shelf

Expected results:

1. Owing 5.00, POST /api/members/me/fines/pay returns 200 with paid 5.00 and outstanding 0
2. GET /api/members/me/fines then shows blocked false
3. POST /api/loans right after returns 201

### 14. Verify My loans lists the member's books on loan, earliest due date first

[E2E] UI · Happy path > My loans

Steps:

1. As member-1, send POST /api/loans for three different books with copies on the shelf and keep the loan ids
2. Age the first loan 14 days with POST /api/test/loans/{id}/age, so it is due today
3. As member-1, send POST /api/loans/{id}/renew for the second loan, so it is due 28 days from today
4. Sign in as member-1
5. Open My loans

Expected results:

1. Three loans with different due dates are listed earliest due date first
2. Each row shows the book, its due date and the renewals left: 1 for a new loan, 0 after a renewal

### 15. Verify My loans marks an overdue loan with the number of days late

[E2E] UI · Happy path > My loans

Steps:

1. As member-1, send POST /api/loans for two different books with copies on the shelf and keep both loan ids
2. Age the first loan 17 days with POST /api/test/loans/{id}/age, so it is 3 days late
3. Age the second loan 14 days, so it is due today
4. Sign in as member-1
5. Open My loans

Expected results:

1. A loan 3 days past its due date shows the 'Overdue' mark with 3 days late
2. A loan due today shows no 'Overdue' mark

### 16. Verify the member's loans are listed earliest due date first

[API] API · Happy path > My loans

Steps:

1. As member-2, send POST /api/loans for a book with copies on the shelf
2. As member-1, send POST /api/loans for three different books with copies on the shelf and keep the loan ids
3. As member-1, send POST /api/loans/{id}/renew for the first loan, so it is due 28 days from today
4. Age member-1's second loan 14 days with POST /api/test/loans/{id}/age, so it is due today
5. As member-1, send POST /api/loans/{id}/return for the third loan
6. As member-1, send GET /api/loans

Expected results:

1. GET /api/loans as member-1 returns only member-1's books on loan
2. Loans with different due dates come earliest dueOn first
3. A returned loan is not listed

### 17. Verify a loan reports whether it is overdue and by how many days

[API] API · Happy path > My loans

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for two different books with copies on the shelf and keep both loan ids
3. Age the first loan 14 days with POST /api/test/loans/{id}/age, so it is due today
4. Age the second loan 17 days, so it is 3 days late
5. Send GET /api/loans/{id} for each loan

Expected results:

1. A loan due today has overdue false and overdueDays 0
2. A loan 3 days past its due date has overdue true and overdueDays 3

### 18. Verify the catalog shows why a borrow is refused

[E2E] UI · Edge cases > Borrow

Steps:

1. As member-2, send POST /api/loans for the seeded book with a single copy
2. Sign in as member-1
3. Click [Borrow] on the card of the seeded book with 3 copies
4. Click [Borrow] on the same card again
5. Click [Borrow] on the card of the seeded book with a single copy
6. Borrow two more books with copies on the shelf from the catalog, so member-1 has 3 books on loan
7. Click [Borrow] on the card of a fourth book with copies on the shelf
8. Open My loans

Expected results:

1. With 3 books on loan, borrowing a fourth shows 'You already have 3 books on loan. Return one to borrow another.'
2. Borrowing a book the member already has on loan shows 'You already have this book on loan.'
3. Borrowing a book with no copy on the shelf shows 'No copies of this book are available right now.'
4. No loan is added to My loans

### 19. Verify the loan limit stops a member at 3 books on loan

[API] API · Edge cases > Borrow

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for two of the four different books with copies on the shelf
3. Send POST /api/loans for the third book
4. Send POST /api/loans for the fourth book
5. Send GET /api/loans

Expected results:

1. With 2 books on loan, POST /api/loans for a third book returns 201
2. With 3 books on loan, POST /api/loans returns 409 with error code LOAN_LIMIT_REACHED
3. The message is 'You already have 3 books on loan. Return one to borrow another.'
4. No fourth loan is created

### 20. Verify returning a book frees a place under the loan limit

[API] API · Edge cases > Borrow

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for three of the four different books with copies on the shelf and keep the loan ids
3. Send POST /api/loans/{id}/return for one of the loans
4. Send POST /api/loans for the fourth book
5. Send GET /api/loans

Expected results:

1. With 3 books on loan, after one is returned, POST /api/loans returns 201
2. GET /api/loans lists 3 books on loan again

### 21. Verify a member can't borrow a second copy of a book they have on loan

[API] API · Edge cases > Borrow

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for the seeded book with 3 copies
3. Send GET /api/books/{id} for the book and note available
4. Send POST /api/loans for the same book again
5. Send GET /api/loans and GET /api/books/{id} again

Expected results:

1. With copies of the book still on the shelf, POST /api/loans returns 409 with error code ALREADY_BORROWED
2. The message is 'You already have this book on loan.'
3. No second loan is created and the book's available count is unchanged

### 22. Verify the one-copy rule only applies to a book the member has on loan right now

[API] API · Edge cases > Borrow

Steps:

1. As member-1, send POST /api/loans for the seeded book with 3 copies and keep the loan id
2. As member-2, send POST /api/loans for the same book
3. As member-1, send POST /api/loans/{id}/return for the loan
4. As member-1, send POST /api/loans for the same book again

Expected results:

1. member-2 can borrow a copy of a book member-1 has on loan (201)
2. member-1 can borrow the same book again after returning it (201)

### 23. Verify borrowing is refused when no copy is on the shelf

[API] API · Edge cases > Borrow

Steps:

1. As member-2, send POST /api/loans for the seeded book with a single copy
2. As member-1, send POST /api/loans for the same book
3. As member-1, send GET /api/loans
4. Send GET /api/books/{id} for the book

Expected results:

1. For a book with 1 copy that another member has on loan, POST /api/loans returns 409 with error code NO_COPIES_AVAILABLE
2. The message is 'No copies of this book are available right now.'
3. No loan is created and available stays 0

### 24. Verify a signed-out visitor can't borrow a book

[API] API · Edge cases > Borrow

Steps:

1. As a signed-out visitor, send GET /api/books/{id} for the seeded book with 3 copies and note available
2. Send POST /api/loans for the book without a token or session cookie
3. Send GET /api/books/{id} for the book again
4. Send GET /api/loans as librarian@library.test

Expected results:

1. POST /api/loans without a token or session returns 401
2. No loan is created and the book's available count is unchanged

### 25. Verify a librarian can't borrow a book

[API] API · Edge cases > Borrow

Steps:

1. Authenticate as librarian@library.test
2. Send GET /api/books/{id} for the seeded book with 3 copies and note available
3. Send POST /api/loans for the book
4. Send GET /api/loans and GET /api/books/{id} again

Expected results:

1. POST /api/loans as librarian@library.test returns 403 with error code MEMBERS_ONLY
2. No loan is created and the book's available count is unchanged

### 26. Verify a librarian can't borrow from the catalog or a book's page

[E2E-COSTLY] UI (costly) · Edge cases > Borrow

Steps:

1. Sign in as librarian@library.test
2. Open the catalog and note the availability of the seeded book with 3 copies
3. Try to borrow the book from its card in the catalog
4. Open the book's page
5. Try to borrow the book from its page

Expected results:

1. No loan is created for librarian@library.test
2. The book's availability is unchanged

### 27. Verify only one of two members borrowing the last copy at the same time gets it

[API] API · Edge cases > Availability

Steps:

1. Authenticate as member-1 and as member-2
2. Send POST /api/loans for the seeded book with a single copy as both members at the same time
3. Send GET /api/books/{id} for the book
4. Send GET /api/loans as librarian@library.test

Expected results:

1. Two simultaneous POST /api/loans for a book with 1 copy on the shelf return one 201 and one 409 NO_COPIES_AVAILABLE
2. The book's available count is 0, never below
3. Exactly one active loan exists for the book

### 28. Verify the catalog's available filter follows the last copy being borrowed and returned

[API] API · Edge cases > Availability

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for the seeded book with a single copy and keep the loan id
3. Send GET /api/books with available=true and q set to the book's title
4. Send GET /api/books with available=false and q set to the book's title
5. Send POST /api/loans/{id}/return for the loan
6. Send GET /api/books with available=true and q set to the book's title again

Expected results:

1. After the only copy is borrowed, GET /api/books?available=true no longer lists the book and GET /api/books?available=false lists it
2. After the return, GET /api/books?available=true lists it again

### 29. Verify My loans shows why a renewal is refused

[E2E] UI · Edge cases > Renew

Steps:

1. As member-1, send POST /api/loans for two different books with copies on the shelf and keep both loan ids
2. As member-1, send POST /api/loans/{id}/renew for the first loan
3. Age the second loan 15 days with POST /api/test/loans/{id}/age, so it is 1 day late
4. Sign in as member-1
5. Open My loans and note both loans' due dates and renewals left
6. Click [Renew] for the first loan
7. Click [Renew] for the second loan

Expected results:

1. Renewing a loan that was already renewed shows 'This loan has already been renewed once.'
2. Renewing a loan 1 day past its due date shows 'Overdue loans cannot be renewed. Return the book instead.'
3. The due date and renewals left stay the same

### 30. Verify a loan can't be renewed a second time

[API] API · Edge cases > Renew

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for a book with copies on the shelf and keep the loan id
3. Send POST /api/loans/{id}/renew and note the new dueOn
4. Send POST /api/loans/{id}/renew again
5. Send GET /api/loans/{id}

Expected results:

1. A second POST /api/loans/{id}/renew returns 409 with error code RENEWAL_LIMIT_REACHED
2. The message is 'This loan has already been renewed once.'
3. dueOn stays as the first renewal set it

### 31. Verify an overdue loan can't be renewed

[API] API · Edge cases > Renew

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for a book with copies on the shelf and keep the loan id
3. Age the loan 15 days with POST /api/test/loans/{id}/age, so it is 1 day late, and note dueOn and renewalsLeft
4. Send POST /api/loans/{id}/renew
5. Send GET /api/loans/{id}

Expected results:

1. For a loan 1 day past its due date, POST /api/loans/{id}/renew returns 409 with error code LOAN_OVERDUE
2. The message is 'Overdue loans cannot be renewed. Return the book instead.'
3. dueOn and renewalsLeft are unchanged

### 32. Verify the fine stops at 10.00 per loan

[API] API · Edge cases > Return and fines

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for three different books with copies on the shelf and keep the loan ids
3. Age the loans 33, 34 and 35 days with POST /api/test/loans/{id}/age, so they are 19, 20 and 21 days late
4. Send POST /api/loans/{id}/return for each loan

Expected results:

1. A loan returned 19 days late gets fine 9.50
2. A loan returned 20 days late gets fine 10.00
3. A loan returned 21 days late gets fine 10.00

### 33. Verify a renewed loan's fine counts the days late from the renewed due date

[API] API · Edge cases > Return and fines

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for a book with copies on the shelf and keep the loan id
3. Send POST /api/loans/{id}/renew, so the loan is due 28 days from today
4. Age the loan 30 days with POST /api/test/loans/{id}/age, so it is 2 days past its renewed due date
5. Send POST /api/loans/{id}/return

Expected results:

1. A renewed loan returned 2 days after its new due date gets fine 1.00, not 8.00

### 34. Verify a loan can't be returned twice

[API] API · Edge cases > Return and fines

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for the seeded book with 3 copies and keep the loan id
3. Age the loan 15 days with POST /api/test/loans/{id}/age, so it is 1 day late
4. Send POST /api/loans/{id}/return
5. Send POST /api/loans/{id}/return again
6. Send GET /api/books/{id} for the book and GET /api/members/me/fines

Expected results:

1. A second POST /api/loans/{id}/return returns 409 with error code LOAN_NOT_ACTIVE
2. The book's available count went up by one copy only
3. No second fine is added

### 35. Verify a member who owes 5.00 or more can't borrow

[API] API · Edge cases > Fines block

Steps:

1. As member-1, send POST /api/loans for a book with copies on the shelf and keep the loan id
2. Age the loan 24 days with POST /api/test/loans/{id}/age, so it is 10 days late
3. As member-1, send POST /api/loans/{id}/return, so member-1 owes 5.00
4. As member-1, send POST /api/loans for another book with copies on the shelf
5. As member-2, send POST /api/loans for a book with copies on the shelf and keep the loan id
6. Age member-2's loan 29 days, so it is 15 days late
7. As member-2, send POST /api/loans/{id}/return, so member-2 owes 7.50
8. As member-2, send POST /api/loans for another book with copies on the shelf
9. Send GET /api/loans as member-1 and as member-2

Expected results:

1. Owing exactly 5.00, POST /api/loans returns 403 with error code FINES_UNPAID
2. The message is 'Pay your fines first: you owe 5.00.'
3. Owing 7.50, the message is 'Pay your fines first: you owe 7.50.'
4. No loan is created

### 36. Verify a member who owes 5.00 or more can't renew

[API] API · Edge cases > Fines block

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for two different books with copies on the shelf and keep both loan ids
3. Age the first loan 24 days with POST /api/test/loans/{id}/age, so it is 10 days late
4. Send POST /api/loans/{id}/return for the first loan, so member-1 owes 5.00
5. Send POST /api/loans/{id}/renew for the second loan
6. Send GET /api/loans/{id} for the second loan

Expected results:

1. Owing 5.00, POST /api/loans/{id}/renew returns 403 with error code FINES_UNPAID and the message 'Pay your fines first: you owe 5.00.'
2. dueOn and renewalsLeft are unchanged

### 37. Verify a member who owes 4.50 can still borrow and renew

[API] API · Edge cases > Fines block

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for a book with copies on the shelf and keep the loan id
3. Age the loan 23 days with POST /api/test/loans/{id}/age, so it is 9 days late
4. Send POST /api/loans/{id}/return, so member-1 owes 4.50
5. Send POST /api/loans for another book with copies on the shelf and keep the loan id
6. Send POST /api/loans/{id}/renew for the new loan

Expected results:

1. Owing 4.50, POST /api/loans returns 201
2. Owing 4.50, POST /api/loans/{id}/renew returns 200

### 38. Verify fines from several late returns add up toward the block

[API] API · Edge cases > Fines block

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for two different books with copies on the shelf and keep both loan ids
3. Age both loans 19 days with POST /api/test/loans/{id}/age, so each is 5 days late
4. Send POST /api/loans/{id}/return for both loans
5. Send GET /api/members/me/fines
6. Send POST /api/loans for a third book with copies on the shelf

Expected results:

1. After two returns 5 days late each, GET /api/members/me/fines shows outstanding 5.00 and blocked true
2. POST /api/loans then returns 403 with error code FINES_UNPAID

### 39. Verify a member who owes 5.00 or more can still return a book

[API] API · Edge cases > Fines block

Steps:

1. Authenticate as member-1
2. Send POST /api/loans for two different books with copies on the shelf and keep both loan ids
3. Age the first loan 24 days with POST /api/test/loans/{id}/age, so it is 10 days late
4. Send POST /api/loans/{id}/return for the first loan, so member-1 owes 5.00
5. Send GET /api/books/{id} for the second book and note available
6. Send POST /api/loans/{id}/return for the second loan
7. Send GET /api/books/{id} for the second book again

Expected results:

1. Owing 5.00, POST /api/loans/{id}/return returns 200 with status returned
2. The copy goes back on the shelf

### 40. Verify catalog search answers in under 300 ms at the 95th percentile with 50 members searching at the same time

[API] API · Non-functional

Steps:

1. Authenticate the 50 load-test members, load-member-001@library.test to load-member-050@library.test
2. Run a load test in CI in which the 50 members search the catalog with GET /api/books at the same time
3. Read the 95th percentile response time and the error rate of GET /api/books from the load-test results

Expected results:

1. The 95th percentile response time of catalog searches is under 300 ms
2. The error rate is 0 %: no search fails or times out

### 41. Verify borrowing, renewing and returning answer in under 500 ms at the 95th percentile with 50 members at the same time

[API] API · Non-functional

Steps:

1. Authenticate the 50 load-test members, load-member-001@library.test to load-member-050@library.test
2. Run a load test in CI in which the 50 members borrow, renew and return books at the same time with POST /api/loans, POST /api/loans/{id}/renew and POST /api/loans/{id}/return
3. Read the 95th percentile response time of each of the three requests from the load-test results

Expected results:

1. POST /api/loans answers in under 500 ms at the 95th percentile
2. POST /api/loans/{id}/renew answers in under 500 ms at the 95th percentile
3. POST /api/loans/{id}/return answers in under 500 ms at the 95th percentile

### 42. Verify the catalog and My loans pages meet the 'good' Core Web Vitals thresholds on a desktop browser

[E2E] UI · Non-functional

Steps:

1. Sign in as member-1 in a desktop browser
2. Open the catalog and measure Largest Contentful Paint, Cumulative Layout Shift and Interaction to Next Paint
3. Open My loans and measure the same three metrics

Expected results:

1. Largest Contentful Paint is 2.5 s or less on both pages
2. Cumulative Layout Shift is 0.1 or less on both pages
3. Interaction to Next Paint is 200 ms or less on both pages

### 43. Verify a member can borrow, renew, return and pay fines with the keyboard alone

[E2E] UI · Non-functional

Steps:

1. As member-1, send POST /api/loans for a book with copies on the shelf and keep the loan id
2. Age the loan 23 days with POST /api/test/loans/{id}/age, so it is 9 days late
3. As member-1, send POST /api/loans/{id}/return, so member-1 owes 4.50 and can still borrow and renew
4. Sign in as member-1 with the keyboard alone
5. Move through every link and button on the catalog with Tab and Shift+Tab
6. Press Enter on [Borrow] for a book
7. Move through every link and button on that book's page with Tab and Shift+Tab
8. Move through every link and button on My loans with Tab and Shift+Tab
9. Press Enter on [Renew] for the loan
10. Press Space on [Return] for the loan
11. Press Enter on [Pay fines]

Expected results:

1. Every link and button on the catalog, a book's page and My loans can be reached with Tab and Shift+Tab
2. Borrow, renew, return and 'Pay fines' complete with Enter or Space, without a mouse
3. Focus is never trapped: Tab always moves on to the next control

### 44. Verify the catalog, a book's page, My loans and the sign-in page pass an automated WCAG 2.2 AA scan

[E2E] UI · Non-functional

Steps:

1. As a signed-out visitor, run an automated WCAG 2.2 AA scan on the sign-in page
2. Sign in as member-1
3. Run the scan on the catalog
4. Click [Borrow] on the page of the seeded book with 3 copies
5. Run the scan on the book's page
6. Click [Borrow] on the same page again, so 'You already have this book on loan.' is shown
7. Run the scan again with the message on screen
8. Run the scan on My loans

Expected results:

1. The scan reports no WCAG 2.2 A or AA violations on any of the four pages
2. The scan reports none with a refusal message on screen

### 45. Verify borrowing, renewing and returning work with a screen reader

[MANUAL] Manual · Non-functional

Steps:

1. As member-1, send POST /api/loans for a book with copies on the shelf and keep the loan id
2. Age the loan 17 days with POST /api/test/loans/{id}/age, so it is 3 days late
3. Turn on a screen reader
4. Sign in as member-1
5. On the catalog, move to the seeded book with 3 copies and listen to its availability
6. Press [Borrow] for the book
7. Press [Borrow] for the same book again and listen for the refusal message
8. On My loans, move through both loans and listen to their due dates, renewals left and the 'Overdue' mark
9. Press [Renew] for the overdue loan and listen for the refusal message
10. Press [Renew] for the new loan
11. Press [Renew] for the new loan again and listen for the refusal message
12. Press [Return] for the overdue loan

Expected results:

1. The availability, due dates, renewals left and the 'Overdue' mark are read out
2. Every refusal message is announced when it appears, without moving focus by hand

### 46. Verify the keyboard focus is always visible on the catalog, a book's page and My loans

[MANUAL] Manual · Non-functional

Steps:

1. As member-1, send POST /api/loans for two different books with copies on the shelf and keep both loan ids
2. Age the first loan 15 days with POST /api/test/loans/{id}/age, so it is 1 day late
3. As member-1, send POST /api/loans/{id}/return for the first loan, so member-1 owes 0.50 and [Pay fines] is shown
4. Sign in as member-1
5. Press Tab through every link and button on the catalog and look at each focused control
6. Press Tab through every link and button on a book's page and look at each focused control
7. Press Tab through every link and button on My loans and look at each focused control

Expected results:

1. Every focused link and button shows a visible focus indicator
2. The focused control is never hidden behind other content

### 47. Verify a member can't see, renew or return another member's loan

[API] API · Non-functional

Steps:

1. As member-2, send POST /api/loans for a book with copies on the shelf and keep the loan id
2. As member-1, send GET /api/loans/{id} for member-2's loan
3. As member-1, send POST /api/loans/{id}/renew for that loan
4. As member-1, send POST /api/loans/{id}/return for that loan
5. As member-2, send GET /api/loans/{id} for the loan

Expected results:

1. GET /api/loans/{id} for another member's loan returns 404 with error code LOAN_NOT_FOUND
2. POST /api/loans/{id}/renew and POST /api/loans/{id}/return for that loan also return 404 with error code LOAN_NOT_FOUND
3. The loan's due date, renewals and status are unchanged

## Open questions

1. The API description (openapi.json) checks staff, fines, loan limit, same book, then availability: is that the order that decides which message a member sees when several rules refuse at once?
2. When no copy is on the shelf, should the borrow action be disabled, or stay available and show 'No copies of this book are available right now.' when used?
3. The Messages table has no entry for librarians or signed-out visitors: what should they see where members can borrow (no action, a sign-in link, a refusal message), and with what text?
4. Rule 9 only says staff don't borrow, and the API description lets librarians return any loan but not renew one: can staff return or renew a member's loan, for example at the desk?
5. Fines are added on return (rule 6), so a member who keeps an overdue book owes nothing and can still borrow: should unreturned overdue loans also block borrowing?
6. Rule 8 does not list fines on My loans: where does a member see what they owe, the fine a late return added, and the 'Pay fines' action?
7. Which time zone decides the calendar day for due dates, the 'Overdue' mark and fines, and so whether a book returned late in the evening of its due date is fined?
8. What load profile should the performance tests use for the 50 members (think time or request rate, ramp-up, duration), and does 'with no errors' also apply to borrowing, renewing and returning?
