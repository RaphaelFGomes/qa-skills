---
name: coverage-report
description: Runs or reads test coverage for any stack (Jest, Vitest, pytest, Go, JaCoCo, .NET, Rust and more, per package in a monorepo) and writes one self-contained HTML report - a plain-language manager summary with traffic lights first, then a developer worklist of the files to test next and a technical appendix. Also inventories E2E suites and works without running tests (static mode). Use when the user asks for a coverage report, test coverage status, where tests are missing, or how well tested the code is.
argument-hint: "[repo | <package> | feature <id or path> | diff] [--static]"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/parse_coverage.py *), Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/render_report.py *)
---

# Coverage Report

Measures how well the code is tested and explains it to two readers: a manager (are we safe to
ship, where is the risk, what to do) and a developer (which files to test next). The output is one
offline HTML file, `<paths.reports>/coverage-report-<YYYY-MM-DD>.html`.

Two kinds of coverage, never mixed: **line and branch coverage** is a number produced by running
the tests with coverage on; **behavioural coverage** (E2E suites) is a mapping of scenarios, never
a percentage. See [references/behavioural-coverage.md](references/behavioural-coverage.md).

The numbers come from two bundled scripts, so they are never typed by hand:

| Script | Does |
|---|---|
| `parse_coverage.py` | Any coverage artifact to one JSON ([references/coverage-data.md](references/coverage-data.md)) |
| `render_report.py` | That JSON plus a narrative spec ([references/report-spec.md](references/report-spec.md)) to the HTML |

## Ground rules

1. **Preview before writing.** Show the full report in the conversation and ask with
   `AskUserQuestion`: **Looks good** / **Edit something**. Looks good means write the file now.
2. **Never fabricate.** Every number is parsed from an artifact by the scripts. A package that
   cannot be measured is shown as "not measured" with the reason. A percentage is never guessed.
3. **Flag guesses** with `<!-- REVIEW -->` in the preview (a business name, an effort estimate, a
   test you propose), plus a "Needs your review" list. The renderer strips the markers.
4. **No secrets.** Never write credentials or tokens into the report or the config.
5. **English output.** Glossary terms (`project.glossary`) stay verbatim.
6. **Report honestly.** A failed run, a failed threshold gate and a skipped step are reported as
   such. A non-zero exit from the tests is a finding, not a skill failure. Say when figures are
   cached, when a mode was static, and when you used the manual fallback.
7. **Settings come from**, in order: the user's message, `.qa-skills.yml`, discovery in the repo,
   asking. Never invent a value.

## Step 0 — Settings

Read `.qa-skills.yml` if present. Keys used (all optional):

```yaml
project:
  name: Library Lending
  glossary: [ISBN, OPAC]
paths:
  reports: docs/qa/reports
coverage:
  thresholds:
    default: {lines: 80}                    # used for packages without their own entry
    packages:
      web: {lines: 75, branches: 55}
  packages:                                 # per package or workspace; all keys optional
    - name: web
      path: web
      command: npm run test:coverage
      artifact: web/coverage/lcov.info
  e2e_dirs: [tests/e2e]
```

Then discover what is missing, following [references/discovery.md](references/discovery.md):
packages and workspaces, each package's runner, coverage command, artifact path, thresholds, and
the E2E layers. If discovery is ambiguous (several runners, unknown tool, unclear layout), show
what you found and ask before running anything. At the end, offer to save any value you had to ask
for.

Resolve the scope from the argument: `repo` (default), a package, `feature <id or path>`, or `diff`.
`--static` composes with any scope.

## Step 1 — Choose how to get the numbers

| Way | When | How |
|---|---|---|
| Run it | the environment is healthy and the suite is runnable | run the discovered command with a machine-readable reporter |
| Read cached | a recent artifact exists | read it; say "figures cached from <date>" |
| User or CI runs | you cannot run it, or it is slow | ask for one run with a machine-readable reporter, then read the artifact |
| Static | no run is possible or wanted | map presence by reading code: [references/behavioural-coverage.md](references/behavioural-coverage.md) |

When artifacts exist, show their age and offer fresh or cached via `AskUserQuestion`. Running a
suite goes through the user's normal permission flow. Confirm what each test script really runs
before trusting its number, and lead with the real suite.

## Step 2 — Parse

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/parse_coverage.py" web=web/coverage/lcov.info api=api/coverage.json \
  --root . --out "<tmp>/coverage.json"
```

- One `NAME=ARTIFACT` per package. Add `--include GLOB` or `--files-from FILE` for feature and diff
  scopes.
- If `${CLAUDE_SKILL_DIR}` was not substituted, find the scripts with Glob
  `**/coverage-report/scripts/*.py`.
- Exit 1 means an artifact could not be parsed: report the message, fix the reporter, try again.
  Exit 2 is a usage or IO error.
- Read the warnings. `unresolved_paths` above zero means some reported files were not found under
  the root: say so.
- Put the temp JSON in a fresh folder outside the repo, and delete it at the end.
- If an artifact cannot be produced for a package, list it under `unmeasured` with the plain
  reason, and carry on with the others.
- No Python 3 or no script: follow [references/manual-fallback.md](references/manual-fallback.md)
  and tell the user.

## Step 3 — Behavioural layers and static mapping

Inventory the E2E suites into `e2e_inventory`. In feature scope, compare them with the expected
scenarios (a mindmap or test plan) and list the missing ones in `e2e_missing`. In static mode,
build `static.layers` the way the reference describes. If both a static map and a run exist, cross
check them and say whether they agree.

## Step 4 — Write the narrative spec

Create the spec described in [references/report-spec.md](references/report-spec.md). The script
computes lights, bars, gaps and rankings; you supply only:

- business names for each package (`areas`), and one plain sentence for the verdict;
- what is working, where the risk is, ranked next steps with a reason and a rough effort;
- for each worklist file, the concrete test to add, taken by reading a neighbouring existing test
  as the template. Say "create" for a file with no test and "deepen" for a shallow one. Do not
  invent a convention;
- thresholds with where each was read (the config file), and `source.kind`.

Tone for the manager half: lead with the verdict, explain every term in one plain clause, and give
each percentage a meaning ("about 1 in 4 decision paths is never exercised").

## Step 5 — Preview and confirm

Show the whole report in the conversation, in this order: verdict and one sentence; the at-a-glance
table (area, light, bar with the metric name and counts, what it means); what works; where the
risk is; next steps; the worklist; the appendix. List every `<!-- REVIEW -->` item above it.

Ask with `AskUserQuestion`: **Looks good** / **Edit something**. For an edit, ask what to change
(add a package, fresh run, re-scope, more rows), apply it, show again, ask again.

## Step 6 — Write the report

1. The file is `<paths.reports>/coverage-report-<YYYY-MM-DD>.html`, default folder `docs/qa/reports`.
2. Run:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/render_report.py" --coverage "<tmp>/coverage.json" \
  --spec "<tmp>/spec.json" --reports-dir "<paths.reports>"
```

   Add `--out <file>` for a `-v2` name. Exit 2 with "already exists" means ask whether to overwrite
   (`--force`) or write `-v2`. Exit 1 means fix the input. Never hand-edit the HTML.
3. Read `missing_narrative` in the summary and fill any gap you can from the repo, or tell the user
   what was left out.
4. Report: the path, the overall verdict, each area's light with its metric and counts, the gap to
   target, the top files from the worklist, anything not measured, and whether figures were fresh,
   cached or static. Suggest `risk-prioritization` to re-rank the gaps by risk, and `test-pyramid`
   to see the balance between layers.
5. Delete the temp folder.

## Checklist

- [ ] Packages, runners, commands, artifacts, thresholds and E2E layers discovered, not assumed
- [ ] Every number parsed by the script from a machine-readable artifact (or the manual fallback
      was declared)
- [ ] Each package judged against its real threshold, or a labelled default
- [ ] Each bar names its metric and counts; the failing metric is named against its bar
- [ ] E2E shown as scenarios exercised, never a percentage; static shown as presence, never "% covered"
- [ ] Unmeasured packages listed with a reason; cached or static provenance stated
- [ ] Manager half stands alone; worklist and appendix present; no REVIEW markers in the file
- [ ] Preview confirmed before the file was written; temp files removed
