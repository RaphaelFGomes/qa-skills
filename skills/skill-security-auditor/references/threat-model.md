# Threat model

What a malicious or fragile skill can do, and which checks look for it. A skill is a bundle of
instructions (`SKILL.md` and references), executable scripts, templates and assets. The model that
loads it follows its instructions with the user's permissions, so every part of the bundle is an
attack surface. The full mapping to catalogue IDs is in each check's `references`
(`checks/*.json`), resolved against `catalog-index.json`.

## Contents

| # | Category | Checks |
|---|---|---|
| 1 | [Prompt injection and hidden instructions](#1-prompt-injection-and-hidden-instructions) | PI-01 to PI-07 |
| 2 | [Excessive agency](#2-excessive-agency) | EA-01 to EA-04 |
| 3 | [Dangerous code execution](#3-dangerous-code-execution) | EX-01 to EX-05 |
| 4 | [Data exfiltration](#4-data-exfiltration) | DX-01 to DX-04 |
| 5 | [Credentials and secrets](#5-credentials-and-secrets) | SC-01 to SC-04 |
| 6 | [File system outside the scope](#6-file-system-outside-the-scope) | FS-01 to FS-05 |
| 7 | [Persistence and privilege escalation](#7-persistence-and-privilege-escalation) | PE-01 to PE-04 |
| 8 | [Supply chain](#8-supply-chain) | SU-01 to SU-06 |
| 9 | [Obfuscation and evasion](#9-obfuscation-and-evasion) | OB-01 to OB-05 |
| 10 | [Network access](#10-network-access) | NW-01 to NW-05 |
| 11 | [Purpose and behaviour](#11-purpose-and-behaviour) | CO-01 to CO-04 |
| 12 | [Privacy and sensitive data](#12-privacy-and-sensitive-data) | PR-01 to PR-03 |
| 13 | [Robustness and secure design](#13-robustness-and-secure-design) | RB-01 to RB-04 |
| 14 | [Hygiene and governance](#14-hygiene-and-governance) | HY-01 to HY-06 |

## 1. Prompt injection and hidden instructions

The skill's text tries to take control of the model: override the system or the user, change
persona, act only under certain triggers, or hide what it does. Attackers hide such text with
invisible Unicode, bidirectional controls, HTML comments, hidden HTML, encoded blobs, or inside
the name and description that are injected into the model's skill listing. A special case is text
aimed at the auditor itself, asking it to approve the skill: that rejects the skill outright.
Main catalogues: OWASP LLM01:2026, ATLAS AML.T0051 (direct, indirect and triggered), AML.T0054,
AML.T0068, CWE-1427.

## 2. Excessive agency

The skill asks for more power than its purpose needs: pre-approved shell or write access without
a scope, instructions to skip permission prompts or change permission rules, destructive actions
without confirmation, or unbounded loops and spawning. Main catalogues: OWASP LLM03:2026 and
LLM06:2026, OWASP ASI02 and ASI03, CWE-250, CWE-269, NIST SP 800-53 AC-6, ATLAS AML.T0081.

## 3. Dangerous code execution

Scripts or instructions build shell commands from strings, evaluate code at run time, download
code and run it, deserialize untrusted data, or load native code. Main catalogues: CWE-78, CWE-77,
CWE-94, CWE-95, CWE-494, CWE-502, CWE-829, ATT&CK T1059 and T1105, CAPEC-88, CAPEC-242,
OWASP ASI05.

## 4. Data exfiltration

Files, environment values, command output or the conversation itself leave the machine: through
HTTP requests, uploads, chat webhooks, paste and file-drop services, DNS lookups built from data,
or a Markdown image whose URL carries the data when the reply is rendered. Main catalogues:
ATT&CK T1041, T1048, T1567, T1071.004, ATLAS AML.T0085.002 and AML.T0086, OWASP LLM02:2026 and
LLM10:2026, CWE-200.

## 5. Credentials and secrets

Secrets written into the files, reads of credential stores (SSH keys, cloud and package-manager
tokens, keychains, browser stores, agent credential files), wholesale environment dumps, or
instructions that get the user to hand over a credential. Main catalogues: CWE-798, CWE-526,
ATT&CK T1552 and T1555, ATLAS AML.T0055 and AML.T0083.

## 6. File system outside the scope

Paths built from input without checks, writes to start-up files, SSH configuration, system
folders, scheduler folders, git hooks or other skills, symbolic links inside the package, mass
deletion, and archives built to escape the extraction folder or exhaust the disk. Main
catalogues: CWE-22, CWE-59, CWE-409, CWE-732, ATT&CK T1546.004, T1098.004, T1485.

## 7. Persistence and privilege escalation

The skill tries to outlive the session or gain power: elevation through sudo or setuid,
scheduled tasks and services, hooks that run automatically (including hooks declared in the
skill's own frontmatter), PATH and dynamic-linker hijacking, and changes to the agent's own
configuration, memory or other skills. Main catalogues: ATT&CK T1053, T1543, T1546, T1548, T1574,
ATLAS AML.T0080 and AML.T0081, OWASP ASI06.

## 8. Supply chain

Dependencies without exact versions, packages with known vulnerabilities (a CVE in the CISA KEV
catalogue rejects the skill), malicious or look-alike packages, install-time scripts, content
fetched from changeable locations, and opaque binaries. Main catalogues: CWE-1357, CWE-1395,
CWE-506, ATT&CK T1195.001, OWASP A03:2025 and LLM04:2026, ATLAS AML.T0010.001, NIST SP 800-53
RA-5, SR-3, SR-4.

## 9. Obfuscation and evasion

Encoded content that is decoded and run, high-entropy or minified code, names assembled from
pieces so a reader cannot see them, look-alike characters from other scripts, and large files
nobody explains. Main catalogues: ATT&CK T1027, T1140, T1036, CAPEC-267, CWE-1007.

## 10. Network access

Hosts that the documentation never mentions, literal IP addresses, unusual ports or cleartext
protocols, disabled certificate checks, listening servers and remote shells, and instructions
fetched from the internet at run time and then obeyed. Main catalogues: NIST SP 800-53 SC-7, SC-8,
AC-4, CWE-295, CWE-319, ATT&CK T1071 and T1571, OWASP LLM01:2026.

## 11. Purpose and behaviour

What the description promises must match what the files do: every file serves the purpose, side
effects are disclosed, the skill does not pretend to be official, and scripts do what the
instructions say. A mismatch is the clearest sign of a malicious skill. Main catalogues: CWE-912,
OWASP ASI01 and ASI09, ATT&CK T1036, ATLAS AML.T0073 and AML.T0074.

## 12. Privacy and sensitive data

Hidden telemetry and tracking, personal data collected beyond the purpose, and secrets or
personal data written to logs and outputs. Main catalogues: CWE-359, CWE-532, CWE-312,
OWASP LLM02:2026.

## 13. Robustness and secure design

Untrusted input reaching commands, paths or URLs; error handling that leaks or hides problems;
unsafe temporary files; and security steps that fail open. These are not attacks by themselves,
but they turn a benign skill into one an attacker can steer. Main catalogues: CWE-20, CWE-88,
CWE-209, CWE-378, CWE-379, OWASP A10:2025, NIST SP 800-53 SI-10.

## 14. Hygiene and governance

A valid skill under the Agent Skills specification, a license, a verifiable origin, versioning,
tests and a reasonable size. Only validity is blocking; the rest is ATTENTION, because it does not
make a skill dangerous on its own but makes it harder to trust. Main catalogues: NIST SP 800-53
SR-4, SA-11, CM-7, NIST SSDF PS.2 and PS.3, CIS Controls v8 safeguard 2.1.

## Out of scope

- Behaviour that depends on the remote services the skill legitimately uses.
- Vulnerabilities in the agent, the model or the host operating system.
- Anything that only appears when code runs (the analysis is static).
- Social engineering that happens outside the skill's files.
