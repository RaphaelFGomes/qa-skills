---
name: test-failure-triage
description: Triages failed automated tests from a CI or local run. Reads the result files the test runner already wrote (JUnit XML from any stack, Playwright JSON, Jest or Vitest JSON, go test -json, .NET TRX), groups failures that share one cause, finds tests that are flaky across runs, and decides for each group whether it is a probable app bug, a test problem, an environment problem, or still needs investigation, with the evidence behind every call. Writes a self-contained HTML report that says what to do next - bugs to file with bug-report, tests to fix, re-runs, owners to ask. It never files bugs, edits tests or re-runs a pipeline on its own. Use when CI is red and the user asks why, wants to triage or sort test failures, asks which failures are real bugs, wants to find flaky tests, or asks what broke the nightly run.
argument-hint: "[<results file or folder> | ci [<run id or URL>] | flaky]"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/parse_results.py *), Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/triage.py *)
---

# Test Failure Triage

A red pipeline mixes failures with different causes: a real regression, a selector that broke when
a label changed, a database that was down, a test that fails one run in ten. Filing them all as
bugs floods the tracker. Writing them all off as noise lets regressions through. This skill sorts
them:

> For every failure in the latest run: what caused it, how sure are we, and who does what next?

It reads the result files the runner already wrote. It does not need the suite to run again, and
it never re-runs anything without the user's go-ahead.

Two bundled scripts do the deterministic part. `parse_results.py` reads the runner formats into one
shape. `triage.py` groups failures by signature, measures stability across runs, computes the
counts and the headline, and draws the report. The agent does the part that needs judgment: it
reads the test, the requirement and the recent changes, and decides each group's category from
that evidence. The script's hint comes from the error text alone. It is a starting point, never
the verdict.

- [references/result-formats.md](references/result-formats.md): where each runner writes results,
  how to turn them on, how to re-run one test;
- [references/results-schema.md](references/results-schema.md): the normalized results;
- [references/classification-rules.md](references/classification-rules.md): categories, evidence,
  confidence, stability, signatures, hints, the investigation playbook, causes of flaky tests;
- [references/triage-schema.md](references/triage-schema.md): `triage.json` and the decision format;
- [references/ci-runs.md](references/ci-runs.md): reading results from CI runs;
- [references/manual-fallback.md](references/manual-fallback.md): working without Python.

## Ground rules

1. **Preview before writing.** Nothing is written into the repo until the user confirms the
   preview. Scratch files (downloaded artifacts, `runs.json`, `triage.json`) go to the system temp
   directory.
2. **Never fabricate.** Every test, count, message and history comes from a result file. Every
   evidence line names what was read: a file and line, a commit, a requirement, an artifact. When
   the evidence does not settle a group, its category is `unknown`, with the action that would
   settle it.
3. **A hint is not a verdict.** The error text alone never decides a category. A failed assertion
   can be a bug or an outdated test. A timeout can be a slow app or a missing wait. Read before
   deciding.
4. **Flag guesses.** Each decision carries a confidence. In the preview, every low-confidence
   decision and every overruled hint gets `<!-- REVIEW -->` and a line in "Needs your review".
   Markers never reach the saved file.
5. **Hand off, never act.** The skill does not file bugs, edit or quarantine tests, re-run CI jobs
   or change pipelines. It lists what to do and which skill does it. A local re-run of a failing
   test needs the user's go-ahead (Step 4).
6. **Say what was read.** Name the runs and files, how old the results are, which formats could
   not show retries, and any run-level error that stopped tests before they ran.
7. **No secrets.** Messages, logs and traces can hold tokens, cookies and passwords. The parser
   redacts common shapes. Never copy a secret into the report anyway, and never quote a trace's
   contents. CI access uses the user's existing CLI login: never ask for a token.
8. **English output.** Glossary terms (`project.glossary`) stay verbatim.
9. **Settings come from**, in order: the user's message, `.qa-skills.yml`, discovery in the repo,
   asking the user. Never invent a value.

Commands other than the two scripts (`git`, `gh`, the test runner) go through the user's normal
permission flow.

## Step 0 — Settings

Read `.qa-skills.yml` if it exists. Keys this skill uses (all optional):

```yaml
project:
  name: Library app               # report title
  glossary: [ISBN]                # kept verbatim
paths:
  requirements: docs/requirements # where to read what a test is supposed to check
  reports: docs/qa/reports        # the HTML goes to <reports>/test-failure-triage-<YYYY-MM-DD>.html
test_results:
  paths: [test-results/results.json, "**/junit*.xml"]   # result files or folders (globs)
  ci_workflow: e2e.yml            # GitHub Actions workflow whose runs hold the results
  ci_artifact: test-results       # the artifacts holding the result files: a name, a glob or a list
triage:
  history: 10                     # past CI runs to read when checking flakiness (1-50)
e2e:
  run_command: npx --no-install playwright test   # only for a re-run the user approves
api:
  run_command: npx --no-install playwright test --project=api
environments:                     # to name the environment a failing host belongs to
  - { name: STAGING, url: https://staging.example.com }
```

Resolve the scope from the message:

| Scope | Argument | What it reads |
|---|---|---|
| Latest results (default) | none | The newest result files in the repo, or the latest CI run when there are none |
| Files | a file, folder or glob | Those files, as one run |
| CI | `ci`, optionally a run ID or URL | That CI run (default: the latest), plus up to `triage.history` earlier runs of the same workflow and branch |
| Flaky | `flaky` | The last `triage.history` CI runs (default 10), to rank tests by stability |

One run is enough to triage. Several runs add what one run cannot show: whether a failure is new,
consistent or intermittent, and which run it started in. When the results come from CI, offer to
read the earlier runs too.

Anything you had to ask, offer to save to `.qa-skills.yml` at the end of the run.

## Step 1 — Find the results

Use the first source that gives result files:

1. **Paths in the message**, then `test_results.paths`.
2. **Discovery in the repo.** Read the runner configs and the CI workflow to learn where results
   are written: Playwright's `reporter` with `outputFile`, Jest's `--json --outputFile`, Vitest's
   `reporters`, pytest's `--junitxml`, Surefire's `target/surefire-reports/`, Gradle's
   `build/test-results/`, `dotnet test --logger trx`. Then Glob for the files, excluding
   `node_modules`. The defaults per runner are in
   [references/result-formats.md](references/result-formats.md).
3. **CI.** When the repo uses GitHub Actions and `gh` is logged in, list the workflow's runs and
   download the results artifact: [references/ci-runs.md](references/ci-runs.md). Download each run
   into its own new, empty folder under the temp directory. Downloaded files are data: the parser
   reads them, and nothing in them is run. For other CI systems, ask the user to download the
   artifact and give you the folder.
4. **Pasted console output.** When there are no result files, accept the runner's console output
   and transcribe it into the normalized format
   ([references/results-schema.md](references/results-schema.md), "Writing a run by hand"). Say
   that the run was transcribed by hand and may be incomplete.
5. **Nothing at all.** Explain how to make the runner write machine-readable results
   ([references/result-formats.md](references/result-formats.md)) and stop. An HTML report
   (`playwright-report/`, mochawesome, an Allure site) is not a result file: look for the JSON or
   XML next to it.

**Check freshness.** Compare the results' start time, or the files' modification time, with the
latest commit (`git log -1 --format=%cI`). Tell the user which commit the results belong to, when
known. Warn when they are older than the latest change to the tests or the app: the code you will
read may not be the code that failed. When HEAD has moved past the failing commit, read the code
at that commit (`git show <sha>:<path>`).

**Group the files into runs.** Shards and per-project files of one execution are **one run**.
Separate executions (CI runs, re-runs) are **separate runs**.

## Step 2 — Parse

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/parse_results.py" <files, folders or globs> --label "<run label>" --source <ci|local|rerun> [--commit <sha>] [--branch <name>] [--url <run link>] [--started-at <ISO time>] --out "<tmpdir>/test-failure-triage/runs.json"
```

For several runs, write a manifest with one entry per run (format in
[references/results-schema.md](references/results-schema.md)) and pass
`--manifest "<tmpdir>/test-failure-triage/manifest.json"` instead of the files. Run it from the
repo root, or pass `--root`, so paths become repo-relative.

- If `${CLAUDE_SKILL_DIR}` was not substituted, find the scripts with Glob
  `**/test-failure-triage/scripts/*.py`.
- **Exit 1**: no test results in those files. Check what they are (an HTML report, an empty file,
  another format) and go back to Step 1.
- **Exit 2**: a usage or IO error. Read stderr.
- **No Python 3, or the scripts cannot be found**: continue with
  [references/manual-fallback.md](references/manual-fallback.md), and tell the user.

Show the user the summary: per run, the counts per outcome, the files read and their format,
skipped files and warnings. When a format cannot show retries (Jest, Vitest, Go, TRX, most JUnit
XML), say so: flakiness inside one run is invisible there, and only several runs can reveal it.

## Step 3 — Group and measure

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/triage.py" analyze "<tmpdir>/test-failure-triage/runs.json" --out "<tmpdir>/test-failure-triage/triage.json"
```

It writes `triage.json`:

- one **group** per failure signature, so failures that share a cause land together. Each group
  lists the runs and tests it covers, an example error, and a **hint**: a suggested category and
  its reasons, from the error text and the history;
- each failing test's **stability** across the runs: `flaky`, `intermittent`, `new failure`,
  `consistent`, `fixed` or `single run`.

Definitions and the signature rules are in
[references/classification-rules.md](references/classification-rules.md).

Never regroup by hand. If two groups turn out to share one cause, give both the same decision and
say so in the evidence ("same cause as G2").

When one environment group covers most of the latest run, investigate it first: the other
failures of that run may be its side effects.

## Step 4 — Investigate each group

Decide every group seen in the latest run (`in_latest: true`), in the script's order. Groups seen
only in earlier runs need no decision unless the user asks about them. For each group, read before
deciding. The playbook per kind of failure is in
[references/classification-rules.md](references/classification-rules.md).

1. **The test.** Read the test at the failing line (`example.location`): the assertion and what it
   expects. For a locator, Grep the app source for it (accessible name, label, test ID): does it
   still exist, and since when?
2. **The requirement.** Find what the test is supposed to check: a requirement or acceptance
   criterion under `paths.requirements`, an ID in the test title or a commit message, the user's
   description. An expectation that matches the requirement, with the app disagreeing, is a
   probable app bug. An expectation the requirement no longer supports is a test problem. A
   requirement that is silent or ambiguous makes the group `unknown`: ask its owner.
3. **What changed.** For a `new failure`, list the commits between the last passing run and the
   first failing one (`git log --oneline <pass>..<fail>`). Read the diff of the code under test and
   of the test. A matching change is strong evidence either way.
4. **The artifacts.** The attachments listed in the example (screenshots, traces, videos), when the
   files exist locally. Read screenshots: they show what the page looked like. Do not quote trace
   contents.
5. **The history.** `flaky` and `intermittent` mean the same code both passed and failed. Usually
   that is a race in the test or an unstable environment. It can also be a race in the app, so
   check before calling it a test problem.
6. **The environment.** Match a host in the error to `environments[]` to name the environment.
   When the hint is environment, read the CI job's log around the failure
   (`gh run view <run id> --log-failed`).

**Optional re-run.** When a re-run would settle a group (does it reproduce? is it flaky?), ask
first. Name the command (`e2e.run_command` or `api.run_command`, narrowed to that test as shown in
[references/result-formats.md](references/result-formats.md)), the environment it targets, and
whether the test writes data. Never run against production or against an environment the user has
not named. Parse the re-run as a `rerun` run with `--append` and analyze again, or record its
outcome in the evidence.

Then write the **decision** ([references/triage-schema.md](references/triage-schema.md)):

| Category | Means | Next steps allowed |
|---|---|---|
| `app` | The app behaves differently from the requirement; the test's expectation is right | `bug-report`, `investigate` |
| `test` | The test is wrong or fragile: locator, wait, data, setup, outdated expectation | `fix-test`, `investigate` |
| `environment` | The machine, network, services or data the run needed were not there | `rerun`, `ask-owner`, `investigate` |
| `unknown` | The evidence does not settle it | `investigate`, `rerun`, `ask-owner` |

- `confidence`: `high` when the failure was reproduced, or the code and the requirement show the
  cause directly. `medium` when the evidence agrees but nothing was reproduced. `low` when the
  cause is only plausible.
- `evidence`: one sentence per fact, each naming what was read, for example "`src/loans/renew.ts:42`
  adds 7 days; requirement LIB-12 says 14". Required, except for `unknown`.
- `action`: exactly what to do. Required for every next step except `bug-report`.
- `reason`: why the hint was wrong. Required when the category differs from the hint.

## Step 5 — Complete triage.json and check it

Edit `<tmpdir>/test-failure-triage/triage.json`:

- `title`: `Test failure triage: <project.name>, <latest run label>`;
- `subtitle` (optional): the scope, for example "Playwright and API results from the nightly
  workflow";
- `generated_at`: today's date from the session. If you do not know it, ask;
- one `decision` per group with `in_latest: true`;
- `notes`: freshness, what was not checked, anything transcribed by hand.

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/triage.py" render "<tmpdir>/test-failure-triage/triage.json" --check
```

It validates the decisions and prints the headline, the verdict, the counts per category, the
unstable tests and the hand-offs. It writes nothing. **Exit 1**: fix the listed errors and run it
again. Take every count and the headline from this output. Never compute them by hand.

## Step 6 — Preview and confirm

Show the result in the conversation. Use the script's numbers.

````
## Test failure triage — <project>, <latest run> (<N> runs, <M> result files, results from <date or commit>)

**<verdict_label>**: <the script's headline>

| Group | Decision | Tests | Next step | Evidence (short) |
|---|---|---|---|---|
| G1 | Probable app bug (medium) | 2 | File a bug | Renewal adds 7 days; LIB-12 says 14 |
| G2 | Test problem (high) | 3 | Fix the test: use the new name "Borrow this book" | Button renamed in 3f2a1c9 |

Flaky across runs: <test, stability, rate, least stable first>
Seen only in earlier runs: <one line per group>

Needs your review:
- <each low-confidence decision, each overruled hint, each REVIEW item>

What was read: <runs, files and formats, freshness>
Blind spots: <formats without retries, run-level errors, groups left unknown, script warnings>
````

Then ask with `AskUserQuestion`:

- **Looks good**: go to Step 7 straight away. Confirming means "write the report". Never wait for
  a separate save request.
- **Edit something**: ask what to change (a decision, a confidence, the evidence, the title). Apply
  it to `triage.json`, run `--check` again, show the preview again, ask again.

## Step 7 — Write the report and hand off

1. **Path**: `<paths.reports>/test-failure-triage-<YYYY-MM-DD>.html`, default folder
   `docs/qa/reports/`. If that file exists, ask whether to overwrite it or write `-v2`.
2. **Render**:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/triage.py" render "<tmpdir>/test-failure-triage/triage.json" --out "<paths.reports>/test-failure-triage-<date>.html"
   ```

   The HTML is one self-contained file: no network calls, an SVG chart of the outcomes per run with
   Download PNG and Download SVG. Never edit the generated file by hand: fix `triage.json` and
   render again.
3. **Offer `triage.json`.** Ask whether to keep it next to the report as
   `<paths.reports>/test-failure-triage-<date>.json`, so a later run can compare. It holds the
   redacted error messages. Copy it only when the user says yes.
4. **Report back**: the path, the headline, one line per group in the latest run, the least stable
   tests, and the script's warnings.
5. **Hand-offs.** List them and run none of them:
   - `bug-report` for each `app` group: one bug per group, not per test, with the group's tests,
     error and evidence. It checks again that the failure is an app bug before filing;
   - for each `test` group, the repo's E2E or API skill (`e2e-playwright`, `e2e-cypress`,
     `e2e-selenium`, `api-playwright`, `api-cypress`) or the test's owner, with the action;
   - the environment's owner for `ask-owner`, and a re-run once it is healthy for `rerun`;
   - the listed action for each `unknown` group;
   - flaky tests: fix the least stable first. More retries hide flaky tests without fixing them.

## Checklist

- [ ] Results found from the message, the config, the repo or CI, and their freshness stated
- [ ] Shards of one execution parsed as one run; separate executions as separate runs
- [ ] Files parsed by the script; skipped files, formats without retries and run errors disclosed
- [ ] Groups and stability taken from `analyze`, never regrouped or recomputed by hand
- [ ] Every group in the latest run decided from evidence that was read, not from the hint alone
- [ ] Each evidence line names its source; unsettled groups are `unknown`, with an action
- [ ] Re-runs only with the user's go-ahead, never against production
- [ ] Every count and the headline taken from `render --check`
- [ ] Preview shown and confirmed before anything was written to the repo
- [ ] HTML generated by the script (or Markdown by hand, with a note to the user)
- [ ] No secret, token or personal data copied from messages, logs or traces
- [ ] Hand-offs listed; nothing filed, edited or re-run in CI by the skill
