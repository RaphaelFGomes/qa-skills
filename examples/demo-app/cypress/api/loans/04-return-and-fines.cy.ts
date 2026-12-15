import fixture from '../../fixtures/api/loans/04-return-and-fines.json';
import { expectContract } from '../../support/api-client/schema';
import { cleanupBooks, seedBooks, seeded, type BooksByTitle } from '../../support/api-client/setup/books';
import { setUpLoans } from '../../support/api-client/setup/loans';
import { cleanupMembers, seedMembers } from '../../support/api-client/setup/members';
import { dateFromToday } from '../../support/dates';

const { data } = fixture;

// Every test returns as a member of its own, loans of books of its own, all created here by the librarian. Loans
// are made late with the test hook that ages them: 14 + N days makes a loan N days late.
describe('Loans - Return and fines API', () => {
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

  it('1 - returns a loan before its due date and another on its due date without a fine: returned today, fine 0, nothing owed', () => {
    const scenario = data.scenarios.it1;
    setUpLoans(scenario.loans, books).then((loans) => {
      expect(loans.map((loan) => loan.dueOn), 'not yet due, due today').to.deep.eq(
        scenario.dueInDays.map((days) => dateFromToday(days)),
      );
      for (const loan of loans) {
        cy.apiPostLoanReturn(loan.id, { as: scenario.member }).then((returned) => {
          expect(returned.status).to.eq(200);
          expectContract(returned, 'returnLoan');
          expect(returned.body).to.deep.include({ ...scenario.expectedLoan, returnedOn: dateFromToday(0) });
        });
      }
    });
    cy.apiGetMyFines({ as: scenario.member }).then((fines) => {
      expect(fines.status).to.eq(200);
      expectContract(fines, 'getMyFines');
      expect(fines.body).to.deep.eq(scenario.expectedFines);
    });
  });

  data.scenarios.it2.forEach((row) => {
    it(`2 - adds a fine of 0.50 for each day late: ${row.case}, added to what the member owes`, () => {
      setUpLoans(row.loans, books).then(([loan]) => {
        cy.apiPostLoanReturn(loan.id, { as: row.member }).then((returned) => {
          expect(returned.status).to.eq(200);
          expectContract(returned, 'returnLoan');
          expect(returned.body).to.deep.include({ status: 'returned', returnedOn: dateFromToday(0), fine: row.expectedFine });
        });
      });
      cy.apiGetMyFines({ as: row.member }).then((fines) => {
        expect(fines.status).to.eq(200);
        expectContract(fines, 'getMyFines');
        expect(fines.body.outstanding).to.eq(row.expectedOutstanding);
      });
    });
  });

  data.scenarios.it3.forEach((row) => {
    it(`3 - caps the fine at 10.00 a loan: ${row.case}`, () => {
      setUpLoans(row.loans, books).then(([loan]) => {
        cy.apiPostLoanReturn(loan.id, { as: row.member }).then((returned) => {
          expect(returned.status).to.eq(200);
          expectContract(returned, 'returnLoan');
          expect(returned.body).to.deep.include({ status: 'returned', fine: row.expectedFine });
        });
      });
    });
  });

  it("4 - counts a renewed loan's days late from its renewed due date: 2 days late is a fine of 1.00, not 8.00", () => {
    const scenario = data.scenarios.it4;
    setUpLoans(scenario.loans, books).then(([loan]) => {
      expect(loan).to.deep.include({ renewals: 1, dueOn: dateFromToday(scenario.dueInDaysBefore) });
      cy.apiPostLoanReturn(loan.id, { as: scenario.member }).then((returned) => {
        expect(returned.status).to.eq(200);
        expectContract(returned, 'returnLoan');
        expect(returned.body).to.deep.include({ status: 'returned', fine: scenario.expectedFine });
      });
    });
  });

  it('5 - refuses to return a loan twice with LOAN_NOT_ACTIVE: one copy back on the shelf, one fine', () => {
    const scenario = data.scenarios.it5;
    const book = seeded(books, scenario.book);
    setUpLoans(scenario.loans, books).then(([loan]) => {
      cy.apiGetBook(book.id).its('body.available').should('eq', scenario.expectedAvailable.onLoan);
      cy.apiPostLoanReturn(loan.id, { as: scenario.member }).then((returned) => {
        expect(returned.status).to.eq(200);
        expect(returned.body.fine).to.eq(scenario.expectedFine);
      });
      cy.apiGetBook(book.id).its('body.available').should('eq', scenario.expectedAvailable.returned);

      cy.apiPostLoanReturn(loan.id, { as: scenario.member }).then((again) => {
        expect(again.status).to.eq(409);
        expectContract(again, 'returnLoan');
        expect(again.body).to.have.nested.property('error.code', scenario.expectedError.code);
      });
      cy.apiGetBook(book.id).its('body.available').should('eq', scenario.expectedAvailable.returned);
      cy.apiGetMyFines({ as: scenario.member }).its('body.outstanding').should('eq', scenario.expectedFine);
    });
  });
});
