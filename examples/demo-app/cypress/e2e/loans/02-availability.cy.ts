import fixture from '../../fixtures/e2e/loans/02-availability.json';

const { data } = fixture;

// Every test signs in as a member of its own, created here by the librarian.
describe('Loans - Availability', () => {
  before(() => {
    data.seedMembers.forEach((member) => cy.deleteMember(member.email)); // leftovers of an aborted run
    cy.postMembers(data.seedMembers);
  });

  after(() => {
    data.seedMembers.forEach((member) => cy.deleteMember(member.email));
  });

  it('1 - shows for every book on the catalog how many copies are on the shelf out of the total', () => {
    const scenario = data.scenarios.it1;
    const pattern = new RegExp(scenario.pattern);
    cy.login(scenario.member);
    cy.visit('/');
    cy.get('[data-testid="book-card"] [data-testid="availability"]').should(($availability) => {
      expect($availability).to.have.length(scenario.booksOnFirstPage);
      $availability.each((_, element) => {
        expect(element.textContent).to.match(pattern);
      });
    });
    cy.get(`[data-testid="book-card"][data-book-id="${scenario.book.id}"] [data-testid="availability"]`).should(
      'have.text',
      scenario.available,
    );
  });

  it("2 - shows one copy fewer after a borrow and every copy again after the return, on the catalog and the book's page", () => {
    const scenario = data.scenarios.it2;
    const onCatalog = `[data-testid="book-card"][data-book-id="${scenario.book.id}"] [data-testid="availability"]`;
    const onBookPage = '[data-testid="book-detail"] [data-testid="availability"]';
    cy.login(scenario.member);
    cy.visit('/', { qs: { q: scenario.book.title } });
    cy.get(onCatalog).should('have.text', scenario.availableBefore);

    cy.postLoans(scenario.loans); // the member borrows one copy, through the API
    cy.visit('/', { qs: { q: scenario.book.title } });
    cy.get(onCatalog).should('have.text', scenario.availableOnLoan);
    cy.visit(`/books/${scenario.book.id}`);
    cy.get(onBookPage).should('have.text', scenario.availableOnLoan);

    cy.postLoanReturns(scenario.member); // and returns it
    cy.visit('/', { qs: { q: scenario.book.title } });
    cy.get(onCatalog).should('have.text', scenario.availableAfterReturn);
    cy.visit(`/books/${scenario.book.id}`);
    cy.get(onBookPage).should('have.text', scenario.availableAfterReturn);
  });
});
