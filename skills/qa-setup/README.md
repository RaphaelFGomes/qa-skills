# qa-setup

Set up the qa skills for a repository in one step: discover the stack, answer a few questions,
get a commented `.qa-skills.yml` that every other skill reads.

```
/qa:qa-setup
```

(Installed by copying the folder instead of using the plugin? The command is `/qa-setup`.)

## What it does

1. **Discovers your stack** with a bundled script: UI, API, unit and load-test frameworks with the
   versions your lockfiles actually resolve, coverage tools, CI files, where your runners write test
   results and which CI artifact keeps them, the tracker behind your git remote, OpenAPI files and
   docs folders. Env files are listed by name only; their contents are never read.
2. **Asks only what it can't find**: environment names and URLs, roles, the tracker, and folders,
   in one round of at most four questions, with what it found offered first.
3. **Shows the file** before writing it, with a comment on each value saying where it came from
   (`# discovered: playwright.config.ts`, `# you`, `# default`), plus what each skill now knows and
   what will still be asked at run time.
4. **Writes `.qa-skills.yml`** at the repo root after you confirm. If the file already exists, it
   adds what is missing and shows the change as a diff, keeping your keys and comments.

## What you get

A short file with only the values worth pinning: the main UI framework when you have two, your
environments and roles, the tracker, custom folders. Versions and framework defaults are left out,
because the skills discover them on their own every run.

```yaml
version: 1
project:
  name: shop-web                  # discovered: package.json
environments:
  - name: STAGING                 # you
    url: https://staging.example.com
roles:
  default: shopper                # you
e2e:
  framework: playwright           # discovered: playwright.config.ts (1.66.0)
tracker:
  name: GitHub Issues             # discovered: git remote origin
  how: cli
  project: my-org/shop-web
```

The full key list is in the [configuration reference](../../docs/configuration.md).

## Safety

- No secrets, ever: the file is meant to be committed. Tokens and passwords stay in environment
  variables or your framework's git-ignored env files; the file may name the variable, never the
  value.
- Nothing is written before you confirm the preview.
- No network calls. A tracker address it writes to the file, such as `https://dev.azure.com/<org>`
  for Azure DevOps, is used only later, by the skills that file to that tracker.

## Requirements

- Python 3.9 or newer for the discovery script. Without it, the skill discovers by hand and says so.
- Read access to the repo. Nothing is installed or run besides the discovery script.

## Troubleshooting

| Symptom | Fix |
|---|---|
| A framework wasn't found | It may live in an excluded folder (`vendor`, `build`…) or a very large repo hit the scan limit. Tell the skill which folder to look at. |
| The version shows a range like `^1.60.0` | No lockfile was found, so only the declared range is known. Install dependencies or commit the lockfile. |
| Wrong tracker suggested | The hint comes from the git remote. Say which tracker you use; Jira and Linear can't be inferred from a remote. |
| You want a clean file without comments | Ask for it in the preview. |
