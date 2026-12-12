# REQ-001 — Borrow, renew and return books

| Field | Value |
|---|---|
| Status | Ready for development |
| Area | Loans |
| Related | Catalog search (existing), REQ-002 Holds (planned) |

## Story

As a library member, I want to borrow books from the catalog, renew them once if I need more time,
and return them, so that I can read at home without queuing at the desk.

## Rules

1. **Borrow.** A signed-in member can borrow a book from the catalog or from its page when at least
   one copy is on the shelf. The loan starts today and is due 14 days later.
2. **Loan limit.** A member can have at most 3 books on loan at a time.
3. **One copy each.** A member can't borrow a second copy of a book they already have on loan.
4. **Availability.** The catalog shows, for every book, how many copies are on the shelf out of the
   total, for example "2 of 3 available". Borrowing takes one copy off the shelf; returning puts it
   back.
5. **Renew.** A member can renew a loan once. The new due date is 14 days after the current due date,
   not after today. A loan can be renewed on its due date, but not once it is overdue.
6. **Return and fines.** A member returns a book from "My loans". A book returned after its due date
   adds a fine of 0.50 for each day late, up to 10.00 per loan.
7. **Fines block.** While a member owes 5.00 or more in fines, they can't borrow or renew books.
   Paying the fines lifts the block at once.
8. **My loans.** "My loans" lists the member's books on loan, earliest due date first, with the due
   date, the renewals left, and an "Overdue" mark with the number of days late.
9. **Staff.** Library staff accounts don't borrow books.

Dates are calendar days.

## Messages

| Situation | Message |
|---|---|
| No copy on the shelf | No copies of this book are available right now. |
| Loan limit reached | You already have 3 books on loan. Return one to borrow another. |
| Same book twice | You already have this book on loan. |
| Second renewal | This loan has already been renewed once. |
| Renewing an overdue loan | Overdue loans cannot be renewed. Return the book instead. |
| Fines block | Pay your fines first: you owe 5.00. (the amount owed) |

## Non-functional

- Catalog search answers in under 300 ms at the 95th percentile with 50 members searching at the
  same time, with no errors.
- Borrowing, renewing and returning answer in under 500 ms at the 95th percentile under the same
  load.
- The catalog and "My loans" pages meet the "good" Core Web Vitals thresholds on a desktop browser.
- Every page works with a keyboard and a screen reader (WCAG 2.2 AA).

## Out of scope

- Holds and waiting lists (REQ-002).
- Paying fines through a payment provider: in this release, "Pay fines" clears the balance at once.
- Reminders before the due date.
