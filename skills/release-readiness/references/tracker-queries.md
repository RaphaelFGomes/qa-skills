# Finding the bugs of a requirement (read-only)

`defects-closed` needs the bugs found while testing a requirement: whether each is open or closed,
its severity, and whether its fix was re-tested. This page explains how to find them without
changing anything in the tracker. The skill only searches and reads: it never creates, edits,
labels, comments on, assigns, transitions or closes an issue.

## Contents

- [The query](#the-query)
- [What to record per bug](#what-to-record-per-bug)
- [Per tracker](#per-tracker)
- [When the tracker cannot be reached](#when-the-tracker-cannot-be-reached)

## The query

1. **Find what links a bug to the requirement** in this tracker: the requirement ID in the title or
   body (bug-report puts the evidence and context in the body), a label, a link or parent field, a
   milestone or fix version for a release. Look at one or two known bugs first if the user can
   name them.
2. **Propose the query** and run it only after the user confirms it. Include closed bugs: a
   closed blocking bug still has to show its re-test.
3. **Raise the result limit.** Search tools return a first page by default (`gh issue list`
   returns 30). Ask for enough results, and say so when the result may be truncated.
4. **Record the query verbatim**, the tool it ran in (`source`) and today's date (`date`) in the
   evidence file. The report prints them, so a reader can run the same query again.

A bug linked from a failed case but missing from the results means the query missed something:
widen it, or add that bug after reading it directly.

## What to record per bug

| Field | Where it comes from |
|---|---|
| `id`, `title`, `url` | The issue itself |
| `state` | `open` or `closed`, as the tracker says. A resolved-but-not-closed state ("Resolved", "Done", "Fixed") is closed only if the team's workflow treats it as done: ask once. `unfiled` for a bug that is not in the tracker (below) |
| `severity` | In order: the `SEVERITY` section of the body (bug-report writes one), a severity label, a severity field. Copy it as written. Nothing says: leave it out, and the report asks for it |
| `retested` | `true` only when something records a re-test after the fix: a comment saying it was verified, a test result on the fixed build (a passing traced test in a CI run after the fix, a manual result dated after it), or the user's own statement (say who and when in the evidence's `notes`). `false` when a record says it was not re-tested or failed again. Otherwise leave it out |

**Closed without a fix.** A bug closed as not planned, won't fix, duplicate or cannot reproduce
was not fixed. Never set `retested: true` for it. Ask the user: a duplicate points to the bug that
was fixed (record that one); a decision not to fix a blocking bug is a waiver of `defects-closed`,
approved by whoever decided, with the date.

**Saved but never filed.** On its manual path, bug-report can save a bug to
`<paths.artifacts>/bugs/<short-kebab-title>-bug.md` without filing it: the file says `Not filed
yet`. The query cannot find such a bug. Grep that folder for the requirement ID, and add each bug
that is still not in the tracker with `state: unfiled`, the file's path as `id`, its title and its
`SEVERITY`. Set `retested: true` only when something records a re-test after its fix (a commit that
names the file, then a passing traced test or a manual result after it), and say what in the
evidence's `notes`.

**Severity names.** `blocking_severities` must use the tracker's own words. When the tracker's
scale differs from `bug_report.severity` (for example numbered severities), ask which values block
and put them in `settings.blocking_severities`.

## Per tracker

Use what `tracker.how` says (`mcp`, `cli` or `manual`); when it is not set, check what is available
(an MCP server's tools, a CLI that is installed and logged in) and ask. The user's existing login
is the only credential used.

**GitHub Issues, gh CLI.** Search open and closed issues, with the fields the evidence needs:

```bash
gh issue list --repo <owner/repo> --search "<ID>" --state all --limit 200 --json number,title,state,stateReason,labels,url,body,closedAt
gh issue view <number> --repo <owner/repo> --json comments,stateReason
```

`--state` defaults to open and `--limit` to 30, so both are needed. `stateReason` tells
`COMPLETED` from `NOT_PLANNED`. Read the comments of closed blocking bugs for the re-test. `--repo`
can be left out inside the repository's checkout.

**GitHub, MCP server.** Use the server's issue search with the same query (`repo:<owner/repo>
is:issue <ID>`), then read each closed blocking issue and its comments. Tool names differ between
servers and versions: list the server's tools and pick its search and read tools.

**Jira.** Through an MCP server's JQL search tool, or a Jira CLI the user has, with a query such
as `project = <KEY> AND issuetype = Bug AND (text ~ "<ID>" OR issue in linkedIssues("<ID>"))`. For
a release, `fixVersion = "<version>"` is often the better link. Severity is often a custom field,
or the team uses priority for it: ask which field holds it, and record its values as written.

**Azure DevOps.** A WIQL query through the Azure DevOps MCP server or the `az boards query` command
of the azure-devops CLI extension (check `az boards query --help` for the flags of the installed
version), for example: `SELECT [System.Id], [System.Title], [System.State],
[Microsoft.VSTS.Common.Severity] FROM WorkItems WHERE [System.WorkItemType] = 'Bug' AND
[System.Title] CONTAINS '<ID>'`. The Severity field holds values such as `2 - High`: set
`blocking_severities` to the values that block.

**GitLab, Linear and others.** Use the tracker's CLI or MCP server if the user has one, after
checking its help for the search and "include closed" options; never guess flags. Otherwise use
the path below.

## When the tracker cannot be reached

Ask the user to run the search in the tracker and paste or export the list: id, title, state,
severity and, for closed blocking bugs, whether the fix was re-tested. Record `source` as "the
user", the query they ran (or "pasted list"), and the date. Do not leave `defects` out when the
user gave a list: an empty list means "no bugs found", while a missing `defects` means "not
checked".
