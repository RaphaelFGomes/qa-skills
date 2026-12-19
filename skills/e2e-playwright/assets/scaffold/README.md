# E2E test architecture — Playwright

Versão em português: [README.pt-BR.md](README.pt-BR.md).

A ready-to-adapt architecture for UI end-to-end tests with Playwright Test and TypeScript: how the
files are organized, what each layer is responsible for, the rules every test follows, and how to
adopt it in a project.

Written for **Playwright 1.66** and **TypeScript 7.0**, on Node 22, 24 or 26. Checked on
2026-12-18: `tsc --noEmit` and `playwright test --list` pass in both CommonJS and
`"type": "module"` packages.

> **The feature files are examples.** The coupon spec, its data file, `CartPage`, `CouponForm`,
> `CouponsApi` and `CartsApi` show the shape against an imaginary shop. Every endpoint, route,
> field and locator marked `PLACEHOLDER` must be replaced with your app's real one (see
> [What to replace](#what-to-replace)).

## Contents

1. [Folder structure](#folder-structure)
2. [How a test runs](#how-a-test-runs)
3. [The layers](#the-layers)
4. [Design decisions](#design-decisions)
5. [Rules every test follows](#rules-every-test-follows)
6. [Adopting it in a project](#adopting-it-in-a-project)
7. [Writing tests](#writing-tests)
8. [Running the suite](#running-the-suite)
9. [CI (optional)](#ci-optional)
10. [Versions and upgrades](#versions-and-upgrades)

## Folder structure

```
playwright.config.ts                    projects, retries, reporters, trace, .env loading
tsconfig.json                           for the type-check only: Playwright runs .ts itself
env.example                             copy to .env: the variables the suite needs
ci/e2e.yml                              optional GitHub Actions workflow
tests/e2e/
├── auth.setup.ts                       signs in once per role and saves the browser state
├── checkout/01-coupons.spec.ts         example spec:     <area>/<NN>-<feature>.spec.ts
├── data/checkout/01-coupons.json       its data file:    data/<area>/<NN>-<feature>.json
└── support/
    ├── fixtures.ts                     mergeTests(page fixtures, data fixtures): what specs import
    ├── page-fixtures.ts                one fixture per page object
    ├── data-fixtures.ts                test data created through the API, deleted after each test
    ├── pages/cart-page.ts              page objects: locators and user actions
    ├── components/coupon-form.ts       parts of a page that appear in more than one place
    ├── api/client.ts                   the API request context (token, base URL, throws on errors)
    ├── api/coupons.ts, api/carts.ts    API helpers, one class per domain
    ├── auth.ts                         the roles and where their browser state is saved
    ├── env.ts                          requireEnv(): fails at once, naming the missing variable
    └── unique.ts                       uniqueId(): seed ids unique per worker and per run
playwright/.auth/                       saved browser state, one file per role (git-ignored)
```

## How a test runs

```
spec ──imports test, expect──► support/fixtures.ts (mergeTests)
 │                               ├── page-fixtures.ts ──► pages/, components/ ──► the browser
 │                               └── data-fixtures.ts ──► api/ ──────────────────► the app's API
 └── test.use({ seed: data.seed }) ◄── data/<area>/<NN>-<feature>.json
```

1. **Sign in once.** The `setup` project runs `auth.setup.ts` before anything else. It signs in
   each role through the API and saves the session to `playwright/.auth/<role>.json`.
2. **Start signed in.** The `chromium` project depends on `setup` and opens every browser with the
   saved state of the default role, so no test types credentials.
3. **Declare the data.** The spec passes its data file's seed with `test.use({ seed: data.seed })`
   and names, in each test, the fixtures it needs (`cart`, `coupons`, `cartPage`).
4. **Set up through the API.** Before the test, each data fixture deletes leftovers, creates its
   records with ids unique to the worker, and hands them to the test.
5. **Drive the UI.** The test acts through page objects, whose actions appear as named steps in the
   report and the trace, and asserts in the spec.
6. **Clean up, always.** After the test, even when it fails, each data fixture deletes what it
   created.

## The layers

| Layer | Files | Responsible for | Never |
|---|---|---|---|
| Config | `playwright.config.ts` | Projects, retries, reporters, trace, `.env` loading | Test data or credentials |
| Sign-in | `auth.setup.ts`, `support/auth.ts` | One sign-in per role, saved as browser state | Signing in inside tests |
| Specs | `<area>/<NN>-<feature>.spec.ts` | Behaviours and their assertions | Defining helpers, building page objects or API clients |
| Data | `data/<area>/<NN>-<feature>.json` | Business data: shared values, seed, per-test values | Logic |
| Fixtures | `fixtures.ts`, `page-fixtures.ts`, `data-fixtures.ts` | Building page objects; creating and deleting test data | Assertions |
| Page objects | `pages/`, `components/` | Locators and user-level actions | Assertions |
| API helpers | `api/` | Setting up and cleaning up data through the API | Clicking through the UI to prepare data |
| Utilities | `env.ts`, `unique.ts` | Environment variables; unique ids | Business rules |

## Design decisions

- **Specs get `test` and `expect` from `support/fixtures` only.** They never construct page objects
  or API clients, so adding a fixture never touches a spec. Pure helpers (date arithmetic, a CSV
  parser) can still be imported directly.
- **Fixtures are split by concern and merged.** `page-fixtures.ts` builds page objects;
  `data-fixtures.ts` owns test data. `mergeTests` combines them in `fixtures.ts`. When a file grows,
  add another (for example `admin-fixtures.ts`) and merge it there.
- **Data fixtures own the data's whole life.** Each one deletes leftovers from an aborted run,
  creates its records, hands them to the test, and deletes them after it, even when the test fails.
  A test only pays for the fixtures it names.
- **Every test has its own records.** `uniqueId()` appends the worker's index to each seed id
  (`E2E_COUPONS_01_TEN` becomes `E2E_COUPONS_01_TEN_W0`), and `E2E_RUN_ID` adds a run suffix
  when several runs share one environment. Tests run fully in parallel without clashing.
- **The seed stays in the data file.** It is stored fully assembled, ready to send. Fixtures send
  it as it is; only the ids get the suffix. `coupons.code('E2E_COUPONS_01_TEN')` returns the id
  created for this test, and an id that was not seeded comes back unchanged (useful for "unknown
  coupon" cases).
- **Two kinds of API access.** Data that needs special rights to create (coupons) goes through
  `api/client.ts` with `API_TOKEN`, one client per worker. Data that belongs to the signed-in user
  (their cart) goes through `page.request`, which shares the browser's session cookies.
- **Page objects hold locators and actions, never assertions.** Locators are assigned in the
  constructor: since Playwright 1.65 a field initializer cannot read `this.page`. A component
  (`CouponForm`) receives its root locator and finds everything inside it, so the same class works
  wherever the part appears.
- **Actions are named steps.** Each action is wrapped in `test.step(…, { box: true, params })`, so
  the report and the trace read "Apply a coupon (code: …)" instead of a list of clicks, and errors
  point at the line of the spec.
- **Waits are set up before the action.** An action that sends a request starts `waitForResponse`
  before the click and returns the response, so the spec can assert on it.
- **API helpers are strict.** The request context throws on any non-2xx response
  (`failOnStatusCode: true`), responses are typed (`post<Coupon>`), methods are named HTTP verb +
  entity (`postCoupon`, `deleteCoupon`), and a 404 on delete counts as done.
- **Failures leave evidence.** `trace: 'retain-on-failure-and-retries'` keeps a trace of every
  failed attempt. `failOnFlakyTests` fails CI when a test only passes on retry.
- **Animations are off.** `reducedMotion: 'reduce'` makes apps that honour
  `prefers-reduced-motion` skip their animations, so clicks never land on moving elements.
- **No extra dependencies.** The config reads `.env` with Node's own `process.loadEnvFile`, and
  `requireEnv()` fails at first use with the name of the missing variable.
- **JSON imports carry `with { type: 'json' }`.** Required in `"type": "module"` packages, and
  harmless in CommonJS.

## Rules every test follows

- **Test data lives in the data file**, never as literals in the spec.
- **State is set up through the API**, never by clicking through other screens.
- **Every test is independent**: it passes alone and in any order, and cleans up what it created.
- **No fixed waits** (`waitForTimeout`). Use web-first assertions, which retry on their own, or
  wait for a specific response.
- **Locators, in this order**: the app's test id (`getByTestId`), role (`getByRole`), label
  (`getByLabel`), text (`getByText`). No CSS chains, no XPath. Only locators seen in the app.
- **One behaviour per test**, with a title that says which: `<N> - <behaviour>`, numbered to match
  `scenarios.itN`. Cases that differ only in data become one data-driven test.
- **Assert on outcomes**: texts, values, totals, rows. `toBeVisible()` alone proves only that
  something rendered.
- **Stub the network only on purpose**, to force a state that is hard to reach (a 500, an empty
  list), in a dedicated group of tests.
- **Leave nothing behind**: no `.only`, `.skip` or `test.fixme`, no commented-out tests, no debug
  logging, no secrets.

## Adopting it in a project

1. **Copy the infrastructure**: `playwright.config.ts`, `tsconfig.json`, `env.example` (as
   `.env.example`), `tests/e2e/auth.setup.ts`, and from `tests/e2e/support/`: `fixtures.ts`,
   `page-fixtures.ts`, `data-fixtures.ts`, `auth.ts`, `env.ts`, `unique.ts`, `api/client.ts`.
   `page-fixtures.ts` and `data-fixtures.ts` come with the example fixtures (`cartPage`; `seed`,
   `cart`, `coupons`, `couponsApi`): keep their structure and replace those fixtures with yours.
2. **Write your own feature files** following the example ones: a spec, its data file, the page
   objects, components and API helpers your feature needs. Do not copy the coupon examples as they
   are.
3. **Replace every `PLACEHOLDER`** (see the table below).
4. **Install**, pinned to exact versions:

   ```bash
   npm install --save-dev --save-exact @playwright/test@1.66.0 @types/node@26.6.12 typescript@7.0.2
   npx playwright install --with-deps chromium
   ```

5. **Ignore** in `.gitignore`: `.env`, `playwright/.auth/`, `test-results/`, `playwright-report/`,
   `blob-report/`, `.playwright-cli/`.
6. **Create `.env`** from `.env.example` and fill it in. It stays on your machine.
7. **Add a script** to `package.json`: `"test:e2e": "playwright test"`.

### What to replace

| File | Replace |
|---|---|
| `playwright.config.ts` | `testIdAttribute`: the attribute your app's elements carry |
| `tests/e2e/support/auth.ts` | `roles`: your app's roles |
| `tests/e2e/auth.setup.ts` | The login endpoint and body. Without an API login, sign in through the UI and save `page.context().storageState(…)` |
| `tests/e2e/support/api/client.ts` | The auth scheme (`Authorization: Bearer …`) |
| `tests/e2e/support/api/*.ts` | Endpoints and fields (the coupon and cart classes are examples) |
| `tests/e2e/support/pages/*.ts`, `components/*.ts` | Routes, locators and the response filter (examples) |
| `env.example` | Variable names and URLs |
| `ci/e2e.yml` | The default branch and the `concurrency` group |

### Environment variables

| Variable | What | Needed by |
|---|---|---|
| `BASE_URL` | The web app under test | Every test |
| `API_URL` | The API, with a trailing slash (request paths have no leading one) | Data fixtures |
| `API_TOKEN` | A token that may create and delete test data | Data fixtures |
| `E2E_<ROLE>_EMAIL`, `E2E_<ROLE>_PASSWORD` | One account per role (for example `E2E_SHOPPER_EMAIL`) | `auth.setup.ts` |
| `E2E_RUN_ID` | Optional: a suffix for seeded ids when several runs share one environment | `unique.ts` |

## Writing tests

### A new spec

1. Create the data file `data/<area>/<NN>-<feature>.json`:

   ```json
   {
     "data": {
       "scope": { "originalTotal": "$100.00" },
       "seed": {
         "cart": { "items": [{ "sku": "E2E_COUPONS_01_MUG", "quantity": 4 }] },
         "coupons": [{ "code": "E2E_COUPONS_01_TEN", "type": "percent", "value": 10, "active": true }]
       },
       "scenarios": {
         "it1": { "coupon": "E2E_COUPONS_01_TEN", "expectedTotal": "$90.00" },
         "it2": [{ "case": "an unknown coupon", "coupon": "E2E_COUPONS_01_NOPE", "expectedError": "This coupon does not exist" }]
       }
     }
   }
   ```

   `scope` holds shared values, `seed` the complete payloads to create, and `scenarios.itN` the
   values of test `N`. An array makes test `N` data-driven: one test per row.

2. Create the spec `<area>/<NN>-<feature>.spec.ts`:

   ```ts
   import fixture from '../data/checkout/01-coupons.json' with { type: 'json' };
   import { test, expect } from '../support/fixtures';

   const { data } = fixture;

   test.use({ seed: data.seed });

   test.describe('Checkout - Coupons', () => {
     test.beforeEach(async ({ cart, cartPage }) => {
       await cartPage.goto(cart.id);
     });

     test('1 - applies a valid coupon and shows the discounted total', async ({ coupons, cartPage }) => {
       const it = data.scenarios.it1;
       const answer = await cartPage.couponForm.apply(coupons.code(it.coupon));
       expect(answer.ok()).toBe(true);
       await expect(cartPage.total).toHaveText(it.expectedTotal);
     });

     for (const row of data.scenarios.it2) {
       test(`2 - rejects ${row.case} and keeps the original total`, async ({ coupons, cartPage }) => {
         await cartPage.couponForm.apply(coupons.code(row.coupon));
         await expect(cartPage.couponForm.error).toHaveText(row.expectedError);
         await expect(cartPage.total).toHaveText(data.scope.originalTotal);
       });
     }
   });
   ```

### A new page object or component

1. Create the class in `pages/` (a whole page) or `components/` (a part used in several places).
2. Assign every locator in the constructor. Add `describe('…')` when a locator's purpose is not
   obvious from the locator itself.
3. Wrap each action in `test.step('…', async () => { … }, { box: true, params: { … } })`. An action
   that sends a request starts `page.waitForResponse(…)` before the click and returns it.
4. Register it in `page-fixtures.ts`: `myPage: async ({ page }, use) => { await use(new MyPage(page)); }`.

### New test data

1. Add the payload's type to `Seed` in `data-fixtures.ts`, and an API class in `api/` with
   `post…` and `delete…` methods (a 404 on delete counts as done).
2. Add a fixture that deletes leftovers, creates the records with `uniqueId()`, calls `use(…)`, and
   deletes them afterwards, like `coupons`.
3. Make it worker-scoped (`{ scope: 'worker' }`) only for things that are expensive and shared, such
   as an API client. Records a test changes are always test-scoped.

### Another role

1. Add the role to `roles` in `support/auth.ts`, and set `E2E_<ROLE>_EMAIL` and
   `E2E_<ROLE>_PASSWORD`. The setup project signs it in on the next run.
2. In a spec for that role: `test.use({ storageState: storageStatePath('admin') })`.
3. Two roles in one test (a shopper orders, an admin refunds):
   `await context.setStorageState(storageStatePath('admin'))` switches the user in place.

## Running the suite

```bash
npx playwright test                          # everything; the setup project runs first
npx playwright test tests/e2e/checkout       # one folder or file
npx playwright test --project=setup          # sign in again (refresh the saved state)
npx playwright test --list                   # load every test without running it
npx tsc --noEmit                             # type-check
npx playwright test --shuffle                # random order: proves the tests are independent
npx playwright test --repeat-each=3          # repeat each test: finds race conditions
npx playwright show-report                   # the last HTML report
npx playwright show-trace test-results/<test>/trace.zip   # a failure's trace, in the viewer
npx playwright trace open test-results/<test>/trace.zip   # the same trace in the terminal
```

In the terminal, after `trace open`: `trace summary` points at the first failed action,
`trace errors` shows each error with its stack, and `trace close` cleans up.

## CI (optional)

`ci/e2e.yml` runs the suite in GitHub Actions. Copy it to `.github/workflows/e2e.yml` and set:

- **repository variables**: `BASE_URL`, `API_URL`;
- **repository secrets**: `API_TOKEN`, `E2E_SHOPPER_EMAIL`, `E2E_SHOPPER_PASSWORD` (one pair per
  role).

What it does:

- splits the suite into **shards** (two to start; add more as the suite grows), each with its own
  `E2E_RUN_ID`, because shards run at the same time;
- records each shard with the `blob` and `failures` reporters, then a `report` job merges them into
  **one HTML report**, uploaded as the `playwright-report` artifact;
- uses a **`concurrency` group**, so runs against the same environment wait for each other instead
  of clashing on its data;
- type-checks before running.

## Versions and upgrades

- **Exact versions.** Pinned versions make every machine and CI run the same Playwright and the
  same browsers. To upgrade, read the release notes, bump the versions, then run `npx tsc --noEmit`
  and `npx playwright test --list` before the suite.
- **Playwright 1.65 and later**: locators in page objects must be assigned in the constructor, as
  here. Field initializers that read `this.page` fail.
- **No linter on purpose.** typescript-eslint 8.x supports TypeScript below 6.1 only, and this
  architecture uses TypeScript 7, so the type-check is the gate. If your project lints with ESLint
  and TypeScript 6, keep that setup.
- **Other browsers.** Add `firefox` and `webkit` projects with `default: false` (Playwright 1.64+):
  local runs stay on Chromium, and CI runs them all with `--project="*"` after installing them.
- **A local app.** When the app lives in the same repo, add a `webServer` with its start command.
  On Playwright 1.66+, put it on the project that needs the local app.
