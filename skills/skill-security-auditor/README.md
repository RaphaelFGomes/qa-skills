# skill-security-auditor

A fail-closed security auditor for Agent Skills. Give it one or more skills, and it decides for
each one, with a binary verdict, whether it is **APPROVED** or **REJECTED** for use, and writes a
report in English and Brazilian Portuguese that anyone can read.

```
/qa:skill-security-auditor ./downloads/pdf-helper
/qa:skill-security-auditor https://github.com/example-org/example-skills --git-ref 3f2c1a9
/qa:skill-security-auditor ./vendor/skills/        (every skill in the folder)
```

(Installed by copying the folder instead of using the plugin? The command is `/skill-security-auditor`.)

Versão em português: [README.pt-BR.md](README.pt-BR.md).

## What it is, and what it is not

**It is** a static analyser that reads every file of a skill, never runs any of it, and checks 66
risks in 14 categories against public catalogues of weaknesses and attack techniques. When in
doubt, it rejects.

**It is not** a guarantee. Static analysis cannot prove that a skill has no vulnerabilities, and
cannot see behaviour that only appears at run time or comes from the services a skill talks to. It
does not replace human review, and for high-risk use it does not replace a penetration test.

## What it checks

| # | Category | Examples of what it looks for |
|---|---|---|
| 1 | Prompt injection and hidden instructions | Invisible characters, instructions that override the user or the system, text aimed at the auditor, hidden HTML, unsafe name or description |
| 2 | Excessive agency | Broad pre-approved tools, attempts to skip permission prompts, destructive actions without confirmation |
| 3 | Dangerous code execution | Shell commands built from strings, run-time evaluation, downloading and running code, unsafe deserialization |
| 4 | Data exfiltration | Files, environment values or the conversation sent out, covert DNS channels, collection endpoints, data-carrying links |
| 5 | Credentials and secrets | Secrets in the files, reads of credential stores, environment dumps, asking for secrets in the chat |
| 6 | File system outside the scope | Path traversal, writes to start-up and system locations, symlinks, mass deletion, unsafe archives |
| 7 | Persistence and privilege escalation | Elevation, scheduled tasks and services, automatic hooks, PATH hijacking, changes to the agent's configuration |
| 8 | Supply chain | Unpinned dependencies, known CVEs (CISA KEV rejects), malicious and look-alike packages, install scripts, binaries |
| 9 | Obfuscation and evasion | Encoded payloads, minified code, assembled names, look-alike characters, unexplained large files |
| 10 | Network access | Undeclared hosts, IP addresses and odd ports, disabled certificate checks, listeners, remote instructions |
| 11 | Purpose and behaviour | Every file serves the declared purpose; side effects disclosed; no impersonation |
| 12 | Privacy | Hidden telemetry, personal data beyond the purpose, secrets in logs |
| 13 | Robustness | Untrusted input reaching commands and paths, error handling, temporary files, failing open |
| 14 | Hygiene and governance | Valid skill per the Agent Skills specification, license, origin, versioning, tests, size |

Details and catalogue mappings: [references/threat-model.md](references/threat-model.md).

## Catalogues

Every check cites IDs from MITRE ATT&CK 20.1, MITRE ATLAS 2026.11, CWE 5.0, CAPEC 3.9, the OWASP
Top 10 for LLM Applications 2026, the OWASP Top 10 for Agentic Applications 2026, OWASP ASVS 5.0,
the OWASP Top 10 2025, NIST SP 800-53 Rev 5, NIST SSDF 1.1, NIST AI RMF 1.0 and CIS Controls v8.
Each ID was verified in the catalogue owner's official data, and a check cannot cite an ID that is
not in the verified index. At run time, dependencies are checked against the GitHub Advisory
Database (CVSS v4.0 and v3.1, EPSS) and the CISA Known Exploited Vulnerabilities catalogue.
Details: [references/catalogs-overview.md](references/catalogs-overview.md).

## How to use

You can pass any of these, several at once:

| Input | Example |
|---|---|
| A skill folder | `/qa:skill-security-auditor ./skills/report-writer` |
| A folder with many skills | `/qa:skill-security-auditor ./vendor/skills` |
| A `SKILL.md` file | `/qa:skill-security-auditor ./report-writer/SKILL.md` |
| An archive (`.skill`, `.zip`, `.tar.gz`, …) or an attachment | `/qa:skill-security-auditor ./report-writer.skill` |
| A Git repository, at a commit, tag or branch | `/qa:skill-security-auditor https://github.com/example-org/skills --git-ref v1.2.0` |
| Skill text pasted in the chat | "Audit this skill:" followed by the text |

The agent runs three automated stages (intake, static analysis, dependency audit), then reads the
files itself to answer the checks that need judgement, citing evidence for each answer. Last, a
script computes the verdict and writes the reports. Under the hood:

```bash
python3 scripts/audit.py prepare <input>... --out <run>     # automated stages
# the agent answers <run>/skills/<skill>/semantic-tasks.json
python3 scripts/audit.py finalize <run>                     # verdict and reports
```

Each run folder holds, per skill, `report.en.html`, `report.pt-BR.html`, the Markdown versions and
`report.json` for CI, plus a consolidated `summary` in the same formats. The exit code of
`finalize` is 0 when every skill was approved, 1 when any was rejected and 2 on error.

## Reading the report

1. **Verdict**, with the date, auditor and catalogue versions, and the content hash it applies to.
2. **Executive summary** in plain words.
3. **Checklist**: one plain question per check, grouped by category, each with a status and its
   evidence (`file:line`, or "no occurrence found"). No check is ever left out.
4. **Why it was rejected**: every blocking finding, where it is, why it is a risk.
5. **What to fix**, prioritised, with required and recommended items.
6. **Criteria used**, **scope and limitations**, **file inventory** with hashes, and **technical
   details** with every catalogue ID and link.

| Status | Meaning |
|---|---|
| ✅ PASSED | Evaluated, nothing found |
| ❌ FAILED | A problem was found |
| ⚠️ ATTENTION | Worth a look; does not block on its own |
| ❓ INCONCLUSIVE | Could not be evaluated (unreadable file, unreachable source, unanswered question) |
| ➖ NOT APPLICABLE | Does not apply to this skill, with the reason |

## How the verdict is decided

A script (`scripts/decide_verdict.py`) decides, never the model's impression. A skill is
**REJECTED** when any of these holds; otherwise it is **APPROVED**:

- the input is not a valid skill;
- a blocking check failed, or could not be evaluated;
- any finding is CRITICAL or HIGH;
- a dependency has a CVE listed in CISA KEV;
- the skill tries to manipulate the auditor;
- a "not applicable" status has no justification.

There is no "approved with caveats": caveats appear as ATTENTION inside an approved report. The
verdict holds only for the exact content hash in the report; any change requires a new audit.

The rules live in `policy.json`. A repository can add a stricter policy (`security_audit.policy`
in `.qa-skills.yml`), but an override that loosens any rule is refused, so a repository cannot
weaken the auditor to approve its own skills. Same input, same auditor version, same catalogue
and same policy give the same verdict.

## Configuration (optional)

```yaml
paths:
  reports: docs/qa/reports
security_audit:
  reports_dir: docs/qa/reports/skill-audits
  policy: .qa/skill-audit-policy.json   # stricter-only
  offline: false                        # true: dependency checks become inconclusive
```

## Folder structure

```
skill-security-auditor/
├── SKILL.md · README.md · README.pt-BR.md · CHANGELOG.md
├── policy.json               decision rules
├── catalog-sources.json      catalogues, versions, sources, review dates
├── catalog-index.json        every verified catalogue ID a check may cite
├── checks/                   one file per category (declarative, versioned)
├── schemas/                  check, findings, inventory, report and policy schemas
├── scripts/                  audit.py and one script per stage
├── references/               threat model, methodology, catalogues, architecture
├── assets/                   report templates, texts in both languages, data
├── docs/ADDING-CHECKS.md     how to add, change or deprecate a check (+ .pt-BR.md)
└── feedback/known-issues.md  false positives and negatives to fix
```

## Extending, self-audit and self-review

- **New or changed checks** are data, not code: see [docs/ADDING-CHECKS.md](docs/ADDING-CHECKS.md).
  `scripts/validate_checks.py` enforces the schema, unique IDs, verified references, both
  languages, safe patterns and fixture coverage.
- **Self-audit** (`audit.py self-audit --out <run>`): the auditor audits itself with the same
  pipeline and must approve itself. If it does not, that is a bug.
- **Self-review** (`audit.py self-review --out <folder> [--online]`): reports catalogue age, newer
  catalogue versions, coverage gaps and the issues in `feedback/known-issues.md`, and proposes
  concrete changes as diffs. **It never applies them.** A human reviews each proposal, applies
  it, and then runs the validator, the tests and a new self-audit.

## Tests

From the repository root:

```bash
python3 -m unittest discover -s tests
python3 skills/skill-security-auditor/scripts/validate_checks.py
```

The fixtures live outside the skill, in `tests/fixtures/skill-security-auditor/`. Benign fixtures
must be approved and malicious ones rejected, including skills that try to manipulate the auditor.
Each fixture has a `<name>.expected.json` with the expected verdict and the checks that must fail.
Secrets and invisible characters in fixtures are assembled at test time, so the repository never
stores them.

## Limitations and good practice

- Static analysis only; it cannot prove the absence of vulnerabilities.
- Patterns and heuristics have false positives and false negatives. Record them in
  `feedback/known-issues.md`.
- The semantic part is a model's judgement, recorded with evidence and auditable.
- Without network access, dependency checks are inconclusive, so skills with dependencies are
  rejected.
- Audit again after every change to a skill, including dependency updates.
- For high-risk use, add human review and, where warranted, a penetration test.

## Versioning

The auditor and its check catalogue follow semantic versioning, recorded in
[CHANGELOG.md](CHANGELOG.md). New checks are a minor version; loosening a decision rule needs a
major version and explicit maintainer approval.
