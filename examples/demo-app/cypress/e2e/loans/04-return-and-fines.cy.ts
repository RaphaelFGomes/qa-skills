import fixture from '../../fixtures/e2e/loans/04-return-and-fines.json';
import { dateFromToday } from '../../support/dates';

const { data } = fixture;

// Every test signs in as a member of its own, created here by the librarian.
describe('Loans - Return and fines', () => {
  before(() => {
    data.seedMembers.forEach((member) => cy.deleteMember(member.email)); // leftovers of an aborted run
    cy.postMembers(data.seedMembers);
    cy.postLoans(data.seedLoans);
  });

  beforeEach(() => {
    cy.intercept('POST', '/api/loans').as('borrow');
    cy.intercept('POST', '/api/loans/*/return').as('return');
    cy.intercept('POST', '/api/members/me/fines/pay').as('payFines');
  });

  after(() => {
    data.seedMembers.forEach((member) => cy.deleteMember(member.email));
  });

  it('1 - returns a book from My loans: it leaves the list and its copy goes back on the shelf', () => {
    const scenario = data.scenarios.it1;
    const availability = '[data-testid="book-detail"] [data-testid="availability"]';
    cy.login(scenario.member);
    cy.visit(`/books/${scenario.book.id}`);
    cy.get(availability).should('have.text', scenario.availableOnLoan);

    cy.visit('/loans');
    cy.getByRole('button', { name: `Return ${scenario.book.title}` }).click();
    cy.wait('@return').its('response.statusCode').should('eq', 200);
    cy.get('[data-testid="empty-loans"]').should('be.visible'); // it was the member's only loan
    cy.contains('[data-testid="loan-row"]', scenario.book.title).should('not.exist');

    cy.visit(`/books/${scenario.book.id}`);
    cy.get(availability).should('have.text', scenario.availableAfterReturn);
  });

  it('2 - lets a member who owes 5.00 borrow again right after paying the fines', () => {
    const scenario = data.scenarios.it2; // a book returned 10 days late: a fine of 5.00
    const availability = `[data-testid="book-card"][data-book-id="${scenario.book.id}"] [data-testid="availability"]`;
    cy.login(scenario.member);

    // Owing 5.00, the borrow is refused.
    cy.visit('/', { qs: { q: scenario.book.title } });
    cy.getByRole('button', { name: `Borrow ${scenario.book.title}` }).click();
    cy.wait('@borrow');
    cy.get('[data-testid="alert"]').should('have.text', scenario.expectedMessage);

    // Pay fines clears what the member owes.
    cy.visit('/loans');
    cy.get('[data-testid="fines-total"]').should('have.text', scenario.owed);
    cy.get('[data-testid="pay-fines-button"]').click();
    cy.wait('@payFines').its('response.statusCode').should('eq', 200);
    cy.get('[data-testid="fines-total"]').should('have.text', scenario.owedAfterPaying);

    // The borrow right after succeeds.
    cy.visit('/', { qs: { q: scenario.book.title } });
    cy.get(availability).should('have.text', scenario.availableBefore);
    cy.getByRole('button', { name: `Borrow ${scenario.book.title}` }).click();
    cy.wait('@borrow').its('response.statusCode').should('eq', 201);
    cy.get(availability).should('have.text', scenario.availableAfter);
    cy.visit('/loans');
    cy.contains('[data-testid="loan-row"]', scenario.book.title)
      .find('[data-testid="loan-due-date"]')
      .should('have.text', dateFromToday(scenario.dueInDays));
  });
});
