// The members a spec creates for itself: the librarian creates them, each one signs in for the spec's calls, and
// they are deleted afterwards, with their loans returned first.
import { forgetMemberToken } from '../request';
import type { Member, MemberSeed } from '../types';

/** The members a spec created, by email. */
export type MembersByEmail = Record<string, Member>;

/**
 * Returns what each member still has on loan (an account with books on loan can't be deleted), then deletes it.
 * Signing in is the only way to find a member by email: 401 means there is none. Safe when nothing exists.
 */
export function cleanupMembers(members: readonly MemberSeed[]): void {
  for (const { email } of members) {
    cy.apiPostLogin(email, { expected: [200, 401] }).then((signIn) => {
      if (signIn.status === 401) return;
      const { id } = signIn.body.member;
      // The librarian may return any loan. A member has 3 at most, all on the first page.
      cy.apiGetLoans({ memberId: id }, { expected: [200] }).then((loans) => {
        for (const loan of loans.body.data) cy.apiPostLoanReturn(loan.id, { expected: [200] });
      });
      cy.apiDeleteMember(id, { expected: [204, 404] }).then(() => forgetMemberToken(email));
    });
  }
}

/**
 * Creates the members as the librarian, then signs each one in, so that calls can run `as` its email. Yields them
 * by email. Fails loudly.
 */
export function seedMembers(members: readonly MemberSeed[]): Cypress.Chainable<MembersByEmail> {
  const created: MembersByEmail = {};
  for (const member of members) {
    cy.apiPostMember(member, { expected: [201] });
    cy.apiPostLogin(member.email, { expected: [200] }).then((signIn) => {
      created[member.email] = signIn.body.member;
    });
  }
  return cy.wrap(created, { log: false });
}
