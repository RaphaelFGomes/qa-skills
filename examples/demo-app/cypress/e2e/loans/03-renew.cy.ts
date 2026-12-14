import fixture from '../../fixtures/e2e/loans/03-renew.json';
import { dateFromToday } from '../../support/dates';

const { data } = fixture;

// Every test signs in as a member of its own, created here by the librarian.
describe('Loans - Renew', () => {
  before(() => {
    data.seedMembers.forEach((member) => cy.deleteMember(member.email)); // leftovers of an aborted run
    cy.postMembers(data.seedMembers);
    cy.postLoans(data.seedLoans);
  });

  beforeEach(() => {
    cy.intercept('POST', '/api/loans/*/renew').as('renew');
  });

  after(() => {
    data.seedMembers.forEach((member) => cy.deleteMember(member.email));
  });

  it('1 - renews a loan from My loans: due 14 days after the previous due date, no renewals left', () => {
    const scenario = data.scenarios.it1;
    cy.login(scenario.member);
    cy.visit('/loans'); // borrowed 5 days ago, so "after the due date" and "after today" differ
    cy.contains('[data-testid="loan-row"]', scenario.book.title).within(() => {
      cy.get('[data-testid="loan-due-date"]').should('have.text', dateFromToday(scenario.dueInDaysBefore));
      cy.get('[data-testid="renewals-left"]').should('have.text', scenario.renewalsLeftBefore);
    });

    cy.getByRole('button', { name: `Renew ${scenario.book.title}` }).click();
    cy.wait('@renew').its('response.statusCode').should('eq', 200);
    // The page reloads with the new state: each assertion looks the row up again.
    cy.contains('[data-testid="loan-row"]', scenario.book.title)
      .find('[data-testid="loan-due-date"]')
      .should('have.text', dateFromToday(scenario.dueInDaysAfter));
    cy.contains('[data-testid="loan-row"]', scenario.book.title)
      .find('[data-testid="renewals-left"]')
      .should('have.text', scenario.renewalsLeftAfter);
  });

  data.scenarios.it2.forEach((row) => {
    it(`2 - refuses to renew a loan ${row.case}, says why and keeps its due date and renewals left`, () => {
      cy.login(row.member);
      cy.visit('/loans');
      cy.contains('[data-testid="loan-row"]', row.book.title).within(() => {
        cy.get('[data-testid="loan-due-date"]').should('have.text', dateFromToday(row.dueInDays));
        cy.get('[data-testid="renewals-left"]').should('have.text', row.renewalsLeft);
      });

      cy.getByRole('button', { name: `Renew ${row.book.title}` }).click();
      cy.wait('@renew');
      cy.get('[data-testid="alert"]').should('have.text', row.expectedMessage);

      cy.reload(); // what the app saved, not what the page still shows
      cy.contains('[data-testid="loan-row"]', row.book.title).within(() => {
        cy.get('[data-testid="loan-due-date"]').should('have.text', dateFromToday(row.dueInDays));
        cy.get('[data-testid="renewals-left"]').should('have.text', row.renewalsLeft);
      });
    });
  });
});
