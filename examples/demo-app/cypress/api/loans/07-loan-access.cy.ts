import fixture from '../../fixtures/api/loans/07-loan-access.json';
import { expectContract } from '../../support/api-client/schema';
import { cleanupBooks, seedBooks, type BooksByTitle } from '../../support/api-client/setup/books';
import { setUpLoans } from '../../support/api-client/setup/loans';
import { cleanupMembers, seedMembers } from '../../support/api-client/setup/members';

const { data } = fixture;

// Two members of the spec's own: one has a book on loan, the other one tries to reach that loan by its id.
describe("Loans - Another member's loan API", () => {
  let books: BooksByTitle;

  before(() => {
    cleanupMembers(data.seedMembers); // leftovers of an aborted run: the members (and their loans) first
    cleanupBooks(data.seedBooks);
    seedMembers(data.seedMembers);
    seedBooks(data.seedBooks).then((created) => {
      books = created;
    });
  });

  after(() => {
    cleanupMembers(data.seedMembers);
    cleanupBooks(data.seedBooks);
  });

  it("1 - hides another member's loan: seeing, renewing and returning it answer 404 LOAN_NOT_FOUND, and the loan stays as it was", () => {
    const scenario = data.scenarios.it1;
    setUpLoans(scenario.loans, books).then(([loan]) => {
      const as = scenario.otherMember;
      const attempts = [
        { operationId: 'getLoan', send: () => cy.apiGetLoan(loan.id, { as }) },
        { operationId: 'renewLoan', send: () => cy.apiPostLoanRenew(loan.id, { as }) },
        { operationId: 'returnLoan', send: () => cy.apiPostLoanReturn(loan.id, { as }) },
      ];
      for (const attempt of attempts) {
        attempt.send().then((refused) => {
          expect(refused.status, attempt.operationId).to.eq(404);
          expectContract(refused, attempt.operationId);
          expect(refused.body).to.have.nested.property('error.code', scenario.expectedError.code);
        });
      }
      // the owner reads the loan back: due date, renewals and status as they were
      cy.apiGetLoan(loan.id, { as: scenario.owner }).its('body').should('deep.eq', loan);
    });
  });
});
