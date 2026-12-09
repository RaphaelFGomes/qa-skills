---
name: test-suite-export
description: Turns the test cases of a QA mindmap (a .txt, .mm or .html file, or an image or PDF) into a test suite - each case with a title, tag, preconditions, step-by-step instructions and expected results - and delivers it as CSV and Markdown, or creates it in Azure Test Plans (MCP) or Qase (API), with an import file for TestRail, Xray for Jira and Zephyr Scale. Shows a preview first and creates nothing until you confirm. Use when the user wants to export, import, publish or create test cases or a test suite from a mindmap in a test-management tool, or wants test cases as CSV or Markdown to paste.
argument-hint: "<mindmap file or requirement ID> [suite name]"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/mindmap_to_cases.py *)
---

# Test Suite Export

Takes the reviewed test cases of a QA mindmap, adds step-by-step instructions, and delivers them
as a test suite: files you can import or paste, or a suite created in the team's test-management
tool. The mindmap comes from `test-strategy-mindmap`. Read before starting:

- [references/case-format.md](references/case-format.md): the cases file the script reads and
  writes, the output files, and what to do without Python;
- [references/writing-steps.md](references/writing-steps.md): how to write steps without
  inventing details;
- [references/import-formats.md](references/import-formats.md): how each tool receives the suite;
- [references/trackers.md](references/trackers.md): MCP, CLI or manual detection, what was
  verified for each tool, authentication and error handling.

## Ground rules

1. **Preview before creating or writing.** Nothing is written to the artifacts folder or created
   in a tool until the user confirms the preview. Confirming means "do it now": never ask for a
   second go-ahead.
2. **Never fabricate.** Every case traces to a mindmap node. Steps come from the mindmap, the
   requirement, the repo or the case itself; a missing page name, endpoint or value is a question
   or a flagged generic step, never an invented one. IDs and links are only what a tool returned.
3. **Flag guesses.** Anything inferred (a step, a precondition, an unreadable word in an image)
   gets `<!-- REVIEW -->` in the preview, plus a "Needs your review" list. Markers never reach a
   file or a tool: remove them before saving.
4. **No secrets.** Authentication comes from the tool's login, an MCP server or an environment
   variable. Never ask for a token in the chat; never write one to a file or into steps.
5. **Say which path was used**: MCP server, API through `curl`, or files only. Report failures as
   failures, with the tool's message, and say what was and was not created.
6. **English output.** Glossary terms and exact UI texts stay verbatim.
7. **Settings come from**, in order: the user's message, `.qa-skills.yml`, discovery in the repo,
   then asking. Never invent a value.
8. **No cases from the name alone.** Without a mindmap there is nothing to export: say so and
   suggest `test-strategy-mindmap`.

## Step 0 — Settings

Read `.qa-skills.yml` if it exists. Keys this skill uses (all optional):

```yaml
test_management:
  tool: Azure Test Plans     # Azure Test Plans | Qase | TestRail | Xray | Zephyr Scale | other
  how: mcp                   # mcp | cli | manual  (cli means API calls through curl)
  project: Web               # project name, key or code
  suite: ""                  # existing suite to add to; empty creates a new one
  import_format: csv         # csv | md | both: the files written next to the suite
  suite_prefix: "[R1] "      # put before the suite name
  labels: [regression]       # applied to the suite and every case
  include: [E2E, API, E2E-COSTLY, MANUAL]   # tags to export; default: all except UNIT
  token_env: QASE_API_TOKEN  # name of the environment variable that holds an API token
paths:
  artifacts: docs/qa
environments:                # names must match the mindmap's Environments branch to add URLs
  - name: STAGING
    url: https://staging.example.com
roles:
  default: shopper
project:
  glossary: [SKU, PDP]
```

Resolve each missing value like this:

- **Tool and path**: ask which tool, offering Azure Test Plans, Qase, TestRail, Xray for Jira,
  Zephyr Scale and "just give me files". Then pick the path as in
  [trackers.md](references/trackers.md#choosing-the-path). Tools without a verified integration
  go straight to files.
- **Project, existing suite, token variable**: ask only when the chosen path needs them. For the
  token, ask which environment variable holds it, never the token.
- **Include**: all tags except `[UNIT]`, which are code-level cases that rarely belong in a
  test-management tool. The preview shows what was left out so the user can bring it back.
- **Artifacts folder**: default `docs/qa`.
- **Role**: `roles.default` for steps that need one; if unset, write the generic `the user` and
  flag it.

At the end, if you asked for anything, offer to save it to `.qa-skills.yml`.

## Step 1 — Find the mindmap

Accept a path or `@` reference, a requirement ID or slug, or an attached image or PDF.

1. Given an ID or slug, look in `<paths.artifacts>/<slug>/` for `<slug>-mindmap.txt`, then
   `.mm`, then `.html`. Prefer the `.txt`.
2. No file and nothing attached: ask for one. Do not continue without it.
3. Optional but useful: the requirement, acceptance criteria
   (`<slug>-acceptance-criteria.md`) and prototypes, for the wording of steps.

## Step 2 — List the cases

Make a scratch folder under the OS temp directory (for example with `mktemp -d`) for the working
files; it is deleted at the end.

**`.txt`, `.mm` or `.html`**: run

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/mindmap_to_cases.py" extract "<mindmap>" --out "<scratch>/cases.json" \
  --include "<tags>" --prefix "<suite_prefix>" --labels "<labels>"
```

Omit an option you have no value for. Add `--name "<suite name>"` if the user gave one. If
`${CLAUDE_SKILL_DIR}` was not substituted, find the script with Glob
`**/test-suite-export/scripts/mindmap_to_cases.py`.

- **Exit 1**: the mindmap breaks the format (the messages give line numbers). Show them and stop;
  the fix belongs in the mindmap. Do not repair it silently.
- **Exit 2**: usage or IO error; show it.
- **No Python 3**: build the cases by hand following "Without Python" in the format reference, and
  tell the user.
- Read the JSON summary: counts per tag, warnings (cases without a tag or expected results).

**Image or PDF**: the script refuses. Read it with Read, list each case node (title, tag, area,
numbered outcomes) and write `<scratch>/cases.json` by hand in the format reference's layout.
Mark everything you could not read with certainty with `<!-- REVIEW -->` for the preview.

Then add to `cases.json`: `suite.environments[].url` for names that match `environments[]` by
name (nothing else), and the suite name if the user gave one.

## Step 3 — Write the steps

For every case without steps, write them as described in
[writing-steps.md](references/writing-steps.md): from the mindmap, requirement, acceptance
criteria and the repo's existing specs, never from imagination. Put them in `cases.json`
(`steps`: strings, or `{"action", "expected"}` where a step has its own check). Flag steps you
could not trace to a source.

## Step 4 — Preview and confirm

Show the preview in this shape:

````
## Test suite preview — <suite title>

Path: <Azure DevOps MCP server | Qase API (curl) | files only>
Target: <tool> · <project> · <new suite | existing suite>
Cases: <N> — E2E <a> · API <b> · E2E-COSTLY <c> · MANUAL <d> · UNIT <e> · no tag <f>
Left out: <N> [UNIT] cases (say "include" to add them) | none
Files: <folder>/<slug>-test-cases.json, .csv, .md
Source: <mindmap path>

Needs your review:
- <each REVIEW item, one line each>

Open questions carried from the mindmap:
- <each>

Suite preconditions:
<environments with URLs where known, test data>

### 1. <Case title>   [<TAG>] · <Section> > <Area>
Preconditions: <case data, or none>
Steps:
1. ...
Expected results:
1. ...

### 2. ...
````

Show every case. Then ask with `AskUserQuestion`: **Looks good** / **Edit something**.

- **Looks good** → go to Step 5 now.
- **Edit something** → ask what to change (suite name or prefix, tags to include, a case's title or
  steps, labels, target), apply it to `cases.json`, show the preview again, ask again.

## Step 5 — Write the files

1. Remove every `<!-- REVIEW -->` marker from `cases.json` (the script refuses a file that has
   one).
2. **Folder**: `<paths.artifacts>/<slug>/`. If `<slug>-test-cases.json` already exists there, ask
   whether to overwrite it (`--overwrite`) or write a second version (`--suffix v2`).
3. Run

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/mindmap_to_cases.py" render "<scratch>/cases.json" \
  --out-dir "<folder>" --format "<formats>" [--require-steps] [--qase-suite-id N] [--suffix v2]
```

   `<formats>` is `csv`, `md` or `csv,md` per `import_format` (default `csv,md`), plus `qase` or
   `azure` when that tool is the target. Exit 1 lists what to fix (a case without steps, a marker);
   fix `cases.json` and run again. No Python: write the files by hand (format reference).
4. Report the files written (the JSON summary lists them) and any warnings.

## Step 6 — Create it in the tool

Only when the target is Azure Test Plans or Qase and a path is available. For any other tool, or
the files-only choice, skip to the report and hand over the import instructions from
[import-formats.md](references/import-formats.md).

Follow the steps for the tool in import-formats.md. In every case:

- the confirmed preview is the go-ahead; do not ask again;
- create the suite first, then the cases in `seq` order, and capture each ID the tool returns;
- stop at the first failure and report exactly what exists and what does not; never roll back or
  delete on your own;
- pass bodies through files or the tool's parameters, never by splicing text into a shell string.

## Step 7 — Report

```
Test suite - <suite title>
  Path: <path used>
  Cases: <N> (<by tag>)
  Created in <tool>: <suite ID or link>   (or: not created - <reason>; files only)
    1. <case title> - <ID or link>
    ...
  Failed: <case or step, with the tool's message>   (omit when none)
  Files: <paths>
  Next: <import instructions for the tool, if files only>
```

Delete the scratch folder. A failed create is a failure: say that nothing (or only part of it)
was created, list what exists, and point to the files as the manual route. Suggest, if relevant,
`acceptance-criteria` for the same mindmap.

## Checklist

- [ ] Mindmap found and read; no cases invented from a name
- [ ] Settings resolved; tool and path chosen and stated
- [ ] Extraction run (or cases written by hand from an image, with REVIEW flags)
- [ ] Tag filter applied; left-out cases listed in the preview
- [ ] Every case has steps traced to a source; guesses flagged
- [ ] No secret in steps, files or commands; token read from an environment variable
- [ ] Preview shows every case and was confirmed with `AskUserQuestion`
- [ ] REVIEW markers removed; files rendered by the script (or by hand with a note)
- [ ] Creation (if any) stopped at the first failure; IDs only from tool output
- [ ] Report lists path, IDs or links, failures and files; scratch folder deleted
