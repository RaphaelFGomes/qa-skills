// Loan rules from REQ-001 (docs/requirements/REQ-001-borrow-renew-return.md).
// Pure functions: no I/O, so they can be unit tested on their own.

export const LOAN_DAYS = 14;
export const MAX_ACTIVE_LOANS = 3;
export const MAX_RENEWALS = 1;
export const FINE_PER_DAY = 0.5;
export const FINE_CAP_PER_LOAN = 10;
export const FINES_BLOCK_AT = 5;

const DAY_MS = 86_400_000;

/** Adds days to an ISO date (YYYY-MM-DD) and returns an ISO date. */
export function addDays(isoDate, days) {
  const time = Date.parse(`${isoDate}T00:00:00Z`) + days * DAY_MS;
  return new Date(time).toISOString().slice(0, 10);
}

/** Whole days from `from` to `to` (negative when `to` is earlier). */
export function daysBetween(from, to) {
  return Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / DAY_MS);
}

export function dueDate(borrowedOn) {
  return addDays(borrowedOn, LOAN_DAYS);
}

export function overdueDays(loan, today) {
  return Math.max(0, daysBetween(loan.dueOn, today));
}

export function isOverdue(loan, today) {
  return overdueDays(loan, today) > 0;
}

/** Fine for a loan returned on `returnedOn`: 0.50 per overdue day, at most 10.00 per loan. */
export function fineFor(loan, returnedOn) {
  return Math.min(overdueDays(loan, returnedOn) * FINE_PER_DAY, FINE_CAP_PER_LOAN);
}

export function money(amount) {
  return amount.toFixed(2);
}

function refuse(status, code, message) {
  return { ok: false, status, code, message };
}

function finesBlock(member) {
  return member.fines >= FINES_BLOCK_AT
    ? refuse(403, 'FINES_UNPAID', `Pay your fines first: you owe ${money(member.fines)}.`)
    : null;
}

/**
 * Whether `member` may borrow `book`.
 * @param {{member: object, book: object, activeLoans: object[], available: number}} args
 */
export function checkBorrow({ member, book, activeLoans, available }) {
  if (member.role !== 'member') return refuse(403, 'MEMBERS_ONLY', 'Only members can borrow books.');
  const blocked = finesBlock(member);
  if (blocked) return blocked;
  if (activeLoans.length >= MAX_ACTIVE_LOANS) {
    return refuse(409, 'LOAN_LIMIT_REACHED',
      `You already have ${MAX_ACTIVE_LOANS} books on loan. Return one to borrow another.`);
  }
  if (activeLoans.some((loan) => loan.bookId === book.id)) {
    return refuse(409, 'ALREADY_BORROWED', 'You already have this book on loan.');
  }
  if (available <= 0) return refuse(409, 'NO_COPIES_AVAILABLE', 'No copies of this book are available right now.');
  return { ok: true };
}

/**
 * Whether `member` may renew `loan` today. `ignoreOverdue` exists only for the planted bug used by
 * the bug-report example (DEMO_BUG=renew-overdue); never set it otherwise.
 */
export function checkRenew({ member, loan, today, ignoreOverdue = false }) {
  if (loan.returnedOn) return refuse(409, 'LOAN_NOT_ACTIVE', 'This loan has already been returned.');
  if (loan.renewals >= MAX_RENEWALS) {
    return refuse(409, 'RENEWAL_LIMIT_REACHED', 'This loan has already been renewed once.');
  }
  if (!ignoreOverdue && isOverdue(loan, today)) {
    return refuse(409, 'LOAN_OVERDUE', 'Overdue loans cannot be renewed. Return the book instead.');
  }
  return finesBlock(member) ?? { ok: true };
}
