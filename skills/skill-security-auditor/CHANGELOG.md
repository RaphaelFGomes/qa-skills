# Changelog — skill-security-auditor

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow semantic
versioning for the auditor and its check catalogue together:

- **Major**: a change that loosens a decision rule in `policy.json`, removes a check without a
  replacement, or changes an output format incompatibly. Needs explicit maintainer approval.
- **Minor**: new checks, new detectors, stricter severities or blocking flags, deprecated checks,
  catalogue version updates.
- **Patch**: pattern fixes for false positives or negatives, wording, documentation.

## [1.0.1] - 2026-12-13

### Fixed

- Run folders and reports no longer reveal local account names or machine folders. A local input
  is recorded as typed when relative, with the home folder as `~` when absolute, and by name only
  when it is in the temporary folder. `finalize --cleanup` now also deletes the self-audit copy and
  removes the snapshot paths from `run.json`, `inventory.json` and `semantic-tasks.json`; a cleaned
  run can't be finalized again. `semantic-tasks.json` names its answer file without a path.

## [1.0.0] - 2026-12-12

### Added

- Fail-closed audit of Agent Skills with a binary APPROVED or REJECTED verdict per skill, bound to
  the content hash.
- 66 declarative checks in 14 categories, each with plain questions and remediation in English and
  Brazilian Portuguese, and references to MITRE ATT&CK 20.1, MITRE ATLAS 2026.11, CWE 5.0,
  CAPEC 3.9, OWASP LLM Top 10 2026, OWASP Agentic Top 10 2026, OWASP Agentic AI Threats and
  Mitigations 1.1, OWASP Top 10 2025, OWASP ASVS 5.0.0, NIST SP 800-53 Rev 5, NIST SSDF 1.1,
  NIST AI RMF 1.0 and CIS Controls v8.0, all verified in the catalogue owners' official data.
- Input from folders, archives, Git repositories and pasted text, with safe extraction and a
  hardened clone; nothing from an audited skill is ever executed.
- Static analysis (patterns on raw and revealed text, Python syntax trees, hidden characters,
  confusables, hidden Markdown, encoded payloads, URLs, frontmatter, inventory), dependency audit
  (GitHub Advisory Database, CISA KEV, optional OSV), and a recorded semantic stage answered by the
  model with verified evidence.
- Deterministic decision script with a stricter-only policy, and reports in Markdown, HTML and
  JSON in both languages, plus a consolidated summary.
- Self-audit and self-review (catalogue age, source versions, coverage, known issues, proposals as
  diffs that are never applied automatically).
