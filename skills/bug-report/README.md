# bug-report

Write a bug report with a fixed shape, check it in a preview, and file it in your tracker. If no
integration is available you get text to paste.

```
/qa:bug-report The coupon field says "This coupon is not valid" for SAVE10 on staging
/qa:bug-report tests/e2e/cart.spec.ts fails on the order total, file it
```

(Installed by copying the folder instead of using the plugin? The command is `/bug-report`.)

## What you get

A title with tags you can search for, and a body with the same sections every time:

```
[BUG][FRONT][CHECKOUT][COUPONS] Valid coupon code is rejected as invalid

STEPS TO REPRODUCE:
1. Log in as "shopper" and add any item to the cart.
...
EXPECTED RESULT:
ACTUAL RESULT:
ENVIRONMENT:
EVIDENCE:
SEVERITY: Major
PRIORITY: P2
REPRODUCIBILITY: Always
```

The full format, with severity and priority scales, is in
[references/bug-template.md](references/bug-template.md). Because the headers are fixed, you can
find reports with a search such as `SEVERITY: Critical`.

## Where it files

The skill uses the first path that works, and tells you which one it used.

| Order | Path | Trackers |
|---|---|---|
| 1 | An MCP server that is connected in your session | GitHub (`github-mcp-server`), Azure DevOps (`azure-devops-mcp`), Jira (Atlassian server) |
| 2 | A CLI that is installed and logged in | GitHub (`gh`), GitLab (`glab`), Azure DevOps (`az boards`) |
| 3 | Manual: the title and body to paste | Everything, including Linear |

Nothing is created before you pick **Looks good** on the preview. Credentials always come from
the CLI's own login or the MCP server; you never paste a token into the chat. What was verified
for each tracker, and what was not, is in [references/trackers.md](references/trackers.md).

**Network.** The skill contacts only the tracker you file to, through that tracker's MCP server or
CLI: for example `api.github.com`, `gitlab.com` or your GitLab host, `dev.azure.com`, or Jira
through Atlassian's MCP server at `mcp.atlassian.com`. It sends the title, body and fields you
approved in the preview, and reads back the new item's link. The tracker notes are shared with
test-suite-export and also describe Qase's API (`api.qase.io`), which this skill does not use.

## Optional: sprint and parent epic

Off unless you configure them (or ask in your message), and used only where the tracker supports
them:

- **Sprint**: a milestone on GitHub and GitLab, the current iteration on Azure DevOps. It is
  looked up when the report is created, never stored.
- **Parent**: a parent issue on GitHub, a `parent` link on Azure DevOps.

If your path cannot do it, the preview says so and you set it by hand.

## From a failing test

Point it at a failing test from the Cypress, Playwright, Selenium or API skills. It checks that
the failure looks like an application bug and not a broken test, collects the test name, command,
error and artifacts, redacts secrets, and uses them as evidence. See
[references/evidence-from-tests.md](references/evidence-from-tests.md).

## Configuration (optional)

Add any of these to `.qa-skills.yml` at your repo root. See the
[configuration reference](../../docs/configuration.md).

```yaml
tracker:
  name: GitHub Issues
  how: cli                  # mcp | cli | manual
  project: my-org/my-repo
bug_report:
  title_prefix: "[BUG]"
  layers: [FRONT, BACK, INFRA]
  modules:
    - name: CHECKOUT
      sub: [PAYMENT, SHIPPING]
    - LOGIN
  labels: [bug]
  severity: [Critical, Major, Minor, Trivial]
  priority: [P1, P2, P3, P4]
  sprint: false
  epics:
    STAGING: PROJ-12
environments:
  - name: STAGING
    url: https://staging.example.com
roles:
  all: [shopper, admin]
```

## Requirements

- No Python needed.
- One of: a connected MCP server, an installed and logged-in CLI, or nothing (manual).

## Troubleshooting

| Symptom | Fix |
|---|---|
| "Path: manual" although you use GitHub | Install `gh` and run `gh auth login`, or connect the GitHub MCP server, then run again. |
| A label was not applied | It does not exist in the repository. Create it, or edit the label list in `bug_report.labels`. |
| Sprint or parent "unsupported" | Your path has no verified way to set it. Set it in the tracker; the report says which. |
| The tracker rejected the type or a field | Set `tracker.issue_type`, or leave the field out; the skill never guesses field values. |
| Authentication error | Re-authenticate (`gh auth login`, `az login`, or reconnect the MCP server with `/mcp`). The skill keeps the preview as the manual fallback. |
