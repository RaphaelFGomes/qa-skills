import fixture from '../../fixtures/api/loans/06-my-loans.json';
import { expectContract } from '../../support/api-client/schema';
import { cleanupBooks, seedBooks, type BooksByTitle } from '../../support/api-client/setup/books';
import { setUpLoans } from '../../support/api-client/setup/loans';
import { cleanupMembers, seedMembers, type MembersByEmail } from '../../support/api-client/setup/members';
import { dateFromToday } from '../../support/dates';

const { data } = fixture;

// Every test lists the loans of members of its own, of books of its own, all created here by the librarian.
describe('Loans - My loans API', () => {
  let books: BooksByTitle;
  let members: MembersByEmail;

  before(() => {
    cleanupMembers(data.seedMembers); // leftovers of an aborted run: the members (and their loans) first
    cleanupBooks(data.seedBooks);
    seedMembers(data.seedMembers).then((created) => {
      members = created;
    });
    seedBooks(data.seedBooks).then((created) => {
      books = created;
    });
  });

  after(() => {
    cleanupMembers(data.seedMembers);
    cleanupBooks(data.seedBooks);
  });

  it("1 - lists only the member's own books on loan, earliest due date first, without the returned loan", () => {
    const scenario = data.scenarios.it1;
    // borrowed in the opposite order of their due dates, after a loan already returned; another member has one too
    setUpLoans(scenario.loans, books);
    cy.apiGetLoans({}, { as: scenario.member }).then((listed) => {
      expect(listed.status).to.eq(200);
      expectContract(listed, 'getLoans');
      expect(listed.body.data.map((loan) => loan.book.title)).to.deep.eq(scenario.expectedTitles);
      expect(listed.body.data.map((loan) => loan.dueOn)).to.deep.eq(scenario.expectedDueInDays.map((days) => dateFromToday(days)));
      for (const loan of listed.body.data) {
        expect(loan.memberId, `${loan.book.title}: whose loan`).to.eq(members[scenario.member].id);
        expect(loan.status, `${loan.book.title}: status`).to.eq('active');
      }
    });
  });

  data.scenarios.it2.forEach((row) => {
    it(`2 - reports whether a loan ${row.case} is overdue, and by how many days`, () => {
      setUpLoans(row.loans, books).then(([loan]) => {
        cy.apiGetLoan(loan.id, { as: row.member }).then((read) => {
          expect(read.status).to.eq(200);
          expectContract(read, 'getLoan');
          expect(read.body).to.deep.include({ ...row.expectedOverdue, dueOn: dateFromToday(row.expectedDueInDays) });
        });
      });
    });
  });
});
