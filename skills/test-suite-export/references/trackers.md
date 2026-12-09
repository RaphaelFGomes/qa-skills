# Trackers and tools — detection, authentication, errors

Shared by `bug-report` and `test-suite-export`: both skills ship an identical copy of this file.
It covers how to pick the path (MCP, CLI or manual), what was verified for each tool, and what to
do when something fails. `bug-report` uses the issue-tracker sections; `test-suite-export` uses
the test-management ones.

Facts below were read from public sources on 2026-12-09: `cli/cli` (gh), `github/github-mcp-server`,
`Azure/azure-devops-cli-extension`, `microsoft/azure-devops-mcp`, `atlassian/atlassian-mcp-server`
and `qase-tms/specs`. Anything not listed there is marked **not verified**: for those tools the
skill documents the manual path only. Command flags change between releases, so run
`<command> --help` once when a command fails with a usage error, and adapt.

## Contents

- [Choosing the path](#choosing-the-path)
- [Issue trackers](#issue-trackers)
- [Test-management tools](#test-management-tools)
- [Authentication](#authentication)
- [Passing text safely](#passing-text-safely)
- [Errors](#errors)

## Choosing the path

Order of preference, always:

1. **MCP.** A server counts as connected only if its tools are visible in this session. Never
   assume one is. Use the tool names and parameters the session shows; the names in this file are
   hints for recognising a server, not a promise.
2. **CLI**, if the command is installed *and* authenticated (check below).
3. **Manual**: show the final text for copy-paste, or write an import file.

Resolve the path from the user's message, then `tracker.how` / `test_management.how` in
`.qa-skills.yml`, then detection. If a configured path is unavailable (`how: cli` but the CLI is
missing, say), tell the user and continue down the list. Never switch silently.

Detection commands, all read-only:

| Check | Command |
|---|---|
| CLI installed | `command -v gh` · `command -v glab` · `command -v az` |
| Authenticated | `gh auth status` · `glab auth status` · `az account show` |
| Azure DevOps extension | `az extension list` (look for `azure-devops`), install with `az extension add --name azure-devops` |

`gh auth status` exits `1` when not logged in. Never run it with `--show-token`.

**Always state the path in the preview**, for example: `Path: gh CLI, authenticated`, `Path: GitHub
MCP server`, or `Path: manual (no MCP server or authenticated CLI found)`.

## Issue trackers

### GitHub Issues

| Path | Facts (verified) |
|---|---|
| CLI `gh` | `gh issue create --title T --body-file FILE` (`-F -` reads stdin). Also `--label a,b`, `--assignee`, `--milestone NAME`, `--project TITLE`, `--type NAME`, `--parent NUMBER-OR-URL` (sub-issue of a parent), `--attach FILE[#label]` (uploads an image or video and appends it to the body; newer `gh` versions only, check `gh issue create --help`). `-R owner/repo` targets another repository. The issue URL is printed on stdout. |
| CLI helpers | `gh label list --limit 100` (labels that exist), `gh issue list --search "words" --state open` (duplicate check), `gh issue view N` (read back). |
| MCP | `github/github-mcp-server`: `issue_write` with `method: create` and `owner`, `repo`, `title`, `body`, `labels`, `assignees`, `milestone` (a number), `type` (only if the repository has issue types; list them with `list_issue_types`), `parent_issue_number` (+ optional `parent_owner`, `parent_repo`). `search_issues` for duplicates. `sub_issue_write` links an existing sub-issue to a parent. |
| Sprint | A GitHub milestone is the closest thing: `--milestone` / `milestone`. Projects iterations: **not verified**, manual. |
| Epic | Parent issue: `--parent` / `parent_issue_number`. |
| Labels | A label that does not exist is an error or is dropped, so list labels first and apply only existing ones; say which were skipped. |

### GitLab

| Path | Facts |
|---|---|
| CLI `glab` | `glab issue create --title T --description TEXT --label a,b --assignee USER --milestone TITLE --yes`. **Verified only against the archived upstream snapshot** (`profclems/glab`), because `gitlab-org/cli` was not reachable: run `glab issue create --help` first and adapt. `glab auth status` for the login check. |
| MCP | **Not verified.** |
| Sprint | Milestone (`--milestone`). GitLab iterations: **not verified**, manual. |
| Epic | **Not verified**, manual (epics are a paid feature on GitLab). |

### Jira

| Path | Facts |
|---|---|
| MCP | The official Atlassian server (`atlassian/atlassian-mcp-server`, endpoint `https://mcp.atlassian.com/v2/mcp`) exposes permission groups `read_jira`, `write_jira` and `search_jira`, and shows only a few tools up front; the rest are discovered on demand. Use the discovery the server offers and read each tool's schema. Individual tool names and fields are **not verified** here. |
| CLI | **Not verified.** Manual only. |
| Sprint, epic | Only if a tool in the session can set the sprint or parent. If none can, say so and leave it for the user. |
| Fields | Read the project's issue types and required fields from the server before creating; never guess a priority or custom-field value. |

### Azure DevOps

| Path | Facts (verified) |
|---|---|
| CLI `az` | Needs the `azure-devops` extension. `az boards work-item create --type Bug --title T --description TEXT --project P --organization URL --iteration PATH --area PATH --assigned-to NAME --fields "Field=value" ...`. `az devops configure --defaults organization=URL project=P` sets defaults. Parent link: `az boards work-item relation add --id N --relation-type parent --target-id PARENT`. Current sprint: `az boards iteration team list --team TEAM --timeframe current` (`current` is the only supported timeframe). |
| Bug body field | Bugs show their text in `Microsoft.VSTS.TCM.ReproSteps`, not `System.Description`: pass `--fields "Microsoft.VSTS.TCM.ReproSteps=<html>"`. These fields take HTML, so turn line breaks into `<br>` and lists into `<ol><li>`. |
| MCP | `microsoft/azure-devops-mcp`: `wit_work_item_write` with `action: create`, `project`, `workItemType`, `fields: [{name, value, format}]` (format `Markdown` or `Html` for large text fields); `add_child` creates children under `parentId`; `wit_work_item_link_write` with `action: link` and link type `parent`; `wit_work_item` `get_type` reads the metadata of a work item type; `work` with `list_team_iterations` and `get_team_settings` find the iteration; `wit_work_item_attachment_upload` + `wit_work_item_attachment_link` attach evidence. |
| Sprint | Iteration path (`--iteration`, or the `System.IterationPath` field). |
| Epic | A `parent` relation to the epic or feature. |
| Fields | Severity and priority values differ per process template. Read the allowed values (`get_type`, or the user) before setting a field; otherwise leave them in the body. |

### Linear

**Not verified** (no public README for its MCP server or a CLI was reachable). Manual path: the
title and a Markdown body to paste. Cycles and parent issues are set by the user. If a Linear MCP
server is visible in the session, use its create tool as the session describes it, and treat
every parameter as unverified: preview first, report exactly what was created.

## Test-management tools

| Tool | Facts |
|---|---|
| Azure Test Plans (verified) | MCP only: `testplan_test_plan_write` (`create`: `project`, `name`, `iteration`, optional `areaPath`, `description`), `testplan_test_suite_write` (`create`: `project`, `planId`, `parentSuiteId`, `name`; `add_test_cases`: `planId`, `suiteId`, `testCaseIds`), `testplan_test_case_write` (`create`: `project`, `title`, `steps`, optional `priority`, `areaPath`, `iterationPath`; `update_steps`: `id`, `steps`), plus `testplan` with `list_plans`, `list_suites`, `list_cases` to find the plan and suites. `steps` is one string: `1. Step one\|Expected one` newline `2. Step two\|Expected two`, with `\|` meaning the pipe character. No test-plan commands in the `az boards` extension were found: CLI path = none. |
| Qase (verified, REST API) | Base URL `https://api.qase.io/v1`, header `Token: <api token>`. `POST /suite/{code}` (`title`, `description`, `preconditions`, `parent_id`); `POST /case/{code}` and `POST /case/{code}/bulk` (`{"cases": [...]}`). A case takes `title` (required, at most 255 chars), `description`, `preconditions`, `suite_id`, `tags`, `steps: [{action, expected_result, data}]`. `{code}` is the project code. Calls go through `curl`, so they count as the CLI path. No MCP server verified. |
| TestRail | **Not verified.** Manual: CSV or Markdown, then TestRail's own CSV import (map the columns in its wizard). |
| Xray for Jira | **Not verified.** Manual: CSV, then Xray's own test importer in Jira (map the columns in its wizard). The Atlassian MCP server can create plain Jira issues but not Xray test steps. |
| Zephyr Scale | **Not verified.** Manual: CSV, then Zephyr Scale's own import (map the columns). |

Import wizards differ by tool and version. The generated CSV has one row per test case with the
steps in one cell; if the wizard wants one row per step, use the Markdown or JSON file as the
source and say so.

## Authentication

- Authentication comes from the CLI's own login or from an environment variable. **Never ask the
  user to paste a token, password or key into the chat**, never write one to a file, and never
  print one.
- Need a token for a REST call (Qase)? Ask which environment variable holds it, check that it is
  set (`[ -n "$NAME" ]`, which prints nothing secret), and reference it as `"$NAME"` in the
  command. If it is unset, tell the user to export it in their shell and stop.
- MCP servers authenticate themselves. If one reports an authentication error, tell the user to
  re-authenticate it from the client (`/mcp` in Claude Code, pick the server, reconnect).
- A CLI that is not logged in: tell the user which login command to run (`gh auth login`,
  `glab auth login`, `az login`, `az devops login`) and wait. These are interactive: the user runs
  them, not the skill.

## Passing text safely

Titles and bodies contain quotes, backticks, `$` and newlines. Never splice them into a shell
string. Write the body to a temp file in a fresh directory under the OS temp dir, pass it with the
tool's file option (`gh issue create --body-file FILE`) or as `"$(cat FILE)"`, and delete the
directory afterwards. Pass the title as a single quoted argument.

## Errors

| Situation | What to do |
|---|---|
| Authentication or permission error (`401`, `403`, "not logged in") | Stop. Do not retry. Say how to re-authenticate. Keep the preview on screen as the manual fallback. |
| Create fails (any other error) | Stop. Show the tool's message verbatim and exit status. Say plainly that **nothing was created**, and offer the manual text. |
| Partial success (item created, a follow-up such as a label, sprint, parent link or attachment failed) | Report the item as created, with its link, and list each failed follow-up with the message and the manual step to finish it. |
| Several items (a suite and its cases) | Stop at the first failure. List what exists, with IDs or links, and what does not. No automatic rollback or deletion: the user decides. |
| Unknown field, label, type or value | Do not guess an alternative. Say which one was rejected, create without it if the rest is valid and the user agreed, and list it as not applied. |
| Rate limit | Wait for the time the tool states, or stop and report. Do not loop. |
| Tool output you cannot parse | Say so. Never invent an ID or a link. |

Always finish by listing links or IDs exactly as the tool returned them, and the path used.
