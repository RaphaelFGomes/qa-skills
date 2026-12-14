import { expect } from '@playwright/test';
import type { ApiClient } from '../api/client';
import type { Book, Loan } from '../api/types';

/**
 * One loan a test needs: borrowed, then renewed, aged and returned, in that order, as the entry says.
 * `book` is the title of one of the test's books; `ageDays` moves the loan that many days into the past
 * (POST /api/test/loans/{id}/age), so 14 + N makes it N days late.
 */
export type LoanSetup = { book: string; renewed?: boolean; ageDays?: number; returned?: boolean };

/** Sets up loans through the API, in the order given, as the member `api` is signed in as. Fails loudly. */
export async function setUpLoans(api: ApiClient, books: readonly Book[], setups: readonly LoanSetup[]): Promise<Loan[]> {
  const loans: Loan[] = [];
  for (const setup of setups) {
    const book = books.find((candidate) => candidate.title === setup.book);
    if (!book) throw new Error(`The test seeded no book titled '${setup.book}'`);
    let res = await api.loans.postLoan({ bookId: book.id });
    await expect(res, `borrow ${book.title}`).toBeOK();
    let loan = await res.json();
    if (setup.renewed) {
      res = await api.loans.postLoanRenew(loan.id);
      await expect(res, `renew ${book.title}`).toBeOK();
      loan = await res.json();
    }
    if (setup.ageDays) {
      res = await api.testHooks.postTestLoanAge(loan.id, { days: setup.ageDays });
      await expect(res, `move ${book.title} ${setup.ageDays} days into the past`).toBeOK();
      loan = await res.json();
    }
    if (setup.returned) {
      res = await api.loans.postLoanReturn(loan.id);
      await expect(res, `return ${book.title}`).toBeOK();
      loan = await res.json();
    }
    loans.push(loan);
  }
  return loans;
}

/** Every loan GET /api/loans returns for these parameters, page by page: active loans unless `params` sets `status`. */
export async function listLoans(api: ApiClient, params: Record<string, string> = {}): Promise<Loan[]> {
  const loans: Loan[] = [];
  for (let page = 1; ; page += 1) {
    const res = await api.loans.getLoans({ ...params, page, pageSize: 100 });
    await expect(res, 'list loans').toBeOK();
    const { data, meta } = await res.json();
    loans.push(...data);
    if (page * meta.pageSize >= meta.total) return loans;
  }
}
