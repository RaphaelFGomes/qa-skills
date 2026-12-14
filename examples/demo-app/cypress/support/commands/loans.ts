// Loans set up through the API (openapi.json, tags "loans" and "test hooks"). The member calls run as the
// account the browser is signed in as: each command signs in first, through POST /api/auth/login.
import { apiRequest } from '../api';

/** A loan, as the API returns it (openapi.json, schema Loan). */
export type Loan = {
  id: string;
  book: { id: string; title: string | null; author: string | null };
  memberId: string;
  borrowedOn: string;
  dueOn: string;
  renewals: number;
  renewalsLeft: number;
  returnedOn: string | null;
  fine: number;
  status: 'active' | 'returned';
  overdue: boolean;
  overdueDays: number;
};

/**
 * One loan a spec sets up: `member` borrows the book (POST /api/loans with `body`), then, as far as the
 * entry says, the loan is aged (POST /api/test/loans/{id}/age with `age`; the app needs DEMO_TEST_MODE=1),
 * renewed and returned, in that order.
 */
export type LoanSeed = {
  member: string;
  body: { bookId: string };
  age?: { days: number };
  renewed?: boolean;
  returned?: boolean;
};

Cypress.Commands.add('postLoans', (loans: LoanSeed[]) => {
  for (const loan of loans) {
    cy.postLogin(loan.member);
    apiRequest<Loan>({ method: 'POST', url: '/api/loans', body: loan.body }, [201]).then(({ body: created }) => {
      const id = encodeURIComponent(created.id);
      if (loan.age) apiRequest({ method: 'POST', url: `/api/test/loans/${id}/age`, body: loan.age }, [200]);
      if (loan.renewed) apiRequest({ method: 'POST', url: `/api/loans/${id}/renew` }, [200]);
      if (loan.returned) apiRequest({ method: 'POST', url: `/api/loans/${id}/return` }, [200]);
    });
  }
});

Cypress.Commands.add('postLoanReturns', (email: string) => {
  cy.postLogin(email);
  cy.getLoans().then((loans) => {
    for (const loan of loans) {
      apiRequest({ method: 'POST', url: `/api/loans/${encodeURIComponent(loan.id)}/return` }, [200]);
    }
  });
});

Cypress.Commands.add('getLoans', (query: Record<string, string> = {}) =>
  apiRequest<{ data: Loan[] }>({ method: 'GET', url: '/api/loans', qs: query }, [200]).then((response) => response.body.data),
);

declare global {
  namespace Cypress {
    interface Chainable {
      /**
       * Sets up loans through the API, in order, each signed in as its member. It leaves the browser signed
       * in as the last of them. @example cy.postLoans(data.seedLoans)
       */
      postLoans(loans: LoanSeed[]): Chainable<void>;
      /**
       * POST /api/loans/{id}/return for every book the member has on loan. It leaves the browser signed in as
       * that member. @example cy.postLoanReturns(scenario.member)
       */
      postLoanReturns(email: string): Chainable<void>;
      /**
       * GET /api/loans as the signed-in account: its own loans, or everyone's for a librarian. Active loans
       * unless `query` sets status; the first page only (20 loans, more than any test has).
       * @example cy.getLoans({ memberId: librarian.id, status: 'all' })
       */
      getLoans(query?: Record<string, string>): Chainable<Loan[]>;
    }
  }
}
