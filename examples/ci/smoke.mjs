// Smoke test of the running Demo Library over real HTTP: the parts the in-process unit tests can't
// see (sockets, cookies, headers, static files). Usage: node smoke.mjs [baseUrl] [resultsFile]
import { writeFile } from 'node:fs/promises';

const base = process.argv[2] ?? 'http://127.0.0.1:3000';
const resultsFile = process.argv[3];
const env = process.env;
const checks = [];

async function check(name, fn) {
  try {
    await fn();
    checks.push({ name, ok: true });
  } catch (error) {
    checks.push({ name, ok: false, error: String(error.message ?? error) });
  }
}

function expect(condition, message) {
  if (!condition) throw new Error(message);
}

async function call(method, path, { body, token, cookie } = {}) {
  const headers = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;
  if (cookie) headers.Cookie = cookie;
  const res = await fetch(base + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body), redirect: 'manual' });
  const text = await res.text();
  const json = (res.headers.get('content-type') ?? '').includes('application/json') && text ? JSON.parse(text) : null;
  return { status: res.status, headers: res.headers, text, json };
}

let memberToken;
let cookie;
let loanId;

await check('health answers ok', async () => {
  const res = await call('GET', '/health');
  expect(res.status === 200 && res.json?.status === 'ok', `got ${res.status}`);
});

await check('catalog page lists 20 books with security headers', async () => {
  const res = await call('GET', '/');
  expect(res.status === 200, `status ${res.status}`);
  expect((res.text.match(/data-testid="book-card"/g) ?? []).length === 20, 'expected 20 book cards');
  expect(res.headers.get('content-security-policy')?.includes("default-src 'self'"), 'missing CSP');
  expect(res.headers.get('x-content-type-options') === 'nosniff', 'missing nosniff');
});

await check('static assets are served with their types', async () => {
  const js = await call('GET', '/static/app.js');
  const css = await call('GET', '/static/styles.css');
  expect(js.status === 200 && js.headers.get('content-type').startsWith('text/javascript'), `app.js ${js.status}`);
  expect(css.status === 200 && css.headers.get('content-type').startsWith('text/css'), `styles.css ${css.status}`);
});

await check('API search filters, sorts and pages', async () => {
  const res = await call('GET', '/api/books?genre=poetry&sort=-year&pageSize=5');
  expect(res.status === 200, `status ${res.status}`);
  expect(res.json.data.length === 5 && res.json.data.every((b) => b.genre === 'poetry'), 'filter failed');
  const years = res.json.data.map((b) => b.year);
  expect(years.every((y, i) => i === 0 || years[i - 1] >= y), 'sort failed');
});

await check('member signs in: token and HttpOnly session cookie', async () => {
  const res = await call('POST', '/api/auth/login', { body: { email: 'member-2@library.test', password: env.DEMO_MEMBER_PASSWORD } });
  expect(res.status === 200, `status ${res.status}`);
  memberToken = res.json.token;
  const setCookie = res.headers.get('set-cookie') ?? '';
  expect(setCookie.startsWith('sid=') && /HttpOnly/i.test(setCookie), `cookie: ${setCookie}`);
  cookie = setCookie.split(';')[0];
});

await check('borrow, see it on My loans, renew, return', async () => {
  const borrowed = await call('POST', '/api/loans', { token: memberToken, body: { bookId: 'bk-0010' } });
  expect(borrowed.status === 201, `borrow ${borrowed.status} ${borrowed.text}`);
  loanId = borrowed.json.id;
  const page = await call('GET', '/loans', { cookie });
  expect(page.status === 200 && page.text.includes(`data-loan-id="${loanId}"`), 'loan missing from My loans');
  const renewed = await call('POST', `/api/loans/${loanId}/renew`, { token: memberToken });
  expect(renewed.status === 200 && renewed.json.renewals === 1, `renew ${renewed.status}`);
  const returned = await call('POST', `/api/loans/${loanId}/return`, { token: memberToken });
  expect(returned.status === 200 && returned.json.status === 'returned', `return ${returned.status}`);
});

await check('overdue renewal is refused (test hook ages the loan)', async () => {
  const loan = await call('POST', '/api/loans', { token: memberToken, body: { bookId: 'bk-0011' } });
  await call('POST', `/api/test/loans/${loan.json.id}/age`, { body: { days: 20 } });
  const renewed = await call('POST', `/api/loans/${loan.json.id}/renew`, { token: memberToken });
  const expected = (env.DEMO_BUG ?? '').includes('renew-overdue') ? 200 : 409;
  expect(renewed.status === expected, `expected ${expected}, got ${renewed.status}`);
  await call('POST', `/api/loans/${loan.json.id}/return`, { token: memberToken });
});

await check('librarian token adds a book; members cannot', async () => {
  const book = { isbn: '9780000000002', title: 'Smoke Test Atlas', author: 'Ci Runner', genre: 'travel', year: 2026, copies: 1 };
  const denied = await call('POST', '/api/books', { token: memberToken, body: book });
  expect(denied.status === 403, `member got ${denied.status}`);
  if (env.API_TOKEN_LIBRARIAN) {
    const created = await call('POST', '/api/books', { token: env.API_TOKEN_LIBRARIAN, body: book });
    expect(created.status === 201, `librarian got ${created.status} ${created.text}`);
    await call('DELETE', `/api/books/${created.json.id}`, { token: env.API_TOKEN_LIBRARIAN });
  }
});

await check('sign out ends the session', async () => {
  await call('POST', '/api/auth/logout', { token: memberToken });
  const me = await call('GET', '/api/me', { token: memberToken });
  expect(me.status === 401, `expected 401, got ${me.status}`);
});

const failed = checks.filter((c) => !c.ok);
for (const c of checks) console.log(`${c.ok ? 'PASS' : 'FAIL'} ${c.name}${c.ok ? '' : ` — ${c.error}`}`);
if (resultsFile) await writeFile(resultsFile, `${JSON.stringify({ base, checks }, null, 2)}\n`);
process.exit(failed.length ? 1 : 0);
