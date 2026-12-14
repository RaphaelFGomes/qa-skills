import { randomUUID } from 'node:crypto';
import type { Member } from './api/accounts';
import type { Loan, LoansApi } from './api/loans';

/** Who a test's member is: the payload of POST /api/members, without the password (it comes from the environment). */
export type MemberSeed = { name: string; email: string };

/** The members a spec's tests create for themselves, from the spec's data file (`seed.members`). */
export type MemberSeeds = { member?: MemberSeed; otherMember?: MemberSeed };

/** One loan a test needs: borrowed, then aged, renewed or returned, in that order, as the entry says. */
export type LoanSetup = { bookId: string; ageDays?: number; renewed?: boolean; returned?: boolean };

/**
 * `e2e-borrow@library.test` becomes `e2e-borrow-1a2b3c4d@library.test`: still readable, and unique per
 * test, because the tests run in parallel against one app.
 */
export function uniqueEmail(email: string): string {
  const at = email.indexOf('@');
  return `${email.slice(0, at)}-${randomUUID().slice(0, 8)}${email.slice(at)}`;
}

/** A member a test created for itself, with an API client signed in as that member. */
export class TestMember {
  readonly account: Member;
  readonly loans: LoansApi;

  constructor(account: Member, loans: LoansApi) {
    this.account = account;
    this.loans = loans;
  }

  /** Sets up the member's loans through the API, in the order given. */
  async setUpLoans(setups: readonly LoanSetup[]): Promise<Loan[]> {
    const loans: Loan[] = [];
    for (const setup of setups) {
      let loan = await this.loans.postLoan(setup.bookId);
      if (setup.ageDays) loan = await this.loans.postTestLoanAge(loan.id, setup.ageDays);
      if (setup.renewed) loan = await this.loans.postLoanRenew(loan.id);
      if (setup.returned) loan = await this.loans.postLoanReturn(loan.id);
      loans.push(loan);
    }
    return loans;
  }
}
