# test-pyramid

Find out whether each feature of your product is tested with a sensible mix of unit, API and E2E
tests, and where to rebalance. It measures the **shape** of the suite, not coverage percentages.

```
/qa:test-pyramid
/qa:test-pyramid Checkout
/qa:test-pyramid diff
```

(Installed by copying the folder instead of using the plugin? The command is `/test-pyramid`.)

## What you get

One self-contained HTML report, `docs/qa/reports/test-pyramid-<YYYY-MM-DD>.html`. It opens offline
from an email attachment. The first half is written for a manager or tech lead:

- a verdict banner and a plain-language summary;
- the whole suite drawn against the ideal shape;
- a table with one row per feature: its shape, unit / API / E2E counts, and what that means;
- a pyramid drawing per feature, with Download PNG and Download SVG;
- where the suite is mis-shaped, and a ranked rebalancing plan;
- a glossary of the terms.

The second half is a technical appendix for engineers: the layer rule used, per-feature counts and
ratios, every finding with file paths, skipped and focused tests, and the attribution notes.

## The questions it answers

| Shape | What it means |
|---|---|
| Healthy | Wide base of fast tests, thin top |
| Inverted | More E2E than unit tests: slow, flaky, costly |
| Hollow | Only E2E tests |
| Top-heavy | Too large a share of E2E |
| Diamond | More API/integration than unit tests |
| Redundant | One scenario checked at several layers |
| Untested | No active test at any layer |

It also flags:

- a **critical rule checked only through the UI**;
- the **same scenario at several layers** (redundancy);
- **permutation specs**: one E2E spec re-running a flow over dozens of inputs, often the biggest win;
- **skipped and focused tests**, which look like coverage and are not;
- **attribution gaps**: tests that belong to no feature, or whose layer could not be decided.

## How it works

1. **Discovers your stack.** Test runners, E2E tools, and how code maps to features, for any
   ecosystem (JavaScript, Python, JVM, .NET, Go, Ruby, PHP). It writes down the rule for each layer
   before classifying anything, and asks if the rule is ambiguous.
2. **Classifies every test** into unit, API/integration or E2E, and groups the tests by feature.
   Skipped tests are counted apart.
3. **Detects the risks** above.
4. **Computes the shapes with a bundled script**, so counts and verdicts are identical on every run.
5. **Shows a preview** in the conversation. You confirm or ask for edits. Only then is the report
   written.

It reads test code. It does not run your suite and needs no browser or database.

Layer and finding calls are heuristics from file locations, imports and test titles. The report
says so, shows its confidence, and presents findings as candidates for you to confirm.

## Configuration (optional)

Add any of these to `.qa-skills.yml`. Anything missing is discovered or asked once. See the
[configuration reference](../../docs/configuration.md).

```yaml
paths:
  reports: docs/qa/reports
pyramid:
  counting_unit: case             # case | file
  ideal: { unit: 70, api: 20, e2e: 10 }
  top_heavy_share: 40
  layers:
    unit: "Vitest files whose subject is one function or component, collaborators mocked"
    api: "pytest files under tests/integration using the in-process test client"
    e2e: "Playwright specs under e2e/"
  features:
    - name: Checkout
      critical: true
      paths: ["web/src/checkout/**", "api/app/checkout/**", "e2e/checkout/**"]
  exclude: ["e2e/pages/**"]
```

Pinning `pyramid.features` and `pyramid.layers` makes the report stable from run to run, and lets
you track one feature over time.

## Requirements

- Python 3.9 or later (standard library only) for the bundled script. Without it the skill falls
  back to a hand-written Markdown report and tells you.
- A repo with automated tests. No test run is needed.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| "feature ... is not in features[]" | A test names a feature that was not declared. The script suggests the closest name. Fix the inventory |
| Many tests "not attributed" | The feature mapping misses a folder. Add it to `pyramid.features` |
| A feature looks hollow but has unit tests | The E2E folder and the source modules use different names. Add a rollup map so both sides land in one feature |
| E2E count looks doubled | The same specs run against mocks and a live backend. Count them once and list the mirror under findings |
| Unit and API split looks arbitrary | They share one runner. The split is by what a test renders and mocks. Review the layer rule and confirm or correct it |
| Report shows 0 active tests but files exist | The files are fully skipped, or the folder holds helpers, not tests |

## Files

| Path | Purpose |
|---|---|
| `SKILL.md` | The instructions Claude follows |
| `references/inventory-schema.md` | The JSON the script reads |
| `references/classification-rules.md` | Layer rules, ecosystem hints, risk detection |
| `references/manual-fallback.md` | How to do the arithmetic without Python |
| `scripts/render_pyramid.py` | Validates the inventory, computes shapes, renders the HTML |
| `assets/template.html` | The report template |
