// The API specs' one HTTP layer. Every command in commands/ sends its call through send(), or sendAtOnce() for
// calls that must be in flight together. Both add the caller's credentials, log one line without them, and
// never fail on an error status, so that a spec can assert on a refusal; setup helpers pass `expected` instead.
import { apiRequest, librarianAuth, type ApiCall } from '../api';

/** The role a call runs as when it names none: the librarian, who creates the members and books. */
const DEFAULT_ROLE = 'librarian';

/** The bearer tokens of the members a spec signed in (POST /api/auth/login), by email. Never logged. */
const memberTokens = new Map<string, string>();

export type CallOptions = {
  /**
   * Who calls: 'librarian' (API_TOKEN_LIBRARIAN, the default), the email of a member the spec signed in, or
   * null for no credentials at all.
   */
  as?: string | null;
  /**
   * For setup: the statuses the call must answer with, or it fails naming the call and the API's error code.
   * Tests leave it out and assert on the response.
   */
  expected?: number[];
};

/** A call sent at the same time as others (sendAtOnce), and who makes it. */
export type AtOnceCall = Pick<ApiCall, 'method' | 'url' | 'body'> & { as: string | null };

/** What the API answered to one call of a batch sent at once. */
export type AtOnceResponse<T> = { status: number; headers: Record<string, string>; body: T };

/** Keeps a member's token for the calls made `as` that member's email. */
export function rememberMemberToken(email: string, token: string): void {
  memberTokens.set(email.toLowerCase(), token);
}

export function forgetMemberToken(email: string): void {
  memberTokens.delete(email.toLowerCase());
}

/** The Authorization header of `as`. `secrets` holds what cy.env() yielded for API_TOKEN_LIBRARIAN. */
function authHeaders(as: string | null, secrets: Record<string, unknown>): Record<string, string> {
  if (as === null) return {};
  if (as === DEFAULT_ROLE) return librarianAuth(secrets);
  const token = memberTokens.get(as.toLowerCase());
  if (!token) throw new Error(`${as} is not signed in: seedMembers signs in the spec's members.`);
  return { Authorization: `Bearer ${token}` };
}

/** The path and query of a call, for the command log. */
function target({ url, qs }: Pick<ApiCall, 'url' | 'qs'>): string {
  const query = new URLSearchParams(qs).toString();
  return query ? `${url}?${query}` : url;
}

/** Sends one call as `as`, and yields the response as it is, whatever its status, unless `expected` is set. */
export function send<T>(
  call: Omit<ApiCall, 'headers' | 'log'>,
  { as = DEFAULT_ROLE, expected }: CallOptions = {},
): Cypress.Chainable<Cypress.Response<T>> {
  Cypress.log({ name: 'api', displayName: call.method, message: target(call) });
  // log: false, because the request's headers carry the token: the line above is the call's log.
  const request = (secrets: Record<string, unknown>) =>
    apiRequest<T>({ ...call, headers: authHeaders(as, secrets), log: false }, expected);
  // cy.request also sends the browser's cookies, and every sign-in leaves its `sid` cookie behind: a call
  // without credentials drops them first.
  if (as === null) return cy.clearAllCookies({ log: false }).then(() => request({}));
  if (as === DEFAULT_ROLE) return cy.env(['API_TOKEN_LIBRARIAN'], { log: false }).then(request);
  return request({});
}

/**
 * Sends the calls at the same time and yields what the API answered to each, in order. Cypress runs commands one
 * at a time, so two cy.request calls are never in flight together: the `sendAtOnce` task of
 * cypress.api.config.ts sends them from Node instead. Its argument carries the tokens, so it is not logged.
 */
export function sendAtOnce<T>(calls: readonly AtOnceCall[]): Cypress.Chainable<AtOnceResponse<T>[]> {
  for (const call of calls) Cypress.log({ name: 'api', displayName: call.method, message: `${call.url} (at once)` });
  return cy.env(['API_TOKEN_LIBRARIAN'], { log: false }).then((secrets) =>
    cy.task<AtOnceResponse<T>[]>(
      'sendAtOnce',
      calls.map(({ as, ...call }) => ({ ...call, headers: authHeaders(as, secrets) })),
      { log: false },
    ),
  );
}
