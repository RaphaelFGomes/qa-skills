// The loans a test starts from, set up through the member's own calls and the test hook that ages a loan, and
// the full list of loans, for the checks that a refused call created none.
import type { CallOptions } from '../request';
import type { Loan } from '../types';
import type { BooksByTitle } from './books';

/**
 * One loan a test starts from: `member` (the email of a member the spec signed in) borrows `book` (a title from
 * seedBooks); then, as far as the entry says, the loan is renewed, aged `age.days` into the past (POST
 * /api/test/loans/{id}/age, which needs the app started with DEMO_TEST_MODE=1) and returned, in that order:
 * renewing before ageing gives a renewed loan that is now late.
 */
export type LoanSeed = { member: string; book: string; renewed?: boolean; age?: { days: number }; returned?: boolean };

/** Sets up the loans in order and yields each one as its last step left it. Fails loudly. */
export function setUpLoans(loans: readonly LoanSeed[], books: BooksByTitle): Cypress.Chainable<Loan[]> {
  const created: Loan[] = [];
  loans.forEach((seed, index) => {
    const book = books[seed.book];
    if (!book) throw new Error(`The spec created no book titled '${seed.book}': add it to seedBooks.`);
    const as = seed.member;
    cy.apiPostLoan({ bookId: book.id }, { as, expected: [201] }).then((borrowed) => {
      created[index] = borrowed.body;
      const { id } = borrowed.body;
      const keep = (response: Cypress.Response<Loan>) => {
        created[index] = response.body;
      };
      if (seed.renewed) cy.apiPostLoanRenew(id, { as, expected: [200] }).then(keep);
      if (seed.age) cy.apiPostTestLoanAge(id, seed.age, { expected: [200] }).then(keep);
      if (seed.returned) cy.apiPostLoanReturn(id, { as, expected: [200] }).then(keep);
    });
  });
  return cy.wrap(created, { log: false });
}

/**
 * GET /api/loans, every page, as `options.as`: by default the librarian, who sees every member's loans. Fails
 * loudly.
 */
export function listLoans(
  query: Record<string, string> = {},
  options: Pick<CallOptions, 'as'> = {},
): Cypress.Chainable<Loan[]> {
  const loans: Loan[] = [];
  const readPage = (page: number): void => {
    cy.apiGetLoans({ ...query, page: String(page), pageSize: '100' }, { ...options, expected: [200] }).then(({ body }) => {
      loans.push(...body.data);
      if (page * body.meta.pageSize < body.meta.total) readPage(page + 1);
    });
  };
  readPage(1);
  return cy.wrap(loans, { log: false });
}
