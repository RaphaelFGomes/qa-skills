# Manual fallback (no Python 3)

Use it only when `python3` is missing or the scripts cannot be found. Tell the user you did, and
that the numbers were summed by hand from the artifact and are less reliable than script output.

## Numbers

Reduce each artifact to totals and per-file counters. Never estimate; if a counter is not in the
artifact, leave the cell empty.

| Format | Total | Per file |
|---|---|---|
| lcov | sum `LH` and `LF` (lines), `BRH` and `BRF`, `FNH` and `FNF` | each `SF:` record |
| Istanbul summary | `.total.<metric>.covered` and `.total` | `[path].<metric>` |
| Cobertura | `lines-valid` and `lines-covered` on the root | `<class filename=...>` with its `<line hits=...>` |
| JaCoCo | sum `covered` and `missed` of each `<counter type="LINE">` | `<sourcefile>` counters |
| coverage.py | `.totals.covered_lines` and `.num_statements` | `.files[path].summary` |
| Go | last line of `go tool cover -func=cover.out` | roll the `-func` lines up by file |

Percentage is covered divided by total, truncated to two decimals.

## Report

Write the HTML by hand from `assets/template.html`: replace each `{{PLACEHOLDER}}` with the section
described below, keep all CSS and JS inline, and escape `<`, `>` and `&` in the JSON you place in
`{{DATA_JSON}}` as `\u003c`, `\u003e`, `\u0026`.

1. `HEADER`, `VERDICT`: title, scope, date, provenance, then one colour banner for the worst light.
2. `GLANCE`: table Area, Health, How well tested (metric name and counts), What it means.
3. `CHART`: optional; leave it empty when drawing the SVG by hand is not practical.
4. `EXECUTIVE`: working well, risks, next steps, glossary.
5. `WORKLIST`: gap to target (`ceil(total * T / 100) - covered`), hot-spot folder, files at 0%, files
   ranked by uncovered lines with the test to add.
6. `APPENDIX`: numeric table versus thresholds, files under threshold, E2E inventory.
7. `FOOTER`: scope, source and date, default thresholds, the light rule.

Save to `<paths.reports>/coverage-report-<YYYY-MM-DD>.html`.
