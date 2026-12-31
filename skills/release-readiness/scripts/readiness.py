#!/usr/bin/env python3
"""Check a requirement, or a release, against the QA Definition of Done, and render the report.

The agent gathers the evidence (the test-strategy mindmap, automated results, manual results,
defects, performance and coverage verdicts, the sign-off) into one evidence file. This script parses
the mindmap, matches the evidence to the test cases, computes every checklist status and verdict,
and writes the HTML and Markdown reports, so the same evidence always gives the same result.
Python 3.9+ standard library only.

usage:
  readiness.py cases MINDMAP.txt [--include E2E,API,E2E-COSTLY,MANUAL]
  readiness.py suggest MINDMAP.txt RUNS.json [--tags E2E,API] [--top 3]
  readiness.py build EVIDENCE.json [--root DIR] [--check] [--html OUT.html] [--md OUT.md]

  cases     list the test cases of a mindmap, numbered #1..#n, with its open questions and
            non-functional items
  suggest   candidate matches between mindmap cases and automated tests (candidates only: the
            agent confirms each one by reading the spec)
  build     validate the evidence, compute the checklist and verdicts; --check prints the summary
            and writes nothing, --html and --md write the reports

Exit codes: 0 = ok (warnings may be present), 1 = validation errors, 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors and warnings go to stderr.
"""

import argparse
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

SCHEMA = "readiness/1"
RESULTS_SCHEMA = "test-results/1"

TAGS = ("E2E", "API", "E2E-COSTLY", "UNIT", "MANUAL")
DEFAULT_INCLUDE = ("E2E", "API", "E2E-COSTLY", "MANUAL")  # every tag except UNIT
TRACE_TAGS = ("E2E", "API")  # the cases the automation item is about
TAG_RE = re.compile(r"^\[(E2E-COSTLY|E2E|API|UNIT|MANUAL)\]\s+(.+)$")
TAG_LIKE_RE = re.compile(r"^\[([A-Za-z0-9 _-]+)\]\s*")
NUMBER_RE = re.compile(r"^\d+\s*[-.)]\s*")
ID_RE = re.compile(r"^(\S*\d\S*) - (.+)$")
DAY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
TOP_LEVEL = {
    "strategy": "Strategy", "risks": "Risks", "test data": "Test data", "data mass": "Test data",
    "environments": "Environments", "environment": "Environments", "scenarios": "Scenarios",
    "open questions": "Open questions",
}
SCENARIO_BRANCHES = {
    "happy path": "Happy path", "edge cases": "Edge cases", "outlines": "Edge cases",
    "non-functional": "Non-functional", "non function requirements": "Non-functional",
    "non-functional requirements": "Non-functional",
}
EXPECTED_NAMES = {"expected results", "expected result", "expected"}
EMPTY_NODES = {"n/a", "na", "none", "none yet", "-"}
# Words that make a Non-functional item a performance item (performance-checked applies).
PERF_RE = re.compile(
    r"\b(?:performance|perf|latency|latencies|response[ -]times?|throughput|loads?|load[ -]tests?|"
    r"percentiles?|p\d{2}(?:\.\d)?|web vitals|lcp|inp|cls|fcp|ttfb|requests per second|rps|"
    r"\d+(?:\.\d+)?\s*(?:ms|milliseconds?|s|secs?|seconds?))\b",
    re.I,
)

# Built-in checks, in the default order: the QA Definition of Done, then two Definition of Ready
# items that still matter at release time.
BUILTIN = {
    "cases-executed": "The test suite exists, and every case has a recorded result.",
    "automation-traced": "Every [E2E] and [API] case is automated, or listed as not automated with a reason.",
    "specs-green": "The new specs pass locally and in CI.",
    "defects-closed": "Every defect found is reported, and the blocking ones are fixed and re-tested.",
    "perf-checked": "The performance SLOs and budgets were checked, if the mindmap has a non-functional item.",
    "coverage-threshold": "Coverage did not drop below the threshold (coverage-report diff).",
    "open-questions": "Every open question is answered, and the answers are in the mindmap.",
    "signoff": "The stakeholder signed off the test cases.",
}
FROM_DOR = {"open-questions", "signoff"}
STATUS_LABEL = {
    "met": "Met", "not_met": "Not met", "no_evidence": "No evidence",
    "not_applicable": "Not applicable", "waived": "Waived",
}
VERDICT_LABEL = {
    "ready": "Ready per the Definition of Done",
    "not_ready": "Not ready",
    "incomplete": "Incomplete evidence",
}
VERDICT_RANK = {"ready": 0, "incomplete": 1, "not_ready": 2}
DECISION_NOTE = ("The release decision belongs to the stakeholder: this report shows the evidence "
                 "against the Definition of Done, it does not decide.")

# Manual results: every test-management tool's vocabulary, normalised. Keys are lowercase with
# spaces, hyphens, underscores and slashes removed.
MANUAL_STATUS = {
    "passed": "passed", "pass": "passed",
    "failed": "failed", "fail": "failed",
    "blocked": "blocked",
    "notapplicable": "not_applicable", "na": "not_applicable",
    "untested": "not_run", "retest": "not_run", "notrun": "not_run", "notexecuted": "not_run",
    "active": "not_run", "paused": "not_run", "inprogress": "not_run", "todo": "not_run",
    "executing": "not_run", "aborted": "not_run", "skipped": "not_run", "invalid": "not_run",
}
RECORDED_MANUAL = {"passed", "failed", "blocked", "not_applicable"}
RECORDED_AUTO = {"passed", "failed", "flaky"}
OUTCOMES = ("passed", "failed", "flaky", "skipped")
WORST = {"failed": 3, "flaky": 2, "skipped": 1, "passed": 0}
CONFIDENCE = ("high", "medium", "low")
# A bug's state: open or closed in the tracker, or unfiled (bug-report saved it, nobody filed it).
DEFECT_STATES = ("open", "closed", "unfiled")

STOP_WORDS = {
    "a", "an", "the", "to", "of", "in", "on", "at", "by", "for", "from", "with", "and", "or", "is",
    "are", "be", "been", "it", "its", "as", "that", "this", "these", "those", "when", "then", "than",
    "into", "can", "should", "must", "will", "verify", "verifies", "check", "checks", "ensure",
    "ensures", "test", "tests", "user", "users", "same", "each", "every", "one", "only", "their",
    "his", "her", "they", "them", "there",
}
SUGGEST_MIN = 0.15


class UsageError(Exception):
    pass


# ---------- small helpers ----------

def norm_key(text):
    return str(text).strip().rstrip(":").strip().lower()


def norm_title(text):
    return re.sub(r"\s+", " ", str(text).strip().lower()).rstrip(".")


def strip_number(text):
    return NUMBER_RE.sub("", str(text).strip())


def norm_status(value):
    key = re.sub(r"[\s_\-/]+", "", str(value).strip().lower())
    return MANUAL_STATUS.get(key)


def parse_day(value):
    if not isinstance(value, str):
        return None
    m = DAY_RE.match(value.strip())
    if not m:
        return None
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def is_text(value):
    return isinstance(value, str) and value.strip() != ""


def plural(n, word, many=None):
    return f"{n} {word if n == 1 else (many or word + 's')}"


def case_list(numbers, limit=8):
    refs = [f"#{n}" for n in numbers]
    if len(refs) > limit:
        return ", ".join(refs[:limit]) + f" and {len(refs) - limit} more"
    if len(refs) > 1:
        return ", ".join(refs[:-1]) + " and " + refs[-1]
    return refs[0] if refs else ""


def short_list(items, limit=5):
    # The items are joined inside one sentence, so a final full stop would read ".;".
    items = [re.sub(r"(?<!\.)\.$", "", str(i).strip()) for i in items]
    if len(items) > limit:
        return "; ".join(items[:limit]) + f"; and {len(items) - limit} more"
    return "; ".join(items)


def worst(outcomes):
    outcomes = [o for o in outcomes if o]
    return max(outcomes, key=lambda o: WORST.get(o, 3)) if outcomes else None


def resolve(root, value):
    p = Path(value)
    return p if p.is_absolute() else Path(root) / p


# ---------- the mindmap ----------

class Node:
    __slots__ = ("text", "line", "children")

    def __init__(self, text, line):
        self.text = text.strip()
        self.line = line
        self.children = []


def parse_tree(source):
    """Tab-indented text -> (root, errors)."""
    errors = []
    text = source.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    root, stack = None, []
    for i, raw in enumerate(text.split("\n"), start=1):
        if raw.strip() == "":
            continue
        indent = raw[: len(raw) - len(raw.lstrip(" \t"))]
        if " " in indent:
            errors.append(f"line {i}: indentation contains spaces; the mindmap uses one tab per level")
            continue
        node, depth = Node(raw, i), len(indent)
        if depth == 0:
            if root is not None:
                errors.append(f"line {i}: second root node; the mindmap must have one root")
                continue
            root, stack = node, [(0, node)]
            continue
        if root is None:
            errors.append(f"line {i}: the first line must be the root node (no indentation)")
            continue
        if depth > stack[-1][0] + 1:
            errors.append(f"line {i}: indented more than one level deeper than the line above")
            continue
        while stack[-1][0] >= depth:
            stack.pop()
        stack[-1][1].children.append(node)
        stack.append((depth, node))
    if root is None and not errors:
        errors.append("the mindmap is empty")
    return root, errors


def subtree_text(node):
    parts = [] if norm_key(node.text) in EXPECTED_NAMES else [node.text]
    for c in node.children:
        parts.append(subtree_text(c))
    return " ".join(p for p in parts if p)


def collect_cases(node, group, trail, out, warnings, skip=()):
    for child in node.children:
        if child in skip:
            continue
        content = child.text
        m = TAG_RE.match(content)
        if m:
            out.append({"tag": m.group(1), "title": m.group(2).strip(), "group": group,
                        "area": " > ".join(trail), "line": child.line})
            continue
        like = TAG_LIKE_RE.match(content)
        if like:
            warnings.append(f"line {child.line}: unknown tag [{like.group(1)}]; counted as an untagged case")
            out.append({"tag": "", "title": content[like.end():].strip(), "group": group,
                        "area": " > ".join(trail), "line": child.line})
            continue
        key = norm_key(content)
        if key in EXPECTED_NAMES or key in EMPTY_NODES:
            continue
        if any(norm_key(c.text) in EXPECTED_NAMES for c in child.children):
            warnings.append(f"line {child.line}: '{content}' has no classification tag")
            out.append({"tag": "", "title": content, "group": group, "area": " > ".join(trail),
                        "line": child.line})
            continue
        collect_cases(child, group, trail + [content], out, warnings)


def parse_mindmap(source):
    """Mindmap text -> (model, errors, warnings)."""
    root, errors = parse_tree(source)
    warnings = []
    if errors:
        return None, errors, warnings
    m = ID_RE.match(root.text)
    req_id, title = (m.group(1), m.group(2).strip()) if m else ("", root.text)
    branches = {}
    for child in root.children:
        name = TOP_LEVEL.get(norm_key(child.text))
        if name and name not in branches:
            branches[name] = child
    cases, non_functional = [], []
    scenarios = branches.get("Scenarios")
    if scenarios is None:
        warnings.append("no Scenarios branch: test cases were searched in the whole mindmap")
        collect_cases(root, "", [], cases, warnings, skip=set(branches.values()))
    else:
        for sub in scenarios.children:
            group = SCENARIO_BRANCHES.get(norm_key(sub.text), sub.text)
            collect_cases(sub, group, [], cases, warnings)
            if group == "Non-functional":
                for item in sub.children:
                    if norm_key(item.text) in EMPTY_NODES:
                        continue
                    text = subtree_text(item)
                    tag = TAG_RE.match(item.text)
                    non_functional.append({
                        "text": tag.group(2).strip() if tag else strip_number(item.text),
                        "performance": bool(PERF_RE.search(text)),
                    })
    for i, case in enumerate(cases, start=1):
        case["case"] = i
    questions = []
    if "Open questions" in branches:
        questions = [strip_number(c.text) for c in branches["Open questions"].children
                     if norm_key(c.text) not in EMPTY_NODES]
    if not cases:
        warnings.append("no test cases found in the mindmap")
    model = {
        "id": req_id, "title": title, "root": root.text,
        "cases": [{k: c[k] for k in ("case", "tag", "title", "group", "area", "line")} for c in cases],
        "open_questions": questions,
        "non_functional": non_functional,
        "perf_applicable": any(n["performance"] for n in non_functional),
    }
    return model, [], warnings


def read_mindmap(path):
    if path.suffix.lower() != ".txt":
        raise UsageError(f"{path.name}: read the mindmap's .txt file (test-strategy-mindmap writes it "
                         "next to the .html and .mm)")
    try:
        return parse_mindmap(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as e:
        raise UsageError(f"cannot read {path}: {e}")


# ---------- automated results (test-results/1) ----------

def validate_results(data):
    errors = []
    if not isinstance(data, dict) or data.get("schema") != RESULTS_SCHEMA:
        return [f"not a results file (expected \"schema\": \"{RESULTS_SCHEMA}\"; make it with parse_results.py)"]
    runs = data.get("runs")
    if not isinstance(runs, list):
        return ["runs must be a list"]
    for i, run in enumerate(runs):
        if not isinstance(run, dict) or not isinstance(run.get("tests"), list):
            errors.append(f"runs[{i}] needs a tests list")
            continue
        for j, t in enumerate(run["tests"]):
            if not isinstance(t, dict) or not is_text(t.get("id")):
                errors.append(f"runs[{i}].tests[{j}] needs an id")
            elif t.get("outcome") not in OUTCOMES:
                errors.append(f"runs[{i}].tests[{j}] has outcome {t.get('outcome')!r}; expected one of {list(OUTCOMES)}")
    return errors


def base_of(test):
    """The test id without its ' [project]' suffix."""
    tid = test.get("id", "")
    project = test.get("project")
    if is_text(project):
        suffix = f" [{project}]"
        if tid.endswith(suffix):
            return tid[: -len(suffix)]
    return tid


def index_runs(runs):
    out = []
    for run in runs:
        by = {}
        for t in run.get("tests", []):
            for key in {t["id"], base_of(t)}:
                by.setdefault(key, []).append(t)
        out.append(by)
    return out


def run_info(run):
    if run is None:
        return None
    return {"label": run.get("label") or "unlabelled run", "source": run.get("source") or "local",
            "started_at": run.get("started_at")}


def latest(runs, index, tid, ci_only):
    """(outcome, run) of tid in the newest run that has it; ci_only looks at CI runs only.

    Without ci_only a run where the test was only skipped is passed over for an older run where it
    executed; with ci_only the newest CI run counts as it is (a skip there is not a pass)."""
    fallback = (None, None)
    for i in range(len(runs) - 1, -1, -1):
        run = runs[i]
        if ci_only and run.get("source") != "ci":
            continue
        hits = index[i].get(tid)
        if not hits:
            continue
        outcomes = [h.get("outcome") for h in hits]
        if not ci_only and all(o == "skipped" for o in outcomes):
            if fallback[0] is None:
                fallback = ("skipped", run)
            continue
        return worst(outcomes), run
    return fallback


# ---------- suggestions ----------

def stem(word):
    """Light suffix stripping, enough for 'reserves', 'reserved' and 'reservation' to meet."""
    if len(word) > 4 and word.endswith(("ies", "ied")):
        return word[:-3] + "y"
    if word.endswith("ations") and len(word) > 8:
        word = word[:-6]
    elif word.endswith("ation") and len(word) > 7:
        word = word[:-5]
    elif word.endswith("ing") and len(word) - 3 >= 3:
        word = word[:-3]
    elif word.endswith("ed") and len(word) - 2 >= 3:
        word = word[:-2]
    elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        word = word[:-1]
    if word.endswith("e") and len(word) > 4:
        word = word[:-1]
    return word


def tokens(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", str(text).lower()):
        if w in STOP_WORDS or (w.isdigit() and len(w) < 2):
            continue
        out.append(stem(w))
    return out


def layer_of(test):
    hay = " ".join(str(test.get(k) or "") for k in ("file", "project", "id")).lower()
    parts = set(re.split(r"[^a-z0-9]+", hay))
    if "api" in parts:
        return "API"
    if parts & {"e2e", "ui", "cypress", "playwright", "selenium", "browser"}:
        return "E2E"
    return None


def suggest(mindmap, runs, tags, top):
    units = {}
    for run in runs:
        for t in run.get("tests", []):
            base = base_of(t)
            unit = units.setdefault(base, {"test": base, "projects": set(), "record": t})
            unit["record"] = t
            if is_text(t.get("project")):
                unit["projects"].add(t["project"])
    prepared = []
    for base in sorted(units):
        rec = units[base]["record"]
        title_tokens = tokens(rec.get("full_title") or rec.get("title") or base)
        context = set(title_tokens) | set(tokens(re.sub(r"\.[a-z]+$", "", str(rec.get("file") or ""))))
        prepared.append((base, sorted(units[base]["projects"]), set(title_tokens), context, layer_of(rec)))
    out, unmatched = [], []
    for case in mindmap["cases"]:
        if case["tag"] not in tags:
            continue
        a = set(tokens(case["title"]))
        area = set(tokens(case["area"]))
        scored = []
        for base, projects, b, context, layer in prepared:
            if not a or not b:
                continue
            shared = a & b
            if not shared:
                continue
            score = 0.6 * len(shared) / len(a) + 0.4 * len(shared) / len(a | b)
            if area and area & context:
                score += 0.1
            if layer:  # an [API] case is rarely proven by a browser spec, and the other way round
                score += 0.1 if layer == case["tag"] else -0.15
            score = round(max(0.0, min(1.0, score)), 3)
            if score >= SUGGEST_MIN:
                scored.append({"test": base, "projects": projects, "score": score, "shared": sorted(shared)})
        scored.sort(key=lambda s: (-s["score"], s["test"]))
        entry = {"case": case["case"], "tag": case["tag"], "title": case["title"], "area": case["area"],
                 "candidates": scored[:top]}
        out.append(entry)
        if not scored:
            unmatched.append(case["case"])
    return {"ok": True, "cases": out, "no_candidate": unmatched, "tests_considered": len(prepared)}


# ---------- validating and normalising the evidence ----------

def normalize_settings(raw, errors):
    raw = raw if isinstance(raw, dict) else {}
    blocking = raw.get("blocking_severities", ["Critical", "Major"])
    if not isinstance(blocking, list) or not blocking or not all(is_text(b) for b in blocking):
        errors.append("settings.blocking_severities must be a non-empty list of severity names")
        blocking = ["Critical", "Major"]
    age = raw.get("max_evidence_age_days", 14)
    if not isinstance(age, int) or isinstance(age, bool) or age < 1:
        errors.append("settings.max_evidence_age_days must be a whole number of days, at least 1")
        age = 14
    include = raw.get("include_tags", list(DEFAULT_INCLUDE))
    if not isinstance(include, list) or not include or any(t not in TAGS for t in include):
        errors.append(f"settings.include_tags must be a non-empty list of {list(TAGS)}")
        include = list(DEFAULT_INCLUDE)
    return {"blocking_severities": [b.strip() for b in blocking], "max_evidence_age_days": age,
            "include_tags": list(include)}


def normalize_dod(raw, errors):
    if raw is None:
        return [{"id": k, "text": BUILTIN[k], "check": k} for k in BUILTIN]
    if not isinstance(raw, list) or not raw:
        errors.append("dod must be a non-empty list of checklist items")
        return [{"id": k, "text": BUILTIN[k], "check": k} for k in BUILTIN]
    out, seen = [], set()
    for i, item in enumerate(raw):
        if isinstance(item, str):
            item = {"id": item}
        if not isinstance(item, dict) or not is_text(item.get("id")):
            errors.append(f"dod[{i}] needs an id")
            continue
        iid = item["id"].strip()
        if iid in seen:
            errors.append(f"dod[{i}]: '{iid}' is listed twice")
            continue
        seen.add(iid)
        check = item.get("check") or (iid if iid in BUILTIN else None)
        if check is None:
            errors.append(f"dod[{i}]: '{iid}' is not a built-in check; give check: manual and its text")
            continue
        if check != "manual" and check not in BUILTIN:
            errors.append(f"dod[{i}]: unknown check '{check}'; use a built-in id {list(BUILTIN)} or manual")
            continue
        text = item.get("text") or (BUILTIN.get(check) if check != "manual" else None)
        if not is_text(text):
            errors.append(f"dod[{i}]: the manual item '{iid}' needs its text")
            continue
        out.append({"id": iid, "text": text.strip(), "check": check})
    return out


def normalize_trace(raw, case_numbers, where, errors, warnings, review):
    if raw is None:
        return None
    if not isinstance(raw, list):
        errors.append(f"{where}: trace must be a list")
        return None
    out = {}
    for i, e in enumerate(raw):
        at = f"{where}: trace[{i}]"
        if not isinstance(e, dict):
            errors.append(f"{at} must be an object")
            continue
        n = e.get("case")
        if not isinstance(n, int) or isinstance(n, bool) or n not in case_numbers:
            errors.append(f"{at}: case {n!r} is not a case number of the mindmap")
            continue
        tests = e.get("tests")
        if tests is not None and (not isinstance(tests, list) or not all(is_text(t) for t in tests)):
            errors.append(f"{at}: tests must be a list of test ids")
            continue
        tests = [t.strip() for t in (tests or [])]
        reason = e.get("not_automated")
        if tests and reason:
            errors.append(f"{at}: give tests or not_automated, not both")
            continue
        if not tests and not is_text(reason):
            errors.append(f"{at}: needs tests, or a not_automated reason")
            continue
        conf = e.get("confidence")
        if conf is not None and conf not in CONFIDENCE:
            errors.append(f"{at}: confidence must be one of {list(CONFIDENCE)}")
            continue
        if tests and conf is None:
            warnings.append(f"{at}: case #{n} has no confidence; set high, medium or low")
        if tests and not is_text(e.get("basis")):
            warnings.append(f"{at}: case #{n} has no basis; say how the match was confirmed")
        if n in out:
            warnings.append(f"{at}: case #{n} is traced more than once; the entries were merged")
        entry = out.setdefault(n, {"tests": [], "not_automated": None, "basis": [], "confidence": None, "bug": None})
        for t in tests:
            if t not in entry["tests"]:
                entry["tests"].append(t)
        if is_text(reason):
            entry["not_automated"] = reason.strip()
        if is_text(e.get("basis")):
            entry["basis"].append(e["basis"].strip())
        if conf:
            rank = {"low": 0, "medium": 1, "high": 2}
            if entry["confidence"] is None or rank[conf] < rank[entry["confidence"]]:
                entry["confidence"] = conf
        if is_text(e.get("bug")):
            entry["bug"] = e["bug"].strip()
    for n, entry in sorted(out.items()):
        if entry["tests"] and entry["not_automated"]:
            errors.append(f"{where}: case #{n} has both tests and a not_automated reason")
        # One line per case, after merging: a merged case keeps its lowest confidence.
        if entry["tests"] and entry["confidence"] in ("medium", "low"):
            review.append(f"{where}: case #{n} is mapped to its tests with {entry['confidence']} confidence"
                          + (f": {'; '.join(entry['basis'])}" if entry["basis"] else ""))
    return out


def normalize_manual(raw, cases, where, errors, warnings, review):
    if raw is None:
        return None
    if not isinstance(raw, list):
        errors.append(f"{where}: manual_results must be a list")
        return None
    by_title = {}
    for c in cases:
        by_title.setdefault(norm_title(c["title"]), []).append(c["case"])
    numbers = {c["case"] for c in cases}
    out = {}
    for i, e in enumerate(raw):
        at = f"{where}: manual_results[{i}]"
        if not isinstance(e, dict):
            errors.append(f"{at} must be an object")
            continue
        n = e.get("case")
        if n is not None:
            if not isinstance(n, int) or isinstance(n, bool) or n not in numbers:
                errors.append(f"{at}: case {n!r} is not a case number of the mindmap")
                continue
        elif is_text(e.get("title")):
            hits = by_title.get(norm_title(e["title"]))
            if not hits:
                warnings.append(f"{at}: no mindmap case has the title '{e['title']}'; the result was left out")
                review.append(f"{where}: manual result '{e['title']}' matches no mindmap case")
                continue
            if len(hits) > 1:
                warnings.append(f"{at}: '{e['title']}' matches cases {case_list(hits)}; #{hits[0]} was used")
            n = hits[0]
        else:
            errors.append(f"{at}: needs case (a number) or title")
            continue
        raw_status = e.get("status")
        status = norm_status(raw_status) if is_text(raw_status) else None
        if status is None:
            warnings.append(f"{at}: unknown status {raw_status!r}; counted as not run")
            review.append(f"{where}: case #{n} has a status the script does not know ({raw_status!r})")
            status = "not_run"
        rec = {"status": status, "raw": raw_status, "date": e.get("date"), "bug": e.get("bug"),
               "source": e.get("source")}
        prev = out.get(n)
        if prev is not None:
            new_day, old_day = parse_day(rec["date"]), parse_day(prev["date"])
            if old_day and new_day and new_day < old_day:
                continue
        out[n] = rec
    return out


def normalize_defects(raw, where, errors, warnings):
    if raw is None:
        return None
    if not isinstance(raw, dict) or not isinstance(raw.get("items"), list):
        errors.append(f"{where}: defects needs an items list (an empty list when the query found nothing)")
        return None
    if not is_text(raw.get("query")):
        warnings.append(f"{where}: defects has no query; record the exact query that was run")
    if not is_text(raw.get("date")):
        warnings.append(f"{where}: defects has no date; record when the query was run")
    items = []
    for i, b in enumerate(raw["items"]):
        at = f"{where}: defects.items[{i}]"
        if not isinstance(b, dict) or b.get("id") in (None, ""):
            errors.append(f"{at} needs an id")
            continue
        state = str(b.get("state", "")).strip().lower()
        if state not in DEFECT_STATES:
            errors.append(f"{at}: state must be open, closed or unfiled, not {b.get('state')!r}")
            continue
        retested = b.get("retested")
        if retested is not None and not isinstance(retested, bool):
            errors.append(f"{at}: retested must be true, false or left out")
            continue
        url = b.get("url") if is_text(b.get("url")) and re.match(r"^https?://", b["url"]) else None
        items.append({"id": str(b["id"]).strip(), "title": str(b.get("title") or "").strip(), "url": url,
                      "state": state, "severity": b["severity"].strip() if is_text(b.get("severity")) else None,
                      "retested": retested, "date": b.get("date")})
    return {"query": raw.get("query"), "source": raw.get("source"), "date": raw.get("date"), "items": items}


def normalize_verdicts(raw, where, kind, allowed, errors, warnings, case_numbers=None):
    """Perf or coverage entries. A perf entry may list the cases it measured: case_numbers holds the
    mindmap's case numbers, None when there is no mindmap."""
    entries = raw if isinstance(raw, list) else [raw]
    out = []
    for i, p in enumerate(entries):
        at = f"{where}: {kind}" + (f"[{i}]" if isinstance(raw, list) else "")
        if not isinstance(p, dict):
            errors.append(f"{at} must be an object")
            continue
        verdict = str(p.get("verdict", "")).strip().lower()
        if verdict not in allowed:
            errors.append(f"{at}: verdict must be one of {list(allowed)}, as the report states it")
            continue
        if not is_text(p.get("report")):
            errors.append(f"{at}: needs the report it was read from")
            continue
        cases = p.get("cases") if kind == "perf" else None
        if cases is not None:
            if not isinstance(cases, list) or not cases or \
                    not all(isinstance(n, int) and not isinstance(n, bool) for n in cases):
                errors.append(f"{at}: cases must be a list of the case numbers the report measured")
                continue
            if case_numbers is None:
                errors.append(f"{at}: cases need the mindmap, which gives the case numbers")
                continue
            bad = [n for n in cases if n not in case_numbers]
            if bad:
                errors.append(f"{at}: case {bad[0]!r} is not a case number of the mindmap")
                continue
        if not is_text(p.get("date")):
            warnings.append(f"{at}: no date; its age cannot be checked")
        if kind == "perf" and not is_text(p.get("headline")):
            warnings.append(f"{at}: no headline; quote the report's own headline")
        item = dict(p)
        item["verdict"] = verdict
        if kind == "perf":
            item["cases"] = sorted(set(cases or []))
        out.append(item)
    return out


# ---------- the checks ----------

def result(status, reason, details=None, evidence=None):
    return {"status": status, "reason": reason, "details": details or [], "evidence": evidence or []}


def ev(label, detail="", date=None, stale_ok=True):
    return {"label": label, "detail": detail, "date": date, "can_stale": stale_ok}


class Requirement:
    """Everything known about one requirement, and the checks computed from it."""

    def __init__(self, raw, settings, root, where, errors, warnings, review):
        self.raw, self.settings, self.where = raw, settings, where
        self.applicability = {}
        self.errors, self.warnings, self.review = errors, warnings, review
        self.mindmap, self.mindmap_path = None, raw.get("mindmap")
        self.runs, self.index, self.results_path = None, None, raw.get("results")
        if is_text(self.mindmap_path):
            try:
                model, errs, warns = read_mindmap(resolve(root, self.mindmap_path))
            except UsageError as e:
                errors.append(f"{where}: {e}")
                model, errs, warns = None, [], []
            errors.extend(f"{where}: mindmap {e}" for e in errs)
            warnings.extend(f"{where}: mindmap {w}" for w in warns)
            self.mindmap = model
        elif self.mindmap_path is not None:
            errors.append(f"{where}: mindmap must be a path to the mindmap .txt")
        if is_text(self.results_path):
            path = resolve(root, self.results_path)
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
                errors.append(f"{where}: cannot read the results {path}: {e}")
                data = None
            if data is not None:
                errs = validate_results(data)
                errors.extend(f"{where}: results {e}" for e in errs)
                if not errs:
                    self.runs = data["runs"]
                    self.index = index_runs(self.runs)
        elif self.results_path is not None:
            errors.append(f"{where}: results must be a path to a runs.json made by parse_results.py")
        self.cases = self.mindmap["cases"] if self.mindmap else []
        numbers = {c["case"] for c in self.cases}
        if raw.get("trace") is not None and not self.mindmap:
            errors.append(f"{where}: trace needs the mindmap, which gives the case numbers")
        self.trace = normalize_trace(raw.get("trace"), numbers, where, errors, warnings, review) if self.mindmap else None
        if raw.get("manual_results") is not None and not self.mindmap:
            errors.append(f"{where}: manual_results need the mindmap, which gives the cases")
        self.manual = normalize_manual(raw.get("manual_results"), self.cases, where, errors, warnings, review) if self.mindmap else None
        self.defects = normalize_defects(raw.get("defects"), where, errors, warnings)
        self.perf = normalize_verdicts(raw["perf"], where, "perf", ("pass", "warn", "fail"), errors, warnings,
                                       numbers if self.mindmap else None) \
            if raw.get("perf") is not None else None
        cov = []
        if isinstance(raw.get("coverage"), list):
            errors.append(f"{where}: coverage must be one object (the coverage report that decides the item)")
        elif raw.get("coverage") is not None:
            cov = normalize_verdicts(raw["coverage"], where, "coverage", ("pass", "fail"), errors, warnings)
        self.coverage = cov[0] if cov else None
        self.signoff = raw.get("signoff")
        if self.signoff is not None and (not isinstance(self.signoff, dict) or not is_text(self.signoff.get("by"))
                                         or not is_text(self.signoff.get("date"))):
            errors.append(f"{where}: signoff needs by and date (and a link when there is one)")
            self.signoff = None
        self.rows = self.build_rows()

    # -- the traceability matrix --
    def build_rows(self):
        include = set(self.settings["include_tags"])
        rows, found_any, unknown = [], False, []
        for case in self.cases:
            tr = (self.trace or {}).get(case["case"])
            tests = []
            for tid in (tr["tests"] if tr else []):
                lo, lrun, co, crun, found = None, None, None, None, False
                if self.runs is not None:
                    found = any(tid in ix for ix in self.index)
                    lo, lrun = latest(self.runs, self.index, tid, False)
                    co, crun = latest(self.runs, self.index, tid, True)
                    if found:
                        found_any = True
                    else:
                        unknown.append(tid)
                tests.append({"id": tid, "found": found, "latest": lo, "latest_run": run_info(lrun),
                              "ci": co, "ci_run": run_info(crun)})
            m = (self.manual or {}).get(case["case"])
            bugs = []
            for b in ((m or {}).get("bug"), (tr or {}).get("bug")):
                if is_text(b) and b.strip() not in bugs:
                    bugs.append(b.strip())
            automated = worst([t["latest"] for t in tests])
            # A performance report that lists the case: its verdict is the case's result.
            perf = [{"tool": p.get("tool"), "report": p["report"], "date": p.get("date"), "verdict": p["verdict"]}
                    for p in (self.perf or []) if case["case"] in p["cases"]]
            rows.append({
                **case,
                "in_scope": case["tag"] in include or case["tag"] == "",
                "tests": tests,
                "not_automated": tr["not_automated"] if tr else None,
                "confidence": tr["confidence"] if tr else None,
                "basis": tr["basis"] if tr and tr["tests"] else [],
                "automated": automated,
                "ci": worst([t["ci"] for t in tests]),
                "manual": m["status"] if m else None,
                "manual_raw": m["raw"] if m else None,
                "manual_date": m["date"] if m else None,
                "manual_source": m["source"] if m else None,
                "perf": perf,
                "bugs": bugs,
                "recorded": bool((m and m["status"] in RECORDED_MANUAL) or automated in RECORDED_AUTO or perf),
            })
        if unknown and self.runs is not None:
            if not found_any:
                self.errors.append(f"{self.where}: no traced test id matches the results; copy the ids from "
                                   f"the runs file (with or without the ' [project]' suffix)")
            else:
                for tid in unknown:
                    self.warnings.append(f"{self.where}: traced test not found in the results: {tid}")
        return rows

    def runs_evidence(self, key):
        """Evidence lines for the runs the statuses were taken from (key: latest_run or ci_run)."""
        seen, out = set(), []
        for r in self.rows:
            for t in r["tests"]:
                info = t[key]
                if info and (info["label"], info["started_at"]) not in seen:
                    seen.add((info["label"], info["started_at"]))
                    out.append(ev(f"Automated results: {info['label']}", f"{info['source']} run", info["started_at"]))
        return out

    def all_runs_evidence(self):
        return [ev(f"Automated results: {r.get('label') or 'unlabelled run'}",
                   f"{r.get('source') or 'local'} run, {plural(len(r.get('tests', [])), 'test')}", r.get("started_at"))
                for r in self.runs or []]

    def manual_evidence(self):
        if not self.manual:
            return []
        sources = sorted({str(r["source"]) for r in self.manual.values() if is_text(r.get("source"))})
        days = sorted(d for d in (parse_day(r["date"]) for r in self.manual.values()) if d)
        return [ev("Manual results", (", ".join(sources) or "source not recorded") +
                   f" ({plural(len(self.manual), 'case')})", days[0].isoformat() if days else None)]

    def perf_case_evidence(self):
        """Evidence lines for the performance reports that give cases their result."""
        return [ev(f"{p.get('tool') or 'performance report'}: {p['report']}", f"result of {case_list(p['cases'])}",
                   p.get("date")) for p in self.perf or [] if p["cases"]]

    # -- built-in checks --
    def check(self, check_id, item_id):
        return getattr(self, "check_" + check_id.replace("-", "_"))(item_id)

    def check_cases_executed(self, _):
        if self.mindmap is None:
            return result("no_evidence", "no mindmap, so the test cases are unknown")
        scope = [r for r in self.rows if r["in_scope"]]
        if not scope:
            return result("not_applicable", "the mindmap has no test case in scope")
        evidence = self.manual_evidence() + self.runs_evidence("latest_run") + self.perf_case_evidence()
        if not self.manual and not any(r["automated"] or r["perf"] for r in self.rows):
            return result("no_evidence", "no manual, automated or performance results were found", evidence=evidence)
        missing = [r["case"] for r in scope if not r["recorded"]]
        if missing:
            return result("not_met", f"{len(scope) - len(missing)} of {plural(len(scope), 'case')} in scope have "
                          f"a recorded result; no result for {case_list(missing)}", evidence=evidence)
        return result("met", f"all {plural(len(scope), 'case')} in scope have a recorded result", evidence=evidence)

    def check_automation_traced(self, _):
        if self.mindmap is None:
            return result("no_evidence", "no mindmap, so the [E2E] and [API] cases are unknown")
        targets = [r for r in self.rows if r["tag"] in TRACE_TAGS]
        if not targets:
            return result("not_applicable", "the mindmap has no [E2E] or [API] case")
        if self.trace is None:
            return result("no_evidence", "no traceability was recorded between the cases and the automated tests")
        missing = [r["case"] for r in targets if not r["tests"] and not r["not_automated"]]
        listed = [r for r in targets if r["not_automated"]]
        details = [f"#{r['case']} not automated: {r['not_automated']}" for r in listed]
        evidence = [ev("Traceability", f"{plural(len(self.trace), 'case')} mapped", None, stale_ok=False)]
        if missing:
            return result("not_met", f"{len(missing)} of {len(targets)} [E2E] and [API] cases are neither automated "
                          f"nor listed as not automated: {case_list(missing)}", details, evidence)
        automated = len(targets) - len(listed)
        return result("met", f"{automated} of {len(targets)} [E2E] and [API] cases are automated; "
                      f"{len(listed)} listed as not automated with a reason", details, evidence)

    def check_specs_green(self, _):
        traced = {}
        for r in self.rows:
            for t in r["tests"]:
                traced.setdefault(t["id"], t)
        if not traced:
            if self.trace is None:
                if self.mindmap is not None and not any(r["tag"] in TRACE_TAGS for r in self.rows):
                    return result("not_applicable", "the mindmap has no [E2E] or [API] case")
                return result("no_evidence", "no traceability, so the specs of this requirement are unknown")
            return result("not_applicable", "no automated test is traced to this requirement")
        if self.runs is None:
            return result("no_evidence", "no automated results were given")
        ci = [r for r in self.runs if r.get("source") == "ci"]
        if not ci:
            labels = ", ".join(str(r.get("label") or "unlabelled") for r in self.runs)
            return result("no_evidence", f"no CI results: only local runs ({labels})", evidence=self.all_runs_evidence())
        evidence = self.runs_evidence("ci_run")
        bad, unseen = [], []
        for tid, t in sorted(traced.items()):
            if t["ci"] is None:
                unseen.append(tid)
            elif t["ci"] != "passed":
                word = {"flaky": "passed only on retry"}.get(t["ci"], t["ci"])
                bad.append(f"{tid}: {word} in {t['ci_run']['label']}")
        if bad:
            return result("not_met", f"{plural(len(bad), 'traced test')} did not pass in the latest CI run that has "
                          f"{'it' if len(bad) == 1 else 'them'}", bad, evidence)
        if unseen:
            return result("no_evidence", f"{plural(len(unseen), 'traced test')} {'is' if len(unseen) == 1 else 'are'} "
                          f"in no CI run", unseen, evidence)
        return result("met", f"all {plural(len(traced), 'traced test')} passed in the latest CI run that has them",
                      evidence=evidence)

    def check_defects_closed(self, _):
        if self.defects is None:
            return result("no_evidence", "no defect list from the tracker")
        d = self.defects
        evidence = [ev(f"Defects: {d.get('source') or 'source not recorded'}", d.get("query") or "", d.get("date"))]
        blocking = {s.lower() for s in self.settings["blocking_severities"]}

        def is_blocking(b):
            return b["severity"] is not None and b["severity"].lower() in blocking

        known = {b["id"] for b in d["items"]}
        for r in self.rows:
            for bug in r["bugs"]:
                if bug not in known:
                    self.warnings.append(f"{self.where}: bug {bug} linked from case #{r['case']} is not in the defect list")
        problems, unknowns, notes = [], [], []
        for b in d["items"]:
            label = f"{b['id']} ({b['severity'] or 'severity unknown'})"
            if b["state"] == "unfiled":
                # Not in the tracker, so nothing there says it was closed: only a recorded re-test of
                # its fix counts it as fixed. Until then it counts like an open bug.
                if b["retested"] is True:
                    notes.append(f"not filed in the tracker, its fix re-tested: {label}")
                elif is_blocking(b):
                    problems.append(f"not filed in the tracker, at a blocking severity, with no re-tested fix "
                                    f"on record: {label}")
                elif b["severity"] is None:
                    unknowns.append(f"not filed in the tracker, with no known severity: {b['id']}")
                    self.review.append(f"{self.where}: bug {b['id']} has no known severity")
                else:
                    notes.append(f"not filed in the tracker, not blocking: {label}")
            elif b["state"] == "open":
                if is_blocking(b):
                    problems.append(f"open at a blocking severity: {label}")
                elif b["severity"] is None:
                    unknowns.append(f"open with no known severity: {b['id']}")
                    self.review.append(f"{self.where}: bug {b['id']} has no known severity")
                else:
                    notes.append(f"open, not blocking: {label}")
            else:
                if is_blocking(b) or b["severity"] is None:
                    if b["retested"] is False:
                        problems.append(f"closed but not re-tested: {label}")
                    elif b["retested"] is None:
                        unknowns.append(f"closed, re-test not recorded: {label}")
        failed = [r["case"] for r in self.rows if (r["manual"] == "failed" or r["automated"] == "failed") and not r["bugs"]]
        if failed:
            problems.append(f"failed with no linked bug: {case_list(failed)}")
        # The reason names up to three entries; details list the rest, never the same lines twice.
        if problems:
            details = (problems if len(problems) > 3 else []) + unknowns + notes
            return result("not_met", short_list(problems, 3), details, evidence)
        if unknowns:
            details = (unknowns if len(unknowns) > 3 else []) + notes
            return result("no_evidence", short_list(unknowns, 3), details, evidence)
        if not d["items"]:
            return result("met", "the tracker query found no bug for this requirement, and no case failed without one",
                          notes, evidence)
        sev = ", ".join(self.settings["blocking_severities"])
        return result("met", f"no open bug at a blocking severity ({sev}); every closed blocking bug was re-tested",
                      notes, evidence)

    def check_perf_checked(self, item_id):
        override = self.applicability.get(item_id)
        applicable = override["applicable"] if override else (self.mindmap["perf_applicable"] if self.mindmap else None)
        if applicable is False:
            reason = override["reason"] if override else "the mindmap's Non-functional branch has no performance item"
            return result("not_applicable", reason)
        evidence = [ev(f"{p.get('tool') or 'performance report'}: {p['report']}", p.get("headline") or "",
                       p.get("date")) for p in (self.perf or [])]
        if not self.perf:
            if applicable is None:
                return result("no_evidence", "no mindmap to tell whether performance applies, and no performance report")
            return result("no_evidence", "the mindmap has a performance item, but no performance report was found")
        fails = [p for p in self.perf if p["verdict"] == "fail"]
        warns = [p for p in self.perf if p["verdict"] == "warn"]
        quote = lambda p: f"{p.get('tool') or p['report']}: {p.get('headline') or p['verdict']}"  # noqa: E731
        if fails:
            return result("not_met", "failed: " + short_list([quote(p) for p in fails], 2),
                          [quote(p) for p in self.perf], evidence)
        reason = "every performance report passed" if not warns else "passed with warnings: " + short_list(
            [quote(p) for p in warns], 2)
        return result("met", reason, [quote(p) for p in self.perf], evidence)

    def check_coverage_threshold(self, _):
        c = self.coverage
        if c is None:
            return result("no_evidence", "no coverage report")
        evidence = [ev(f"Coverage: {c['report']}", c.get("detail") or "", c.get("date"))]
        if c["verdict"] == "fail":
            return result("not_met", "the coverage report says the threshold is not met" +
                          (f": {c['detail']}" if is_text(c.get("detail")) else ""), evidence=evidence)
        return result("met", c.get("detail") if is_text(c.get("detail")) else "the coverage report says the threshold is met",
                      evidence=evidence)

    def check_open_questions(self, _):
        if self.mindmap is None:
            return result("no_evidence", "no mindmap")
        evidence = [ev("Mindmap", str(self.mindmap_path), None, stale_ok=False)]
        questions = self.mindmap["open_questions"]
        if questions:
            return result("not_met", f"the mindmap still lists {plural(len(questions), 'open question')}",
                          questions, evidence)
        return result("met", "the mindmap has no open question left", evidence=evidence)

    def check_signoff(self, _):
        s = self.signoff
        if not s:
            return result("no_evidence", "no sign-off was recorded")
        detail = f"{s['by']}" + (f", {s['link']}" if is_text(s.get("link")) else "")
        return result("met", f"signed off by {s['by']} on {s['date']}",
                      evidence=[ev("Sign-off", detail, s["date"], stale_ok=False)])

    def check_manual(self, item_id):
        entry = (self.raw.get("manual_items") or {}).get(item_id)
        if not entry:
            return result("no_evidence", "not confirmed yet")
        detail = ", ".join(str(entry[k]) for k in ("by", "link") if is_text(entry.get(k)))
        evidence = [ev("Confirmed by the team", detail, entry.get("date"))]
        note = entry.get("note") if is_text(entry.get("note")) else ""
        if entry["status"] == "met":
            return result("met", note or f"confirmed by {entry['by']} on {entry['date']}", evidence=evidence)
        return result("not_met", note or f"reported not met by {entry['by']} on {entry['date']}", evidence=evidence)


def validate_manual_items(raw, dod, where, errors, warnings):
    if raw is None:
        return
    if not isinstance(raw, dict):
        errors.append(f"{where}: manual_items must be an object keyed by checklist item id")
        return
    manual_ids = {i["id"] for i in dod if i["check"] == "manual"}
    for key, entry in raw.items():
        if key not in manual_ids:
            warnings.append(f"{where}: manual_items has '{key}', which is not a manual item of the checklist; ignored")
            continue
        if not isinstance(entry, dict) or entry.get("status") not in ("met", "not_met") \
                or not is_text(entry.get("by")) or not is_text(entry.get("date")):
            errors.append(f"{where}: manual_items.{key} needs status (met or not_met), by and date")


def normalize_applicability(raw, dod, where, errors):
    out = {}
    if raw is None:
        return out
    if not isinstance(raw, dict):
        errors.append(f"{where}: applicability must be an object keyed by checklist item id")
        return out
    ids = {i["id"] for i in dod}
    for key, entry in raw.items():
        if key not in ids:
            errors.append(f"{where}: applicability names '{key}', which is not in the checklist")
            continue
        if not isinstance(entry, dict) or not isinstance(entry.get("applicable"), bool):
            errors.append(f"{where}: applicability.{key} needs applicable: true or false")
            continue
        if entry["applicable"] is False and not is_text(entry.get("reason")):
            errors.append(f"{where}: applicability.{key} needs the reason it does not apply")
            continue
        out[key] = {"applicable": entry["applicable"], "reason": (entry.get("reason") or "").strip()}
    return out


def normalize_waivers(raw, dod, where, errors):
    out = {}
    if raw is None:
        return out
    if not isinstance(raw, list):
        errors.append(f"{where}: waivers must be a list")
        return out
    ids = {i["id"] for i in dod}
    for i, w in enumerate(raw):
        at = f"{where}: waivers[{i}]"
        if not isinstance(w, dict) or w.get("item") not in ids:
            errors.append(f"{at}: item must be the id of a checklist item")
            continue
        missing = [k for k in ("reason", "approved_by", "date") if not is_text(w.get(k))]
        if missing:
            errors.append(f"{at}: needs {', '.join(missing)}")
            continue
        if w["item"] in out:
            errors.append(f"{at}: '{w['item']}' is waived twice")
            continue
        out[w["item"]] = {k: w[k].strip() for k in ("item", "reason", "approved_by", "date")}
    return out


# ---------- building the model ----------

def evaluate(req, dod, applicability, waivers, settings, ref_day):
    req.applicability = applicability
    items, stale = [], []
    for n, item in enumerate(dod, start=1):
        override = applicability.get(item["id"])
        if override and override["applicable"] is False and item["check"] != "perf-checked":
            res = result("not_applicable", override["reason"])
        elif item["check"] == "manual":
            res = req.check_manual(item["id"])
        else:
            res = req.check(item["check"], item["id"])
        for e in res["evidence"]:
            day = parse_day(e["date"]) if e["date"] else None
            age = (ref_day - day).days if day else None
            e["age_days"] = age
            e["stale"] = bool(e.pop("can_stale") and age is not None and age > settings["max_evidence_age_days"])
            # Several items can cite the same report or run: list it once.
            line = f"{e['label']} ({e['date']}, {age} days old)"
            if e["stale"] and line not in stale:
                stale.append(line)
        status, underlying = res["status"], None
        waiver = waivers.get(item["id"])
        if waiver:
            if status in ("met", "not_applicable"):
                req.warnings.append(f"{req.where}: '{item['id']}' is {STATUS_LABEL[status].lower()}, "
                                    f"so its waiver was not applied")
                waiver = None
            else:
                underlying, status = status, "waived"
        items.append({
            "n": n, "id": item["id"], "text": item["text"], "check": item["check"],
            "group": "dor" if item["check"] in FROM_DOR else "dod",
            "status": status, "underlying": underlying, "reason": res["reason"], "details": res["details"],
            "evidence": res["evidence"], "waiver": waiver,
        })
    return items, stale


def requirement_verdict(items):
    statuses = {i["status"] for i in items}
    if "not_met" in statuses:
        return "not_ready"
    if "no_evidence" in statuses:
        return "incomplete"
    return "ready"


def requirement_model(raw, req, items, stale, waivers, where):
    counts = {s: sum(1 for i in items if i["status"] == s) for s in STATUS_LABEL}
    verdict = requirement_verdict(items)
    blockers = [f"{i['text']} — {i['reason']}" for i in items if i["status"] == "not_met"]
    missing = [f"{i['text']} — {i['reason']}" for i in items if i["status"] == "no_evidence"]
    rid = str(raw.get("id") or (req.mindmap or {}).get("id") or "").strip()
    title = str(raw.get("title") or (req.mindmap or {}).get("title") or "").strip()
    applies = len(items) - counts["not_applicable"]
    sentences = [f"{counts['met']} of {plural(applies, 'checklist item')} that apply "
                 f"{'is' if counts['met'] == 1 else 'are'} met"
                 + (f"; {counts['not_met']} not met" if counts["not_met"] else "")
                 + (f"; {counts['no_evidence']} without evidence" if counts["no_evidence"] else "")
                 + (f"; {counts['waived']} waived" if counts["waived"] else "")
                 + (f" ({counts['not_applicable']} {'does' if counts['not_applicable'] == 1 else 'do'} not apply)"
                    if counts["not_applicable"] else "") + "."]
    if blockers:
        sentences.append("What blocks it: " + short_list([i["reason"] for i in items if i["status"] == "not_met"], 3) + ".")
    if missing:
        sentences.append("What is missing: " + short_list([i["reason"] for i in items if i["status"] == "no_evidence"], 3) + ".")
    if stale:
        sentences.append("Some evidence is older than the agreed age: " + short_list(stale, 3) + ".")
    for i in items:
        if i["status"] == "waived":
            w = i["waiver"]
            sentences.append(f"Waived by {w['approved_by']} on {w['date']}: {i['text']} ({w['reason']}).")
    in_scope = [r for r in req.rows if r["in_scope"]]
    case_counts = {
        "total": len(req.rows), "in_scope": len(in_scope),
        "recorded": sum(1 for r in in_scope if r["recorded"]),
        "trace_targets": sum(1 for r in req.rows if r["tag"] in TRACE_TAGS),
        "automated": sum(1 for r in req.rows if r["tests"]),
        "not_automated": sum(1 for r in req.rows if r["not_automated"]),
        "measured": sum(1 for r in req.rows if r["perf"]),
    }
    defects = None
    if req.defects is not None:
        blocking = {s.lower() for s in req.settings["blocking_severities"]}
        defects = dict(req.defects)
        defects["items"] = [dict(b, blocking=bool(b["severity"] and b["severity"].lower() in blocking))
                            for b in req.defects["items"]]
    runs = [{"label": r.get("label"), "source": r.get("source") or "local", "started_at": r.get("started_at"),
             "commit": r.get("commit"), "branch": r.get("branch"), "url": r.get("url"),
             "tests": len(r.get("tests", [])), "errors": len(r.get("errors") or [])} for r in (req.runs or [])]
    return {
        "id": rid, "title": title, "slug": raw.get("slug"),
        "verdict": verdict, "verdict_label": VERDICT_LABEL[verdict],
        "headline": f"{rid or title}: {VERDICT_LABEL[verdict]}",
        "sentences": sentences, "counts": counts, "items": items,
        "blockers": blockers, "missing": missing, "stale": stale,
        "cases": req.rows, "case_counts": case_counts,
        "open_questions": (req.mindmap or {}).get("open_questions", []),
        "defects": defects, "perf": req.perf or [], "coverage": req.coverage, "signoff": req.signoff,
        "waivers": list(waivers.values()),
        # Only the file name of the results: the report needs to know they were given, and their folder
        # is usually a scratch path that can hold the local account name.
        "inputs": {"mindmap": req.mindmap_path, "results": Path(req.results_path).name if req.results_path else None,
                   "runs": runs},
    }


def build(evidence, root="."):
    """Evidence dict -> (model, errors, warnings, review)."""
    errors, warnings, review = [], [], []
    if not isinstance(evidence, dict) or evidence.get("schema") != SCHEMA:
        return None, [f"not an evidence file (expected \"schema\": \"{SCHEMA}\")"], warnings, review
    ref_day = parse_day(evidence.get("generated_at"))
    if ref_day is None:
        errors.append("generated_at must be the date the evidence was collected (YYYY-MM-DD, time optional)")
    scope = evidence.get("scope")
    if scope not in ("requirement", "release"):
        errors.append("scope must be requirement or release")
    reqs = evidence.get("requirements")
    if not isinstance(reqs, list) or not reqs:
        errors.append("requirements must be a non-empty list")
        reqs = []
    if scope == "requirement" and len(reqs) > 1:
        errors.append("scope requirement takes exactly one requirement; use scope release for several")
    release = evidence.get("release")
    if scope == "release" and (not isinstance(release, dict) or not is_text(release.get("name"))):
        errors.append("scope release needs release.name")
    settings = normalize_settings(evidence.get("settings"), errors)
    dod = normalize_dod(evidence.get("dod"), errors)
    if errors:
        return None, errors, warnings, review

    models, seen = [], set()
    for i, raw in enumerate(reqs):
        if not isinstance(raw, dict):
            errors.append(f"requirements[{i}] must be an object")
            continue
        rid = raw.get("id")
        where = f"requirement {rid}" if is_text(rid) else f"requirements[{i}]"
        if not is_text(rid) and not is_text(raw.get("title")):
            errors.append(f"{where}: needs id or title")
            continue
        if is_text(rid):
            if rid in seen:
                errors.append(f"{where}: listed twice")
                continue
            seen.add(rid)
        req = Requirement(raw, settings, root, where, errors, warnings, review)
        validate_manual_items(raw.get("manual_items"), dod, where, errors, warnings)
        applicability = normalize_applicability(raw.get("applicability"), dod, where, errors)
        waivers = normalize_waivers(raw.get("waivers"), dod, where, errors)
        if errors:
            continue
        items, stale = evaluate(req, dod, applicability, waivers, settings, ref_day)
        review.extend(f"{where}: stale evidence: {s}" for s in stale)
        models.append(requirement_model(raw, req, items, stale, waivers, where))
    if errors:
        return None, errors, warnings, review

    verdict = max((m["verdict"] for m in models), key=lambda v: VERDICT_RANK[v])
    if scope == "release":
        title = evidence.get("title") or f"Release {release['name']}"
        by = {v: sum(1 for m in models if m["verdict"] == v) for v in VERDICT_LABEL}
        sentences = [f"{by['not_ready']} of {plural(len(models), 'requirement')} not ready, "
                     f"{by['incomplete']} with incomplete evidence and {by['ready']} ready per the Definition of Done."]
        blockers = [f"{m['id']}: {b}" for m in models for b in
                    [i["reason"] for i in m["items"] if i["status"] == "not_met"]]
        if blockers:
            sentences.append("What blocks it: " + short_list(blockers, 3) + ".")
        missing = [f"{m['id']}: {i['reason']}" for m in models for i in m["items"] if i["status"] == "no_evidence"]
        if missing:
            sentences.append("What is missing: " + short_list(missing, 3) + ".")
        headline = f"{title}: {VERDICT_LABEL[verdict]}"
    else:
        m = models[0]
        title = evidence.get("title") or " - ".join(x for x in (m["id"], m["title"]) if x)
        sentences, headline = m["sentences"], f"{title}: {VERDICT_LABEL[verdict]}"
    model = {
        "schema": "readiness-report/1",
        "title": title, "project": evidence.get("project"), "scope": scope,
        "release": release if scope == "release" else None,
        "generated_at": evidence["generated_at"],
        "verdict": verdict, "verdict_label": VERDICT_LABEL[verdict],
        "headline": headline, "sentences": sentences, "decision_note": DECISION_NOTE,
        "settings": settings, "checklist": dod,
        "status_labels": STATUS_LABEL, "verdict_labels": VERDICT_LABEL,
        "requirements": models,
        "notes": [str(n) for n in evidence.get("notes") or []],
        "warnings": warnings, "review": review,
    }
    return model, [], warnings, review


def summary_of(model):
    return {
        "ok": True, "scope": model["scope"], "title": model["title"],
        "verdict": model["verdict"], "verdict_label": model["verdict_label"], "headline": model["headline"],
        "sentences": model["sentences"],
        "requirements": [{
            "id": m["id"], "verdict": m["verdict"], "counts": m["counts"],
            "items": {i["id"]: i["status"] for i in m["items"]},
            "blockers": m["blockers"], "missing": m["missing"], "stale": m["stale"],
            "cases": m["case_counts"],
        } for m in model["requirements"]],
        "review": model["review"], "warnings": model["warnings"],
    }


# ---------- rendering ----------

def js_literal(value):
    """JSON that is safe to inline inside a <script> element."""
    return (
        json.dumps(value, indent=1, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_html(model, template):
    values = {"{{DATA_JSON}}": js_literal(model), "{{TITLE_TEXT}}": html.escape(model["title"])}
    missing = [k for k in values if k not in template]
    if missing:
        raise ValueError(f"template is missing placeholders: {missing}")
    return re.sub(r"\{\{(DATA_JSON|TITLE_TEXT)\}\}", lambda m: values[m.group(0)], template)


def md(text):
    """Text that is safe inside a Markdown table cell or paragraph."""
    return (str(text).replace("\\", "\\\\").replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")
            .replace("\r", " ").replace("\n", " "))


OUTCOME_LABEL = {"passed": "Passed", "failed": "Failed", "flaky": "Flaky (passed on retry)", "skipped": "Skipped"}
MANUAL_LABEL = {"passed": "Passed", "failed": "Failed", "blocked": "Blocked", "not_run": "Not run",
                "not_applicable": "Not applicable"}
REPORT_LABEL = {"pass": "Pass", "warn": "Warn", "fail": "Fail"}
DEFECT_STATE_LABEL = {"open": "Open", "closed": "Closed", "unfiled": "Not filed"}


def evidence_text(item):
    parts = []
    for e in item["evidence"]:
        text = e["label"] + (f" — {e['detail']}" if e["detail"] else "") + (f" ({e['date']})" if e["date"] else "")
        if e.get("stale"):
            text += f" STALE: {e['age_days']} days old"
        parts.append(text)
    return "; ".join(parts) or "—"


def render_requirement_md(m, out, level):
    h = "#" * level
    out.append("| # | Checklist item | Status | Evidence | Why |")
    out.append("|---|---|---|---|---|")
    for i in m["items"]:
        status = STATUS_LABEL[i["status"]] + (f" (was: {STATUS_LABEL[i['underlying']]})" if i["underlying"] else "")
        why = i["reason"] + (" — " + "; ".join(i["details"]) if i["details"] else "")
        text = i["text"] + (" (Definition of Ready)" if i["group"] == "dor" else "")
        out.append(f"| {i['n']} | {md(text)} | **{status}** | {md(evidence_text(i))} | {md(why)} |")
    out.append("")
    if m["blockers"]:
        out.append(f"{h} Blockers")
        out.append("")
        out.extend(f"- {md(b)}" for b in m["blockers"])
        out.append("")
    if m["missing"]:
        out.append(f"{h} Missing evidence")
        out.append("")
        out.extend(f"- {md(b)}" for b in m["missing"])
        out.append("")
    if m["waivers"]:
        out.append(f"{h} Waivers")
        out.append("")
        out.extend(f"- {md(w['item'])}: {md(w['reason'])} (approved by {md(w['approved_by'])}, {md(w['date'])})"
                   for w in m["waivers"])
        out.append("")
    if m["stale"]:
        out.append(f"{h} Stale evidence")
        out.append("")
        out.extend(f"- {md(s)}" for s in m["stale"])
        out.append("")
    if m["cases"]:
        c = m["case_counts"]
        out.append(f"{h} Traceability")
        out.append("")
        out.append(f"{c['in_scope']} cases in scope, {c['recorded']} with a recorded result; "
                   f"{c['automated']} automated, {c['not_automated']} listed as not automated"
                   + (f", {c['measured']} measured by a performance report" if c["measured"] else "") + ".")
        out.append("")
        has_perf = c["measured"] > 0
        out.append("| Case | Tag | Title | Automated tests | Latest automated | Latest CI | Manual result | "
                   + ("Performance | " if has_perf else "") + "Bugs |")
        out.append("|---|---|---|---|---|---|---|" + ("---|" if has_perf else "") + "---|")
        for r in m["cases"]:
            tests = "; ".join(t["id"] + ("" if t["found"] or not m["inputs"]["results"] else " (not in results)")
                              for t in r["tests"])
            how = ([f"mapping confidence {r['confidence']}"] if r["confidence"] else []) + \
                  ([f"basis: {'; '.join(r['basis'])}"] if r["basis"] else [])
            if tests and how:
                tests += " — " + "; ".join(how)
            if r["not_automated"]:
                tests = f"Not automated: {r['not_automated']}"
            title = r["title"] + ("" if r["in_scope"] else " (out of scope)")
            perf = "; ".join(f"{REPORT_LABEL[p['verdict']]} ({p['tool'] or p['report']}"
                             + (f", {p['date']}" if p["date"] else "") + ")" for p in r["perf"])
            out.append(f"| #{r['case']} | {md(r['tag'] or '—')} | {md(title)} | {md(tests or '—')} | "
                       f"{OUTCOME_LABEL.get(r['automated'], '—')} | {OUTCOME_LABEL.get(r['ci'], '—')} | "
                       f"{MANUAL_LABEL.get(r['manual'], '—')} | " + (f"{md(perf or '—')} | " if has_perf else "")
                       + f"{md(', '.join(r['bugs']) or '—')} |")
        out.append("")
    if m["defects"] is not None:
        out.append(f"{h} Defects")
        out.append("")
        d = m["defects"]
        out.append(f"Query: {md(d.get('query') or 'not recorded')} ({md(d.get('source') or 'source not recorded')}"
                   f"{', ' + md(d['date']) if d.get('date') else ''}).")
        out.append("")
        if d["items"]:
            out.append("| Bug | Title | State | Severity | Blocking | Re-tested |")
            out.append("|---|---|---|---|---|---|")
            for b in d["items"]:
                ident = f"[{md(b['id'])}]({b['url']})" if b["url"] else md(b["id"])
                retest = {True: "Yes", False: "No"}.get(b["retested"], "Not recorded")
                out.append(f"| {ident} | {md(b['title'])} | {DEFECT_STATE_LABEL[b['state']]} | {md(b['severity'] or 'Unknown')} | "
                           f"{'Yes' if b['blocking'] else 'No'} | {retest} |")
        else:
            out.append("The query found no bug.")
        out.append("")
    if m["open_questions"]:
        out.append(f"{h} Open questions in the mindmap")
        out.append("")
        out.extend(f"{n}. {md(q)}" for n, q in enumerate(m["open_questions"], start=1))
        out.append("")


def render_md(model):
    out = [f"# Readiness — {md(model['title'])}", ""]
    meta = [f"Evidence collected {md(model['generated_at'])}"]
    if model.get("project"):
        meta.insert(0, md(model["project"]))
    if model["release"]:
        meta.append(f"release {md(model['release']['name'])}" +
                    (f" planned for {md(model['release']['date'])}" if model["release"].get("date") else ""))
    out.append(f"**{model['verdict_label']}** · " + " · ".join(meta))
    out.append("")
    out.append(" ".join(md(s) for s in model["sentences"]))
    out.append("")
    out.append(f"> {DECISION_NOTE}")
    out.append("")
    if model["scope"] == "release":
        out.append("## Requirements")
        out.append("")
        out.append("| Requirement | Verdict | Met | Not met | No evidence | Waived | First blocker |")
        out.append("|---|---|---|---|---|---|---|")
        for m in model["requirements"]:
            c = m["counts"]
            first = next((i["reason"] for i in m["items"] if i["status"] == "not_met"), "—")
            out.append(f"| {md(m['id'] + ' - ' + m['title'] if m['title'] else m['id'])} | **{m['verdict_label']}** | "
                       f"{c['met']} | {c['not_met']} | {c['no_evidence']} | {c['waived']} | {md(first)} |")
        out.append("")
        for m in model["requirements"]:
            out.append(f"## {md(m['id'])} — {md(m['title'])}: {m['verdict_label']}")
            out.append("")
            out.append(" ".join(md(s) for s in m["sentences"]))
            out.append("")
            render_requirement_md(m, out, 3)
    else:
        out.append("## Checklist")
        out.append("")
        render_requirement_md(model["requirements"][0], out, 2)
    if model["review"] or model["warnings"] or model["notes"]:
        out.append("## Notes")
        out.append("")
        out.extend(f"- {md(n)}" for n in model["notes"])
        out.extend(f"- Review: {md(r)}" for r in model["review"])
        out.extend(f"- Warning: {md(w)}" for w in model["warnings"])
        out.append("")
    out.append("Generated by release-readiness. Every status comes from the evidence listed; missing evidence is "
               "shown as No evidence, never assumed met.")
    return "\n".join(out) + "\n"


# ---------- CLI ----------

def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise UsageError(f"cannot read {path}: {e}")
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"{path} is not valid JSON: {e}")


def fail(errors, code=1):
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    print(json.dumps({"ok": False, "errors": errors}, indent=2, ensure_ascii=False))
    return code


def cmd_cases(args):
    model, errors, warnings = read_mindmap(Path(args.mindmap))
    if errors:
        return fail(errors)
    include = [t.strip() for t in args.include.split(",")] if args.include else list(DEFAULT_INCLUDE)
    bad = [t for t in include if t not in TAGS]
    if bad:
        raise UsageError(f"--include: unknown tags {bad}; use {list(TAGS)}")
    for c in model["cases"]:
        c["in_scope"] = c["tag"] in include or c["tag"] == ""
    by_tag = {t: sum(1 for c in model["cases"] if c["tag"] == t) for t in TAGS}
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps({"ok": True, **model, "by_tag": by_tag, "include": include, "warnings": warnings},
                     indent=2, ensure_ascii=False))
    return 0


def cmd_suggest(args):
    model, errors, warnings = read_mindmap(Path(args.mindmap))
    if errors:
        return fail(errors)
    try:
        data = read_json(args.results)
    except ValueError as e:
        return fail([str(e)])
    errs = validate_results(data)
    if errs:
        return fail(errs)
    tags = [t.strip() for t in args.tags.split(",")] if args.tags else list(TRACE_TAGS)
    bad = [t for t in tags if t not in TAGS]
    if bad:
        raise UsageError(f"--tags: unknown tags {bad}; use {list(TAGS)}")
    out = suggest(model, data["runs"], tags, max(1, args.top))
    out["warnings"] = warnings
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_build(args):
    if not args.check and not args.html and not args.md:
        raise UsageError("nothing to do: give --check, or --html and/or --md")
    try:
        evidence = read_json(args.evidence)
    except ValueError as e:
        return fail([str(e)])
    model, errors, warnings, _ = build(evidence, args.root)
    if errors:
        for w in warnings:
            print(f"warning: {w}", file=sys.stderr)
        return fail(errors)
    summary = summary_of(model)
    if not args.check:
        written = []
        try:
            if args.html:
                template = (Path(__file__).resolve().parent.parent / "assets" / "template.html").read_text(encoding="utf-8")
                page = render_html(model, template)
                Path(args.html).parent.mkdir(parents=True, exist_ok=True)
                Path(args.html).write_text(page, encoding="utf-8")
                written.append(str(args.html))
            if args.md:
                Path(args.md).parent.mkdir(parents=True, exist_ok=True)
                Path(args.md).write_text(render_md(model), encoding="utf-8")
                written.append(str(args.md))
        except (OSError, ValueError) as e:
            print(f"error: cannot write the report: {e}", file=sys.stderr)
            return 2
        summary["written"] = written
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check requirements against the QA Definition of Done")
    sub = ap.add_subparsers(dest="command")
    p = sub.add_parser("cases", help="list the test cases of a mindmap")
    p.add_argument("mindmap", help="the mindmap .txt")
    p.add_argument("--include", help="tags in scope, comma-separated (default: every tag except UNIT)")
    p = sub.add_parser("suggest", help="candidate matches between cases and automated tests")
    p.add_argument("mindmap", help="the mindmap .txt")
    p.add_argument("results", help="runs.json made by parse_results.py")
    p.add_argument("--tags", help="tags to suggest for, comma-separated (default: E2E,API)")
    p.add_argument("--top", type=int, default=3, help="candidates per case (default 3)")
    p = sub.add_parser("build", help="validate the evidence, compute the checklist, render the reports")
    p.add_argument("evidence", help="the evidence .json")
    p.add_argument("--root", default=".", help="repo root that the evidence paths are relative to (default: .)")
    p.add_argument("--check", action="store_true", help="validate and summarise only; write nothing")
    p.add_argument("--html", help="HTML report to write")
    p.add_argument("--md", help="Markdown report to write")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if not args.command:
        ap.print_usage(sys.stderr)
        return 2
    try:
        return {"cases": cmd_cases, "suggest": cmd_suggest, "build": cmd_build}[args.command](args)
    except UsageError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
