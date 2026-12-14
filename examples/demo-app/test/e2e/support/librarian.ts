import type { AccountsApi } from './api/accounts';
import type { LoansApi } from './api/loans';

/** The librarian's API client (API_TOKEN_LIBRARIAN): manages members and sees everyone's loans. */
export class Librarian {
  readonly accounts: AccountsApi;
  readonly loans: LoansApi;

  constructor(accounts: AccountsApi, loans: LoansApi) {
    this.accounts = accounts;
    this.loans = loans;
  }

  /**
   * Leftovers of an aborted run: returns every active loan of these books, so all their copies are on
   * the shelf again. Each test owns its books, so this never touches another test's loans.
   */
  async returnLoansOf(bookIds: readonly string[]): Promise<void> {
    for (const loan of await this.loans.getLoans()) {
      if (bookIds.includes(loan.book.id)) await this.loans.postLoanReturn(loan.id);
    }
  }
}
