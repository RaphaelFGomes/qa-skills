# Playwright API tests — version notes, default architecture and idioms

Written for **Playwright 1.66** (1.66.0, 2026-12-10; tested on Node 22, 24 and 26). Read the version
notes first: the repo may be on an older release, and generated code must run on the version it has
installed.

When the repo already has API tests, mirror their layout and use this file for idioms only. Use the
default architecture **only when the repo has no Playwright API tests yet**, or when the user asks
to restructure. Every path, endpoint, field, query syntax, env variable and role below is a
placeholder: replace it with the repo's real one, or flag it `<!-- REVIEW -->`.

## Version notes

Use the modern form when the installed version has it; otherwise use the right-hand column.

| Modern form | Since | Before that version |
|---|---|---|
| `request.get<Book>(…)`: the type argument types `await res.json()` | 1.63 | `(await res.json()) as Book` |
| `webServer` on the `api` project, when the API runs from this repo: it starts only when that project runs | 1.66 | Top-level `webServer`, which starts for every run |
| `addCookies()`, `cookies()`, `clearCookies()` on an `APIRequestContext` | 1.64 | Cookies only through `storageState` |
| `default: false` on a project: it runs only when picked with `--project` | 1.64 | Every project runs unless filtered |
| `{ lock: 'name' }` on tests that change the same shared record | 1.63 | `test.describe.configure({ mode: 'serial' })` within one file |
| `maxRedirects` on `request.newContext()`; `0` lets a test assert the redirect itself | 1.52 | `maxRedirects` per request (1.26) |
| `workers` on a project, to cap the parallelism of the API project alone | 1.52 | Only the global `workers` |
| `failOnFlakyTests` in config | 1.52 | Leave it out |
| `failOnStatusCode` on `request.newContext()`, for a context that only seeds | 1.51 | `failOnStatusCode` per request, or `expect(res).toBeOK()` |
| `maxRetries` per request (retries `ECONNRESET` only, never an error status) | 1.46 | Leave it out |

**Behaviour changes to remember**:

- **1.66**: a cookie added with a `url` gets the default path without its final slash:
  `https://api.example.com/v2/login` gives `/v2`, not `/v2/`. Set `path` (and `domain`) when a
  test depends on the cookie's scope.
- **1.65**: a string or `URLSearchParams` `params` is *appended* to the query the URL already has;
  before 1.65 it replaced that query. An object `params` is appended in every version. Put the
  whole query in `params` and none of it in the URL, and the code behaves the same everywhere.
- **1.65**: cookie matching follows RFC 6265. `request.cookies(url)` no longer returns host-only
  cookies for subdomains, or `Path=/api` cookies for `/apiv2`.
- A string `data` sent with a JSON content type is JSON-encoded when it does not parse, so the
  server never sees the malformed text. To send a malformed or byte-exact body, pass a `Buffer`
  (`data: Buffer.from(raw, 'utf8')`) and set `Content-Type` yourself.

**Avoid**: a browser in API tests (`page`, `context.request`, `page.request`), since the `request`
fixture needs none; `failOnStatusCode: true` on the context the tests use (an error status then
throws before the assertion runs); `test.describe.configure({ mode: 'serial' })` around read-only
tests (one failure skips the rest); `waitForTimeout` or `setTimeout` sleeps (use `expect.poll`).

**Not in generated tests**: undocumented or `_`-prefixed options. API tests need nothing
experimental.

## Layout

```
playwright.config.ts                   an `api` project, next to any UI projects
tests/api/
├── <area>/<NN>-<feature>.spec.ts      the spec
├── data/<area>/<NN>-<feature>.json    its data (same stem as the spec)
└── support/
    ├── fixtures.ts                    exports `test` and `expect` with the `api` and `apiAs` fixtures
    ├── api/
    │   ├── client.ts                  ApiClient: the one HTTP layer, one property per domain
    │   ├── <domain>.ts                one method per endpoint of that domain
    │   └── types.ts                   payload and response types (or the repo's generated ones)
    ├── setup/<domain>.ts              seed and cleanup helpers that take the ApiClient
    └── schema.ts                      contract check against the API description (optional)
```

- A spec and its data file share the exact stem: `02-book-search.spec.ts` ↔ `02-book-search.json`.
- `NN-` orders specs inside a folder. Take the next free number.
- If the repo generates types from its OpenAPI description, import those instead of writing
  `types.ts`.

## Greenfield setup

Install the versions this reference was checked against, pinned to exact versions (for a newer
release, read the version notes and pin that one the same way), or with the repo's package manager:
`npm install --save-dev --save-exact @playwright/test@1.66.0 @types/node@26.6.12 typescript@7.0.2`.
TypeScript is only for the type-check step. API tests launch no browser, so they skip the browser
download (`playwright install`).

```ts
// playwright.config.ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  forbidOnly: !!process.env.CI,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    trace: 'retain-on-failure', // the trace lists every API call with its request and response
  },
  projects: [
    {
      name: 'api',
      testDir: 'tests/api',
      fullyParallel: false, // files run in parallel; the tests of one file share a worker and a seed
      use: {
        baseURL: process.env.API_URL, // ends with '/' when the API has a base path
      },
    },
  ],
});
```

- In a repo with UI projects, add only the `api` project, and check that the UI projects'
  `testDir` or `testIgnore` keep them out of `tests/api`.
- Paths resolve like `new URL(path, baseURL)`. With `baseURL: 'https://api.example.com/v2/'`,
  `books` goes to `/v2/books` but `/books` goes to `/books`. Keep the trailing slash on the base
  URL and no leading slash on paths.
- `tsconfig.json`: `"target": "ESNext"`, `"module": "ESNext"`, `"moduleResolution": "bundler"`,
  `"types": ["node"]`, `"strict": true`, `"resolveJsonModule": true`, `"skipLibCheck": true`,
  `"noEmit": true`, including `tests/api` and `playwright.config.ts`.
- Add to `.gitignore`: `playwright/.auth/`, `test-results/`, `playwright-report/`.
- Add a script: `"test:api": "playwright test --project=api"`.
- Tokens and passwords come from environment variables (a git-ignored `.env` loaded by the repo's
  mechanism, or CI secrets). Never commit them.

## Authentication and the client fixtures

Default: a bearer token per role, read from `API_TOKEN_<ROLE>`. `api` calls as the default role;
`apiAs(role)` calls as any other role, and `apiAs(null)` sends no credentials, for the auth tests.

```ts
// tests/api/support/fixtures.ts
import { test as base, expect, type APIRequestContext } from '@playwright/test';
import { ApiClient } from './api/client';

const DEFAULT_ROLE = 'librarian'; // roles.default

/** Reads the token for a role from API_TOKEN_<ROLE>. Never from a committed file. */
function tokenFor(role: string): string {
  const name = `API_TOKEN_${role.toUpperCase()}`;
  const token = process.env[name];
  if (!token) throw new Error(`Set ${name} to call the API as '${role}'`);
  return token;
}

type ApiFixtures = {
  /** The client for the default role. */
  api: ApiClient;
  /** A client for another role, or for no credentials at all (null). */
  apiAs: (role: string | null) => Promise<ApiClient>;
};

export const test = base.extend<ApiFixtures>({
  apiAs: async ({ playwright, baseURL }, use) => {
    const contexts: APIRequestContext[] = [];
    await use(async (role) => {
      const request = await playwright.request.newContext({
        baseURL,
        extraHTTPHeaders: {
          Accept: 'application/json',
          ...(role ? { Authorization: `Bearer ${tokenFor(role)}` } : {}),
        },
      });
      contexts.push(request);
      return new ApiClient(request);
    });
    for (const request of contexts) await request.dispose();
  },
  api: async ({ apiAs }, use) => {
    await use(await apiAs(DEFAULT_ROLE));
  },
});

export { expect };
```

When the API uses a **session cookie** instead, log in once per role in a setup project and save
the state. `apiAs` then passes `storageState` (the role's saved file, or `undefined` for no
credentials) instead of the `Authorization` header. Add `{ name: 'api-setup', testDir: 'tests/api',
testMatch: /auth\.setup\.ts/ }` to `projects` and `dependencies: ['api-setup']` to the `api`
project.

In `auth.setup.ts`, one `setup('log in as <role>')` per role (from `roles.all`) posts the credentials
from environment variables with the `request` fixture, asserts `toBeOK()`, and calls
`request.storageState({ path: 'playwright/.auth/api-<role>.json' })`.

## The API client

All HTTP calls live in `support/api/`: one class per domain, composed into `ApiClient`. Search it
before adding a method. Methods are named after the **HTTP verb + entity** (`getBooks`, `postBook`,
`deleteBook`), return the `APIResponse` as it is, and never throw on an error status. Request bodies
are typed loosely on purpose: validation tests send invalid ones.

```ts
// tests/api/support/api/types.ts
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

/** Query values; a URLSearchParams when a key repeats or comes from a data file as a string. */
export type Query = URLSearchParams | Record<string, string | number | boolean>;
```

```ts
// tests/api/support/api/books.ts
import type { APIRequestContext } from '@playwright/test';
import type { Book, Page, Query } from './types';

export class BooksApi {
  constructor(private readonly request: APIRequestContext) {}

  getBooks(params?: Query) {
    return this.request.get<Page<Book>>('books', { params });
  }

  getBook(id: string) {
    return this.request.get<Book>(`books/${encodeURIComponent(id)}`);
  }

  postBook(body: object) {
    return this.request.post<Book>('books', { data: body });
  }

  patchBook(id: string, body: object) {
    return this.request.patch<Book>(`books/${encodeURIComponent(id)}`, { data: body });
  }

  deleteBook(id: string) {
    return this.request.delete(`books/${encodeURIComponent(id)}`);
  }
}
```

```ts
// tests/api/support/api/branches.ts: same shape as books.ts, one method per endpoint
import type { APIRequestContext } from '@playwright/test';
import type { Branch, Page, Query } from './types';

export class BranchesApi {
  constructor(private readonly request: APIRequestContext) {}
  getBranches(params?: Query) { return this.request.get<Page<Branch>>('branches', { params }); }
  postBranch(body: object) { return this.request.post<Branch>('branches', { data: body }); }
  deleteBranch(id: string) { return this.request.delete(`branches/${encodeURIComponent(id)}`); }
}
```

```ts
// tests/api/support/api/client.ts
import type { APIRequestContext } from '@playwright/test';
import { BooksApi } from './books';
import { BranchesApi } from './branches';

/** The one HTTP layer: every request a test or a setup helper sends goes through here. */
export class ApiClient {
  readonly books: BooksApi;
  readonly branches: BranchesApi;

  constructor(request: APIRequestContext) {
    this.books = new BooksApi(request);
    this.branches = new BranchesApi(request);
  }
}
```

Before 1.63, drop the type arguments and cast where the JSON is read: `(await res.json()) as Book`.

## Setup helpers

One cleanup helper serves both hooks: it finds leftovers by the spec-unique code, deletes the
children first, and does nothing when nothing exists. Seeding fails loudly.

```ts
// tests/api/support/setup/catalog.ts
import { expect } from '@playwright/test';
import type { ApiClient } from '../api/client';

type CatalogSeed = { branch: object; books: object[] };

/** Deletes the branch with this code and every book in it. Safe when nothing exists. */
export async function cleanupCatalog(api: ApiClient, branchCode: string) {
  const branches = await api.branches.getBranches({ code: branchCode });
  await expect(branches, 'find leftover branches').toBeOK();
  for (const branch of (await branches.json()).data) {
    const books = await api.books.getBooks({ branchId: branch.id, pageSize: 100 });
    await expect(books, 'list leftover books').toBeOK();
    for (const book of (await books.json()).data) {
      expect([200, 204, 404]).toContain((await api.books.deleteBook(book.id)).status());
    }
    expect([200, 204, 404]).toContain((await api.branches.deleteBranch(branch.id)).status());
  }
}

/** Creates the branch, then its books, and returns the branch id. */
export async function seedCatalog(api: ApiClient, seed: CatalogSeed): Promise<string> {
  const created = await api.branches.postBranch(seed.branch);
  await expect(created, 'seed branch').toBeOK();
  const { id } = await created.json();
  for (const book of seed.books) {
    // the only value setup fills in: the id the server just generated
    await expect(await api.books.postBook({ ...book, branchId: id }), 'seed book').toBeOK();
  }
  return id;
}
```

## Data file shape

`seed` holds the complete payloads; `scenarios.itN` holds what varies for test `N`, and an array
makes test `N` data-driven (one `test` per row, with a `case` label for the title). The search seed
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
      "it5": {
        "pageSize": 2,
        "total": 3,
        "expectedPages": [["API_CAT02 Atlas", "API_CAT02 Brief"], ["API_CAT02 Cold"]]
      },
      "it6": [
        { "case": "a page size of zero", "pageSize": 0, "expectedError": { "field": "pageSize", "message": "pageSize must be between 1 and 100" } },
        { "case": "a page size above the maximum", "pageSize": 101, "expectedError": { "field": "pageSize", "message": "pageSize must be between 1 and 100" } }
      ]
    }
  }
}
```

The CRUD spec's data file (`01-books.json`) has the same shape: `seed.branch` with `"books": []`,
and `scenarios` with a `book` payload per test, `changes` for the update, an `it4` array of invalid
bodies (`case`, `body`, `expectedError`), and an `it5` block with the `book` and the `callers`
(`case`, `as`: a role or `null`, `expectedStatus`).

## Canonical specs

CRUD, contract, validation and auth:

```ts
// tests/api/catalog/01-books.spec.ts
import { test, expect } from '../support/fixtures';
import { cleanupCatalog, seedCatalog } from '../support/setup/catalog';
import fixture from '../data/catalog/01-books.json';

const { data } = fixture;

test.describe('Catalog - Books API', () => {
  let branchId: string;

  test.beforeAll(async ({ api }) => {
    await cleanupCatalog(api, data.seed.branch.code); // leftovers from an aborted run
    branchId = await seedCatalog(api, data.seed);
  });

  test.afterAll(async ({ api }) => {
    await cleanupCatalog(api, data.seed.branch.code); // the branch and every book created in it
  });

  test('1 - creates a book and returns it with its location', async ({ api }) => {
    const { book } = data.scenarios.it1;
    const res = await api.books.postBook({ ...book, branchId });
    expect(res.status()).toBe(201);
    expect(res.headers()['content-type']).toContain('application/json');
    const created = await res.json();
    expect(res.headers()['location']).toContain(`books/${created.id}`);
    expect(created).toMatchObject({ ...book, id: expect.any(String), branch: { name: data.seed.branch.name } });

    const readBack = await api.books.getBook(created.id);
    expect(readBack.status()).toBe(200);
    expect(await readBack.json()).toEqual(created);
  });

  test('2 - updates the title and keeps the other fields', async ({ api }) => {
    const { book, changes } = data.scenarios.it2;
    const created = await api.books.postBook({ ...book, branchId });
    await expect(created).toBeOK();
    const { id } = await created.json();

    const res = await api.books.patchBook(id, changes);
    expect(res.status()).toBe(200);
    expect(await res.json()).toMatchObject({ ...book, ...changes });
    expect(await (await api.books.getBook(id)).json()).toMatchObject({ ...book, ...changes });
  });

  test('3 - deletes a book, which then reads as not found', async ({ api }) => {
    const created = await api.books.postBook({ ...data.scenarios.it3.book, branchId });
    await expect(created).toBeOK();
    const { id } = await created.json();

    expect((await api.books.deleteBook(id)).status()).toBe(204);
    expect((await api.books.getBook(id)).status()).toBe(404);
  });

  for (const row of data.scenarios.it4) {
    test(`4 - rejects ${row.case} and saves nothing`, async ({ api }) => {
      const res = await api.books.postBook({ ...row.body, branchId });
      expect(res.status()).toBe(400);
      expect(await res.json()).toMatchObject({ errors: expect.arrayContaining([row.expectedError]) });

      const found = await api.books.getBooks({ branchId, isbn: row.body.isbn });
      expect((await found.json()).data).toEqual([]);
    });
  }

  for (const caller of data.scenarios.it5.callers) {
    test(`5 - refuses to create a book ${caller.case}`, async ({ api, apiAs }) => {
      const { book } = data.scenarios.it5;
      const res = await (await apiAs(caller.as)).books.postBook({ ...book, branchId });
      expect(res.status()).toBe(caller.expectedStatus);

      const found = await api.books.getBooks({ branchId, isbn: book.isbn });
      expect((await found.json()).data).toEqual([]);
    });
  }
});
```

Filters, sorting and pagination over one shared, read-only seed:

```ts
// tests/api/catalog/02-book-search.spec.ts
import { test, expect } from '../support/fixtures';
import { cleanupCatalog, seedCatalog } from '../support/setup/catalog';
import fixture from '../data/catalog/02-book-search.json';

const { data } = fixture;

test.describe('Catalog - Book search API', () => {
  let branchId: string; // every query is scoped to the seeded branch

  test.beforeAll(async ({ api }) => {
    await cleanupCatalog(api, data.seed.branch.code);
    branchId = await seedCatalog(api, data.seed);
  });

  test.afterAll(async ({ api }) => {
    await cleanupCatalog(api, data.seed.branch.code);
  });

  test('1 - filters by genre and returns only books of that genre', async ({ api }) => {
    const { genre, expectedTitles } = data.scenarios.it1;
    const res = await api.books.getBooks({ branchId, genre, sort: 'title' });
    expect(res.status()).toBe(200);
    const books = (await res.json()).data;
    expect(books.map((b) => b.title)).toEqual(expectedTitles);
    for (const book of books) {
      expect(book.genre).toBe(genre); // the field the filter targets
      expect(book.branch.name).toBe(data.seed.branch.name); // by name, not by id
    }
  });

  for (const row of data.scenarios.it2) {
    test(`2 - filters by ${row.case}`, async ({ api }) => {
      const params = new URLSearchParams(row.query);
      params.set('branchId', branchId);
      params.set('sort', 'title');
      const res = await api.books.getBooks(params);
      expect(res.status()).toBe(200);
      const books = (await res.json()).data;
      expect(books.map((b) => b.title)).toEqual(row.expectedTitles);
      expect(books.map((b) => b.pages)).toEqual(row.expectedPages);
    });
  }

  test('3 - filters by a publication date range', async ({ api }) => {
    const { from, to, expectedTitles } = data.scenarios.it3;
    const res = await api.books.getBooks({ branchId, 'publishedOn[gte]': from, 'publishedOn[lte]': to, sort: 'title' });
    expect(res.status()).toBe(200);
    const books = (await res.json()).data;
    expect(books.map((b) => b.title)).toEqual(expectedTitles);
    for (const book of books) {
      expect(Date.parse(book.publishedOn)).toBeGreaterThanOrEqual(Date.parse(from));
      expect(Date.parse(book.publishedOn)).toBeLessThanOrEqual(Date.parse(to));
    }
  });

  for (const row of data.scenarios.it4) {
    test(`4 - sorts by ${row.case}`, async ({ api }) => {
      const res = await api.books.getBooks({ branchId, sort: row.sort });
      expect(res.status()).toBe(200);
      expect((await res.json()).data.map((b) => b.title)).toEqual(row.expectedTitles);
    });
  }

  test('5 - pages through every book exactly once', async ({ api }) => {
    const { pageSize, total, expectedPages } = data.scenarios.it5;
    for (const [i, expectedTitles] of expectedPages.entries()) {
      const res = await api.books.getBooks({ branchId, sort: 'title', page: i + 1, pageSize });
      expect(res.status()).toBe(200);
      const body = await res.json();
      expect(body.data.map((b) => b.title)).toEqual(expectedTitles);
      expect(body.meta).toMatchObject({ page: i + 1, pageSize, total });
    }
    const past = await api.books.getBooks({ branchId, sort: 'title', page: expectedPages.length + 1, pageSize });
    expect(past.status()).toBe(200);
    expect((await past.json()).data).toEqual([]);
  });

  for (const row of data.scenarios.it6) {
    test(`6 - rejects ${row.case}`, async ({ api }) => {
      const res = await api.books.getBooks({ branchId, pageSize: row.pageSize });
      expect(res.status()).toBe(400);
      expect(await res.json()).toMatchObject({ errors: expect.arrayContaining([row.expectedError]) });
    });
  }
});
```

- **Import the data file** (needs `resolveJsonModule`), so data-driven tests can declare one `test`
  per row.
- Titles: `<N> - <behaviour>`, numbered from 1, matching `scenarios.itN`.
- `expect(await res.json()).toMatchObject(…)` works whatever type argument the client used, so
  error bodies need no cast.
- A test that needs a record of its own creates it through the client, as tests 2 and 3 do; the
  spec's cleanup removes it with the branch.
- Read-only tests over the shared seed stay in the default mode: a failure in one does not skip
  the others. With `fullyParallel: false` on the project, a file's tests share one worker, so the
  seed is created once per worker run. If the project must stay fully parallel, give each worker
  its own records with a suffix from `testInfo.parallelIndex`, or use a lock (1.63+).

## Contract checks

Use the validator the repo already has. With `ajv` and an OpenAPI 3.1 description (its schemas are
a superset of JSON Schema 2020-12), check a body against a component schema:

```ts
// tests/api/support/schema.ts
import { readFileSync } from 'node:fs';
import Ajv2020 from 'ajv/dist/2020';
import { expect } from '@playwright/test';

const description = JSON.parse(readFileSync('docs/openapi.json', 'utf8')); // api.openapi
// strict mode rejects the non-schema keys of an OpenAPI document (openapi, info, paths)
const ajv = new Ajv2020({ allErrors: true, strict: false });
ajv.addSchema(description, 'api');

/** Asserts that `body` matches `components.schemas[name]` of the API description. */
export function expectSchema(body: unknown, name: string) {
  const validate = ajv.getSchema(`api#/components/schemas/${name}`);
  if (!validate) throw new Error(`The API description has no schema '${name}'`);
  const valid = validate(body);
  expect(valid, ajv.errorsText(validate.errors)).toBe(true);
}
```

- Call it next to the value assertions: `expectSchema(created, 'Book')`. It does not replace them.
- Without `ajv-formats`, `format` keywords (`date`, `email`…) are not checked; if the repo has it,
  call `addFormats(ajv)`.
- A YAML description is parsed with the YAML library the repo already has. For an OpenAPI 3.0
  description, use the validator setup the repo already has, or flag the contract check
  `<!-- REVIEW -->`.
- No validator in the repo: assert the required fields and their types with `toMatchObject` and
  `expect.any(String)`, and propose one in the preview.

## Asynchronous results

When the API finishes work in the background, poll through the client until the state appears:

```ts
await expect
  .poll(async () => (await (await api.books.getBook(id)).json()).genre, {
    message: 'the book should be reclassified',
    timeout: 15_000,
  })
  .toBe('reference');
```

## Verify

- Type-check: the repo's command, or `npx --no-install tsc --noEmit`.
- Prove the specs load without running them: `npx --no-install playwright test --list --project=api <path>`.
- Run one spec: `npx --no-install playwright test <path> --project=api`, with `API_URL` and the tokens in the
  environment.
- On failure, open the trace (`npx --no-install playwright show-trace <trace.zip>`): it shows each request and
  response.
