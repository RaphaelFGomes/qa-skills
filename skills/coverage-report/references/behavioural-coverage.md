# Behavioural coverage and static mode

## Two kinds of coverage

1. **Line and branch coverage** is a number. A test runner with coverage switched on measures it
   while the tests run. It cannot be computed by reading code.
2. **Behavioural coverage** comes from E2E and acceptance suites. There is no line percentage. It
   means which features, endpoints and journeys have a passing scenario. Report a mapping, never a
   fabricated percentage.

## Behavioural E2E inventory

Enumerate each discovered E2E suite: files and scenarios per area (`describe` / `test` / `it`
blocks, `Scenario:` lines, test methods). In feature scope, grep the module keyword to find the
specs that exercise it. Cross-check any mindmap or test plan of expected scenarios: an expected
scenario with no matching spec is a behavioural gap, listed in `e2e_missing`. Put the inventory
in `e2e_inventory`. Do not collapse it into one number.

## Static mode (breadth, not depth)

Use it when the suites cannot run, when the user wants an instant "what has no test at all", or to
avoid a misleading percentage on a tiny denominator. It answers "at least one test versus zero".
A file touched by a test can still be barely covered, so it is never labelled a percentage.

Map each layer by the mechanism it really uses:

| Layer | Denominator | Counts as covered when |
|---|---|---|
| Unit | Source modules under the package source folder, minus tests, fixtures and generated code (mirror the runner's coverage exclude) | a test file imports, requires or includes the module, in the language's own syntax |
| Integration or API | Endpoints parsed from the framework's route or controller definitions into `METHOD /path` | a test exercises the path string or HTTP call. Map by route, not by import |
| Behavioural E2E | Features, journeys or endpoints in scope | a spec references the feature; in feature scope also compare with the expected scenarios |

Put the two lists in `static.layers[]` (`denominator` and `covered`); the script derives the
counts, the ratio and the untested list. Say every time:

- breadth is not depth;
- the mapping is heuristic: dynamic requires, dependency injection and barrel re-exports cause
  false "untested" results, so mark such a layer `confidence: "low"`.

When both a static map and a real run exist for the same scope, check they agree: the lowest
covered files in the run should overlap the areas the static map flags. A mismatch means one of
them is wrong, often a static false negative from dependency injection. Investigate first.

## Scopes

| Scope | Argument | Files kept |
|---|---|---|
| repo | none or `repo` | every package |
| package | a package name or path | that package |
| feature | `feature <id or path>` | source files for the requirement, module or path, plus the E2E specs that exercise them |
| diff | `diff` | files changed against the main branch (`git diff --name-only <main>...HEAD`, plus uncommitted work). Pass them to the parser with `--files-from` |

Detect the main branch with `git symbolic-ref refs/remotes/origin/HEAD`, else `main`, `master`,
`develop`.
