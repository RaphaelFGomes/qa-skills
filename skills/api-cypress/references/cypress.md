# Cypress API tests — version notes, default architecture and idioms

Written for **Cypress 16.5** (latest stable release 16.5.1, 2026-12-08; Node 22, 24 or 26+). Read the
version notes first: the repo may be on an older release, and generated code must run on the
version it has installed.

When the repo already has API specs, mirror their layout and use this file for idioms only. Use the
default architecture **only when the repo has no Cypress API specs yet**, or when the user asks to
restructure. Every path, endpoint, field, query syntax, env key and role below is a placeholder:
replace it with the repo's real one, or flag it `<!-- REVIEW -->`.

## Version notes

Use the modern form when the installed version has it; otherwise use the right-hand column.

| Modern form | Since | Before that version |
|---|---|---|
| `cy.env(['apiTokens'])` for secrets (yields only the keys asked for, logs names not values) | 15.10 | `Cypress.env('apiTokens')` |
| `Cypress.expose('apiUrl')` for public values, set under `expose` in config or with `--expose` | 15.10 | `Cypress.env('apiUrl')` |
| `cy.request({ method: 'QUERY', … })` for the HTTP `QUERY` method | 15.20 | Not supported: leave those cases out and say so in the report |
| `cypress.config.mts` / `.cts` found automatically | 16.5 | Name the file with `--config-file` |

`cy.request<T>(…)` types the body in every version this skill supports, and `failOnStatusCode:
false` has always been the way to assert on an error response.

**Never generate** (removed in 16.0): `Cypress.env()` and `env` in per-test or per-suite config
(they throw), and `cy.exec()` / `execTimeout` (use `cy.task()`, whose code runs in Node).

**Avoid**:

- `cy.visit`, `cy.get` and other UI commands in API specs: they open a page and slow every run.
- `failOnStatusCode: true` (the default) on the one request command the tests use: an error
  status then fails the command before the assertion runs.
- `cy.wait(<ms>)` as a sleep (poll, see below).
- `cy.intercept` to stub the API under test: it mocks the thing the spec is meant to verify.
- Electron as the CI browser (deprecated in 16.0). An API spec still runs in a browser process.

**Plugin**: use `cypress-plugin-api` (`cy.api`) **only if the repo already has it**, in the same way
as `cy.request`. Never add it unasked.

**Not in generated specs**: `cy.prompt()` and every `experimental*` option.

## Layout

```
cypress.api.config.ts                       the API config, next to any UI config
cypress.env.json                            secrets for local runs (git-ignored)
cypress.env.example.json                    the same keys with empty values (committed)
cypress/
├── tsconfig.json
├── api/<area>/<NN>-<feature>.cy.ts         the spec
├── fixtures/api/<area>/<NN>-<feature>.json its data (same stem as the spec)
└── support/
    ├── api.ts                              imports every commands file
    └── api/
        ├── types.ts                        payload and response types (or the repo's generated ones)
        ├── request.ts                      cy.apiRequest: the one HTTP layer
        ├── commands/<domain>.ts            one command per endpoint of that domain
        ├── setup/<domain>.ts               seed and cleanup helpers that call the commands
        └── schema.ts                       contract check against the API description (optional)
```

- A spec and its fixture share the exact stem: `02-book-search.cy.ts` ↔ `02-book-search.json`.
- `NN-` orders specs inside a folder. Take the next free number.
- If the repo generates types from its OpenAPI description, import those instead of `types.ts`.
- A repo with UI specs keeps them out of this folder through their own `specPattern`.

## Greenfield setup

Install the versions this reference was checked against, pinned to exact versions (for a newer
release, read the version notes and pin that one the same way), or with the repo's package manager:
`npm install --save-dev --save-exact cypress@16.5.1 typescript@7.0.2 @types/node@26.6.12`.
Cypress 15+ needs TypeScript 5.0 or later; 7.x is supported since 15.19.

```ts
// cypress.api.config.ts
import { defineConfig } from 'cypress';

export default defineConfig({
  expose: {
    apiUrl: process.env.API_URL, // public values only; no trailing slash
  },
  screenshotOnRunFailure: false, // there is no page to capture
  e2e: {
    specPattern: 'cypress/api/**/*.cy.ts',
    supportFile: 'cypress/support/api.ts',
  },
});
```

```json
// cypress/tsconfig.json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM"],
    "module": "ESNext",
    "moduleResolution": "Bundler",
    "types": ["cypress", "node"],
    "resolveJsonModule": true,
    "esModuleInterop": true,
    "strict": true,
    "noEmit": true
  },
  "include": ["**/*.ts"]
}
```

- Run with `npx --no-install cypress run --config-file cypress.api.config.ts`. Add the scripts
  `"test:api": "cypress run --config-file cypress.api.config.ts"` and
  `"test:api:open": "cypress open --config-file cypress.api.config.ts"`.
- Secrets go in `cypress.env.json` locally and in `CYPRESS_*` variables in CI; read them with
  `cy.env()`. `CYPRESS_*` variables never fill `expose`: pass public values in CI with
  `--expose apiUrl=…` or read `process.env` in the config, as above.
- Add to `.gitignore`: `cypress.env.json`, `cypress/screenshots/`, `cypress/videos/`.
- The config loads by Node's rules: ESM when `package.json` has `"type": "module"`, CommonJS
  otherwise.
- Anything that needs Node (reading a YAML description, a database seed) is a `cy.task()` in
  `setupNodeEvents`. API specs themselves run in the browser: they cannot import `node:fs`.

```json
// cypress.env.example.json
{
  "apiTokens": { "librarian": "", "member": "" }
}
```

## The request layer

`cy.apiRequest` is the only place that calls `cy.request`. It adds the base URL, the headers and
the bearer token of the role, never fails on an error status, and logs one line without the
secret. `as` picks the role (default: `roles.default`); `as: null` sends no credentials, for the
auth tests.

```ts
// cypress/support/api/types.ts
export type Branch = { id: string; code: string; name: string };

export type Book = {
  id: string;
  isbn: string;
  title: string;
  genre: string;
  pages: number;
  publishedOn: string; // ISO date
  branch: { id: string; name: string };
};

export type Page<T> = { data: T[]; meta: { page: number; pageSize: number; total: number } };

/** Query values; a URLSearchParams when a key repeats or comes from a fixture as a string. */
export type Query = URLSearchParams | Record<string, string | number | boolean>;

export type ApiOptions = {
  /** The role to call as. `null` sends no credentials. Default: the default role. */
  as?: string | null;
};

export type ApiRequestOptions = ApiOptions & { params?: Query; body?: Cypress.RequestBody };
```

```ts
// cypress/support/api/request.ts
import type { ApiRequestOptions, Query } from './types';

const DEFAULT_ROLE = 'librarian'; // roles.default

function urlFor(path: string, params?: Query): string {
  const base = String(Cypress.expose('apiUrl')).replace(/\/+$/, '');
  const search =
    params instanceof URLSearchParams
      ? params
      : new URLSearchParams(Object.entries(params ?? {}).map(([k, v]) => [k, String(v)]));
  const query = search.toString();
  return `${base}/${path}${query ? `?${query}` : ''}`;
}

Cypress.Commands.add('apiRequest', (method: string, path: string, options: ApiRequestOptions = {}) => {
  const { as = DEFAULT_ROLE, params, body } = options;
  Cypress.log({ name: 'api', displayName: method, message: path });
  const send = (auth: Record<string, string>) =>
    cy.request({
      method,
      url: urlFor(path, params),
      body,
      headers: { Accept: 'application/json', ...auth },
      failOnStatusCode: false, // tests assert on 4xx and 5xx; setup checks for success itself
      log: false, // the request may carry a token; the line above is the log
    });
  if (as === null) return send({});
  return cy.env(['apiTokens']).then(({ apiTokens }) => {
    const token = apiTokens?.[as];
    if (!token) throw new Error(`Set apiTokens.${as} to call the API as '${as}'`);
    return send({ Authorization: `Bearer ${token}` });
  });
});

declare global {
  namespace Cypress {
    interface Chainable {
      /** The one HTTP layer. Domain commands call it; specs and setup never call cy.request. */
      apiRequest<T = any>(method: string, path: string, options?: ApiRequestOptions): Chainable<Response<T>>;
    }
  }
}

export {};
```

When the API uses a **session cookie** instead of a token, log in once per role with `cy.session`
(see `cy.session` in the Cypress docs), call the login endpoint with `cy.request`, and drop the
`Authorization` header: `cy.request` shares the browser's cookie jar.

## The API commands

All endpoint calls live in `support/api/commands/`: one file per domain, one command per endpoint.
Search them before adding one. Commands are named after the **HTTP verb + entity** (`getBooks`,
`postBook`, `deleteBook`), yield the response as it is, and never fail on an error status. Request
bodies are typed loosely on purpose: validation tests send invalid ones.

```ts
// cypress/support/api/commands/books.ts
import type { ApiOptions, Book, Page, Query } from '../types';

Cypress.Commands.add('getBooks', (params?: Query, options?: ApiOptions) =>
  cy.apiRequest<Page<Book>>('GET', 'books', { ...options, params }),
);

Cypress.Commands.add('getBook', (id: string, options?: ApiOptions) =>
  cy.apiRequest<Book>('GET', `books/${encodeURIComponent(id)}`, options),
);

Cypress.Commands.add('postBook', (body: object, options?: ApiOptions) =>
  cy.apiRequest<Book>('POST', 'books', { ...options, body }),
);

Cypress.Commands.add('patchBook', (id: string, body: object, options?: ApiOptions) =>
  cy.apiRequest<Book>('PATCH', `books/${encodeURIComponent(id)}`, { ...options, body }),
);

Cypress.Commands.add('deleteBook', (id: string, options?: ApiOptions) =>
  cy.apiRequest('DELETE', `books/${encodeURIComponent(id)}`, options),
);

declare global {
  namespace Cypress {
    interface Chainable {
      getBooks(params?: Query, options?: ApiOptions): Chainable<Response<Page<Book>>>;
      getBook(id: string, options?: ApiOptions): Chainable<Response<Book>>;
      postBook(body: object, options?: ApiOptions): Chainable<Response<Book>>;
      patchBook(id: string, body: object, options?: ApiOptions): Chainable<Response<Book>>;
      deleteBook(id: string, options?: ApiOptions): Chainable<Response<unknown>>;
    }
  }
}

export {};
```

```ts
// cypress/support/api/commands/branches.ts: same shape as books.ts, one command per endpoint
import type { ApiOptions, Branch, Page, Query } from '../types';

Cypress.Commands.add('getBranches', (params?: Query, options?: ApiOptions) =>
  cy.apiRequest<Page<Branch>>('GET', 'branches', { ...options, params }),
);
Cypress.Commands.add('postBranch', (body: object, options?: ApiOptions) =>
  cy.apiRequest<Branch>('POST', 'branches', { ...options, body }),
);
Cypress.Commands.add('deleteBranch', (id: string, options?: ApiOptions) =>
  cy.apiRequest('DELETE', `branches/${encodeURIComponent(id)}`, options),
);

declare global {
  namespace Cypress {
    interface Chainable {
      getBranches(params?: Query, options?: ApiOptions): Chainable<Response<Page<Branch>>>;
      postBranch(body: object, options?: ApiOptions): Chainable<Response<Branch>>;
      deleteBranch(id: string, options?: ApiOptions): Chainable<Response<unknown>>;
    }
  }
}

export {};
```

```ts
// cypress/support/api.ts
import './api/request';
import './api/commands/books';
import './api/commands/branches';
```

A new commands file is imported from `support/api.ts` in the same change.

## Setup helpers

Plain functions that call the commands. One cleanup helper serves the `before` and `after` hooks:
it finds leftovers by the spec-unique code, deletes the children first, and tolerates a missing
record. Seeding fails loudly.

```ts
// cypress/support/api/setup/catalog.ts
type CatalogSeed = { branch: object; books: object[] };

/** Deletes the branch with this code and every book in it. Safe when nothing exists. */
export function cleanupCatalog(branchCode: string) {
  cy.getBranches({ code: branchCode }).then((branches) => {
    expect(branches.status, 'find leftover branches').to.eq(200);
    for (const branch of branches.body.data) {
      cy.getBooks({ branchId: branch.id, pageSize: 100 }).then((books) => {
        expect(books.status, 'list leftover books').to.eq(200);
        for (const book of books.body.data) {
          cy.deleteBook(book.id).its('status').should('be.oneOf', [200, 204, 404]);
        }
        cy.deleteBranch(branch.id).its('status').should('be.oneOf', [200, 204, 404]);
      });
    }
  });
}

/** Creates the branch, then its books, and yields the branch id. */
export function seedCatalog(seed: CatalogSeed): Cypress.Chainable<string> {
  return cy.postBranch(seed.branch).then((created) => {
    expect(created.status, 'seed branch').to.be.oneOf([200, 201]);
    const branchId = created.body.id;
    for (const book of seed.books) {
      // the only value setup fills in: the id the server just generated
      cy.postBook({ ...book, branchId }).its('status').should('be.oneOf', [200, 201]);
    }
    return cy.wrap(branchId, { log: false });
  });
}
```

## Fixture shape

`seed` holds the complete payloads; `scenarios.itN` holds what varies for test `N`, and an array
makes test `N` data-driven (one `it` per row, with a `case` label for the title). The search seed
spreads its values so that title, pages and date each sort the three books in a different order.

```json
{
  "data": {
    "seed": {
      "branch": { "code": "API_CAT02_BRANCH", "name": "API Catalog 02 Branch" },
      "books": [
        { "isbn": "9990000000021", "title": "API_CAT02 Atlas", "genre": "history", "pages": 350, "publishedOn": "2021-03-10" },
        { "isbn": "9990000000022", "title": "API_CAT02 Brief", "genre": "reference", "pages": 610, "publishedOn": "1987-05-01" },
        { "isbn": "9990000000023", "title": "API_CAT02 Cold", "genre": "fiction", "pages": 120, "publishedOn": "2004-09-15" }
      ]
    },
    "scenarios": {
      "it1": { "genre": "history", "expectedTitles": ["API_CAT02 Atlas"] },
      "it2": [
        { "case": "pages equal to 350", "query": "pages[eq]=350", "expectedTitles": ["API_CAT02 Atlas"], "expectedPages": [350] },
        { "case": "pages greater than 350", "query": "pages[gt]=350", "expectedTitles": ["API_CAT02 Brief"], "expectedPages": [610] },
        { "case": "pages of at least 350", "query": "pages[gte]=350", "expectedTitles": ["API_CAT02 Atlas", "API_CAT02 Brief"], "expectedPages": [350, 610] },
        { "case": "pages less than 350", "query": "pages[lt]=350", "expectedTitles": ["API_CAT02 Cold"], "expectedPages": [120] },
        { "case": "pages of at most 350", "query": "pages[lte]=350", "expectedTitles": ["API_CAT02 Atlas", "API_CAT02 Cold"], "expectedPages": [350, 120] },
        { "case": "pages greater than the highest value", "query": "pages[gt]=610", "expectedTitles": [], "expectedPages": [] },
        { "case": "pages less than the lowest value", "query": "pages[lt]=120", "expectedTitles": [], "expectedPages": [] }
      ],
      "it3": { "from": "2000-01-01", "to": "2010-12-31", "expectedTitles": ["API_CAT02 Cold"] },
      "it4": [
        { "case": "title, ascending", "sort": "title", "expectedTitles": ["API_CAT02 Atlas", "API_CAT02 Brief", "API_CAT02 Cold"] },
        { "case": "title, descending", "sort": "-title", "expectedTitles": ["API_CAT02 Cold", "API_CAT02 Brief", "API_CAT02 Atlas"] },
        { "case": "pages, ascending", "sort": "pages", "expectedTitles": ["API_CAT02 Cold", "API_CAT02 Atlas", "API_CAT02 Brief"] },
        { "case": "pages, descending", "sort": "-pages", "expectedTitles": ["API_CAT02 Brief", "API_CAT02 Atlas", "API_CAT02 Cold"] },
        { "case": "publication date, ascending", "sort": "publishedOn", "expectedTitles": ["API_CAT02 Brief", "API_CAT02 Cold", "API_CAT02 Atlas"] },
        { "case": "publication date, descending", "sort": "-publishedOn", "expectedTitles": ["API_CAT02 Atlas", "API_CAT02 Cold", "API_CAT02 Brief"] }
      ],
      "it5": { "pageSize": 2, "total": 3, "expectedPages": [["API_CAT02 Atlas", "API_CAT02 Brief"], ["API_CAT02 Cold"]] },
      "it6": [
        { "case": "a page size of zero", "pageSize": 0, "expectedError": { "field": "pageSize", "message": "pageSize must be between 1 and 100" } },
        { "case": "a page size above the maximum", "pageSize": 101, "expectedError": { "field": "pageSize", "message": "pageSize must be between 1 and 100" } }
      ]
    }
  }
}
```

The CRUD spec's fixture (`01-books.json`) has the same shape: `seed.branch` with `"books": []`, and
`scenarios` with a `book` payload per test, `changes` for the update, an `it4` array of invalid
bodies (`case`, `body`, `expectedError`), and an `it5` block with the `book` and the `callers`
(`case`, `as`: a role or `null`, `expectedStatus`).

## Canonical specs

CRUD, contract, validation and auth:

```ts
// cypress/api/catalog/01-books.cy.ts
import fixture from '../../fixtures/api/catalog/01-books.json';
import { cleanupCatalog, seedCatalog } from '../../support/api/setup/catalog';

const { data } = fixture;

describe('Catalog - Books API', () => {
  let branchId: string;

  before(() => {
    cleanupCatalog(data.seed.branch.code); // leftovers from an aborted run
    seedCatalog(data.seed).then((id) => {
      branchId = id;
    });
  });

  after(() => {
    cleanupCatalog(data.seed.branch.code); // the branch and every book created in it
  });

  it('1 - creates a book and returns it with its location', () => {
    const { book } = data.scenarios.it1;
    cy.postBook({ ...book, branchId }).then((res) => {
      expect(res.status).to.eq(201);
      expect(res.headers['content-type']).to.include('application/json');
      const created = res.body;
      expect(res.headers['location']).to.include(`books/${created.id}`);
      expect(created).to.deep.include(book);
      expect(created.branch.name).to.eq(data.seed.branch.name);

      cy.getBook(created.id).then((readBack) => {
        expect(readBack.status).to.eq(200);
        expect(readBack.body).to.deep.eq(created);
      });
    });
  });

  it('2 - updates the title and keeps the other fields', () => {
    const { book, changes } = data.scenarios.it2;
    cy.postBook({ ...book, branchId }).then((created) => {
      expect(created.status, 'create the book').to.eq(201);
      cy.patchBook(created.body.id, changes).then((res) => {
        expect(res.status).to.eq(200);
        expect(res.body).to.deep.include({ ...book, ...changes });
      });
      cy.getBook(created.body.id).its('body').should('deep.include', { ...book, ...changes });
    });
  });

  it('3 - deletes a book, which then reads as not found', () => {
    cy.postBook({ ...data.scenarios.it3.book, branchId }).then((created) => {
      expect(created.status, 'create the book').to.eq(201);
      cy.deleteBook(created.body.id).its('status').should('eq', 204);
      cy.getBook(created.body.id).its('status').should('eq', 404);
    });
  });

  data.scenarios.it4.forEach((row) => {
    it(`4 - rejects ${row.case} and saves nothing`, () => {
      cy.postBook({ ...row.body, branchId }).then((res) => {
        expect(res.status).to.eq(400);
        expect(res.body).to.have.property('errors').that.deep.includes(row.expectedError);
      });
      cy.getBooks({ branchId, isbn: row.body.isbn })
        .its('body.data')
        .should('deep.eq', []);
    });
  });

  data.scenarios.it5.callers.forEach((caller) => {
    it(`5 - refuses to create a book ${caller.case}`, () => {
      const { book } = data.scenarios.it5;
      cy.postBook({ ...book, branchId }, { as: caller.as }).its('status').should('eq', caller.expectedStatus);
      cy.getBooks({ branchId, isbn: book.isbn }).its('body.data').should('deep.eq', []);
    });
  });
});
```

Filters, sorting and pagination over one shared, read-only seed:

```ts
// cypress/api/catalog/02-book-search.cy.ts
import fixture from '../../fixtures/api/catalog/02-book-search.json';
import { cleanupCatalog, seedCatalog } from '../../support/api/setup/catalog';

const { data } = fixture;

describe('Catalog - Book search API', () => {
  let branchId: string; // every query is scoped to the seeded branch

  before(() => {
    cleanupCatalog(data.seed.branch.code);
    seedCatalog(data.seed).then((id) => {
      branchId = id;
    });
  });

  after(() => {
    cleanupCatalog(data.seed.branch.code);
  });

  it('1 - filters by genre and returns only books of that genre', () => {
    const { genre, expectedTitles } = data.scenarios.it1;
    cy.getBooks({ branchId, genre, sort: 'title' }).then((res) => {
      expect(res.status).to.eq(200);
      expect(res.body.data.map((b) => b.title)).to.deep.eq(expectedTitles);
      for (const book of res.body.data) {
        expect(book.genre).to.eq(genre); // the field the filter targets
        expect(book.branch.name).to.eq(data.seed.branch.name); // by name, not by id
      }
    });
  });

  data.scenarios.it2.forEach((row) => {
    it(`2 - filters by ${row.case}`, () => {
      const params = new URLSearchParams(row.query);
      params.set('branchId', branchId);
      params.set('sort', 'title');
      cy.getBooks(params).then((res) => {
        expect(res.status).to.eq(200);
        expect(res.body.data.map((b) => b.title)).to.deep.eq(row.expectedTitles);
        expect(res.body.data.map((b) => b.pages)).to.deep.eq(row.expectedPages);
      });
    });
  });

  it('3 - filters by a publication date range', () => {
    const { from, to, expectedTitles } = data.scenarios.it3;
    cy.getBooks({ branchId, 'publishedOn[gte]': from, 'publishedOn[lte]': to, sort: 'title' }).then((res) => {
      expect(res.status).to.eq(200);
      expect(res.body.data.map((b) => b.title)).to.deep.eq(expectedTitles);
      for (const book of res.body.data) {
        expect(Date.parse(book.publishedOn)).to.be.within(Date.parse(from), Date.parse(to));
      }
    });
  });

  data.scenarios.it4.forEach((row) => {
    it(`4 - sorts by ${row.case}`, () => {
      cy.getBooks({ branchId, sort: row.sort }).then((res) => {
        expect(res.status).to.eq(200);
        expect(res.body.data.map((b) => b.title)).to.deep.eq(row.expectedTitles);
      });
    });
  });

  it('5 - pages through every book exactly once', () => {
    const { pageSize, total, expectedPages } = data.scenarios.it5;
    expectedPages.forEach((expectedTitles, i) => {
      cy.getBooks({ branchId, sort: 'title', page: i + 1, pageSize }).then((res) => {
        expect(res.status).to.eq(200);
        expect(res.body.data.map((b) => b.title)).to.deep.eq(expectedTitles);
        expect(res.body.meta).to.deep.include({ page: i + 1, pageSize, total });
      });
    });
    cy.getBooks({ branchId, sort: 'title', page: expectedPages.length + 1, pageSize }).then((res) => {
      expect(res.status).to.eq(200);
      expect(res.body.data).to.deep.eq([]);
    });
  });

  data.scenarios.it6.forEach((row) => {
    it(`6 - rejects ${row.case}`, () => {
      cy.getBooks({ branchId, pageSize: row.pageSize }).then((res) => {
        expect(res.status).to.eq(400);
        expect(res.body).to.have.property('errors').that.deep.includes(row.expectedError);
      });
    });
  });
});
```

- **Import the fixture** (needs `resolveJsonModule`) rather than loading it with `cy.fixture()` in
  a hook: the data must exist when the file is read, so data-driven tests can declare one `it` per
  row.
- Titles: `<N> - <behaviour>`, numbered from 1, matching `scenarios.itN`.
- The values read from a response (`res.status`, `res.body`) are plain data, so assert on them with
  `expect` inside `.then()`. For a single value, `.its('status').should('eq', 204)` reads better.
- A test that needs a record of its own creates it through the commands, as tests 2 and 3 do; the
  spec's cleanup removes it with the branch.
- The tests of a spec share one seed and one `before` hook, and each one is independent of the
  others: the default test isolation clears the page, not the server data. Do not chain tests
  through variables set inside an `it`.
- Never keep the `apiTokens` value outside the `cy.env()` chain, and never `.its()` or `.invoke()`
  the `cy.env()` result (it prints the value).

## Contract checks

Use the validator the repo already has. With `ajv` and an OpenAPI 3.1 description (its schemas are
a superset of JSON Schema 2020-12), check a body against a component schema. The spec bundle runs
in the browser, so import the description as JSON instead of reading it with `fs`:

```ts
// cypress/support/api/schema.ts
import Ajv2020 from 'ajv/dist/2020';
import description from '../../../docs/openapi.json'; // api.openapi

// strict mode rejects the non-schema keys of an OpenAPI document (openapi, info, paths)
const ajv = new Ajv2020({ allErrors: true, strict: false });
ajv.addSchema(description, 'api');

/** Asserts that `body` matches `components.schemas[name]` of the API description. */
export function expectSchema(body: unknown, name: string) {
  const validate = ajv.getSchema(`api#/components/schemas/${name}`);
  if (!validate) throw new Error(`The API description has no schema '${name}'`);
  const valid = validate(body);
  expect(valid, ajv.errorsText(validate.errors)).to.eq(true);
}
```

- Call it next to the value assertions: `expectSchema(created, 'Book')`. It does not replace them.
- Without `ajv-formats`, `format` keywords (`date`, `email`…) are not checked; if the repo has it,
  call `addFormats(ajv)`.
- A YAML description cannot be imported: parse it in a `cy.task` with the YAML library the repo
  already has, or use the JSON copy. For an OpenAPI 3.0 description, use the validator setup the
  repo already has, or flag the contract check `<!-- REVIEW -->`.
- Another validator the repo has (`zod`, `joi`…): use it the same way, from a small helper.
- No validator in the repo: assert the required fields and their types with `to.have.property`
  and `to.be.a('string')`, and propose one in the preview.

## Asynchronous results

When the API finishes work in the background, poll through the commands until the state appears.
A bounded wait between attempts is polling, not a sleep:

```ts
// cypress/support/api/poll.ts
type Options = { timeout?: number; interval?: number; message: string };

/** Repeats `request` until `isDone` is true; fails with `message` after `timeout` ms. */
export function pollApi<T>(
  request: () => Cypress.Chainable<Cypress.Response<T>>,
  isDone: (res: Cypress.Response<T>) => boolean,
  { timeout = 15_000, interval = 500, message }: Options,
  startedAt = Date.now(),
): Cypress.Chainable<Cypress.Response<T>> {
  return request().then((res) => {
    if (isDone(res)) return cy.wrap(res, { log: false });
    if (Date.now() - startedAt > timeout) {
      throw new Error(`Timed out after ${timeout} ms waiting for ${message}`);
    }
    return cy
      .wait(interval, { log: false })
      .then(() => pollApi(request, isDone, { timeout, interval, message }, startedAt));
  });
}
```

```ts
pollApi(() => cy.getBook(id), (res) => res.body.genre === 'reference', {
  message: 'the book to be reclassified as reference',
});
```

## Verify

- Type-check: the repo's command, or `npx --no-install tsc --noEmit -p cypress/tsconfig.json`.
- Run one spec: `npx --no-install cypress run --config-file cypress.api.config.ts --spec <path>`, with the repo's
  `--expose` values and `CYPRESS_*` secrets from the environment (see `package.json` scripts and
  the CI config).
- On failure, read the assertion message and the `api` lines in the command log: each shows the
  method and path of the call that failed.
