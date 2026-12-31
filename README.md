# QA Skills

**Project-agnostic skills that help QA engineers plan, automate, measure and report testing with AI
coding agents.**

Each skill is a folder of instructions (plus templates and scripts where they help) that teaches
the agent one QA task end to end. The skills read your repo to learn its stack and conventions, ask
when they can't find something, and show you a preview before they write anything.

They're built for [Claude Code](https://claude.com/claude-code) and follow the open
[Agent Skills](https://agentskills.io) format, so other agents that support it can use them too.

**New to the skills?** Watch a short overview (under 3 minutes, with captions) of what they do and
how they fit together:
[English](https://github.com/RaphaelFGomes/qa-skills/releases/download/v0.2.0/qa-skills-explainer-en.mp4) ·
[Português (Brasil)](https://github.com/RaphaelFGomes/qa-skills/releases/download/v0.2.0/qa-skills-explainer-pt-BR.mp4).

---

## Skills

| | Skill | What it does | Status |
|---|---|---|---|
| **Plan** | [`test-strategy-mindmap`](skills/test-strategy-mindmap) | Requirement → test-strategy mindmap with every case tagged by the layer that should prove it. Writes `.txt` (Miro), `.html` (PNG/SVG export) and `.mm` (Freeplane/XMind). | ✅ |
| | [`acceptance-criteria`](skills/acceptance-criteria) | Mindmap → Gherkin acceptance criteria, as Markdown and as wiki-safe plain text, with each case's test layer kept as a tag. | ✅ |
| | [`business-rule-slide`](skills/business-rule-slide) | Business rule → a presentation-ready slide (entry points, conditions, outcomes) as HTML with PNG/SVG export, after an ambiguity check. | ✅ |
| **Build** | [`e2e-cypress`](skills/e2e-cypress) | Mindmap, ACs or a description → Cypress specs that follow your repo's conventions. | ✅ |
| | [`e2e-playwright`](skills/e2e-playwright) | The same, for Playwright Test (TypeScript). | ✅ |
| | [`e2e-selenium`](skills/e2e-selenium) | The same, for Selenium WebDriver: Java and Python from zero, any binding when tests already exist. | ✅ |
| | [`api-cypress`](skills/api-cypress) | `[API]` cases, ACs, an OpenAPI file or a description → Cypress API tests: contract, CRUD, validation, auth, filters, sorting, pagination. | ✅ |
| | [`api-playwright`](skills/api-playwright) | The same, for Playwright Test (no browser). | ✅ |
| **Report** | [`coverage-report`](skills/coverage-report) | Runs or reads coverage for any stack; manager summary, developer worklist and technical appendix in one HTML report. | ✅ |
| | [`risk-prioritization`](skills/risk-prioritization) | Re-ranks coverage gaps by risk (criticality, churn, blast radius, defect history) into manager and developer HTML reports. | ✅ |
| | [`test-pyramid`](skills/test-pyramid) | The shape of your suite, per feature: healthy, inverted, hollow, redundant. Flags rules tested only through the UI. | ✅ |
| | [`test-failure-triage`](skills/test-failure-triage) | Failed tests from CI or a local run, grouped by cause: probable app bug, test problem, environment, or needs investigation, each with its evidence. Finds flaky tests across runs and lists what to do next. | ✅ |
| | [`release-readiness`](skills/release-readiness) | A requirement or a release checked against the QA Definition of Done, with a traceability matrix from each case to its tests and latest result. The release decision stays with the stakeholder. | ✅ |
| **Measure** | [`perf-ui`](skills/perf-ui) | Page-load and flow performance in a real browser (Chrome DevTools, Playwright or Safari MCP) against Core Web Vitals budgets. | ✅ |
| | [`perf-locust`](skills/perf-locust) | Load, stress, spike, soak and scalability tests with Locust, and an HTML report with a plain-language diagnosis. | ✅ |
| | [`perf-k6`](skills/perf-k6) | The same, with k6. | ✅ |
| | [`a11y-audit`](skills/a11y-audit) | WCAG 2.2 accessibility audit of pages and UI states in a real browser (Chrome DevTools, Playwright or Safari MCP): automated checks, a 320 px reflow check, an optional keyboard walk, and the checks a person still has to make. | ✅ |
| **File** | [`bug-report`](skills/bug-report) | A strict, greppable bug report, filed in your tracker (MCP, CLI or copy-paste) after you confirm. | ✅ |
| | [`test-suite-export`](skills/test-suite-export) | Mindmap → step-by-step test cases as CSV and Markdown, or a suite created in your test-management tool. | ✅ |
| **Setup** | [`qa-setup`](skills/qa-setup) | Discovers your stack and writes `.qa-skills.yml` for every other skill. | ✅ |
| **Secure** | [`skill-security-auditor`](skills/skill-security-auditor) | Audits any Agent Skill (folder, archive, Git repo or pasted text) and returns APPROVED or REJECTED, fail-closed: 66 checks mapped to CWE, MITRE ATT&CK and ATLAS, OWASP LLM and Agentic Top 10, NIST and CIS, plus known-CVE checks of its dependencies. Never runs the audited code. Reports in English and Portuguese. | ✅ |

The skills chain together but each one also works alone:

```
requirement ─► test-strategy-mindmap ─┬─► acceptance-criteria
                                      ├─► e2e-cypress | e2e-playwright | e2e-selenium   ([E2E] cases)
                                      ├─► api-cypress | api-playwright                  ([API] cases)
                                      └─► test-suite-export

coverage-report ─► risk-prioritization     test-pyramid · perf-ui · perf-locust · perf-k6 · a11y-audit

failing tests ─► test-failure-triage ─► bug-report        business-rule-slide · qa-setup

mindmap + test results + bugs + reports ─► release-readiness

any third-party skill ─► skill-security-auditor ─► APPROVED / REJECTED
```

How they fit into a team's day-to-day work (who reviews what, the stakeholder sign-off, a QA
Definition of Ready and Done, and how corrections flow back into the skills) is described step by
step in [docs/qa-process.md](docs/qa-process.md), with links to a real run of each step.

---

## Install

The same skills work in any repo. Pick the way that fits how you work; every way gives you the
same skills, `skill-security-auditor` included.

| Way | Best for | Updates |
|---|---|---|
| [Plugin, for yourself](#plugin-for-yourself) | One person, any number of projects | From the `/plugin` menu |
| [Plugin, for a whole team](#plugin-for-a-whole-team) | Everyone who works on one repo | From the `/plugin` menu |
| [Copied folders](#copied-folders) | One or a few skills, no plugin system | Copy again from a newer release |
| [Your organization's copy](#your-organizations-copy) | One standard set, with your own rules | You choose when to take upstream changes |

### Plugin, for yourself

```
/plugin marketplace add RaphaelFGomes/qa-skills
/plugin install qa@qa-skills
```

Skills are then available in every project as `/qa:<skill>`, for example `/qa:test-strategy-mindmap`
or `/qa:skill-security-auditor`. You can also describe what you want in plain words: each skill's
description tells the agent when to use it.

To update, open `/plugin`, select `qa` and choose **Update now**. What changed is in
[CHANGELOG.md](CHANGELOG.md).

### Plugin, for a whole team

Commit this as `.claude/settings.json` in the repo, or add the two keys to the one you have:

```json
{
  "extraKnownMarketplaces": {
    "qa-skills": {
      "source": { "source": "github", "repo": "RaphaelFGomes/qa-skills" }
    }
  },
  "enabledPlugins": {
    "qa@qa-skills": true
  }
}
```

When a teammate opens the project and trusts the folder, Claude Code prompts them to install the
marketplace and the plugin, so everyone gets the same skills without typing a command.

### Copied folders

Each skill is a self-contained folder (material that several skills share is duplicated, not
linked), so you can copy all of them or only the ones you need:

```bash
# a release tag, so you know exactly what you copied
src=$(mktemp -d) && git clone --depth 1 --branch v0.2.0 https://github.com/RaphaelFGomes/qa-skills.git "$src"

# every skill, for one project (commit them so the whole team gets them)
mkdir -p .claude/skills && cp -R "$src"/skills/* .claude/skills/

# every skill, for every project on your machine
mkdir -p ~/.claude/skills && cp -R "$src"/skills/* ~/.claude/skills/

# or one skill, for example the security auditor
mkdir -p .claude/skills && cp -R "$src"/skills/skill-security-auditor .claude/skills/
```

Copied skills are invoked without the prefix: `/test-strategy-mindmap`, `/skill-security-auditor`.
Copies don't update themselves: to upgrade, read the [changelog](CHANGELOG.md) and copy again from
a newer release tag. Keep a copy of [LICENSE](LICENSE) with them; the MIT license asks for its
notice to travel with the code.

### Your organization's copy

To give many repos one standard set, with rules of your own:

1. Fork or mirror this repository to your organization's Git host, for example
   `https://git.example.com/qa/qa-skills.git`.
2. Teams install from your copy instead of this one:
   `/plugin marketplace add https://git.example.com/qa/qa-skills.git`, then
   `/plugin install qa@qa-skills`. In the team settings above, use
   `"source": { "source": "git", "url": "https://git.example.com/qa/qa-skills.git" }`.
3. Tighten `skill-security-auditor` for your organization ([below](#skill-security-auditor-in-another-project)).
   Keep `scripts/` and `tests/` in your copy, and run `python3 scripts/validate_skills.py` and
   `python3 -m unittest discover -s tests` after every change, as this repo's CI does.
4. Take upstream changes when you choose, then bump `version` in `.claude-plugin/plugin.json` so
   installed copies pick them up.

If your organization's managed settings restrict marketplaces (`strictKnownMarketplaces`), ask
your administrators to allow this one or your copy.

### What each project needs

- **Claude Code.** The skills follow the open Agent Skills format, so other agents that support it
  can load them, but they are written and tested for Claude Code.
- **Python 3.9 or newer** for the bundled scripts. They use only the standard library, so there is
  nothing to install. Skills that have a manual fallback say so and continue without Python;
  `skill-security-auditor` cannot give a verdict without it, because its scripts make the decision.
- **Network access only where a skill needs it.** `skill-security-auditor` queries
  `api.github.com` (GitHub Advisory Database) and `raw.githubusercontent.com` (CISA KEV catalogue)
  for its dependency checks; offline they are inconclusive, so a skill with dependencies is
  rejected. The other skills contact only the trackers and environments you configure.

### Set up each project

Run `/qa:qa-setup` once per repo. It discovers the stack and writes a commented `.qa-skills.yml`
for you to review; commit it so the whole team shares the same settings. It never contains
secrets. Details in [Configuration](#configuration).

### `skill-security-auditor` in another project

It works the same in any repo. A few things are worth deciding up front:

- **Where reports go:** `security_audit.reports_dir` in `.qa-skills.yml` (default
  `<paths.reports>/skill-audits`).
- **A stricter policy**, for example rejecting medium-severity findings too. Point
  `security_audit.policy` at a file like this one; the auditor refuses any file that would loosen
  its bundled rules:

  ```json
  { "schema": "policy/1", "version": "1.0.0", "reject_severities": ["CRITICAL", "HIGH", "MEDIUM"] }
  ```

- **Checks of your own**, written as data, not code: see
  [ADDING-CHECKS.md](skills/skill-security-auditor/docs/ADDING-CHECKS.md). The skill's
  `scripts/validate_checks.py` validates them.
- **Fresh catalogues:** vulnerability data is queried live, but the catalogue IDs the checks cite
  (ATT&CK, OWASP, CWE…) ship with the skill. Its self-review flags them after 90 days and proposes
  updates. With the plugin or your organization's copy you update in one place; with copied
  folders, in every project.
- **A habit worth adopting:** audit any third-party skill before you add it to a project, for
  example `/qa:skill-security-auditor ./downloads/report-helper`.

More in the skill's [README](skills/skill-security-auditor/README.md).

---

## Quick start

```
/qa:test-strategy-mindmap @docs/requirements/checkout-coupons.md
```

Review the preview, answer its open questions, confirm. You get the mindmap in three formats under
`docs/qa/<id>/`. Then:

```
/qa:e2e-playwright docs/qa/proj-123/proj-123-mindmap.txt
```

Use the E2E skill for your framework (`e2e-cypress`, `e2e-playwright` or `e2e-selenium`). It reads
your existing specs to learn the house style, shows a plan, and writes the specs once you confirm.

---

## Examples

Every skill's real output on one requirement: a small library-loans app taken from a test strategy
to running suites, load tests, reports, a bug report and a security audit. Browse the
[gallery](https://raphaelfgomes.github.io/qa-skills/), or start from
[examples/README.md](examples/README.md).

---

## Configuration

None is required. Skills discover what they need from the repo and ask for the rest. To skip the
questions, add a `.qa-skills.yml` at your repo root:

```yaml
project:
  glossary: [SKU, PDP]
paths:
  artifacts: docs/qa
environments:
  - name: DEV
    url: https://dev.example.com
  - name: STAGING
    url: https://staging.example.com
e2e:
  framework: playwright
```

Full reference: [docs/configuration.md](docs/configuration.md).

---

## What every skill guarantees

1. **Preview before writing.** Nothing is written to disk or sent to a tracker until you confirm.
2. **No fabrication.** No invented test cases, IDs, selectors, endpoints or metrics. If a skill
   can't read or discover a value, it asks.
3. **Guesses are flagged** with `<!-- REVIEW -->` in the preview, never hidden.
4. **No secrets.** Credentials come from your environment, never from the chat or committed files.
5. **English output**, whatever language you prompt in, so artifacts can be shared across teams.
6. **Self-contained HTML.** Every report or visual is a single file with inline CSS/JS: it works
   offline and can be sent as an attachment.

More detail: [docs/conventions.md](docs/conventions.md).

---

## Repository layout

```
skills/<name>/
├── SKILL.md        instructions the agent follows (kept short)
├── README.md       the guide for humans
├── references/     detail the agent loads only when needed
├── assets/         templates the skill fills in
└── scripts/        deterministic helpers (Python standard library only)
docs/               configuration, shared conventions and the QA process
scripts/            repo tooling (skill validator)
tests/              tests for bundled scripts
```

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the skill checklist, then
run `python3 scripts/validate_skills.py` and `python3 -m unittest discover -s tests` before opening a
pull request.

## License

[MIT](LICENSE)
