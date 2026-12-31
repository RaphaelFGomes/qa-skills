---
name: qa-setup
description: Sets up the qa skills for a repository. Discovers the stack - UI, API, unit and load-test frameworks with their installed versions, coverage tools, CI, where test results are written and which CI artifact keeps them, the tracker behind the git remote, OpenAPI files and docs folders - and writes a commented .qa-skills.yml so every other qa skill stops asking the same questions. Asks only for what cannot be discovered, such as environment names and URLs, roles and the tracker. Never reads or writes secrets, and updates an existing file without dropping keys. Use when the user wants to set up or configure the QA skills, create or update .qa-skills.yml, onboard a repo to the qa plugin, or asks which settings the skills use.
argument-hint: "[repo path]"
allowed-tools: Read, Glob, Grep, Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/discover_stack.py *)
---

# QA Setup

Writes `.qa-skills.yml` at the repo root: the answers every other qa skill would otherwise discover
or ask for, pinned so the whole team gets the same behaviour. Every key is optional; the file only
holds what is worth pinning. The full key reference, and which skill reads which key, is in
[references/keys.md](references/keys.md).

## Ground rules

1. **Preview before writing.** Nothing is written until the user confirms the preview.
2. **Never fabricate.** Every value is discovered (with its source), given by the user, or a
   documented default. Anything else is left out, not guessed.
3. **No secrets.** The file is meant to be committed. Never write credentials, tokens or passwords;
   only the names of the environment variables that hold them. Env files are listed by name, never
   opened.
4. **Keep what is there.** In an existing file, never drop, reorder or rewrite the user's keys and
   comments. Add what is missing and propose changes as a diff.
5. **Pin, don't copy.** Write what a skill would have to ask for, or what discovery could get wrong
   (two UI frameworks, a custom folder). Leave out what every skill reliably discovers on its own,
   such as installed versions.
6. **English output**; glossary terms verbatim.

## Step 0 — Settings

Find the repo root (the folder with `.git`, or the path the user gave). If `.qa-skills.yml` exists,
read it in full: this run is an **update**. Say so, and work out only the keys that are missing or
out of date.

## Step 1 — Discover

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/discover_stack.py" "<repo root>"
```

It prints JSON: project name, languages, package managers, frameworks (Cypress, Playwright,
Selenium bindings, Locust, k6) with resolved versions and config files, unit runners, coverage
tools, BDD and API extras, CI files, a tracker hint from the git remote, env file names, docs
folders and OpenAPI files. Under `test_results`: the result files the runners are set up to write
(`files`, from the runner configs, scripts, build defaults and CI commands), and each GitHub
Actions upload step (`ci_artifacts`), with `holds_results` and the evidence when it seems to keep
result files.

- If `${CLAUDE_SKILL_DIR}` was not substituted, find the script with Glob
  `**/qa-setup/scripts/discover_stack.py`.
- **No Python 3**: discover by hand following
  [references/discovery-fallback.md](references/discovery-fallback.md), and say so.
- `"truncated": true` means a very large repo: tell the user discovery stopped early and ask which
  folders matter.

Then look at what the session itself offers: MCP tools whose names point to a tracker, a
test-management tool or a browser (for `perf_ui.adapter` and `a11y.adapter`). Report what you find;
do not configure an MCP server.

## Step 2 — Map facts to keys

Use the mapping in [references/keys.md](references/keys.md#from-discovery-to-keys). In short:

| Fact | Key |
|---|---|
| One UI framework | `e2e.framework` (plus `specs_dir` etc. only when not the framework's default) |
| Two UI frameworks | Ask which one is the main one; the other is used on request |
| API tests in Cypress or Playwright | `api.framework`, `api.specs_dir`, `api.openapi` if an OpenAPI file exists |
| Locust or k6 scripts | `load.tool`, `load.scripts_dir` |
| Coverage tools, workspaces | `coverage.packages` with the repo's own coverage scripts |
| `base_url` in a framework config | A candidate `environments[].url` |
| Git remote on GitHub, GitLab or Azure DevOps | A candidate `tracker` (name, project) |
| Result files in `test_results.files` | `test_results.paths`, for custom locations or when several runners write results |
| Upload steps with `holds_results: true`, in one workflow | `test_results.ci_workflow` and `test_results.ci_artifact` (one name, or a list). Steps in several workflows: list them in the report instead |
| Docs folders | `paths.requirements`; `paths.artifacts` defaults to `docs/qa` |

## Step 3 — Ask what cannot be discovered

One round of `AskUserQuestion`, at most four questions, each offering what was discovered as the
first option. Only ask what is missing:

1. **Environments**: names and URLs (and API URLs), and which one is the default. Ask whether any
   environment must never receive load tests or data-writing flows.
2. **Roles**: the default role a test case uses, and the full list.
3. **Tracker**: confirm the hint, or name it (Jira, Linear, other), and how to reach it (MCP, CLI,
   manual).
4. **Folders**: where QA artifacts and reports go, if the defaults (`docs/qa`,
   `docs/qa/reports`) do not fit.

Anything the user skips stays out of the file; the skills will ask at run time.

## Step 4 — Preview and confirm

Show the full file (or, for an update, a diff), with a comment on each value saying where it came
from:

````
## .qa-skills.yml — <new | update>

```yaml
version: 1
project:
  name: shop-web                  # discovered: package.json
paths:
  artifacts: docs/qa              # default
environments:
  - name: STAGING                 # you
    url: https://staging.example.com
e2e:
  framework: playwright           # discovered: playwright.config.ts (1.66.0)
```

What each skill now knows:
| Skill | Uses |

Still asked at run time:
- <keys left out, and which skill will ask>
````

Ask with `AskUserQuestion`: **Looks good** (write it) or **Edit something** (apply the change, show
the preview again).

## Step 5 — Write

1. Write `.qa-skills.yml` at the repo root. For an update, edit in place (`Edit`) so the user's
   comments and order survive.
2. Keep the source comments short (`# discovered: <file>`, `# you`, `# default`) or drop them if
   the user prefers a clean file.
3. Never add the file to `.gitignore`: it is meant to be committed.

## Step 6 — Report

- The path, and how many keys were discovered, answered and defaulted.
- What each skill will no longer ask.
- What is still open, and where the secrets go (environment variables or the framework's own env
  files, which should be git-ignored).
- A first skill to try: `test-strategy-mindmap` on a requirement, or the E2E skill for the repo's
  framework.

## Checklist

- [ ] Discovery run (or done by hand, and said so); env files listed by name only
- [ ] Every value discovered, answered or defaulted; nothing guessed
- [ ] No secrets in the file; only variable names
- [ ] Existing keys and comments kept; update shown as a diff
- [ ] Only worth-pinning keys written; versions left to discovery
- [ ] Preview confirmed before writing; the file is at the repo root and not git-ignored
