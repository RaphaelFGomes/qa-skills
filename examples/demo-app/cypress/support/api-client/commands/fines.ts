// A member's fines (openapi.json, tag "loans"): one command per endpoint. Each yields the response as it is (see
// ../request.ts).
import { send, type CallOptions } from '../request';
import type { Fines, FinesPayment } from '../types';

Cypress.Commands.add('apiGetMyFines', (options?: CallOptions) =>
  send<Fines>({ method: 'GET', url: '/api/members/me/fines' }, options),
);

Cypress.Commands.add('apiPostMyFinesPay', (options?: CallOptions) =>
  send<FinesPayment>({ method: 'POST', url: '/api/members/me/fines/pay' }, options),
);

declare global {
  namespace Cypress {
    interface Chainable {
      /** GET /api/members/me/fines: the caller's unpaid fines. @example cy.apiGetMyFines({ as: scenario.member }) */
      apiGetMyFines(options?: CallOptions): Chainable<Response<Fines>>;
      /** POST /api/members/me/fines/pay: pays all of the caller's unpaid fines. */
      apiPostMyFinesPay(options?: CallOptions): Chainable<Response<FinesPayment>>;
    }
  }
}
