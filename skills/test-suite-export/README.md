# test-suite-export

Turn a QA mindmap into a test suite: step-by-step test cases as CSV and Markdown, or created
straight in your test-management tool.

```
/qa:test-suite-export docs/qa/auth-042/auth-042-mindmap.txt
/qa:test-suite-export AUTH-042 "Password reset, release 1"
```

(Installed by copying the folder instead of using the plugin? The command is `/test-suite-export`.)

## What you get

| File | Use it to |
|---|---|
| `docs/qa/<slug>/<slug>-test-cases.csv` | Import into a test-management tool, or open in a spreadsheet |
| `docs/qa/<slug>/<slug>-test-cases.md` | Paste into a wiki, a ticket or a pull request |
| `docs/qa/<slug>/<slug>-test-cases.json` | Keep the cases and steps as data; the source of the other files |

Each case has a title, its layer tag, preconditions, numbered steps and numbered expected results,
grouped by the mindmap's sections and areas.

## What it reads

| Mindmap | Notes |
|---|---|
| `.txt` | Preferred: read by a bundled script, the same way every time |
| `.mm` | Freeplane file |
| `.html` | The page made by `test-strategy-mindmap` |
| Image or PDF | Read visually; anything unclear is flagged for you to check |

Tags `[E2E]`, `[API]`, `[E2E-COSTLY]`, `[UNIT]` and `[MANUAL]` become the Type column and a label.
Older mindmaps (`Outlines`, `Data mass`, no tags) work too. `[UNIT]` cases are left out by default
because they are code-level; the preview says how many and lets you add them.

## Where it delivers

| Target | How | Status |
|---|---|---|
| Any tool, a spreadsheet, a wiki | CSV and Markdown | Always works |
| Azure Test Plans | Creates plan suite and cases through the Azure DevOps MCP server | Verified against its public source |
| Qase | Creates the suite and cases through its REST API with `curl`; the token stays in an environment variable | Verified against Qase's public API spec |
| TestRail, Xray for Jira, Zephyr Scale | CSV for the tool's own import wizard | No integration was verified; you map the columns in the wizard |

The skill uses an MCP server if one is connected, then a CLI or API call if you are logged in or
the token variable is set, then files. It tells you which path it used. Nothing is created before
you pick **Looks good** on the preview, and a failure is reported as a failure with what was and
was not created. Details: [references/trackers.md](references/trackers.md),
[references/import-formats.md](references/import-formats.md).

**Network.** Only the target you pick is contacted: Azure DevOps (`dev.azure.com`) through its MCP
server, or Qase's REST API (`api.qase.io`) with `curl`. It sends the suite and the cases shown in
the preview; the token stays in its environment variable. CSV and Markdown files are written to
disk and sent nowhere. The tracker notes are shared with bug-report and also describe Atlassian's
MCP server for Jira (`mcp.atlassian.com`), which this skill does not use.

## How the steps are written

The mindmap rarely has steps, so the skill writes them from the mindmap, your requirement, your
acceptance criteria and the repo's existing specs. It does not invent page names, endpoints or
values: where nothing names them it writes a generic step and marks it for your review, or asks.
See [references/writing-steps.md](references/writing-steps.md).

## Configuration (optional)

Add to `.qa-skills.yml` at your repo root. See the [configuration reference](../../docs/configuration.md).

```yaml
test_management:
  tool: Azure Test Plans
  how: mcp                    # mcp | cli | manual (cli = API calls through curl)
  project: Web
  import_format: csv          # csv | md | both
  suite_prefix: "[R1] "
  labels: [regression]
  include: [E2E, API, E2E-COSTLY, MANUAL]
  token_env: QASE_API_TOKEN   # only the variable's name, never the token
paths:
  artifacts: docs/qa
environments:
  - name: STAGING
    url: https://staging.example.com
```

## Requirements

- Python 3.9+ for the script (standard library only). Without Python the skill builds the files by
  hand and tells you.
- For a direct create: the Azure DevOps MCP server, or a Qase API token in an environment
  variable and `curl`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| "indentation contains spaces" | The mindmap must use one tab per level. Fix the file (or regenerate it with `test-strategy-mindmap`) and run again. |
| "unknown tag" | Only `[E2E]`, `[API]`, `[E2E-COSTLY]`, `[UNIT]` and `[MANUAL]` are tags. Rename the node. |
| "no steps" | Steps are required for the Qase and Azure payloads. Let the skill write them, or add them to the cases file. |
| "REVIEW marker" | A `<!-- REVIEW -->` was left in the cases file. Resolve the step and remove the marker. |
| The wizard wants one row per step | The CSV has one row per case. Use the Markdown or JSON, or tell the skill the layout the wizard expects. |
| A spreadsheet shows `'` before a value | A cell started with `=`, `+`, `-` or `@`; the script adds `'` so it is not run as a formula. |
| "already exist; pass --overwrite" | Files from an earlier run are in the folder. Choose to overwrite, or write a `v2`. |
