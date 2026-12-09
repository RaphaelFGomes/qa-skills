---
name: bug-report
description: Writes a strict, greppable bug report - a tagged title, steps to reproduce, expected versus actual result, environment, evidence, severity and priority - shows a preview, and after you confirm files it in your tracker (GitHub Issues, GitLab, Jira, Azure DevOps, Linear) through an MCP server or CLI if one is available, or hands you copy-paste text. Can take a failing Cypress, Playwright, Selenium or API test as evidence, and optionally assigns a sprint or links a parent epic. Use when the user wants to report, file, log or write up a bug, defect or issue, or when an automated test fails because of a probable app bug.
argument-hint: "<description of the bug, or the failing test>"
allowed-tools: Read, Glob, Grep
---

# Bug Report

Turns a description of a defect, or a failing automated test, into a bug report with a fixed
shape, shows it, and files it in the team's tracker once the user confirms. The format is a
contract so reports stay greppable across a tracker. Read before writing:

- [references/bug-template.md](references/bug-template.md): the title tags, the body sections,
  the severity and priority scales, and an example;
- [references/evidence-from-tests.md](references/evidence-from-tests.md): use it when the bug
  comes from a failing test;
- [references/trackers.md](references/trackers.md): how to reach each tracker (MCP, CLI or
  manual), what was verified, authentication, and error handling.

## Ground rules

1. **Preview before creating.** Nothing is created in a tracker until the user confirms the
   preview. Confirming means "create it now"; never ask for a second go-ahead.
2. **Never fabricate.** Steps, expected and actual results, URLs, versions, roles, IDs and links
   come from the user, the config, the failing test or the repo. A gap becomes a question or
   `Not tried` or `none yet`, never an invented detail.
3. **Flag guesses.** Anything inferred (layer, module, severity, priority, reproducibility) gets
   `<!-- REVIEW -->` in the preview and appears in a "Needs your review" list. Markers never reach
   the tracker.
4. **No secrets.** Authentication comes from the CLI's login, the MCP server or an environment
   variable. Never ask for a token in the chat, never put one in the report. Redact tokens,
   cookies and personal data found in logs or traces.
5. **Say which path was used**: MCP server, CLI, or manual. Report failures as failures, with the
   tool's own message, and offer the manual text.
6. **English output.** Glossary terms and exact UI texts stay verbatim.
7. **Settings come from**, in order: the user's message, `.qa-skills.yml`, discovery in the repo,
   then asking. Never invent a value.
8. **One bug per report.**

## Step 0 — Settings

Read `.qa-skills.yml` if it exists. Keys this skill uses (all optional):

```yaml
tracker:
  name: GitHub Issues      # GitHub Issues | GitLab | Jira | Azure DevOps | Linear | other
  how: cli                 # mcp | cli | manual
  project: my-org/my-repo  # owner/repo, group/project, Jira project key, Azure DevOps project
  organization: https://dev.azure.com/my-org   # Azure DevOps only
  issue_type: Bug          # the tracker's issue or work item type; default Bug
  board: 12                # Jira board, only for sprint assignment
  team: Web Team           # Azure DevOps team, only for sprint assignment
bug_report:
  title_prefix: "[BUG]"            # "" for none
  layers: [FRONT, BACK, INFRA]     # [] drops the layer tag
  modules:                         # optional; the product's own area names
    - name: CHECKOUT
      sub: [PAYMENT, SHIPPING]
    - LOGIN
  labels: [bug]                    # applied to every report, where the tracker has labels
  layer_labels: {FRONT: ui, BACK: api}   # extra label per layer
  severity: [Critical, Major, Minor, Trivial]
  priority: [P1, P2, P3, P4]
  sprint: false            # true: put the report in the active sprint, where supported
  epics:                   # parent issue per environment name, where supported
    STAGING: PROJ-12
environments:              # name, url, api_url
  - name: STAGING
    url: https://staging.example.com
default_environment: STAGING
roles:
  default: shopper
  all: [shopper, admin, support]
project:
  glossary: [SKU, PDP]
```

Resolve each missing value like this:

- **Tracker**: the repo's remote (`git remote get-url origin`) hints at GitHub or GitLab, and so
  do `.github/` or `.gitlab-ci.yml`. Otherwise ask. Then pick the path (see
  [trackers.md](references/trackers.md#choosing-the-path)): configured `how`, else MCP, else an
  authenticated CLI, else manual.
- **Project**: for GitHub and GitLab, from the remote. Otherwise ask.
- **Title tags**: the defaults in the template. For `modules`, offer what the repo shows
  (top-level feature folders, page names in the E2E specs) as options with an "other" choice, or
  skip the module tag.
- **Environment**: the user's message, else `default_environment`, else ask with
  `environments[]` as options. With no `environments[]` at all, ask for a name and a URL.
- **Role**: the user's message, else `roles.default`, else ask. A role not in `roles.all` is
  flagged.
- **Severity and priority**: the user's words, else propose from the scale and flag.
- **Sprint and epic**: only when `bug_report.sprint` is true or `bug_report.epics` has an entry
  for this environment, or the user asks. Never ask about them otherwise.

At the end, if you had to ask for a tracker, project, environment list or module list, offer to
save the answers to `.qa-skills.yml`.

## Step 1 — Gather the facts

Accept a description in any language, a pasted error, a link, screenshots or logs (read images
with Read), or a failing test.

1. **Failing test.** If the user points at a test or pastes a runner's output, follow
   [evidence-from-tests.md](references/evidence-from-tests.md) first, including its check that
   this is an app bug and not a broken test. If it looks like a test problem, say so and do not
   file.
2. **Requirement.** If the user names an ID, a requirement file or an acceptance criterion, find
   it (Glob under `paths.requirements` and `paths.artifacts`) and use it as the source of the
   expected result.
3. **Duplicates.** When a path is available, search open issues for the symptom's key words
   (`gh issue list --search`, the GitHub MCP `search_issues`, or the tracker's search tool). If
   something close exists, show it and ask whether to continue, comment on it instead, or stop.
   Skip this on the manual path.
4. **Gaps.** Ask one short question for each of: how to reproduce (if not given), what was
   expected, what happened, which environment. Offer likely answers as options. Do not ask what
   you can read from the failing test or the config.

## Step 2 — Write the report

Follow [bug-template.md](references/bug-template.md) exactly.

1. **Title**: prefix, layer, optional module and sub-module, then the symptom. Layer: `FRONT` for
   what the user sees in the UI, `BACK` for an API or server defect, `INFRA` for environment or
   deploy. When unsure, choose and flag.
2. **Body**: `STEPS TO REPRODUCE`, `EXPECTED RESULT`, `ACTUAL RESULT`, `ENVIRONMENT`, `EVIDENCE`,
   `SEVERITY`, `PRIORITY`, `REPRODUCIBILITY`, `NOTES` (omit `NOTES` when empty).
3. **Labels** (where the tracker has them): `bug_report.labels` plus the `layer_labels` entry for
   the layer. On GitHub, check which labels exist (`gh label list`) and apply only those.
4. **Sprint and epic**: resolve them only as Step 0 allows, and only where the tracker supports
   them (below). Resolve the sprint at create time, never from a stored ID.

| Tracker | Sprint | Parent |
|---|---|---|
| GitHub Issues | Milestone, if the user names it (`--milestone`) | `--parent` (a sub-issue of an epic issue) |
| GitLab | Milestone by title | Manual |
| Jira | Only if a connected tool can set it | Only if a connected tool can set it |
| Azure DevOps | Iteration path: `az boards iteration team list --team T --timeframe current`, then `--iteration` | `az boards work-item relation add ... --relation-type parent` |
| Linear | Manual | Manual |

When a requested feature is unsupported on the chosen path, say so in the preview ("Sprint:
not supported on this path, set it by hand") instead of dropping it silently.

## Step 3 — Preview and confirm

Show the preview in this shape:

````
## Bug report preview

Path: <MCP server name | gh CLI | glab CLI | az CLI | manual>
Tracker: <name> (<project>)
Environment: <name> · Role: <role>
Labels: <labels, or none> · Sprint: <resolved name, "not requested" or "unsupported"> · Parent: <id or none>
Possible duplicates: <links, or none found, or not checked>

Needs your review:
- <each REVIEW item, one line each>

Title:
```
<title>
```

Body:
```
<body, REVIEW markers inline>
```
````

Then ask with `AskUserQuestion`: **Looks good** / **Edit something**. If the path is manual, the
first option reads "Looks good, give me the text to paste".

- **Looks good** → go to Step 4 now. Do not ask again.
- **Edit something** → ask what to change (title tags, steps, expected or actual, environment,
  role, severity or priority, evidence, sprint or parent), apply it, show the preview again, and
  ask again.

If the user declines to create it, create nothing and leave the preview as the manual text.

## Step 4 — File it

1. Remove every `<!-- REVIEW -->` marker. Re-check that the body holds no secret.
2. **MCP or CLI path**: create the report with the commands and fields in
   [trackers.md](references/trackers.md), passing the body safely (a temp file, never spliced
   into the shell). Create the item first, with title, body, labels and the type. Then, as separate
   steps, add what the first call could not carry: parent link, sprint, attachments. Capture the
   ID and link the tool returns.
3. **Manual path**: print the final title and body in two code blocks, and the labels, severity,
   sprint and parent to set by hand. Offer to save them to
   `<paths.artifacts>/bugs/<short-kebab-title>-bug.md` and only write it if the user says yes.
4. **Read it back** when the tool offers it (`gh issue view`, the MCP's get tool) and compare the
   title and labels with what you sent. Report any difference.
5. **Report**, always:

```
Bug filed - <ID or link>        (or: Not filed - <reason>)
  Path: <path used>
  Title: <title as stored>
  Labels: <applied> (not applied: <skipped, with reason>)
  Sprint: <name | not requested | failed: reason>
  Parent: <id | none | failed: reason>
  Evidence: <attached files | named for manual attach | none>
```

   A failed create is reported as a failure, with the tool's message verbatim, "nothing was
   created", and the manual text. A failed follow-up (label, sprint, parent, attachment) is listed
   with the manual step that finishes it. Follow the error table in trackers.md.
6. Delete any temp file you made.

## Checklist

- [ ] Settings resolved (tracker, project, environment, role); asked only for what was missing
- [ ] Failing-test input checked: an app bug, not a broken test
- [ ] Title has the configured tags and a symptom-only summary
- [ ] Body has every section in order; expected and actual are comparable line by line
- [ ] No invented step, URL, version, role or ID; guesses flagged with REVIEW
- [ ] No secret, token or personal data in the body or the evidence
- [ ] Severity and priority taken from the configured scales
- [ ] Sprint and epic only where configured and supported; unsupported ones stated
- [ ] Path stated in the preview (MCP, CLI or manual)
- [ ] Preview confirmed with `AskUserQuestion` before anything was created
- [ ] REVIEW markers removed before creating
- [ ] Result reported honestly: link, or failure plus the manual text
