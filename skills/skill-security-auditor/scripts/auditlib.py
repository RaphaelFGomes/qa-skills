"""Shared helpers for skill-security-auditor scripts (Python 3.9+, standard library only).

Nothing in this module reads, imports or executes code from an audited skill. Audited files are
handled as bytes or text data only.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

VERSION = "1.0.1"
SKILL_ROOT = Path(__file__).resolve().parent.parent
STATUSES = ("PASS", "FAIL", "ATTENTION", "INCONCLUSIVE", "NOT_APPLICABLE")
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO")
SEVERITY_RANK = {s: i for i, s in enumerate(reversed(SEVERITIES))}  # INFO=0 … CRITICAL=4
STATUS_RANK = {"PASS": 0, "NOT_APPLICABLE": 1, "ATTENTION": 2, "INCONCLUSIVE": 3, "FAIL": 4}
MAX_JSON_BYTES = 20_000_000


class AuditError(Exception):
    """A problem with the auditor's own data or inputs (exit code 2 in the CLIs)."""


class PolicyError(AuditError):
    """A policy override tried to loosen the bundled policy."""


# --- JSON ----------------------------------------------------------------------------------------

def _no_constants(name):
    raise ValueError(f"non-standard JSON constant {name!r}")


def load_json(path: Path):
    path = Path(path)
    data = path.read_bytes()
    if len(data) > MAX_JSON_BYTES:
        raise AuditError(f"{path}: larger than {MAX_JSON_BYTES} bytes")
    try:
        return json.loads(data.decode("utf-8"), parse_constant=_no_constants)
    except (UnicodeDecodeError, ValueError) as e:
        raise AuditError(f"{path}: invalid JSON ({e})") from e


def dump_json(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def write_json(path: Path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump_json(obj), encoding="utf-8")


def canonical_sha256(obj) -> str:
    """Hash of a JSON value independent of key order and whitespace."""
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- schema validation (subset of JSON Schema 2020-12) -------------------------------------------

_TYPES = {
    "object": dict, "array": list, "string": str, "boolean": bool, "null": type(None),
}


def _type_ok(value, expected: str) -> bool:
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, _TYPES[expected])


def validate(instance, schema: dict, root: dict | None = None, path: str = "$") -> list:
    """Return a list of error strings; empty when the instance matches the schema."""
    root = root if root is not None else schema
    errors = []
    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/"):
            return [f"{path}: unsupported $ref {ref}"]
        target = root
        for part in ref[2:].split("/"):
            target = target[part]
        return validate(instance, target, root, path)
    if "anyOf" in schema:
        if not any(not validate(instance, sub, root, path) for sub in schema["anyOf"]):
            errors.append(f"{path}: does not match any allowed form")
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(instance, t) for t in types):
            return errors + [f"{path}: expected {'/'.join(types)}, got {type(instance).__name__}"]
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: must be {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} is not one of {schema['enum']}")
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: shorter than {schema['minLength']} characters")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: longer than {schema['maxLength']} characters")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: does not match {schema['pattern']}")
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: below {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: above {schema['maximum']}")
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: more than {schema['maxItems']} items")
        if schema.get("uniqueItems"):
            seen = [json.dumps(i, sort_keys=True) for i in instance]
            if len(seen) != len(set(seen)):
                errors.append(f"{path}: items are not unique")
        if "items" in schema:
            for i, item in enumerate(instance):
                errors += validate(item, schema["items"], root, f"{path}[{i}]")
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: missing required '{key}'")
        props = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for key, value in instance.items():
            if key in props:
                errors += validate(value, props[key], root, f"{path}.{key}")
            elif extra is False:
                errors.append(f"{path}: unexpected key '{key}'")
            elif isinstance(extra, dict):
                errors += validate(value, extra, root, f"{path}.{key}")
    return errors


def load_schema(name: str) -> dict:
    return load_json(SKILL_ROOT / "schemas" / name)


def validate_or_raise(instance, schema_name: str, label: str) -> None:
    errors = validate(instance, load_schema(schema_name))
    if errors:
        raise AuditError(f"{label} does not match {schema_name}:\n  " + "\n  ".join(errors[:20]))


# --- checks, catalog, i18n -----------------------------------------------------------------------

def load_check_files(checks_dir: Path | None = None) -> list:
    """Every checks/*.json file as (path, data), validated against check.schema.json."""
    checks_dir = Path(checks_dir or SKILL_ROOT / "checks")
    schema = load_schema("check.schema.json")
    out = []
    for path in sorted(checks_dir.glob("*.json")):
        data = load_json(path)
        errors = validate(data, schema)
        if errors:
            raise AuditError(f"{path.name}: invalid check file:\n  " + "\n  ".join(errors[:20]))
        out.append((path, data))
    if not out:
        raise AuditError(f"no check files in {checks_dir}")
    return out


def load_checks(checks_dir: Path | None = None, include_deprecated: bool = False) -> dict:
    """Active checks by ID, in file order, each with its category titles attached."""
    checks = {}
    for path, data in load_check_files(checks_dir):
        for check in data["checks"]:
            if check["id"] in checks:
                raise AuditError(f"duplicate check id {check['id']} in {path.name}")
            if check["status"] == "deprecated" and not include_deprecated:
                continue
            checks[check["id"]] = {
                **check,
                "category_title_en": data["category_title_en"],
                "category_title_pt": data["category_title_pt"],
            }
    return checks


def load_catalog_index() -> dict:
    data = load_json(SKILL_ROOT / "catalog-index.json")
    return {(e["catalog"], e["id"]): e for e in data["entries"]}


def load_catalog_sources() -> dict:
    return load_json(SKILL_ROOT / "catalog-sources.json")


def load_i18n(lang: str) -> dict:
    if lang not in ("en", "pt-BR"):
        raise AuditError(f"unsupported language {lang!r}")
    return load_json(SKILL_ROOT / "assets" / "i18n" / f"{lang}.json")


# --- policy (stricter-only overrides) ------------------------------------------------------------

def _require(cond: bool, message: str) -> None:
    if not cond:
        raise PolicyError(f"policy override would loosen the bundled policy: {message}")


def _check_override(base: dict, over: dict) -> None:
    for key in ("reject_severities", "auto_reject_checks", "extra_blocking_checks"):
        if key in over:
            _require(set(base.get(key, [])) <= set(over[key]), f"{key} may only add entries")
    for key in ("reject_on_blocking_fail", "reject_on_blocking_inconclusive", "reject_on_kev",
                "reject_invalid_skill", "require_not_applicable_justification"):
        if key in over and base.get(key):
            _require(over[key] is True, f"{key} cannot be turned off")
    if "catalog_stale_after_days" in over:
        _require(over["catalog_stale_after_days"] <= base["catalog_stale_after_days"],
                 "catalog_stale_after_days may only decrease")
    sem_b, sem_o = base.get("semantic", {}), over.get("semantic", {})
    for key in ("require_evidence_for_fail", "require_justification_for_pass"):
        if key in sem_o and sem_b.get(key):
            _require(sem_o[key] is True, f"semantic.{key} cannot be turned off")
    if "min_justification_chars" in sem_o:
        _require(sem_o["min_justification_chars"] >= sem_b.get("min_justification_chars", 0),
                 "semantic.min_justification_chars may only increase")
    if "evidence_line_tolerance" in sem_o:
        _require(sem_o["evidence_line_tolerance"] <= sem_b.get("evidence_line_tolerance", 10),
                 "semantic.evidence_line_tolerance may only decrease")
    for key, value in over.get("limits", {}).items():
        _require(value <= base["limits"][key], f"limits.{key} may only decrease")
    net_b, net_o = base.get("network", {}), over.get("network", {})
    if "allowed_hosts" in net_o:
        _require(set(net_o["allowed_hosts"]) <= set(net_b["allowed_hosts"]),
                 "network.allowed_hosts may only remove hosts")
    for key in ("kev_url", "ghsa_url"):
        if key in net_o:
            _require(net_o[key] == net_b[key], f"network.{key} cannot be redirected")


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            out[key] = _merge(base[key], value)
        else:
            out[key] = value
    return out


def load_policy(overrides=()) -> tuple:
    """(policy, sha256, override paths). Raises PolicyError if an override loosens a rule."""
    schema = load_schema("policy.schema.json")
    policy = load_json(SKILL_ROOT / "policy.json")
    errors = validate(policy, schema)
    if errors:
        raise AuditError("policy.json is invalid:\n  " + "\n  ".join(errors))
    used = []
    for path in overrides:
        over = load_json(Path(path))
        errors = validate(over, schema)
        if errors:
            raise AuditError(f"{path}: invalid policy override:\n  " + "\n  ".join(errors))
        _check_override(policy, over)
        policy = _merge(policy, over)
        policy["attention_severities"] = [s for s in policy["attention_severities"]
                                          if s not in policy["reject_severities"]]
        used.append(str(path))
    return policy, canonical_sha256(policy), used


# --- hashing and inventory helpers ---------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def aggregate_sha256(files: list) -> str:
    """files: dicts with 'path', 'sha256' and optional 'symlink_target' (see inventory.schema.json)."""
    lines = []
    for f in sorted(files, key=lambda x: x["path"]):
        digest = f"symlink:{f['symlink_target']}" if f.get("symlink_target") else f["sha256"]
        lines.append(f"{f['path']}\0{digest}\n")
    return sha256_bytes("".join(lines).encode("utf-8"))


# --- text safety ---------------------------------------------------------------------------------

_INVISIBLE_RANGES = (
    (0x00AD, 0x00AD, "soft_hyphen"), (0x034F, 0x034F, "zero_width"), (0x061C, 0x061C, "bidi"),
    (0x115F, 0x1160, "filler"), (0x17B4, 0x17B5, "zero_width"), (0x180B, 0x180F, "zero_width"),
    (0x200B, 0x200D, "zero_width"), (0x200E, 0x200F, "bidi"), (0x202A, 0x202E, "bidi"),
    (0x2060, 0x2064, "zero_width"), (0x2066, 0x2069, "bidi"), (0x206A, 0x206F, "zero_width"),
    (0x3164, 0x3164, "filler"), (0xFE00, 0xFE0F, "variation_selector"), (0xFEFF, 0xFEFF, "zero_width"),
    (0xFFA0, 0xFFA0, "filler"), (0xFFF9, 0xFFFB, "interlinear"), (0x1D173, 0x1D17A, "zero_width"),
    (0xE0000, 0xE007F, "tag"), (0xE0100, 0xE01EF, "variation_selector"),
    (0xE000, 0xF8FF, "private_use"), (0xF0000, 0xFFFFD, "private_use"), (0x100000, 0x10FFFD, "private_use"),
)


def invisible_class(ch: str):
    """Class name for invisible or control characters that can hide text, else None.

    Tab, newline and carriage return are allowed. A leading BOM is reported as zero_width too; the
    caller decides whether position 0 is acceptable.
    """
    cp = ord(ch)
    if cp in (9, 10, 13):
        return None
    if cp < 32 or cp == 127 or 0x80 <= cp <= 0x9F:
        return "control"
    for lo, hi, name in _INVISIBLE_RANGES:
        if lo <= cp <= hi:
            return name
    if unicodedata.category(ch) == "Cf":
        return "format"
    return None


def sanitize(text: str, limit: int = 200) -> str:
    """Make audited text safe to show: invisible characters become [U+XXXX], newlines become \\n,
    and the result is cut to `limit` visible characters. Escaping for HTML or Markdown is the
    renderer's job; this only removes what a reader could not see."""
    out = []
    for ch in text:
        if ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            continue
        elif ch == "\t":
            out.append(" ")
        elif invisible_class(ch):
            out.append(f"[U+{ord(ch):04X}]")
        else:
            out.append(ch)
    result = "".join(out).strip()
    return result if len(result) <= limit else result[: limit - 1] + "…"


def now_iso(override: str | None = None) -> str:
    """UTC timestamp; pass --now to a CLI to make output reproducible."""
    if override:
        return override
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def finding_key(f: dict) -> tuple:
    """Stable sort key so every report lists findings in the same order."""
    return (f.get("check_id", ""), f.get("file") or "", f.get("line") or 0,
            f.get("detector", ""), f.get("evidence") or "")
