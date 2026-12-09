---
name: test-pyramid
description: Analyses the shape of a repo's test suite per feature, not coverage percentages. Classifies every test into a layer (unit, API/integration, E2E), groups tests by feature, and labels each feature healthy, inverted, hollow, top-heavy, diamond, redundant or untested. Flags critical rules checked only through the UI, the same scenario tested at several layers, skipped or focused tests, and tests that belong to no feature. Writes a manager-first HTML report with a pyramid drawing per feature and a technical appendix. Works with any test stack. Use when the user asks whether the suite is balanced, wants the test pyramid per feature, asks where to move tests from E2E to API or unit, or wants a rebalancing plan.
argument-hint: "[repo | <feature name or path> | diff]"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/render_pyramid.py *)
---

# Test Pyramid

Coverage tools report per file, so they cannot see the shape of a feature's tests. A feature can
look well covered while every check rides on slow browser tests, or while one scenario is paid for
three times at three layers. This skill answers a different question from a coverage report:

> Coverage asks "how much of this code runs under test?" (depth).
> This skill asks "is each feature tested with a sensible mix of unit, API and E2E tests?" (shape).

It reads and classifies test code. It does not run the suite and needs no database or browser. For
the depth number use `coverage-report`; the two compose well.

The agent classifies tests and finds risks. A bundled script does all the arithmetic (counts,
percentages, shapes, headline) and draws the report, so the same inventory always gives the same
result. Field-by-field format: [references/inventory-schema.md](references/inventory-schema.md).
Layer and shape rules, risk detection and stack hints:
[references/classification-rules.md](references/classification-rules.md).

## Ground rules

1. **Preview before writing.** Nothing is written into the repo until the user confirms the
   preview. Scratch files go to the system temp directory.
2. **Never fabricate.** Every count comes from a file you read or a pattern you searched. Every
   file path, test title and rule in the report exists in the repo. A feature or layer you cannot
   determine is `unknown` or unattributed, and the report says so.
3. **Flag guesses.** Layer calls with weak evidence get `confidence: medium` or `low` in the
   inventory. In the preview, anything inferred gets `<!-- REVIEW -->` and a line in "Needs your
   review". Markers never reach the saved file.
4. **Findings are candidates.** Redundancy, "rule checked only in E2E" and permutation specs are
   heuristics. Present them as candidates for a human to confirm, never as facts.
5. **Say what was counted.** State the counting unit (cases or files), that counts are active tests
   only, and how many tests were skipped and left out.
6. **English output.** Glossary terms (`project.glossary`) stay verbatim.
7. **Settings come from**, in order: the user's message, `.qa-skills.yml`, discovery in the repo,
   asking the user. Never invent a value.
8. **No secrets.** Test files can hold tokens or passwords. Never copy one into the inventory or
   the report.

## Step 0 — Settings

Read `.qa-skills.yml` if it exists. Keys this skill uses (all optional):

```yaml
paths:
  reports: docs/qa/reports        # the HTML goes to <reports>/test-pyramid-<YYYY-MM-DD>.html
project:
  name: Acme Shop                 # report title
  glossary: [SKU, PDP]            # kept verbatim
pyramid:
  counting_unit: case             # case | file
  ideal: { unit: 70, api: 20, e2e: 10 }   # reference shape, in percent
  top_heavy_share: 40             # a feature is top-heavy above this % of E2E
  layers:                         # the rule for each layer, in this repo's own words
    unit: "Vitest files whose subject is one function or component, collaborators mocked"
    api: "pytest files under tests/integration that call the app in-process"
    e2e: "Playwright specs under e2e/ that drive the page fixture"
  features:                       # feature mapping: name -> globs (the rollup map)
    - name: Checkout
      critical: true              # optional: ranks it first among equals
      paths: ["web/src/checkout/**", "api/app/checkout/**", "e2e/checkout/**"]
    - name: Shared UI and utilities
      kind: shared                # unit-only is expected; does not set the verdict
      paths: ["web/src/ui/**", "web/src/utils/**"]
  exclude: ["e2e/pages/**", "**/__fixtures__/**"]   # folders that hold helpers, not tests
```

Resolve the scope from the message:

| Scope | Argument | What it does |
|---|---|---|
| Repo (default) | none, or `repo` | Every feature, plus the whole-suite picture |
| Feature | a feature name or path | One feature in depth: its test list, shape, findings, plan |
| Diff | `diff` | Only features touched on the current branch, with their shape before the change |

If the scope is ambiguous, ask once. For `diff`, ask for the base branch if you cannot read it
from the repo or the message, then list the changed files with the user's normal git permission
flow. The "before" shape comes from counting the same features at the base: run the classification
on the base's files with `git show <base>:<path>` or the user's checkout, and put those counts in
each feature's `baseline`. If you cannot read the base, leave `baseline` out and say so.

Anything you had to ask, offer to save to `.qa-skills.yml` at the end of the run.

## Step 1 — Discover the stack and write the layer rule down

The whole analysis depends on this step. Never assume a stack: look.

1. **Find the test runners and E2E tools.** Glob and Grep for manifests and configs across
   ecosystems: `package.json` dependencies and `*.config.*` (Jest, Vitest, Mocha, Cypress,
   Playwright, WebdriverIO, TestCafe), `pytest.ini`, `pyproject.toml`, `tox.ini`, `conftest.py`,
   `pom.xml`, `build.gradle*`, `*.csproj`, `go.mod`, `Gemfile`, `composer.json`, `Cargo.toml`,
   `*.feature` files. CI files (`.github/workflows`, `.gitlab-ci.yml`, `Jenkinsfile`) show what
   actually runs. The idioms for each ecosystem are in
   [references/classification-rules.md](references/classification-rules.md).
2. **Find the test files** of each runner, honouring `pyramid.exclude` and the runner's own
   include/ignore settings. Folders that hold page objects, fixtures, factories or mocks are not
   tests: verify before counting a folder as a layer.
3. **Learn how code maps to features.** A feature is a business capability, not a file. Look for
   `features/`, `modules/`, `domains/`, `apps/`, `services/` folders, packages in a monorepo, and
   the folder names the E2E suite uses (the strongest signal). A mindmap, requirement map or
   `pyramid.features` mapping beats a guess: use its names verbatim.
4. **Write the layer rule down** before classifying anything: one sentence per layer, saying what
   a test must do to belong to it in this repo, plus a confidence. Use
   `pyramid.layers` when present. Where unit and API tests share one runner (common in front-end
   code), the split is by what a test renders and mocks, not by folder: say so and mark the split
   `medium` confidence.
5. **Choose the counting unit**: `pyramid.counting_unit`, else test cases when they are cheap to
   enumerate (`it(`, `test(`, `@Test`, `def test_`, `func Test`, `Scenario:`), else files. Use one
   unit for all three layers and say which.

If the layer rule or the feature mapping is genuinely ambiguous, show what you found and ask with
`AskUserQuestion`, offering the discovered options. Do not classify until the rule is settled.

**Mirrored runs.** When the same specs run twice (against mocks and a live backend, per browser,
per tenant), count the distinct scenarios once, from the superset, and record the mirror under
`findings.mirrored`. Summing both runs inflates the E2E layer with maintenance cost, not coverage.

## Step 2 — Enumerate and classify every test

For each test file, record its layer, case count, skipped count, whether it has a focus marker,
and a confidence. Classify with the written rule, file by file. Read imports and set-up, not only
the path.

- **Count active tests only.** Skipped tests are not coverage: they look like a guarantee and never
  run. Exclude them from the layer counts and put them in `skipped`. A whole file under
  `describe.skip` or `@Disabled` has `cases: 0` and `skipped: <n>`. A plain grep for `it(` does
  not match `it.skip(`, but a skipped `describe` hides its inner `it(` calls, so verify.
- **Mark focus markers** (`.only`, `fit`, `fdescribe`, `test.only`) with
  `only: true`: they silently disable every other test in the file.
- **Tag a call you cannot make** `layer: unknown` with a note, never a guess. The report shows
  these as "not placed in a layer".
- Counting by Grep is allowed and fast. Count a data-driven test (one `it` looping over a data
  file) by the number of generated cases when you can read the data, and say so in `note`.

## Step 3 — Group tests by feature

Assign each test to a feature from the mapping. By path first (the folder of the spec or of the
code under test). For helpers and shared code, by the module the test exercises. A pure utility
used everywhere goes into a `kind: shared` bucket. A test that cannot be attributed gets
`feature: null`: report the count, never drop it silently.

**Reconcile granularities.** The E2E tree and the source tree often name the same feature at
different sizes (one E2E folder, three source modules). If each side is grouped on its own, the
umbrella folder looks hollow while its unit tests hide under the finer names. Build one rollup map
from source modules to business features, apply it to both sides, and list it in
`attribution_notes` so the grouping can be audited.

## Step 4 — Detect the structural risks

These are the highest-value findings. All of them are candidates (ground rule 4). Put each one in
`findings` in the inventory. Details and detection tips are in
[references/classification-rules.md](references/classification-rules.md).

- **Critical rule checked only in E2E** (`rule_only_in_e2e`). Rule-like source (validation,
  pricing, permissions, calculations, guards) with no unit or API test, but named by an E2E title.
- **Cross-layer redundancy** (`redundancy`). One scenario at two or more layers, found by matching
  the distinctive phrase of test titles across layers. Name the copy to keep (`keep`), usually the
  lowest layer that proves it, and note when the E2E copy can stay because it checks what the page
  shows.
- **Permutation specs** (`permutations`). One E2E spec re-running one flow over many inputs
  (`filter`, `sort`, `search`, pagination, form validation). Record the spec, its case count and
  the logic behind it (`logic`, and whether that logic has a unit test). Often the biggest single
  rebalancing win.
- **Skipped and focused tests**, already collected in Step 2. The script flags a feature when 20%
  or more of its written tests are skipped, and any focus marker.
- **Attribution gaps**: tests with `feature: null`, `unknown` layers and low-confidence calls. The
  script warns when more than 10% of tests are unattributed.
- **Mirrored runs** (`mirrored`), from Step 1.

## Step 5 — Build the inventory and compute the shapes

1. Write the inventory as JSON in the system temp directory (for example
   `<tmpdir>/test-pyramid-<date>.json`), following
   [references/inventory-schema.md](references/inventory-schema.md). Use today's date from the session as `date`; if you do not know it, ask.
   Include:
   - `layer_rule` with the sentence per layer, the confidence and notes;
   - `features` (with `critical` and `kind` where known) and `tests`;
   - `findings`, and `rebalancing` (a ranked list: see below);
   - `summary`: two to four plain-language sentences for a manager, each with what it means, not a
     bare count. Example: "Checkout has 14 slow browser tests and 2 fast ones: a small change is
     slow and risky to verify."
2. Validate and compute:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/render_pyramid.py" "<tmpdir>/test-pyramid-<date>.json" --check
   ```

   It prints the JSON summary (shapes, counts, headline, flags, warnings) and writes nothing.
   - If `${CLAUDE_SKILL_DIR}` was not substituted, find the script with Glob
     `**/test-pyramid/scripts/render_pyramid.py`.
   - **Exit 1**: the inventory has errors (unknown feature name, missing field, a redundancy that
     names one layer only). Fix the JSON and run again.
   - **No Python 3, or the script cannot be found**: do the arithmetic by hand with
     [references/manual-fallback.md](references/manual-fallback.md), write the report as Markdown,
     and tell the user you did.
3. **Never classify a shape by hand.** Take every shape, percentage and headline from the script's
   output. If a shape looks wrong, the inventory is wrong: fix the inventory.

**Rebalancing plan.** Rank by payoff: permutation specs over untested logic first, then
untested and hollow features (critical ones first), then rules checked only in E2E, then
skipped or focused tests (cheap: fix or delete), then redundancy pruning. Each row: `priority`,
`feature`, `move` (what to do, naming real files), `why` (what it buys the team), `effort`
(S, M or L: a rough guess, say so) and `files`. Every row ties to something in the inventory.

## Step 6 — Preview and confirm

Show the result in the conversation, manager-first. Use the script's numbers.

````
## Test pyramid — <project>, <scope> (<N> features, counted by <case|file>, active tests only; <K> skipped, not counted)

**<verdict label>**: <the script's headline>

| Feature | Shape | Unit / API / E2E | What it means |
|---|---|---|---|
| <name> | <shape> | <u> / <a> / <e> | <the script's gloss, plus flags> |

Pyramids (worst first), one text pyramid per feature:
  Checkout   Inverted (U:API:E2E = 2:0:14, reference 70:20:10)
    E2E  ##############  14   <- widest, should be thinnest
    API  .               0   <- missing middle
    Unit ##              2   <- base too thin

Where the suite is mis-shaped:
- <permutations, rules only in E2E, redundancy, skipped: each a candidate to confirm>

Recommended rebalancing:
| # | Feature | Move | Why | Effort |

Needs your review:
- <each low-confidence call, each inferred rule, each REVIEW item>

Layer rule used: <the sentence per layer and its confidence>
Blind spots: <unattributed, unknown, shared bucket, mirrored runs, warnings from the script>
````

Then ask with `AskUserQuestion`:

- **Looks good**: go to Step 7 straight away. Confirming means "write the report". Never wait for
  a separate save request.
- **Edit something**: ask what to change (re-scope, change the layer rule, accept or reject a
  finding, reclassify a file, move a test to another feature). Apply it, re-run `--check`, show the
  preview again, ask again.

## Step 7 — Write the report

1. **Path**: `<paths.reports>/test-pyramid-<YYYY-MM-DD>.html`, default folder `docs/qa/reports/`.
   If that file exists, ask whether to overwrite it or write `-v2`.
2. **Render**:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/render_pyramid.py" "<tmpdir>/test-pyramid-<date>.json" --out "<paths.reports>/test-pyramid-<date>.html"
   ```

   The HTML is one self-contained file: no network calls, pyramids drawn as SVG, Download PNG and
   Download SVG on each drawing. Never edit the generated file by hand: fix the inventory and run
   again.
3. **Offer the inventory.** Ask whether to keep the inventory next to the report as
   `<paths.reports>/test-pyramid-<date>.json` so a later run can compare against it. Only copy it
   when the user says yes.
4. **Report back**: the path, the headline, the shape of each non-healthy feature in one line each,
   the top three rebalancing moves, and the script's warnings. Then suggest next steps:
   - `coverage-report` for depth (percentages) on the features flagged here;
   - `risk-prioritization` to rank the mis-shaped features by business risk;
   - `api-playwright` or `api-cypress` for features with no API layer, and `test-strategy-mindmap`
     to plan tests for untested features;
   - the E2E skill of the repo's framework (`e2e-cypress`, `e2e-playwright`, `e2e-selenium`) when
     the plan keeps a few E2E smoke tests.

## Checklist

- [ ] Stack, runners and test folders discovered from the repo; non-test folders excluded
- [ ] Layer rule written down, with confidence, before any test was classified
- [ ] One counting unit for all layers, stated; mirrored runs counted once and recorded
- [ ] Active tests only; skipped and focused tests collected separately and disclosed
- [ ] Tests grouped by feature with one rollup map; unattributed and unknown counts reported
- [ ] Every shape, percentage and headline taken from the script, none computed by hand
- [ ] Risks (rule only in E2E, redundancy, permutations) presented as candidates to confirm
- [ ] Rebalancing rows tied to real files and ranked by payoff
- [ ] Executive part stands alone: no bare counts, each verdict explained in plain words
- [ ] Preview shown and confirmed before anything was written to the repo
- [ ] HTML generated by the script (or Markdown by hand with a note to the user)
- [ ] No secret copied from a test file into the inventory or the report
