// Accounts (openapi.json, tag "accounts"): a member's sign-in, and the members a spec creates for itself. Each
// command yields the response as it is (see ../request.ts).
import { secret } from '../../api';
import { rememberMemberToken, send, type CallOptions } from '../request';
import type { Login, Member, MemberSeed } from '../types';

Cypress.Commands.add('apiPostLogin', (email: string, options: Pick<CallOptions, 'expected'> = {}) =>
  cy
    .env(['DEMO_MEMBER_PASSWORD'])
    .then((secrets) =>
      send<Login>(
        { method: 'POST', url: '/api/auth/login', body: { email, password: secret(secrets, 'DEMO_MEMBER_PASSWORD') } },
        { ...options, as: null },
      ),
    )
    .then((response) => {
      if (response.status === 200) rememberMemberToken(email, response.body.token);
      return response;
    }),
);

Cypress.Commands.add('apiPostMember', (member: MemberSeed, options?: CallOptions) =>
  cy.env(['DEMO_MEMBER_PASSWORD']).then((secrets) =>
    // Sent as the fixture has it, plus the password: secrets never go in a fixture.
    send<Member>(
      { method: 'POST', url: '/api/members', body: { ...member, password: secret(secrets, 'DEMO_MEMBER_PASSWORD') } },
      options,
    ),
  ),
);

Cypress.Commands.add('apiDeleteMember', (id: string, options?: CallOptions) =>
  send({ method: 'DELETE', url: `/api/members/${encodeURIComponent(id)}` }, options),
);

declare global {
  namespace Cypress {
    interface Chainable {
      /**
       * POST /api/auth/login as the member, with DEMO_MEMBER_PASSWORD and no other credentials. On 200 it keeps the
       * token, so that later calls can run `as` this email. @example cy.apiPostLogin(member.email, { expected: [200] })
       */
      apiPostLogin(email: string, options?: Pick<CallOptions, 'expected'>): Chainable<Response<Login>>;
      /** POST /api/members (as the librarian by default), with the password from DEMO_MEMBER_PASSWORD. */
      apiPostMember(member: MemberSeed, options?: CallOptions): Chainable<Response<Member>>;
      /** DELETE /api/members/{id} (as the librarian by default). */
      apiDeleteMember(id: string, options?: CallOptions): Chainable<Response<unknown>>;
    }
  }
}
