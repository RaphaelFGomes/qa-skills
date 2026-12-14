// Keyboard use. cy.press sends native key events (keydown, keyup) to the page, one key at a time.

Cypress.Commands.add('tabTo', { prevSubject: 'element' }, (subject, maxPresses = 100) => {
  const target = subject[0];
  const pressTab = (pressesLeft: number): void => {
    cy.press(Cypress.Keyboard.Keys.TAB);
    cy.document({ log: false }).then((doc) => {
      if (doc.activeElement === target) return;
      if (pressesLeft <= 1) throw new Error(`Tab did not reach the control after ${maxPresses} presses.`);
      pressTab(pressesLeft - 1);
    });
  };
  pressTab(maxPresses);
  return cy.wrap(subject, { log: false });
});

declare global {
  namespace Cypress {
    interface Chainable {
      /**
       * Presses Tab until the subject has focus, as a keyboard user would, starting from wherever the focus
       * is. Fails when Tab never gets there. Yields the subject.
       * @example cy.get('[data-testid="pay-fines-button"]').tabTo()
       */
      tabTo(maxPresses?: number): Chainable<JQuery<HTMLElement>>;
    }
  }
}

export {};
