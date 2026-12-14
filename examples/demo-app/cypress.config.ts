import { defineConfig } from 'cypress';

// The app runs outside Cypress: CI starts it (with DEMO_TEST_MODE=1, for POST /api/test/loans/{id}/age)
// and exports BASE_URL before the tests. The API shares that origin, so every cy.request uses baseUrl.
// Secrets are read with cy.env(): from cypress.env.json for a local run (copy cypress.env.example.json),
// from CYPRESS_<NAME> variables in CI.
export default defineConfig({
  e2e: {
    baseUrl: process.env.BASE_URL,
    specPattern: 'cypress/e2e/**/*.cy.ts',
    supportFile: 'cypress/support/e2e.ts',
  },
  // In CI, one JUnit file per spec; screenshots of failed tests go to cypress/screenshots/.
  reporter: process.env.CI ? 'junit' : 'spec',
  reporterOptions: { mochaFile: 'cypress/results/junit-[hash].xml' },
});
