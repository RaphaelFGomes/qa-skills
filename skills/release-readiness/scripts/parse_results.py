#!/usr/bin/env python3
"""Parse automated test results into one normalized file (schema test-results/1).

Reads the machine-readable output of most test runners and writes one JSON file with every test,
its outcome, its attempts and its error. Shared by the test-failure-triage and release-readiness
skills, which ship identical copies of this file. Python 3.9+ standard library only.

Formats, detected from the content, not from the file name:
  junit-xml        JUnit XML: Cypress, Playwright, pytest, Jest (jest-junit), Vitest, Maven Surefire
                   and Failsafe (with their rerun and flaky elements), Gradle, gotestsum and more
  playwright-json  Playwright's JSON reporter
  jest-json        Jest --json, and Vitest's json reporter (same shape)
  go-test-json     go test -json
  trx              .NET TRX (dotnet test --logger trx)

usage:
  parse_results.py PATH [PATH ...] --out FILE [--label TEXT] [--source ci|local|rerun]
                   [--commit SHA] [--branch NAME] [--url URL] [--started-at ISO]
                   [--root DIR] [--append]
  parse_results.py --manifest MANIFEST.json --out FILE [--root DIR]

  PATH        a result file, a folder (searched recursively) or a glob pattern
  --append    add this run to an existing FILE instead of replacing it (re-runs, more CI runs)
  --manifest  several runs at once: {"runs": [{"label", "source", "commit", "branch",
              "started_at", "url", "paths": [...]}]}
  --root      the repository root, used to turn absolute and CI paths into repo-relative ones
              (default: the current directory)

Exit codes: 0 = ok (warnings may be present), 1 = no test results found, 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors go to stderr.
"""

import argparse
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

SCHEMA = "test-results/1"
SOURCES = ("ci", "local", "rerun")
OUTCOMES = ("passed", "failed", "flaky", "skipped")
FAILED = {"failed", "timedout", "interrupted", "error"}
WALK_SUFFIXES = {".xml", ".json", ".trx", ".jsonl", ".ndjson"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
MAX_BYTES = 200 * 1024 * 1024
MSG_LINES, MSG_CHARS = 12, 1500
STACK_LINES, STACK_CHARS = 25, 2500
SOURCE_EXT_RE = re.compile(r"\.(?:[cm]?[jt]sx?|py|rb|go|java|kt|cs|php|feature)$")
ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
ERROR_TYPE_RE = re.compile(r"^\s*(Error|[A-Za-z_][\w.$]*(?:Error|Exception|Failure|Failed))(?:\s*\[[^\]]*\])?\s*:")
JS_FRAME_RE = re.compile(r"^\s+at\s")
ATTACHMENT_RE = re.compile(r"\[\[ATTACHMENT\|([^\]]+)\]\]")
GO_NOISE_RE = re.compile(r"^(=== (RUN|PAUSE|CONT|NAME)\b|\s*--- (FAIL|PASS|SKIP):|(PASS|FAIL|ok)\b)")
GO_LOCATION_RE = re.compile(r"([\w.-]+_test\.go):(\d+)")
DOTNET_LOCATION_RE = re.compile(r" in (.+?):line (\d+)")

# Common secret shapes. Test output and traces can hold tokens, cookies and passwords; they never
# reach the normalized file. Order matters: whole blocks first, then key/value forms.
REDACTIONS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
     "<redacted private key>"),
    (re.compile(r"(?i)\b(authorization\s*[:=]\s*)(?:(?:bearer|basic|token)\s+)?[^\s'\",;]+"), r"\1<redacted>"),
    (re.compile(r"(?i)\bbearer\s+[a-z0-9\-._~+/]+=*"), "Bearer <redacted>"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), "<redacted jwt>"),
    (re.compile(r"(?i)\b((?:set-)?cookie\s*:\s*)[^\r\n]+"), r"\1<redacted>"),
    (re.compile(r"(?i)\b((?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|client[_-]?secret"
                r"|private[_-]?key)[\"']?\s*[:=]\s*[\"']?)[^\s\"',;&]+"), r"\1<redacted>"),
    (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})"), "<redacted>"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "<redacted>"),
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"), "<redacted>"),
]

PLAYWRIGHT_TEST_STATUS = {"expected": "passed", "unexpected": "failed", "flaky": "flaky", "skipped": "skipped"}
PLAYWRIGHT_RESULT_STATUS = {
    "passed": "passed", "failed": "failed", "timedOut": "timedout", "skipped": "skipped",
    "interrupted": "interrupted",
}
JEST_STATUS = {
    "passed": "passed", "failed": "failed", "skipped": "skipped", "pending": "skipped",
    "todo": "skipped", "disabled": "skipped", "focused": "passed",
}
TRX_STATUS = {
    "passed": "passed", "passedbutrunaborted": "passed", "completed": "passed", "warning": "passed",
    "failed": "failed", "error": "error", "timeout": "timedout", "aborted": "interrupted",
    "disconnected": "error", "notexecuted": "skipped", "inconclusive": "skipped",
    "notrunnable": "skipped", "pending": "skipped", "inprogress": "skipped",
}


class UsageError(Exception):
    pass


# ---------- text helpers ----------

def redact(text):
    for rx, repl in REDACTIONS:
        text = rx.sub(repl, text)
    return text


def clean(text, max_lines=MSG_LINES, max_chars=MSG_CHARS):
    """ANSI codes stripped, secrets redacted, trimmed to a readable excerpt; None when empty."""
    if text is None:
        return None
    if not isinstance(text, str):
        text = str(text)
    text = ANSI_RE.sub("", text).replace("\r\n", "\n").replace("\r", "\n")
    text = redact(text)
    lines = [line.rstrip() for line in text.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return None
    cut = len(lines) > max_lines
    out = "\n".join(lines[:max_lines])
    if len(out) > max_chars:
        out = out[:max_chars].rstrip()
        cut = True
    return out + "\n…" if cut else out


def clean_stack(text):
    return clean(text, STACK_LINES, STACK_CHARS)


def first_line(text):
    if not text:
        return None
    for line in ANSI_RE.sub("", str(text)).splitlines():
        if line.strip():
            return line.strip()
    return None


def error_type(message):
    m = ERROR_TYPE_RE.match(ANSI_RE.sub("", message or ""))
    return m.group(1) if m else None


def split_js_error(text):
    """Split a JavaScript error text into (message, stack) at the first 'at …' frame."""
    if not text:
        return None, None
    lines = ANSI_RE.sub("", str(text)).splitlines()
    for i, line in enumerate(lines):
        if JS_FRAME_RE.match(line):
            return "\n".join(lines[:i]), "\n".join(lines[i:])
    return "\n".join(lines), None


def seconds_to_ms(value):
    try:
        return round(float(value) * 1000)
    except (TypeError, ValueError):
        return None


def num_or_none(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return round(value)


def hms_to_ms(value):
    """TRX durations look like 00:00:01.2340000."""
    if not value:
        return None
    m = re.match(r"^(\d+):(\d+):(\d+(?:\.\d+)?)$", value.strip())
    if not m:
        return None
    h, mi, s = m.groups()
    return round((int(h) * 3600 + int(mi) * 60 + float(s)) * 1000)


def epoch_ms_to_iso(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        return None
    return datetime.fromtimestamp(value / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(value):
    """Best-effort ISO 8601 parse (Python 3.9 rejects 'Z' and more than 6 fraction digits)."""
    if not isinstance(value, str) or not value.strip():
        return None
    s = value.strip().replace(" ", "T", 1)
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    s = re.sub(r"(\.\d{6})\d+", r"\1", s)
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def looks_like_path(text):
    return bool(text) and SOURCE_EXT_RE.search(text) is not None


def local(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


# ---------- paths ----------

class Context:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.warnings = []

    def localize(self, path):
        """Turn an absolute or CI path into a repo-relative POSIX path when the file exists here."""
        if not path:
            return None
        p = str(path).replace("\\", "/")
        is_abs = p.startswith("/") or re.match(r"^[A-Za-z]:/", p) is not None
        norm = os.path.normpath(p).replace("\\", "/")
        if not is_abs:
            return norm
        try:
            return Path(norm).resolve().relative_to(self.root).as_posix()
        except (ValueError, OSError):
            pass
        # A path from another machine (a CI runner): keep the longest suffix that exists here.
        parts = [x for x in norm.split("/") if x and not re.match(r"^[A-Za-z]:$", x)]
        for i in range(1, len(parts)):
            candidate = "/".join(parts[i:])
            if (self.root / candidate).exists():
                return candidate
        home = str(Path.home()).replace("\\", "/")
        if home not in ("", "/") and (norm == home or norm.startswith(home + "/")):
            return "~" + norm[len(home):]  # never reveal the local account name
        return norm

    def show(self, path):
        """How an input file is named in the output: repo-relative, or its last two parts."""
        try:
            return Path(path).resolve().relative_to(self.root).as_posix()
        except (ValueError, OSError):
            parts = Path(path).parts
            return ".../" + "/".join(parts[-2:]) if len(parts) > 2 else str(path)


def find_location(stack, file):
    """file:line of the failing frame in the test file, read from a stack trace."""
    if not stack:
        return None
    if file:
        base = re.escape(PurePosixPath(file).name)
        m = re.search(base + r"(?::|\", line |:line )(\d+)", stack)
        if m:
            return f"{file}:{m.group(1)}"
    return None


# ---------- outcomes ----------

def outcome_of(attempts):
    """passed | failed | flaky | skipped from the attempts of one test in one run.

    flaky = it both failed and passed in the same run: a retry, or a repeat (--repeat-each)."""
    statuses = [a["status"] for a in attempts if a["status"] != "skipped"]
    if not statuses:
        return "skipped"
    has_fail = any(s in FAILED for s in statuses)
    has_pass = any(s == "passed" for s in statuses)
    if has_fail and has_pass:
        return "flaky"
    return "failed" if has_fail else "passed"


def attempt(status, duration_ms=None, message=None, stack=None, etype=None, location=None, attachments=None):
    return {
        "status": status,
        "duration_ms": duration_ms,
        "message": message,
        "error_type": etype,
        "stack": stack,
        "location": location,
        "attachments": attachments or [],
    }


def test_record(tid, file, line, title, full_title, project, outcome, duration_ms, attempts):
    return {
        "id": tid,
        "file": file,
        "line": line,
        "title": title,
        "full_title": full_title,
        "project": project,
        "outcome": outcome,
        "duration_ms": duration_ms,
        "attempts": attempts,
    }


# ---------- JUnit XML ----------

def parse_junit(root_el, ctx):
    tests, started = [], []

    def walk(el, suite):
        for child in el:
            name = local(child.tag)
            if name == "testsuite":
                if child.get("timestamp"):
                    started.append(child.get("timestamp"))
                walk(child, child)
            elif name == "testsuites":
                walk(child, suite)
            elif name == "testcase":
                tests.append(junit_case(child, suite, ctx))

    if local(root_el.tag) == "testsuite":
        if root_el.get("timestamp"):
            started.append(root_el.get("timestamp"))
        walk(root_el, root_el)
    else:
        walk(root_el, None)
    return tests, [], (sorted(started)[0] if started else None)


PYTEST_LOCATION_RE = re.compile(r"^([\w./\\-]+\.py):(\d+): \w+", re.M)


def junit_location(text, file, classname):
    """file:line of the failure: the test file when known, else a Java or pytest frame."""
    found = find_location(text, file)
    if found or not text:
        return found
    if classname and not looks_like_path(classname):
        m = re.search(r"at " + re.escape(classname) + r"\.[\w$<>]+\(([\w$]+\.\w+):(\d+)\)", text)
        if m:
            return f"{m.group(1)}:{m.group(2)}"
    m = PYTEST_LOCATION_RE.search(text)
    if m:
        return f"{m.group(1).replace(chr(92), '/')}:{m.group(2)}"
    return None


def junit_attempt(el, status, file, classname=None):
    message = el.get("message")
    text = el.text if el.text and el.text.strip() else None
    if text is None:
        trace = next((c for c in el if local(c.tag) == "stackTrace"), None)
        text = trace.text if trace is not None else None
    if not message:
        message = first_line(text)
    etype = el.get("type") or error_type(message) or error_type(text)
    stack = clean_stack(text)
    return attempt(status, None, clean(message), stack, etype, junit_location(text, file, classname))


def junit_case(tc, suite, ctx):
    name = tc.get("name") or "(unnamed)"
    classname = tc.get("classname") or ""
    file = tc.get("file") or (suite.get("file") if suite is not None else None)
    if not file and looks_like_path(classname):
        file = classname
    file = ctx.localize(file) if file else None
    if classname and not looks_like_path(classname) and classname not in name:
        full = f"{classname} › {name}"
    else:
        full = name
    if file:
        tid = f"{file}::{full}"
    elif classname and not looks_like_path(classname):
        tid = f"{classname}::{name}"
    else:
        suite_name = suite.get("name") if suite is not None else None
        tid = f"{suite_name}::{name}" if suite_name else name

    children = [(local(c.tag), c) for c in tc]
    fails = [c for t, c in children if t in ("failure", "error", "rerunFailure", "rerunError")]
    flakies = [c for t, c in children if t in ("flakyFailure", "flakyError")]
    skipped = [c for t, c in children if t == "skipped"]
    attempts = []
    if fails:
        for c in fails:
            attempts.append(junit_attempt(c, "error" if local(c.tag) in ("error", "rerunError") else "failed",
                                          file, classname))
        outcome = "failed"
    elif flakies:
        for c in flakies:
            attempts.append(junit_attempt(c, "error" if local(c.tag) == "flakyError" else "failed", file, classname))
        attempts.append(attempt("passed"))
        outcome = "flaky"
    elif skipped:
        attempts.append(attempt("skipped", message=clean(skipped[0].get("message") or skipped[0].text)))
        outcome = "skipped"
    else:
        attempts.append(attempt("passed"))
        outcome = "passed"

    duration = seconds_to_ms(tc.get("time"))
    if len(attempts) == 1:
        attempts[0]["duration_ms"] = duration
    out = "".join((c.text or "") for t, c in children if t == "system-out")
    attachments = [{"name": PurePosixPath(p.strip()).name, "path": p.strip().replace("\\", "/")}
                   for p in ATTACHMENT_RE.findall(out)]
    attempts[-1]["attachments"] = attachments
    return test_record(tid, file, None, name, full, None, outcome, duration, attempts)


# ---------- Playwright JSON ----------

def parse_playwright(data, ctx):
    config = data.get("config") if isinstance(data.get("config"), dict) else {}
    root_dir = config.get("rootDir") if isinstance(config.get("rootDir"), str) else None
    tests, errors = [], []

    def resolve(file):
        if not file:
            return None
        if root_dir and not file.startswith("/") and not re.match(r"^[A-Za-z]:[\\/]", file):
            file = root_dir.rstrip("/\\") + "/" + file
        return ctx.localize(file)

    def walk(suite, titles, depth, inherited_file):
        file = suite.get("file") or inherited_file
        title = suite.get("title") or ""
        here = titles if depth == 0 else titles + ([title] if title else [])
        for spec in suite.get("specs") or []:
            for t in spec.get("tests") or []:
                tests.append(playwright_test(spec, t, here, resolve(spec.get("file") or file), ctx))
        for child in suite.get("suites") or []:
            walk(child, here, depth + 1, file)

    for suite in data.get("suites") or []:
        walk(suite, [], 0, None)
    for e in data.get("errors") or []:
        if not isinstance(e, dict):
            continue
        loc = e.get("location") if isinstance(e.get("location"), dict) else {}
        errors.append({"message": clean(e.get("message") or e.get("stack")) or "(no message)",
                       "file": resolve(loc.get("file"))})
    stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
    return tests, errors, stats.get("startTime")


def playwright_attempt(result, file, ctx):
    status = PLAYWRIGHT_RESULT_STATUS.get(result.get("status"), "failed")
    err = result.get("error")
    if not isinstance(err, dict):
        errs = result.get("errors") or []
        err = errs[0] if errs and isinstance(errs[0], dict) else {}
    message = err.get("message")
    _, stack = split_js_error(err.get("stack")) if err.get("stack") else (None, None)
    loc = err.get("location") if isinstance(err.get("location"), dict) else result.get("errorLocation")
    location = None
    if isinstance(loc, dict) and loc.get("file") and loc.get("line"):
        location = f"{ctx.localize(loc['file'])}:{loc['line']}"
    elif stack:
        location = find_location(stack, file)
    attachments = []
    for a in result.get("attachments") or []:
        if isinstance(a, dict) and a.get("path"):
            attachments.append({"name": a.get("name") or PurePosixPath(a["path"]).name,
                                "path": ctx.localize(a["path"])})
    return attempt(status, num_or_none(result.get("duration")), clean(message), clean_stack(stack),
                   error_type(message), location, attachments)


def playwright_test(spec, t, titles, file, ctx):
    title = spec.get("title") or "(unnamed)"
    full = " › ".join(titles + [title])
    project = t.get("projectName") or None
    tid = f"{file or '(no file)'}::{full}" + (f" [{project}]" if project else "")
    attempts = [playwright_attempt(r, file, ctx) for r in t.get("results") or [] if isinstance(r, dict)]
    outcome = PLAYWRIGHT_TEST_STATUS.get(t.get("status"))
    if outcome is None:
        outcome = outcome_of(attempts) if attempts else "skipped"
    if outcome == "passed" and attempts and all(a["status"] == "skipped" for a in attempts):
        outcome = "skipped"
    if outcome == "failed" and t.get("expectedStatus") == "failed" and attempts \
            and attempts[-1]["status"] == "passed" and not attempts[-1]["message"]:
        attempts[-1]["message"] = "Expected to fail (marked with test.fail()), but passed."
    if not attempts:
        attempts = [attempt("skipped" if outcome == "skipped" else "failed")]
    durations = [a["duration_ms"] for a in attempts if a["duration_ms"] is not None]
    return test_record(tid, file, spec.get("line") if isinstance(spec.get("line"), int) else None,
                       title, full, project, outcome, sum(durations) if durations else None, attempts)


# ---------- Jest / Vitest JSON ----------

def parse_jest(data, ctx):
    tests, warnings_seen = [], set()
    for fr in data.get("testResults") or []:
        if not isinstance(fr, dict):
            continue
        file = ctx.localize(fr.get("name")) if fr.get("name") else None
        assertions = [a for a in fr.get("assertionResults") or [] if isinstance(a, dict)]
        for a in assertions:
            raw = a.get("status")
            status = JEST_STATUS.get(raw)
            if status is None:
                warnings_seen.add(str(raw))
                status = "skipped"
            titles = [t for t in list(a.get("ancestorTitles") or []) if t]
            title = a.get("title") or a.get("fullName") or "(unnamed)"
            full = " › ".join(titles + [title])
            message = stack = None
            msgs = a.get("failureMessages") or []
            if status == "failed" and msgs:
                message, stack = split_js_error(msgs[0])
            loc = a.get("location") if isinstance(a.get("location"), dict) else {}
            line = loc.get("line") if isinstance(loc.get("line"), int) else None
            att = attempt(status, num_or_none(a.get("duration")), clean(message), clean_stack(stack),
                          error_type(message), find_location(stack, file))
            tests.append(test_record(f"{file or '(no file)'}::{full}", file, line, title, full, None,
                                     outcome_of([att]), att["duration_ms"], [att]))
        file_failed = fr.get("status") == "failed"
        if file_failed and not any(a.get("status") == "failed" for a in assertions):
            message, stack = split_js_error(fr.get("message") or "")
            title = "(test file failed to run)"
            att = attempt("error", None, clean(message) or "The test file failed to run.", clean_stack(stack),
                          error_type(message), find_location(stack, file))
            tests.append(test_record(f"{file or '(no file)'}::{title}", file, None, title, title, None,
                                     "failed", None, [att]))
    for raw in sorted(warnings_seen):
        ctx.warnings.append(f"unknown Jest/Vitest status '{raw}' counted as skipped")
    return tests, [], epoch_ms_to_iso(data.get("startTime"))


# ---------- go test -json ----------

def parse_go(text, ctx):
    tests, packages, builds, order = {}, {}, {}, []
    started = None
    for raw in text.splitlines():
        raw = raw.strip()
        if not raw.startswith("{"):
            continue
        try:
            ev = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(ev, dict) or "Action" not in ev:
            continue
        action = ev.get("Action")
        if started is None and ev.get("Time"):
            started = ev["Time"]
        if action in ("build-output", "build-fail"):
            b = builds.setdefault(ev.get("ImportPath") or "(unknown package)", {"output": [], "failed": False})
            if action == "build-output" and ev.get("Output"):
                b["output"].append(ev["Output"])
            if action == "build-fail":
                b["failed"] = True
            continue
        pkg = ev.get("Package") or ""
        name = ev.get("Test")
        if name:
            key = (pkg, name)
            if key not in tests:
                tests[key] = {"action": None, "elapsed": None, "output": []}
                order.append(key)
            rec = tests[key]
            if action == "output" and ev.get("Output") is not None:
                rec["output"].append(ev["Output"])
            elif action in ("pass", "fail", "skip"):
                rec["action"] = action
                rec["elapsed"] = ev.get("Elapsed")
        else:
            p = packages.setdefault(pkg, {"action": None, "output": [], "failed_build": None})
            if action == "output" and ev.get("Output") is not None:
                p["output"].append(ev["Output"])
            elif action in ("pass", "fail", "skip"):
                p["action"] = action
                if ev.get("FailedBuild"):
                    p["failed_build"] = ev["FailedBuild"]

    failed = {k for k, r in tests.items() if r["action"] in ("fail", None)}
    # A parent test fails when one of its subtests fails: report the subtests, not the parent too.
    rolled_up = {k for k in failed if any(o != k and o[0] == k[0] and o[1].startswith(k[1] + "/") for o in failed)}
    records, failed_pkgs = [], set()
    for key in order:
        if key in rolled_up:
            continue
        pkg, name = key
        rec = tests[key]
        status = {"pass": "passed", "fail": "failed", "skip": "skipped"}.get(rec["action"], "failed")
        lines = [ln.rstrip("\n") for ln in rec["output"] if not GO_NOISE_RE.match(ln.strip())]
        message = "\n".join(ln.strip() for ln in lines if ln.strip()) if status != "passed" else None
        if rec["action"] is None:
            message = "No result: the package stopped while this test was running (a panic or a timeout)." \
                + (("\n" + message) if message else "")
        loc = GO_LOCATION_RE.search("\n".join(rec["output"]))
        att = attempt(status, seconds_to_ms(rec["elapsed"]), clean(message) if status != "passed" else None,
                      None, None, f"{loc.group(1)}:{loc.group(2)}" if loc and status != "passed" else None)
        if status == "failed":
            failed_pkgs.add(pkg)
        records.append(test_record(f"{pkg}::{name}", None, None, name.rsplit("/", 1)[-1], name, None,
                                   outcome_of([att]), att["duration_ms"], [att]))

    errors = []
    for import_path, b in builds.items():
        if b["failed"]:
            errors.append({"message": clean(f"build failed: {import_path}\n" + "".join(b["output"])) or
                           f"build failed: {import_path}", "file": None})
    for pkg, p in packages.items():
        if p["action"] == "fail" and pkg not in failed_pkgs:
            if p["failed_build"] and builds.get(p["failed_build"], {}).get("failed"):
                continue  # already reported by the build-fail event
            text = f"package {pkg} failed" + (f" (build failed: {p['failed_build']})" if p["failed_build"] else "")
            body = "".join(ln for ln in p["output"] if not GO_NOISE_RE.match(ln.strip()))
            errors.append({"message": clean(text + ("\n" + body if body.strip() else "")), "file": None})
    return records, errors, started


# ---------- TRX ----------

def parse_trx(root_el, ctx):
    definitions, started = {}, None
    for el in root_el.iter():
        tag = local(el.tag)
        if tag == "UnitTest":
            method = next((c for c in el if local(c.tag) == "TestMethod"), None)
            definitions[el.get("id")] = {
                "class": method.get("className") if method is not None else None,
                "name": method.get("name") if method is not None else None,
            }
        elif tag == "Times" and started is None:
            started = el.get("start")
    tests, unknown = [], set()
    for el in root_el.iter():
        if local(el.tag) != "UnitTestResult":
            continue
        if any(local(c.tag) == "InnerResults" for c in el):
            continue  # a data-driven parent: its inner results are the cases
        d = definitions.get(el.get("testId"), {})
        name = el.get("testName") or d.get("name") or "(unnamed)"
        cls = d.get("class")
        raw = (el.get("outcome") or "").strip()
        status = TRX_STATUS.get(raw.lower())
        if status is None:
            unknown.add(raw or "(none)")
            status = "skipped"
        message = stack = None
        for c in el.iter():
            if local(c.tag) == "Message" and message is None and c.text:
                message = c.text
            elif local(c.tag) == "StackTrace" and stack is None and c.text:
                stack = c.text
        location = None
        m = DOTNET_LOCATION_RE.search(stack or "")
        if m:
            location = f"{ctx.localize(m.group(1))}:{m.group(2)}"
        full = name if (not cls or name.startswith(cls)) else f"{cls} › {name}"
        att = attempt(status, hms_to_ms(el.get("duration")), clean(message), clean_stack(stack),
                      error_type(message) or error_type(stack), location)
        tests.append(test_record(f"{cls}::{name}" if cls else name, None, None, name, full, None,
                                 outcome_of([att]), att["duration_ms"], [att]))
    for raw in sorted(unknown):
        ctx.warnings.append(f"unknown TRX outcome '{raw}' counted as skipped")
    return tests, [], started


# ---------- detection and files ----------

def detect_and_parse(path, ctx):
    """Return (format, tests, errors, started_at) or None when the file is not a known format."""
    shown = ctx.show(path)
    try:
        if path.stat().st_size > MAX_BYTES:
            ctx.warnings.append(f"{shown}: larger than {MAX_BYTES // (1024 * 1024)} MB, skipped")
            return None
        raw = path.read_bytes()
    except OSError as e:
        ctx.warnings.append(f"{shown}: cannot read ({e.strerror or e})")
        return None
    text = raw.decode("utf-8-sig", errors="replace")
    head = text.lstrip()[:1]
    if head == "<":
        if b"<!ENTITY" in raw.replace(b"\x00", b""):
            # Result files never declare entities; one that does could expand without limit.
            ctx.warnings.append(f"{shown}: declares XML entities, not read (test result files never need them)")
            return None
        try:
            root_el = ET.fromstring(raw)  # bytes, so the encoding the file declares is honoured
        except ET.ParseError as e:
            ctx.warnings.append(f"{shown}: XML that cannot be parsed ({e})")
            return None
        tag = local(root_el.tag)
        if tag in ("testsuites", "testsuite"):
            return ("junit-xml",) + parse_junit(root_el, ctx)
        if tag == "TestRun":
            return ("trx",) + parse_trx(root_el, ctx)
        return None
    if head == "{":
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if isinstance(data, dict):
            if isinstance(data.get("suites"), list) and "config" in data:
                return ("playwright-json",) + parse_playwright(data, ctx)
            if isinstance(data.get("testResults"), list) and "numTotalTests" in data:
                return ("jest-json",) + parse_jest(data, ctx)
            if "Action" in data:
                return ("go-test-json",) + parse_go(text, ctx)
            return None
    if re.search(r'^\s*\{.*"Action"\s*:', text, re.M):
        return ("go-test-json",) + parse_go(text, ctx)
    return None


def is_glob(pattern):
    return any(c in pattern for c in "*?[")


def expand(patterns):
    """Files to read: explicit files as given, folders searched recursively, globs expanded."""
    files, missing = [], []
    for pattern in patterns:
        matches = glob.glob(pattern, recursive=True) if is_glob(pattern) else [pattern]
        if not matches:
            missing.append(pattern)
        for m in matches:
            p = Path(m)
            if p.is_dir():
                for dirpath, dirnames, filenames in os.walk(p):
                    dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
                    for f in sorted(filenames):
                        if Path(f).suffix.lower() in WALK_SUFFIXES:
                            files.append(Path(dirpath) / f)
            elif p.is_file():
                files.append(p)
            elif not is_glob(pattern):
                missing.append(pattern)
    seen, unique = set(), []
    for f in files:
        key = str(f.resolve())
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique, missing


def merge_duplicates(tests, label, ctx):
    by_id, order, merged = {}, [], 0
    for t in tests:
        if t["id"] in by_id:
            base = by_id[t["id"]]
            base["attempts"].extend(t["attempts"])
            base["repeats"] = base.get("repeats", 1) + 1
            merged += 1
        else:
            by_id[t["id"]] = t
            order.append(t["id"])
    for tid in order:
        t = by_id[tid]
        if t.get("repeats"):
            t["outcome"] = outcome_of(t["attempts"])
            durations = [a["duration_ms"] for a in t["attempts"] if a["duration_ms"] is not None]
            t["duration_ms"] = sum(durations) if durations else None
    if merged:
        ctx.warnings.append(
            f"{label}: {merged} duplicate test id(s) merged as repeats of one test (several projects or "
            f"browsers writing one JUnit file, or --repeat-each); a JSON reporter keeps them apart")
    return [by_id[i] for i in order]


def build_run(meta, patterns, ctx):
    files, missing = expand(patterns)
    for m in missing:
        ctx.warnings.append(f"not found: {m}")
    run = {
        "label": meta.get("label") or "local run",
        "source": meta.get("source") or "local",
        "commit": meta.get("commit"),
        "branch": meta.get("branch"),
        "started_at": meta.get("started_at"),
        "url": meta.get("url"),
        "files": [],
        "errors": [],
        "tests": [],
    }
    starts, skipped_files = [], []
    for f in files:
        parsed = detect_and_parse(f, ctx)
        shown = ctx.show(f)
        if parsed is None:
            skipped_files.append(shown)
            continue
        fmt, tests, errors, started = parsed
        run["files"].append({"path": shown, "format": fmt, "tests": len(tests)})
        run["tests"].extend(tests)
        for e in errors:
            run["errors"].append({"message": e["message"], "file": e.get("file") or shown})
        if started:
            starts.append(started)
    if not run["started_at"] and starts:
        dated = sorted((parse_iso(s), s) for s in starts if parse_iso(s))
        run["started_at"] = dated[0][1] if dated else starts[0]
    run["tests"] = merge_duplicates(run["tests"], run["label"], ctx)
    return run, skipped_files


def sort_runs(runs):
    if runs and all(parse_iso(r.get("started_at")) for r in runs):
        return sorted(runs, key=lambda r: parse_iso(r["started_at"]))
    return runs


def counts(run):
    c = {k: 0 for k in OUTCOMES}
    for t in run["tests"]:
        c[t["outcome"]] = c.get(t["outcome"], 0) + 1
    return c


def summary_of(doc, out, skipped_files):
    runs = []
    for r in doc["runs"]:
        c = counts(r)
        runs.append({"label": r["label"], "source": r["source"], "started_at": r["started_at"],
                     "tests": len(r["tests"]), **c, "errors": len(r["errors"]),
                     "files": [{"path": f["path"], "format": f["format"], "tests": f["tests"]} for f in r["files"]]})
    return {"schema": SCHEMA, "out": str(out), "runs": runs, "skipped_files": skipped_files,
            "warnings": doc["warnings"]}


def load_manifest(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise UsageError(f"cannot read the manifest {path}: {e}")
    runs = data.get("runs") if isinstance(data, dict) else None
    if not isinstance(runs, list) or not runs:
        raise UsageError("the manifest needs a non-empty 'runs' list")
    for i, r in enumerate(runs):
        if not isinstance(r, dict) or not isinstance(r.get("paths"), list) or not r["paths"]:
            raise UsageError(f"manifest run {i + 1} needs a non-empty 'paths' list")
        if r.get("source", "local") not in SOURCES:
            raise UsageError(f"manifest run {i + 1}: source must be one of {', '.join(SOURCES)}")
    return runs


def main(argv=None):
    ap = argparse.ArgumentParser(description="Parse test results into one normalized JSON file (test-results/1)")
    ap.add_argument("paths", nargs="*", help="result files, folders or glob patterns (one run)")
    ap.add_argument("--manifest", help="JSON file describing several runs")
    ap.add_argument("--out", required=True, help="where to write the normalized JSON")
    ap.add_argument("--label")
    ap.add_argument("--source", choices=SOURCES, default="local")
    ap.add_argument("--commit")
    ap.add_argument("--branch")
    ap.add_argument("--url")
    ap.add_argument("--started-at", dest="started_at")
    ap.add_argument("--root", default=".")
    ap.add_argument("--append", action="store_true", help="add the run to an existing --out file")
    args = ap.parse_args(argv)

    try:
        if bool(args.paths) == bool(args.manifest):
            raise UsageError("give result paths or --manifest, not both and not neither")
        if args.manifest and args.append:
            raise UsageError("--append works with paths, not with --manifest")
        if not Path(args.root).is_dir():
            raise UsageError(f"--root is not a folder: {args.root}")
        ctx = Context(args.root)
        out = Path(args.out)
        existing = []
        if args.append and out.exists():
            try:
                prev = json.loads(out.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                raise UsageError(f"cannot read {out} to append to it: {e}")
            if not isinstance(prev, dict) or prev.get("schema") != SCHEMA:
                raise UsageError(f"{out} is not a {SCHEMA} file")
            existing = prev.get("runs") or []
            ctx.warnings.extend(prev.get("warnings") or [])
        if args.manifest:
            metas = load_manifest(args.manifest)
        else:
            metas = [{"label": args.label, "source": args.source, "commit": args.commit, "branch": args.branch,
                      "started_at": args.started_at, "url": args.url, "paths": args.paths}]
        new_runs, skipped_files = [], []
        for meta in metas:
            run, skipped = build_run(meta, meta["paths"], ctx)
            new_runs.append(run)
            skipped_files.extend(skipped)
    except UsageError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    found = sum(len(r["tests"]) + len(r["errors"]) for r in new_runs)
    if not found:
        print("error: no test results found. Supported: JUnit XML, Playwright JSON, Jest or Vitest JSON, "
              "go test -json and .NET TRX.", file=sys.stderr)
        for f in skipped_files:
            print(f"  not a known result format: {f}", file=sys.stderr)
        for w in ctx.warnings:
            print(f"  {w}", file=sys.stderr)
        return 1

    for f in skipped_files:
        ctx.warnings.append(f"not a known result format, skipped: {f}")
    doc = {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runs": sort_runs(existing + new_runs),
        "warnings": list(dict.fromkeys(ctx.warnings)),
    }
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError as e:
        print(f"error: cannot write {out}: {e}", file=sys.stderr)
        return 2
    print(json.dumps(summary_of(doc, out, skipped_files), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
