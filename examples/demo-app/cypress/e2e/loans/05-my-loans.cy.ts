import fixture from '../../fixtures/e2e/loans/05-my-loans.json';
import { dateFromToday } from '../../support/dates';

const { data } = fixture;

// Every test signs in as a member of its own, created here by the librarian.
describe('Loans - My loans', () => {
  before(() => {
    data.seedMembers.forEach((member) => cy.deleteMember(member.email)); // leftovers of an aborted run
    cy.postMembers(data.seedMembers);
    cy.postLoans(data.seedLoans); // borrowed in a different order from their due dates
  });

  after(() => {
    data.seedMembers.forEach((member) => cy.deleteMember(member.email));
  });

  it('1 - lists the books on loan earliest due date first, with each due date and the renewals left', () => {
    const scenario = data.scenarios.it1;
    cy.login(scenario.member);
    cy.visit('/loans');
    cy.get('[data-testid="loan-title"]').should(($titles) => {
      expect($titles.toArray().map((title) => title.textContent)).to.deep.equal(scenario.expectedTitles);
    });
    cy.get('[data-testid="loan-due-date"]').should(($dates) => {
      expect($dates.toArray().map((date) => date.textContent)).to.deep.equal(
        scenario.expectedDueInDays.map((days) => dateFromToday(days)),
      );
    });
    cy.get('[data-testid="renewals-left"]').should(($renewals) => {
      expect($renewals.toArray().map((renewals) => renewals.textContent)).to.deep.equal(scenario.expectedRenewalsLeft);
    });
  });

  it('2 - marks a loan 3 days past its due date as overdue by 3 days, and a loan due today as on time', () => {
    const scenario = data.scenarios.it2;
    cy.login(scenario.member);
    cy.visit('/loans');
    cy.contains('[data-testid="loan-row"]', scenario.overdue.title).within(() => {
      cy.get('[data-testid="loan-due-date"]').should('have.text', dateFromToday(scenario.overdue.dueInDays));
      cy.get('[data-testid="overdue-badge"]').should('have.text', scenario.overdue.status);
    });
    cy.contains('[data-testid="loan-row"]', scenario.dueToday.title).within(() => {
      cy.get('[data-testid="loan-due-date"]').should('have.text', dateFromToday(scenario.dueToday.dueInDays));
      cy.get('[data-testid="overdue-badge"]').should('not.exist');
      cy.get('[data-testid="on-time-badge"]').should('have.text', scenario.dueToday.status);
    });
  });
});
