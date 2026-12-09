# Manual fallback (no Python 3)

Use this only when `python3` is missing or the script cannot be found. Tell the user that you did,
because the numbers now depend on hand arithmetic. Write Markdown instead of HTML.

## 1. Counts per feature

For every feature, sum the active tests of each layer from your list:

```
U = unit, A = API/integration, E = E2E, N = U + A + E
```

Skipped tests are not added to U, A or E. Tests with layer `unknown` are listed apart. Percentages:
`pct(layer) = round(layer * 100 / N)`. If the three do not add up to 100, give the extra point to
the layer with the largest remainder.

## 2. Shape

Apply in this order and stop at the first match (the same order the script uses):

1. N = 0 and no unclassified tests: **Untested**. N = 0 with unclassified tests: **Unclassified**.
2. U = 0 and A = 0: **Hollow**.
3. E > U: **Inverted**.
4. E x 100 > 40 x N (or the repo's `top_heavy_share`): **Top-heavy**.
5. A > U: **Diamond**.
6. A redundancy finding exists for the feature: **Redundant**.
7. Otherwise **Healthy**.

Lights: Untested, Hollow, Inverted red. Top-heavy, Diamond, Redundant amber. Healthy green.
Unclassified grey. A `shared` feature is scored the same way but never sets the verdict.

## 3. Verdict

The worst light among the non-shared features. One sentence naming the mis-shaped features and
why a manager should care (slow feedback, flaky tests, costly refactors).

## 4. Markdown report

Use this order, with no bare counts in the first part:

```markdown
# Test pyramid by feature - <project>
<date> - <scope> - counted by <case|file>, active tests only - <K> skipped, not counted

**<verdict>**: <one sentence>

| Feature | Shape | Unit / API / E2E | What it means |
|---|---|---|---|

## Pyramids
<one text pyramid per feature, worst first>

## Where the suite is mis-shaped
<permutations, rules only in E2E, redundancy, skipped: candidates to confirm>

## Recommended rebalancing
| Priority | Feature | Move | Why | Effort |

## Technical appendix
Layer rule used and its confidence - per-feature counts and ratios - findings with file paths -
skipped and focused tests - attribution notes (unattributed, unknown, rollup map)
```

Text pyramid, bar width proportional to the count:

```
Checkout   Inverted (U:API:E2E = 2:0:14, reference 70:20:10)
  E2E  ##############  14   <- widest, should be thinnest
  API  .               0   <- missing middle
  Unit ##              2   <- base too thin
```

Write it to `<paths.reports>/test-pyramid-<YYYY-MM-DD>.md`, after the user confirmed the preview.
