// The test hooks (openapi.json, tag "test hooks"), only there when the app runs with DEMO_TEST_MODE=1. The API
// specs never call POST /api/test/reset: it wipes every record of the app.
import { send, type CallOptions } from '../request';
import type { Loan } from '../types';

Cypress.Commands.add('apiPostTestLoanAge', (id: string, body: object, options?: CallOptions) =>
  // The hook takes no credentials (openapi.json: `security: []`).
  send<Loan>({ method: 'POST', url: `/api/test/loans/${encodeURIComponent(id)}/age`, body }, { as: null, ...options }),
);

declare global {
  namespace Cypress {
    interface Chainable {
      /**
       * POST /api/test/loans/{id}/age: moves the loan's borrow and due dates `days` into the past, which makes it
       * late without waiting. @example cy.apiPostTestLoanAge(loan.id, { days: 15 }, { expected: [200] })
       */
      apiPostTestLoanAge(id: string, body: object, options?: CallOptions): Chainable<Response<Loan>>;
    }
  }
}
