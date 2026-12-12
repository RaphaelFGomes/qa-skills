// Calls the app's request handler in-process (no port is opened), with a fixed "today".
import { Readable } from 'node:stream';
import { fileURLToPath } from 'node:url';
import { createApp } from '../../src/app.js';
import { Sessions } from '../../src/auth.js';
import { createStore } from '../../src/store.js';

export const MEMBER_PASSWORD = 'unit-test-member';
export const LIBRARIAN_PASSWORD = 'unit-test-librarian';
export const LIBRARIAN_TOKEN = 'unit-test-librarian-token';

export function makeApp({ today = '2026-12-01', bugs = [] } = {}) {
  const store = createStore({
    booksFile: new URL('../../data/books.json', import.meta.url),
    memberPassword: MEMBER_PASSWORD,
    librarianPassword: LIBRARIAN_PASSWORD,
  });
  let current = today;
  const app = createApp({
    store,
    sessions: new Sessions(),
    staticDir: fileURLToPath(new URL('../../public/', import.meta.url)),
    staticTokens: { [LIBRARIAN_TOKEN]: 'librarian@library.test' },
    testMode: true,
    bugs: new Set(bugs),
    today: () => current,
  });

  async function call(method, path, { body, token, headers = {} } = {}) {
    const payload = body === undefined ? [] : [Buffer.from(typeof body === 'string' ? body : JSON.stringify(body))];
    const req = Readable.from(payload);
    req.method = method;
    req.url = path;
    req.headers = {
      ...(body === undefined ? {} : { 'content-type': 'application/json' }),
      ...(token ? { authorization: `Bearer ${token}` } : {}),
      ...headers,
    };
    const res = {
      statusCode: 200,
      headers: {},
      body: '',
      setHeader(name, value) { this.headers[name.toLowerCase()] = value; },
      end(chunk) { this.body = chunk === undefined ? '' : chunk.toString(); },
    };
    await app.handle(req, res);
    const isJson = String(res.headers['content-type'] ?? '').startsWith('application/json') && res.body !== '';
    return { status: res.statusCode, headers: res.headers, body: isJson ? JSON.parse(res.body) : res.body };
  }

  async function login(email = 'member-1@library.test', password = MEMBER_PASSWORD) {
    const res = await call('POST', '/api/auth/login', { body: { email, password } });
    if (res.status !== 200) throw new Error(`login failed for ${email}: ${res.status}`);
    return res.body.token;
  }

  return { store, call, login, setToday: (date) => { current = date; } };
}
