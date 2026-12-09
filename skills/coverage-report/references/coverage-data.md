# Normalised coverage data (`qa-coverage/1`)

`scripts/parse_coverage.py` reduces any supported artifact to this one JSON document. The report
renderer and the `risk-prioritization` skill both read it. Never edit it by hand: fix the input and
run the parser again.

## Supported artifacts

| Format value | File | Typical producer |
|---|---|---|
| `lcov` | `lcov.info` | Jest and Vitest (`lcov` reporter), nyc, c8, Node test runner, cargo-llvm-cov, pytest-cov |
| `cobertura` | `cobertura.xml`, `coverage.cobertura.xml`, `coverage.xml` | coverlet (.NET), coverage.py `xml`, many CI tools |
| `jacoco` | `jacoco.xml` | JaCoCo (Maven, Gradle) |
| `istanbul-summary` | `coverage-summary.json` | Istanbul `json-summary` reporter |
| `istanbul-final` | `coverage-final.json` | Istanbul `json` reporter (has line numbers) |
| `coveragepy` | `coverage.json` | coverage.py `json`, pytest-cov `json` |
| `go` | `cover.out` | `go test -coverprofile` |

Formats are auto-detected. Clover XML is rejected with a message asking for lcov or Cobertura.

## Document

```json
{
  "schema": "qa-coverage/1",
  "generated_at": "2026-12-09T09:00:00Z",
  "packages": [
    {
      "name": "web",
      "artifact": "web/coverage/lcov.info",
      "format": "lcov",
      "artifact_modified": "2026-12-08T22:30:14Z",
      "metrics": ["lines", "branches", "functions"],
      "totals": {
        "lines": {"covered": 22, "total": 44, "pct": 50.0},
        "branches": {"covered": 10, "total": 26, "pct": 38.46}
      },
      "files": [
        {
          "path": "web/src/loans/fees.js",
          "lines": {"covered": 7, "total": 13, "pct": 53.84},
          "branches": {"covered": 3, "total": 8, "pct": 37.5},
          "uncovered_lines": [10, 16, 17]
        }
      ],
      "unresolved_paths": 0
    }
  ],
  "warnings": []
}
```

| Field | Meaning |
|---|---|
| `packages[].name` | The `NAME=` given on the command line, else the folder above the tool's output folder |
| `packages[].totals` | Sums of the per-file counters, per metric. Metrics a tool does not report are absent |
| `pct` | `covered / total`, **truncated** (never rounded up) to two decimals. `null` when `total` is 0 |
| `files[].path` | Relative to `--root`, forward slashes. Resolved from the path the tool reported (CI absolute paths, source roots, Go module paths, JaCoCo package paths) |
| `files[].reported_path` | Present when the path was rewritten |
| `files[].resolved` | `false` when the file was not found under the root; the path is kept as reported |
| `files[].uncovered_lines` | Present when the format carries line detail (lcov, Cobertura, JaCoCo, coverage.py, Go, `coverage-final.json`). Absent for `coverage-summary.json` |
| `reported_total_pct` | coverage.py only: the tool's own total, kept for cross-checking |
| `unresolved_paths` | How many reported files could not be found under the root |

Metrics: `lines`, `branches`, `functions`, `statements` (Istanbul and Go), `instructions` (JaCoCo).
The "primary" metric of a file, used to rank gaps, is `lines`, else `statements`, else
`instructions`.

## Using it from another skill or script

A gap is a file whose primary metric has `total > covered`. Its size is `total - covered` and its
percentage is `pct`. The `largest_gaps` list in the parser's stdout summary is that ranking,
largest first.

## Gap list from another source

`risk-prioritization` also accepts a plain list when no artifact exists. Each item needs `path`,
`uncovered` (a count) and `pct`. The items must come from a real report, never from memory.
