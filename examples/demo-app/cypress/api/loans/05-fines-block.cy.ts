import fixture from '../../fixtures/api/loans/05-fines-block.json';
import { expectContract } from '../../support/api-client/schema';
import { cleanupBooks, seedBooks, seeded, type BooksByTitle } from '../../support/api-client/setup/books';
import { setUpLoans } from '../../support/api-client/setup/loans';
import { cleanupMembers, seedMembers } from '../../support/api-client/setup/members';
import { dateFromToday } from '../../support/dates';

const { data } = fixture;

// Every test runs as a member of its own, with books of its own, all created here by the librarian. A member's
// fines come from late returns of aged loans: 10 days late is 5.00, 9 days 4.50, 15 days 7.50, 5 days 2.50. A loan
// the test still needs is borrowed before the late one, while the member may still borrow.
describe('Loans - Fines block API', () => {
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

  it('1 - lifts the block as soon as a member who owes 5.00 pays: paid 5.00, nothing owed, not blocked, and the next borrow succeeds', () => {
    const scenario = data.scenarios.it1;
    setUpLoans(scenario.loans, books);
    cy.apiGetMyFines({ as: scenario.member }).its('body').should('deep.eq', scenario.finesBefore);
    cy.apiPostMyFinesPay({ as: scenario.member }).then((paid) => {
      expect(paid.status).to.eq(200);
      expectContract(paid, 'payMyFines');
      expect(paid.body).to.deep.eq(scenario.expectedPayment);
    });
    cy.apiGetMyFines({ as: scenario.member }).then((fines) => {
      expect(fines.status).to.eq(200);
      expectContract(fines, 'getMyFines');
      expect(fines.body).to.deep.eq(scenario.expectedFines);
    });
    cy.apiPostLoan({ bookId: seeded(books, scenario.book).id }, { as: scenario.member }).then((borrowed) => {
      expect(borrowed.status).to.eq(201);
      expectContract(borrowed, 'postLoan');
      expect(borrowed.body.status).to.eq('active');
    });
  });

  data.scenarios.it2.forEach((row) => {
    it(`2 - refuses a borrow with FINES_UNPAID to a member who owes ${row.case}, says how much, and saves no loan`, () => {
      setUpLoans(row.loans, books);
      cy.apiGetMyFines({ as: row.member }).its('body.outstanding').should('eq', row.owed);
      cy.apiPostLoan({ bookId: seeded(books, row.book).id }, { as: row.member }).then((refused) => {
        expect(refused.status).to.eq(403);
        expectContract(refused, 'postLoan');
        expect(refused.body).to.deep.eq({ error: row.expectedError });
      });
      cy.apiGetLoans({}, { as: row.member }).its('body.data').should('deep.eq', []);
    });
  });

  it('3 - refuses a renewal with FINES_UNPAID to a member who owes 5.00: due date and renewals left unchanged', () => {
    const scenario = data.scenarios.it3;
    setUpLoans(scenario.loans, books).then(([kept]) => {
      expect(kept).to.deep.include({ ...scenario.expectedLoan, dueOn: dateFromToday(scenario.expectedDueInDays) });
      cy.apiGetMyFines({ as: scenario.member }).its('body.outstanding').should('eq', scenario.owed);
      cy.apiPostLoanRenew(kept.id, { as: scenario.member }).then((refused) => {
        expect(refused.status).to.eq(403);
        expectContract(refused, 'renewLoan');
        expect(refused.body).to.deep.eq({ error: scenario.expectedError });
      });
      cy.apiGetLoan(kept.id, { as: scenario.member }).its('body').should('deep.eq', kept);
    });
  });

  it('4 - still lets a member who owes 4.50 borrow and renew', () => {
    const scenario = data.scenarios.it4;
    setUpLoans(scenario.loans, books).then(([kept]) => {
      cy.apiGetMyFines({ as: scenario.member }).its('body').should('deep.eq', scenario.finesBefore);
      cy.apiPostLoan({ bookId: seeded(books, scenario.book).id }, { as: scenario.member }).then((borrowed) => {
        expect(borrowed.status).to.eq(201);
        expectContract(borrowed, 'postLoan');
        expect(borrowed.body.book.title).to.eq(scenario.book);
      });
      cy.apiPostLoanRenew(kept.id, { as: scenario.member }).then((renewed) => {
        expect(renewed.status).to.eq(200);
        expectContract(renewed, 'renewLoan');
        expect(renewed.body).to.deep.include({ dueOn: dateFromToday(scenario.expectedDueInDays), renewalsLeft: 0 });
      });
    });
  });

  it('5 - adds up the fines of two returns 5 days late each to 5.00, which blocks the next borrow', () => {
    const scenario = data.scenarios.it5;
    setUpLoans(scenario.loans, books).then(([first, second]) => {
      cy.apiPostLoanReturn(first.id, { as: scenario.member }).then((returned) => {
        expect(returned.status).to.eq(200);
        expect(returned.body.fine).to.eq(scenario.finePerReturn);
      });
      cy.apiGetMyFines({ as: scenario.member }).its('body').should('deep.eq', scenario.finesAfterFirst);
      cy.apiPostLoanReturn(second.id, { as: scenario.member }).then((returned) => {
        expect(returned.status).to.eq(200);
        expect(returned.body.fine).to.eq(scenario.finePerReturn);
      });
      cy.apiGetMyFines({ as: scenario.member }).then((fines) => {
        expect(fines.status).to.eq(200);
        expectContract(fines, 'getMyFines');
        expect(fines.body).to.deep.eq(scenario.finesAfterBoth);
      });
      cy.apiPostLoan({ bookId: seeded(books, scenario.book).id }, { as: scenario.member }).then((refused) => {
        expect(refused.status).to.eq(403);
        expectContract(refused, 'postLoan');
        expect(refused.body).to.deep.eq({ error: scenario.expectedError });
      });
    });
  });

  it('6 - still lets a member who owes 5.00 return a book: its copy goes back on the shelf', () => {
    const scenario = data.scenarios.it6;
    const book = seeded(books, scenario.book);
    setUpLoans(scenario.loans, books).then(([kept]) => {
      cy.apiGetMyFines({ as: scenario.member }).its('body.outstanding').should('eq', scenario.owed);
      cy.apiGetBook(book.id).its('body.available').should('eq', scenario.expectedAvailable.onLoan);
      cy.apiPostLoanReturn(kept.id, { as: scenario.member }).then((returned) => {
        expect(returned.status).to.eq(200);
        expectContract(returned, 'returnLoan');
        expect(returned.body.status).to.eq('returned');
      });
      cy.apiGetBook(book.id).its('body.available').should('eq', scenario.expectedAvailable.returned);
    });
  });
});
