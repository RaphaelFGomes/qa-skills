// Accounts: signing in (POST /api/auth/login sets the `sid` cookie the pages use), and the members a
// spec creates for itself, through the librarian's fixed token (openapi.json, tag "accounts").
import { apiRequest, librarianAuth, secret } from '../api';

/** The two roles in README.md. */
export type Role = 'member' | 'librarian';

/** An account, as the API returns it (openapi.json, schema Member). */
export type Member = { id: string; name: string; email: string; role: Role; fines: number };

/** A member a spec creates for itself: the body of POST /api/members without the password, which comes from DEMO_MEMBER_PASSWORD. */
export type MemberSeed = { name: string; email: string };

/** The variable that holds each role's password (README.md, .env.example). */
const PASSWORD_VARIABLE: Record<Role, string> = { member: 'DEMO_MEMBER_PASSWORD', librarian: 'DEMO_LIBRARIAN_PASSWORD' };

/**
 * POST /api/auth/login on the pages' origin. Its `sid` cookie signs the browser in, so the page and every
 * later cy.request run as this account until the next sign-in.
 */
function signIn(email: string, role: Role, expected: number[]) {
  const variable = PASSWORD_VARIABLE[role];
  return cy.env([variable]).then((secrets) =>
    apiRequest<{ member: Member }>(
      { method: 'POST', url: '/api/auth/login', body: { email, password: secret(secrets, variable) }, log: false },
      expected,
    ),
  );
}

Cypress.Commands.add('login', (email: string, role: Role = 'member') => {
  cy.session(
    email,
    () => {
      signIn(email, role, [200]);
    },
    {
      validate() {
        // A restored cookie is only good while the app still knows that session: it forgets them when it restarts.
        cy.request({ url: '/api/me', failOnStatusCode: false }).then(
          (response) => response.status === 200 && response.body.email === email,
        );
      },
      cacheAcrossSpecs: true,
    },
  );
});

Cypress.Commands.add('postLogin', (email: string, role: Role = 'member') =>
  signIn(email, role, [200]).then((response) => response.body.member),
);

Cypress.Commands.add('postMembers', (members: MemberSeed[]) => {
  cy.env(['API_TOKEN_LIBRARIAN', 'DEMO_MEMBER_PASSWORD']).then((secrets) => {
    for (const member of members) {
      // Sent as the fixture has it, plus the password: secrets never go in a fixture.
      apiRequest(
        {
          method: 'POST',
          url: '/api/members',
          headers: librarianAuth(secrets),
          body: { ...member, password: secret(secrets, 'DEMO_MEMBER_PASSWORD') },
          log: false,
        },
        [201],
      );
    }
  });
});

Cypress.Commands.add('deleteMember', (email: string) => {
  // Signing in is the only way to find a member by email. 401: there is no such member, nothing to delete.
  signIn(email, 'member', [200, 401]).then((response) => {
    if (response.status === 401) return;
    cy.postLoanReturns(email); // an account with books on loan can't be deleted
    cy.env(['API_TOKEN_LIBRARIAN']).then((secrets) => {
      apiRequest(
        {
          method: 'DELETE',
          url: `/api/members/${encodeURIComponent(response.body.member.id)}`,
          headers: librarianAuth(secrets),
          log: false,
        },
        [204, 404],
      );
    });
  });
});

Cypress.Commands.add('getMe', () => apiRequest<Member>({ method: 'GET', url: '/api/me' }, [200]).then((response) => response.body));

declare global {
  namespace Cypress {
    interface Chainable {
      /**
       * Signs the browser in as `email` through the API (the `sid` cookie), cached with cy.session.
       * Members use DEMO_MEMBER_PASSWORD, the librarian DEMO_LIBRARIAN_PASSWORD.
       * @example cy.login(scenario.member)
       */
      login(email: string, role?: Role): Chainable<void>;
      /** POST /api/auth/login: signs the browser in, with no cached session. Yields the account. */
      postLogin(email: string, role?: Role): Chainable<Member>;
      /**
       * POST /api/members as the librarian, each with the password from DEMO_MEMBER_PASSWORD.
       * @example cy.postMembers(data.seedMembers)
       */
      postMembers(members: MemberSeed[]): Chainable<void>;
      /**
       * Returns the member's books, then DELETE /api/members/{id} as the librarian. A member that does not
       * exist is fine. @example cy.deleteMember('e2e-cy-renew@library.test')
       */
      deleteMember(email: string): Chainable<void>;
      /** GET /api/me: the account the browser is signed in as. */
      getMe(): Chainable<Member>;
    }
  }
}
