import fixture from '../../fixtures/api/loans/02-availability.json';
import { expectContract } from '../../support/api-client/schema';
import { cleanupBooks, seedBooks, seeded, type BooksByTitle } from '../../support/api-client/setup/books';
import { listLoans } from '../../support/api-client/setup/loans';
import { cleanupMembers, seedMembers } from '../../support/api-client/setup/members';
import type { Book } from '../../support/api-client/types';

const { data } = fixture;

/** Asserts the copies of the book on the shelf, in GET /api/books/{id} and in the catalog search for its title alike. */
function expectOnShelf(book: Book, copies: number, available: number): void {
  cy.apiGetBook(book.id).then((one) => {
    expect(one.status).to.eq(200);
    expectContract(one, 'getBook');
    expect(one.body).to.deep.include({ title: book.title, copies, available });
  });
  cy.apiGetBooks({ q: book.title }).then((search) => {
    expect(search.status).to.eq(200);
    expectContract(search, 'getBooks');
    expect(search.body.data.map((found) => ({ title: found.title, available: found.available }))).to.deep.eq([
      { title: book.title, available },
    ]);
  });
}

/**
 * The titles GET /api/books lists with the available filter, in the order received, once the status, the contract
 * and the field the filter targets are checked: every row has a copy on the shelf (true) or none (false).
 */
function titlesWhereAvailable(q: string, available: boolean): Cypress.Chainable<string[]> {
  return cy.apiGetBooks({ q, available: String(available) }).then((search) => {
    expect(search.status).to.eq(200);
    expectContract(search, 'getBooks');
    for (const book of search.body.data) {
      expect(book.available > 0, `${book.title}: ${book.available} on the shelf`).to.eq(available);
    }
    return search.body.data.map((book) => book.title);
  });
}

// Every test borrows as members of its own, with books of its own, all created here by the librarian.
describe('Loans - Availability API', () => {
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

  it('1 - takes a copy off the shelf on a borrow and puts it back on the return, in the book and in the catalog search alike', () => {
    const scenario = data.scenarios.it1;
    const book = seeded(books, scenario.book);
    expectOnShelf(book, scenario.copies, scenario.expectedAvailable.before);
    cy.apiPostLoan({ bookId: book.id }, { as: scenario.member }).then((borrowed) => {
      expect(borrowed.status).to.eq(201);
      expectOnShelf(book, scenario.copies, scenario.expectedAvailable.onLoan);
      cy.apiPostLoanReturn(borrowed.body.id, { as: scenario.member }).its('status').should('eq', 200);
      expectOnShelf(book, scenario.copies, scenario.expectedAvailable.afterReturn);
    });
  });

  it('2 - gives the last copy to only one of two members borrowing it at the same time: one 201, one NO_COPIES_AVAILABLE, 0 on the shelf', () => {
    const scenario = data.scenarios.it2;
    const book = seeded(books, scenario.book);
    cy.apiGetBook(book.id).its('body.available').should('eq', scenario.availableBefore);
    cy.apiPostLoansAtOnce(scenario.members.map((member) => ({ body: { bookId: book.id }, as: member }))).then((answers) => {
      for (const answer of answers) expectContract(answer, 'postLoan');
      expect(answers.map((answer) => answer.status).sort((a, b) => a - b)).to.deep.eq(scenario.expectedStatuses);
      const won = answers.find((answer) => answer.status === 201);
      const lost = answers.find((answer) => answer.status === 409);
      expect(lost?.body).to.deep.eq({ error: scenario.expectedError });

      cy.apiGetBook(book.id).its('body.available').should('eq', scenario.expectedAvailable);
      listLoans().then((active) => {
        // the librarian sees every member's active loans: exactly one is for this book, the one that won
        expect(active.filter((loan) => loan.book.id === book.id).map((loan) => loan.id)).to.deep.eq([won?.body.id]);
      });
    });
  });

  it('3 - leaves a book out of available=true and lists it in available=false while its only copy is on loan, then lists it again after the return', () => {
    const scenario = data.scenarios.it3; // q matches this test's two books: the only copy, and one with copies to spare
    cy.apiPostLoan({ bookId: seeded(books, scenario.book).id }, { as: scenario.member }).then((borrowed) => {
      expect(borrowed.status).to.eq(201);
      titlesWhereAvailable(scenario.q, true).should('deep.eq', scenario.onLoan.available);
      titlesWhereAvailable(scenario.q, false).should('deep.eq', scenario.onLoan.unavailable);
      cy.apiPostLoanReturn(borrowed.body.id, { as: scenario.member }).its('status').should('eq', 200);
      titlesWhereAvailable(scenario.q, true).should('deep.eq', scenario.afterReturn.available);
    });
  });
});
