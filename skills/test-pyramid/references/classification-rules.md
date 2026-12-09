# Classification rules

How to decide a test's layer, group tests into features, and find the structural risks. The skill
asks you to write the layer rule down before classifying: this file helps you write a good one.

## The three layers

The meaning is universal. The signal that detects each layer is per repo.

| Layer | Tag | Meaning | Typical signals (adapt to the repo) |
|---|---|---|---|
| Unit / component | `[UNIT]` | One module in isolation, or one small component. Collaborators are faked. No network, no database, no browser. | The test imports one subject (a pure function, class, hook, presentational component) and stubs the rest. Lives next to the source. |
| API / service / integration | `[API]` | Several units wired together across one boundary, in-process or over HTTP, without a browser: a service against a test database, a route called through the framework's test client, a screen rendered with a mocked network. | A wiring harness: provider wrapper, mock-network server, test client, test database or container, dependency-injection test context, contract tests against a running service. |
| E2E / UI | `[E2E]` | The whole app through its real user interface, in a browser or a device. | Specs of a browser-automation tool, or BDD features that drive the UI. Each scenario is one test. |

Use the same tags as the rest of the collection, so a mindmap's `[E2E]`, `[API]` and `[UNIT]`
cases and this report speak the same language. `[E2E-COSTLY]` and `[MANUAL]` are mindmap-only
tags: they have no layer here.

### Where each ecosystem keeps its tests

Hints for discovery. None of them is a rule: the repo's own configuration wins.

| Ecosystem | Runner and test files | Usual E2E tools |
|---|---|---|
| JavaScript / TypeScript | Jest, Vitest, Mocha, `node:test`: `*.test.*`, `*.spec.*`, `__tests__/` | Cypress, Playwright, WebdriverIO, TestCafe |
| Python | pytest (`test_*.py`, `*_test.py`, `conftest.py`), unittest | Playwright, Selenium |
| JVM | JUnit and TestNG (`*Test.java`, `*Tests.kt`, `@Test`), Spring slices (`@WebMvcTest`, `@DataJpaTest`) versus `@SpringBootTest` | Selenium, Playwright, Selenide |
| .NET | xUnit, NUnit, MSTest (`[Fact]`, `[Test]`, `[TestMethod]`), `WebApplicationFactory` for in-process API tests | Playwright, Selenium |
| Go | `*_test.go` with `func Test...`, `httptest` for in-process API tests | Playwright, chromedp |
| Ruby | RSpec (`*_spec.rb`), Minitest; request specs are API tests | Capybara, Playwright |
| PHP | PHPUnit (`*Test.php`), Pest | Dusk, Playwright |
| BDD | `*.feature` files with step definitions: classify by what the steps do (drive a browser = E2E, call an API = API) | Cucumber and similar |

When a runner has a component-testing mode (Cypress component tests, Playwright component tests,
Testing Library harnesses), decide with the table above: a component rendered alone with its
collaborators faked is unit; a whole screen with a mocked network is API/integration.

### Shared runners

Front-end repos often have one unit-test runner and one E2E tool, with unit and API/integration
tests sharing the runner. Then the split is logical and decided by what a test renders and mocks.
Say so in `layer_rule.notes` and mark the confidence `medium`. A file that wires a whole feature
module and stubs everything is a judgement call: mark it `medium` and move on.

### Things that are not tests

Verify a folder holds tests before counting it. These are usually not:

- page objects, selectors and helper folders of an E2E suite;
- fixtures, factories, seed data and mocks;
- test utilities, custom commands, global set-up;
- performance and load scripts (a different kind of check; list them in the notes if relevant).

Put them in `pyramid.exclude`.

## Counting

- **Active tests only.** Skipped tests are not coverage: they look like a guarantee and never run.
  Count them separately in `skipped`.
- **Skip markers** to look for: `it.skip`, `test.skip`, `xit`, `xtest`, `describe.skip`,
  `xdescribe`, `it.todo`, `test.fixme`, `@pytest.mark.skip`, `@unittest.skip`, `@Disabled`,
  `@Ignore`, `t.Skip()`, `[Fact(Skip = ...)]`, `[Ignore]`, `pending`, `xit` in RSpec. A skipped
  `describe` disables every test inside it: count the inner tests as skipped, not active.
- **Focus markers** to look for: `.only`, `fit`, `fdescribe`, `test.only`, `describe.only`,
  `@Focus`. They disable every other test in the file or run: set `only: true`.
- **Data-driven tests.** One `it` in a loop over a data file produces many tests. Count what the
  runner reports when you can read the data, and say so in `note`.
- **Mirrored runs.** The same specs run against mocks and a real backend, in several browsers or
  per tenant: count the distinct scenarios once and record the mirror in `findings.mirrored`.
  Mirrored trees are rarely exact subsets of each other: reconcile by spec name, and note the
  scenarios that exist in only one.
- **One unit for all layers.** Cases if you can enumerate them, files otherwise. Files and cases
  are not comparable, so never mix them in one report.

## Grouping into features

1. Take the repo's own feature unit: the names in source folders, the E2E folder names, a mindmap
   or requirement map, `pyramid.features`.
2. Normalise spelling and case so the same feature on both sides collapses into one name.
3. Assign each test: by path of the spec or of the code under test, then by the module a unit test
   exercises. Shared helpers go into a `shared` bucket.
4. Anything left gets `feature: null`.
5. Reconcile granularity with a rollup map (see the SKILL), and record it in `attribution_notes`.

## Shapes, in plain words

The script applies the rules in
[inventory-schema.md](inventory-schema.md#what-the-script-computes). What each one means for a
reader:

| Shape | What it means |
|---|---|
| Healthy | Wide base of fast tests, thin top: fast, cheap, precise feedback |
| Inverted | More E2E than unit tests: slow feedback, vague failures, flaky and costly to keep green |
| Hollow | Only E2E: every check rides on the slowest, most brittle layer |
| Top-heavy | Too large a share of E2E for the size of the fast base |
| Diamond | More API/integration than unit tests: fine for a thin pass-through service, costly where the feature has real logic |
| Redundant | Balanced, but one scenario is checked at several layers: one change breaks several tests |
| Untested | No active test at any layer |
| Unclassified | Tests exist but none could be placed in a layer |

The reference shape 70 / 20 / 10 is a guide, not a gate. A pure utility is rightly all unit. A
thin service that only forwards calls may be rightly all API. Say so in the report instead of
forcing a rebalance.

## Finding the structural risks

All of these are candidates a human confirms.

### Critical rule checked only in E2E

1. List rule-like source: files named `*validation*`, `*rules*`, `*policy*`, `*permission*`,
   `*guard*`, `*calc*`, `*pricing*`, `*schema*`, or a helper a feature leans on.
2. For each, Grep for a unit or API test that imports or names it.
3. Where none exists but an E2E title names the rule, record it in `rule_only_in_e2e` with the
   rule in plain words, the source file, and the E2E test.

Report as: "Rule X is verified only by one E2E test: move it down to a unit or API test for fast,
precise feedback."

### Cross-layer redundancy

1. Take the distinctive phrase of a test title: lower-case it, strip punctuation and stop words.
2. Match it across the three layers inside one feature.
3. A match at two or more layers is a candidate. Record the titles at each layer, the layer to
   `keep` (usually the lowest layer that proves the behaviour), and a note when an E2E copy can
   stay because it checks what the page shows rather than the rule.

Title overlap is not proof. Ranking: E2E duplicates first, because those tests cost the most to
run and maintain.

### Permutation specs

The most common cause of an inverted pyramid: one E2E spec re-runs one flow over many inputs, so a
single behaviour is tested through the slowest layer dozens of times, while the logic behind it
(building a query, parsing parameters, comparing rows, validating a field) has no unit test.

1. Rank E2E specs by case count.
2. Flag specs whose name or data suggest permutations (`filter`, `sort`, `search`, `column`,
   `pagination`, `validation`, `matrix`) and whose count is far above the feature's median.
3. Record `cases` and, if you can find it, the `logic` file and whether it has a unit test.
4. Rebalancing move: unit-test the logic with the permutations, keep two or three E2E smoke tests.
   A human confirms the logic is extractable and can be tested alone.

### Skipped and focused tests

Skips make a feature look covered while most of a layer is switched off. State the count and the
share of written tests: "264 of 347 E2E tests are skipped (76%)". Fix-or-delete is cheap and
removes a misleading signal. A skipped test counts as absent, never as a present layer. The script
flags features with 20% or more skipped and discloses the counting basis in the header.

### Attribution gaps

Unattributed tests, `unknown` layers and low-confidence calls are the blind spots of the slice.
They are always reported, never dropped, so the reader knows how clean the slice is.
