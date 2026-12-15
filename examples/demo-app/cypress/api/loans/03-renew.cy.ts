import fixture from '../../fixtures/api/loans/03-renew.json';
import { expectContract } from '../../support/api-client/schema';
import { cleanupBooks, seedBooks, type BooksByTitle } from '../../support/api-client/setup/books';
import { setUpLoans } from '../../support/api-client/setup/loans';
import { cleanupMembers, seedMembers } from '../../support/api-client/setup/members';
import { dateFromToday } from '../../support/dates';

const { data } = fixture;

// Every test renews as a member of its own, a loan of a book of its own, all created here by the librarian.
describe('Loans - Renew API', () => {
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

  data.scenarios.it1.forEach((row) => {
    it(`1 - renews a loan ${row.case}: due 14 days after its current due date, no renewals left`, () => {
      setUpLoans(row.loans, books).then(([loan]) => {
        expect(loan.dueOn, 'the current due date').to.eq(dateFromToday(row.dueInDaysBefore));
        cy.apiPostLoanRenew(loan.id, { as: row.member }).then((renewed) => {
          expect(renewed.status).to.eq(200);
          expectContract(renewed, 'renewLoan');
          expect(renewed.body).to.deep.include({ ...row.expectedLoan, dueOn: dateFromToday(row.expectedDueInDays) });
        });
        cy.apiGetLoan(loan.id, { as: row.member })
          .its('body')
          .should('deep.include', { ...row.expectedLoan, dueOn: dateFromToday(row.expectedDueInDays) });
      });
    });
  });

  data.scenarios.it2.forEach((row) => {
    it(`2 - refuses to renew a loan ${row.case} with ${row.expectedError.code}: due date and renewals left unchanged`, () => {
      setUpLoans(row.loans, books).then(([loan]) => {
        expect(loan).to.deep.include({ ...row.expectedLoan, dueOn: dateFromToday(row.expectedDueInDays) });
        cy.apiPostLoanRenew(loan.id, { as: row.member }).then((refused) => {
          expect(refused.status).to.eq(409);
          expectContract(refused, 'renewLoan');
          expect(refused.body).to.deep.eq({ error: row.expectedError });
        });
        cy.apiGetLoan(loan.id, { as: row.member }).its('body').should('deep.eq', loan);
      });
    });
  });
});
