# e2e-selenium

Write Selenium WebDriver UI end-to-end tests that look like your team wrote them, using the newest
stable Selenium APIs your installed version supports.

```
/qa:e2e-selenium docs/qa/proj-123/proj-123-mindmap.txt
/qa:e2e-selenium "a shopper applies an expired coupon at checkout and sees an error"
```

(Installed by copying the folder instead of using the plugin? The command is `/e2e-selenium`.)

Using Cypress or Playwright? See [`e2e-cypress`](../e2e-cypress) and
[`e2e-playwright`](../e2e-playwright).

## Languages

| Language | From zero | With existing tests |
|---|---|---|
| **Java** | JUnit 6 + AssertJ + Jackson 3, Maven or Gradle | Mirrors your stack (JUnit 5, TestNG, RestAssured, Cucumber…) |
| **Python** | pytest 9 + requests, configured in `pyproject.toml` | Mirrors your stack (unittest, pytest-bdd, behave…) |
| JavaScript / TypeScript, C#, Ruby, Kotlin | Not offered: the skill asks you to pick Java or Python, or to point it at a pattern to follow | Mirrors your tests |

## What it does

1. **Detects your stack and house style.** It finds the binding, test runner and Selenium version,
   whether tests run locally or on a Grid, then reads the tests nearest to the feature, your page
   objects and your driver setup. It builds a "conventions profile" and shows it to you.
2. **Works out the scope** from one of:
   - a QA mindmap from `test-strategy-mindmap`: every `[E2E]` case (it asks about
     `[E2E-COSTLY]`);
   - Gherkin acceptance criteria: one test per Scenario, or feature files if you use a BDD layer;
   - a scenario described in plain words.
3. **Plans** which tests to extend or create, the data file, and the page objects and helpers to
   reuse or add. Then it shows you a preview.
4. **Writes** data → helpers and page objects → tests, after you confirm.
5. **Verifies** by compiling or type-checking, linting and collecting the tests, and runs them if
   you agree. It reports failures as failures and tells a test bug apart from a probable app bug.

## What every generated test guarantees

Whatever your conventions look like, these always hold. Full list and reasons in
[references/principles.md](references/principles.md).

- Test data lives in a data file, not in the test.
- State is set up through the API, idempotently, and everything created is cleaned up. Login goes
  through the API once per role, and the session cookie is reused.
- A fresh browser per test, always quit, with a screenshot when the test fails.
- Explicit waits only: no sleeps, and no implicit waits mixed in.
- Locators and endpoints are only ones found in your code. Anything else is flagged for review,
  never invented.
- One behaviour per test; cases that differ only in data become one parameterized test.
- Downloads are fetched and checked by content.
- No disabled tests, secrets or debug printing left behind.

If your existing tests break one of these (for example, they sleep or set an implicit wait), the
skill does not copy that. It tells you instead.

## Modern Selenium, matched to your version

The skill targets **Selenium 4.54** and follows Selenium's own guidance for AI agents, which
lists the outdated patterns models tend to reproduce. It never writes them:

| It uses | Never |
|---|---|
| Selenium Manager (built in) | WebDriverManager, `webdriver-manager`, driver paths |
| `ChromeOptions` and the other `Options` classes | `DesiredCapabilities`, raw capability maps |
| `--headless=new` | `setHeadless(true)`, `options.headless = True` |
| `WebDriverWait` for the condition the next line needs | `Thread.sleep`, `time.sleep`, implicit + explicit waits |
| Test-id CSS, `id`, `name`, text anchored to the element type | Absolute XPath, generated class names |
| `By` constants on page objects | `PageFactory` / `@FindBy` (legacy) |
| `quit()` in the fixture's teardown | `close()`, shared or global drivers |
| Grid 4 (`standalone`, `hub`, `node`) | Grid 3 (`-role hub`) |

**About WebDriver BiDi:** it is the modern replacement for CDP (network interception, console
logs, basic-auth prompts), but in 4.54 it is still beta (`@Beta` in Java, "subject to change" in
Python and JavaScript). The skill uses only stable APIs, so it asserts on the page, not on network
traffic. When a case can only be proven with BiDi, the preview says so and you decide. CDP is
never used.

If your version is behind, the report lists what an upgrade would unlock. It never upgrades
anything on its own. Details: [references/selenium.md](references/selenium.md),
[references/java.md](references/java.md), [references/python.md](references/python.md).

## Configuration (optional)

Everything is discovered from the repo. Pin values in `.qa-skills.yml` to skip discovery. See the
[configuration reference](../../docs/configuration.md).

```yaml
e2e:
  framework: selenium
  language: python
  specs_dir: tests/e2e
  data_dir: tests/e2e/data
  support_dir: tests/e2e/support
  run_command: pytest -m e2e
  typecheck_command: mypy tests/e2e
  lint_command: ruff check tests/e2e
roles:
  default: shopper
```

## Requirements

- Selenium in the repo, or the willingness to add it (the skill asks first). On 4.54: Java 11+
  (17+ for JUnit 6), Python 3.10+.
- A browser on the machine (Selenium Manager downloads one if it is missing), or a Selenium Grid
  whose URL is in `SELENIUM_REMOTE_URL` or your own variable.
- To run the tests: a reachable app and the credentials your setup expects (environment
  variables). The skill never asks you to paste secrets into the chat.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Lots of `<!-- REVIEW -->` locators | The app source isn't in this repo, so test ids couldn't be verified. Point the skill at the frontend repo, or confirm the locators in the preview. |
| A case is listed as "needs BiDi" | It can only be proven by stubbing the network or reading console errors. Say yes to use the beta BiDi API, or keep it manual. |
| `InvalidCookieDomainException` at login | The browser must be on the app's domain before the session cookie is added. Check `BASE_URL` and the cookie's domain. |
| It suggests `e2e-cypress` or `e2e-playwright` instead | The repo uses that framework and has no Selenium tests. Say you want Selenium added, or use the other skill. |
| Tests clash on shared records when run in parallel | Ask it to make identifiers unique per worker, or keep a class's tests on one thread (the Java default does). |
