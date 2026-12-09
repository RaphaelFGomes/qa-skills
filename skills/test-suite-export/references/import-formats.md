# Delivering the suite

Pick by the target tool. All paths start from the same cases file (see
[case-format.md](case-format.md)). What was verified for each tool is in
[trackers.md](trackers.md); anything marked not verified there is delivered as a file.

## Contents

- [Always available: CSV, Markdown, JSON](#always-available-csv-markdown-json)
- [Azure Test Plans through the MCP server](#azure-test-plans-through-the-mcp-server)
- [Qase through its API](#qase-through-its-api)
- [TestRail, Xray for Jira, Zephyr Scale](#testrail-xray-for-jira-zephyr-scale)

## Always available: CSV, Markdown, JSON

`render --format csv,md` works for every tool. The skill always offers it, even when it creates
the suite directly, because the files are the record of what was sent.

## Azure Test Plans through the MCP server

Needs the `microsoft/azure-devops-mcp` server connected, with its test-plan tools visible. There
is no CLI path. Read each tool's schema in the session; the parameters used here come from the
server's source.

1. **Project and plan.** Ask for the project (`test_management.project`). List plans with
   `testplan` (`list_plans`). If the user wants a new plan, `testplan_test_plan_write`
   (`create`) needs `project`, `name` and `iteration` (an iteration path the user gives or you
   list with the `work` tool); never invent the iteration.
2. **Suite.** `testplan_test_suite_write` (`create`) with `project`, `planId`, `parentSuiteId`
   (the plan's root suite, found with `list_suites`) and `name` (prefix and name).
3. **Cases.** For each case, `testplan_test_case_write` (`create`) with `project`, `title` and
   `steps`, using the payload from `render --format azure`: the `steps` string is
   `1. action|expected`, one step per line. The server's create call takes only title, steps,
   priority, area path and iteration path, so test data and preconditions go into the work item's
   description afterwards: `wit_work_item_write` (`update`) setting `System.Description`.
4. **Add to the suite.** `testplan_test_suite_write` (`add_test_cases`) with `planId`, `suiteId`
   and the created case IDs.

Stop at the first failure and report what exists (see the error table in trackers.md).

## Qase through its API

Needs a Qase API token in an environment variable (the user says which one) and the project code.
Calls use `curl`, base URL `https://api.qase.io/v1`, header `Token`.

1. Check the variable without printing it: `[ -n "$QASE_API_TOKEN" ]` (use the variable the user
   named). If it is empty, stop and tell the user to export it.
2. **Suite**: write `{"title": "<prefix and name>"}` (plus `description` if wanted) to a temp
   file and `POST /suite/{code}` with `-H "Token: $QASE_API_TOKEN" -H "Content-Type:
   application/json" --data @file`. The response is `{"status": true, "result": {"id": N}}`.
   Use `result.id`.
3. **Cases**: `render --format qase --qase-suite-id N`, then `POST /case/{code}/bulk` with the
   generated file as the body. The response lists the created IDs in `result.ids`. Titles over
   255 characters and cases without steps are rejected by the script before anything is sent.
4. Read `status` in every response. `"status": false` or an HTTP error is a failure: show the
   body, say nothing was created by that call, and stop.

Qase's `severity`, `priority`, `type` and custom fields are numeric IDs that differ per
workspace; the payload leaves them out, and the skill says so.

## TestRail, Xray for Jira, Zephyr Scale

No integration was verified for these, so the skill delivers files and hands over:

1. Run `render --format csv,md` and report the paths.
2. Tell the user to use the tool's own CSV import: in TestRail the CSV import in the project's test
   cases area; in Xray the test importer for Jira; in Zephyr Scale its test case import. The wizard
   lets the user map the columns: `Title` to the case title, `Section` or `Area` to the folder or
   section, `Preconditions`, `Steps`, `Expected result`, `Labels`. The skill does not claim the
   exact menu names or required columns, because they differ per version and were not checked:
   point the user to the tool's documentation for those.
3. If the wizard needs one row per step, the CSV does not fit: offer the Markdown, or ask the
   user for the column layout their wizard shows and write a CSV for it (a one-off, with a
   `<!-- REVIEW -->` on the layout).
4. If the user has an MCP server for the tool connected, use its tools as the session shows them,
   after a preview, and treat every field name as unverified.

## What every path reports

The path used, the suite's ID or link, each case with its ID or link, what failed, and the file
paths. Never an ID the tool did not return.
