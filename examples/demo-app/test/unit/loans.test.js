import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import {
  addDays, checkBorrow, checkRenew, daysBetween, dueDate, fineFor, isOverdue, overdueDays,
} from '../../src/loans.js';

const member = (fines = 0) => ({ id: 'mb-0002', role: 'member', fines });
const book = { id: 'bk-0001' };
const loan = (overrides = {}) => ({ id: 'ln-0001', bookId: 'bk-0001', dueOn: '2026-12-15', renewals: 0, returnedOn: null, ...overrides });

describe('dates', () => {
  test('a loan is due 14 days after it is borrowed', () => {
    assert.equal(dueDate('2026-12-01'), '2026-12-15');
  });

  test('due dates cross the end of the year', () => {
    assert.equal(dueDate('2026-12-25'), '2027-01-08');
  });

  test('days are counted in whole days, either way', () => {
    assert.equal(daysBetween('2026-12-01', '2026-12-04'), 3);
    assert.equal(daysBetween('2026-12-04', '2026-12-01'), -3);
    assert.equal(addDays('2028-02-28', 1), '2028-02-29');
  });
});

describe('overdue loans and fines', () => {
  test('a loan is not overdue on its due date', () => {
    assert.equal(isOverdue(loan(), '2026-12-15'), false);
    assert.equal(overdueDays(loan(), '2026-12-16'), 1);
  });

  test('the fine is 0.50 per overdue day', () => {
    assert.equal(fineFor(loan(), '2026-12-19'), 2);
    assert.equal(fineFor(loan(), '2026-12-10'), 0);
  });

  test('the fine stops growing at 10.00 per loan', () => {
    assert.equal(fineFor(loan(), '2027-02-01'), 10);
  });
});

describe('borrowing', () => {
  const borrow = (overrides = {}) => checkBorrow({ member: member(), book, activeLoans: [], available: 1, ...overrides });

  test('a member with no loans can borrow an available book', () => {
    assert.deepEqual(borrow(), { ok: true });
  });

  test('the fourth active loan is refused', () => {
    const activeLoans = [{ bookId: 'bk-0002' }, { bookId: 'bk-0003' }, { bookId: 'bk-0004' }];
    assert.equal(borrow({ activeLoans }).code, 'LOAN_LIMIT_REACHED');
    assert.equal(borrow({ activeLoans: activeLoans.slice(1) }).ok, true);
  });

  test('a book with no copies on the shelf is refused', () => {
    assert.equal(borrow({ available: 0 }).code, 'NO_COPIES_AVAILABLE');
  });

  test('the same book cannot be borrowed twice', () => {
    assert.equal(borrow({ activeLoans: [{ bookId: 'bk-0001' }] }).code, 'ALREADY_BORROWED');
  });

  test('unpaid fines of 5.00 or more block borrowing', () => {
    assert.equal(borrow({ member: member(5) }).code, 'FINES_UNPAID');
    assert.equal(borrow({ member: member(4.5) }).ok, true);
  });

  test('staff accounts cannot borrow', () => {
    assert.equal(borrow({ member: { ...member(), role: 'librarian' } }).status, 403);
  });
});

describe('renewing', () => {
  const renew = (overrides = {}) => checkRenew({ member: member(), loan: loan(), today: '2026-12-10', ...overrides });

  test('an active loan on time can be renewed once', () => {
    assert.deepEqual(renew(), { ok: true });
    assert.equal(renew({ loan: loan({ renewals: 1 }) }).code, 'RENEWAL_LIMIT_REACHED');
  });

  test('an overdue loan cannot be renewed', () => {
    assert.equal(renew({ today: '2026-12-16' }).code, 'LOAN_OVERDUE');
    assert.equal(renew({ today: '2026-12-15' }).ok, true);
  });

  test('a returned loan cannot be renewed', () => {
    assert.equal(renew({ loan: loan({ returnedOn: '2026-12-09' }) }).code, 'LOAN_NOT_ACTIVE');
  });
});
