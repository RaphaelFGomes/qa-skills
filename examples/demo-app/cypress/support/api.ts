// Helpers for the custom commands' API calls. The API and the pages share one origin, so every path
// is relative to baseUrl (BASE_URL).

/** One call to the app's API (openapi.json). */
export type ApiCall = {
  method: 'GET' | 'POST' | 'DELETE';
  url: string;
  body?: object;
  qs?: Record<string, string>;
  headers?: Record<string, string>;
  /** false for a call that carries a password or a token, so that it stays out of the command log */
  log?: boolean;
};

type ApiErrorBody = { error?: { code?: string; message?: string } };

/** " CODE: message" from the API's error shape, or nothing. */
function describeError(body: unknown): string {
  const error = (body as ApiErrorBody | null)?.error;
  return error?.code ? ` ${error.code}: ${error.message ?? ''}` : '';
}

/**
 * Sends one API call and checks that it answered with one of the `expected` statuses.
 *
 * Not with Cypress's failOnStatusCode: its error prints the request's headers and body, which carry the
 * password, the librarian's token or the session cookie. This error names the call and the API's error
 * code and message instead.
 */
export function apiRequest<T = unknown>(call: ApiCall, expected: number[]): Cypress.Chainable<Cypress.Response<T>> {
  return cy.request<T>({ ...call, failOnStatusCode: false }).then((response) => {
    if (!expected.includes(response.status)) {
      throw new Error(
        `${call.method} ${call.url} answered ${response.status}${describeError(response.body)}, expected ${expected.join(' or ')}.`,
      );
    }
    return response;
  });
}

/**
 * A value cy.env() yielded, as a string. Fails with the variable's name, never its value, when it is not
 * set. CYPRESS_* values arrive coerced (a numeric password as a number), hence String().
 */
export function secret(secrets: Record<string, unknown>, name: string): string {
  const value = secrets[name];
  if (value === undefined || value === null || value === '') {
    throw new Error(`Set ${name}: in cypress.env.json for a local run (see cypress.env.example.json), as CYPRESS_${name} in CI.`);
  }
  return String(value);
}

/** The Authorization header with the librarian's fixed API token (API_TOKEN_LIBRARIAN). */
export function librarianAuth(secrets: Record<string, unknown>): Record<string, string> {
  return { Authorization: `Bearer ${secret(secrets, 'API_TOKEN_LIBRARIAN')}` };
}
