import fixture from '../../fixtures/api/loans/01-borrow.json';
import { expectContract } from '../../support/api-client/schema';
import { cleanupBooks, seedBooks, seeded, type BooksByTitle } from '../../support/api-client/setup/books';
import { listLoans, setUpLoans } from '../../support/api-client/setup/loans';
import { cleanupMembers, seedMembers } from '../../support/api-client/setup/members';
import { dateFromToday } from '../../support/dates';

const { data } = fixture;

// Every test borrows as members of its own, with books of its own, all created here by the librarian. Test 7
// calls with no credentials, test 8 as the librarian.
describe('Loans - Borrow API', () => {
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

  it('1 - borrows a book with a copy on the shelf: an active loan from today, due in 14 days, with 0 renewals and 1 left', () => {
    const scenario = data.scenarios.it1;
    cy.apiPostLoan({ bookId: seeded(books, scenario.book).id }, { as: scenario.member }).then((borrowed) => {
      expect(borrowed.status).to.eq(201);
      expectContract(borrowed, 'postLoan');
      expect(borrowed.headers.location).to.eq(`/api/loans/${borrowed.body.id}`);
      expect(borrowed.body).to.deep.include({
        ...scenario.expectedLoan,
        borrowedOn: dateFromToday(0),
        dueOn: dateFromToday(data.scope.loanDays),
      });
      expect(borrowed.body.book.title).to.eq(scenario.book);

      cy.apiGetLoans({}, { as: scenario.member }).then((listed) => {
        expect(listed.status).to.eq(200);
        expectContract(listed, 'getLoans');
        expect(listed.body.data).to.deep.eq([borrowed.body]); // the member's only loan, as the borrow returned it
      });
    });
  });

  it('2 - stops a member at 3 books on loan: the third borrow succeeds, the fourth is refused with LOAN_LIMIT_REACHED and not saved', () => {
    const scenario = data.scenarios.it2;
    setUpLoans(scenario.loans, books); // 2 books on loan
    cy.apiPostLoan({ bookId: seeded(books, scenario.third).id }, { as: scenario.member }).then((third) => {
      expect(third.status).to.eq(201);
      expectContract(third, 'postLoan');
      expect(third.body.book.title).to.eq(scenario.third);
    });
    cy.apiPostLoan({ bookId: seeded(books, scenario.fourth).id }, { as: scenario.member }).then((fourth) => {
      expect(fourth.status).to.eq(409);
      expectContract(fourth, 'postLoan');
      expect(fourth.body).to.deep.eq({ error: scenario.expectedError });
    });
    cy.apiGetLoans({}, { as: scenario.member }).then((listed) => {
      expect(listed.status).to.eq(200);
      expect(listed.body.data.map((loan) => loan.book.title)).to.deep.eq(scenario.expectedTitles);
    });
    cy.apiGetBook(seeded(books, scenario.fourth).id).its('body.available').should('eq', scenario.fourthAvailable);
  });

  it('3 - frees a place under the loan limit when a book is returned: the next borrow succeeds, 3 books on loan again', () => {
    const scenario = data.scenarios.it3;
    setUpLoans(scenario.loans, books).then(([first]) => {
      // 3 books on loan: the member returns the first one
      cy.apiPostLoanReturn(first.id, { as: scenario.member }).its('status').should('eq', 200);
    });
    cy.apiPostLoan({ bookId: seeded(books, scenario.next).id }, { as: scenario.member }).then((next) => {
      expect(next.status).to.eq(201);
      expectContract(next, 'postLoan');
      expect(next.body.book.title).to.eq(scenario.next);
    });
    cy.apiGetLoans({}, { as: scenario.member }).then((listed) => {
      expect(listed.status).to.eq(200);
      expect(listed.body.data.map((loan) => loan.book.title)).to.deep.eq(scenario.expectedTitles);
    });
  });

  it('4 - refuses a second copy of a book the member has on loan with ALREADY_BORROWED: no second loan, same copies on the shelf', () => {
    const scenario = data.scenarios.it4;
    const book = seeded(books, scenario.book);
    setUpLoans(scenario.loans, books); // one copy on loan, the others still on the shelf
    cy.apiGetBook(book.id).its('body.available').should('eq', scenario.expectedAvailable);
    cy.apiPostLoan({ bookId: book.id }, { as: scenario.member }).then((again) => {
      expect(again.status).to.eq(409);
      expectContract(again, 'postLoan');
      expect(again.body).to.deep.eq({ error: scenario.expectedError });
    });
    cy.apiGetLoans({}, { as: scenario.member }).then((listed) => {
      expect(listed.status).to.eq(200);
      expect(listed.body.data.map((loan) => loan.book.title)).to.deep.eq(scenario.expectedTitles);
    });
    cy.apiGetBook(book.id).its('body.available').should('eq', scenario.expectedAvailable);
  });

  data.scenarios.it5.forEach((row) => {
    it(`5 - lets ${row.case}: the one-copy rule only counts the books on loan right now`, () => {
      setUpLoans(row.loans, books);
      cy.apiPostLoan({ bookId: seeded(books, row.book).id }, { as: row.borrower }).then((borrowed) => {
        expect(borrowed.status).to.eq(201);
        expectContract(borrowed, 'postLoan');
        expect(borrowed.body.status).to.eq('active');
        expect(borrowed.body.book.title).to.eq(row.book);
      });
    });
  });

  it('6 - refuses a borrow with NO_COPIES_AVAILABLE when another member has the only copy: no loan, still 0 on the shelf', () => {
    const scenario = data.scenarios.it6;
    const book = seeded(books, scenario.book);
    setUpLoans(scenario.loans, books); // the other member takes the only copy
    cy.apiPostLoan({ bookId: book.id }, { as: scenario.member }).then((refused) => {
      expect(refused.status).to.eq(409);
      expectContract(refused, 'postLoan');
      expect(refused.body).to.deep.eq({ error: scenario.expectedError });
    });
    cy.apiGetLoans({}, { as: scenario.member }).its('body.data').should('deep.eq', []);
    cy.apiGetBook(book.id).its('body.available').should('eq', scenario.expectedAvailable);
  });

  it('7 - refuses a borrow without credentials with 401: no loan, same copies on the shelf', () => {
    const scenario = data.scenarios.it7;
    const book = seeded(books, scenario.book);
    cy.apiPostLoan({ bookId: book.id }, { as: null }).then((refused) => {
      expect(refused.status).to.eq(401);
      expectContract(refused, 'postLoan');
      expect(refused.body).to.have.nested.property('error.code', scenario.expectedError.code);
    });
    listLoans({ status: 'all' }).then((loans) => {
      expect(loans.filter((loan) => loan.book.id === book.id)).to.deep.eq([]); // the librarian sees every loan
    });
    cy.apiGetBook(book.id).its('body.available').should('eq', scenario.expectedAvailable);
  });

  it('8 - refuses a borrow by a librarian with MEMBERS_ONLY: no loan, same copies on the shelf', () => {
    const scenario = data.scenarios.it8;
    const book = seeded(books, scenario.book);
    cy.apiPostLoan({ bookId: book.id }, { as: scenario.caller }).then((refused) => {
      expect(refused.status).to.eq(403);
      expectContract(refused, 'postLoan');
      expect(refused.body).to.have.nested.property('error.code', scenario.expectedError.code);
    });
    listLoans({ status: 'all' }).then((loans) => {
      expect(loans.filter((loan) => loan.book.id === book.id)).to.deep.eq([]);
    });
    cy.apiGetBook(book.id).its('body.available').should('eq', scenario.expectedAvailable);
  });
});
