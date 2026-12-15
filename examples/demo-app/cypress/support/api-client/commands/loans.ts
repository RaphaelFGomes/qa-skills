// Loans (openapi.json, tag "loans"): one command per endpoint. Each yields the response as it is (see
// ../request.ts). Request bodies are typed loosely on purpose.
import { send, sendAtOnce, type AtOnceResponse, type CallOptions } from '../request';
import type { Loan, Page } from '../types';

/** One borrow of a batch sent at the same time: the body of POST /api/loans, and who borrows. */
export type Borrow = { body: object; as: string | null };

const loanPath = (id: string) => `/api/loans/${encodeURIComponent(id)}`;

Cypress.Commands.add('apiGetLoans', (query: Record<string, string> = {}, options?: CallOptions) =>
  send<Page<Loan>>({ method: 'GET', url: '/api/loans', qs: query }, options),
);

Cypress.Commands.add('apiGetLoan', (id: string, options?: CallOptions) =>
  send<Loan>({ method: 'GET', url: loanPath(id) }, options),
);

Cypress.Commands.add('apiPostLoan', (body: object, options?: CallOptions) =>
  send<Loan>({ method: 'POST', url: '/api/loans', body }, options),
);

Cypress.Commands.add('apiPostLoansAtOnce', (borrows: Borrow[]) =>
  sendAtOnce<Loan>(borrows.map(({ body, as }) => ({ method: 'POST', url: '/api/loans', body, as }))),
);

Cypress.Commands.add('apiPostLoanRenew', (id: string, options?: CallOptions) =>
  send<Loan>({ method: 'POST', url: `${loanPath(id)}/renew` }, options),
);

Cypress.Commands.add('apiPostLoanReturn', (id: string, options?: CallOptions) =>
  send<Loan>({ method: 'POST', url: `${loanPath(id)}/return` }, options),
);

declare global {
  namespace Cypress {
    interface Chainable {
      /**
       * GET /api/loans: one page of the caller's loans, or every member's for the librarian. Active loans unless
       * `query` sets status. @example cy.apiGetLoans({}, { as: scenario.member })
       */
      apiGetLoans(query?: Record<string, string>, options?: CallOptions): Chainable<Response<Page<Loan>>>;
      /** GET /api/loans/{id}. */
      apiGetLoan(id: string, options?: CallOptions): Chainable<Response<Loan>>;
      /** POST /api/loans: borrows a book. @example cy.apiPostLoan({ bookId: book.id }, { as: scenario.member }) */
      apiPostLoan(body: object, options?: CallOptions): Chainable<Response<Loan>>;
      /**
       * POST /api/loans for each borrow, all sent at the same time. Yields the status, headers and body of each
       * answer, in order. A refusal's body is the API's error, not a loan.
       */
      apiPostLoansAtOnce(borrows: Borrow[]): Chainable<AtOnceResponse<Loan>[]>;
      /** POST /api/loans/{id}/renew. */
      apiPostLoanRenew(id: string, options?: CallOptions): Chainable<Response<Loan>>;
      /** POST /api/loans/{id}/return. */
      apiPostLoanReturn(id: string, options?: CallOptions): Chainable<Response<Loan>>;
    }
  }
}
