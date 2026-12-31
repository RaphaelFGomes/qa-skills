---
name: release-readiness
description: Checks a requirement, or a release made of several requirements, against the team's QA Definition of Done, using the evidence the other QA skills already produce - the test-strategy mindmap, automated results from CI and local runs, manual results from the test-management tool, defects from the tracker, performance and coverage reports, and the stakeholder sign-off. Traces every mindmap case to its automated tests or manual result, marks each checklist item met, not met, no evidence, not applicable or waived, and writes a one-page readiness report (offline HTML and Markdown) with a traceability matrix. Missing evidence is shown as missing, never assumed met, and the release decision is left to the stakeholder. Read-only towards CI, trackers and test-management tools. Use when the user asks whether a requirement or a release is ready, wants a Definition of Done check, a release readiness report, a test summary or test completion report, go/no-go evidence, or a requirements traceability matrix.
argument-hint: "<requirement ID> | release <name> <requirement IDs>"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/readiness.py *), Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/parse_results.py *)
---

# Release Readiness

Before a release someone asks "is it ready?", and the answer is scattered: the mindmap lists the
cases, CI holds the automated results, the test-management tool holds the manual ones, the tracker
holds the bugs, and the performance and coverage reports sit in a folder. This skill gathers that
evidence for one requirement, or for every requirement of a release, checks it against the team's
QA Definition of Done, and writes a one-page report with a traceability matrix: each case, the
tests that prove it, and its latest result.

It answers "what does the evidence say?", never "should we ship?". The verdict is **Ready per the
Definition of Done**, **Not ready** or **Incomplete evidence**, and the release decision belongs to
the stakeholder. It reads: it never runs the suite, re-runs CI, or changes anything in the tracker
or the test-management tool.

The agent gathers the evidence and traces cases to tests. A bundled script parses the mindmap,
matches the evidence to the cases and computes every status and verdict, so the same evidence
always gives the same report. The evidence file:
[references/evidence-schema.md](references/evidence-schema.md). The checklist and the rule behind
each status: [references/dod-checks.md](references/dod-checks.md).

## Ground rules

1. **Preview before writing.** Nothing is written into the repo until the user confirms the
   preview. Scratch files (downloaded results, `runs.json`, the evidence file) go to the system
   temp directory.
2. **Never fabricate.** Every status comes from evidence you read: a file, a command's output, a
   tool's answer, or the user's own statement recorded with who said it and when. Evidence you
   cannot find is **No evidence**, never assumed met. A bug is re-tested only when something
   records the re-test.
3. **Flag guesses.** A trace you are not sure of gets `confidence: medium` or `low`. In the
   preview, anything inferred gets `<!-- REVIEW -->` and a line in "Needs your review". Markers
   never reach the saved files.
4. **Never decide the release.** Report the evidence against the checklist. Never write go,
   no-go, ship or approve: the decision belongs to the stakeholder, and the report says so.
5. **Read-only outside the repo.** Never create, edit, comment on, transition or close anything in
   the tracker, CI or the test-management tool. Never re-run a pipeline or the test suite: read the
   results that exist, and say so when they are missing.
6. **No secrets.** Use the user's existing CLI login or MCP session, or the environment variable
   named by `test_management.token_env`. Never ask for a token, print one or write one to disk.
   Bug bodies and test output can hold credentials: never copy one into the evidence or the report.
7. **Old evidence is shown, not hidden.** Evidence older than `readiness.max_evidence_age_days` is
   flagged stale. It still counts; the reader decides whether to refresh it.
8. **English output.** Glossary terms (`project.glossary`) stay verbatim.
9. **Settings come from**, in order: the user's message, `.qa-skills.yml`, discovery in the repo,
   asking the user. Never invent a value.

## Step 0 — Settings

Read `.qa-skills.yml` if it exists. Keys this skill uses (all optional):

```yaml
project:
  name: Demo Library              # report header
  glossary: [Hold shelf]          # kept verbatim
paths:
  artifacts: docs/qa              # mindmaps and per-requirement reports: <artifacts>/<slug>/
  reports: docs/qa/reports        # release reports; also where perf and coverage reports are found
test_results:                     # shared with test-failure-triage
  paths: [test-results/results.json, "**/junit*.xml"]   # local result files
  ci_workflow: e2e.yml            # the GitHub Actions workflow that runs the suite
  ci_artifact: test-results       # its artifacts holding the result files: a name, a glob or a list
readiness:
  dod:                            # replaces the default checklist, in this order
    - cases-executed
    - automation-traced
    - specs-green
    - defects-closed
    - { id: security-review, text: "The security review is recorded", check: manual }
  blocking_severities: [Critical, Major]   # default: the first two of bug_report.severity
  max_evidence_age_days: 14
```

It also reads `tracker.*` (where the bugs are and how to reach them: `mcp`, `cli` or `manual`),
`bug_report.severity` (the severity scale) and `test_management.*` (the tool holding manual
results, and `include`: the tags in scope, by default every tag except `[UNIT]`).

Without `readiness.dod`, the checklist is the QA Definition of Done of the process, plus two
Definition of Ready items that still matter at release time (open questions answered, cases
signed off). The ids and their rules are in [references/dod-checks.md](references/dod-checks.md).

Resolve the scope from the message:

| Scope | Argument | What it covers |
|---|---|---|
| Requirement | one ID, for example `LIB-12` | One requirement; its report goes to its artifacts folder |
| Release | `release <name>` and its requirement IDs | Each requirement, plus a release verdict: the worst of them |

For a release given without its IDs, ask for them, or for the milestone, label or query that finds
them in the tracker, and show the list before gathering anything. The slug is the lowercase
requirement ID, or a short kebab-case title when there is no ID.

Use today's date from the session as `generated_at`; if you do not know it, ask. Anything you had
to ask, offer to save to `.qa-skills.yml` at the end of the run.

## Step 1 — Gather the evidence

Do this per requirement, and note where each piece came from: the report cites it.

1. **Mindmap.** `<paths.artifacts>/<slug>/<slug>-mindmap.txt`, written by test-strategy-mindmap.
   List its cases:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/readiness.py" cases "<artifacts>/<slug>/<slug>-mindmap.txt"
   ```

   Cases are numbered `#1..#n` in mindmap order, and the evidence file uses those numbers. The
   output also lists the open questions and says whether a Non-functional item is about
   performance. When `test_management.include` is set, pass it as `--include` (for example
   `--include E2E,API,MANUAL`); the default is every tag except `UNIT`.
   - If `${CLAUDE_SKILL_DIR}` was not substituted, find the script with Glob
     `**/release-readiness/scripts/readiness.py`.
   - Only an `.html` or `.mm` mindmap: ask for the `.txt`, which test-strategy-mindmap writes next
     to them. No mindmap at all: say so. Every item that needs the cases becomes No evidence;
     suggest `test-strategy-mindmap`.
2. **Automated results.** Normalise every run into one file with the bundled parser. Formats,
   options and the output: [references/results-schema.md](references/results-schema.md).
   - **CI on GitHub Actions.** Find the latest completed run of the workflow on the branch being
     released, then download and parse its results:

     ```bash
     gh run list --workflow <ci_workflow> --branch <branch> --status completed --limit 5 --json databaseId,number,headSha,conclusion,createdAt,url
     gh run download <databaseId> --name <name> --pattern "<glob>" --dir <tmpdir>/ci-<databaseId>
     python3 "${CLAUDE_SKILL_DIR}/scripts/parse_results.py" <tmpdir>/ci-<databaseId> --source ci --label "CI #<number>" --commit <headSha> --branch <branch> --url <url> --started-at <createdAt> --out <tmpdir>/runs.json
     ```

     Give `--name` once per artifact name in `ci_artifact`, and `--pattern` once per glob
     (`test-results-*` for one artifact per shard). Several artifacts land in a subfolder each,
     and the parser reads the folder recursively, so they are one run. A failed pipeline still has
     results: parse them. Other CI systems: ask the user for the run's result files (or its link
     and artifact names); never guess them.
   - **Local runs.** The files in `test_results.paths`, or the ones the user names, added to the
     same file with `--source local --label local --append --out <tmpdir>/runs.json`.
   - Only runs parsed with `--source ci` count as "passes in CI": use it for real CI runs only.
     Give every run its `--started-at`, so runs sort oldest first and "latest" means latest.
   - No result files anywhere: say so. The automated items become No evidence. Do not run the
     suite to make some.
3. **Manual results.** From the test-management tool (`test_management.*`): its MCP server or API,
   read-only, when configured; an export the user gives (CSV, JSON); or the user's statement. Keep
   each status as the tool writes it (`Passed`, `Untested`, `Blocked`, `N/A`): the script knows the
   vocabulary of the common tools. Match results to cases by **title**: a suite exported by
   test-suite-export numbers its cases by position after leaving tags out (usually `[UNIT]`), so
   its numbers are not the mindmap's. Record each result's date, and the bug linked to a failure.
4. **Defects.** Query the tracker for the bugs of this requirement, read-only, as
   [references/tracker-queries.md](references/tracker-queries.md) explains. Propose the query, run
   it after the user confirms, and record it verbatim with the date. Per bug: id, title, link,
   open or closed, severity (from the `SEVERITY` section bug-report writes, a label or a field;
   unknown when nothing says), and `retested` only when something records the re-test. A bug that
   bug-report saved but nobody filed (`Not filed yet`) goes in too, as `unfiled`.
5. **Performance.** The newest perf-k6, perf-locust or perf-ui report in `<paths.reports>` that
   covers this requirement. Quote its verdict and headline as written, and map the verdict to
   `pass`, `warn` or `fail` as [references/dod-checks.md](references/dod-checks.md#perf-checked)
   explains. List the cases it measured in `cases`: its verdict is their recorded result. A report
   that judged nothing (no SLO, no budget) is not evidence: leave it out and say why.
6. **Coverage.** The coverage-report for the change, ideally its `diff` scope, which compares the
   changed files with the threshold. A gate below its bar ("At risk") is `fail`; a passing gate
   is `pass`; "Not measured" is no coverage evidence.
7. **Sign-off and the team's own items.** The stakeholder's sign-off of the test cases: who, when,
   and a link when there is one (a tracker comment, a meeting note). Ask the user when you cannot
   find it. Checklist items with `check: manual` need the team's confirmation the same way:
   status, who, when.

Waivers and "does not apply" come only from the user, each with its reason; a waiver also needs
who approved it and when. They are shown in the report, never counted as met.

## Step 2 — Trace cases to tests

Every `[E2E]` and `[API]` case needs its automated tests, or the reason it is not automated.

1. Get candidates from the results:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/readiness.py" suggest "<mindmap.txt>" "<tmpdir>/runs.json" --tags E2E,API --top 3
   ```

   Candidates are word-overlap guesses, never a trace. Without results, search the spec folders
   (`e2e.specs_dir`, `api.specs_dir`, or what you discover) with Grep for the case's distinctive
   words instead.
2. **Confirm each match by reading the spec**: it must drive the case's flow and assert its
   expected results. Record the test ids exactly as `runs.json` writes them (drop the
   ` [project]` suffix to match the test in every project), the `basis` (how you confirmed it)
   and a `confidence`: `high` when the spec asserts the expected results, `medium` when it covers
   the flow but not every outcome, `low` when only the title matches.
3. A case no test proves: ask the user. Either it is not automated on purpose (record
   `not_automated` with their reason, such as "measured by the load test" or "needs a physical
   device"), or the automation is missing (leave it untraced: the checklist will say so).
4. `[E2E-COSTLY]` and `[MANUAL]` cases usually have manual results; trace them too when a test
   exists. A failed case or test needs its bug: put the bug's id on the manual result or the trace
   entry.

## Step 3 — Build the evidence file and compute

1. Write `<tmpdir>/readiness-<slug>/evidence.json` (a release: `readiness-<release-slug>/`) as
   [references/evidence-schema.md](references/evidence-schema.md) describes. Paths inside it are
   relative to the repo root. Put the Step 0 values in `settings` (with `test_management.include`,
   when set, as `include_tags`) and the checklist in `dod` (leave `dod` out for the default
   checklist). When only `bug_report.severity` is configured, use its first two values as
   `blocking_severities`.
2. Validate and compute:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/readiness.py" build "<tmpdir>/readiness-<slug>/evidence.json" --root "<repo root>" --check
   ```

   It prints the summary (verdict, each item's status, blockers, missing and stale evidence,
   review items, warnings) and writes nothing.
   - **Exit 1**: the evidence has errors, such as an unknown case number, a trace with neither
     tests nor a reason, or a waiver without who approved it. Fix the file and run again.
   - **Warnings** are part of the result: a traced test missing from the results, a manual result
     whose title matches no case, a bug linked from a case but absent from the defect list. Fix
     what is a mistake; show the rest in the preview.
   - **No Python 3, or the script cannot be found**: apply the rules by hand with
     [references/manual-fallback.md](references/manual-fallback.md), write the Markdown report
     only, and tell the user you did.
3. **Never set a status by hand.** Take every status, verdict and sentence from the script. If one
   looks wrong, the evidence is wrong or incomplete: fix the evidence.

## Step 4 — Preview and confirm

Show the result in the conversation, in the script's words:

````
## Readiness — <title> (evidence collected <date>)

**<verdict label>**: <the script's sentences>
The release decision belongs to the stakeholder.

| # | Checklist item | Status | Evidence | Why |
|---|---|---|---|---|
| 1 | The test suite exists, and every case has a recorded result. | Met | Manual results; CI #812 | all 8 cases in scope have a recorded result |

Traceability: <n> cases in scope, <n> with a recorded result; <n> automated, <n> listed as not
automated, <n> measured by a performance report. Cases without a result: <#n, ...>.
Defects: <open blocking bugs>, <closed bugs and their re-test>, <bugs not filed>, <bugs without
severity>.

Needs your review:
- <medium- and low-confidence traces, unknown statuses, bugs without severity, stale evidence,
  REVIEW items>

Warnings: <the script's warnings>
````

For a release, start with one row per requirement (verdict and first blocker), then each
requirement as above.

Then ask with `AskUserQuestion`:

- **Looks good**: go to Step 5 straight away. Confirming means "write the report". Never wait for
  a separate save request.
- **Edit something**: ask what to change (a trace, a result, a waiver, an item that does not
  apply, the scope). Change the evidence file, run `--check` again, show the preview again, ask
  again.

## Step 5 — Write the report

1. **Paths.** A requirement: `<paths.artifacts>/<slug>/<slug>-readiness.html` and `.md`, default
   folder `docs/qa/<slug>/`. A release: `<paths.reports>/release-readiness-<YYYY-MM-DD>.html` and
   `.md`, default folder `docs/qa/reports/`. If a file exists, ask whether to overwrite it or
   write `-v2`.
2. **Render**:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/readiness.py" build "<tmpdir>/readiness-<slug>/evidence.json" --root "<repo root>" --html "<folder>/<slug>-readiness.html" --md "<folder>/<slug>-readiness.md"
   ```

   The HTML is one self-contained file that opens offline: the verdict, a chart of the checklist
   statuses (Download PNG and SVG), the checklist with its evidence, the traceability matrix,
   defects, performance and coverage, and an appendix with the settings, review items and
   warnings. The Markdown carries the same content for a pull request or a wiki. Never edit the
   generated files: fix the evidence and run again.
3. **Offer the evidence file.** Ask whether to keep it next to the report as
   `<slug>-readiness-evidence.json`, so the next run can start from it. Copy it only when the user
   says yes.
4. **Report back**: the paths, the verdict, what blocks it, what evidence is missing, what is
   stale, and the warnings. Then suggest next steps for what the report found:
   - `test-failure-triage` for traced tests that failed, or passed only on retry, in CI;
   - `bug-report` for a failed case with no bug;
   - `test-suite-export` when the suite is not in the test-management tool yet;
   - `coverage-report diff` when coverage evidence is missing;
   - `perf-k6`, `perf-locust` or `perf-ui` when the mindmap has a performance item and no report;
   - the repo's E2E or API skill (`e2e-playwright`, `api-cypress` and the others) for cases
     neither automated nor listed as not automated;
   - `test-strategy-mindmap` to write the answers to the open questions into the mindmap.

## Checklist

- [ ] Scope resolved: one requirement, or a release with its list of requirements confirmed
- [ ] Mindmap read from its `.txt`; cases numbered by the script
- [ ] Results normalised with the parser; only real CI runs marked `ci`; every run dated
- [ ] Manual results matched by title, statuses kept as the tool writes them
- [ ] Defect query proposed, confirmed and recorded verbatim with its date; bugs saved but never
      filed recorded as `unfiled`
- [ ] Severity and re-test taken from the tracker or a record, never guessed
- [ ] Performance and coverage verdicts quoted from their reports, with their dates; the cases each
      performance report measured listed in its `cases`
- [ ] Sign-off, manual items, waivers and "does not apply" recorded with who and when
- [ ] Every `[E2E]` and `[API]` case traced after reading its spec, or listed as not automated
      with the user's reason
- [ ] Every status, verdict and sentence taken from the script; none set by hand
- [ ] Stale evidence and the script's warnings shown, not hidden
- [ ] Preview shown and confirmed before anything was written to the repo
- [ ] Nothing created or changed in the tracker, CI or test-management tool; no secret copied
- [ ] HTML and Markdown generated by the script (or Markdown by hand, with a note to the user)
