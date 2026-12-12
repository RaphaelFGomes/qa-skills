# Playwright — version notes, default architecture and idioms

Written for **Playwright 1.66** (1.66.0, 2026-12-10; Node 22, 24 or 26). Read the version notes
first: the repo may be on an older release, and generated code must run on the version it has
installed.

When the repo already has specs, mirror their layout and use this file for idioms only. Use the
default architecture **only when the repo has no Playwright UI specs yet**, or when the user asks to
restructure. Every path, endpoint, env variable and test id below is a placeholder: replace it with
the repo's real one, or flag it `<!-- REVIEW -->`.

## Version notes

Use the modern form when the installed version has it; otherwise use the right-hand column.

| Modern form | Since | Before that version |
|---|---|---|
| Page-object locators assigned **in the constructor** | 1.65 requires it | Field initializers worked; constructor assignment works in every version, so always generate it |
| `webServer` on a project: it starts only when that project, or one that depends on it, runs | 1.66 | Top-level `webServer`, which starts for every run |
| `getByLabel` on a form-associated custom element (a custom date picker with a `<label>`) | 1.66 | `getByRole` with the accessible name, or the test id |
| `locator.describe('Coupon code input')`: a readable name in traces and reports | 1.53 | Leave it out |
| `request.newContext({ failOnStatusCode: true })` | 1.51 | Check `res.ok()` after every call |
| `locator.filter({ visible: true })` | 1.51 | `locator.locator('visible=true')` |
| `expect(locator).toContainClass('selected')` | 1.52 | `toHaveClass(/(^\|\s)selected(\s\|$)/)` |
| `expect(locator).toHaveAccessibleErrorMessage(…)` | 1.50 | Assert on the error element's text |
| `expect(locator).toMatchAriaSnapshot(…)`; on `page` too | 1.49 · page 1.60 | Assert roles and names one by one |
| `trace: 'retain-on-failure-and-retries'` | 1.59 | `'retain-on-failure'` |
| `failOnFlakyTests` in config | 1.52 | Leave it out |
| `{ lock: 'name' }` on a test, or `test.describe.configure({ lock })` | 1.63 | `test.describe.configure({ mode: 'serial' })` within a file, or unique ids per worker |
| `storageState({ indexedDB: true })`, for apps that keep auth in IndexedDB | 1.51 | Not possible: log in through the UI in a fixture |
| `page.consoleMessages()`, `page.pageErrors()` | 1.56 | `page.on('console')` / `page.on('pageerror')` listeners |
| `toHaveURL((url) => …)` predicate | 1.51 | `toHaveURL(regex)` |

**Never generate** (removed): `page.accessibility` (1.57), `_react` / `_vue` selectors and the
`:light` suffix (1.58), `videosPath` / `videoSize` (1.60; use `recordVideo`), `?` and `[]` in
route globs (1.52; use a RegExp), the `-gv` CLI flag (1.54; use `--grep-invert`).

**Avoid** (deprecated or discouraged): `page.type` / `locator.type` (use `fill`, or
`pressSequentially` when keystrokes matter), `waitForNavigation` (use `waitForURL`),
`waitUntil: 'networkidle'`, `waitForTimeout`, ElementHandles (`page.$`, `page.$$`), selector-based
actions (`page.click('#id')`), `frameLocator().first()/last()/nth()` (use
`locator.nth(i).contentFrame()`), `noWaitAfter`.

**Not in generated specs** (experimental or undocumented): `use.reuseContext`, `page.webmcp`,
`page.perform` / `--run-agents`.

**Suite-wide switches** (1.66), only when the repo already uses them: `locateOnlyVisible`, which
makes every locator, and `first()` / `last()` / `nth()`, match visible elements only; `retries` as
a list of rules by error message; `retryStrategy: 'deferred'`. Mirror the repo's settings and never
turn them on in generated code. With `locateOnlyVisible` on, leave out `filter({ visible: true })`.

**Behaviour changes to remember**:

- **1.66**: aria snapshots show `[required]` on required controls, and an `<option>` or
  `<optgroup>` is named by its `label` attribute when it has one. A template that leaves an
  attribute out still matches; a snapshot that names such an option by its text needs updating.
- **1.66**: `locator.waitForFunction` awaits a promise returned by the predicate: an async
  predicate that resolves to `false` keeps waiting, and a rejected one fails the call.
- **1.66**: a cookie added with a `url` gets the default path without its final slash (`/api` for
  `…/api/login`, not `/api/`). Set `path` and `domain` when the scope matters.
- **1.65**: actions wait until the element is not `inert`; text the browser does not render is no
  longer part of accessible names or aria snapshots; the API `params` option is appended to the
  URL's existing query.
- **1.64**: elements inside hidden iframes count as hidden.

### Playwright Test Agents

Since 1.56, `npx --no-install playwright init-agents` sets up planner, generator and healer agents
(`.claude/agents/playwright-test-*.md`, `.mcp.json`, `specs/*.md` plans, a `seed.spec.ts`). If the
repo has them, they are the team's tooling: never edit or overwrite those files, keep
`seed.spec.ts` working when you change fixtures, and accept a plan in `specs/*.md` as a plain
description scope source. Never set them up unasked; the user can run `init-agents` themselves.

## Layout

```
playwright.config.ts
tests/e2e/
├── <area>/<NN>-<feature>.spec.ts      the spec
├── data/<area>/<NN>-<feature>.json    its data (same stem as the spec)
├── support/
│   ├── fixtures.ts                    exports `test` and `expect` with every fixture below
│   ├── api/<domain>.ts                API helpers for one domain
│   └── pages/<page>.ts                page objects
└── auth.setup.ts                      logs in once per role and saves storage state
playwright/.auth/                      saved storage state (git-ignored)
```

## Greenfield setup

Install the versions this reference was checked against, pinned to exact versions (for a newer
release, read the version notes and pin that one the same way), or with the repo's package manager:
`npm install --save-dev --save-exact @playwright/test@1.66.0 @types/node@26.6.12 typescript@7.0.2`,
then `npx --no-install playwright install --with-deps chromium`. TypeScript is only for the
type-check step: Playwright runs `.ts` files itself. Add other browsers only when the user asks.

```ts
// playwright.config.ts
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: 'tests/e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  failOnFlakyTests: !!process.env.CI, // a test that only passes on retry still fails CI
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'html',
  use: {
    baseURL: process.env.BASE_URL,
    testIdAttribute: 'data-testid', // the attribute the app uses
    trace: 'retain-on-failure-and-retries',
  },
  projects: [
    { name: 'setup', testMatch: /.*\.setup\.ts/ },
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'], storageState: 'playwright/.auth/shopper.json' },
      dependencies: ['setup'],
    },
  ],
});
```

- Add `webServer` only when the app lives in the same repo and has a start command. On 1.66+, when
  some projects run against a deployed environment, put it on the project that needs the local app.
- `tsconfig.json` (create-playwright's defaults): `"target": "ESNext"`, `"module": "ESNext"`,
  `"moduleResolution": "bundler"`, `"types": ["node"]`, `"strict": true`,
  `"esModuleInterop": true`, `"resolveJsonModule": true`, `"skipLibCheck": true`,
  `"noEmit": true`, including `tests/e2e` and `playwright.config.ts`.
- Add to `.gitignore`: `playwright/.auth/`, `test-results/`, `playwright-report/`, `blob-report/`.
- Add scripts: `"test:e2e": "playwright test"`.
- Credentials come from environment variables (a git-ignored `.env` loaded by the repo's
  mechanism, or CI secrets). Never commit them.

## Authentication (setup project + storage state)

Prefer an API login when the app has one:

```ts
// tests/e2e/auth.setup.ts
import { test as setup, expect } from '@playwright/test';

setup('authenticate as shopper', async ({ request }) => {
  const res = await request.post('/api/auth/login', {
    data: { email: process.env.E2E_SHOPPER_EMAIL, password: process.env.E2E_SHOPPER_PASSWORD },
  });
  expect(res.ok()).toBe(true);
  await request.storageState({ path: 'playwright/.auth/shopper.json' });
});
```

Through the UI when there is no API login:

```ts
setup('authenticate as shopper', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email').fill(process.env.E2E_SHOPPER_EMAIL!);
  await page.getByLabel('Password').fill(process.env.E2E_SHOPPER_PASSWORD!);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByTestId('account-menu')).toBeVisible();
  await page.context().storageState({ path: 'playwright/.auth/shopper.json' });
});
```

- One setup test and one state file per role. A spec for another role sets
  `test.use({ storageState: 'playwright/.auth/admin.json' })`.
- Apps that keep the session in IndexedDB: `storageState({ path, indexedDB: true })` (1.51+).

## API helpers and fixtures

```ts
// tests/e2e/support/api/coupons.ts
import type { APIRequestContext } from '@playwright/test';

export class CouponsApi {
  constructor(private readonly request: APIRequestContext) {}

  async postCoupons(coupons: object[]) {
    await this.request.post('coupons/bulk', { data: { coupons } }); // throws on non-2xx
  }

  async deleteCoupon(code: string) {
    const res = await this.request.delete(`coupons/${encodeURIComponent(code)}`, {
      failOnStatusCode: false,
    });
    if (!res.ok() && res.status() !== 404) {
      throw new Error(`deleteCoupon(${code}) failed: ${res.status()} ${await res.text()}`);
    }
  }
}
```

Helper methods are named after the **HTTP verb + entity**: `postCoupons`, `getCoupon`,
`deleteCoupon`. Not `createX`, `seedX` or `cleanupX`.

```ts
// tests/e2e/support/pages/cart-page.ts
import type { Locator, Page } from '@playwright/test';

export class CartPage {
  readonly couponInput: Locator;
  readonly applyButton: Locator;
  readonly couponError: Locator;
  readonly total: Locator;

  constructor(private readonly page: Page) {
    // assign in the constructor: since 1.65 a field initializer cannot read `this.page`
    this.couponInput = page.getByTestId('coupon-input').describe('Coupon code input');
    this.applyButton = page.getByRole('button', { name: 'Apply' });
    this.couponError = page.getByTestId('coupon-error');
    this.total = page.getByTestId('cart-total');
  }

  async goto(cartId: string) {
    await this.page.goto(`/cart/${cartId}`);
    await this.total.waitFor();
  }

  async applyCoupon(code: string) {
    await this.couponInput.fill(code);
    await this.applyButton.click();
  }
}
```

Page objects hold locators and user-level actions. Assertions stay in the spec.

```ts
// tests/e2e/support/fixtures.ts
import { test as base, expect } from '@playwright/test';
import { CouponsApi } from './api/coupons';
import { CartPage } from './pages/cart-page';

type TestFixtures = { cartPage: CartPage };
type WorkerFixtures = { couponsApi: CouponsApi };

export const test = base.extend<TestFixtures, WorkerFixtures>({
  cartPage: async ({ page }, use) => {
    await use(new CartPage(page));
  },
  couponsApi: [
    async ({ playwright }, use) => {
      const request = await playwright.request.newContext({
        baseURL: process.env.API_URL,
        extraHTTPHeaders: { Authorization: `Bearer ${process.env.API_TOKEN}` },
        failOnStatusCode: true,
      });
      await use(new CouponsApi(request));
      await request.dispose();
    },
    { scope: 'worker' },
  ],
});

export { expect };
```

## Data file shape

The same shape as the other E2E skills: `scope` (shared values), `seed` (complete, ready-to-send
payloads), `scenarios.itN` (values that vary per test; an array makes test `N` data-driven).

```json
{
  "data": {
    "scope": { "cartId": "E2E_COUPONS_03_CART", "originalTotal": "$100.00" },
    "seed": [
      { "code": "E2E_COUPONS_03_TEN", "type": "percent", "value": 10, "active": true },
      { "code": "E2E_COUPONS_03_OLD", "type": "percent", "value": 10, "active": false }
    ],
    "scenarios": {
      "it1": { "code": "E2E_COUPONS_03_TEN", "expectedTotal": "$90.00" },
      "it2": [
        { "case": "an expired coupon", "code": "E2E_COUPONS_03_OLD", "expectedError": "This coupon has expired" },
        { "case": "an unknown coupon", "code": "E2E_COUPONS_03_NOPE", "expectedError": "This coupon does not exist" }
      ]
    }
  }
}
```

## Canonical spec

```ts
import { test, expect } from '../support/fixtures';
import fixture from '../data/checkout/03-coupons.json';

const { data } = fixture;

test.describe('Checkout - Coupons', () => {
  test.beforeAll(async ({ couponsApi }) => {
    for (const c of data.seed) await couponsApi.deleteCoupon(c.code); // leftovers
    await couponsApi.postCoupons(data.seed);
  });

  test.afterAll(async ({ couponsApi }) => {
    for (const c of data.seed) await couponsApi.deleteCoupon(c.code);
  });

  test.beforeEach(async ({ cartPage }) => {
    await cartPage.goto(data.scope.cartId);
  });

  test('1 - applies a valid coupon and shows the discounted total', async ({ page, cartPage }) => {
    const applied = page.waitForResponse(
      (r) => r.url().includes('/coupon') && r.request().method() === 'POST',
    );
    await cartPage.applyCoupon(data.scenarios.it1.code);
    expect((await applied).ok()).toBe(true);
    await expect(cartPage.total).toHaveText(data.scenarios.it1.expectedTotal);
  });

  for (const row of data.scenarios.it2) {
    test(`2 - rejects ${row.case} and keeps the original total`, async ({ cartPage }) => {
      await cartPage.applyCoupon(row.code);
      await expect(cartPage.couponError).toHaveText(row.expectedError);
      await expect(cartPage.total).toHaveText(data.scope.originalTotal);
    });
  }
});
```

- Locators: the repo's test id (`getByTestId`, attribute from `testIdAttribute`) → `getByRole` →
  `getByLabel` → `getByText`. Playwright's own docs put `getByRole` first; if the repo does too,
  mirror it. No CSS chains, no XPath.
- Web-first assertions (`await expect(locator).toHaveText(…)`) retry on their own. Use
  `expect.poll` or `expect(…).toPass()` for conditions outside the DOM. Never `waitForTimeout`.
- Start `waitForResponse` **before** the action that triggers the request.
- Titles: `<N> - <behaviour>`, numbered from 1, matching `scenarios.itN`.
- Group long flows with `test.step('…', async () => { … })` when the repo does; steps show in the
  report and the trace.

### Workers and seeding

`beforeAll` runs **once per worker**. Playwright starts a new worker after a failure, and with
`fullyParallel: true` one file's tests can spread across workers, so `beforeAll` may run more than
once for the same file. Keep seeding **idempotent** (delete leftovers first, as above). Then:

- tests that change the same shared records must not overlap: on 1.63+ give them the same
  `{ lock: 'coupons' }` (works across files, workers and projects); before that, use
  `test.describe.configure({ mode: 'serial' })`;
- or give each worker its own records, with a suffix from `test.info().parallelIndex`.

## Network

- `page.route(…)` only to force hard-to-reach states (a 500, an empty list, a slow response), in
  the `beforeEach` of a dedicated `test.describe`. Register it before `page.goto`.
- `page.routeWebSocket(…)` for WebSocket states, under the same rule.
- Never assert on `networkidle`. Wait for the specific response or the visible result.

## Time

Use `page.clock` only when the UI reads the client clock (countdowns, "expires in", date pickers
defaulting to today): `await page.clock.setFixedTime(new Date(data.scope.now))` before
`page.goto`. Otherwise keep dates in the data file.

## New tabs and popups

```ts
const popupPromise = page.waitForEvent('popup');
await page.getByRole('link', { name: 'Open invoice' }).click();
const popup = await popupPromise;
await expect(popup.getByRole('heading', { name: 'Invoice' })).toBeVisible();
```

## Downloads

```ts
const downloadPromise = page.waitForEvent('download');
await page.getByTestId('export-csv').click();
const download = await downloadPromise;
expect(download.suggestedFilename()).toMatch(/^orders_\d{4}-\d{2}-\d{2}\.csv$/);
const rows = parseCsv(await readFile(await download.path(), 'utf8')); // helper in support/
expect(rows[0][data.scenarios.it3.download.columns.total]).toBe(data.scenarios.it3.download.values[0].total);
```

Playwright deletes downloads when the browser context closes, so no manual cleanup is needed. For
XLSX, parse with the library the repo already uses; propose one in the preview otherwise.

## Accessibility

Only when the scope has an accessibility case:

- `toHaveAccessibleErrorMessage`, `toHaveAccessibleName` and `getByRole` cover most form and
  labelling checks.
- `toMatchAriaSnapshot` pins the structure of a region (roles, names, order). Keep snapshots
  small and scoped to the area under test. On 1.66+, `[required]` in a snapshot asserts that a
  field is marked required.
- A full rule scan needs `@axe-core/playwright`. Use it if the repo has it; otherwise propose it
  in the preview and never add it unasked.

## Verify

- Type-check: the repo's command, or `npx --no-install tsc --noEmit`.
- Prove the specs load without running them: `npx --no-install playwright test --list <path>`.
- Run one spec: `npx --no-install playwright test <path> --project=<project>`.
- On failure, open the trace (`npx --no-install playwright show-trace <trace.zip>`) or read the error context
  in `test-results/`.
