# e2e-playwright

Write Playwright Test UI end-to-end tests that look like your team wrote them, using the newest
stable Playwright APIs your installed version supports.

```
/qa:e2e-playwright docs/qa/proj-123/proj-123-mindmap.txt
/qa:e2e-playwright "a shopper applies an expired coupon at checkout and sees an error"
```

(Installed by copying the folder instead of using the plugin? The command is `/e2e-playwright`.)

Using Cypress or Selenium? See [`e2e-cypress`](../e2e-cypress) and
[`e2e-selenium`](../e2e-selenium).

## What it does

1. **Detects your stack and house style.** It checks the Playwright version you have installed,
   then reads the specs nearest to the feature, your fixtures and page objects, and your config.
   It builds a "conventions profile" and shows it to you.
2. **Works out the scope** from one of:
   - a QA mindmap from `test-strategy-mindmap`: every `[E2E]` case (it asks about
     `[E2E-COSTLY]`);
   - Gherkin acceptance criteria: one test per Scenario;
   - a scenario described in plain words, or a Playwright Test Agents plan in `specs/*.md`.
3. **Plans** which specs to extend or create, the data file, and the fixtures and page objects to
   reuse or add. Then it shows you a preview.
4. **Writes** data → fixtures and page objects → specs, after you confirm.
5. **Verifies** with your type-check and lint commands and `playwright test --list`, and runs the
   new specs if you agree. It reports failures as failures and tells a test bug apart from a
   probable app bug.

## What every generated spec guarantees

Whatever your conventions look like, these always hold. Full list and reasons in
[references/principles.md](references/principles.md).

- Test data lives in a data file, not in the spec.
- State is set up through the API, idempotently, and everything created is cleaned up.
- No fixed sleeps: waits are web-first assertions or specific network responses.
- Locators and endpoints are only ones found in your code. Anything else is flagged for review,
  never invented.
- One behaviour per test; cases that differ only in data become one data-driven test.
- Downloads are parsed and checked by content.
- No `.only`, `.skip`, `test.fixme`, secrets or debug logs left behind.

If your existing specs break one of these (for example, they call `waitForTimeout`), the skill
does not copy that. It tells you instead.

## Modern Playwright, matched to your version

The skill targets **Playwright 1.66** and knows what changed since 1.49. It uses the modern API
when your installed version has it, and the older equivalent when it doesn't. A few examples:

| It uses | Instead of | Needs |
|---|---|---|
| Page-object locators assigned in the constructor | Field initializers, which break on 1.65 | any |
| `locator.describe('…')` so traces read like the test plan | Anonymous locators | 1.53 |
| `request.newContext({ failOnStatusCode: true })` for seeding | Checking every response by hand | 1.51 |
| `{ lock: 'coupons' }` for tests that share records | Serial mode | 1.63 |
| `failOnFlakyTests` and `trace: 'retain-on-failure-and-retries'` in CI | Silent retries | 1.52 · 1.59 |
| `webServer` on the project that needs the local app | A server that starts for every run | 1.66 |
| `fill` / `pressSequentially`, `waitForURL` | `type`, `waitForNavigation` (deprecated) | any |

It never writes experimental or undocumented APIs into your specs. If your version is behind, the
report lists what an upgrade would unlock. It never upgrades anything on its own. Details:
[references/playwright.md](references/playwright.md).

## New to Playwright in this repo?

When there are no Playwright UI specs yet, the skill offers a default architecture: a setup
project that saves storage state per role, worker-scoped API fixtures, page objects exposed as
fixtures, data files next to the specs, and a CI-ready config. Setup files and the install
commands are part of the preview, so nothing is installed before you confirm.

## Playwright Test Agents

If you use Playwright's own planner, generator and healer agents (`npx --no-install playwright init-agents`),
this skill works alongside them. It never edits their files, keeps `seed.spec.ts` working, and can
take a planner's `specs/*.md` plan as its scope. It adds what the agents don't: work from your test
plan, your repo's conventions, and the principles above.

## Configuration (optional)

Everything is discovered from the repo. Pin values in `.qa-skills.yml` to skip discovery. See the
[configuration reference](../../docs/configuration.md).

```yaml
e2e:
  framework: playwright
  specs_dir: tests/e2e
  data_dir: tests/e2e/data
  support_dir: tests/e2e/support
  # --no-install: use the tool the repo installed; never download a missing one
  run_command: npx --no-install playwright test
  typecheck_command: npx --no-install tsc --noEmit
roles:
  default: shopper
```

## Requirements

- Playwright Test in the repo, or the willingness to add it (the skill asks first). Playwright
  1.66 is tested on Node 22, 24 and 26.
- To run the specs: a reachable app and the credentials your setup expects (environment
  variables). The skill never asks you to paste secrets into the chat.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Lots of `<!-- REVIEW -->` locators | The app source isn't in this repo, so test ids couldn't be verified. Point the skill at the frontend repo, or confirm the locators in the preview. |
| It suggests `e2e-cypress` instead | The repo has Cypress and no Playwright. Say you want Playwright added, or use the other skill. |
| Page objects fail with "Cannot read properties of undefined" after upgrading to 1.65 | Field initializers that read `this.page` now run before the constructor. Ask the skill to move them into the constructor. |
| An aria snapshot fails after upgrading to 1.66 | Snapshots now show `[required]`, and an option with a `label` attribute is named by it. Update the snapshot and review the diff. |
| Seeded data clashes between parallel workers | Ask it to use a test lock or make identifiers unique per worker. The reference explains both. |
| It wants to add a dependency (for example, `@axe-core/playwright`) | It always asks first. Say no and it falls back to built-in assertions, or skips that check and flags it. |
