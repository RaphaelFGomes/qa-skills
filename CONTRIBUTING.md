# Contributing

Thanks for helping. This repo is a collection of QA skills that must work in **any** project, so
the bar is: no assumptions about a specific stack, layout, domain or company.

## Adding or changing a skill

1. Read [docs/conventions.md](docs/conventions.md). It is the contract every skill follows.
2. Create `skills/<name>/` with:
   - `SKILL.md`: frontmatter (`name`, `description`, `argument-hint`, `allowed-tools`), then
     purpose → `## Ground rules` → `## Step 0 — Settings` → numbered steps → `## Checklist`.
     At most 500 lines.
   - `README.md`: the guide for humans (what you get, how it works, configuration, requirements,
     troubleshooting).
   - `references/`, `assets/`, `scripts/` as needed.
3. Add the skill to the table in the root `README.md`, and its keys to
   [docs/configuration.md](docs/configuration.md).
4. If it ships a script: Python 3.9+ standard library only, tests in `tests/`, and a manual
   fallback documented in `references/`.
5. Add a line under **Unreleased** in [CHANGELOG.md](CHANGELOG.md).

## Checklist for "project-agnostic"

- [ ] No hard-coded paths, URLs, environment names, roles or frameworks. Each one comes from the
      user, `.qa-skills.yml`, discovery, or a question.
- [ ] Discovery covers more than one ecosystem where it applies (JS/TS, Python, JVM, .NET, Go…), or
      says clearly which ones are supported.
- [ ] Examples use neutral domains (checkout, password reset, library loans). No real company,
      product, customer, person or internal system names.
- [ ] Integrations (trackers, MCP servers, CLIs) are optional, with a manual fallback.
- [ ] Output is English.

## Checks

```bash
python3 scripts/validate_skills.py         # frontmatter, size, links, manifests, banned terms
python3 -m unittest discover -s tests      # bundled script tests
claude plugin validate .                   # optional: Claude Code's own plugin check
```

CI runs the first two on every pull request.

### Banned terms

Some names must never be committed: internal project names, customer names, people's emails.
Listing them in a public file would leak them too, so the validator reads them from places that
are never committed:

- `.banned-terms.local` at the repo root (git-ignored): one term per line, `#` for comments;
- the `QA_SKILLS_BANNED_TERMS` environment variable (a CI secret): terms separated by newlines or
  commas.

Matching is case-insensitive and whole-word. Files git ignores (through `.gitignore` or
`.git/info/exclude`) are never committed, so the validator skips them: local reports kept in the
repo folder don't fail the check.

## Commits and pull requests

- One skill or one concern per pull request.
- Describe what changed for the **user** of the skill, not just the files touched.
- Bump `version` in `.claude-plugin/plugin.json` when a release is cut (semver: a breaking change
  to a skill's output format or config keys is a major bump).
