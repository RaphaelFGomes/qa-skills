import { defineConfig } from 'cypress';

// The API specs, apart from the UI specs of cypress.config.ts: run them with
// `cypress run --config-file cypress.api.config.ts`. The app runs outside Cypress: CI starts it (with
// DEMO_TEST_MODE=1, for POST /api/test/loans/{id}/age) and exports API_URL before the tests. Secrets are read
// with cy.env(), as in the UI specs: from cypress.env.json for a local run (copy cypress.env.example.json), from
// CYPRESS_<NAME> variables in CI.

/** One call of a batch sent at the same time. Its headers already carry the caller's token. */
type AtOnceRequest = { method: string; url: string; headers: Record<string, string>; body?: object };

/**
 * Sends the calls together and resolves with what the API answered to each, in order: status, headers and body.
 * Cypress runs commands one at a time, so two cy.request calls are never in flight together: this task is the
 * one way the API specs send calls without cy.request (sendAtOnce in cypress/support/api-client/request.ts).
 */
function sendAtOnce(baseUrl: string | null, requests: AtOnceRequest[]) {
  if (!baseUrl) throw new Error('Set API_URL: the API specs need the URL of the API.');
  return Promise.all(
    requests.map(async ({ method, url, headers, body }) => {
      const response = await fetch(new URL(url, baseUrl), {
        method,
        headers: body === undefined ? headers : { ...headers, 'Content-Type': 'application/json' },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      const answeredHeaders: Record<string, string> = {};
      response.headers.forEach((value, name) => {
        answeredHeaders[name] = value;
      });
      const text = await response.text();
      const isJson = (answeredHeaders['content-type'] ?? '').includes('application/json');
      return { status: response.status, headers: answeredHeaders, body: isJson && text ? JSON.parse(text) : text };
    }),
  );
}

export default defineConfig({
  e2e: {
    // CI's API_URL ends with '/', and every path the API commands send starts with one.
    baseUrl: process.env.API_URL?.replace(/\/+$/, ''),
    specPattern: 'cypress/api/**/*.cy.ts',
    supportFile: 'cypress/support/api-client/index.ts',
    setupNodeEvents(on, config) {
      on('task', {
        sendAtOnce: (requests: AtOnceRequest[]) => sendAtOnce(config.baseUrl, requests),
      });
    },
  },
  screenshotOnRunFailure: false, // an API spec has no page to capture
  // In CI, one JUnit file per spec, apart from the UI specs' results.
  reporter: process.env.CI ? 'junit' : 'spec',
  reporterOptions: { mochaFile: 'cypress/results/api/junit-[hash].xml' },
});
