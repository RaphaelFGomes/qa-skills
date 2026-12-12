import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import { LIBRARIAN_TOKEN, makeApp } from './helpers.js';

describe('catalog API', () => {
  test('lists the first page of 20 books with the total', async () => {
    const { call } = makeApp();
    const res = await call('GET', '/api/books');
    assert.equal(res.status, 200);
    assert.equal(res.body.data.length, 20);
    assert.deepEqual(res.body.meta, { page: 1, pageSize: 20, total: 120 });
  });

  test('an invalid parameter is a 400 that names it', async () => {
    const { call } = makeApp();
    const res = await call('GET', '/api/books?sort=price');
    assert.equal(res.status, 400);
    assert.equal(res.body.error.code, 'INVALID_PARAMETER');
    assert.equal(res.body.error.details[0].field, 'sort');
  });
});

describe('borrowing and returning', () => {
  test('a member borrows a book: due in 14 days, one copy fewer on the shelf', async () => {
    const { call, login } = makeApp();
    const token = await login();
    const before = (await call('GET', '/api/books/bk-0004')).body.available;
    const res = await call('POST', '/api/loans', { token, body: { bookId: 'bk-0004' } });
    assert.equal(res.status, 201);
    assert.equal(res.headers.location, `/api/loans/${res.body.id}`);
    assert.equal(res.body.dueOn, '2026-12-15');
    assert.equal((await call('GET', '/api/books/bk-0004')).body.available, before - 1);
  });

  test('the fourth loan is refused with LOAN_LIMIT_REACHED', async () => {
    const { call, login } = makeApp();
    const token = await login();
    for (const bookId of ['bk-0001', 'bk-0002', 'bk-0003']) {
      assert.equal((await call('POST', '/api/loans', { token, body: { bookId } })).status, 201);
    }
    const res = await call('POST', '/api/loans', { token, body: { bookId: 'bk-0005' } });
    assert.equal(res.status, 409);
    assert.equal(res.body.error.code, 'LOAN_LIMIT_REACHED');
  });

  test('a loan renews once, from its due date', async () => {
    const { call, login } = makeApp();
    const token = await login();
    const loan = (await call('POST', '/api/loans', { token, body: { bookId: 'bk-0006' } })).body;
    const renewed = await call('POST', `/api/loans/${loan.id}/renew`, { token });
    assert.equal(renewed.body.dueOn, '2026-12-29');
    const again = await call('POST', `/api/loans/${loan.id}/renew`, { token });
    assert.equal(again.body.error.code, 'RENEWAL_LIMIT_REACHED');
  });

  test('an overdue loan cannot be renewed (and the planted bug lets it through)', async () => {
    for (const [bugs, expected] of [[[], 409], [['renew-overdue'], 200]]) {
      const { call, login } = makeApp({ bugs });
      const token = await login();
      const loan = (await call('POST', '/api/loans', { token, body: { bookId: 'bk-0007' } })).body;
      await call('POST', `/api/test/loans/${loan.id}/age`, { body: { days: 20 } });
      assert.equal((await call('POST', `/api/loans/${loan.id}/renew`, { token })).status, expected);
    }
  });

  test('a late return adds a fine; 5.00 or more blocks borrowing until paid', async () => {
    const { call, login } = makeApp();
    const token = await login();
    const loan = (await call('POST', '/api/loans', { token, body: { bookId: 'bk-0008' } })).body;
    await call('POST', `/api/test/loans/${loan.id}/age`, { body: { days: 24 } });
    const returned = await call('POST', `/api/loans/${loan.id}/return`, { token });
    assert.equal(returned.body.fine, 5);
    const blocked = await call('POST', '/api/loans', { token, body: { bookId: 'bk-0009' } });
    assert.equal(blocked.body.error.code, 'FINES_UNPAID');
    assert.equal((await call('POST', '/api/members/me/fines/pay', { token })).body.paid, 5);
    assert.equal((await call('POST', '/api/loans', { token, body: { bookId: 'bk-0009' } })).status, 201);
  });
});

describe('access and errors', () => {
  test('borrowing without signing in is a 401', async () => {
    const { call } = makeApp();
    const res = await call('POST', '/api/loans', { body: { bookId: 'bk-0001' } });
    assert.equal(res.status, 401);
    assert.equal(res.headers['www-authenticate'], 'Bearer');
  });

  test('wrong credentials are refused without saying which part was wrong', async () => {
    const { call } = makeApp();
    const res = await call('POST', '/api/auth/login', { body: { email: 'member-1@library.test', password: 'nope' } });
    assert.equal(res.status, 401);
    assert.equal(res.body.error.message, 'Email or password is incorrect.');
  });

  test('only librarians add books, and invalid fields are listed', async () => {
    const { call, login } = makeApp();
    const member = await login();
    assert.equal((await call('POST', '/api/books', { token: member, body: {} })).status, 403);
    const res = await call('POST', '/api/books', { token: LIBRARIAN_TOKEN, body: { title: 'New Book', copies: 0 } });
    assert.equal(res.status, 422);
    assert.deepEqual(res.body.error.details.map((d) => d.field), ['isbn', 'author', 'genre', 'year', 'copies']);
  });

  test('a body that is not JSON is a 415', async () => {
    const { call } = makeApp();
    const res = await call('POST', '/api/auth/login', { body: 'email=a', headers: { 'content-type': 'text/plain' } });
    assert.equal(res.status, 415);
  });

  test('unknown endpoints and methods', async () => {
    const { call } = makeApp();
    assert.equal((await call('GET', '/api/nothing')).status, 404);
    const res = await call('DELETE', '/api/books');
    assert.equal(res.status, 405);
    assert.equal(res.headers.allow, 'GET, POST');
  });
});

describe('pages', () => {
  test('the catalog page shows 20 books and the result count', async () => {
    const { call } = makeApp();
    const res = await call('GET', '/');
    assert.equal(res.status, 200);
    assert.equal(res.body.match(/data-testid="book-card"/g).length, 20);
    assert.match(res.body, /Showing 1–20 of 120 books/);
  });

  test('My loans asks visitors to sign in first', async () => {
    const { call } = makeApp();
    const res = await call('GET', '/loans');
    assert.equal(res.status, 303);
    assert.equal(res.headers.location, '/login?next=%2Floans');
  });
});
