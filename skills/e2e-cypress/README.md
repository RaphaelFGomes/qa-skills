# e2e-cypress

Write Cypress UI end-to-end tests that look like your team wrote them, using the newest stable
Cypress APIs your installed version supports.

```
/qa:e2e-cypress docs/qa/proj-123/proj-123-mindmap.txt
/qa:e2e-cypress "a shopper applies an expired coupon at checkout and sees an error"
```

(Installed by copying the folder instead of using the plugin? The command is `/e2e-cypress`.)

Using Playwright or Selenium? See [`e2e-playwright`](../e2e-playwright) and
[`e2e-selenium`](../e2e-selenium).

## What it does

1. **Detects your stack and house style.** It checks the Cypress version you have installed, then
   reads the specs nearest to the feature, your support files and custom commands, and your config.
   It builds a "conventions profile" and shows it to you.
2. **Works out the scope** from one of:
   - a QA mindmap from `test-strategy-mindmap`: every `[E2E]` case (it asks about
     `[E2E-COSTLY]`);
   - Gherkin acceptance criteria: one test per Scenario;
   - a scenario described in plain words.
3. **Plans** which specs to extend or create, the fixture, and the commands to reuse or add. Then
   it shows you a preview.
4. **Writes** fixtures → commands → specs, after you confirm.
5. **Verifies** with your type-check and lint commands, and runs the new specs if you agree. It
   reports failures as failures and tells a test bug apart from a probable app bug.

## What every generated spec guarantees

Whatever your conventions look like, these always hold. Full list and reasons in
[references/principles.md](references/principles.md).

- Test data lives in a fixture, not in the spec.
- State is set up through the API, idempotently, and everything created is cleaned up.
- No fixed sleeps: waits are on intercepted requests or retrying assertions.
- Selectors and endpoints are only ones found in your code. Anything else is flagged for review,
  never invented.
- One behaviour per test; cases that differ only in data become one data-driven test.
- Downloads are parsed and checked by content.
- No `.only`, `.skip`, secrets or debug logs left behind.

If your existing specs break one of these (for example, they sleep), the skill does not copy that.
It tells you instead.

## Modern Cypress, matched to your version

The skill targets **Cypress 16.5** and knows what changed since 14.0. It uses the modern API when
your installed version has it, and the older equivalent when it doesn't:

| It uses | Instead of | Needs |
|---|---|---|
| `cy.env(['apiToken'])` for secrets, `Cypress.expose('apiUrl')` for public values | `Cypress.env()` (removed in 16) | 15.10 |
| `cy.getByRole('button', { name: 'Apply' })` | `cy.contains('button', 'Apply')` | 16.2 |
| `cy.press(Cypress.Keyboard.Keys.TAB)` | Tab plugins | 14.3 |
| `cy.task()` for file and process work | `cy.exec()` (removed in 16) | any |
| `cy.origin()` for every other origin, subdomains included | `document.domain` tricks | 14.0 |

It never writes beta or experimental features into your specs: no `cy.prompt()`, no experimental
retry strategies. If your version is behind, the report lists what an upgrade would unlock. It
never upgrades anything on its own. Details: [references/cypress.md](references/cypress.md).

## New to Cypress in this repo?

When there are no Cypress specs yet, the skill offers a default architecture: `cypress.config.ts`
with `defineConfig`, a typed `cypress/tsconfig.json`, spec + same-name fixture, HTTP-verb-named
custom commands with their own type declarations, `cy.session` login, and download tasks. Setup
files and the install command are part of the preview, so nothing is installed before you
confirm.

## Configuration (optional)

Everything is discovered from the repo. Pin values in `.qa-skills.yml` to skip discovery. See the
[configuration reference](../../docs/configuration.md).

```yaml
e2e:
  framework: cypress
  specs_dir: cypress/e2e
  data_dir: cypress/fixtures/e2e
  # --no-install: use the tool the repo installed; never download a missing one
  run_command: npx --no-install cypress run
  typecheck_command: npx --no-install tsc --noEmit -p cypress/tsconfig.json
roles:
  default: shopper
```

## Requirements

- Cypress in the repo, or the willingness to add it (the skill asks first). Cypress 16 needs Node
  22, 24 or 26+.
- To run the specs: a reachable app and the credentials your setup expects, in
  `cypress.env.json` or `CYPRESS_*` variables. The skill never asks you to paste secrets into the
  chat.

## Cypress's own AI tools

Cypress ships AI features of its own: `cy.prompt()`, Studio AI, and official agent skills. They
are useful for exploring and drafting. This skill is different: it works from your test plan (a
mindmap or acceptance criteria), follows your repo's conventions, and commits plain, deterministic
Cypress code that needs no cloud service to run.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Lots of `<!-- REVIEW -->` selectors | The app source isn't in this repo, so test ids couldn't be verified. Point the skill at the frontend repo, or confirm the selectors in the preview. |
| It suggests `e2e-playwright` instead | The repo has Playwright and no Cypress. Say you want Cypress added, or use the other skill. |
| It used `Cypress.env()` | Your installed Cypress is older than 15.10, where `cy.env()` appeared. Upgrade, then ask it to migrate. |
| It wants to add a dependency (for example, an XLSX parser or `cypress-axe`) | It always asks first. Say no and it falls back to what the repo already has, or skips that assertion and flags it. |
| Seeded data clashes between parallel runs | Ask it to make identifiers unique per run. |
