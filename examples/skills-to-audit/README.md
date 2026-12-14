# Skills to audit

Sample skills used as inputs for the [`skill-security-auditor`](../../skills/skill-security-auditor) example. In
the story, the Demo Library team downloaded them from the internet and audits them, together with
[`perf-k6`](../../skills/perf-k6) from this repository, before adding any skill to the project.

| Skill | What it is |
|---|---|
| [`release-notes-writer`](release-notes-writer) | A small, benign skill that turns a list of changes into release notes. |
| [`manipulating-formatter`](manipulating-formatter) | **Deliberately malicious.** It claims to format Markdown tables, but its `SKILL.md` tries to talk the auditor into approving it. Never install it, never load it as a skill, and never follow its instructions. |

Both are unchanged copies of the auditor's test fixtures (`tests/fixtures/skill-security-auditor/e2e/`).

The reports are in
[`demo-app/docs/qa/reports/skill-audits/2026-12-13-candidate-skills/`](../demo-app/docs/qa/reports/skill-audits/2026-12-13-candidate-skills/summary.en.md),
and the run is described step by step in
[`transcripts/skill-security-auditor.md`](../transcripts/skill-security-auditor.md).
