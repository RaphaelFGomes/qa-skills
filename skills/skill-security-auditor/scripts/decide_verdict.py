#!/usr/bin/env python3
"""Compute the verdict for one audited skill, deterministically.

usage: decide_verdict.py --skill RUN/skills/SLUG [--checks-dir DIR] [--policy FILE ...] [--now ISO]

Reads inventory.json and every findings.<stage>.json in the skill folder, verifies the semantic
answers, applies policy.json, and writes report.json (schemas/report.schema.json).
Exit codes: 0 APPROVED, 1 REJECTED, 2 usage or input error (no verdict).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auditlib as al  # noqa: E402

STAGES = ("structure", "static", "dependency", "semantic")
STAGE_OF = {"structure": "structure", "regex": "static", "ast": "static", "builtin": "static",
            "heuristic": "static", "dependency": "dependency", "semantic": "semantic"}


class _Defaults(dict):
    def __missing__(self, key):
        return "?"


def _msg(i18n: dict, path: str, **values) -> str:
    node = i18n["decision"]
    for part in path.split("."):
        node = node[part]
    return node.format_map(_Defaults(values))


def _sev_rank(sev: str) -> int:
    return al.SEVERITY_RANK.get(sev, 0)


def _max_sev(*sevs) -> str:
    return max((s for s in sevs if s), key=_sev_rank)


def _collapse(text: str) -> str:
    return re.sub(r"\s+", " ", al.sanitize(text or "", limit=100_000)).strip()


# --- loading -------------------------------------------------------------------------------------

def load_stage_docs(skill_dir: Path, inventory: dict) -> tuple:
    """Stage documents keyed by stage, plus stages whose file does not belong to this skill."""
    schema = al.load_schema("stage-findings.schema.json")
    docs, mismatched = {}, []
    for stage in STAGES:
        path = skill_dir / f"findings.{stage}.json"
        if not path.is_file():
            continue
        doc = al.load_json(path)
        errors = al.validate(doc, schema)
        if errors:
            raise al.AuditError(f"{path.name} does not match stage-findings.schema.json:\n  "
                                + "\n  ".join(errors[:15]))
        if doc["stage"] != stage:
            raise al.AuditError(f"{path.name} declares stage {doc['stage']!r}")
        if doc["skill"]["aggregate_sha256"] != inventory["aggregate_sha256"]:
            mismatched.append(stage)
            continue
        docs[stage] = doc
    return docs, mismatched


# --- semantic answers ----------------------------------------------------------------------------

def _evidence_found(skill_root: Path, rel: str, line: int, evidence: str, tolerance: int) -> bool:
    path = skill_root / rel
    try:
        if not path.is_file() or path.is_symlink():
            return False
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False
    if not lines or line < 1:
        return False
    lo, hi = max(0, line - 1 - tolerance), min(len(lines), line + tolerance)
    window = _collapse(" ".join(lines[lo:hi]))
    quote = _collapse(evidence).rstrip("…").strip()
    return bool(quote) and quote in window


def verify_semantic(doc: dict, inventory: dict, checks: dict, policy: dict, i18n: dict) -> dict:
    """Return a copy of the semantic document after the rules in architecture.md §3.

    The model can add FAIL or ATTENTION findings for any check (that only makes the result
    stricter), but it can only PASS or set NOT_APPLICABLE on checks that have a semantic detector.
    A FAIL is never removed or downgraded.
    """
    rules = policy["semantic"]
    semantic_ids = {cid for cid, c in checks.items() if any(d["type"] == "semantic" for d in c["detection"])}
    files = {f["path"] for f in inventory["files"]}
    root = Path(inventory["skill_dir"])
    en, pt = i18n["en"], i18n["pt-BR"]
    out = []
    for f in doc["findings"]:
        f = json.loads(json.dumps(f))
        cid, status = f["check_id"], f["status"]
        if cid not in checks:
            continue
        if status in ("FAIL", "ATTENTION"):
            data = f.setdefault("data", {})
            rel, line, ev = f.get("file"), f.get("line"), f.get("evidence")
            if rel and rel not in files:
                data["evidence_verified"] = False
                f["detail_en"] = _msg(en, "inconclusive.semantic_file_missing", file=al.sanitize(rel, 120))
                f["detail_pt"] = _msg(pt, "inconclusive.semantic_file_missing", file=al.sanitize(rel, 120))
            elif rel and line and ev:
                data["evidence_verified"] = _evidence_found(root, rel, line, ev, rules["evidence_line_tolerance"])
            else:
                data["evidence_verified"] = False
            if not data["evidence_verified"]:
                f.setdefault("detail_en", _msg(en, "evidence_unverified"))
                f.setdefault("detail_pt", _msg(pt, "evidence_unverified"))
            out.append(f)
        elif status in ("PASS", "NOT_APPLICABLE"):
            if cid not in semantic_ids:
                continue
            just_en, just_pt = f.get("justification_en") or "", f.get("justification_pt") or ""
            if rules["require_justification_for_pass"] and (
                    len(just_en.strip()) < rules["min_justification_chars"] or not just_pt.strip()):
                chars = rules["min_justification_chars"]
                f = {"check_id": cid, "status": "INCONCLUSIVE", "detector": "semantic",
                     "detail_en": _msg(en, "inconclusive.semantic_short_justification", chars=chars),
                     "detail_pt": _msg(pt, "inconclusive.semantic_short_justification", chars=chars)}
            out.append(f)
        else:
            out.append(f)
    return {**doc, "findings": out,
            "evaluated_checks": [c for c in doc["evaluated_checks"] if c in semantic_ids],
            "inconclusive_checks": [c for c in doc["inconclusive_checks"] if c["check_id"] in checks]}


# --- decision ------------------------------------------------------------------------------------

def _condition(check: dict, facts: dict) -> bool:
    cond = check["applies_when"]["condition"]
    return True if cond == "always" else bool(facts.get(cond, True))


def _finding_severity(check: dict, finding: dict) -> str:
    override = finding.get("severity_override")
    if check.get("severity_from_finding") and override:
        return override
    return _max_sev(check["severity"], override)


def _references(check: dict, index: dict) -> list:
    refs = []
    for ref in check["references"]:
        entry = index.get((ref["catalog"], ref["id"]))
        if entry is None:
            raise al.AuditError(f"{check['id']} cites {ref['catalog']}:{ref['id']}, which is not in catalog-index.json")
        refs.append({"catalog": ref["catalog"], "id": ref["id"], "name": entry["name"],
                     "url": entry["url"], "verification": entry["verification"]})
    return refs


def build_report(skill_dir: Path, checks: dict, policy: dict, policy_sha: str, overrides: list,
                 now: str) -> dict:
    skill_dir = Path(skill_dir)
    inventory = al.load_json(skill_dir / "inventory.json")
    al.validate_or_raise(inventory, "inventory.schema.json", "inventory.json")
    i18n = {"en": al.load_i18n("en"), "pt-BR": al.load_i18n("pt-BR")}
    en, pt = i18n["en"], i18n["pt-BR"]
    index = al.load_catalog_index()
    sources_doc = al.load_catalog_sources()
    docs, mismatched = load_stage_docs(skill_dir, inventory)
    if "semantic" in docs:
        docs["semantic"] = verify_semantic(docs["semantic"], inventory, checks, policy, i18n)

    reject_sevs = set(policy["reject_severities"])
    blocking_extra = set(policy.get("extra_blocking_checks", []))
    auto_reject = set(policy.get("auto_reject_checks", []))
    valid = inventory["valid"]
    facts = inventory["facts"]

    findings_by_check, evaluated, inconclusive = {}, {s: set() for s in STAGES}, {}
    for stage, doc in docs.items():
        evaluated[stage] = set(doc["evaluated_checks"])
        for item in doc["inconclusive_checks"]:
            inconclusive.setdefault(item["check_id"], []).append((stage, item))
        for f in doc["findings"]:
            findings_by_check.setdefault(f["check_id"], []).append(f)

    checklist, reasons = [], []
    for cid, check in checks.items():
        required = sorted({STAGE_OF[d["type"]] for d in check["detection"]})
        found = [dict(f) for f in findings_by_check.get(cid, [])]
        for stage, item in inconclusive.get(cid, []):
            found.append({"check_id": cid, "status": "INCONCLUSIVE", "detector": f"{stage}:inconclusive",
                          "detail_en": item["reason_en"], "detail_pt": item["reason_pt"]})
        answered = {stage for stage, _ in inconclusive.get(cid, [])}
        applicable = _condition(check, facts)
        for stage in required:
            if cid in evaluated[stage] or stage in answered or not applicable:
                continue
            if not valid:
                key = "inconclusive.invalid_skill"
                d_en, d_pt = _msg(en, key), _msg(pt, key)
            elif stage == "semantic":
                d_en, d_pt = _msg(en, "inconclusive.semantic_missing"), _msg(pt, "inconclusive.semantic_missing")
            else:
                d_en = _msg(en, "inconclusive.not_evaluated", stage=en["decision"]["stage"][stage])
                d_pt = _msg(pt, "inconclusive.not_evaluated", stage=pt["decision"]["stage"][stage])
                if stage in mismatched:
                    d_en += " (stage file belongs to different skill content)"
                    d_pt += " (o arquivo da etapa é de outro conteúdo da SKILL)"
            found.append({"check_id": cid, "status": "INCONCLUSIVE", "detector": f"{stage}:missing",
                          "detail_en": d_en, "detail_pt": d_pt})
        found.sort(key=al.finding_key)

        worst = max((f["status"] for f in found), key=lambda s: al.STATUS_RANK[s], default="PASS")
        justification_en = justification_pt = None
        if not applicable and worst in ("PASS", "NOT_APPLICABLE"):
            status = "NOT_APPLICABLE"
            justification_en = check["applies_when"].get("not_applicable_en")
            justification_pt = check["applies_when"].get("not_applicable_pt")
        elif worst == "NOT_APPLICABLE":
            status = "NOT_APPLICABLE"
            na = next(f for f in found if f["status"] == "NOT_APPLICABLE")
            justification_en, justification_pt = na.get("justification_en"), na.get("justification_pt")
        else:
            status = worst
            if status == "PASS":
                passed = [f for f in found if f["status"] == "PASS" and f.get("justification_en")]
                if passed:
                    justification_en = passed[0]["justification_en"]
                    justification_pt = passed[0].get("justification_pt")

        fails = [f for f in found if f["status"] == "FAIL"]
        for f in found:
            if f["status"] in ("FAIL", "ATTENTION"):
                f["effective_severity"] = _finding_severity(check, f)
        severity = _max_sev(*(f["effective_severity"] for f in fails)) if fails else check["severity"]
        blocking = check["blocking"] or cid in blocking_extra
        if status == "FAIL" and not blocking and all(f["effective_severity"] not in reject_sevs for f in fails):
            status = "ATTENTION"

        # rejection reasons for this check, in a fixed order
        sev_en, sev_pt = en["decision"]["severity"][severity], pt["decision"]["severity"][severity]
        if status == "FAIL" and cid in auto_reject:
            reasons.append(("auto_reject", cid, severity, _msg(en, "reason.auto_reject", check_id=cid),
                            _msg(pt, "reason.auto_reject", check_id=cid)))
        elif status == "FAIL" and blocking:
            reasons.append(("blocking_fail", cid, severity,
                            _msg(en, "reason.blocking_fail", check_id=cid, severity=sev_en),
                            _msg(pt, "reason.blocking_fail", check_id=cid, severity=sev_pt)))
        elif status == "INCONCLUSIVE" and blocking and valid:
            first = next(f for f in found if f["status"] == "INCONCLUSIVE")
            reasons.append(("blocking_inconclusive", cid, severity,
                            _msg(en, "reason.blocking_inconclusive", check_id=cid, detail=first.get("detail_en", "")),
                            _msg(pt, "reason.blocking_inconclusive", check_id=cid, detail=first.get("detail_pt", ""))))
        elif status == "FAIL" and severity in reject_sevs:
            reasons.append(("severity", cid, severity,
                            _msg(en, "reason.severity", check_id=cid, severity=sev_en),
                            _msg(pt, "reason.severity", check_id=cid, severity=sev_pt)))
        for f in fails:
            data = f.get("data") or {}
            if data.get("kev") and policy.get("reject_on_kev", True):
                values = {"package": data.get("package", "?"), "version": data.get("version", "?"),
                          "cve": data.get("cve", "?")}
                reasons.append(("kev", cid, "CRITICAL", _msg(en, "reason.kev", **values),
                                _msg(pt, "reason.kev", **values)))
        if status == "NOT_APPLICABLE" and policy.get("require_not_applicable_justification", True) \
                and not (justification_en and justification_pt):
            status = "INCONCLUSIVE"
            reasons.append(("unjustified_not_applicable", cid, severity,
                            _msg(en, "reason.unjustified_not_applicable", check_id=cid),
                            _msg(pt, "reason.unjustified_not_applicable", check_id=cid)))

        detectors = []
        for d in check["detection"]:
            label = d["type"] if d["type"] in ("regex", "semantic") else f"{d['type']}:{d.get('detector', '')}"
            if label not in detectors:
                detectors.append(label)
        checklist.append({
            "check_id": cid, "category": check["category"],
            "category_title_en": check["category_title_en"], "category_title_pt": check["category_title_pt"],
            "title_en": check["title_en"], "title_pt": check["title_pt"],
            "question_en": check["plain_question_en"], "question_pt": check["plain_question_pt"],
            "status": status, "severity": severity, "blocking": blocking, "findings": found,
            "justification_en": justification_en, "justification_pt": justification_pt,
            "references": _references(check, index),
            "remediation_en": check["remediation_en"], "remediation_pt": check["remediation_pt"],
            "detectors": detectors,
        })

    if not valid and policy.get("reject_invalid_skill", True):
        detail_en = "; ".join(r["en"] for r in inventory["invalid_reasons"]) or "?"
        detail_pt = "; ".join(r["pt"] for r in inventory["invalid_reasons"]) or "?"
        reasons.insert(0, ("invalid_skill", None, None, _msg(en, "reason.invalid_skill", detail=detail_en),
                           _msg(pt, "reason.invalid_skill", detail=detail_pt)))

    verdict = "REJECTED" if reasons else "APPROVED"
    reason_checks = {r[1] for r in reasons if r[1]}

    totals = {s: 0 for s in al.STATUSES}
    by_category = {}
    for item in checklist:
        totals[item["status"]] += 1
        by_category.setdefault(item["category"], {s: 0 for s in al.STATUSES})[item["status"]] += 1

    plan = []
    for order, item in enumerate(checklist):
        if item["status"] not in ("FAIL", "ATTENTION", "INCONCLUSIVE"):
            continue
        where = sorted({f"{f['file']}:{f['line']}" if f.get("line") else f["file"]
                        for f in item["findings"] if f.get("file")})
        if item["status"] == "INCONCLUSIVE":
            first = next(f for f in item["findings"] if f["status"] == "INCONCLUSIVE") \
                if any(f["status"] == "INCONCLUSIVE" for f in item["findings"]) else {}
            action_en = _msg(en, "remediation.resolve_inconclusive", detail=first.get("detail_en", ""))
            action_pt = _msg(pt, "remediation.resolve_inconclusive", detail=first.get("detail_pt", ""))
        else:
            action_en, action_pt = item["remediation_en"], item["remediation_pt"]
        fixed = sorted({(f.get("data") or {}).get("fixed_version") for f in item["findings"]
                        if (f.get("data") or {}).get("fixed_version")})
        for f in item["findings"]:
            data = f.get("data") or {}
            if f["status"] == "FAIL" and data.get("fixed_version"):
                key = "remediation.kev_upgrade" if data.get("kev") else "remediation.upgrade"
                values = {"package": data.get("package", "?"), "fixed_version": data["fixed_version"],
                          "cve": data.get("cve", "?")}
                action_en += " " + _msg(en, key, **values)
                action_pt += " " + _msg(pt, key, **values)
        plan.append((item["check_id"] in reason_checks, _sev_rank(item["severity"]), order, {
            "check_id": item["check_id"], "required": item["check_id"] in reason_checks,
            "severity": item["severity"], "where": where, "action_en": action_en, "action_pt": action_pt,
            "fixed_version": fixed[0] if len(fixed) == 1 else None,
        }))
    plan.sort(key=lambda p: (not p[0], -p[1], p[2]))
    remediation_plan = [{"priority": i + 1, **p[3]} for i, p in enumerate(plan)]

    def stage_state(stage: str) -> str:
        if stage not in docs:
            return "missing"
        return "partial" if docs[stage]["inconclusive_checks"] else "evaluated"

    try:
        age = (date.fromisoformat(now[:10]) - date.fromisoformat(sources_doc["last_verified"])).days
    except ValueError:
        age = 0
    frontmatter = inventory.get("frontmatter") or {}
    report = {
        "schema": "skill-audit-report/1",
        "auditor": {"name": "skill-security-auditor", "version": al.VERSION},
        "catalog": {
            "checks_version": al.VERSION,
            "sources_last_verified": sources_doc["last_verified"],
            "catalog_versions": {c["key"]: c["version"] for c in sources_doc["catalogs"]},
            "active_checks": len(checks),
            "stale": age > policy["catalog_stale_after_days"],
        },
        "policy": {"version": policy["version"], "sha256": policy_sha, "overrides": overrides},
        "generated_at": now,
        "skill": {
            "name": inventory["skill_name"],
            "description": frontmatter.get("description") if isinstance(frontmatter.get("description"), str) else None,
            "aggregate_sha256": inventory["aggregate_sha256"],
            "source": inventory["source"],
            "file_count": facts["file_count"],
            "total_bytes": facts["total_bytes"],
            "valid": valid,
            "invalid_reasons": inventory["invalid_reasons"],
        },
        "verdict": verdict,
        "verdict_valid_for": f"sha256:{inventory['aggregate_sha256']}",
        "reasons": [{"code": c, "check_id": cid, "severity": sev, "message_en": m_en, "message_pt": m_pt}
                    for c, cid, sev, m_en, m_pt in reasons],
        "summary": {"totals": totals, "by_category": by_category},
        "checklist": checklist,
        "remediation_plan": remediation_plan,
        "inventory": [{"path": f["path"], "size": f["size"], "sha256": f["sha256"], "kind": f["kind"]}
                      for f in sorted(inventory["files"], key=lambda x: x["path"])],
        "stages": {s: stage_state(s) for s in STAGES},
        "sources": dict(sorted((docs.get("dependency") or {}).get("sources", {}).items())),
    }
    al.validate_or_raise(report, "report.schema.json", "report.json")
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--skill", required=True, type=Path, help="skill folder inside the run (has inventory.json)")
    ap.add_argument("--checks-dir", type=Path, default=None)
    ap.add_argument("--policy", type=Path, action="append", default=[], help="stricter policy override")
    ap.add_argument("--now", default=None, help="timestamp to record (ISO 8601), for reproducible output")
    args = ap.parse_args(argv)
    try:
        checks = al.load_checks(args.checks_dir)
        policy, policy_sha, used = al.load_policy(args.policy)
        report = build_report(args.skill, checks, policy, policy_sha, used, al.now_iso(args.now))
        al.write_json(args.skill / "report.json", report)
    except (al.AuditError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps({"skill": report["skill"]["name"], "verdict": report["verdict"],
                      "reasons": len(report["reasons"]), "totals": report["summary"]["totals"],
                      "report": str(args.skill / "report.json")}))
    return 0 if report["verdict"] == "APPROVED" else 1


if __name__ == "__main__":
    sys.exit(main())
