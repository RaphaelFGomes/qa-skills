# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this repo is

A collection of project-agnostic QA skills (Agent Skills format), shipped as the Claude Code plugin
`qa`. Each skill lives in `skills/<name>/`. Read [docs/conventions.md](docs/conventions.md) before
creating or changing a skill: it's the contract every skill follows.

## Rules

- **Project-agnostic.** No hard-coded paths, URLs, environments, roles, frameworks or domain terms.
  Values come from the user, `.qa-skills.yml`, discovery, or a question.
- **Neutral examples only**: generic domains (checkout, password reset, library loans). Never a
  real company, product, customer, person or internal system name.
- **English** for everything in the repo: skills, docs, code, examples, commit messages. Two
  exceptions are bilingual (English and Brazilian Portuguese) by design: `skill-security-auditor`,
  whose reports, README and check texts come in both languages, and the README of the
  `e2e-playwright` scaffold (`skills/e2e-playwright/assets/scaffold/README.pt-BR.md`).
- **SKILL.md** stays under 500 lines, with a description of at most 1024 characters. `allowed-tools`
  pre-approves only read-only tools and the skill's own scripts.
- **Bundled scripts**: Python 3.9+ standard library only, with tests in `tests/`.
- **Shared files** (listed in `SHARED_FILES` in `scripts/validate_skills.py`, such as the E2E
  skills' `references/principles.md`) must stay identical: edit one copy, then copy it to the others.
- **`.banned-terms.local`** is git-ignored. Never commit it, and never copy its contents into a
  tracked file.
- **Don't commit or push** unless the user asks.

## Before finishing any change

```bash
python3 scripts/validate_skills.py
python3 -m unittest discover -s tests
claude plugin validate .
```

All three must pass. When a skill is added or renamed, also update the skills table in
`README.md`, "Keys by skill" in `docs/configuration.md`, and `CHANGELOG.md`.
