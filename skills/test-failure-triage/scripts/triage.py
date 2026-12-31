#!/usr/bin/env python3
"""Group test failures by signature, measure flakiness, and render the triage report.

Two steps, both deterministic. Python 3.9+ standard library only.

  analyze <runs.json> --out triage.json
      Read the normalized results (parse_results.py), group every failure of every run by its
      signature, compute the stability of each failing test across the runs, and attach a hint
      (a suggested category with its reasons) to each group. Writes triage.json.
  render <triage.json> [--check] [--out REPORT.html]
      Validate the decisions the agent added to triage.json (title, generated_at and one
      decision per group seen in the latest run), compute the counts, headline and hand-offs,
      and write the self-contained HTML report. --check validates and prints the summary only.

Format of triage.json and of a decision: references/triage-schema.md.

Exit codes: 0 = ok (warnings may be present), 1 = validation errors, 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors and warnings go to stderr.
"""

import argparse
import html
import json
import re
import sys
from pathlib import Path

SCHEMA = "triage/1"
RESULTS_SCHEMA = "test-results/1"
CATEGORIES = ("app", "test", "environment", "unknown")
CATEGORY_LABEL = {
    "app": "Probable app bug", "test": "Test problem", "environment": "Environment",
    "unknown": "Needs investigation",
}
CONFIDENCE = ("high", "medium", "low")
VERDICT_LABEL = {"bad": "Action needed", "warn": "Some failures", "good": "All clear"}
NEXT_STEPS = ("bug-report", "fix-test", "rerun", "ask-owner", "investigate")
ALLOWED_NEXT = {
    "app": {"bug-report", "investigate"},
    "test": {"fix-test", "investigate"},
    "environment": {"ask-owner", "rerun", "investigate"},
    "unknown": {"investigate", "rerun", "ask-owner"},
}
NEEDS_ACTION = {"fix-test", "investigate", "ask-owner", "rerun"}
FAILED_STATUSES = {"failed", "timedout", "interrupted", "error"}
EXECUTED = ("passed", "failed", "flaky")
OUTCOMES = EXECUTED + ("skipped",)
UNSTABLE = ("flaky", "intermittent")
WIDESPREAD_TESTS, WIDESPREAD_FILES = 5, 3
CATEGORY_ORDER = {"app": 0, "unknown": 1, "environment": 2, "test": 3, None: 4}

ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
HEAD_RE = re.compile(r"(error|exception|expect\(|timeout|timed out|failed|failure|assert|refused|not found)", re.I)
LOCATOR_LINE_RE = re.compile(r"^(?:-\s*)?(?:Locator:|waiting for\s)")
HOST_RE = re.compile(r"https?://([^/\s'\"<>]+)|\b((?:\d{1,3}\.){3}\d{1,3}:\d+|localhost:\d+)\b")

# Environment: the machine, the network or a service the tests need. Checked first.
ENV_RULES = [
    (r"\b(?:ECONNREFUSED|ECONNRESET|ENOTFOUND|EAI_AGAIN|ETIMEDOUT|EHOSTUNREACH|ENETUNREACH)\b",
     "a network error ({m}): the app or a service it needs was unreachable"),
    (r"\bsocket hang up\b|\bgetaddrinfo\b|Connection refused|No route to host|Name or service not known"
     r"|Temporary failure in name resolution|Could not resolve host",
     "a connection failure ({m}): the app or a service it needs was unreachable"),
    (r"net::ERR_[A-Z_]+", "the browser could not load the page ({m})"),
    (r"Bad Gateway|Service Unavailable|Gateway Time-?out|(?:Received|received|got|status(?: code)?)\s*[:=]?\s*50[234]\b",
     "a 502, 503 or 504 response ({m}): a service was down or overloaded"),
    (r"certificate has expired|self[- ]signed certificate|unable to verify the first certificate"
     r"|UNABLE_TO_VERIFY_LEAF_SIGNATURE|CERT_HAS_EXPIRED", "a TLS certificate problem ({m})"),
    (r"No space left on device|\bENOSPC\b|out of memory|OutOfMemoryError|heap out of memory|OOMKilled|signal: killed",
     "the machine ran out of disk or memory ({m})"),
    (r"Executable doesn't exist|browserType\.launch|Failed to launch|chrome not reachable|session not created"
     r"|SessionNotCreatedException|DevToolsActivePort", "the browser or its driver could not start ({m})"),
    (r"Cannot connect to the Docker daemon|docker: Error", "a container could not start ({m})"),
    (r"429 Too Many Requests|Too Many Requests|rate limit", "a rate limit ({m}): too many requests for the environment"),
    (r"could not connect to server|Connection terminated unexpectedly|too many (?:clients|connections)",
     "the database was unreachable or out of connections ({m})"),
]
ENV_RULES = [(re.compile(rx, re.I), why) for rx, why in ENV_RULES]

# Test side: locators, races in the test, setup, code errors.
TEST_RULES = [
    (r"strict mode violation", "medium", "the locator matched several elements (Playwright strict mode)"),
    (r"Timed out retrying after \d+ ?ms: Expected to find (?:element|content)", "medium",
     "Cypress never found the element: a changed or wrong selector, or a page that did not reach that state"),
    (r"NoSuchElementException|no such element: Unable to locate element|InvalidSelectorException", "medium",
     "Selenium never found the element: a changed or wrong locator, or a page that did not reach that state"),
    (r"detached from the DOM|not attached to the DOM|StaleElementReferenceException|stale element reference", "medium",
     "the page re-rendered the element while the test held it: a race in the test"),
    (r"is being covered by another element|this element is not visible|ElementClickInterceptedException"
     r"|element click intercepted|ElementNotInteractableException|element not interactable", "low",
     "the element was hidden or covered: an overlay, an animation, or a layout bug"),
    (r"\"(?:before|after) (?:all|each)\" hook|\b(?:before|after)(?:All|Each)\b|failed on (?:setup|teardown) with"
     r"|Error in (?:setup|teardown)", "low",
     "a setup or teardown step failed (fixtures, seeding, login): check the environment first"),
    (r"\b(?:ReferenceError|SyntaxError|NameError|ModuleNotFoundError|ImportError)\b|Cannot find module|is not a function"
     r"|is not defined\b|undefined: \w+", "low",
     "an error in code (a missing import, a typo, a renamed function): usually the test or a helper, "
     "sometimes the code under test"),
]
TEST_RULES = [(re.compile(rx), conf, why) for rx, conf, why in TEST_RULES]
MISSING_ELEMENT_RE = re.compile(r"element\(s\) not found")
WAITING_RE = re.compile(r"waiting for (?:locator|getBy\w+)\(")
RESOLVED_RE = re.compile(r"resolved to")

# No category, only a reason: the cause can be on either side.
OPEN_RULES = [
    (r"^build failed|\[build failed\]|[Cc]ompilation failed|COMPILATION ERROR|\berror TS\d+|Build FAILED",
     "the code did not compile: nothing can be tested until the change that broke the build is fixed"),
    (r"toMatchSnapshot|toMatchInlineSnapshot|toHaveScreenshot|Screenshot comparison failed"
     r"|pixels? \(ratio [\d.]+ of all image pixels\) (?:are|is) different|[Ss]napshot .*mismatch",
     "a snapshot or screenshot changed: an intended change (update the baseline) or a regression"),
    (r"Test timeout of \d+ ?ms exceeded|Timeout of \d+ ?ms exceeded|exceeded timeout of \d+ ?ms|timed out after"
     r"|\bTimeoutError\b|No result: the package stopped",
     "the test ran out of time: a slow app, a slow environment or a missing wait"),
]
OPEN_RULES = [(re.compile(rx), why) for rx, why in OPEN_RULES]

APP_RULES = [
    (r"(?:Received|received|got|status(?: code)?)\s*[:=]?\s*500\b|500 Internal Server Error", "medium",
     "the app answered 500 Internal Server Error"),
    (r"expect\(|\bExpected\b[:\s]|\bReceived\b[:\s]|AssertionError|AssertionFailedError|ComparisonFailure"
     r"|assert .*==|expected .* (?:to|but was)|but was[:\s]|Assert\.\w+\(\) Failure|Values differ|, want ", "low",
     "an assertion failed: the app did something else, or the expectation is outdated; check it against the "
     "requirement"),
]
APP_RULES = [(re.compile(rx), conf, why) for rx, conf, why in APP_RULES]


class Invalid(Exception):
    pass


# ---------- signatures and hints ----------

def strip_ansi(text):
    return ANSI_RE.sub("", text or "")


def normalize(text):
    """The stable part of an error line: ids, numbers, times and temp paths replaced."""
    s = strip_ansi(text)
    s = re.sub(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", "<uuid>", s, flags=re.I)
    s = re.sub(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?", "<time>", s)
    s = re.sub(r"\b0x[0-9a-f]+\b", "<hex>", s, flags=re.I)
    s = re.sub(r"\b[0-9a-f]{12,}\b", "<hex>", s, flags=re.I)
    s = re.sub(r"(?:/private)?(?:/tmp|/var/folders)/\S+", "<tmp>", s)
    s = re.sub(r"(?<![A-Za-z_])\d+(?:\.\d+)?", "#", s)  # numbers, not digits inside names
    s = re.sub(r"\s+", " ", s).strip()
    return s[:240]


def error_lines(text):
    return [ln.strip() for ln in strip_ansi(text).splitlines() if ln.strip()]


def pick_head(lines):
    for ln in lines:
        if HEAD_RE.search(ln) and not ln.startswith("at "):
            return ln
    return lines[0] if lines else "(no error message)"


def hint_for(text):
    """(category or None, confidence or None, [reasons], environment token or None) from the error text."""
    for rx, why in ENV_RULES:
        m = rx.search(text)
        if m:
            return "environment", "medium", [why.format(m=m.group(0))], m.group(0)
    for rx, conf, why in TEST_RULES[:1]:
        if rx.search(text):
            return "test", conf, [why], None
    if MISSING_ELEMENT_RE.search(text) or (WAITING_RE.search(text) and not RESOLVED_RE.search(text)):
        return "test", "medium", [
            "the element was never found or never became actionable: a changed or wrong locator, or a page "
            "that did not reach that state"], None
    if OPEN_RULES[0][0].search(text):
        return None, None, [OPEN_RULES[0][1]], None
    for rx, conf, why in TEST_RULES[1:]:
        if rx.search(text):
            return "test", conf, [why], None
    for rx, why in OPEN_RULES[1:]:
        if rx.search(text):
            return None, None, [why], None
    for rx, conf, why in APP_RULES:
        if rx.search(text):
            return "app", conf, [why], None
    return None, None, [], None


def signature(text, category, env_token, location, test_id):
    """The grouping key of a failure.

    Environment errors group by error and host, so one outage is one group. A locator that was never
    found groups by the locator, so one broken selector is one group however the runner words it.
    Everything else groups by the error's head line and the failing line in the test."""
    lines = error_lines(text)
    if category == "environment" and env_token:
        host = HOST_RE.search(strip_ansi(text))
        host_text = (host.group(1) or host.group(2)) if host else ""
        return f"{normalize(env_token)} {host_text}".strip()
    locator = next((ln for ln in lines if LOCATOR_LINE_RE.match(ln)), None)
    expr = LOCATOR_LINE_RE.sub("", locator).strip() if locator else None
    if category == "test" and expr:
        return "locator " + normalize(expr)
    sig = normalize(pick_head(lines))
    if expr:
        sig += " | locator " + normalize(expr)
    return sig + " @ " + (location or test_id)


# ---------- analyze ----------

def last_failed_attempt(test):
    failed = [a for a in test.get("attempts") or [] if a.get("status") in FAILED_STATUSES]
    return failed[-1] if failed else ((test.get("attempts") or [{}])[-1])


def stability(history, commits):
    executed = [(i, o) for i, o in enumerate(history) if o in EXECUTED]
    n = len(executed)
    failed = sum(1 for _, o in executed if o == "failed")
    flaky = sum(1 for _, o in executed if o == "flaky")
    if flaky:
        label = "flaky"
    elif n <= 1:
        label = "single run"
    elif failed == n:
        label = "consistent"
    else:
        seq = ["F" if o == "failed" else "P" for _, o in executed]
        transitions = sum(1 for a, b in zip(seq, seq[1:]) if a != b)
        by_commit = {}
        for (i, o), s in zip(executed, seq):
            if commits[i]:
                by_commit.setdefault(commits[i], set()).add(s)
        mixed_commit = any(len(v) > 1 for v in by_commit.values())
        if mixed_commit or transitions >= 2:
            label = "intermittent"
        else:
            label = "new failure" if seq[-1] == "F" else "fixed"
    # Share of executed runs that were not a clean pass. Meaningless for a single run.
    rate = round(100 * (flaky + failed) / n) if n >= 2 and label in UNSTABLE else None
    return {"stability": label, "runs_executed": n, "runs_failed": failed, "runs_flaky": flaky, "flake_rate": rate}


def load_json(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise Invalid(f"cannot read the {what} {path}: {e.strerror or e}")
    except ValueError as e:
        raise Invalid(f"the {what} {path} is not valid JSON: {e}")


def analyze(results):
    if not isinstance(results, dict) or results.get("schema") != RESULTS_SCHEMA:
        raise Invalid(f"the input is not a {RESULTS_SCHEMA} file (run parse_results.py first)")
    runs = results.get("runs") or []
    if not runs:
        raise Invalid("the results file has no runs")
    labels = [r.get("label") or f"run {i + 1}" for i, r in enumerate(runs)]
    if len(set(labels)) != len(labels):
        labels = [f"{lab} ({i + 1})" for i, lab in enumerate(labels)]
    commits = [r.get("commit") for r in runs]
    latest = len(runs) - 1
    for i, r in enumerate(runs):  # runs written by hand (from console output) get a clear message
        for t in r.get("tests") or []:
            if not isinstance(t, dict) or not isinstance(t.get("id"), str) or not t["id"].strip():
                raise Invalid(f"run '{labels[i]}': every test needs a non-empty 'id'")
            if t.get("outcome") not in OUTCOMES:
                raise Invalid(f"run '{labels[i]}', test '{t['id']}': outcome must be one of {', '.join(OUTCOMES)}")

    by_test = {}
    for i, r in enumerate(runs):
        for t in r.get("tests") or []:
            by_test.setdefault(t["id"], {"meta": t, "history": [None] * len(runs), "tests": [None] * len(runs)})
            by_test[t["id"]]["history"][i] = t.get("outcome")
            by_test[t["id"]]["tests"][i] = t
            by_test[t["id"]]["meta"] = t  # newest metadata wins

    tests_out = {}
    for tid, rec in by_test.items():
        if not any(o in ("failed", "flaky") for o in rec["history"]):
            continue
        st = stability(rec["history"], commits)
        failing_runs = [labels[i] for i, o in enumerate(rec["history"]) if o in ("failed", "flaky")]
        since = None
        if st["stability"] == "new failure":
            for i in range(len(rec["history"]) - 1, -1, -1):
                if rec["history"][i] == "passed":
                    break
                if rec["history"][i] in ("failed", "flaky"):
                    since = labels[i]
        meta = rec["meta"]
        tests_out[tid] = {
            "id": tid, "file": meta.get("file"), "line": meta.get("line"), "title": meta.get("title"),
            "full_title": meta.get("full_title"), "project": meta.get("project"),
            "history": rec["history"], "failing_runs": failing_runs, "since": since,
            "latest": rec["history"][latest], **st,
        }

    groups = {}
    order = []

    def add(kind, text, location, test_id, run_index, example):
        category, confidence, reasons, env_token = hint_for(strip_ansi(text))
        # A run-level error has no test: the same error in several runs is one group.
        sig = signature(text, category, env_token, location, test_id or "run-level error")
        key = (kind, sig)
        if key not in groups:
            groups[key] = {"kind": kind, "signature": sig, "hint": {"category": category, "confidence": confidence,
                                                                    "reasons": list(reasons)},
                           "tests": [], "runs": [], "occurrences": 0, "example": None}
            order.append(key)
        g = groups[key]
        g["occurrences"] += 1
        if labels[run_index] not in g["runs"]:
            g["runs"].append(labels[run_index])
        if test_id and test_id not in g["tests"]:
            g["tests"].append(test_id)
        g["example"] = example  # the newest occurrence

    for i, r in enumerate(runs):
        for t in r.get("tests") or []:
            if t.get("outcome") not in ("failed", "flaky"):
                continue
            a = last_failed_attempt(t)
            text = "\n".join(x for x in (a.get("message"), a.get("stack")) if x)
            example = {"run": labels[i], "test": t["id"], "outcome": t.get("outcome"),
                       "message": a.get("message"), "stack": a.get("stack"), "error_type": a.get("error_type"),
                       "location": a.get("location"), "attachments": a.get("attachments") or []}
            add("test", text or "(no error message)", a.get("location"), t["id"], i, example)
        for e in r.get("errors") or []:
            example = {"run": labels[i], "test": None, "outcome": "error", "message": e.get("message"), "stack": None,
                       "error_type": None, "location": e.get("file"), "attachments": []}
            add("run-error", e.get("message") or "(no message)", None, None, i, example)

    out_groups = []
    for n, key in enumerate(sorted(order, key=lambda k: group_sort_key(groups[k], labels[latest], tests_out)), 1):
        g = groups[key]
        files = sorted({tests_out[t]["file"] for t in g["tests"] if t in tests_out and tests_out[t]["file"]})
        g["key"] = f"G{n}"
        g["in_latest"] = labels[latest] in g["runs"]
        g["files"] = files
        stab = [tests_out[t]["stability"] for t in g["tests"] if t in tests_out]
        if stab and all(s in UNSTABLE for s in stab):
            g["hint"]["reasons"].append("intermittent: the same tests also passed (a race in the test or in the app, "
                                        "or an unstable environment)")
            if g["hint"]["category"] == "app":
                g["hint"]["confidence"] = "low"
        if len(g["tests"]) >= WIDESPREAD_TESTS and len(files) >= WIDESPREAD_FILES:
            g["hint"]["reasons"].append(f"widespread: {len(g['tests'])} tests in {len(files)} files failed this way, "
                                        "so one shared cause is likely")
            if g["hint"]["category"] == "environment":
                g["hint"]["confidence"] = "high"
        since = sorted({tests_out[t]["since"] for t in g["tests"] if t in tests_out and tests_out[t]["since"]})
        if since:
            g["hint"]["reasons"].append(f"started failing in {', '.join(since)}: compare the changes since the last "
                                        "passing run")
        g["decision"] = None
        out_groups.append({k: g[k] for k in ("key", "kind", "signature", "in_latest", "runs", "occurrences", "tests",
                                             "files", "hint", "example", "decision")})

    out_runs = []
    for i, r in enumerate(runs):
        c = {o: 0 for o in ("passed", "failed", "flaky", "skipped")}
        for t in r.get("tests") or []:
            c[t.get("outcome")] = c.get(t.get("outcome"), 0) + 1
        out_runs.append({"label": labels[i], "source": r.get("source"), "commit": r.get("commit"),
                         "branch": r.get("branch"), "started_at": r.get("started_at"), "url": r.get("url"),
                         "counts": c, "errors": len(r.get("errors") or []),
                         "files": [{"path": f.get("path"), "format": f.get("format"), "tests": f.get("tests")}
                                   for f in r.get("files") or []]})
    return {
        "schema": SCHEMA,
        "title": None,
        "subtitle": None,
        "generated_at": None,
        "latest": labels[latest],
        "runs": out_runs,
        "groups": out_groups,
        "tests": tests_out,
        "warnings": list(results.get("warnings") or []),
        "notes": [],
    }


def group_sort_key(g, latest_label, tests):
    in_latest = latest_label in g["runs"]
    return (0 if in_latest else 1, CATEGORY_ORDER.get(g["hint"]["category"], 4), -len(g["tests"]), -g["occurrences"],
            g["signature"])


def analyze_summary(doc, out):
    by_hint = {}
    for g in doc["groups"]:
        by_hint[g["hint"]["category"] or "none"] = by_hint.get(g["hint"]["category"] or "none", 0) + 1
    return {
        "out": str(out),
        "runs": len(doc["runs"]),
        "latest": doc["latest"],
        "groups": len(doc["groups"]),
        "groups_in_latest": sum(1 for g in doc["groups"] if g["in_latest"]),
        "groups_by_hint": by_hint,
        "failing_tests_in_latest": sum(1 for t in doc["tests"].values() if t["latest"] == "failed"),
        "unstable_tests": sum(1 for t in doc["tests"].values() if t["stability"] in UNSTABLE),
        "warnings": doc["warnings"],
    }


# ---------- render: validate and build the model ----------

def validate(doc):
    errors, warnings = [], []
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        raise Invalid(f"the input is not a {SCHEMA} file (run 'analyze' first)")
    for key in ("title", "generated_at"):
        if not isinstance(doc.get(key), str) or not doc[key].strip():
            errors.append(f"'{key}' is required")
    groups = doc.get("groups")
    if not isinstance(groups, list):
        raise Invalid("'groups' must be a list")
    for g in groups:
        where = f"group {g.get('key', '?')}"
        d = g.get("decision")
        if d is None:
            if g.get("in_latest"):
                errors.append(f"{where}: needs a decision (it failed in the latest run)")
            continue
        if not isinstance(d, dict):
            errors.append(f"{where}: decision must be an object")
            continue
        cat = d.get("category")
        if cat not in CATEGORIES:
            errors.append(f"{where}: category must be one of {', '.join(CATEGORIES)}")
            continue
        if d.get("confidence") not in CONFIDENCE:
            errors.append(f"{where}: confidence must be one of {', '.join(CONFIDENCE)}")
        evidence = d.get("evidence")
        if not isinstance(evidence, list) or any(not isinstance(e, str) or not e.strip() for e in evidence):
            errors.append(f"{where}: evidence must be a list of non-empty sentences")
        elif not evidence and cat != "unknown":
            errors.append(f"{where}: a '{cat}' decision needs evidence (what you read that supports it)")
        step = d.get("next_step")
        if step not in NEXT_STEPS:
            errors.append(f"{where}: next_step must be one of {', '.join(NEXT_STEPS)}")
        elif step not in ALLOWED_NEXT[cat]:
            errors.append(f"{where}: next_step '{step}' does not fit category '{cat}' "
                          f"(use {', '.join(sorted(ALLOWED_NEXT[cat]))})")
        elif step in NEEDS_ACTION and not (isinstance(d.get("action"), str) and d["action"].strip()):
            errors.append(f"{where}: next_step '{step}' needs an 'action' saying exactly what to do")
        hint_cat = (g.get("hint") or {}).get("category")
        if hint_cat and cat != hint_cat and not (isinstance(d.get("reason"), str) and d["reason"].strip()):
            errors.append(f"{where}: the hint said '{hint_cat}'; a '{cat}' decision needs a 'reason'")
        if cat == "app" and d.get("confidence") == "low":
            warnings.append(f"{where}: a probable app bug with low confidence: confirm it before filing")
    return errors, warnings


def plural(n, word, many=None):
    return f"{n} {word if n == 1 else (many or word + 's')}"


def fail_verb(n):
    return "fails" if n == 1 else "fail"


def build(doc):
    errors, warnings = validate(doc)
    if errors:
        return None, errors, warnings + list(doc.get("warnings") or [])
    tests = doc.get("tests") or {}
    latest = doc.get("latest")
    active = [g for g in doc["groups"] if g.get("in_latest")]
    older = [g for g in doc["groups"] if not g.get("in_latest")]

    by_cat = {c: {"groups": 0, "tests": set(), "occurrences": 0} for c in CATEGORIES}
    for g in active:
        c = by_cat[g["decision"]["category"]]
        c["groups"] += 1
        c["tests"].update(g.get("tests") or [])
        c["occurrences"] += g.get("occurrences") or 0
    counts = {c: {"groups": v["groups"], "tests": len(v["tests"]), "occurrences": v["occurrences"]}
              for c, v in by_cat.items()}

    failing_latest = sorted(t for t, s in tests.items() if s.get("latest") == "failed")
    flaky_latest = sorted(t for t, s in tests.items() if s.get("latest") == "flaky")
    unstable = sorted((s for s in tests.values() if s.get("stability") in UNSTABLE),
                      key=lambda s: (-(s.get("flake_rate") or 0), s["id"]))
    run_errors_latest = [g for g in active if g.get("kind") == "run-error"]

    parts = []
    for cat, one, many in (("app", "probable app bug", "probable app bugs"),
                           ("test", "test problem", "test problems"),
                           ("environment", "environment problem", "environment problems"),
                           ("unknown", "group to investigate", "groups to investigate")):
        if counts[cat]["groups"]:
            parts.append(plural(counts[cat]["groups"], one, many))
    if failing_latest:
        headline = f"{plural(len(failing_latest), 'failing test')} in the latest run ({latest})"
    else:
        headline = f"No failing tests in the latest run ({latest})"
    if flaky_latest:
        headline += f"{', and ' if failing_latest else ', but '}{len(flaky_latest)} passed only on retry"
    headline += (": " + ", ".join(parts) + ".") if parts else "."
    runs_count = len(doc.get("runs") or [])
    if runs_count > 1 and unstable:
        headline += (f" {plural(len(unstable), 'test')} {'was' if len(unstable) == 1 else 'were'} flaky across the "
                     f"{runs_count} runs.")
    if counts["app"]["groups"] or counts["unknown"]["groups"] or run_errors_latest:
        verdict = "bad"
    elif active or unstable:
        verdict = "warn"
    else:
        verdict = "good"

    summary = []
    if counts["app"]["groups"]:
        tests = counts["app"]["tests"]
        summary.append(f"{plural(tests, 'test')} {fail_verb(tests)} because the app seems to behave differently "
                       f"from what is expected: file {'it' if counts['app']['groups'] == 1 else 'them'} with "
                       "bug-report after a last check.")
    if counts["test"]["groups"]:
        tests = counts["test"]["tests"]
        summary.append(f"{plural(tests, 'test')} {fail_verb(tests)} because of the tests themselves (locators, "
                       "waits, test data or setup): the fix belongs in the test code, not in a bug report.")
    if counts["environment"]["groups"]:
        summary.append(f"{plural(counts['environment']['occurrences'], 'failure')} came from the environment "
                       "(unreachable services, the machine, the browser): re-run once it is healthy, or ask its owner.")
    if counts["unknown"]["groups"]:
        summary.append(f"{plural(counts['unknown']['groups'], 'group')} could not be explained from the evidence "
                       "available; each lists what would settle it.")
    if run_errors_latest:
        summary.append(f"{plural(len(run_errors_latest), 'run-level error')} stopped tests before they ran, so the "
                       "pass and fail counts are incomplete.")
    if unstable:
        worst = unstable[0]
        line = (f"{plural(len(unstable), 'test')} passed only some of the time. Flaky tests hide real problems and slow "
                "every pipeline")
        if worst.get("flake_rate") is not None:
            line += (f"; the least stable is \"{worst.get('full_title') or worst['id']}\" "
                     f"(not a clean pass in {worst['flake_rate']}% of {plural(worst['runs_executed'], 'run')})")
        summary.append(line + ".")

    handoffs = {"bug-report": [], "fix-test": [], "environment": [], "investigate": []}
    for g in active:
        d = g["decision"]
        item = {"key": g["key"], "signature": g["signature"], "tests": g.get("tests") or [], "action": d.get("action"),
                "location": (g.get("example") or {}).get("location"), "category": d["category"]}
        if d["next_step"] == "bug-report":
            handoffs["bug-report"].append(item)
        elif d["next_step"] == "fix-test":
            handoffs["fix-test"].append(item)
        elif d["next_step"] in ("ask-owner", "rerun"):
            handoffs["environment"].append(item)
        else:
            handoffs["investigate"].append(item)

    model = {
        "title": doc["title"],
        "subtitle": doc.get("subtitle"),
        "generated_at": doc["generated_at"],
        "latest": latest,
        "verdict": verdict,
        "verdict_label": VERDICT_LABEL[verdict],
        "headline": headline,
        "summary": summary,
        "counts": counts,
        "labels": CATEGORY_LABEL,
        "runs": doc.get("runs") or [],
        "groups": active,
        "older_groups": older,
        "tests": tests,
        "unstable": unstable,
        "handoffs": handoffs,
        "failing_latest": len(failing_latest),
        "flaky_latest": len(flaky_latest),
        "notes": doc.get("notes") or [],
        "warnings": warnings + list(doc.get("warnings") or []),
    }
    return model, [], model["warnings"]


def render_summary(model):
    return {
        "headline": model["headline"],
        "verdict": model["verdict"],
        "verdict_label": model["verdict_label"],
        "latest": model["latest"],
        "failing_tests_in_latest": model["failing_latest"],
        "groups_in_latest": len(model["groups"]),
        "by_category": model["counts"],
        "unstable_tests": [{"id": s["id"], "stability": s["stability"], "flake_rate": s["flake_rate"]}
                           for s in model["unstable"]],
        "handoffs": {k: len(v) for k, v in model["handoffs"].items()},
        "warnings": model["warnings"],
    }


def render_html(model, template):
    data = json.dumps(model, ensure_ascii=False)
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return template.replace("{{TITLE_TEXT}}", html.escape(model["title"])).replace("{{DATA_JSON}}", data)


# ---------- CLI ----------

def main(argv=None):
    ap = argparse.ArgumentParser(description="Group test failures, measure flakiness, render the triage report")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze", help="group failures and compute stability")
    a.add_argument("results", help="normalized results (test-results/1), or - for stdin")
    a.add_argument("--out", required=True, help="where to write triage.json")
    r = sub.add_parser("render", help="validate decisions and write the HTML report")
    r.add_argument("triage", help="triage.json with decisions, or - for stdin")
    r.add_argument("--check", action="store_true", help="validate and print the summary; write nothing")
    r.add_argument("--out", help="where to write the HTML (default: next to the input, same stem)")
    args = ap.parse_args(argv)

    try:
        if args.cmd == "analyze":
            results = json.load(sys.stdin) if args.results == "-" else load_json(args.results, "results file")
            doc = analyze(results)
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(json.dumps(analyze_summary(doc, out), indent=2, ensure_ascii=False))
            return 0
        doc = json.load(sys.stdin) if args.triage == "-" else load_json(args.triage, "triage file")
        model, errors, warnings = build(doc)
    except Invalid as e:
        print(f"error: {e}", file=sys.stderr)
        return 2 if "cannot read" in str(e) or "not valid JSON" in str(e) else 1
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    if errors:
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": errors, "warnings": warnings}, indent=2, ensure_ascii=False))
        return 1
    summary = render_summary(model)
    if args.check:
        print(json.dumps({"ok": True, **summary}, indent=2, ensure_ascii=False))
        return 0
    template_path = Path(__file__).resolve().parent.parent / "assets" / "template.html"
    try:
        template = template_path.read_text(encoding="utf-8")
    except OSError as e:
        print(f"error: cannot read the template {template_path}: {e.strerror or e}", file=sys.stderr)
        return 2
    if args.out:
        out = Path(args.out)
    elif args.triage != "-":
        out = Path(args.triage).with_suffix(".html")
    else:
        print("error: --out is required when reading from stdin", file=sys.stderr)
        return 2
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_html(model, template), encoding="utf-8")
    except OSError as e:
        print(f"error: cannot write {out}: {e.strerror or e}", file=sys.stderr)
        return 2
    print(json.dumps({"ok": True, "out": str(out), **summary}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
