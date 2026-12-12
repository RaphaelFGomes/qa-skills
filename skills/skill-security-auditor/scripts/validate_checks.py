#!/usr/bin/env python3
"""Validate the check catalogue (checks/*.json) against the auditor's contracts.

usage: validate_checks.py [--checks-dir DIR] [--fixtures-dir DIR] [--require-fixtures]

Enforces the schema, unique IDs, verified catalogue references, both languages, known detectors
and parameters, safe and non-self-matching patterns, and fixture coverage. Prints a JSON summary.
Exit codes: 0 valid, 1 invalid, 2 usage or IO error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auditlib as al  # noqa: E402

try:  # Python 3.11+
    import re._parser as _sre_parse  # type: ignore[import-not-found]
    from re._constants import MAXREPEAT  # type: ignore[import-not-found]
except ImportError:  # Python 3.9 and 3.10
    import sre_parse as _sre_parse  # type: ignore[no-redef]
    from sre_constants import MAXREPEAT  # type: ignore[no-redef]

MAX_PATTERN_CHARS = 400
FILE_RE = re.compile(r"^(\d{2})-([a-z-]+)\.json$")
AST_RULES = {
    "shell_true", "os_system", "eval_exec", "dynamic_import", "unsafe_deserialization",
    "ctypes_loading", "env_dump", "socket_listen", "raw_socket", "tls_disabled", "insecure_tempfile",
    "sensitive_path_access", "outbound_with_local_data", "decode_then_exec", "string_concat_call",
    "untrusted_input_to_sink", "bare_except_pass", "recursive_delete", "print_secret",
}
# detector -> (allowed types, allowed params keys); see references/architecture.md §6.1
DETECTORS = {
    "hidden_unicode": ({"builtin"}, {"classes", "allow_bom_at_start"}),
    "confusables": ({"builtin"}, {"targets", "flag_punycode", "flag_fullwidth"}),
    "markdown_hidden": ({"builtin"}, {"comments", "hidden_html", "data_uris"}),
    "base64_payloads": ({"builtin", "heuristic"}, {"min_chars", "max_decode_bytes", "rescan_categories"}),
    "entropy_strings": ({"builtin", "heuristic"}, {"threshold", "min_chars", "near_keys_regex", "ignore_regex", "on_match"}),
    "minified_lines": ({"builtin", "heuristic"}, {"max_chars"}),
    "python_ast": ({"ast"}, {"rules"} | AST_RULES),
    "urls_domains": ({"builtin"}, {"mode", "contexts", "ignore_hosts_regex", "mutable_regexes", "standard_ports"}),
    "frontmatter_tools": ({"builtin"}, {"fail_regexes", "attention_regexes"}),
    "frontmatter_fields": ({"builtin"}, {"mode", "regexes", "known_fields"}),
    "inventory_binaries": ({"builtin"}, {"attention_extensions"}),
    "inventory_symlinks": ({"builtin"}, set()),
    "inventory_large": ({"builtin"}, {"max_file_bytes", "check_totals"}),
    "hygiene_files": ({"builtin"}, {"require"}),
    "skill_md_size": ({"builtin"}, {"max_lines"}),
    "skill_structure": ({"structure"}, set()),
    "archive_safety": ({"structure"}, set()),
    "unpinned_dependencies": ({"dependency"}, set()),
    "vulnerable_dependencies": ({"dependency"}, set()),
    "malicious_packages": ({"dependency"}, set()),
    "install_scripts": ({"dependency"}, set()),
}
TEXT_PAIRS = (("title_en", "title_pt"), ("plain_question_en", "plain_question_pt"), ("remediation_en", "remediation_pt"))
FLAGS = {"IGNORECASE": re.IGNORECASE, "MULTILINE": re.MULTILINE, "DOTALL": re.DOTALL}


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def error(self, where: str, msg: str) -> None:
        self.errors.append(f"{where}: {msg}")

    def warn(self, where: str, msg: str) -> None:
        self.warnings.append(f"{where}: {msg}")


# --- regex safety --------------------------------------------------------------------------------

def _nested_quantifier(pattern: str) -> bool:
    """True when a repeated group contains an unbounded repeat, e.g. (a+)+ or (?:x*y)*."""
    def walk(sub) -> bool:  # returns: subtree contains an unbounded repeat
        unbounded = False
        for op, av in sub.data if hasattr(sub, "data") else sub:
            name = str(op)
            if name in ("MAX_REPEAT", "MIN_REPEAT", "POSSESSIVE_REPEAT"):
                lo, hi, child = av
                inner = walk(child)
                if inner and hi > 1:
                    raise _Nested()
                if hi == MAXREPEAT:
                    unbounded = True
                unbounded = unbounded or inner
            elif name == "SUBPATTERN":
                unbounded = walk(av[-1]) or unbounded
            elif name == "BRANCH":
                for branch in av[1]:
                    unbounded = walk(branch) or unbounded
            elif name in ("ASSERT", "ASSERT_NOT"):
                unbounded = walk(av[1]) or unbounded
            elif name == "ATOMIC_GROUP":
                unbounded = walk(av) or unbounded
        return unbounded

    try:
        walk(_sre_parse.parse(pattern))
    except _Nested:
        return True
    return False


class _Nested(Exception):
    pass


def _compile(where: str, regex: str, flags: list, rep: Report):
    if len(regex) > MAX_PATTERN_CHARS:
        rep.error(where, f"pattern longer than {MAX_PATTERN_CHARS} characters")
    try:
        compiled = re.compile(regex, sum(FLAGS[f] for f in flags or []))
    except re.error as e:
        rep.error(where, f"regex does not compile: {e}")
        return None
    try:
        if _nested_quantifier(regex):
            rep.error(where, "nested quantifier (ReDoS risk): a repeated group contains an unbounded repeat")
    except Exception as e:  # parser internals differ between versions; never crash validation
        rep.warn(where, f"could not lint the regex ({e.__class__.__name__})")
    return compiled


# --- per-check validation ------------------------------------------------------------------------

def _regex_params(det: dict):
    """(label, regex) for every regex-valued parameter of a detector."""
    params = det.get("params") or {}
    for key in ("near_keys_regex", "ignore_regex", "ignore_hosts_regex"):
        if isinstance(params.get(key), str):
            yield key, params[key]
    for key in ("mutable_regexes", "fail_regexes", "attention_regexes", "regexes"):
        for i, rx in enumerate(params.get(key) or []):
            yield f"{key}[{i}]", rx
    spa = params.get("sensitive_path_access")
    if isinstance(spa, dict):
        for i, rx in enumerate(spa.get("path_regexes") or []):
            yield f"sensitive_path_access.path_regexes[{i}]", rx
    ps = params.get("print_secret")
    if isinstance(ps, dict) and isinstance(ps.get("name_regex"), str):
        yield "print_secret.name_regex", ps["name_regex"]


def _validate_detector(cid: str, i: int, det: dict, rep: Report, compiled: list) -> None:
    where = f"{cid}.detection[{i}]"
    kind = det["type"]
    if kind == "regex":
        if not det.get("patterns"):
            rep.error(where, "regex detector without patterns")
        if det.get("detector"):
            rep.error(where, "regex detector must not name a detector")
        for p in det.get("patterns", []):
            pwhere = f"{where}.{p['id']}"
            if not p["id"].startswith(cid + "-"):
                rep.error(pwhere, f"pattern id must start with {cid}-")
            rx = _compile(pwhere, p["regex"], p.get("flags", []), rep)
            if rx is not None:
                compiled.append((pwhere, rx, p["regex"], set(p["contexts"])))
        return
    if kind == "semantic":
        if not det.get("instructions_en"):
            rep.error(where, "semantic detector without instructions_en")
        return
    name = det.get("detector")
    if not name:
        rep.error(where, f"{kind} detector without a detector name")
        return
    if name not in DETECTORS:
        rep.error(where, f"unknown detector '{name}'")
        return
    types, keys = DETECTORS[name]
    if kind not in types:
        rep.error(where, f"detector '{name}' must have type {sorted(types)}, not '{kind}'")
    params = det.get("params") or {}
    for key in params:
        if key not in keys:
            rep.error(where, f"unknown param '{key}' for detector '{name}'")
    if name == "python_ast":
        rules = params.get("rules") or []
        if not rules:
            rep.error(where, "python_ast without rules")
        for rule in rules:
            if rule not in AST_RULES:
                rep.error(where, f"unknown python_ast rule '{rule}'")
        for key in params:
            if key in AST_RULES and key not in rules:
                rep.error(where, f"options for rule '{key}', which is not in rules")
    for label, rx in _regex_params(det):
        compiled_rx = _compile(f"{where}.params.{label}", rx, [], rep)
        if compiled_rx is not None:
            # entropy regexes run over every text file (check files included); the other
            # parameter regexes only see their own target (frontmatter values, tool entries,
            # Python string literals or identifiers, URLs), never the check files
            scope = {"data"} if name == "entropy_strings" else set()
            compiled.append((f"{where}.params.{label}", compiled_rx, rx, scope))


def validate(checks_dir: Path, fixtures_dir: Path | None, require_fixtures: bool) -> dict:
    rep = Report()
    schema = al.load_schema("check.schema.json")
    index_doc = al.load_json(al.SKILL_ROOT / "catalog-index.json")
    index = {(e["catalog"], e["id"]): e for e in index_doc["entries"]}
    banned = {(e["catalog"], e["id"]) for e in index_doc.get("do_not_use", [])}

    files = sorted(Path(checks_dir).glob("*.json"))
    if not files:
        rep.error(str(checks_dir), "no check files")
    ids, active, compiled, raw_texts = {}, [], [], {}
    for path in files:
        m = FILE_RE.match(path.name)
        try:
            data = al.load_json(path)
        except al.AuditError as e:
            rep.error(path.name, str(e))
            continue
        raw_texts[path.name] = path.read_text(encoding="utf-8")
        for err in al.validate(data, schema):
            rep.error(path.name, err)
        if not isinstance(data, dict) or "checks" not in data:
            continue
        if not m:
            rep.error(path.name, "file name must be NN-<category>.json")
        elif m.group(2) != data.get("category"):
            rep.error(path.name, f"file name category '{m.group(2)}' differs from '{data.get('category')}'")
        for check in data["checks"]:
            if not isinstance(check, dict) or "id" not in check:
                continue
            cid = check["id"]
            if cid in ids:
                rep.error(cid, f"duplicate id (also in {ids[cid]})")
            ids[cid] = path.name
            if check.get("category") != data.get("category"):
                rep.error(cid, f"category '{check.get('category')}' differs from the file's '{data.get('category')}'")
            if not all(k in check for pair in TEXT_PAIRS for k in pair) or "applies_when" not in check:
                continue  # schema errors already reported
            if check.get("status") == "active":
                active.append(cid)
            for en, pt in TEXT_PAIRS:
                if check[en].strip() == check[pt].strip():
                    rep.error(cid, f"{en} and {pt} are identical")
            cond = check["applies_when"]
            if cond["condition"] != "always":
                for key in ("not_applicable_en", "not_applicable_pt"):
                    if not cond.get(key):
                        rep.error(cid, f"applies_when.{key} is required when the condition is not 'always'")
            non_draft = False
            for ref in check["references"]:
                key = (ref["catalog"], ref["id"])
                if key in banned:
                    rep.error(cid, f"reference {ref['catalog']}:{ref['id']} is listed in do_not_use")
                elif key not in index:
                    rep.error(cid, f"reference {ref['catalog']}:{ref['id']} is not in catalog-index.json")
                elif index[key]["verification"] != "verified_draft":
                    non_draft = True
            if not non_draft:
                rep.error(cid, "needs at least one reference that is not verified_draft")
            if check.get("status") == "deprecated" and not check.get("deprecated_reason"):
                rep.error(cid, "deprecated check without deprecated_reason")
            for i, det in enumerate(check["detection"]):
                _validate_detector(cid, i, det, rep, compiled)

    # self-match: no pattern may match its own source; patterns that apply to data files (where
    # the check files themselves are scanned) may not match any check file at all
    for where, rx, source, contexts in compiled:
        if rx.search(source):
            rep.error(where, "pattern matches its own source text")
        if contexts & {"data", "any"}:
            for name, text in raw_texts.items():
                hit = rx.search(text)
                if hit:
                    rep.error(where, f"pattern matches the text of {name}: {al.sanitize(hit.group(0), 60)!r}")
                    break

    covered, fixture_files = set(), []
    if fixtures_dir and Path(fixtures_dir).is_dir():
        for path in sorted(Path(fixtures_dir).rglob("*.expected.json")):
            fixture_files.append(path)
            try:
                exp = al.load_json(path)
            except al.AuditError as e:
                rep.error(str(path), str(e))
                continue
            covered |= set(exp.get("must_fail", [])) | set(exp.get("must_attention", []))
        uncovered = [c for c in active if c not in covered]
        for cid in uncovered:
            (rep.error if require_fixtures else rep.warn)(cid, "no fixture expectation lists this check")
    else:
        uncovered = list(active)
        (rep.error if require_fixtures else rep.warn)(
            "fixtures", "fixtures folder not found (the skill may have been copied alone); coverage not checked")

    return {"files": len(files), "checks": len(ids), "active": len(active), "patterns": len(compiled),
            "fixture_files": len(fixture_files), "uncovered": uncovered,
            "errors": rep.errors, "warnings": rep.warnings, "valid": not rep.errors}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--checks-dir", type=Path, default=al.SKILL_ROOT / "checks")
    default_fixtures = al.SKILL_ROOT.parent.parent / "tests" / "fixtures" / al.SKILL_ROOT.name
    ap.add_argument("--fixtures-dir", type=Path, default=default_fixtures)
    ap.add_argument("--require-fixtures", action="store_true", help="missing fixture coverage is an error")
    args = ap.parse_args(argv)
    try:
        summary = validate(args.checks_dir, args.fixtures_dir, args.require_fixtures)
    except (al.AuditError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
