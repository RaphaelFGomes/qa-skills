import fixture from '../../fixtures/e2e/loans/01-borrow.json';
import { dateFromToday } from '../../support/dates';

const { data } = fixture;

// Every test signs in as a member of its own, created here by the librarian; test 5 signs in as the librarian.
describe('Loans - Borrow', () => {
  before(() => {
    data.seedMembers.forEach((member) => cy.deleteMember(member.email)); // leftovers of an aborted run
    cy.postMembers(data.seedMembers);
    cy.postLoans(data.seedLoans);
  });

  beforeEach(() => {
    cy.intercept('POST', '/api/loans').as('borrow');
  });

  after(() => {
    data.seedMembers.forEach((member) => cy.deleteMember(member.email));
  });

  it('1 - borrows a book from the catalog: due in 14 days with 1 renewal left, one copy fewer on the shelf', () => {
    const scenario = data.scenarios.it1;
    const availability = `[data-testid="book-card"][data-book-id="${scenario.book.id}"] [data-testid="availability"]`;
    cy.login(scenario.member);
    cy.visit('/', { qs: { q: scenario.book.title } });
    cy.get(availability).should('have.text', scenario.availableBefore);

    cy.getByRole('button', { name: `Borrow ${scenario.book.title}` }).click();
    cy.wait('@borrow').its('response.statusCode').should('eq', 201);
    cy.get(availability).should('have.text', scenario.availableAfter);

    cy.visit('/loans');
    cy.contains('[data-testid="loan-row"]', scenario.book.title).within(() => {
      cy.get('[data-testid="loan-due-date"]').should('have.text', dateFromToday(data.scope.loanDays));
      cy.get('[data-testid="renewals-left"]').should('have.text', scenario.renewalsLeft);
    });
  });

  it('2 - borrows a book from its page: one copy fewer on the page, due in 14 days', () => {
    const scenario = data.scenarios.it2;
    const availability = '[data-testid="book-detail"] [data-testid="availability"]';
    cy.login(scenario.member);
    cy.visit(`/books/${scenario.book.id}`);
    cy.get(availability).should('have.text', scenario.availableBefore);

    cy.get('[data-testid="borrow-button"]').click();
    cy.wait('@borrow').its('response.statusCode').should('eq', 201);
    cy.get(availability).should('have.text', scenario.availableAfter);

    cy.visit('/loans');
    cy.contains('[data-testid="loan-row"]', scenario.book.title)
      .find('[data-testid="loan-due-date"]')
      .should('have.text', dateFromToday(data.scope.loanDays));
  });

  data.scenarios.it3.forEach((row) => {
    it(`3 - refuses a borrow when ${row.case}, says why and adds no loan`, () => {
      cy.login(row.member);
      cy.visit('/', { qs: { q: row.book.title } });
      cy.getByRole('button', { name: `Borrow ${row.book.title}` }).click();
      cy.wait('@borrow');
      cy.get('[data-testid="alert"]').should('have.text', row.expectedMessage);

      cy.visit('/loans');
      cy.get('[data-testid="loan-title"]').should(($titles) => {
        expect($titles.toArray().map((title) => title.textContent)).to.deep.equal(row.expectedLoans);
      });
    });
  });

  it('4 - refuses a borrow when another member took the last copy after the page loaded, says why and adds no loan', () => {
    const scenario = data.scenarios.it4;
    cy.login(scenario.member);
    cy.visit('/', { qs: { q: scenario.book.title } });
    cy.get(`[data-testid="book-card"][data-book-id="${scenario.book.id}"] [data-testid="availability"]`).should(
      'have.text',
      scenario.availableBefore,
    );

    // Borrow is disabled while no copy is on the shelf, so the other member takes the last one now, through
    // the API. That signs the browser in as the other member: sign it back in as this test's member.
    cy.postLoans(scenario.takenByOtherMember);
    cy.postLogin(scenario.member);

    cy.getByRole('button', { name: `Borrow ${scenario.book.title}` }).click();
    cy.wait('@borrow');
    cy.get('[data-testid="alert"]').should('have.text', scenario.expectedMessage);

    cy.visit('/loans');
    cy.get('[data-testid="empty-loans"]').should('be.visible');
  });

  // [E2E-COSTLY] in the mindmap, included on request: one more cached session (the librarian) and two page loads.
  it("5 - shows a librarian no Borrow button on the catalog or a book's page, and creates no loan", () => {
    const scenario = data.scenarios.it5;
    const card = `[data-testid="book-card"][data-book-id="${scenario.book.id}"]`;
    cy.login(scenario.librarian, 'librarian');
    cy.visit('/', { qs: { q: scenario.book.title } });
    cy.get(`${card} [data-testid="availability"]`).should('have.text', scenario.available);
    cy.get(`${card} [data-testid="borrow-button"]`).should('not.exist');

    cy.visit(`/books/${scenario.book.id}`);
    cy.get('[data-testid="book-detail"] [data-testid="availability"]').should('have.text', scenario.available);
    cy.get('[data-testid="borrow-button"]').should('not.exist');

    cy.getMe()
      .then((librarian) => cy.getLoans({ memberId: librarian.id, status: 'all' }))
      .should('be.empty');
  });
});
