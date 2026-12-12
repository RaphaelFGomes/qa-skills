# Demo Library

A small library-loans web app: members search the catalog, borrow books, renew them once and return
them, with fines for late returns. It is the subject of the [qa skills examples](../README.md):
requirement [REQ-001](docs/requirements/REQ-001-borrow-renew-return.md) goes through every skill.

Plain Node.js, no runtime dependencies. All data lives in memory and resets when the app restarts.

## Run it

Node 22 or newer.

```bash
cp .env.example .env              # then change the two passwords
node --env-file=.env server.js    # http://127.0.0.1:3000
```

`PORT` and `HOST` change the address. The app refuses to start without `DEMO_MEMBER_PASSWORD` and
`DEMO_LIBRARIAN_PASSWORD`.

## Accounts

| Email | Role | Password |
|---|---|---|
| `member-1@library.test`, `member-2@library.test`, `member-3@library.test` | member | `DEMO_MEMBER_PASSWORD` |
| `librarian@library.test` | librarian | `DEMO_LIBRARIAN_PASSWORD` |

Librarians add, change and delete books and members through the API. They don't borrow books.

## API

Described in [openapi.json](openapi.json). In short:

| Area | Endpoints |
|---|---|
| Accounts | `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/me`, `POST /api/members`, `GET` / `DELETE /api/members/{id}` |
| Catalog | `GET /api/books` (`q`, `genre`, `available`, `sort`, `page`, `pageSize`), `GET /api/books/{id}`, `POST`, `PATCH`, `DELETE` (librarian), `GET /api/genres` |
| Loans | `GET` / `POST /api/loans`, `GET /api/loans/{id}`, `POST /api/loans/{id}/renew`, `POST /api/loans/{id}/return` |
| Fines | `GET /api/members/me/fines`, `POST /api/members/me/fines/pay` |

Sign in with `POST /api/auth/login`: the response has a token for `Authorization: Bearer <token>`
and sets the `sid` cookie the pages use. API clients that read a fixed token per role can set
`API_TOKEN_LIBRARIAN` and `API_TOKEN_MEMBER` (the latter acts as `member-1`).

Lists return `{ "data": [...], "meta": { "page", "pageSize", "total" } }`. Errors return
`{ "error": { "code", "message", "details"? } }`, for example `409 LOAN_LIMIT_REACHED`.

## Test mode

With `DEMO_TEST_MODE=1` the app adds two hooks and 50 more members (`load-member-001@library.test`
to `load-member-050@library.test`, password `DEMO_MEMBER_PASSWORD`) for load tests:

- `POST /api/test/reset` puts the data back to the seed.
- `POST /api/test/loans/{id}/age` with `{ "days": 20 }` moves a loan 20 days into the past, which
  makes it overdue without waiting.

`DEMO_TODAY=2026-12-01` fixes the date the app considers today.

`DEMO_BUG=renew-overdue` plants one bug on purpose (overdue loans can be renewed). It exists only to
give the `bug-report` example a real failing test; never set it otherwise.

## Tests

```bash
npm run test:unit       # Node's built-in test runner
npm run test:coverage   # writes coverage/lcov.info
```

The unit tests cover the loan rules, the catalog search, and the main API flows in-process, without
opening a port.

## Layout

```
server.js            starts the HTTP server
src/loans.js         the REQ-001 rules (pure functions)
src/catalog.js       catalog search: filters, sorting, paging
src/app.js           routes for the pages and the API
src/store.js         in-memory data, seeded from data/books.json (fictional books)
src/auth.js          password hashes, sessions, tokens
src/views.js         server-rendered pages
public/              the browser script and styles
test/unit/           unit tests
docs/requirements/   REQ-001
```
