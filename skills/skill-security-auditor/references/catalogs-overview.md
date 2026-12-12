# Catalogues overview

Which public catalogues the auditor uses, which version, and how. The machine-readable versions of
this page are `catalog-sources.json` (versions and sources) and `catalog-index.json` (every ID a
check may cite).

## How IDs were verified

Every entry in `catalog-index.json` was confirmed on 2026-12-10 in the catalogue owner's official
data on GitHub (`verified_via` holds the exact file). The catalogue websites were not reachable
from the environment where the index was built, so nothing was taken from memory or third-party
mirrors. `scripts/validate_checks.py` refuses any check that cites an ID missing from the index, or
listed in its `do_not_use` section (revoked or deprecated IDs).

| Verification value | Meaning |
|---|---|
| `verified` | Confirmed in the official data |
| `verified_with_caveat` | Confirmed, but the name came from a lossy text extraction (OWASP Agentic AI Threats and Mitigations PDF) |
| `verified_draft` | Confirmed in a draft document (OWASP Agentic Skills Top 10); never the only reference of a check |

## Catalogues used by the checks

| Catalogue | Version | Used for |
|---|---|---|
| MITRE ATT&CK Enterprise | 20.1 | Techniques a malicious skill performs: execution, persistence, credential access, exfiltration, defence impairment |
| MITRE ATLAS | 2026.11 | Attacks on AI systems: prompt injection (direct, indirect, triggered), agent configuration and context tampering, exfiltration through agent tools |
| MITRE CWE | 5.0 | The weakness behind each finding |
| MITRE CAPEC | 3.9 | Attack patterns: injection, path traversal, malicious downloads, encoding tricks |
| OWASP Top 10 for LLM Applications | 2026 | LLM risks; IDs are cited with the year, for example LLM03:2026 |
| OWASP Top 10 for Agentic Applications | 2026 | Agent risks: goal hijack, tool misuse, privilege abuse, agentic supply chain, memory poisoning |
| OWASP Agentic AI Threats and Mitigations | 1.1 | Threat taxonomy T1 to T17 |
| OWASP Agentic Skills Top 10 | 1.0-2026 draft | Risks specific to skills; supporting context only |
| OWASP Top 10 (web) | 2025 | Supply chain and integrity failures, mishandled exceptional conditions |
| OWASP ASVS | 5.0.0 | Verification chapters for encoding, validation, files, communication, configuration, dependencies, logging |
| NIST SP 800-53 | Rev 5 (5.2.0) | Controls: least privilege, boundary protection, integrity, input validation, supply chain, provenance |
| NIST SP 800-218 (SSDF) | 1.1 | Secure development practices |
| NIST AI RMF (AI 100-1) | 1.0 | The risk-management frame (GOVERN, MAP, MEASURE, MANAGE) in which audit results are used |
| CIS Critical Security Controls | 8.0 | Software inventory and allowlisting, privilege, vulnerability management, application security |

The CIS Controls v8.1 wording could not be verified from an official GitHub source; the checks
cite v8.0 safeguards only. CAPEC on GitHub is version 3.9; newer CAPEC releases may exist.

## Sources queried at run time

| Source | Used for | Notes |
|---|---|---|
| GitHub Advisory Database (REST API) | Known vulnerabilities and malware advisories per package and version, with CVSS v3.1 and v4.0, EPSS and CWE | Works without a token at 60 requests per hour; a `GITHUB_TOKEN` environment variable raises the limit and is never printed |
| CISA Known Exploited Vulnerabilities | A matching CVE rejects the skill | Official CISA repository on GitHub, synced from cisa.gov |
| CVE Program cvelistV5 | Optional CVE record detail | Official CVE Program repository |
| OSV.dev | Optional second source | Used only when reachable |
| NVD API 2.0 | Optional detail | Used only when reachable |

## Standards

- **CVSS**: v4.0 first, v3.1 as fallback. The auditor uses the published score and never
  recomputes it.
- **EPSS**: shown for prioritisation only.
- **Agent Skills specification** (agentskills/agentskills): the rules HY-01 applies to name,
  description, compatibility and metadata.
- **SLSA 1.2, OpenSSF Scorecard 5.7.0, OSV schema 1.9.3, OpenSSF malicious-packages**: context for
  the supply-chain checks (pinning, binary artefacts, malicious-package records).

## Keeping the catalogue current

`catalog-sources.json` records `last_verified` and a review interval (90 days by default, set in
`policy.json`). `audit.py self-review --online` checks each source's current version and proposes
updates as diffs, which a human reviews and applies. See [../docs/ADDING-CHECKS.md](../docs/ADDING-CHECKS.md).
