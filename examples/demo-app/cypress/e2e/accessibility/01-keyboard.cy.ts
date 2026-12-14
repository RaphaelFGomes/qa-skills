import fixture from '../../fixtures/e2e/accessibility/01-keyboard.json';
import { dateFromToday } from '../../support/dates';

const { data } = fixture;

// Every link and enabled form control. The app sets no tabindex, so their document order is also the Tab
// order. Selected by element type on purpose: test 1 sweeps the whole page, not one business element.
const KEYBOARD_CONTROLS = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled])';

// Every test signs in as a member of its own, created here by the librarian.
describe('Accessibility - Keyboard', () => {
  before(() => {
    data.seedMembers.forEach((member) => cy.deleteMember(member.email)); // leftovers of an aborted run
    cy.postMembers(data.seedMembers);
    cy.postLoans(data.seedLoans);
  });

  beforeEach(() => {
    cy.intercept('POST', '/api/loans').as('borrow');
    cy.intercept('POST', '/api/loans/*/renew').as('renew');
    cy.intercept('POST', '/api/loans/*/return').as('return');
    cy.intercept('POST', '/api/members/me/fines/pay').as('payFines');
  });

  after(() => {
    data.seedMembers.forEach((member) => cy.deleteMember(member.email));
  });

  data.scenarios.it1.forEach((row) => {
    it(`1 - moves through every link and button on ${row.case} with Tab, in order, without trapping focus`, () => {
      cy.login(row.member);
      cy.visit(row.path);
      cy.get(KEYBOARD_CONTROLS).first().focus().should('have.focus');
      cy.get(KEYBOARD_CONTROLS).then(($controls) => {
        for (let index = 1; index < $controls.length; index += 1) {
          cy.press(Cypress.Keyboard.Keys.TAB);
          cy.get(KEYBOARD_CONTROLS).eq(index).should('have.focus');
        }
      });
    });
  });

  it('2 - borrows, renews, returns and pays fines with Space, reaching each button with Tab', () => {
    const scenario = data.scenarios.it2; // the member has a book 1 day late, to return with a fine
    const availability = `[data-testid="book-card"][data-book-id="${scenario.borrow.book.id}"] [data-testid="availability"]`;
    cy.login(scenario.member);

    // Borrow from the catalog.
    cy.visit('/', { qs: { q: scenario.borrow.book.title } });
    cy.get(availability).should('have.text', scenario.borrow.availableBefore);
    cy.getByRole('button', { name: `Borrow ${scenario.borrow.book.title}` }).tabTo();
    cy.press(Cypress.Keyboard.Keys.SPACE);
    cy.wait('@borrow').its('response.statusCode').should('eq', 201);
    cy.get(availability).should('have.text', scenario.borrow.availableAfter);

    // Renew that loan from My loans.
    cy.visit('/loans');
    cy.contains('[data-testid="loan-row"]', scenario.borrow.book.title)
      .find('[data-testid="loan-due-date"]')
      .should('have.text', dateFromToday(scenario.borrow.dueInDays));
    cy.getByRole('button', { name: `Renew ${scenario.borrow.book.title}` }).tabTo();
    cy.press(Cypress.Keyboard.Keys.SPACE);
    cy.wait('@renew').its('response.statusCode').should('eq', 200);
    cy.contains('[data-testid="loan-row"]', scenario.borrow.book.title)
      .find('[data-testid="loan-due-date"]')
      .should('have.text', dateFromToday(scenario.renew.dueInDays));
    cy.contains('[data-testid="loan-row"]', scenario.borrow.book.title)
      .find('[data-testid="renewals-left"]')
      .should('have.text', scenario.renew.renewalsLeft);

    // Return the late book: its fine shows in Unpaid fines.
    cy.getByRole('button', { name: `Return ${scenario.return.book.title}` }).tabTo();
    cy.press(Cypress.Keyboard.Keys.SPACE);
    cy.wait('@return').its('response.statusCode').should('eq', 200);
    cy.get('[data-testid="fines-total"]').should('have.text', scenario.return.owed);
    cy.contains('[data-testid="loan-row"]', scenario.return.book.title).should('not.exist');

    // Pay the fines.
    cy.get('[data-testid="pay-fines-button"]').tabTo();
    cy.press(Cypress.Keyboard.Keys.SPACE);
    cy.wait('@payFines').its('response.statusCode').should('eq', 200);
    cy.get('[data-testid="fines-total"]').should('have.text', scenario.payFines.owed);
  });
});
