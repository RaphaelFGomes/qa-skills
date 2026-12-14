# Transcript: acceptance-criteria

What running the skill on the REQ-001 mindmap looks like inside the Demo Library project
(`examples/demo-app/` is the project root, so paths below are relative to it). The outputs are in
[docs/qa/req-001/](../demo-app/docs/qa/req-001/).

## Prompt

```
/qa:acceptance-criteria docs/qa/req-001/req-001-mindmap.txt
```

## Step 0: settings

- No `.qa-skills.yml` in the project, so the defaults apply: artifacts folder `docs/qa`, the
  requirement found by its ID, and the actor the requirement names (a member).
- The skill asked for no setting, so it had nothing to offer to save at the end.

## Step 1: sources

- Mindmap: `docs/qa/req-001/req-001-mindmap.txt`, read in full. Root
  `REQ-001 - Borrow, renew and return books`; slug `req-001`, from the mindmap's folder.
- Requirement: Glob `**/*REQ-001*.md` (excluding `node_modules`) found
  `docs/requirements/REQ-001-borrow-renew-return.md`, read in full.
- No prototype or notes were given.

## Steps 2 and 3: cases and scenarios

- 49 cases under `Scenarios`: [E2E] 13 · [API] 31 · [E2E-COSTLY] 1 · [UNIT] 2 · [MANUAL] 2. Each
  one became exactly one AC.
- Both [UNIT] cases state rules a member can see (the due date; the days late and the fine), so
  they are kept as `@unit` scenarios, rewritten in those terms. Nothing is left out.
- 12 cases apply one check to several inputs, so they are Scenario Outlines with one Examples row
  per expected result.
- `Test data` fed the `Given` steps; the 8 `Open questions` are carried over. `Strategy`, `Risks`
  and `Environments` are not ACs.

## Step 4: preview

`````
## Acceptance criteria — REQ-001 - Borrow, renew and return books

Scenarios: 49 (12 outlines) — @e2e 13 · @api 31 · @e2e-costly 1 · @unit 2 · @manual 2
Sections: Borrow, Availability, Renew, Return and fines, Fines block, My loans, Non-functional
Sources: docs/qa/req-001/req-001-mindmap.txt · docs/requirements/REQ-001-borrow-renew-return.md

Needs your review:
- AC 11, AC 12: REQ-001 rule 9 says "Library staff accounts"; the mindmap says "librarian" (librarian@library.test). The requirement decides wording, so both ACs say "library staff account".
- AC 13: the [UNIT] case is rewritten as the due date a member gets when borrowing or renewing.
- AC 30: the [UNIT] case is rewritten as the days late and the fine a member gets when returning.
- AC 33, row 7.50: the mindmap gives only the message for 7.50; the row also expects status 403 and "FINES_UNPAID", which the mindmap lists for 5.00.
- AC 45, AC 47, AC 48: REQ-001 says every page works with a keyboard and a screen reader; these cases cover the loan pages and flows, and only AC 46 (the WCAG scan) includes the sign-in page. The mindmap decides scope, so the ACs keep it.

Suggested merges:
- AC 7 and AC 9 differ only in data (the starting state, error code and message); say "merge" to make one Scenario Outline.
- AC 10 and AC 11 differ only in data (who tries to borrow, the status and the error code); say "merge" to make one Scenario Outline.
- AC 22 and AC 23 differ only in data (the loan state, error code and message); say "merge" to make one Scenario Outline.

Open questions:
- The API description (openapi.json) checks staff, fines, loan limit, same book, then availability: is that the order that decides which message a member sees when several rules refuse at once?
- When no copy is on the shelf, should the borrow action be disabled, or stay available and show 'No copies of this book are available right now.' when used?
- The Messages table has no entry for librarians or signed-out visitors: what should they see where members can borrow (no action, a sign-in link, a refusal message), and with what text?
- Rule 9 only says staff don't borrow, and the API description lets librarians return any loan but not renew one: can staff return or renew a member's loan, for example at the desk?
- Fines are added on return (rule 6), so a member who keeps an overdue book owes nothing and can still borrow: should unreturned overdue loans also block borrowing?
- Rule 8 does not list fines on My loans: where does a member see what they owe, the fine a late return added, and the 'Pay fines' action?
- Which time zone decides the calendar day for due dates, the 'Overdue' mark and fines, and so whether a book returned late in the evening of its due date is fined?
- What load profile should the performance tests use for the 50 members (think time or request rate, ramp-up, duration), and does 'with no errors' also apply to borrowing, renewing and returning?

````markdown
# REQ-001 - Borrow, renew and return books — Acceptance criteria

- Source mindmap: `docs/qa/req-001/req-001-mindmap.txt`
- Requirement: `docs/requirements/REQ-001-borrow-renew-return.md`

## Borrow

### AC 1. A signed-in member can borrow a book from the catalog

```gherkin
@e2e
Scenario: A signed-in member can borrow a book from the catalog
  Given a member is signed in
  And a book has at least one copy on the shelf
  When the member borrows the book from the catalog
  Then the book appears in My loans with a due date 14 days after today and 1 renewal left
  And the catalog shows one copy fewer on the shelf for the book
```

### AC 2. A signed-in member can borrow a book from its page

```gherkin
@e2e
Scenario: A signed-in member can borrow a book from its page
  Given a member is signed in
  And a book has at least one copy on the shelf
  When the member borrows the book from its page
  Then the book appears in My loans with a due date 14 days after today
  And the book's page shows one copy fewer on the shelf
```

### AC 3. A member can borrow a book with a copy on the shelf

```gherkin
@api
Scenario: A member can borrow a book with a copy on the shelf
  Given a member is signed in
  And a book has a copy on the shelf
  When the member borrows the book
  Then the borrow succeeds with status 201 and an "active" loan, borrowed today and due 14 days after today
  And the loan has 0 renewals and 1 renewal left
  And the member's list of loans includes the new loan
```

### AC 4. The catalog shows why a borrow is refused

```gherkin
@e2e
Scenario Outline: The catalog shows why a borrow is refused
  Given a member <situation>
  When the member tries to borrow <book> from the catalog
  Then the catalog shows "<message>"
  And no loan is added to My loans

  Examples:
    | situation                  | book                             | message                                                         |
    | has 3 books on loan        | a fourth book                    | You already have 3 books on loan. Return one to borrow another. |
    | already has a book on loan | that same book                   | You already have this book on loan.                             |
    | is signed in               | a book with no copy on the shelf | No copies of this book are available right now.                 |
```

### AC 5. The loan limit stops a member at 3 books on loan

```gherkin
@api
Scenario: The loan limit stops a member at 3 books on loan
  Given a member has 2 books on loan
  When the member borrows a third book and then tries to borrow a fourth
  Then the borrow of the third book succeeds with status 201
  And the borrow of the fourth is refused with status 409 and error code "LOAN_LIMIT_REACHED"
  And the message is "You already have 3 books on loan. Return one to borrow another."
  And no fourth loan is created
```

### AC 6. Returning a book frees a place under the loan limit

```gherkin
@api
Scenario: Returning a book frees a place under the loan limit
  Given a member has 3 books on loan
  When the member returns one of them and then borrows another book
  Then the borrow succeeds with status 201
  And the member's list of loans shows 3 books on loan again
```

### AC 7. A member can't borrow a second copy of a book they have on loan

```gherkin
@api
Scenario: A member can't borrow a second copy of a book they have on loan
  Given a member has a book on loan
  And copies of the book are still on the shelf
  When the member tries to borrow the same book again
  Then the borrow is refused with status 409 and error code "ALREADY_BORROWED"
  And the message is "You already have this book on loan."
  And no second loan is created and the book's available count is unchanged
```

### AC 8. The one-copy rule only applies to a book the member has on loan right now

```gherkin
@api
Scenario Outline: The one-copy rule only applies to a book the member has on loan right now
  Given <situation>
  When <borrower> borrows a copy of that book
  Then the borrow succeeds with status 201

  Examples:
    | situation                                     | borrower       |
    | a member has a book on loan                   | another member |
    | a member has returned a book they had on loan | the member     |
```

### AC 9. Borrowing is refused when no copy is on the shelf

```gherkin
@api
Scenario: Borrowing is refused when no copy is on the shelf
  Given a book has 1 copy and another member has it on loan
  When a member tries to borrow the book
  Then the borrow is refused with status 409 and error code "NO_COPIES_AVAILABLE"
  And the message is "No copies of this book are available right now."
  And no loan is created and the book's available count stays 0
```

### AC 10. A signed-out visitor can't borrow a book

```gherkin
@api
Scenario: A signed-out visitor can't borrow a book
  Given a visitor is not signed in
  When the visitor tries to borrow a book
  Then the borrow is refused with status 401
  And no loan is created and the book's available count is unchanged
```

### AC 11. A library staff account can't borrow a book

```gherkin
@api
Scenario: A library staff account can't borrow a book
  Given a library staff account is signed in
  When the staff account tries to borrow a book
  Then the borrow is refused with status 403 and error code "MEMBERS_ONLY"
  And no loan is created and the book's available count is unchanged
```

### AC 12. A library staff account can't borrow from the catalog or a book's page

```gherkin
@e2e-costly
Scenario: A library staff account can't borrow from the catalog or a book's page
  Given a library staff account is signed in
  When the staff account tries to borrow a book from the catalog or from the book's page
  Then no loan is created for the staff account
  And the book's availability is unchanged
```

### AC 13. Due dates count 14 calendar days across month and year ends <!-- REVIEW -->

```gherkin
@unit
Scenario Outline: Due dates count 14 calendar days across month and year ends
  Given <starting state>
  When <event>
  Then the loan is due on <due date>

  Examples:
    | starting state                        | event                      | due date   |
    | today is 2026-12-20                   | a member borrows a book    | 2027-01-03 |
    | today is 2027-02-20                   | a member borrows a book    | 2027-03-06 |
    | today is 2028-02-20 (leap year)       | a member borrows a book    | 2028-03-05 |
    | a member has a loan due on 2026-12-25 | the member renews the loan | 2027-01-08 |
```

## Availability

### AC 14. The catalog shows how many copies are on the shelf out of the total

```gherkin
@e2e
Scenario: The catalog shows how many copies are on the shelf out of the total
  Given a book has 3 copies and none of them is on loan
  When a member borrows one copy and then returns it
  Then before the borrow, every book on the catalog shows "N of M available", with "3 of 3 available" for the book
  And after the borrow, the catalog and the book's page show "2 of 3 available"
  And after the return, both show "3 of 3 available" again
```

### AC 15. Borrowing takes one copy off the shelf and returning puts it back

```gherkin
@api
Scenario: Borrowing takes one copy off the shelf and returning puts it back
  Given a book has 3 copies and none of them is on loan
  When a member borrows one copy and then returns it
  Then the book's available count is 3 before the borrow, 2 after the borrow and 3 after the return
  And the catalog search shows the same available count as the book at each step
```

### AC 16. Only one of two members borrowing the last copy at the same time gets it

```gherkin
@api
Scenario: Only one of two members borrowing the last copy at the same time gets it
  Given a book has 1 copy on the shelf
  When two members borrow the book at the same time
  Then one borrow succeeds with status 201 and the other is refused with status 409 and error code "NO_COPIES_AVAILABLE"
  And the book's available count is 0, never below
  And exactly one active loan exists for the book
```

### AC 17. The catalog's available filter follows the last copy being borrowed and returned

```gherkin
@api
Scenario: The catalog's available filter follows the last copy being borrowed and returned
  Given a book has a single copy and it is on the shelf
  When a member borrows that copy and then returns it
  Then after the borrow, a catalog search for available books no longer lists the book and a search for unavailable books lists it
  And after the return, the search for available books lists it again
```

## Renew

### AC 18. A member can renew a loan from My loans

```gherkin
@e2e
Scenario: A member can renew a loan from My loans
  Given a member has a loan with 1 renewal left that is not overdue
  When the member renews the loan from My loans
  Then the due date changes to 14 days after the previous due date
  And the renewals left change from 1 to 0
```

### AC 19. A renewal sets the due date 14 days after the current due date, not after today

```gherkin
@api
Scenario: A renewal sets the due date 14 days after the current due date, not after today
  Given a member has a loan borrowed 5 days ago, due in 9 days
  When the member renews the loan
  Then the renewal succeeds with status 200 and the loan is due 23 days after today
  And the loan has 1 renewal and 0 renewals left
```

### AC 20. A loan can be renewed on its due date

```gherkin
@api
Scenario: A loan can be renewed on its due date
  Given a member has a loan due today
  When the member renews the loan
  Then the renewal succeeds with status 200
  And the new due date is 14 days after today
```

### AC 21. My loans shows why a renewal is refused

```gherkin
@e2e
Scenario Outline: My loans shows why a renewal is refused
  Given a member has a loan that <loan state>
  When the member tries to renew the loan from My loans
  Then My loans shows "<message>"
  And the due date and renewals left stay the same

  Examples:
    | loan state                 | message                                                   |
    | was already renewed        | This loan has already been renewed once.                  |
    | is 1 day past its due date | Overdue loans cannot be renewed. Return the book instead. |
```

### AC 22. A loan can't be renewed a second time

```gherkin
@api
Scenario: A loan can't be renewed a second time
  Given a member has a loan that was already renewed once
  When the member tries to renew the loan again
  Then the renewal is refused with status 409 and error code "RENEWAL_LIMIT_REACHED"
  And the message is "This loan has already been renewed once."
  And the due date stays as the first renewal set it
```

### AC 23. An overdue loan can't be renewed

```gherkin
@api
Scenario: An overdue loan can't be renewed
  Given a member has a loan 1 day past its due date
  When the member tries to renew the loan
  Then the renewal is refused with status 409 and error code "LOAN_OVERDUE"
  And the message is "Overdue loans cannot be renewed. Return the book instead."
  And the due date and the renewals left are unchanged
```

## Return and fines

### AC 24. A member can return a book from My loans

```gherkin
@e2e
Scenario: A member can return a book from My loans
  Given a member has a book on loan
  When the member returns the book from My loans
  Then the book is no longer listed in My loans
  And the book's availability goes back up by one copy
```

### AC 25. A return on or before the due date adds no fine

```gherkin
@api
Scenario: A return on or before the due date adds no fine
  Given a member owes nothing in fines
  And the member has a loan not yet due and a loan due today
  When the member returns both books
  Then the loan not yet due is returned with status 200, loan status "returned", a return date of today and a fine of "0"
  And the loan returned on its due date also gets a fine of "0"
  And the member's outstanding fines are still "0"
```

### AC 26. A late return adds a fine of 0.50 for each day late

```gherkin
@api
Scenario Outline: A late return adds a fine of 0.50 for each day late
  Given a member has a loan <days late> late
  When the member returns the book
  Then the loan gets a fine of "<fine>"
  And the fine is added to the member's outstanding fines

  Examples:
    | days late | fine |
    | 1 day     | 0.50 |
    | 3 days    | 1.50 |
```

### AC 27. The fine stops at 10.00 per loan

```gherkin
@api
Scenario Outline: The fine stops at 10.00 per loan
  Given a member has a loan <days late> late
  When the member returns the book
  Then the loan gets a fine of "<fine>"

  Examples:
    | days late | fine  |
    | 19 days   | 9.50  |
    | 20 days   | 10.00 |
    | 21 days   | 10.00 |
```

### AC 28. A renewed loan's fine counts the days late from the renewed due date

```gherkin
@api
Scenario: A renewed loan's fine counts the days late from the renewed due date
  Given a member has a renewed loan 2 days past its new due date
  When the member returns the book
  Then the loan gets a fine of "1.00", not "8.00"
```

### AC 29. A loan can't be returned twice

```gherkin
@api
Scenario: A loan can't be returned twice
  Given a member has returned a book
  When the member tries to return the same loan again
  Then the return is refused with status 409 and error code "LOAN_NOT_ACTIVE"
  And the book's available count went up by one copy only
  And no second fine is added
```

### AC 30. Days late count calendar days across month and year ends <!-- REVIEW -->

```gherkin
@unit
Scenario Outline: Days late count calendar days across month and year ends
  Given a member has a loan due on <due date>
  When the member returns the book on <return date>
  Then the return is <days late> late
  And the loan gets a fine of "<fine>"

  Examples:
    | due date   | return date            | days late | fine |
    | 2026-12-30 | 2027-01-02             | 3 days    | 1.50 |
    | 2028-02-28 | 2028-03-01 (leap year) | 2 days    | 1.00 |
    | 2027-02-28 | 2027-03-01             | 1 day     | 0.50 |
```

## Fines block

### AC 31. Paying the fines lets a blocked member borrow again at once

```gherkin
@e2e
Scenario: Paying the fines lets a blocked member borrow again at once
  Given a member owes "5.00" in fines
  When the member tries to borrow a book, then uses "Pay fines" and borrows the book again
  Then the first try shows "Pay your fines first: you owe 5.00."
  And after "Pay fines" the member owes "0.00"
  And the borrow right after succeeds and the book appears in My loans
```

### AC 32. Paying the fines lifts the block at once

```gherkin
@api
Scenario: Paying the fines lifts the block at once
  Given a member owes "5.00" in fines
  When the member pays the fines
  Then the payment succeeds with status 200, with "5.00" paid and "0" outstanding
  And the member's fines then show the member is no longer blocked
  And a borrow right after succeeds with status 201
```

### AC 33. A member who owes 5.00 or more can't borrow

```gherkin
@api
Scenario Outline: A member who owes 5.00 or more can't borrow
  Given a member owes exactly "<amount owed>" in fines
  When the member tries to borrow a book
  Then the borrow is refused with status 403 and error code "FINES_UNPAID"
  And the message is "Pay your fines first: you owe <amount owed>."
  And no loan is created

  Examples:
    | amount owed |
    | 5.00        |
    | 7.50        | <!-- REVIEW -->
```

### AC 34. A member who owes 5.00 or more can't renew

```gherkin
@api
Scenario: A member who owes 5.00 or more can't renew
  Given a member owes "5.00" in fines
  And the member has a book on loan
  When the member tries to renew the loan
  Then the renewal is refused with status 403, error code "FINES_UNPAID" and the message "Pay your fines first: you owe 5.00."
  And the due date and the renewals left are unchanged
```

### AC 35. A member who owes 4.50 can still borrow and renew

```gherkin
@api
Scenario Outline: A member who owes 4.50 can still borrow and renew
  Given a member owes "4.50" in fines
  When the member <action>
  Then the <request> succeeds with status <status>

  Examples:
    | action                    | request | status |
    | borrows a book            | borrow  | 201    |
    | renews one of their loans | renewal | 200    |
```

### AC 36. Fines from several late returns add up toward the block

```gherkin
@api
Scenario: Fines from several late returns add up toward the block
  Given a member owes nothing in fines
  And the member has two loans that are 5 days late each
  When the member returns both books
  Then the member's outstanding fines are "5.00" and the member is blocked
  And a borrow after that is refused with status 403 and error code "FINES_UNPAID"
```

### AC 37. A member who owes 5.00 or more can still return a book

```gherkin
@api
Scenario: A member who owes 5.00 or more can still return a book
  Given a member owes "5.00" in fines
  And the member has a book on loan
  When the member returns the book
  Then the return succeeds with status 200 and loan status "returned"
  And the copy goes back on the shelf
```

## My loans

### AC 38. My loans lists the member's books on loan, earliest due date first

```gherkin
@e2e
Scenario: My loans lists the member's books on loan, earliest due date first
  Given a member has three loans with different due dates, one of them renewed
  When the member views My loans
  Then the three loans are listed earliest due date first
  And each row shows the book, its due date and the renewals left: 1 for a new loan, 0 after a renewal
```

### AC 39. My loans marks an overdue loan with the number of days late

```gherkin
@e2e
Scenario Outline: My loans marks an overdue loan with the number of days late
  Given a member has a loan <loan state>
  When the member views My loans
  Then the loan shows <overdue mark>

  Examples:
    | loan state               | overdue mark                        |
    | 3 days past its due date | the "Overdue" mark with 3 days late |
    | due today                | no "Overdue" mark                   |
```

### AC 40. The member's loans are listed earliest due date first

```gherkin
@api
Scenario: The member's loans are listed earliest due date first
  Given a member has books on loan with different due dates and a returned loan
  And another member has books on loan
  When the member lists their loans
  Then only the member's own books on loan are listed
  And loans with different due dates come earliest due date first
  And the returned loan is not listed
```

### AC 41. A loan reports whether it is overdue and by how many days

```gherkin
@api
Scenario Outline: A loan reports whether it is overdue and by how many days
  Given a member has a loan <loan state>
  When the member retrieves the loan
  Then the loan reports overdue "<overdue>" and overdue days "<overdue days>"

  Examples:
    | loan state               | overdue | overdue days |
    | due today                | false   | 0            |
    | 3 days past its due date | true    | 3            |
```

## Non-functional

### AC 42. Catalog search answers in under 300 ms at the 95th percentile with 50 members searching at the same time

```gherkin
@api
Scenario: Catalog search answers in under 300 ms at the 95th percentile with 50 members searching at the same time
  Given 50 members are searching the catalog at the same time
  When a member searches the catalog
  Then the 95th percentile response time of catalog searches is under 300 ms
  And the error rate is 0 %: no search fails or times out
```

### AC 43. Borrowing, renewing and returning answer in under 500 ms at the 95th percentile with 50 members at the same time

```gherkin
@api
Scenario Outline: Borrowing, renewing and returning answer in under 500 ms at the 95th percentile with 50 members at the same time
  Given 50 members are borrowing, renewing and returning books at the same time
  When a member <action>
  Then the <request> answers in under 500 ms at the 95th percentile

  Examples:
    | action         | request |
    | borrows a book | borrow  |
    | renews a loan  | renewal |
    | returns a book | return  |
```

### AC 44. The catalog and My loans pages meet the "good" Core Web Vitals thresholds on a desktop browser

```gherkin
@e2e
Scenario: The catalog and My loans pages meet the "good" Core Web Vitals thresholds on a desktop browser
  Given a member is signed in on a desktop browser
  When the member loads and uses the catalog and My loans pages
  Then Largest Contentful Paint is 2.5 s or less on both pages
  And Cumulative Layout Shift is 0.1 or less on both pages
  And Interaction to Next Paint is 200 ms or less on both pages
```

### AC 45. A member can borrow, renew, return and pay fines with the keyboard alone

```gherkin
@e2e
Scenario: A member can borrow, renew, return and pay fines with the keyboard alone
  Given a signed-in member uses only the keyboard
  When the member borrows, renews and returns a book and pays fines
  Then every link and button on the catalog, a book's page and My loans can be reached with Tab and Shift+Tab
  And borrow, renew, return and "Pay fines" complete with Enter or Space, without a mouse
  And focus is never trapped: Tab always moves on to the next control
```

### AC 46. The catalog, a book's page, My loans and the sign-in page pass an automated WCAG 2.2 AA scan

```gherkin
@e2e
Scenario: The catalog, a book's page, My loans and the sign-in page pass an automated WCAG 2.2 AA scan
  Given the catalog, a book's page, My loans and the sign-in page are each open in a browser
  When an automated WCAG 2.2 AA scan checks each page
  Then the scan reports no WCAG 2.2 A or AA violations on any of the four pages
  And the scan reports none with a refusal message on screen
```

### AC 47. Borrowing, renewing and returning work with a screen reader

```gherkin
@manual
Scenario: Borrowing, renewing and returning work with a screen reader
  Given a member uses a screen reader
  When the member borrows, renews and returns a book
  Then the availability, due dates, renewals left and the "Overdue" mark are read out
  And every refusal message is announced when it appears, without moving focus by hand
```

### AC 48. The keyboard focus is always visible on the catalog, a book's page and My loans

```gherkin
@manual
Scenario: The keyboard focus is always visible on the catalog, a book's page and My loans
  Given a member uses the keyboard
  When the member moves the focus through the catalog, a book's page and My loans
  Then every focused link and button shows a visible focus indicator
  And the focused control is never hidden behind other content
```

### AC 49. A member can't see, renew or return another member's loan

```gherkin
@api
Scenario: A member can't see, renew or return another member's loan
  Given a member is signed in
  And another member has a book on loan
  When the member tries to see, renew and return that loan
  Then seeing the loan is refused with status 404 and error code "LOAN_NOT_FOUND"
  And renewing and returning it are also refused with status 404 and error code "LOAN_NOT_FOUND"
  And the loan's due date, renewals and status are unchanged
```

## Open questions

1. The API description (openapi.json) checks staff, fines, loan limit, same book, then availability: is that the order that decides which message a member sees when several rules refuse at once?
2. When no copy is on the shelf, should the borrow action be disabled, or stay available and show 'No copies of this book are available right now.' when used?
3. The Messages table has no entry for librarians or signed-out visitors: what should they see where members can borrow (no action, a sign-in link, a refusal message), and with what text?
4. Rule 9 only says staff don't borrow, and the API description lets librarians return any loan but not renew one: can staff return or renew a member's loan, for example at the desk?
5. Fines are added on return (rule 6), so a member who keeps an overdue book owes nothing and can still borrow: should unreturned overdue loans also block borrowing?
6. Rule 8 does not list fines on My loans: where does a member see what they owe, the fine a late return added, and the 'Pay fines' action?
7. Which time zone decides the calendar day for due dates, the 'Overdue' mark and fines, and so whether a book returned late in the evening of its due date is fined?
8. What load profile should the performance tests use for the 50 members (think time or request rate, ramp-up, duration), and does 'with no errors' also apply to borrowing, renewing and returning?
````
`````

The skill then asked:

```
Acceptance criteria
Does the preview look right? Confirming writes both files to docs/qa/req-001/.

1. Looks good: write the files
2. Edit something: reword or add a step, move an AC, merge cases into an outline, include a left-out case
```

Answer used: `Looks good`. No open question was answered during the review, so all 8 stay open.

## Step 5: files written

`docs/qa/req-001/req-001-acceptance-criteria.md` did not exist yet, so the skill did not ask about
overwriting. It wrote the confirmed document without the three REVIEW markers and ran the bundled
script on it:

```
$ python3 "${CLAUDE_SKILL_DIR}/scripts/render_plain_text.py" "docs/qa/req-001/req-001-acceptance-criteria.md"
{
  "ok": true,
  "title": "REQ-001 - Borrow, renew and return books — Acceptance criteria",
  "sections": [
    "Borrow",
    "Availability",
    "Renew",
    "Return and fines",
    "Fines block",
    "My loans",
    "Non-functional"
  ],
  "scenarios": 49,
  "outlines": 12,
  "examples_rows": 30,
  "by_tag": {
    "e2e": 13,
    "api": 31,
    "e2e-costly": 1,
    "unit": 2,
    "manual": 2,
    "untagged": 0
  },
  "open_questions": 8,
  "warnings": [],
  "written": [
    "docs/qa/req-001/req-001-acceptance-criteria.txt"
  ]
}
```

Its report:

```
Wrote the acceptance criteria for REQ-001 - Borrow, renew and return books:

- docs/qa/req-001/req-001-acceptance-criteria.md: commit it and link it from pull requests; each AC is a gherkin block you can paste into a .feature file.
- docs/qa/req-001/req-001-acceptance-criteria.txt: paste it into a wiki page, a ticket or a document; it has no Markdown syntax.

49 scenarios, 12 of them Scenario Outlines with 30 Examples rows, in 7 sections: @e2e 13 · @api 31 · @e2e-costly 1 · @unit 2 · @manual 2. The script printed no warnings.
8 open questions are carried over, for the product owner.

Next steps:
- e2e-playwright, e2e-cypress or e2e-selenium: the 13 @e2e scenarios. The repo has no E2E framework yet, so pick one.
- api-playwright or api-cypress: the 31 @api scenarios.
- test-suite-export: send the ACs to a test-management tool.
```

Files written:

- `docs/qa/req-001/req-001-acceptance-criteria.md`
- `docs/qa/req-001/req-001-acceptance-criteria.txt`
