// HTTP routing for the pages and the JSON API. `handle(req, res)` only uses req.method, req.url,
// req.headers, the request body stream and res.statusCode / setHeader / end, so it can be
// exercised in-process by the unit tests without opening a port.
import { readFile } from 'node:fs/promises';
import { extname, join } from 'node:path';
import { hashPassword, requestToken, verifyPassword } from './auth.js';
import { filterBooks, paginate, parseCatalogQuery, parsePaging, sortBooks } from './catalog.js';
import { checkBorrow, checkRenew, FINES_BLOCK_AT, MAX_RENEWALS, overdueDays } from './loans.js';
import * as views from './views.js';

const MAX_BODY_BYTES = 64 * 1024;
const STATIC_TYPES = { '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8' };
const SECURITY_HEADERS = { 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'same-origin' };
const PAGE_CSP = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'";
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const DUMMY_PASSWORD = hashPassword('not-a-real-password');

export class HttpError extends Error {
  constructor(status, code, message, extra = {}, headers = {}) {
    super(message);
    Object.assign(this, { status, code, extra, headers });
  }
}

const invalid = (details, message = 'Some fields are invalid.') =>
  new HttpError(422, 'VALIDATION_FAILED', message, { details });

function validIsbn(value) {
  if (typeof value !== 'string' || !/^\d{13}$/.test(value)) return false;
  return [...value].reduce((sum, digit, i) => sum + Number(digit) * (i % 2 ? 3 : 1), 0) % 10 === 0;
}

function safeDecode(value) {
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
}

/** Only same-site paths are allowed as a post-login destination. */
function safeNext(next) {
  return typeof next === 'string' && next.startsWith('/') && !next.startsWith('//') ? next : '/loans';
}

export function createApp({
  store, sessions, staticDir, staticTokens = {}, testMode = false, bugs = new Set(),
  today = () => new Date().toISOString().slice(0, 10),
}) {
  const routes = [];
  const route = (method, path, handler) => {
    const keys = [];
    const pattern = new RegExp(`^${path.replace(/:(\w+)/g, (_, key) => { keys.push(key); return '([^/]+)'; })}$`);
    routes.push({ method, pattern, keys, handler });
  };

  // --- responses ------------------------------------------------------------------------------
  function send(res, status, body, headers = {}) {
    res.statusCode = status;
    for (const [name, value] of Object.entries({ ...SECURITY_HEADERS, ...headers })) res.setHeader(name, value);
    res.end(body);
  }
  const json = (res, status, data, headers = {}) => send(res, status, JSON.stringify(data),
    { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...headers });
  const html = (res, status, page) => send(res, status, page,
    { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': PAGE_CSP, 'Cache-Control': 'no-store' });
  const redirect = (res, location) => send(res, 303, '', { Location: location });

  async function readJson(req) {
    const chunks = [];
    let size = 0;
    for await (const chunk of req) {
      size += chunk.length;
      if (size > MAX_BODY_BYTES) throw new HttpError(413, 'PAYLOAD_TOO_LARGE', 'The request body is too large.');
      chunks.push(chunk);
    }
    if (size === 0) return {};
    if (!String(req.headers['content-type'] ?? '').toLowerCase().startsWith('application/json')) {
      throw new HttpError(415, 'UNSUPPORTED_MEDIA_TYPE', 'Send the request body as application/json.');
    }
    let value;
    try {
      value = JSON.parse(Buffer.concat(chunks).toString('utf8'));
    } catch {
      throw new HttpError(400, 'INVALID_JSON', 'The request body is not valid JSON.');
    }
    if (value === null || typeof value !== 'object' || Array.isArray(value)) {
      throw new HttpError(400, 'INVALID_JSON', 'The request body must be a JSON object.');
    }
    return value;
  }

  // --- who is calling -------------------------------------------------------------------------
  function currentUser(req) {
    const token = requestToken(req.headers);
    if (!token) return null;
    if (Object.hasOwn(staticTokens, token)) return store.memberByEmail(staticTokens[token]);
    const id = sessions.memberId(token);
    return id ? store.member(id) : null;
  }

  function requireUser(req, role) {
    const user = currentUser(req);
    if (!user) throw new HttpError(401, 'UNAUTHENTICATED', 'Sign in first.');
    if (role && user.role !== role) throw new HttpError(403, 'FORBIDDEN', "You don't have permission to do that.");
    return user;
  }

  // --- representations ------------------------------------------------------------------------
  const bookJson = (book) => ({
    id: book.id, isbn: book.isbn, title: book.title, author: book.author, genre: book.genre, year: book.year,
    pages: book.pages ?? null, copies: book.copies, available: store.available(book),
  });

  function loanJson(loan) {
    const book = store.book(loan.bookId);
    const active = loan.returnedOn === null;
    const days = active ? overdueDays(loan, today()) : 0;
    return {
      id: loan.id,
      book: { id: loan.bookId, title: book?.title ?? null, author: book?.author ?? null },
      memberId: loan.memberId, borrowedOn: loan.borrowedOn, dueOn: loan.dueOn,
      renewals: loan.renewals, renewalsLeft: Math.max(0, MAX_RENEWALS - loan.renewals),
      returnedOn: loan.returnedOn, fine: loan.fine, status: active ? 'active' : 'returned',
      overdue: days > 0, overdueDays: days,
    };
  }

  const memberJson = (m) => ({ id: m.id, name: m.name, email: m.email, role: m.role, fines: m.fines });
  const byDueDate = (a, b) => a.dueOn.localeCompare(b.dueOn) || a.id.localeCompare(b.id);

  function findBook(id) {
    const book = store.book(id);
    if (!book) throw new HttpError(404, 'BOOK_NOT_FOUND', 'There is no book with this id.');
    return book;
  }

  function visibleLoan(user, id) {
    const loan = store.loan(id);
    if (!loan || (user.role !== 'librarian' && loan.memberId !== user.id)) {
      throw new HttpError(404, 'LOAN_NOT_FOUND', 'There is no loan with this id.');
    }
    return loan;
  }

  function validateBook(body, { partial }) {
    const fields = ['isbn', 'title', 'author', 'genre', 'year', 'pages', 'copies'];
    const has = (field) => body[field] !== undefined;
    if (partial && !fields.some(has)) throw invalid([], 'Send at least one field to change.');
    const details = [];
    const check = (field, ok, message) => {
      if ((!partial || has(field)) && !ok) details.push({ field, message });
    };
    const text = (value, max) => typeof value === 'string' && value.trim().length >= 1 && value.trim().length <= max;
    const whole = (value, min, max) => Number.isInteger(value) && value >= min && value <= max;
    const year = new Date().getUTCFullYear();
    check('isbn', validIsbn(body.isbn), 'isbn must be a valid 13-digit ISBN.');
    check('title', text(body.title, 200), 'title is required (1 to 200 characters).');
    check('author', text(body.author, 120), 'author is required (1 to 120 characters).');
    check('genre', store.genres.includes(body.genre), `genre must be one of: ${store.genres.join(', ')}.`);
    check('year', whole(body.year, 1450, year), `year must be a whole number from 1450 to ${year}.`);
    if (has('pages') && body.pages !== null && !whole(body.pages, 1, 5000)) {
      details.push({ field: 'pages', message: 'pages must be a whole number from 1 to 5000, or null.' });
    }
    check('copies', whole(body.copies, 1, 20), 'copies must be a whole number from 1 to 20.');
    if (details.length) throw invalid(details);
    const data = {};
    for (const field of fields) if (has(field)) data[field] = typeof body[field] === 'string' ? body[field].trim() : body[field];
    if (!partial && !has('pages')) data.pages = null;
    return data;
  }

  // --- pages ----------------------------------------------------------------------------------
  route('GET', '/health', (req, res) => json(res, 200, { status: 'ok' }));

  route('GET', '/', (req, res, { url }) => {
    const parsed = parseCatalogQuery(url.searchParams, store.genres);
    const query = parsed.ok ? parsed.value : { q: '', genre: '', available: null, sort: 'title', page: 1, pageSize: 20 };
    const found = sortBooks(filterBooks(store.books(), query, store.available), query.sort);
    html(res, 200, views.catalogPage({
      user: currentUser(req), query, genres: store.genres, result: paginate(found, query.page, query.pageSize),
      availableOf: store.available, notice: parsed.ok ? '' : `${parsed.message} Showing all books instead.`,
    }));
  });

  route('GET', '/books/:id', (req, res, { params }) => {
    const user = currentUser(req);
    const book = store.book(params.id);
    if (!book) return html(res, 404, views.notFoundPage({ user }));
    return html(res, 200, views.bookPage({ user, book, available: store.available(book) }));
  });

  route('GET', '/login', (req, res, { url }) => {
    const next = safeNext(url.searchParams.get('next'));
    if (currentUser(req)) return redirect(res, next);
    return html(res, 200, views.loginPage({ next }));
  });

  route('GET', '/loans', (req, res) => {
    const user = currentUser(req);
    if (!user) return redirect(res, '/login?next=%2Floans');
    const loans = store.activeLoansOf(user.id).sort(byDueDate).map(loanJson);
    return html(res, 200, views.loansPage({ user, loans, today: today() }));
  });

  route('GET', '/static/:file', async (req, res, { params }) => {
    const type = STATIC_TYPES[extname(params.file)];
    if (!/^[\w.-]+$/.test(params.file) || !type) return html(res, 404, views.notFoundPage({ user: null }));
    try {
      const body = await readFile(join(staticDir, params.file));
      return send(res, 200, body, { 'Content-Type': type, 'Cache-Control': 'public, max-age=3600' });
    } catch {
      return html(res, 404, views.notFoundPage({ user: null }));
    }
  });

  // --- API: accounts --------------------------------------------------------------------------
  route('POST', '/api/auth/login', async (req, res) => {
    const body = await readJson(req);
    const details = ['email', 'password']
      .filter((field) => typeof body[field] !== 'string' || body[field] === '')
      .map((field) => ({ field, message: `${field} is required.` }));
    if (details.length) throw invalid(details);
    const member = store.memberByEmail(body.email);
    const ok = verifyPassword(body.password, member ?? DUMMY_PASSWORD) && member !== null;
    if (!ok) throw new HttpError(401, 'INVALID_CREDENTIALS', 'Email or password is incorrect.');
    const token = sessions.create(member.id);
    json(res, 200, { token, member: memberJson(member) },
      { 'Set-Cookie': `sid=${token}; Path=/; HttpOnly; SameSite=Lax` });
  });

  route('POST', '/api/auth/logout', (req, res) => {
    const token = requestToken(req.headers);
    if (token && !Object.hasOwn(staticTokens, token)) sessions.delete(token);
    send(res, 204, '', { 'Set-Cookie': 'sid=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0' });
  });

  route('GET', '/api/me', (req, res) => json(res, 200, memberJson(requireUser(req))));

  route('POST', '/api/members', async (req, res) => {
    requireUser(req, 'librarian');
    const body = await readJson(req);
    const details = [];
    if (typeof body.name !== 'string' || !body.name.trim() || body.name.trim().length > 80) {
      details.push({ field: 'name', message: 'name is required (1 to 80 characters).' });
    }
    if (typeof body.email !== 'string' || !EMAIL.test(body.email) || body.email.length > 120) {
      details.push({ field: 'email', message: 'email must be a valid email address.' });
    }
    if (typeof body.password !== 'string' || body.password.length < 8 || body.password.length > 100) {
      details.push({ field: 'password', message: 'password must be 8 to 100 characters.' });
    }
    if (details.length) throw invalid(details);
    if (store.memberByEmail(body.email)) throw new HttpError(409, 'DUPLICATE_EMAIL', 'A member with this email already exists.');
    const member = store.addMember({ name: body.name.trim(), email: body.email, password: body.password });
    json(res, 201, memberJson(member), { Location: `/api/members/${member.id}` });
  });

  route('GET', '/api/members/:id', (req, res, { params }) => {
    requireUser(req, 'librarian');
    const member = store.member(params.id);
    if (!member) throw new HttpError(404, 'MEMBER_NOT_FOUND', 'There is no member with this id.');
    json(res, 200, memberJson(member));
  });

  route('DELETE', '/api/members/:id', (req, res, { params }) => {
    requireUser(req, 'librarian');
    const member = store.member(params.id);
    if (!member) throw new HttpError(404, 'MEMBER_NOT_FOUND', 'There is no member with this id.');
    if (member.role !== 'member') throw new HttpError(403, 'FORBIDDEN', "Staff accounts can't be deleted.");
    if (store.activeLoansOf(member.id).length) {
      throw new HttpError(409, 'MEMBER_HAS_LOANS', 'This member still has books on loan.');
    }
    sessions.deleteFor(member.id);
    store.deleteMember(member.id);
    send(res, 204, '');
  });

  route('GET', '/api/members/me/fines', (req, res) => {
    const user = requireUser(req);
    json(res, 200, { outstanding: user.fines, blockedAt: FINES_BLOCK_AT, blocked: user.fines >= FINES_BLOCK_AT });
  });

  route('POST', '/api/members/me/fines/pay', (req, res) => {
    const user = requireUser(req, 'member');
    json(res, 200, { paid: store.payFines(user.id), outstanding: 0 });
  });

  // --- API: catalog ---------------------------------------------------------------------------
  route('GET', '/api/genres', (req, res) => json(res, 200, { data: store.genres }));

  route('GET', '/api/books', (req, res, { url }) => {
    const parsed = parseCatalogQuery(url.searchParams, store.genres);
    if (!parsed.ok) {
      throw new HttpError(400, 'INVALID_PARAMETER', parsed.message, { details: [{ field: parsed.field, message: parsed.message }] });
    }
    const { page, pageSize, sort, ...filters } = parsed.value;
    const { data, meta } = paginate(sortBooks(filterBooks(store.books(), filters, store.available), sort), page, pageSize);
    json(res, 200, { data: data.map(bookJson), meta });
  });

  route('POST', '/api/books', async (req, res) => {
    requireUser(req, 'librarian');
    const data = validateBook(await readJson(req), { partial: false });
    if (store.bookByIsbn(data.isbn)) throw new HttpError(409, 'DUPLICATE_ISBN', 'A book with this ISBN already exists.');
    const book = store.addBook(data);
    json(res, 201, bookJson(book), { Location: `/api/books/${book.id}` });
  });

  route('GET', '/api/books/:id', (req, res, { params }) => json(res, 200, bookJson(findBook(params.id))));

  route('PATCH', '/api/books/:id', async (req, res, { params }) => {
    requireUser(req, 'librarian');
    const book = findBook(params.id);
    const changes = validateBook(await readJson(req), { partial: true });
    if (changes.isbn && changes.isbn !== book.isbn && store.bookByIsbn(changes.isbn)) {
      throw new HttpError(409, 'DUPLICATE_ISBN', 'A book with this ISBN already exists.');
    }
    const onLoan = book.copies - store.available(book);
    if (changes.copies !== undefined && changes.copies < onLoan) {
      throw new HttpError(409, 'COPIES_ON_LOAN', `${onLoan} copies are on loan, so copies can't be lower than that.`);
    }
    json(res, 200, bookJson(store.updateBook(book.id, changes)));
  });

  route('DELETE', '/api/books/:id', (req, res, { params }) => {
    requireUser(req, 'librarian');
    const book = findBook(params.id);
    if (store.available(book) < book.copies) {
      throw new HttpError(409, 'BOOK_ON_LOAN', 'Copies of this book are on loan. Delete it once they are returned.');
    }
    store.deleteBook(book.id);
    send(res, 204, '');
  });

  // --- API: loans -----------------------------------------------------------------------------
  route('GET', '/api/loans', (req, res, { url }) => {
    const user = requireUser(req);
    const params = url.searchParams;
    const status = params.get('status') || 'active';
    if (!['active', 'returned', 'all'].includes(status)) {
      const message = 'status must be active, returned or all.';
      throw new HttpError(400, 'INVALID_PARAMETER', message, { details: [{ field: 'status', message }] });
    }
    const paging = parsePaging(params);
    if (!paging.ok) {
      throw new HttpError(400, 'INVALID_PARAMETER', paging.message, { details: [{ field: paging.field, message: paging.message }] });
    }
    const memberId = params.get('memberId');
    if (memberId && user.role !== 'librarian' && memberId !== user.id) {
      throw new HttpError(403, 'FORBIDDEN', "You can only list your own loans.");
    }
    let loans = user.role === 'librarian' ? store.allLoans() : store.loansOf(user.id);
    if (memberId) loans = loans.filter((loan) => loan.memberId === memberId);
    if (status !== 'all') loans = loans.filter((loan) => (loan.returnedOn === null) === (status === 'active'));
    const { data, meta } = paginate(loans.sort(byDueDate), paging.value.page, paging.value.pageSize);
    json(res, 200, { data: data.map(loanJson), meta });
  });

  route('POST', '/api/loans', async (req, res) => {
    const user = requireUser(req);
    const body = await readJson(req);
    if (typeof body.bookId !== 'string' || body.bookId === '') {
      throw invalid([{ field: 'bookId', message: 'bookId is required.' }]);
    }
    const book = findBook(body.bookId);
    const verdict = checkBorrow({
      member: user, book, activeLoans: store.activeLoansOf(user.id), available: store.available(book),
    });
    if (!verdict.ok) throw new HttpError(verdict.status, verdict.code, verdict.message);
    const loan = store.addLoan({ bookId: book.id, memberId: user.id, today: today() });
    json(res, 201, loanJson(loan), { Location: `/api/loans/${loan.id}` });
  });

  route('GET', '/api/loans/:id', (req, res, { params }) => json(res, 200, loanJson(visibleLoan(requireUser(req), params.id))));

  route('POST', '/api/loans/:id/renew', (req, res, { params }) => {
    const user = requireUser(req);
    const loan = visibleLoan(user, params.id);
    if (loan.memberId !== user.id) {
      throw new HttpError(403, 'FORBIDDEN', 'Only the member who borrowed the book can renew it.');
    }
    const verdict = checkRenew({ member: user, loan, today: today(), ignoreOverdue: bugs.has('renew-overdue') });
    if (!verdict.ok) throw new HttpError(verdict.status, verdict.code, verdict.message);
    json(res, 200, loanJson(store.renewLoan(loan)));
  });

  route('POST', '/api/loans/:id/return', (req, res, { params }) => {
    const loan = visibleLoan(requireUser(req), params.id);
    if (loan.returnedOn) throw new HttpError(409, 'LOAN_NOT_ACTIVE', 'This loan has already been returned.');
    json(res, 200, loanJson(store.returnLoan(loan, today())));
  });

  // --- test hooks (DEMO_TEST_MODE=1 only) -----------------------------------------------------
  if (testMode) {
    route('POST', '/api/test/reset', (req, res) => {
      store.reset();
      send(res, 204, '');
    });

    route('POST', '/api/test/loans/:id/age', async (req, res, { params }) => {
      const body = await readJson(req);
      if (!Number.isInteger(body.days) || body.days < 1 || body.days > 365) {
        throw invalid([{ field: 'days', message: 'days must be a whole number from 1 to 365.' }]);
      }
      const loan = store.loan(params.id);
      if (!loan) throw new HttpError(404, 'LOAN_NOT_FOUND', 'There is no loan with this id.');
      if (loan.returnedOn) throw new HttpError(409, 'LOAN_NOT_ACTIVE', 'This loan has already been returned.');
      json(res, 200, loanJson(store.ageLoan(loan, body.days)));
    });
  }

  // --- dispatch -------------------------------------------------------------------------------
  async function handle(req, res) {
    const url = new URL(req.url ?? '/', 'http://localhost');
    const api = url.pathname.startsWith('/api/');
    try {
      const candidates = routes.filter((r) => r.pattern.test(url.pathname));
      if (candidates.length === 0) {
        if (api) throw new HttpError(404, 'NOT_FOUND', 'There is no such API endpoint.');
        return html(res, 404, views.notFoundPage({ user: currentUser(req) }));
      }
      const method = req.method === 'HEAD' ? 'GET' : req.method;
      const match = candidates.find((r) => r.method === method);
      if (!match) {
        const allow = [...new Set(candidates.map((r) => r.method))].join(', ');
        throw new HttpError(405, 'METHOD_NOT_ALLOWED', `This path accepts ${allow}.`, {}, { Allow: allow });
      }
      const values = match.pattern.exec(url.pathname).slice(1);
      const params = Object.fromEntries(match.keys.map((key, i) => [key, safeDecode(values[i])]));
      return await match.handler(req, res, { url, params });
    } catch (err) {
      if (!(err instanceof HttpError)) {
        console.error(err);
        err = new HttpError(500, 'INTERNAL_ERROR', 'Something went wrong. Try again in a moment.');
      }
      const headers = { ...err.headers, ...(err.status === 401 ? { 'WWW-Authenticate': 'Bearer' } : {}) };
      if (api) return json(res, err.status, { error: { code: err.code, message: err.message, ...err.extra } }, headers);
      return send(res, err.status, views.errorPage(), { 'Content-Type': 'text/html; charset=utf-8', ...headers });
    }
  }

  return { handle };
}
