#!/usr/bin/env python3
"""Self-review of skill-security-auditor: is the check catalogue current, and what should change?

usage:
  self_review.py --out DIR [--online] [--responses DIR | --record DIR] [--checks-dir DIR]
                 [--fixtures-dir DIR] [--min-per-category N] [--sources FILE]
                 [--known-issues FILE] [--now ISO]

Writes self-review.json and self-review-report.{en,pt-BR}.{md,html} in DIR, with five sections:
  1. catalogue age: catalog-sources.json last_verified and each check's last_reviewed, against the
     stricter of policy.json catalog_stale_after_days and catalog-sources.json review_interval_days;
  2. source versions (--online only): each catalog's version_check rule applied to its URL;
  3. coverage: active checks per category, checks without a fixture, semantic detectors without
     instructions_en, references whose catalog-index.json entry is a draft or has a caveat;
  4. known issues: feedback/known-issues.md;
  5. proposals: unified diffs against the current files.

The auditor never changes itself: this script writes only to DIR (and to --record DIR). Proposals
are text for a human to review, approve and apply.

Web content is untrusted data. Only a short, version-shaped value is extracted from a response; it
is shown with its source URL and marked for review, and nothing in it is ever followed.

Network (--online only): HTTPS to the hosts in policy.json network.allowed_hosts, with the policy
timeout and a size cap. --record DIR saves every response; --responses DIR replays saved responses
without touching the network.

version_check rule (catalog-sources.json, one per catalog):
  url        HTTPS URL on an allowed host
  kind       "json", "text" or "manual" (manual sources are always reported as not checked)
  hint       what a human should look at
  json_path  (json) list of steps from the root: a key, an index, "*" for every item, or
             {"key": K, "equals": V} / {"key": K, "contains": S} to keep matching objects
  version_field, date_field   (json) fields of the selected objects (else the value itself)
  regex      (text) Python regex; named groups feed record_as, "date" is the release date
  flags      (text) any of IGNORECASE, MULTILINE, DOTALL
  date_regex (text) optional regex with a "date" group, used when regex captures no date
  markers    optional {name: {"regex": R, "found": A, "missing": B}}: A if R occurs, else B
  record_as  template that turns the groups into the recorded form (default "{version}")
  select     "first" or "max" (highest version) when several values match
  max_bytes  (text) read only this many bytes from the start of the file

Exit codes: 0 nothing to update, 1 warnings or proposals, 2 usage, input or internal error.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import html
import http.client
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import auditlib as al  # noqa: E402

SCHEMA = "self-review/1"
RESPONSE_SCHEMA = "self-review-response/1"
SKILL_ROOT = al.SKILL_ROOT
REPO_ROOT = SKILL_ROOT.parent.parent if SKILL_ROOT.parent.name == "skills" else None
DISPLAY_BASE = REPO_ROOT or SKILL_ROOT.parent
DEFAULT_FIXTURES = REPO_ROOT / "tests" / "fixtures" / "skill-security-auditor" if REPO_ROOT else None
DEFAULT_WINDOW_DAYS = 90
DEFAULT_MIN_PER_CATEGORY = 2
DEFAULT_MAX_BYTES = 2_000_000      # cap for a response read in full
MAX_PREFIX_BYTES = 1_000_000       # upper bound for a rule's max_bytes
MAX_RESPONSE_FILES = 500
MAX_FIXTURE_FILES = 5000
MAX_CANDIDATES = 1000
LANGS = ("en", "pt-BR")
OUTPUT_FILES = ("self-review.json", "self-review-report.en.md", "self-review-report.pt-BR.md",
                "self-review-report.en.html", "self-review-report.pt-BR.html")
CHECK_ID_RE = re.compile(r"^[A-Z]{2}-[0-9]{2}$")
KI_ID_RE = re.compile(r"^KI-[0-9]{3,}$")
EXAMPLE_KI = "KI-000"
VALUE_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z .+_()-]{0,39}$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}(?:-[0-9]{2})?$")
CAVEATS = ("verified_draft", "verified_with_caveat")
FLAGS = {"IGNORECASE": re.IGNORECASE, "MULTILINE": re.MULTILINE, "DOTALL": re.DOTALL}
MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july",
                                      "august", "september", "october", "november", "december"), 1)}
PROPOSAL_ORDER = ("catalog_version", "catalog_last_verified", "check_last_reviewed", "fixture_stub",
                  "known_issue_fixed", "known_issue_fixture")


# --- small helpers -------------------------------------------------------------------------------

def load_texts(lang: str) -> dict:
    return al.load_json(SKILL_ROOT / "assets" / "i18n" / f"self-review.{lang}.json")


def fmt(template: str, params: dict, lang: str = "en") -> str:
    """Fill a fixed text. A parameter given as {"en": ..., "pt-BR": ...} is picked per language."""
    values = {}
    for key, value in params.items():
        if isinstance(value, dict) and set(value) == set(LANGS):
            value = value[lang]
        values[key] = ", ".join(str(x) for x in value) if isinstance(value, (list, tuple)) else value
    return template.format_map(values)


def loc(texts: dict, *keys) -> dict:
    """The same fixed text in both languages, as a per-language parameter for fmt()."""
    out = {}
    for lang in LANGS:
        node = texts[lang]
        for key in keys:
            node = node[key]
        out[lang] = node
    return out


def display_path(path) -> str:
    """Path as shown in reports and diffs: relative to the repository (or the folder holding the
    skill) when inside it, else absolute."""
    path = Path(path).resolve()
    try:
        return path.relative_to(DISPLAY_BASE.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def is_inside(path: Path, root: Path) -> bool:
    try:
        Path(path).resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def parse_now(value) -> tuple:
    """(timestamp shown in the report, UTC date used for every age)."""
    stamp = al.now_iso(value)
    text = stamp.strip()
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
            return stamp, date.fromisoformat(text)
        moment = datetime.fromisoformat(re.sub(r"[Zz]$", "+00:00", text))
    except ValueError as e:
        raise al.AuditError(f"--now: not an ISO 8601 date or time: {value!r}") from e
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc)
    return stamp, moment.date()


def parse_day(value):
    if not isinstance(value, str):
        return None
    m = re.match(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})", value.strip())
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def normalize_date(value):
    """ISO date (YYYY-MM-DD or YYYY-MM) from the forms the sources use, else None."""
    if not isinstance(value, str):
        return None
    text = " ".join(urllib.parse.unquote(value).split())
    m = re.match(r"^([0-9]{4})-([0-9]{2})(?:-([0-9]{2}))?", text)
    if m:
        out = "-".join(g for g in m.groups() if g)
        return out if DATE_RE.match(out) else None
    m = re.match(r"^([A-Za-z]+)\.? ([0-9]{1,2}), ([0-9]{4})$", text)
    if m and m.group(1).lower() in MONTHS:
        return f"{m.group(3)}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    m = re.match(r"^([A-Za-z]+) ([0-9]{4})$", text)
    if m and m.group(1).lower() in MONTHS:
        return f"{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}"
    return None


def version_key(value: str) -> tuple:
    parts = [int(x) for x in re.findall(r"[0-9]+", value or "")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def int_setting(value, default: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else default


class Notes:
    """Warnings collected by every section, with their messages in both languages."""

    def __init__(self, texts: dict):
        self.texts = texts
        self.items = []

    def warn(self, section: str, code: str, **params) -> None:
        self.items.append({
            "section": section, "code": code,
            "params": {k: v["en"] if isinstance(v, dict) else v for k, v in params.items()},
            "message_en": fmt(self.texts["en"]["messages"][code], params, "en"),
            "message_pt": fmt(self.texts["pt-BR"]["messages"][code], params, "pt-BR"),
        })


# --- JSON text editing (for proposals) -----------------------------------------------------------

_WS = re.compile(r"[ \t\n\r]*")
_SCALAR = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][-+]?[0-9]+)?|true|false|null")


def json_spans(text: str) -> dict:
    """Map each JSON path (a tuple of keys and indexes) to the (start, end) offsets of its value."""
    spans = {}

    def skip(i):
        return _WS.match(text, i).end()

    def value(i, path):
        i = skip(i)
        start = i
        ch = text[i:i + 1]
        if ch == "{":
            i = skip(i + 1)
            if text[i:i + 1] == "}":
                i += 1
            else:
                while True:
                    i = skip(i)
                    if text[i:i + 1] != '"':
                        raise ValueError(f"expected a key at offset {i}")
                    key, i = json.decoder.scanstring(text, i + 1)
                    i = skip(i)
                    if text[i:i + 1] != ":":
                        raise ValueError(f"expected ':' at offset {i}")
                    i = skip(value(i + 1, path + (key,)))
                    if text[i:i + 1] == ",":
                        i += 1
                        continue
                    if text[i:i + 1] != "}":
                        raise ValueError(f"expected ',' or '}}' at offset {i}")
                    i += 1
                    break
        elif ch == "[":
            i = skip(i + 1)
            if text[i:i + 1] == "]":
                i += 1
            else:
                n = 0
                while True:
                    i = skip(value(i, path + (n,)))
                    n += 1
                    if text[i:i + 1] == ",":
                        i += 1
                        continue
                    if text[i:i + 1] != "]":
                        raise ValueError(f"expected ',' or ']' at offset {i}")
                    i += 1
                    break
        elif ch == '"':
            _, i = json.decoder.scanstring(text, i + 1)
        else:
            m = _SCALAR.match(text, i)
            if not m:
                raise ValueError(f"unexpected value at offset {i}")
            i = m.end()
        spans[path] = (start, i)
        return i

    end = skip(value(0, ()))
    if end != len(text):
        raise ValueError("extra data after the JSON value")
    return spans


def edit_json_text(text: str, changes: dict):
    """Replace the given values in place, keeping the rest of the file byte for byte. Returns the
    new text, or None when the result would not be exactly the intended JSON document."""
    try:
        spans = json_spans(text)
        expected = json.loads(text)
    except ValueError:
        return None
    out = text
    for path, new_value in sorted(changes.items(), key=lambda kv: spans.get(kv[0], (-1, -1))[0],
                                  reverse=True):
        if path not in spans:
            return None
        start, end = spans[path]
        out = out[:start] + json.dumps(new_value, ensure_ascii=False) + out[end:]
        node = expected
        for step in path[:-1]:
            node = node[step]
        node[path[-1]] = new_value
    try:
        return out if json.loads(out) == expected else None
    except ValueError:
        return None


def unified_diff(old: str, new: str, path: str, new_file: bool = False) -> str:
    lines = difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True),
                                 fromfile="/dev/null" if new_file else f"a/{path}", tofile=f"b/{path}", n=3)
    return "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                   for line in lines)


# --- section 1: catalogue age --------------------------------------------------------------------

def review_staleness(sources: dict, catalogue: dict, policy: dict, today: date, notes: Notes) -> dict:
    policy_days = int_setting(policy.get("catalog_stale_after_days"), DEFAULT_WINDOW_DAYS)
    sources_days = int_setting(sources.get("review_interval_days"), DEFAULT_WINDOW_DAYS)
    window = min(policy_days, sources_days)

    def state(value):
        day = parse_day(value)
        if day is None:
            return None, "invalid"
        age = (today - day).days
        return age, "future" if age < 0 else "stale" if age > window else "ok"

    age, status = state(sources.get("last_verified"))
    catalog = {"last_verified": sources.get("last_verified"), "age_days": age, "status": status}
    if status == "invalid":
        notes.warn("staleness", "catalog_date_invalid", value=str(sources.get("last_verified")))
    elif status == "stale":
        notes.warn("staleness", "catalog_stale", date=catalog["last_verified"], days=age, window=window)
    elif status == "future":
        notes.warn("staleness", "catalog_date_future", date=catalog["last_verified"], today=today.isoformat())

    checks = []
    for cid, entry in catalogue.items():
        check = entry["check"]
        if check["status"] != "active":
            continue
        age, status = state(check.get("last_reviewed"))
        if status != "ok":
            checks.append({"check_id": cid, "last_reviewed": check.get("last_reviewed"),
                           "age_days": age, "status": status, "file": display_path(entry["path"])})
    stale = [c["check_id"] for c in checks if c["status"] in ("stale", "invalid")]
    future = [c["check_id"] for c in checks if c["status"] == "future"]
    if stale:
        notes.warn("staleness", "checks_stale", count=len(stale), window=window, ids=stale)
    if future:
        notes.warn("staleness", "checks_date_future", count=len(future), ids=future)
    return {"window_days": window, "policy_days": policy_days, "sources_days": sources_days,
            "today": today.isoformat(), "catalog": catalog, "checks": checks}


# --- section 2: source versions ------------------------------------------------------------------

class RuleError(Exception):
    def __init__(self, reason: str, detail: str = ""):
        super().__init__(detail or reason)
        self.reason = reason
        self.detail = detail


class _SafeRedirects(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only to another HTTPS URL on an allowed host."""

    def __init__(self, fetcher):
        super().__init__()
        self.fetcher = fetcher

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if self.fetcher.url_problem(newurl):
            raise urllib.error.URLError("redirect to a URL that policy.json does not allow")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Fetcher:
    """Live, recording or replaying HTTP GET, restricted to policy.json network.allowed_hosts."""

    def __init__(self, policy: dict, responses=None, record=None):
        net = policy.get("network", {})
        self.allowed = {h.lower() for h in net.get("allowed_hosts", [])}
        self.timeout = int_setting(net.get("timeout_seconds"), 20)
        self.record = Path(record) if record else None
        self.replay = load_responses(Path(responses)) if responses else None
        self.cache = {}
        self.opener = None

    @property
    def mode(self) -> str:
        return "replay" if self.replay is not None else "record" if self.record else "online"

    def url_problem(self, url) -> bool:
        try:
            parts = urllib.parse.urlsplit(url)
            port = parts.port
        except (ValueError, TypeError, AttributeError):
            return True
        return (parts.scheme != "https" or bool(parts.username or parts.password)
                or (parts.hostname or "").lower() not in self.allowed or port not in (None, 443))

    def get(self, url: str, max_bytes=None) -> dict:
        key = (url, max_bytes)
        if key not in self.cache:
            if self.replay is not None:
                self.cache[key] = self._recorded(url, max_bytes)
            else:
                result = self._live(url, max_bytes)
                if self.record:
                    self._save(url, result)
                self.cache[key] = result
        return self.cache[key]

    def _recorded(self, url: str, max_bytes) -> dict:
        """A replayed response, held to the same size cap as a live one."""
        result = self.replay.get(url)
        if result is None:
            return {"status": None, "body": "", "truncated": False, "error": "no recorded response",
                    "reason": "no_recorded_response"}
        if result["error"]:
            return result
        size = len(result["body"].encode("utf-8"))
        if max_bytes and size > max_bytes:
            body = result["body"].encode("utf-8")[:max_bytes].decode("utf-8", errors="ignore")
            return {**result, "body": body, "truncated": True}
        if not max_bytes and size > DEFAULT_MAX_BYTES:
            return {**result, "body": "", "error": f"larger than {DEFAULT_MAX_BYTES} bytes", "reason": "too_large"}
        return result

    def _live(self, url: str, max_bytes) -> dict:
        if self.opener is None:
            self.opener = urllib.request.build_opener(
                _SafeRedirects(self), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        cap = max_bytes or DEFAULT_MAX_BYTES
        host = (urllib.parse.urlsplit(url).hostname or "").lower()
        headers = {"User-Agent": f"skill-security-auditor-self-review/{al.VERSION}",
                   "Accept": "application/vnd.github+json" if host == "api.github.com" else "*/*"}
        if max_bytes:
            headers["Range"] = f"bytes=0-{max_bytes - 1}"
        failure = {"status": None, "body": "", "truncated": False, "reason": "unreachable"}
        try:
            with self.opener.open(urllib.request.Request(url, headers=headers), timeout=self.timeout) as resp:
                status = resp.status
                data = resp.read(cap + 1)
        except urllib.error.HTTPError as e:
            return {**failure, "status": e.code, "error": f"HTTP {e.code}"}
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            return {**failure, "error": al.sanitize(f"{type(e).__name__}: {e}", 160)}
        if status not in (200, 206):
            return {**failure, "status": status, "error": f"HTTP {status}"}
        truncated = False
        if len(data) > cap:
            if not max_bytes:
                return {**failure, "status": status, "reason": "too_large",
                        "error": f"larger than {cap} bytes"}
            data, truncated = data[:max_bytes], True
        return {"status": status, "body": data.decode("utf-8", errors="replace"),
                "truncated": truncated or status == 206, "error": None, "reason": None}

    def _save(self, url: str, result: dict) -> None:
        slug = re.sub(r"[^A-Za-z0-9]+", "-", url.split("://", 1)[-1]).strip("-")[:80]
        name = f"{slug}-{hashlib.sha256(url.encode('utf-8')).hexdigest()[:8]}.json"
        al.write_json(self.record / name, {"schema": RESPONSE_SCHEMA, "url": url, **result})


def load_responses(folder: Path) -> dict:
    if not folder.is_dir():
        raise al.AuditError(f"--responses: folder not found: {folder}")
    files = sorted(folder.glob("*.json"))
    if len(files) > MAX_RESPONSE_FILES:
        raise al.AuditError(f"--responses: more than {MAX_RESPONSE_FILES} files in {folder}")
    out = {}
    for path in files:
        doc = al.load_json(path)
        if not isinstance(doc, dict) or doc.get("schema") != RESPONSE_SCHEMA or not isinstance(doc.get("url"), str):
            raise al.AuditError(f"{path}: not a recorded response ({RESPONSE_SCHEMA})")
        if doc["url"] in out:
            raise al.AuditError(f"{path}: a second recorded response for {doc['url']}")
        error = doc.get("error")
        out[doc["url"]] = {
            "status": doc.get("status"), "body": doc.get("body") if isinstance(doc.get("body"), str) else "",
            "truncated": bool(doc.get("truncated")), "error": al.sanitize(str(error), 160) if error else None,
            "reason": doc.get("reason") or ("unreachable" if error else None),
        }
    return out


def _walk(doc, path) -> list:
    if not isinstance(path, list):
        raise RuleError("rule_error", "json_path must be a list")
    nodes = [doc]
    for step in path:
        found = []
        for node in nodes:
            if step == "*":
                found.extend(node if isinstance(node, list) else node.values() if isinstance(node, dict) else [])
            elif isinstance(step, str):
                if isinstance(node, dict) and step in node:
                    found.append(node[step])
            elif isinstance(step, int) and not isinstance(step, bool):
                if isinstance(node, list) and -len(node) <= step < len(node):
                    found.append(node[step])
            elif isinstance(step, dict) and isinstance(step.get("key"), str) and ("equals" in step or "contains" in step):
                for item in node if isinstance(node, list) else [node]:
                    if not isinstance(item, dict):
                        continue
                    value = item.get(step["key"])
                    if ("equals" in step and value == step["equals"]) or (
                            "contains" in step and isinstance(value, str) and str(step["contains"]) in value):
                        found.append(item)
            else:
                raise RuleError("rule_error", f"invalid json_path step {step!r}")
        nodes = found
    return nodes


def _compile(pattern, flag_names) -> re.Pattern:
    if not isinstance(pattern, str) or not isinstance(flag_names or [], list):
        raise RuleError("rule_error", "regex must be a string and flags a list")
    flags = 0
    for name in flag_names or []:
        if name not in FLAGS:
            raise RuleError("rule_error", f"unknown regex flag {name!r}")
        flags |= FLAGS[name]
    try:
        return re.compile(pattern, flags)
    except re.error as e:
        raise RuleError("rule_error", f"invalid regex: {e}") from e


def apply_rule(rule: dict, body: str) -> tuple:
    """(observed value in the recorded form, release date or None). Raises RuleError."""
    kind = rule.get("kind")
    select = rule.get("select", "first")
    template = rule.get("record_as", "{version}")
    if select not in ("first", "max") or not isinstance(template, str):
        raise RuleError("rule_error", "select must be 'first' or 'max' and record_as a string")
    markers = {}
    for name, marker in sorted((rule.get("markers") or {}).items()):
        if not isinstance(marker, dict) or not all(isinstance(marker.get(k), str) for k in ("regex", "found", "missing")):
            raise RuleError("rule_error", f"marker {name!r} needs regex, found and missing")
        markers[name] = marker["found"] if _compile(marker["regex"], []).search(body) else marker["missing"]

    candidates = []
    if kind == "json":
        try:
            doc = json.loads(body)
        except ValueError as e:
            raise RuleError("unparsable", "the response is not valid JSON") from e
        version_field, date_field = rule.get("version_field"), rule.get("date_field")
        for node in _walk(doc, rule.get("json_path", [])):
            value = node.get(version_field) if version_field and isinstance(node, dict) else None if version_field else node
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                value = str(value)
            if isinstance(value, str):
                groups = {"version": value}
                if date_field and isinstance(node, dict) and isinstance(node.get(date_field), str):
                    groups["date"] = node[date_field]
                candidates.append(groups)
    elif kind == "text":
        for m in _compile(rule.get("regex"), rule.get("flags")).finditer(body):
            candidates.append({k: v for k, v in m.groupdict().items() if v is not None})
            if len(candidates) >= MAX_CANDIDATES:
                break
    else:
        raise RuleError("rule_error", f"unknown kind {kind!r}")

    fallback_date = None
    if rule.get("date_regex") and kind == "text":
        m = _compile(rule["date_regex"], rule.get("flags")).search(body)
        fallback_date = m.groupdict().get("date") if m else None

    results = []
    for groups in candidates:
        groups = {**markers, **groups}
        if not all(isinstance(v, str) and VALUE_RE.match(v) for k, v in groups.items() if k != "date"):
            continue
        try:
            observed = " ".join(template.format(**groups).split())
        except (KeyError, IndexError, ValueError) as e:
            raise RuleError("rule_error", "record_as names a group the rule does not capture") from e
        if VALUE_RE.match(observed):
            results.append((observed, normalize_date(groups.get("date") or fallback_date)))
    if not results:
        raise RuleError("unparsable", "no version-shaped value matched the rule")
    return max(results, key=lambda r: version_key(r[0])) if select == "max" else results[0]


def compare_versions(observed: str, recorded: str) -> tuple:
    if " ".join(observed.split()) == " ".join(str(recorded).split()):
        return "same", None
    a, b = version_key(observed), version_key(str(recorded))
    if a and b and a != b:
        return "changed", "newer" if a > b else "older"
    return "changed", "different"


def review_sources(sources: dict, fetcher: Fetcher, notes: Notes) -> list:
    results = []
    for cat in sources.get("catalogs", []):
        rule = cat.get("version_check") if isinstance(cat.get("version_check"), dict) else {}
        url = rule.get("url") if isinstance(rule.get("url"), str) else ""
        res = {"catalog": cat.get("key"), "name": cat.get("name"), "recorded_version": cat.get("version"),
               "recorded_release_date": cat.get("release_date"), "url": url, "kind": rule.get("kind"),
               "hint": rule.get("hint", ""), "status": "could_not_check", "direction": None, "reason": None,
               "detail": None, "observed_version": None, "observed_date": None, "untrusted": False}
        results.append(res)
        max_bytes = rule.get("max_bytes")
        if rule.get("kind") == "manual":
            res["reason"] = "manual"
        elif not url or (max_bytes is not None and (rule.get("kind") != "text" or not isinstance(max_bytes, int)
                                                     or isinstance(max_bytes, bool) or not 0 < max_bytes <= MAX_PREFIX_BYTES)):
            res["reason"], res["detail"] = "rule_error", "url missing, or max_bytes not allowed for this rule"
        elif fetcher.url_problem(url):
            res["reason"] = "host_not_allowed"
        else:
            resp = fetcher.get(url, max_bytes)
            if resp.get("error"):
                res["reason"], res["detail"] = resp.get("reason") or "unreachable", resp["error"]
            else:
                try:
                    observed, observed_date = apply_rule(rule, resp["body"])
                except RuleError as e:
                    res["reason"], res["detail"] = e.reason, e.detail
                else:
                    res.update(observed_version=observed, observed_date=observed_date, untrusted=True)
                    res["status"], res["direction"] = compare_versions(observed, cat.get("version", ""))
        params = {"catalog": res["catalog"], "url": url or "—"}
        if res["status"] == "could_not_check":
            if res["reason"] == "manual":
                notes.warn("sources", "source_manual", hint=res["hint"] or "—", **params)
            else:
                notes.warn("sources", "source_unchecked", reason=loc(notes.texts, "reason", res["reason"]), **params)
        elif res["status"] == "changed":
            notes.warn("sources", f"source_{res['direction']}", observed=res["observed_version"],
                       recorded=res["recorded_version"], **params)
    return results


# --- section 3: coverage -------------------------------------------------------------------------

def _collect_ids(obj, checks: set, issues: set, depth: int = 0) -> None:
    if depth > 50:
        return
    if isinstance(obj, dict):
        for key, value in obj.items():
            _collect_ids(key, checks, issues, depth + 1)
            _collect_ids(value, checks, issues, depth + 1)
    elif isinstance(obj, list):
        for value in obj:
            _collect_ids(value, checks, issues, depth + 1)
    elif isinstance(obj, str):
        if CHECK_ID_RE.match(obj):
            checks.add(obj)
        elif KI_ID_RE.match(obj):
            issues.add(obj)


def scan_fixtures(folder) -> dict:
    """Which check and known-issue IDs each <name>.expected.json names. A stub (top-level 'todo'
    key) covers nothing until it is finished."""
    out = {"dir": display_path(folder) if folder else None, "available": bool(folder and folder.is_dir()),
           "expected_files": 0, "stubs": [], "unreadable": [], "by_check": {}, "by_issue": {}}
    if not out["available"]:
        return out
    files = sorted(p for p in folder.rglob("*.expected.json") if p.is_file())[:MAX_FIXTURE_FILES]
    out["expected_files"] = len(files)
    for path in files:
        rel = path.relative_to(folder).as_posix()
        try:
            data = al.load_json(path)
        except al.AuditError:
            out["unreadable"].append(rel)
            continue
        if isinstance(data, dict) and "todo" in data:
            out["stubs"].append(rel)
            continue
        checks, issues = set(), set()
        _collect_ids(data, checks, issues)
        for cid in sorted(checks):
            out["by_check"].setdefault(cid, []).append(rel)
        for kid in sorted(issues):
            out["by_issue"].setdefault(kid, []).append(rel)
    return out


def review_coverage(catalogue: dict, categories: list, index: dict, fixtures: dict,
                    min_per_category: int, notes: Notes) -> dict:
    entries = {(e["catalog"], e["id"]): e for e in index.get("entries", [])}
    do_not_use = {(e["catalog"], e["id"]): e for e in index.get("do_not_use", [])}
    active = {cid: e for cid, e in catalogue.items() if e["check"]["status"] == "active"}
    titles = {}
    for e in catalogue.values():
        titles.setdefault(e["check"]["category"], (e["category_title_en"], e["category_title_pt"]))

    rows = []
    for cat in categories:
        ids = [cid for cid, e in active.items() if e["check"]["category"] == cat]
        status = "missing" if not ids else "thin" if len(ids) < min_per_category else "ok"
        en, pt = titles.get(cat, (cat, cat))
        rows.append({"category": cat, "title_en": en, "title_pt": pt, "active": len(ids), "checks": ids,
                     "status": status})
        if status == "missing":
            notes.warn("coverage", "category_missing", category=cat)
        elif status == "thin":
            notes.warn("coverage", "category_thin", category=cat, count=len(ids), min=min_per_category)

    if not fixtures["available"]:
        notes.warn("coverage", "fixtures_missing", dir=fixtures["dir"] or "tests/fixtures/skill-security-auditor")
        uncovered = []
    else:
        for rel in fixtures["unreadable"]:
            notes.warn("coverage", "fixture_unreadable", file=rel)
        for rel in fixtures["stubs"]:
            notes.warn("coverage", "fixture_stub", file=rel)
        uncovered = [cid for cid in active if cid not in fixtures["by_check"]]
        if uncovered:
            notes.warn("coverage", "checks_without_fixture", count=len(uncovered), ids=uncovered)

    no_instructions = [cid for cid, e in active.items()
                       if any(d.get("type") == "semantic" and not d.get("instructions_en")
                              for d in e["check"]["detection"])]
    if no_instructions:
        notes.warn("coverage", "semantic_without_instructions", count=len(no_instructions), ids=no_instructions)

    reverify, problems = {}, []
    for cid, e in active.items():
        for ref in e["check"]["references"]:
            key = (ref["catalog"], ref["id"])
            if key in do_not_use:
                problems.append({"check_id": cid, "catalog": key[0], "id": key[1], "problem": "do_not_use"})
                notes.warn("coverage", "reference_do_not_use", check=cid, ref=f"{key[0]}:{key[1]}")
            elif key not in entries:
                problems.append({"check_id": cid, "catalog": key[0], "id": key[1], "problem": "not_in_index"})
                notes.warn("coverage", "reference_not_in_index", check=cid, ref=f"{key[0]}:{key[1]}")
            elif entries[key].get("verification") in CAVEATS:
                item = reverify.setdefault(key, {
                    "catalog": key[0], "id": key[1], "verification": entries[key]["verification"],
                    "name": entries[key].get("name", ""), "url": entries[key].get("url", ""), "checks": []})
                if cid not in item["checks"]:
                    item["checks"].append(cid)

    return {"min_per_category": min_per_category, "active_checks": len(active),
            "deprecated_checks": len(catalogue) - len(active), "categories": rows,
            "fixtures": {**{k: fixtures[k] for k in ("dir", "available", "expected_files", "stubs", "unreadable")},
                         "uncovered": uncovered,
                         "covered": {cid: fixtures["by_check"][cid] for cid in active if cid in fixtures["by_check"]}},
            "semantic_without_instructions": no_instructions,
            "references_to_reverify": [reverify[k] for k in sorted(reverify)],
            "reference_problems": problems}


# --- section 4: known issues ---------------------------------------------------------------------

_KI_HEADING = re.compile(r"^##[ \t]+(KI-[0-9]{3,})[ \t]*:[ \t]*(.+?)[ \t]*$")
_KI_FIELD = re.compile(r"^[ \t]*[-*][ \t]+(Check|Kind|Status|Example|Proposal)[ \t]*:[ \t]*(.*?)[ \t]*$", re.IGNORECASE)
_FENCE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
_KINDS = ("false-positive", "false-negative")
_FIXED = re.compile(r"^fixed in ([0-9]+\.[0-9]+\.[0-9]+)$", re.IGNORECASE)


def parse_known_issues(text: str) -> dict:
    """Entries of feedback/known-issues.md. Fenced code blocks and the example entry (KI-000) are
    skipped; every other '## KI-NNN: title' heading starts an entry made of '- Field: value' lines."""
    issues, problems, skipped = [], [], 0
    fence, current, last = None, None, None

    def finish(entry):
        nonlocal skipped
        if entry is None:
            return
        if entry["id"] == EXAMPLE_KI:
            skipped += 1
            return
        f = {k: v[0] for k, v in entry["fields"].items()}
        issue = {"id": entry["id"], "title": entry["title"], "line": entry["line"],
                 "check": f.get("check", ""), "kind": f.get("kind", "").lower(), "status": None, "fixed_in": None,
                 "example": f.get("example", ""), "proposal": f.get("proposal", ""), "problems": [],
                 "status_line": entry["fields"].get("status", (None, None))[1]}
        status = f.get("status", "")
        fixed = _FIXED.match(status)
        if status.lower() == "open":
            issue["status"] = "open"
        elif fixed:
            issue["status"], issue["fixed_in"] = "fixed", fixed.group(1)
        else:
            issue["problems"].append("status")
        if not CHECK_ID_RE.match(issue["check"]):
            issue["problems"].append("check")
        if issue["kind"] not in _KINDS:
            issue["problems"].append("kind")
        for field in ("example", "proposal"):
            if not issue[field]:
                issue["problems"].append(field)
        issues.append(issue)

    for n, line in enumerate(text.splitlines(), 1):
        m = _FENCE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not line.strip()[len(m.group(1)):].strip():
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        if re.match(r"^#{1,6}[ \t]", line):
            finish(current)
            current, last = None, None
            h = _KI_HEADING.match(line)
            if h:
                current = {"id": h.group(1), "title": h.group(2), "line": n, "fields": {}}
            elif re.match(r"^#{1,6}[ \t]+KI-", line):
                problems.append({"line": n, "problem": "heading"})
            continue
        if current is None:
            continue
        f = _KI_FIELD.match(line)
        if f:
            last = f.group(1).lower()
            current["fields"][last] = (f.group(2), n)
        elif last and line.strip() and line[:1] in (" ", "\t"):
            value, at = current["fields"][last]
            current["fields"][last] = ((value + " " + line.strip()).strip(), at)
    finish(current)
    return {"issues": issues, "problems": problems, "examples_skipped": skipped}


def review_known_issues(path: Path, catalogue: dict, fixtures: dict, notes: Notes) -> dict:
    out = {"file": display_path(path), "found": path.is_file(), "issues": [], "problems": [], "examples_skipped": 0}
    if not out["found"]:
        notes.warn("known_issues", "known_issues_missing", file=out["file"])
        return out
    parsed = parse_known_issues(path.read_text(encoding="utf-8"))
    out.update(problems=parsed["problems"], examples_skipped=parsed["examples_skipped"])
    for p in parsed["problems"]:
        notes.warn("known_issues", "known_issue_heading", line=p["line"])
    seen = set()
    for issue in parsed["issues"]:
        entry = catalogue.get(issue["check"])
        issue["check_status"] = entry["check"]["status"] if entry else "unknown"
        issue["covered_by"] = fixtures["by_issue"].get(issue["id"], []) if fixtures["available"] else []
        issue["check_fixtures"] = fixtures["by_check"].get(issue["check"], []) if fixtures["available"] else []
        out["issues"].append(issue)
        if issue["id"] in seen:
            notes.warn("known_issues", "known_issue_duplicate", id=issue["id"])
        seen.add(issue["id"])
        if issue["problems"]:
            notes.warn("known_issues", "known_issue_invalid", id=issue["id"], fields=issue["problems"])
        if issue["check_status"] != "active" and "check" not in issue["problems"]:
            notes.warn("known_issues", "known_issue_unknown_check", id=issue["id"], check=issue["check"])
        if issue["status"] == "open":
            notes.warn("known_issues", "known_issue_open", id=issue["id"], check=issue["check"],
                       title=issue["title"])
        elif issue["status"] == "fixed" and fixtures["available"] and not issue["covered_by"]:
            notes.warn("known_issues", "known_issue_unguarded", id=issue["id"])
    return out


# --- section 5: proposals ------------------------------------------------------------------------

class Proposals:
    def __init__(self, texts: dict):
        self.texts = texts
        self.items = []

    def add(self, kind: str, params: dict, file: str, diff: str, sort_key: str, source_url=None,
            new_file: bool = False) -> None:
        if not diff:
            return
        tx = {lang: self.texts[lang]["proposal_kinds"][kind] for lang in LANGS}
        self.items.append({
            "kind": kind, "_key": (PROPOSAL_ORDER.index(kind), file, sort_key),
            "title_en": fmt(tx["en"]["title"], params, "en"), "title_pt": fmt(tx["pt-BR"]["title"], params, "pt-BR"),
            "note_en": fmt(tx["en"]["note"], params, "en"), "note_pt": fmt(tx["pt-BR"]["note"], params, "pt-BR"),
            "file": file, "new_file": new_file, "diff": diff,
            "source": "web" if source_url else "local", "source_url": source_url, "untrusted": bool(source_url),
            "requires_human_approval": True,
            "revalidate_en": self.texts["en"]["proposals"]["revalidate"],
            "revalidate_pt": self.texts["pt-BR"]["proposals"]["revalidate"],
        })

    def add_edit(self, kind: str, params: dict, path: Path, old: str, new: str, sort_key: str,
                 source_url=None, new_file: bool = False) -> None:
        if old != new:
            shown = display_path(path)
            self.add(kind, params, shown, unified_diff(old, new, shown, new_file), sort_key, source_url, new_file)

    def finish(self) -> list:
        out = []
        for n, p in enumerate(sorted(self.items, key=lambda p: p["_key"]), 1):
            p.pop("_key")
            out.append({"id": f"P-{n:02d}", **p})
        return out


def stub_text(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def build_proposals(texts, sources_path, sources_text, sources, source_results, staleness, catalogue,
                    coverage, fixtures_dir, known, known_path, today) -> list:
    props = Proposals(texts)
    day = today.isoformat()
    stub_todo = texts["en"]["proposals"]["stub_todo"]
    fixtures_ok = fixtures_dir is not None and coverage["fixtures"]["available"]

    # catalog-sources.json: versions found online, then last_verified
    for i, res in enumerate(source_results or []):
        if res["status"] != "changed" or res["direction"] not in ("newer", "different"):
            continue
        if res["observed_version"] is None or sources["catalogs"][i].get("key") != res["catalog"]:
            continue
        changes = {("catalogs", i, "version"): res["observed_version"]}
        if res["observed_date"] and "release_date" in sources["catalogs"][i]:
            changes[("catalogs", i, "release_date")] = res["observed_date"]
        new = edit_json_text(sources_text, changes)
        if new:
            date_note = loc(texts, "proposals", "date_set" if res["observed_date"] else "date_unknown")
            props.add_edit("catalog_version", {"catalog": res["catalog"], "observed": res["observed_version"],
                                               "recorded": res["recorded_version"], "url": res["url"],
                                               "date_note": date_note},
                           sources_path, sources_text, new, res["catalog"], source_url=res["url"])
    if source_results is not None and (staleness["catalog"]["status"] != "ok"
                                       or any(r["status"] == "changed" for r in source_results)):
        new = edit_json_text(sources_text, {("last_verified",): day})
        if new:
            props.add_edit("catalog_last_verified", {"date": day}, sources_path, sources_text, new, "")

    # checks not reviewed within the window: one proposal per check file
    by_file = {}
    for item in staleness["checks"]:
        if item["status"] in ("stale", "invalid"):
            by_file.setdefault(catalogue[item["check_id"]]["path"], []).append(item["check_id"])
    for path, ids in sorted(by_file.items()):
        text = path.read_text(encoding="utf-8")
        positions = {c["id"]: n for n, c in enumerate(json.loads(text)["checks"])}
        new = edit_json_text(text, {("checks", positions[cid], "last_reviewed"): day for cid in ids})
        if new:
            props.add_edit("check_last_reviewed", {"count": len(ids), "ids": ids, "date": day,
                                                   "file": display_path(path)}, path, text, new, path.name)

    # fixture stubs for uncovered checks, one proposal per category
    if fixtures_ok:
        by_cat = {}
        for cid in coverage["fixtures"]["uncovered"]:
            by_cat.setdefault(catalogue[cid]["check"]["category"], []).append(cid)
        for cat, ids in by_cat.items():
            diffs, stubbed = [], []
            for cid in ids:
                name = f"{cid.lower()}-malicious"
                target = fixtures_dir / cat / f"{name}.expected.json"
                if target.exists():
                    continue
                body = stub_text({"todo": fmt(stub_todo, {"fixture": name}), "fixture": name,
                                  "expected": {cid: "FAIL"}})
                diffs.append(unified_diff("", body, display_path(target), new_file=True))
                stubbed.append(cid)
            props.add("fixture_stub", {"count": len(stubbed), "category": cat, "ids": stubbed},
                      display_path(fixtures_dir / cat) + "/", "".join(diffs), cat, new_file=True)

    # known issues: mark fixed when a fixture names them, else propose a reproducing fixture
    for issue in known.get("issues", []):
        if issue["problems"] or issue["check_status"] != "active":
            continue
        params = {"id": issue["id"], "check": issue["check"], "version": al.VERSION,
                  "proposal": issue["proposal"], "kind": issue["kind"], "fixtures": issue["covered_by"]}
        if issue["status"] == "open" and issue["covered_by"] and issue["status_line"]:
            text = known_path.read_text(encoding="utf-8")
            lines = text.splitlines(keepends=True)
            n = issue["status_line"] - 1
            lines[n] = re.sub(r"(Status[ \t]*:[ \t]*)open\b", rf"\g<1>fixed in {al.VERSION}", lines[n],
                              count=1, flags=re.IGNORECASE)
            props.add_edit("known_issue_fixed", params, known_path, text, "".join(lines), issue["id"])
        elif not issue["covered_by"] and fixtures_ok:
            name = issue["id"].lower()
            target = fixtures_dir / "known-issues" / f"{name}.expected.json"
            if target.exists():
                continue
            expected = "PASS" if issue["kind"] == "false-positive" else "FAIL"
            body = stub_text({"todo": fmt(stub_todo, {"fixture": name}), "fixture": name,
                              "known_issues": [issue["id"]], "expected": {issue["check"]: expected}})
            props.add_edit("known_issue_fixture", params, target, "", body, issue["id"], new_file=True)
    return props.finish()


# --- the review ----------------------------------------------------------------------------------

def load_catalogue(checks_dir: Path) -> dict:
    """Every check, active or deprecated, by ID (file order), with its file and category titles."""
    if not checks_dir.is_dir():
        raise al.AuditError(f"checks folder not found: {checks_dir}")
    if not any(checks_dir.glob("*.json")):
        return {}
    out = {}
    for path, data in al.load_check_files(checks_dir):
        for check in data["checks"]:
            if check["id"] in out:
                raise al.AuditError(f"duplicate check id {check['id']} in {path.name}")
            out[check["id"]] = {"check": check, "path": path.resolve(), "category_title_en": data["category_title_en"],
                                "category_title_pt": data["category_title_pt"]}
    return out


def review(args) -> dict:
    stamp, today = parse_now(args.now)
    texts = {lang: load_texts(lang) for lang in LANGS}
    policy, _, _ = al.load_policy()
    sources_path = Path(args.sources).resolve() if args.sources else SKILL_ROOT / "catalog-sources.json"
    sources_text = sources_path.read_text(encoding="utf-8")
    sources = al.load_json(sources_path)
    if not isinstance(sources, dict) or not isinstance(sources.get("catalogs", []), list):
        raise al.AuditError(f"{sources_path}: not a catalog-sources file")
    checks_dir = Path(args.checks_dir).resolve() if args.checks_dir else SKILL_ROOT / "checks"
    catalogue = load_catalogue(checks_dir)
    index = al.load_json(SKILL_ROOT / "catalog-index.json")
    categories = al.load_schema("check.schema.json")["$defs"]["category"]["enum"]
    fixtures_dir = Path(args.fixtures_dir).resolve() if args.fixtures_dir else DEFAULT_FIXTURES
    known_path = Path(args.known_issues).resolve() if args.known_issues else SKILL_ROOT / "feedback" / "known-issues.md"

    notes = Notes(texts)
    if not catalogue:
        notes.warn("coverage", "no_checks", dir=display_path(checks_dir))
    staleness = review_staleness(sources, catalogue, policy, today, notes)
    fetcher = Fetcher(policy, args.responses, args.record) if args.online else None
    source_results = review_sources(sources, fetcher, notes) if fetcher else None
    fixtures = scan_fixtures(fixtures_dir)
    coverage = review_coverage(catalogue, categories, index, fixtures, args.min_per_category, notes)
    known = review_known_issues(known_path, catalogue, fixtures, notes)
    proposals = build_proposals(texts, sources_path, sources_text, sources, source_results, staleness,
                                catalogue, coverage, fixtures_dir, known, known_path, today)
    order = ("staleness", "sources", "coverage", "known_issues")
    warnings = sorted(notes.items, key=lambda w: order.index(w["section"]))  # stable within a section
    for issue in known["issues"]:
        issue.pop("status_line", None)
    return {
        "schema": SCHEMA,
        "auditor": {"name": "skill-security-auditor", "version": al.VERSION},
        "generated_at": stamp,
        "today": today.isoformat(),
        "mode": fetcher.mode if fetcher else "offline",
        "paths_relative_to": "repository" if REPO_ROOT else "skill_parent",
        "inputs": {"checks_dir": display_path(checks_dir), "sources": display_path(sources_path),
                   "fixtures_dir": fixtures["dir"], "known_issues": display_path(known_path)},
        "nothing_to_update": not warnings and not proposals,
        "counts": {"warnings": len(warnings), "proposals": len(proposals)},
        "warnings": warnings,
        "staleness": staleness,
        "sources": {"checked": source_results is not None, "results": source_results or []},
        "coverage": coverage,
        "known_issues": known,
        "proposals": proposals,
    }


# --- rendering: one document model, two formats --------------------------------------------------

def T(s):
    return ("text", str(s))


def C(s):
    return ("code", str(s))


def LNK(url, label=None):
    return ("link", str(url), str(label or url))


def BADGE(level, s):
    return ("badge", level, str(s))


def build_document(rv: dict, tx: dict, lang: str) -> list:
    suffix = "en" if lang == "en" else "pt"
    st, rs = tx["status"], tx["reason"]
    blocks = [("h1", tx["title"])]
    blocks.append(("p", [T(tx["meta"]["generated_at"] + ": "), C(rv["generated_at"]), T(" · " + tx["meta"]["auditor_version"] + ": "),
                         C(rv["auditor"]["version"]), T(" · " + tx["meta"]["mode"] + ": " + tx["meta"]["modes"][rv["mode"]])]))
    if rv["nothing_to_update"]:
        blocks.append(("p", [BADGE("ok", tx["summary"]["nothing"])]))
    else:
        blocks.append(("p", [BADGE("warn", fmt(tx["summary"]["counts"], rv["counts"]))]))
    blocks.append(("p", [T(tx["summary"]["never_applied"])]))
    blocks.append(("p", [T(tx["meta"]["paths"][rv["paths_relative_to"]])]))

    # warnings
    blocks.append(("h2", "warnings", tx["sections"]["warnings"]))
    if rv["warnings"]:
        blocks.append(("ul", [[BADGE("warn", tx["section_labels"][w["section"]]), T(" " + w[f"message_{suffix}"])]
                              for w in rv["warnings"]]))
    else:
        blocks.append(("p", [T(tx["summary"]["no_warnings"])]))

    # 1. catalogue age
    s = rv["staleness"]
    blocks.append(("h2", "staleness", tx["sections"]["staleness"]))
    blocks.append(("p", [T(fmt(tx["staleness"]["intro"], {"window": s["window_days"], "policy_days": s["policy_days"],
                                                           "sources_days": s["sources_days"], "today": s["today"]}))]))
    cat = s["catalog"]
    blocks.append(("table", [tx["staleness"]["col_item"], tx["staleness"]["col_date"], tx["staleness"]["col_age"],
                             tx["staleness"]["col_status"]],
                   [[[C(tx["staleness"]["row_catalog"])], [C(cat["last_verified"])],
                     [T("—" if cat["age_days"] is None else cat["age_days"])], [status_badge(cat["status"], st)]]]))
    blocks.append(("h3", tx["staleness"]["checks_title"]))
    if s["checks"]:
        blocks.append(("table", [tx["staleness"]["col_check"], tx["staleness"]["col_last_reviewed"],
                                 tx["staleness"]["col_age"], tx["staleness"]["col_status"], tx["staleness"]["col_file"]],
                       [[[C(c["check_id"])], [C(c["last_reviewed"])], [T("—" if c["age_days"] is None else c["age_days"])],
                         [status_badge(c["status"], st)], [C(c["file"])]] for c in s["checks"]]))
    else:
        blocks.append(("p", [T(tx["staleness"]["checks_none"])]))

    # 2. source versions
    blocks.append(("h2", "sources", tx["sections"]["sources"]))
    if not rv["sources"]["checked"]:
        blocks.append(("p", [T(tx["sources"]["offline"])]))
    else:
        blocks.append(("p", [T(tx["sources"]["intro"])]))
        rows, hints = [], []
        for r in rv["sources"]["results"]:
            observed = [T("—")]
            if r["observed_version"]:
                observed = [C(r["observed_version"])]
                if r["observed_date"]:
                    observed += [T(" (" + r["observed_date"] + ")")]
                observed += [T(" "), BADGE("untrusted", tx["untrusted"])]
            if r["status"] == "same":
                result = [BADGE("ok", st["same"])]
            elif r["status"] == "changed":
                result = [BADGE("warn", st["changed"]), T(" (" + st[r["direction"]] + ")")]
            else:
                result = [BADGE("warn", st["could_not_check"]), T(" (" + rs[r["reason"]] + ")")]
            rows.append([[C(r["catalog"])], [C(r["recorded_version"])], observed, result,
                         [LNK(r["url"])] if r["url"] else [T("—")]])
            if r["status"] != "same":
                hints.append([C(r["catalog"]), T(": " + (r["hint"] or "—"))])
        blocks.append(("table", [tx["sources"]["col_catalog"], tx["sources"]["col_recorded"], tx["sources"]["col_observed"],
                                 tx["sources"]["col_status"], tx["sources"]["col_source"]], rows))
        if hints:
            blocks.append(("h3", tx["sources"]["hints_title"]))
            blocks.append(("ul", hints))

    # 3. coverage
    cv = rv["coverage"]
    blocks.append(("h2", "coverage", tx["sections"]["coverage"]))
    blocks.append(("p", [T(fmt(tx["coverage"]["intro"], {"active": cv["active_checks"], "deprecated": cv["deprecated_checks"],
                                                          "min": cv["min_per_category"]}))]))
    blocks.append(("h3", tx["coverage"]["categories_title"]))
    blocks.append(("table", [tx["coverage"]["col_category"], tx["coverage"]["col_active"], tx["coverage"]["col_checks"],
                             tx["coverage"]["col_status"]],
                   [[[C(c["category"]), T(" " + c[f"title_{suffix}"] if c[f"title_{suffix}"] != c["category"] else "")],
                     [T(c["active"])], ids_cell(c["checks"]), [status_badge(c["status"], st)]] for c in cv["categories"]]))
    fx = cv["fixtures"]
    blocks.append(("h3", tx["coverage"]["fixtures_title"]))
    if not fx["available"]:
        blocks.append(("p", [T(fmt(tx["coverage"]["fixtures_missing"], {"dir": fx["dir"] or "—"}))]))
    else:
        blocks.append(("p", [T(fmt(tx["coverage"]["fixtures_found"], {"count": fx["expected_files"], "dir": fx["dir"]}))]))
        if fx["uncovered"]:
            blocks.append(("p", [T(tx["coverage"]["uncovered"] + " ")] + ids_cell(fx["uncovered"])))
        else:
            blocks.append(("p", [T(tx["coverage"]["all_covered"])]))
        if fx["stubs"] or fx["unreadable"]:
            blocks.append(("ul", [[T(tx["coverage"]["stub"] + " "), C(f)] for f in fx["stubs"]]
                           + [[T(tx["coverage"]["unreadable"] + " "), C(f)] for f in fx["unreadable"]]))
    blocks.append(("h3", tx["coverage"]["semantic_title"]))
    if cv["semantic_without_instructions"]:
        blocks.append(("p", [T(tx["coverage"]["semantic_missing"] + " ")] + ids_cell(cv["semantic_without_instructions"])))
    else:
        blocks.append(("p", [T(tx["coverage"]["semantic_ok"])]))
    blocks.append(("h3", tx["coverage"]["refs_title"]))
    if cv["references_to_reverify"]:
        blocks.append(("p", [T(tx["coverage"]["refs_intro"])]))
        blocks.append(("table", [tx["coverage"]["col_reference"], tx["coverage"]["col_verification"], tx["coverage"]["col_name"],
                                 tx["coverage"]["col_cited_by"]],
                       [[[C(f"{r['catalog']}:{r['id']}")], [T(tx["verification"][r["verification"]])],
                         [LNK(r["url"], r["name"]) if r["url"].startswith("https://") else T(r["name"])], ids_cell(r["checks"])]
                        for r in cv["references_to_reverify"]]))
    else:
        blocks.append(("p", [T(tx["coverage"]["refs_none"])]))
    if cv["reference_problems"]:
        blocks.append(("ul", [[C(p["check_id"]), T(": "), C(f"{p['catalog']}:{p['id']}"), T(" " + tx["coverage"][p["problem"]])]
                              for p in cv["reference_problems"]]))

    # 4. known issues
    ki = rv["known_issues"]
    blocks.append(("h2", "known-issues", tx["sections"]["known_issues"]))
    if not ki["found"]:
        blocks.append(("p", [T(fmt(tx["known_issues"]["missing"], {"file": ki["file"]}))]))
    else:
        blocks.append(("p", [T(fmt(tx["known_issues"]["intro"], {"count": len(ki["issues"]), "skipped": ki["examples_skipped"]})),
                             T(" "), C(ki["file"])]))
        if ki["issues"]:
            rows = []
            for i in ki["issues"]:
                status = st["open"] if i["status"] == "open" else fmt(st["fixed_in"], {"version": i["fixed_in"]}) \
                    if i["status"] == "fixed" else st["invalid"]
                covered = [C(f) for f in i["covered_by"]] or [T(tx["known_issues"]["no_fixture"])]
                rows.append([[C(i["id"])], [T(i["title"])], [C(i["check"] or "—"), T(" (" + st[i["check_status"]] + ")")],
                             [T(tx["kinds"].get(i["kind"], i["kind"] or "—"))], [T(status)], join_parts(covered)])
            blocks.append(("table", [tx["known_issues"]["col_id"], tx["known_issues"]["col_title"], tx["known_issues"]["col_check"],
                                     tx["known_issues"]["col_kind"], tx["known_issues"]["col_status"],
                                     tx["known_issues"]["col_fixture"]], rows))
        else:
            blocks.append(("p", [T(tx["known_issues"]["none"])]))

    # 5. proposals
    blocks.append(("h2", "proposals", tx["sections"]["proposals"]))
    if not rv["proposals"]:
        blocks.append(("p", [T(tx["proposals"]["none"])]))
    else:
        blocks.append(("p", [T(tx["proposals"]["intro"])]))
        for p in rv["proposals"]:
            blocks.append(("h3", f"{p['id']} · {p[f'title_{suffix}']}"))
            source = [LNK(p["source_url"]), T(" "), BADGE("untrusted", tx["untrusted"])] if p["source_url"] \
                else [T(tx["proposals"]["source_local"])]
            blocks.append(("ul", [[T(tx["proposals"]["file"] + ": "), C(p["file"])],
                                  [T(tx["proposals"]["source"] + ": ")] + source,
                                  [T(tx["proposals"]["approval"])],
                                  [T(p[f"note_{suffix}"])],
                                  [T(p[f"revalidate_{suffix}"])]]))
            blocks.append(("diff", p["diff"]))
    return blocks


def status_badge(status: str, st: dict):
    level = "ok" if status in ("ok", "same") else "warn"
    return BADGE(level, st[status])


def ids_cell(ids) -> list:
    return join_parts([C(i) for i in ids]) if ids else [T("—")]


def join_parts(parts) -> list:
    out = []
    for n, part in enumerate(parts):
        if n:
            out.append(T(", "))
        out.append(part)
    return out


# Markdown

def md_text(s: str) -> str:
    """Plain text for Markdown: no raw HTML, no markup; underscores inside words stay as they are
    because CommonMark never reads them as emphasis."""
    s = re.sub(r"\s+", " ", str(s)).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    s = re.sub(r"([\\`*\[\]~|])", r"\\\1", s)
    s = re.sub(r"^#", r"\\#", s)
    return re.sub(r"(?<![A-Za-z0-9])_|_(?![A-Za-z0-9])", r"\\_", s)


def md_code(s: str, table: bool = False) -> str:
    s = " ".join(str(s).split())
    if table:
        s = s.replace("|", "\\|")
    run = max((len(m) for m in re.findall(r"`+", s)), default=0)
    fence = "`" * (run + 1)
    pad = " " if run else ""
    return f"{fence}{pad}{s}{pad}{fence}"


def md_inline(parts, table: bool = False) -> str:
    out = []
    for part in parts:
        if part[0] == "text":
            out.append(md_text(part[1]))
        elif part[0] == "code":
            out.append(md_code(part[1], table))
        elif part[0] == "link":
            url, label = part[1], part[2]
            safe = re.fullmatch(r"https://[^\s()<>\[\]|`]+", url)
            out.append(f"[{md_text(label)}]({url})" if safe else md_code(url, table))
        elif part[0] == "badge":
            out.append(f"**{md_text(part[2])}**")
    return "".join(out).strip()


def render_markdown(blocks: list) -> str:
    out = []
    for b in blocks:
        kind = b[0]
        if kind == "h1":
            out.append(f"# {md_text(b[1])}")
        elif kind == "h2":
            out.append(f"## {md_text(b[2])}")
        elif kind == "h3":
            out.append(f"### {md_text(b[1])}")
        elif kind == "p":
            out.append(md_inline(b[1]))
        elif kind == "ul":
            out.append("\n".join(f"- {md_inline(item)}" for item in b[1]))
        elif kind == "table":
            head = "| " + " | ".join(md_text(h) for h in b[1]) + " |"
            sep = "|" + "|".join("---" for _ in b[1]) + "|"
            rows = ["| " + " | ".join(md_inline(cell, True) for cell in row) + " |" for row in b[2]]
            out.append("\n".join([head, sep] + rows))
        elif kind == "diff":
            text = b[1].rstrip("\n")
            run = max((len(m) for m in re.findall(r"`{3,}", text)), default=0)
            fence = "`" * max(3, run + 1)
            out.append(f"{fence}diff\n{text}\n{fence}")
    return "\n\n".join(out) + "\n"


# HTML

CSS = """
:root{color-scheme:light dark;--bg:#ffffff;--fg:#1f2328;--muted:#59636e;--line:#d1d9e0;--card:#f6f8fa;
--ok:#1a7f37;--ok-bg:#dafbe1;--warn:#7d4e00;--warn-bg:#fff8c5;--un:#6639ba;--un-bg:#fbefff;
--add:#1a7f37;--del:#cf222e;--hunk:#0550ae;--link:#0969da}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--muted:#9198a1;--line:#3d444d;--card:#151b23;
--ok:#3fb950;--ok-bg:#12261e;--warn:#d29922;--warn-bg:#2b2111;--un:#bc8cff;--un-bg:#271b3d;
--add:#3fb950;--del:#f85149;--hunk:#79c0ff;--link:#4493f8}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}
main{max-width:1120px;margin:0 auto;padding:28px 24px 64px}
h1{font-size:26px;margin:0 0 12px}h2{font-size:20px;margin:36px 0 10px;padding-bottom:6px;border-bottom:1px solid var(--line)}
h3{font-size:16px;margin:24px 0 8px}p,ul{margin:8px 0}li{margin:3px 0}a{color:var(--link)}
table{border-collapse:collapse;width:100%;margin:10px 0;font-size:14px}
th,td{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
th{background:var(--card)}
code,pre{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:13px}
code{background:var(--card);border-radius:4px;padding:0 4px;overflow-wrap:anywhere}
pre{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:12px;overflow:auto}
pre code{background:none;padding:0}
.badge{display:inline-block;border-radius:10px;padding:0 8px;font-size:12px;font-weight:600;white-space:nowrap}
.b-ok{background:var(--ok-bg);color:var(--ok)}.b-warn{background:var(--warn-bg);color:var(--warn)}
.b-untrusted{background:var(--un-bg);color:var(--un)}
.d-add{color:var(--add)}.d-del{color:var(--del)}.d-hunk{color:var(--hunk)}.d-meta{color:var(--muted)}
"""

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src 'none'; base-uri 'none'; form-action 'none'"


def html_inline(parts) -> str:
    out = []
    for part in parts:
        if part[0] == "text":
            out.append(html.escape(part[1]))
        elif part[0] == "code":
            out.append(f"<code>{html.escape(part[1])}</code>")
        elif part[0] == "link":
            url, label = part[1], part[2]
            if re.fullmatch(r"https://[^\s\"'<>`]+", url):
                out.append(f'<a href="{html.escape(url)}" rel="noopener noreferrer">{html.escape(label)}</a>')
            else:
                out.append(f"<code>{html.escape(url)}</code>")
        elif part[0] == "badge":
            out.append(f'<span class="badge b-{html.escape(part[1])}">{html.escape(part[2])}</span>')
    return "".join(out)


def html_diff(text: str) -> str:
    lines = []
    for line in text.rstrip("\n").split("\n"):
        cls = ("d-meta" if line.startswith(("--- ", "+++ ", "\\ ")) else "d-hunk" if line.startswith("@@")
               else "d-add" if line.startswith("+") else "d-del" if line.startswith("-") else "")
        lines.append(f'<span class="{cls}">{html.escape(line)}</span>' if cls else html.escape(line))
    return '<pre class="diff"><code>' + "\n".join(lines) + "</code></pre>"


def render_html(blocks: list, tx: dict) -> str:
    body, title, open_section = [], "", False
    for b in blocks:
        kind = b[0]
        if kind == "h1":
            title = b[1]
            body.append(f"<header><h1>{html.escape(b[1])}</h1>")
        elif kind == "h2":
            if open_section:
                body.append("</section>")
            elif body and body[0].startswith("<header>"):
                body.append("</header>")
            body.append(f'<section id="{html.escape(b[1])}"><h2>{html.escape(b[2])}</h2>')
            open_section = True
        elif kind == "h3":
            body.append(f"<h3>{html.escape(b[1])}</h3>")
        elif kind == "p":
            body.append(f"<p>{html_inline(b[1])}</p>")
        elif kind == "ul":
            body.append("<ul>" + "".join(f"<li>{html_inline(i)}</li>" for i in b[1]) + "</ul>")
        elif kind == "table":
            head = "".join(f"<th>{html.escape(h)}</th>" for h in b[1])
            rows = "".join("<tr>" + "".join(f"<td>{html_inline(c)}</td>" for c in row) + "</tr>" for row in b[2])
            body.append(f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>")
        elif kind == "diff":
            body.append(html_diff(b[1]))
    if open_section:
        body.append("</section>")
    return ("<!DOCTYPE html>\n"
            f'<html lang="{html.escape(tx["html_lang"])}">\n<head>\n<meta charset="utf-8">\n'
            f'<meta http-equiv="Content-Security-Policy" content="{CSP}">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<meta name="color-scheme" content="light dark">\n'
            '<meta name="referrer" content="no-referrer">\n'
            f"<title>{html.escape(title)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n<main>\n"
            + "\n".join(body) + "\n</main>\n</body>\n</html>\n")


def write_outputs(rv: dict, out: Path) -> list:
    out.mkdir(parents=True, exist_ok=True)
    al.write_json(out / "self-review.json", rv)
    paths = [out / "self-review.json"]
    for lang in LANGS:
        tx = load_texts(lang)
        blocks = build_document(rv, tx, lang)
        for ext, text in (("md", render_markdown(blocks)), ("html", render_html(blocks, tx))):
            path = out / f"self-review-report.{lang}.{ext}"
            path.write_text(text, encoding="utf-8")
            paths.append(path)
    return paths


# --- command line --------------------------------------------------------------------------------

def parse_args(argv):
    ap = argparse.ArgumentParser(
        description="Self-review of skill-security-auditor: catalogue age, source versions, coverage, "
                    "known issues and proposed changes. Proposes only; never modifies the skill.")
    ap.add_argument("--out", required=True, help="folder for self-review.json and the reports")
    ap.add_argument("--online", action="store_true", help="check each catalog's current version at its source")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--responses", help="replay responses recorded with --record (no network)")
    group.add_argument("--record", help="save every response to this folder")
    ap.add_argument("--checks-dir", help="check files to review (default: the skill's checks/)")
    ap.add_argument("--fixtures-dir", help="folder searched for *.expected.json "
                                           "(default: the repository's tests/fixtures/skill-security-auditor/)")
    ap.add_argument("--min-per-category", type=int, default=DEFAULT_MIN_PER_CATEGORY,
                    help="warn when a category has fewer active checks (default 2)")
    ap.add_argument("--sources", help="catalog-sources file to review (default: the skill's catalog-sources.json)")
    ap.add_argument("--known-issues", help="known issues file (default: the skill's feedback/known-issues.md)")
    ap.add_argument("--now", help="ISO 8601 date or time to use as 'now' (reproducible output)")
    args = ap.parse_args(argv)
    if (args.responses or args.record) and not args.online:
        ap.error("--responses and --record need --online")
    if args.min_per_category < 1:
        ap.error("--min-per-category must be at least 1")
    for name in ("out", "record"):
        value = getattr(args, name)
        if value and is_inside(Path(value), SKILL_ROOT):
            ap.error(f"--{name} must be outside the skill folder: the auditor never writes to itself")
    return args


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        rv = review(args)
        paths = write_outputs(rv, Path(args.out).resolve())
    except (al.AuditError, OSError, ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps({"out": str(Path(args.out).resolve()), "files": [str(p) for p in paths], "mode": rv["mode"],
                      "nothing_to_update": rv["nothing_to_update"], **rv["counts"]}, indent=2))
    return 0 if rv["nothing_to_update"] else 1


if __name__ == "__main__":
    sys.exit(main())
