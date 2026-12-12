# Cypress — version notes, default architecture and idioms

Written for **Cypress 16.5** (latest stable release 16.5.1, 2026-12-08; Node 22, 24 or 26+). Read the
version notes first: the repo may be on an older release, and generated code must run on the
version it has installed.

When the repo already has specs, mirror their layout and use this file for idioms only. Use the
default architecture **only when the repo has no Cypress specs yet**, or when the user asks to
restructure. Every path, endpoint, env key and cookie name below is a placeholder: replace it with
the repo's real one, or flag it `<!-- REVIEW -->`.

## Version notes

Use the modern form when the installed version has it; otherwise use the right-hand column.

| Modern form | Since | Before that version |
|---|---|---|
| `cy.env(['apiToken'])` for secrets (yields only the keys asked for, logs names not values) | 15.10 | `Cypress.env('apiToken')` |
| `Cypress.expose('apiUrl')` for public values, set under `expose` in config or with `--expose` | 15.10 | `Cypress.env('apiUrl')` |
| `cy.getByRole('button', { name: 'Apply' })` | 16.2 | `cy.contains('button', 'Apply')`, or `findByRole` if the repo has `@testing-library/cypress` |
| `cy.press(Cypress.Keyboard.Keys.TAB)` (native keydown/keyup) | 14.3 Tab · 15.1 named keys · 15.3 Esc | `.type('{enter}')`; real Tab only through a plugin the repo already has |
| Cookie and storage reads (`getCookie`, `getAllLocalStorage`…) retry like queries | 16.0 | Same code: always assert with `.should()`, never inside `.then()` |
| `cy.origin()` for any other origin, **subdomains included** | 14.0 | Subdomains worked without it |
| Typed `cy.wait('@alias')` and `cy.get('@alias')` | 15.17 | Cast the yielded value |
| `cy.session()` yields `'created' \| 'restored' \| 'recreated'` | 16.2.1 | Yields nothing useful |
| `cypress.config.mts` / `.cts` found automatically | 16.5 | Name the file with `--config-file` |

**Never generate** (removed): `Cypress.env()` and `env` in per-test or per-suite config (16.0;
they throw), `cy.exec()` and `execTimeout` (16.0; use `cy.task()`), `.end()` (16.0), CoffeeScript
(16.0), the three-argument `cy.stub(obj, 'm', fn)` (15.0; use `.callsFake(fn)`), the `delayMs`
intercept option (14.0; use `delay`).

**Avoid** (deprecated): the `resourceType` intercept option, `injectDocumentDomain`,
`forceHttp1`, `visibilityStrategy`, `Cypress.SelectorPlayground` (now `Cypress.ElementSelector`),
setting `viewportWidth`/`viewportHeight`/`blockHosts` through `Cypress.config()` during a test
(16.0; use `cy.viewport()` or test config), and Electron as the CI browser (16.0).

**Not in generated specs** (beta or experimental, see the Ground rules): `cy.prompt()` (needs
Cypress Cloud and can rewrite steps on the fly), `retries.experimentalStrategy`,
`experimentalOriginDependencies`.

**Since 16.0, native network in Chrome, Chromium and Edge** (HTTP/2 and HTTP/3, real TLS): inside
`cy.intercept` there is no `req.httpVersion`, no `content-encoding` on responses, no request
`content-length`, and revalidated responses report 200, not 304. Never assert on those. Assert on
bodies and on the rendered UI.

On 15.10–15.x, new code uses `cy.env()` and `Cypress.expose()` even when older specs still call
`Cypress.env()`. Mention the migration in the report; do not rewrite untouched specs.

## Layout

```
cypress.config.ts
cypress.env.json                             secrets for local runs (git-ignored)
cypress.env.example.json                     the same keys with empty values (committed)
cypress/
├── tsconfig.json
├── e2e/<area>/<NN>-<feature>.cy.ts          the spec
├── fixtures/e2e/<area>/<NN>-<feature>.json  its data (same stem as the spec)
├── support/
│   ├── e2e.ts                               imports every commands file
│   └── commands/<domain>.ts                 API and UI commands for one domain, with their types
└── downloads/                               downloadsFolder (git-ignored)
```

- A spec and its fixture share the exact stem: `03-coupons.cy.ts` ↔ `03-coupons.json`. Create both
  together, even if the fixture is only `{ "data": {} }` for now.
- `NN-` orders specs inside a folder. Take the next free number.

## Greenfield setup

Install the versions this reference was checked against, pinned to exact versions (for a newer
release, read the version notes and pin that one the same way), or with the repo's package manager:
`npm install --save-dev --save-exact cypress@16.5.1 typescript@7.0.2 @types/node@26.6.12`.
Cypress 15+ needs TypeScript 5.0 or later; 7.x is supported since 15.19.

```ts
// cypress.config.ts
import { defineConfig } from 'cypress';
import { readdirSync, rmSync, statSync } from 'node:fs';
import { join } from 'node:path';

export default defineConfig({
  expose: {
    apiUrl: process.env.API_URL,          // public values only: the app can read them
  },
  e2e: {
    baseUrl: process.env.BASE_URL,
    specPattern: 'cypress/e2e/**/*.cy.ts',
    supportFile: 'cypress/support/e2e.ts',
    downloadsFolder: 'cypress/downloads',
    setupNodeEvents(on, config) {
      on('task', {
        clearDownloads() {
          rmSync(config.downloadsFolder, { recursive: true, force: true });
          return null;
        },
        newestDownload(pattern: string) {
          const re = new RegExp(pattern);
          let files: string[] = [];
          try {
            files = readdirSync(config.downloadsFolder, { withFileTypes: true })
              .filter((f) => f.isFile() && re.test(f.name))
              .map((f) => join(config.downloadsFolder, f.name))
              .sort((a, b) => statSync(b).mtimeMs - statSync(a).mtimeMs);
          } catch {
            // the folder does not exist until the first download
          }
          return files[0] ?? null;
        },
      });
      return config;
    },
  },
});
```

- The config loads by Node's rules: ESM when `package.json` has `"type": "module"`, CommonJS
  otherwise. On 16.5+, `cypress.config.mts` or `.cts` forces one.
- Secrets (tokens, passwords) go in `cypress.env.json` locally and in `CYPRESS_*` variables in CI;
  read them with `cy.env()`. `CYPRESS_*` variables never fill `expose`: pass public values in CI
  with `--expose apiUrl=…` or read `process.env` in the config, as above.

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

Add to `.gitignore`: `cypress.env.json`, `cypress/downloads/`, `cypress/screenshots/`,
`cypress/videos/`. Add scripts: `"cy:open": "cypress open"`, `"cy:run": "cypress run"`.

## Fixture shape

```json
{
  "data": {
    "scope": { "role": "shopper", "cartId": "E2E_COUPONS_03_CART", "originalTotal": "$100.00" },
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

- `scope`: values shared by every test in the spec.
- `seed`: the complete, ready-to-send payloads that `before()` creates. One key per entity when
  there are several (`seedProducts`, `seedCoupons`).
- `scenarios.itN`: only the values that vary for test `N`. An array makes test `N` data-driven:
  one `it` per row, each row with a `case` label for the title.

## Custom commands

API commands are named after the **HTTP verb + entity**: `postCoupons`, `getCoupon`,
`patchCoupon`, `deleteCoupon`. Not `createX`, `seedX` or `cleanupX`. Each commands file declares
its own types.

```ts
// cypress/support/commands/coupons.ts
Cypress.Commands.add('postCoupons', (coupons: object[]) => {
  cy.env(['apiToken']).then(({ apiToken }) => {
    cy.request({
      method: 'POST',
      url: `${Cypress.expose('apiUrl')}/coupons/bulk`,
      headers: { Authorization: `Bearer ${apiToken}` },
      body: { coupons },
      log: false, // the request carries the token
    });
  });
});

Cypress.Commands.add('deleteCoupon', (code: string) => {
  cy.env(['apiToken']).then(({ apiToken }) => {
    cy.request({
      method: 'DELETE',
      url: `${Cypress.expose('apiUrl')}/coupons/${encodeURIComponent(code)}`,
      headers: { Authorization: `Bearer ${apiToken}` },
      failOnStatusCode: false,
      log: false,
    })
      .its('status')
      .should('be.oneOf', [200, 204, 404]); // a missing record is fine during cleanup
  });
});

declare global {
  namespace Cypress {
    interface Chainable {
      /** Creates coupons through the API. @example cy.postCoupons(data.seed) */
      postCoupons(coupons: object[]): Chainable<void>;
      /** Deletes one coupon by code; ignores 404. @example cy.deleteCoupon('E2E_COUPONS_03_TEN') */
      deleteCoupon(code: string): Chainable<void>;
    }
  }
}

export {};
```

```ts
// cypress/support/e2e.ts
import './commands/auth';
import './commands/coupons';
```

- Seeding fails loudly (the default `failOnStatusCode: true`); only cleanup tolerates 404.
- Never keep a secret in a variable outside the `cy.env()` chain, never `.its()` or `.invoke()` the
  `cy.env()` result (it prints the value), and set `log: false` on requests that carry secrets.
- If the repo uses `cy.api` (cypress-plugin-api) instead of `cy.request`, use it the same way.
- A new commands file is imported from `support/e2e.ts` in the same change.

## Authentication

`testIsolation` is on by default, so every test starts with clean cookies and storage. Log in in
`beforeEach` through `cy.session`, which caches the session and restores it cheaply:

```ts
// cypress/support/commands/auth.ts
Cypress.Commands.add('login', (role: string) => {
  cy.session(
    role,
    () => {
      cy.env(['users']).then(({ users }) => {
        cy.request({ method: 'POST', url: '/api/auth/login', body: users[role], log: false });
      });
    },
    {
      validate() {
        cy.getCookie('session_id').should('exist');
      },
      cacheAcrossSpecs: true,
    },
  );
});

declare global {
  namespace Cypress {
    interface Chainable {
      /** Logs in as a role from the `users` secret; cached with cy.session. */
      login(role: string): Chainable<void>;
    }
  }
}

export {};
```

- Prefer an API login. If login has to go through an identity provider's page, wrap every step
  on that origin in `cy.origin(url, () => { … })`, call `cy.env()` inside it, and type passwords
  with `.type(password, { log: false })`.
- `users` lives in `cypress.env.json` / `CYPRESS_users`, never in a committed fixture.

## Canonical spec

```ts
import fixture from '../../fixtures/e2e/checkout/03-coupons.json';

const { data } = fixture;

describe('Checkout - Coupons', () => {
  before(() => {
    data.seed.forEach((c) => cy.deleteCoupon(c.code)); // leftovers from an aborted run
    cy.postCoupons(data.seed);
  });

  beforeEach(() => {
    cy.login(data.scope.role);
    cy.intercept('GET', '/api/cart/*').as('loadCart');
    cy.intercept('POST', '/api/cart/*/coupon').as('applyCoupon');
    cy.visit(`/cart/${data.scope.cartId}`);
    cy.wait('@loadCart');
  });

  after(() => {
    data.seed.forEach((c) => cy.deleteCoupon(c.code));
  });

  it('1 - applies a valid coupon and shows the discounted total', () => {
    cy.get('[data-testid="coupon-input"]').type(data.scenarios.it1.code);
    cy.get('[data-testid="coupon-apply"]').click();
    cy.wait('@applyCoupon').its('response.statusCode').should('eq', 200);
    cy.get('[data-testid="cart-total"]').should('have.text', data.scenarios.it1.expectedTotal);
  });

  data.scenarios.it2.forEach((row) => {
    it(`2 - rejects ${row.case} and keeps the original total`, () => {
      cy.get('[data-testid="coupon-input"]').type(row.code);
      cy.getByRole('button', { name: 'Apply' }).click();
      cy.wait('@applyCoupon');
      cy.get('[data-testid="coupon-error"]').should('have.text', row.expectedError);
      cy.get('[data-testid="cart-total"]').should('have.text', data.scope.originalTotal);
    });
  });
});
```

- **Import the fixture** (needs `resolveJsonModule`) rather than loading it with `cy.fixture()` in
  a hook: the data must exist when the file is read, so data-driven tests can declare one `it`
  per row. Use `cy.fixture()` only where the repo already does and nothing is data-driven.
- Selectors: the repo's test-id attribute → `cy.getByRole(role, { name })` (16.2+; a string name
  must match the whole accessible name, and elements that only have a `role` attribute need
  `native: false`) → `cy.contains(selector, text)`. Never classes or tag chains.

| Hook | Contains |
|---|---|
| `before` | Remove leftovers; create `seed` (the union of what every test needs) |
| `beforeEach` | Login; every `cy.intercept` (before the visit); `cy.visit` when all tests start on the same page |
| `it` | UI steps and assertions only. No data creation. |
| `afterEach` | Only per-test state that is not data (localStorage, a per-test download) |
| `after` | Delete everything `before` created; `cy.task('clearDownloads')` if the spec downloads |

- One generic alias per endpoint (`@loadCart`), registered in `beforeEach`. Each `cy.wait('@alias')`
  consumes the next matching request, so one alias covers the first load and every refetch.
- A test that needs a **stubbed** response goes in a nested `describe` with its own `beforeEach`:
  `cy.intercept('GET', '/api/cart/*', { statusCode: 500, fixture: 'e2e/checkout/cart-error.json' })`.
- Titles: `<N> - <behaviour>`, numbered from 1, matching `scenarios.itN`.
- No `cy.wait(<ms>)`. No `cy.clock()` unless the UI really renders the client clock.

## Keyboard and focus

```ts
cy.get('[data-testid="coupon-input"]').focus();
cy.press(Cypress.Keyboard.Keys.TAB);
cy.get('[data-testid="coupon-apply"]').should('have.focus');
```

`cy.press` sends one key at a time (no F1–F12). Keep `.type()` for text and modifier combinations.

## Accessibility

Only when the scope has an accessibility case. If the repo has `cypress-axe`, use
`cy.injectAxe()` after the visit and `cy.checkA11y()` on the area under test. If it has nothing,
cover what the case asks with `getByRole` and `cy.press`, and propose `cypress-axe` as a new
dependency in the preview; never add it unasked.

## New tabs

Cypress drives one tab. Assert on the link instead: `should('have.attr', 'href', …)` and
`should('have.attr', 'target', '_blank')`, then `cy.visit` the `href` if the next page matters.

## Downloads

Assert on content, never on the filename alone.

- **Fixed filename**: `cy.readFile(path)` retries until the file exists. Then parse and assert.
- **Dated filename**: poll `cy.task('newestDownload', '^orders_.*\\.csv$')` until it returns a
  path (`.should('not.be.null')`), then read it once.
- **CSV**: parse with a small command in the support layer.
- **XLSX**: parse in a `cy.task` with the parser the repo already uses. If it has none, propose one
  in the preview and wait for approval before adding a dependency.
- Put the expected headers and values in `scenarios.itN.download` and assert each row by header.
- Clean up with `cy.task('clearDownloads')`. `cy.exec` no longer exists, and shell commands are not
  portable anyway.

## Verify

- Type-check: the repo's command, or `npx --no-install tsc --noEmit -p cypress/tsconfig.json`.
- Run one spec: `npx --no-install cypress run --spec <path> --browser chrome` (or the browser CI uses), with
  the repo's `--expose` values and `CYPRESS_*` secrets from the environment (see `package.json`
  scripts and the CI config).
- On failure, read the error, the screenshot in `cypress/screenshots/` and the command log.
