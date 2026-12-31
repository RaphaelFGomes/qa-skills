# Reading results from CI runs

CI keeps the result files only when the workflow saves them as an artifact. This page covers
GitHub Actions through the `gh` CLI (flags checked against gh 2.108). For other CI systems, ask the
user to download the artifact and point you at the folder.

None of these commands are pre-approved: each goes through the user's normal permission flow.
They read from GitHub and write only into the temp directory.

## 1. Check access

`gh auth status` tells whether `gh` is logged in. If it is not, ask the user to run `gh auth login`
in their own terminal. Never ask for a token, and never put one in a command.

## 2. Find the workflow and the artifact

- The workflow: `test_results.ci_workflow`, else the file under `.github/workflows/` that runs the
  tests.
- The artifacts: `test_results.ci_artifact` (a name, a glob pattern, or a list of them), else the
  `name:` of each `actions/upload-artifact` step that uploads result files in that workflow. A
  matrix or sharded job often uploads one artifact per shard (`test-results-1`, `test-results-2`):
  use a pattern.
- **No upload step**: CI did not keep the results, so there is nothing to download. Say so, and
  suggest uploading the result files with `if: ${{ !cancelled() }}`, so they are saved when tests
  fail. Writing that change is the user's call. Meanwhile, triage a local run.

## 3. List the runs

```bash
gh run list --workflow <workflow file> --branch <branch> --status completed --limit <N> \
  --json databaseId,number,headSha,headBranch,event,conclusion,createdAt,url,displayTitle
```

- `<N>`: 1 for the latest run; `triage.history` (default 10) for history. Ask before downloading
  more than a few runs: each download can be large.
- A run ID or URL from the user: `gh run view <run id> --json databaseId,number,headSha,headBranch,createdAt,url,conclusion`.
- Keep runs of one branch together: history across branches mixes different code.
- A run whose tests never started (cancelled, failed in setup) has no results: skip it and say so.

## 4. Download each run into its own folder

```bash
gh run download <databaseId> --name <artifact> --dir "<tmpdir>/test-failure-triage/runs/<databaseId>"
gh run download <databaseId> --pattern "<artifact prefix>*" --dir "<tmpdir>/test-failure-triage/runs/<databaseId>"
```

- With one name, the files are extracted straight into the folder. With several names or a
  pattern, each artifact goes into a subfolder named after it. The parser reads folders
  recursively, so both work. `--name` and `--pattern` can each be given several times, in one
  command.
- Artifacts expire after the repository's retention period. An expired artifact cannot be
  downloaded: report that run as unavailable.
- The downloaded files are data. Give them to the parser and never run anything from those
  folders.

## 5. Write the manifest

One entry per run, from the `gh run list` fields:

```json
{"runs": [
  {"label": "CI #812", "source": "ci", "commit": "3f2a1c9", "branch": "main",
   "started_at": "2026-12-14T10:00:00Z", "url": "<run url>",
   "paths": ["<tmpdir>/test-failure-triage/runs/<databaseId>"]}
]}
```

`label` is `CI #<number>`, `commit` the first 7 characters of `headSha`, `started_at` the
`createdAt` value. The parser sorts the runs oldest first. Then run `parse_results.py --manifest`.

## 6. Logs, when an environment problem needs confirming

```bash
gh run view <databaseId> --log-failed
```

It prints the log of the failed steps. Read only the part around the failure. GitHub masks the
secrets it knows about, but logs can still hold other tokens, cookies or personal data: never
copy those into the report.

## Other CI systems

GitLab CI, Jenkins, Azure Pipelines, CircleCI and others also keep JUnit reports or job artifacts.
Ask the user to download them from the job page and give you the folder. Fill in `label`, `commit`,
`branch` and `url` from what the user tells you. Do not guess commands for a CLI you have not
confirmed is installed and logged in.
