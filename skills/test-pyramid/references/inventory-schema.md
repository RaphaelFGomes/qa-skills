# Inventory schema

The agent writes one JSON file, the inventory. `scripts/render_pyramid.py` validates it, computes
every count, percentage and shape, and renders the HTML. The agent decides *what each test is*; the
script decides *what the numbers mean*.

```
python3 render_pyramid.py <inventory.json | -> [--out FILE.html] [--check]
```

- `--check` validates and prints the JSON summary, writing nothing (used for the preview).
- `-` reads the inventory from stdin (then `--out` is required unless `--check`).
- Exit codes: `0` ok (warnings possible), `1` validation errors, `2` usage or IO error.

## Top level

| Key | Type | Required | Meaning |
|---|---|---|---|
| `version` | number | no | Schema version, currently `1` |
| `project` | string | no | Name shown in the title (default "this repo") |
| `date` | `YYYY-MM-DD` | no | Report date (default: today) |
| `scope` | `"repo"` \| `"feature"` \| `"diff"` or `{type, label, base}` | no | What was analysed; `base` names the branch compared with |
| `counting_unit` | `"case"` \| `"file"` | no | Default `case`. With `file`, each file counts as one |
| `ideal` | `{unit, api, e2e}` | no | Reference shape in percent. Default 70 / 20 / 10. Scaled to 100 with a warning |
| `top_heavy_share` | number 1-99 | no | A feature above this % of E2E is top-heavy. Default 40 |
| `layer_rule` | object | recommended | See below. Missing: a warning, and the report cannot say how layers were decided |
| `summary` | string[] | no | Two to four plain-language sentences for the report banner |
| `features` | object[] | yes (may be empty) | See below |
| `tests` | object[] | yes | See below |
| `findings` | object | no | See below |
| `rebalancing` | object[] | no | Ranked plan, see below |
| `attribution_notes` | string[] | no | The rollup map and other blind spots, in words |

## `layer_rule`

```json
{
  "unit": "Files whose subject is one function or component, collaborators mocked.",
  "api": "Tests that call the app in-process with a real database, or render a whole screen with a mock server.",
  "e2e": "Specs that drive the browser through the page fixture.",
  "confidence": "medium",
  "notes": ["Unit and API tests share one runner: the split is by what a test renders and mocks."]
}
```

`confidence` is `high`, `medium` or `low`. Each layer text is a sentence in the repo's own words.

## `features[]`

| Key | Type | Meaning |
|---|---|---|
| `name` | string, required | Unique (case-insensitive). `Unattributed` is reserved |
| `kind` | `"feature"` \| `"shared"` | `shared` is infrastructure (utilities, design-system atoms). Unit-only is healthy there and it does not set the verdict |
| `critical` | boolean | Ranks the feature first among equal shapes |
| `paths` | string[] | The globs that map to it (shown in the appendix) |
| `note` | string | Why the grouping is what it is (for example a folder rolled up) |
| `baseline` | `{unit, api, e2e}` | Counts before the change, for `diff` scope. The report shows the shape change |

## `tests[]`

One entry per test file (or per group of files that share all fields).

| Key | Type | Meaning |
|---|---|---|
| `file` | string, required | Path as it appears in the repo |
| `feature` | string \| `null` | A name from `features[]`, or `null` when it cannot be attributed |
| `layer` | `"unit"` \| `"api"` \| `"e2e"` \| `"unknown"`, required | The layer from the written rule |
| `cases` | integer >= 0 | Active tests. Required when `counting_unit` is `case` |
| `skipped` | integer >= 0 | Written but disabled tests. Not counted in the layers |
| `only` | boolean | The file has a focus marker (`.only`) |
| `confidence` | `high` \| `medium` \| `low` | Default `high`. A feature's layer split is rated by its weakest files |
| `note` | string | Why this call, how a data-driven count was derived |

With `counting_unit: "file"`, a file counts as one active unit when `cases` > 0 (or omitted) and
as one skipped unit when `cases` is 0 and `skipped` > 0.

## `findings`

All four lists are optional. Feature names must exist in `features[]`.

```json
{
  "permutations": [
    {"feature": "Catalog search", "spec": "e2e/catalog/filter.spec.ts", "cases": 64,
     "logic": "web/src/catalog/filters/buildQuery.ts", "logic_has_unit_test": false}
  ],
  "rule_only_in_e2e": [
    {"feature": "Fines", "rule": "A late fee never exceeds the replacement price",
     "source": "api/app/fines/rules.py", "e2e": ["e2e/fines/pay.spec.ts > caps the late fee"]}
  ],
  "redundancy": [
    {"feature": "Loans", "scenario": "A member cannot borrow past the loan limit",
     "layers": {"unit": ["..."], "api": ["..."], "e2e": ["..."]}, "keep": "api", "note": "..."}
  ],
  "mirrored": [
    {"description": "e2e/live re-runs e2e/mocked against a live backend", "scenarios": 108,
     "counted": "once, from e2e/mocked"}
  ]
}
```

- `permutations[].cases` should not exceed the feature's active E2E (a warning otherwise).
- A `redundancy` entry needs tests at two or more layers. `layers` keys are `unit`, `api`, `e2e`.
  `keep` is the layer to keep. A feature that is otherwise balanced becomes `redundant`.
- `rule_only_in_e2e` adds a flag. It does not change the shape.

## `rebalancing[]`

| Key | Meaning |
|---|---|
| `priority` | Whole number, 1 is first (default: list order) |
| `feature` | A name from `features[]`, or `null` for a repo-wide move |
| `move` | Required. What to do, naming real files |
| `why` | What it buys the team |
| `effort` | `S`, `M` or `L`: a rough estimate |
| `files` | Real paths involved |

## What the script computes

Shapes are decided in this order, first match wins (U = unit, A = API, E = E2E, N = U + A + E):

| Shape | Rule | Light |
|---|---|---|
| Untested | N = 0 and nothing unclassified | red |
| Unclassified | N = 0 but some tests have `layer: unknown` | grey |
| Hollow | U = 0 and A = 0 (only E2E) | red |
| Inverted | E > U | red |
| Top-heavy | E is more than `top_heavy_share` % of N | amber |
| Diamond | A > U | amber |
| Redundant | balanced, but a `redundancy` finding exists | amber |
| Healthy | none of the above | green |

The headline takes the worst light among features (shared buckets are scored but never set the
verdict). It also decides whether the Skipped column appears (skips of 5% or more of active tests,
or any feature flagged at 20% or more).

## Minimal valid inventory

```json
{
  "project": "Library app",
  "date": "2026-01-15",
  "counting_unit": "case",
  "features": [{"name": "Loans"}],
  "tests": [
    {"file": "tests/unit/test_due_date.py", "feature": "Loans", "layer": "unit", "cases": 6},
    {"file": "tests/e2e/borrow.spec.ts", "feature": "Loans", "layer": "e2e", "cases": 2}
  ]
}
```
