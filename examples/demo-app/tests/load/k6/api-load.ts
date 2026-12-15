/**
 * Load test of the Demo Library API for REQ-001's performance requirements, with k6.
 *
 * REQ-001 (docs/requirements/REQ-001-borrow-renew-return.md), Non-functional: catalog search answers
 * in under 300 ms at the 95th percentile with 50 members searching at the same time, with no errors;
 * borrowing, renewing and returning answer in under 500 ms at the 95th percentile under the same load.
 *
 * Each VU is one of the load-test members the app creates in test mode (DEMO_TEST_MODE=1),
 * load-member-001@library.test to load-member-050@library.test: VU n signs in as member n on its
 * first iteration and keeps the session. One iteration is one visit: 3 catalog searches, then a
 * borrow, renew and return of a book with a copy on the shelf. A member can hold at most 3 loans and
 * never two copies of one book, so every journey returns what it borrows.
 *
 * Paths, parameters and bodies come from openapi.json; search words and genres from data/books.json,
 * the seed the app loads. The target comes from BASE_URL, the password from DEMO_MEMBER_PASSWORD in
 * the shell environment (never passed with -e). Load profile and SLOs: profiles.ts.
 */
import http from 'k6/http';
import { check, sleep } from 'k6';
import exec from 'k6/execution';
import type { JSONValue } from 'k6';
import type { Params, Response } from 'k6/http';
import { buildOptions, ENDPOINTS } from './profiles.ts';

export const options = buildOptions();

// The target and the credential come from the environment, never from the script.
const BASE_URL = (__ENV.BASE_URL ?? '').replace(/\/+$/, '');
const PASSWORD = __ENV.DEMO_MEMBER_PASSWORD ?? '';
// How many load-test members exist: the same variable and default as server.js.
const MEMBERS = Number(__ENV.DEMO_LOAD_MEMBERS ?? 50);
const SEARCHES_PER_VISIT = 3;

if (!BASE_URL) {
  throw new Error('Set BASE_URL (for example BASE_URL=http://127.0.0.1:3000)');
}

interface Seed {
  genres: string[];
  books: { title: string; author: string }[];
}

// The seed the app loads, read once in the init stage. The path is relative to this file.
const SEED = JSON.parse(open('../../../data/books.json')) as Seed;
const GENRES = SEED.genres;
const SORTS = ['title', '-title', 'author', '-author', 'year', '-year']; // openapi.json, GET /api/books
const PAGES = Math.ceil(SEED.books.length / 20); // 20 books per page, the API's default pageSize

// Words of four letters or more from the titles, and the authors' last names.
const words = new Set<string>();
for (const book of SEED.books) {
  for (const word of book.title.split(/\s+/)) {
    if (word.length >= 4) words.add(word.replace(/^[.,:;!?'"]+|[.,:;!?'"]+$/g, '').toLowerCase());
  }
  words.add(book.author.split(/\s+/).slice(-1)[0].toLowerCase());
}
const TERMS = [...words].sort();

const pick = <T>(items: readonly T[]): T => items[Math.floor(Math.random() * items.length)];

// The searches the catalog page offers; each search picks one kind at random.
const SEARCHES: ReadonlyArray<() => Record<string, string>> = [
  () => ({ q: pick(TERMS) }),
  () => ({ genre: pick(GENRES), sort: pick(SORTS) }),
  () => ({ available: 'true', sort: pick(SORTS) }),
  () => ({ page: String(1 + Math.floor(Math.random() * PAGES)) }),
];

const query = (fields: Record<string, string>): string =>
  Object.entries(fields)
    .map(([key, value]) => `${key}=${encodeURIComponent(value)}`)
    .join('&');

// Per VU: each VU has its own copy of these.
let token = ''; // the member's session, from POST /api/auth/login
const onLoan = new Map<string, string>(); // book id -> loan id, for the books the member still has

const JSON_BODY = { 'Content-Type': 'application/json' };
// For a request where a 409 is an expected answer; any other status from 400 up is still a failure.
const OK_OR_409 = http.expectedStatuses({ min: 200, max: 399 }, 409);

// `name` keeps each endpoint in one report row whatever the ids, and ties it to its threshold.
function params(name: string, more: Params = {}): Params {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  return { ...more, tags: { name }, headers: { ...headers, ...more.headers } };
}

/** A field of a JSON response (a GJSON path), or undefined when there is no body or no such field. */
const field = (res: Response, path: string): JSONValue | undefined => (res.body ? res.json(path) : undefined);
const isPage = (res: Response): boolean => res.status === 200 && Array.isArray(field(res, 'data.#.id'));

/** Signs in this VU's member: VU n is load-member-00n, so no two VUs share a member. */
function signIn(): boolean {
  const n = exec.vu.idInTest;
  if (n > MEMBERS) {
    exec.test.abort(`Only ${MEMBERS} load-test members exist: run at most ${MEMBERS} VUs (MAX_VUS or VUS).`);
  }
  const email = `load-member-${String(n).padStart(3, '0')}@library.test`;
  const res = http.post(
    `${BASE_URL}/api/auth/login`,
    JSON.stringify({ email, password: PASSWORD }),
    params(ENDPOINTS.signIn, { headers: JSON_BODY }),
  );
  const ok = check(res, {
    'POST /api/auth/login returns 200 with a token': (r) => r.status === 200 && typeof field(r, 'token') === 'string',
  });
  if (ok) token = String(field(res, 'token'));
  return ok;
}

/** A catalog search: by a word, by genre, available books only, or a page of the catalog. */
function searchCatalog(): void {
  const res = http.get(`${BASE_URL}/api/books?${query(pick(SEARCHES)())}`, params(ENDPOINTS.search));
  check(res, { 'GET /api/books returns 200 with a page of books': isPage });
}

/** A random book with a copy on the shelf, in a random genre, that this member doesn't have; '' if none. */
function bookOnTheShelf(): string {
  const res = http.get(
    `${BASE_URL}/api/books?${query({ available: 'true', genre: pick(GENRES) })}`,
    params(ENDPOINTS.search),
  );
  if (!check(res, { 'GET /api/books returns 200 with a page of books': isPage })) return '';
  const ids = field(res, 'data.#.id');
  const free = Array.isArray(ids) ? ids.filter((id): id is string => typeof id === 'string' && !onLoan.has(id)) : [];
  return free.length ? pick(free) : '';
}

/** Borrows the book: the loan id, or '' when the borrow was refused or failed. */
function borrow(bookId: string): string {
  const res = http.post(
    `${BASE_URL}/api/loans`,
    JSON.stringify({ bookId }),
    // A 409 is not a failed request here: NO_COPIES_AVAILABLE means another member took the last copy
    // since the search, an expected business refusal. The check fails any other 409.
    params(ENDPOINTS.borrow, { headers: JSON_BODY, responseCallback: OK_OR_409 }),
  );
  check(res, {
    'POST /api/loans returns 201 with a loan, or 409 NO_COPIES_AVAILABLE': (r) =>
      (r.status === 201 && typeof field(r, 'id') === 'string') ||
      (r.status === 409 && field(r, 'error.code') === 'NO_COPIES_AVAILABLE'),
  });
  const loanId = res.status === 201 ? field(res, 'id') : undefined;
  if (typeof loanId !== 'string') return '';
  onLoan.set(bookId, loanId);
  return loanId;
}

function renew(loanId: string): void {
  const res = http.post(`${BASE_URL}/api/loans/${loanId}/renew`, null, params(ENDPOINTS.renew));
  check(res, { 'POST /api/loans/{id}/renew returns 200': (r) => r.status === 200 });
}

/**
 * Returns the book. On a retry (an earlier return failed), 409 LOAN_NOT_ACTIVE means the earlier
 * attempt went through after all. A book still on loan is tried again by the next journey.
 */
function returnBook(bookId: string, loanId: string, retry: boolean): void {
  const url = `${BASE_URL}/api/loans/${loanId}/return`;
  const ok = retry
    ? check(http.post(url, null, params(ENDPOINTS.return, { responseCallback: OK_OR_409 })), {
        'POST /api/loans/{id}/return, retried, returns 200 or 409 LOAN_NOT_ACTIVE': (r) =>
          r.status === 200 || (r.status === 409 && field(r, 'error.code') === 'LOAN_NOT_ACTIVE'),
      })
    : check(http.post(url, null, params(ENDPOINTS.return)), {
        'POST /api/loans/{id}/return returns 200': (r) => r.status === 200,
      });
  if (ok) onLoan.delete(bookId);
}

/** Borrows a book with a copy on the shelf, renews the loan, then returns the book. */
function borrowRenewReturn(): void {
  for (const [bookId, loanId] of [...onLoan]) returnBook(bookId, loanId, true); // a return that failed before
  const bookId = bookOnTheShelf();
  const loanId = bookId ? borrow(bookId) : '';
  if (!loanId) return;
  renew(loanId);
  returnBook(bookId, loanId, false);
}

export function setup(): void {
  // Checked here rather than at the top: k6 inspect loads the script without the shell's variables.
  if (!PASSWORD) exec.test.abort('Set DEMO_MEMBER_PASSWORD in the environment: the load-test members sign in with it.');
}

// One iteration = one member's visit: 3 catalog searches, then a borrow, renew and return.
export default function (): void {
  if (!token && !signIn()) return; // no session: this VU's next iteration tries again
  for (let i = 0; i < SEARCHES_PER_VISIT; i += 1) searchCatalog();
  borrowRenewReturn();

  // Only for the closed model: arrival-rate scenarios pace themselves, so no sleep there.
  const think = Number(__ENV.THINK_TIME_S ?? 0);
  if (think > 0) sleep(think);
}
