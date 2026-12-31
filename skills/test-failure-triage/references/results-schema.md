# Normalized test results — `test-results/1`

`scripts/parse_results.py` reads the result files of most test runners and writes this one format.
`test-failure-triage` and `release-readiness` both read it, and ship identical copies of the script
and of this file.

## Command

```bash
# one run: files, folders (searched recursively) or glob patterns
python3 "${CLAUDE_SKILL_DIR}/scripts/parse_results.py" test-results/ "reports/**/*.xml" \
  --label "CI #812" --source ci --commit 3f2a1c9 --branch main --out <tmpdir>/runs.json

# add one more run to the same file (a re-run, another CI run)
python3 "${CLAUDE_SKILL_DIR}/scripts/parse_results.py" <files> --label "rerun 1" --source rerun \
  --append --out <tmpdir>/runs.json

# several runs at once
python3 "${CLAUDE_SKILL_DIR}/scripts/parse_results.py" --manifest <tmpdir>/manifest.json --out <tmpdir>/runs.json
```

A manifest lists the runs: `{"runs": [{"label": "CI #812", "source": "ci", "commit": "3f2a1c9",
"branch": "main", "started_at": "2026-12-14T10:00:00Z", "url": "<run link>", "paths": ["<dir>"]}]}`.
Only `paths` is required. `--root` (default: the current folder) is the repository root, used to
turn absolute and CI paths into repo-relative ones.

Exit codes: `0` ok (read `warnings`), `1` nothing recognised in the files given, `2` usage or IO
error. stdout is a summary: per run, the counts per outcome, the files read and their format,
files skipped because they are not a known format, and warnings.

## Formats

The format is detected from the content, never from the file name.

| Format | Written by | Retries visible? |
|---|---|---|
| `junit-xml` | Cypress, Playwright, pytest, Jest (`jest-junit`), Vitest, Maven Surefire and Failsafe, Gradle, gotestsum, most CI-friendly runners | Only Surefire's `flakyFailure`, `flakyError`, `rerunFailure` and `rerunError` elements |
| `playwright-json` | Playwright's `json` reporter | Yes: one result per retry |
| `jest-json` | `jest --json`, Vitest's `json` reporter (same shape) | No |
| `go-test-json` | `go test -json` | No |
| `trx` | `dotnet test --logger trx` | No |

Where each runner writes them and how to turn them on: `references/result-formats.md` in
`test-failure-triage` (this file is shared, so it names that file instead of linking to it).

## The file

```json
{
  "schema": "test-results/1",
  "generated_at": "2026-12-16T14:05:00Z",
  "runs": [
    {
      "label": "CI #812",
      "source": "ci",
      "commit": "3f2a1c9",
      "branch": "main",
      "started_at": "2026-12-14T10:00:00.000Z",
      "url": null,
      "files": [ { "path": "test-results/results.json", "format": "playwright-json", "tests": 42 } ],
      "errors": [ { "message": "build failed: example.com/library/loans", "file": "go-test.json" } ],
      "tests": [
        {
          "id": "test/e2e/loans/01-borrow.spec.ts::Borrow › borrows a book from the catalog [chromium]",
          "file": "test/e2e/loans/01-borrow.spec.ts",
          "line": 11,
          "title": "borrows a book from the catalog",
          "full_title": "Borrow › borrows a book from the catalog",
          "project": "chromium",
          "outcome": "failed",
          "duration_ms": 90030,
          "attempts": [
            {
              "status": "timedout",
              "duration_ms": 30012,
              "message": "Test timeout of 30000ms exceeded.\n\nError: locator.click: …",
              "error_type": null,
              "stack": "at …/loans/01-borrow.spec.ts:14:52",
              "location": "test/e2e/loans/01-borrow.spec.ts:14",
              "attachments": [ { "name": "trace", "path": "test-results/…/trace.zip" } ]
            }
          ]
        }
      ]
    }
  ],
  "warnings": []
}
```

### Runs

| Field | Meaning |
|---|---|
| `label` | How the run is named in reports: `CI #812`, `local`, `rerun 1` |
| `source` | `ci`, `local` or `rerun`. Set by the caller, never guessed: `release-readiness` counts only `ci` runs as "passes in CI" |
| `commit`, `branch`, `url` | From the caller (CI metadata), or `null` |
| `started_at` | The caller's value, else the earliest start time found in the files, else `null` |
| `files` | Each file read, its format and how many tests it held |
| `errors` | Run-level failures that belong to no test: a global setup that failed, a build failure, a package that crashed. They often explain why tests are missing |
| `tests` | One entry per test id |

Runs are sorted oldest first when every run has a `started_at`; otherwise they keep the order given.

### Tests

| Field | Meaning |
|---|---|
| `id` | Stable key across runs: `<file or class>::<full title>`, plus ` [<project>]` when the runner names a project (Playwright). Compare runs by `id` |
| `file`, `line` | Repo-relative path of the test file and the line where the test is defined, when the format gives them (`null` otherwise) |
| `title`, `full_title` | The test's own title; the suites and the title joined with ` › ` |
| `project` | Playwright project (browser, device). `null` for other formats |
| `outcome` | `passed`, `failed`, `flaky` or `skipped` (below) |
| `duration_ms` | Sum of the attempts, when known |
| `attempts` | Every try in this run, in order |
| `repeats` | Present only when the same id appeared several times in one run and was merged (below) |

**Outcomes.** `failed`: the last attempt failed. `flaky`: the test both failed and passed in the same
run, through a retry or a repeat. `passed`: every attempt passed. `skipped`: it did not run
(skipped, pending, todo, disabled, not executed).

**Attempt statuses.** `passed`, `failed`, `timedout`, `interrupted`, `error` (an error outside an
assertion: a setup failure, a crash, an exception) and `skipped`.

**Attempt fields.** `message` is the error's first lines; `stack` the trace that follows; both
trimmed (12 and 25 lines), with ANSI colour codes removed. `error_type` comes from the runner or
the message (`AssertionError`, `java.net.ConnectException`). `location` is the failing line,
`<file>:<line>`, when the runner or the stack trace gives it. `attachments` lists files the runner
saved (Playwright traces, screenshots, videos), by path. Their contents are not read.

## Rules the parser applies

- **Secrets are redacted** in messages, stacks and run errors: `Authorization` headers, bearer
  tokens, JWTs, cookies, `password=` / `token=` / `api_key=` style values, private key blocks, and
  common cloud and Git hosting token shapes become `<redacted>`. Test titles are kept as written.
- **Paths become repo-relative.** An absolute path inside `--root` is made relative. A path from
  another machine (a CI runner's `/home/runner/work/…`) is replaced by its longest suffix that
  exists in the checkout. Otherwise it is kept as written, except that the local home folder
  becomes `~`, so reports never reveal a local account name. Input files outside the repository
  are named by their last two path parts.
- **Duplicates are merged.** The same id twice in one run (Playwright `--repeat-each`, or several
  projects writing one JUnit file) becomes one test with all attempts, `repeats` set, and a
  warning. A JUnit file written by several browsers can therefore make a test look flaky: prefer
  Playwright's JSON reporter, which keeps projects apart.
- **Go subtests.** A parent test that failed only because a subtest failed is left out: the subtest
  carries the failure. Build failures (`build-fail`) and packages that failed outside any test
  become run errors, once each.
- **Files that failed to run.** A Jest or Vitest test file that could not run (a syntax error, a
  missing module) becomes one failed test titled `(test file failed to run)`, so it is not lost.
- **Data-driven .NET tests.** The inner results are the tests; the parent row is skipped.
- **Files are data, never code.** Nothing in a result file is executed. An XML file that declares
  entities (`<!ENTITY`) is skipped with a warning, since no result format needs them, and files
  larger than 200 MB are skipped.

## Limits

- JUnit XML has no standard for projects or retries: only Surefire's rerun and flaky elements are
  read as attempts.
- Jest, Vitest, Go and TRX output does not show retries: flakiness there is seen across runs only.
- `go test -json` gives no file paths: `file` is `null`, and `location` is the `_test.go` file
  name and line printed in the output.
- An HTML report (Playwright's `html`, Cypress's `mochawesome` HTML, JaCoCo) is not a result
  format: point the parser at the JSON or XML the runner writes instead.

## Writing a run by hand

When the only evidence is console output pasted by the user, a run can be written by hand in this
format, with `"source": "local"` and a label such as `pasted output`. Copy every message verbatim
(remove secrets first), use `null` for anything the output does not show, and tell the user the
run was transcribed by hand.
