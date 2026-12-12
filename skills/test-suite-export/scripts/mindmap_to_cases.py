#!/usr/bin/env python3
"""Turn the test cases of a QA mindmap into a cases file, then into CSV, Markdown or API payloads.

Two steps, both deterministic. Python 3.9+ standard library only.

  extract <mindmap> --out cases.json    read a .txt, .mm or .html mindmap and list its test cases
  render  <cases.json> --out-dir DIR    write the cases as csv, md, qase or azure files

usage:
  mindmap_to_cases.py extract MINDMAP --out FILE [--include E2E,API,...] [--name NAME]
                      [--prefix PREFIX] [--labels a,b] [--check] [--overwrite]
  mindmap_to_cases.py render CASES --out-dir DIR [--format csv,md] [--require-steps]
                      [--qase-suite-id N] [--preconditions case|suite+case]
                      [--suffix v2] [--check] [--overwrite]

The steps of each case are written by the caller between the two commands (the mindmap rarely
has them); see references/case-format.md for the cases file.

Exit codes: 0 = ok (warnings may be present), 1 = validation errors, 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors go to stderr.
"""

import argparse
import csv
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

VERSION = 1
# Tag -> human layer name written to the Layer column.
TAGS = {
    "E2E": "UI",
    "API": "API",
    "E2E-COSTLY": "UI (costly)",
    "UNIT": "Unit",
    "MANUAL": "Manual",
}
CATEGORY_TO_TAG = {"e2e": "E2E", "api": "API", "e2e-costly": "E2E-COSTLY", "unit": "UNIT", "manual": "MANUAL"}
TAG_RE = re.compile(r"^\[(E2E-COSTLY|E2E|API|UNIT|MANUAL)\]\s+(.+)$")
TAG_LIKE_RE = re.compile(r"^\[([A-Z0-9 _-]+)\](\s*)")
NUMBER_RE = re.compile(r"^\d+\s*[-.)]\s*")
ID_RE = re.compile(r"^(\S*\d\S*) - (.+)$")
REVIEW_MARK = "<!-- REVIEW"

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
DATA_NAMES = {"test data", "data mass", "primary data", "data"}
STEP_NAMES = {"steps", "instructions"}
CSV_COLUMNS = ["Suite", "Section", "Area", "Title", "Type", "Layer", "Preconditions", "Steps",
               "Expected result", "Labels"]
FORMATS = {"csv": ".csv", "md": ".md", "qase": "-qase-cases.json", "azure": "-azure-cases.json"}


class UsageError(Exception):
    pass


class Node:
    __slots__ = ("text", "line", "children", "tag", "title")

    def __init__(self, text, line=0, tag=None):
        self.text = text.strip()
        self.line = line
        self.children = []
        self.tag = tag
        self.title = self.text
        if tag is None:
            m = TAG_RE.match(self.text)
            if m:
                self.tag, self.title = m.group(1), m.group(2).strip()
        else:
            self.text = f"[{tag}] {self.text}"


# ---------- reading the mindmap ----------

def parse_txt(source):
    """Tab-indented text -> (root, errors, warnings)."""
    errors, warnings = [], []
    text = source.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    root, stack = None, []
    for i, raw in enumerate(text.split("\n"), start=1):
        if raw.strip() == "":
            continue
        indent = raw[: len(raw) - len(raw.lstrip(" \t"))]
        if " " in indent:
            errors.append(f"line {i}: indentation contains spaces; the mindmap uses one tab per level")
            continue
        content = raw.strip()
        like = TAG_LIKE_RE.match(content)
        if like and like.group(1) not in TAGS:
            errors.append(f"line {i}: unknown tag [{like.group(1)}]; use one of {list(TAGS)}")
        node = Node(content, i)
        depth = len(indent)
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
        while stack and stack[-1][0] >= depth:
            stack.pop()
        stack[-1][1].children.append(node)
        stack.append((depth, node))
    if root is None and not errors:
        errors.append("the file is empty")
    if "\n\n" in text.strip("\n"):
        warnings.append("the mindmap has blank lines; they were skipped")
    return root, errors, warnings


def parse_mm(source):
    """Freeplane/FreeMind XML -> (root, errors, warnings). Tags stay in the TEXT attribute."""
    try:
        top = ET.fromstring(source.lstrip("\ufeff"))
    except ET.ParseError as e:
        return None, [f"not valid XML: {e}"], []
    first = top.find("node")
    if first is None:
        return None, ["no <node> element found"], []

    def build(el):
        node = Node(el.get("TEXT", ""))
        node.children = [build(c) for c in el.findall("node")]
        return node

    return build(first), [], []


def parse_html(source):
    """The page written by test-strategy-mindmap: the tree is the JSON after 'const DATA ='."""
    m = re.search(r"const\s+DATA\s*=\s*", source)
    if not m:
        return None, ["'const DATA =' not found; is this a mindmap page?"], []
    try:
        data, _ = json.JSONDecoder().raw_decode(source[m.end():])
    except ValueError as e:
        return None, [f"cannot decode the DATA JSON: {e}"], []

    def build(item):
        tag = CATEGORY_TO_TAG.get(item.get("category", ""))
        node = Node(str(item.get("name", "")), tag=tag)
        node.title = str(item.get("name", "")).strip()
        node.children = [build(c) for c in item.get("children", [])]
        return node

    return build(data), [], []


def read_mindmap(path):
    suffix = path.suffix.lower()
    if suffix in (".png", ".jpg", ".jpeg", ".pdf", ".gif", ".webp"):
        raise UsageError(
            f"{path.name} is an image or PDF: read it visually and write the cases file by hand "
            "(see references/case-format.md); this script reads .txt, .mm and .html")
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise UsageError(f"cannot read {path}: {e}")
    if suffix == ".mm":
        return parse_mm(source)
    if suffix in (".html", ".htm"):
        return parse_html(source)
    return parse_txt(source)


# ---------- the tree -> cases ----------

def strip_number(text):
    return NUMBER_RE.sub("", text.strip())


def clean_outcome(text):
    text = strip_number(text)
    return text[:-1].rstrip() if text.endswith((";", ".")) else text


def key(node):
    return node.text.strip().rstrip(":").strip().lower()


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "suite"


def has_expected(node):
    return any(key(c) in EXPECTED_NAMES for c in node.children)


def is_case(node):
    return bool(node.tag) or (has_expected(node) and key(node) not in EXPECTED_NAMES)


def find_cases(node, trail, out):
    """Collect (case node, names of the ancestors below the root) for every test case under node."""
    for child in node.children:
        if is_case(child):
            out.append((child, trail))
        else:
            find_cases(child, trail + [child.text.strip()], out)


def build_case(node, trail):
    group, area_parts = "", [t for t in trail if t.lower() != "scenarios"]
    for i, name in enumerate(trail):
        if name.lower() in SCENARIO_BRANCHES:
            group = SCENARIO_BRANCHES[name.lower()]
            area_parts = trail[i + 1:]
            break
    expected, data, steps = [], [], []
    for c in node.children:
        k = key(c)
        if k in EXPECTED_NAMES:
            expected = [clean_outcome(x.text) for x in c.children]
        elif k in DATA_NAMES:
            data = [strip_number(x.text) for x in c.children]
        elif k in STEP_NAMES:
            steps = [strip_number(x.text) for x in c.children]
    return {
        "tag": node.tag or "",
        "title": node.title,
        "group": group,
        "area": " > ".join(area_parts),
        "data": data,
        "steps": steps,
        "expected": expected,
    }


def branch(root, name):
    for c in root.children:
        if TOP_LEVEL.get(c.text.strip().lower()) == name:
            return c
    return None


def extract(root, include, name, prefix, labels):
    warnings = []
    found = []
    find_cases(root, [], found)
    cases, excluded = [], 0
    for node, trail in found:
        case = build_case(node, trail)
        if case["tag"] and include and case["tag"] not in include:
            excluded += 1
            continue
        if not case["tag"]:
            warnings.append(f"line {node.line}: '{node.title}' has no classification tag")
        if not case["expected"]:
            warnings.append(f"line {node.line}: '{node.title}' has no expected results")
        cases.append(case)
    for i, c in enumerate(cases, start=1):
        c["seq"] = i
    if not cases:
        warnings.append("no test cases found")

    m = ID_RE.match(root.text)
    suite_id, title = (m.group(1), m.group(2)) if m else ("", root.text)

    def sub(name):
        b = branch(root, name)
        return [clean_outcome(c.text) for c in b.children] if b else []

    suite = {
        "id": suite_id,
        "title": title,
        "name": name or root.text,
        "prefix": prefix,
        "slug": slugify(suite_id or title),
        "labels": labels,
        "environments": [{"name": e} for e in sub("Environments")],
        "test_data": sub("Test data"),
        "open_questions": sub("Open questions"),
    }
    doc = {"version": VERSION, "suite": suite, "cases": cases}
    by_tag = {t: sum(1 for c in cases if c["tag"] == t) for t in TAGS}
    by_tag[""] = sum(1 for c in cases if not c["tag"])
    return doc, by_tag, excluded, warnings


# ---------- the cases file ----------

def normalize_steps(steps):
    out = []
    for s in steps:
        if isinstance(s, str):
            out.append({"action": s.strip(), "expected": ""})
        elif isinstance(s, dict):
            out.append({"action": str(s.get("action", "")).strip(), "expected": str(s.get("expected", "")).strip()})
        else:
            out.append({"action": str(s), "expected": ""})
    return out


def validate(doc, require_steps):
    errors, warnings = [], []
    if not isinstance(doc, dict) or doc.get("version") != VERSION:
        return [f"not a cases file (expected \"version\": {VERSION})"], warnings
    suite, cases = doc.get("suite"), doc.get("cases")
    if not isinstance(suite, dict) or not suite.get("name"):
        errors.append("suite.name is missing")
    if not isinstance(cases, list) or not cases:
        errors.append("cases must be a non-empty list")
        return errors, warnings

    def scan(value, where):
        if isinstance(value, str) and REVIEW_MARK in value:
            errors.append(f"{where}: contains a REVIEW marker; markers belong in the preview only")
        elif isinstance(value, dict):
            for k, v in value.items():
                scan(v, f"{where}.{k}")
        elif isinstance(value, list):
            for i, v in enumerate(value):
                scan(v, f"{where}[{i}]")

    scan(suite, "suite")
    seen = {}
    for i, c in enumerate(cases, start=1):
        where = f"case {i}"
        if not isinstance(c, dict) or not str(c.get("title", "")).strip():
            errors.append(f"{where}: title is missing")
            continue
        where = f"case {i} '{c['title']}'"
        if c.get("tag", "") not in TAGS and c.get("tag", "") != "":
            errors.append(f"{where}: unknown tag '{c.get('tag')}'")
        scan(c, where)
        for field in ("data", "steps", "expected"):
            if not isinstance(c.get(field, []), list):
                errors.append(f"{where}: '{field}' must be a list")
        if not c.get("expected"):
            warnings.append(f"{where}: no expected results")
        if not c.get("steps"):
            (errors if require_steps else warnings).append(f"{where}: no steps")
        elif any(not s["action"] for s in normalize_steps(c["steps"])):
            errors.append(f"{where}: a step has no action")
        if c["title"] in seen:
            warnings.append(f"{where}: same title as case {seen[c['title']]}")
        seen.setdefault(c["title"], i)
    return errors, warnings


def suite_title(suite):
    return f"{suite.get('prefix', '')}{suite['name']}"


def preconditions(doc, case, mode):
    lines = []
    if mode == "suite+case":
        names = [e["name"] for e in doc["suite"].get("environments", [])]
        if names:
            lines.append("Environments: " + ", ".join(names))
        lines += doc["suite"].get("test_data", [])
    lines += case.get("data", [])
    return lines


def numbered(items):
    return "\n".join(f"{i}. {t}" for i, t in enumerate(items, start=1))


def step_lines(case):
    out = []
    for i, s in enumerate(normalize_steps(case.get("steps", [])), start=1):
        out.append(f"{i}. {s['action']}")
    return "\n".join(out)


def case_labels(doc, case):
    labels = list(doc["suite"].get("labels", []))
    if case.get("tag"):
        labels.append(case["tag"].lower())
    return labels


def csv_cell(text):
    """Stop spreadsheets from reading a cell as a formula."""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def render_csv(doc, mode):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_COLUMNS)
    for c in doc["cases"]:
        tag = c.get("tag", "")
        row = [
            suite_title(doc["suite"]), c.get("group", ""), c.get("area", ""), c["title"],
            f"[{tag}]" if tag else "", TAGS.get(tag, ""),
            "\n".join(preconditions(doc, c, mode)), step_lines(c), numbered(c.get("expected", [])),
            ",".join(case_labels(doc, c)),
        ]
        w.writerow([csv_cell(str(v)) for v in row])
    return buf.getvalue()


def render_md(doc, mode):
    suite = doc["suite"]
    out = [f"# {suite_title(suite)}", ""]
    meta = []
    if suite.get("environments"):
        meta.append("Environments: " + ", ".join(
            f"{e['name']} ({e['url']})" if e.get("url") else e["name"] for e in suite["environments"]))
    if suite.get("labels"):
        meta.append("Labels: " + ", ".join(suite["labels"]))
    meta.append(f"Test cases: {len(doc['cases'])}")
    out += [f"- {m}" for m in meta] + [""]
    if suite.get("test_data"):
        out += ["## Test data", ""] + [f"{i}. {t}" for i, t in enumerate(suite["test_data"], 1)] + [""]
    out += ["## Test cases", ""]
    for c in doc["cases"]:
        tag = c.get("tag", "")
        out += [f"### {c['seq']}. {c['title']}" if "seq" in c else f"### {c['title']}", ""]
        where = " > ".join(p for p in (c.get("group", ""), c.get("area", "")) if p)
        info = " · ".join(p for p in (f"[{tag}] {TAGS[tag]}" if tag else "", where) if p)
        if info:
            out += [info, ""]
        if c.get("data"):
            out += ["Preconditions:", ""] + [f"- {d}" for d in c["data"]] + [""]
        if c.get("steps"):
            out += ["Steps:", ""]
            for i, s in enumerate(normalize_steps(c["steps"]), start=1):
                line = f"{i}. {s['action']}"
                out.append(line + (f" (expected: {s['expected']})" if s["expected"] else ""))
            out.append("")
        if c.get("expected"):
            out += ["Expected results:", ""] + [f"{i}. {t}" for i, t in enumerate(c["expected"], 1)] + [""]
    if suite.get("open_questions"):
        out += ["## Open questions", ""] + [f"{i}. {t}" for i, t in enumerate(suite["open_questions"], 1)] + [""]
    return "\n".join(out).rstrip("\n") + "\n"


def paired_steps(case):
    """Steps with the case's expected results attached to the last step when no step has its own."""
    steps = normalize_steps(case.get("steps", []))
    if steps and not any(s["expected"] for s in steps) and case.get("expected"):
        steps[-1]["expected"] = "\n".join(f"{i}. {t}" for i, t in enumerate(case["expected"], 1)) \
            if len(case["expected"]) > 1 else case["expected"][0]
    return steps


def render_qase(doc, suite_id, errors):
    cases = []
    for c in doc["cases"]:
        if len(c["title"]) > 255:
            errors.append(f"case '{c['title'][:40]}...': Qase titles are limited to 255 characters")
        if not c.get("steps"):
            errors.append(f"case '{c['title']}': Qase export needs steps")
            continue
        item = {"title": c["title"]}
        pre = "\n".join(preconditions(doc, c, "suite+case"))
        if pre:
            item["preconditions"] = pre
        where = " > ".join(p for p in (c.get("group", ""), c.get("area", "")) if p)
        if where:
            item["description"] = f"Mindmap section: {where}"
        if suite_id is not None:
            item["suite_id"] = suite_id
        item["steps"] = [{"action": s["action"], "expected_result": s["expected"]} for s in paired_steps(c)]
        item["tags"] = case_labels(doc, c)
        cases.append(item)
    return json.dumps({"cases": cases}, indent=2, ensure_ascii=False) + "\n"


def render_azure(doc, warnings, errors):
    out = []
    for c in doc["cases"]:
        if not c.get("steps"):
            errors.append(f"case '{c['title']}': Azure Test Plans export needs steps")
            continue
        lines = []
        for i, s in enumerate(paired_steps(c), start=1):
            action, expected = (t.replace("\n", " ").replace("|", "/") for t in (s["action"], s["expected"]))
            if "|" in s["action"] + s["expected"]:
                warnings.append(f"case '{c['title']}': '|' replaced with '/' (it separates step and result)")
            lines.append(f"{i}. {action}|{expected}")
        item = {"title": c["title"], "steps": "\n".join(lines)}
        pre = "\n".join(preconditions(doc, c, "suite+case"))
        if pre:
            item["description"] = pre
        out.append(item)
    return json.dumps({"test_cases": out}, indent=2, ensure_ascii=False) + "\n"


# ---------- command line ----------

def emit(summary, code):
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return code


def write_file(path, text, overwrite):
    if path.exists() and not overwrite:
        raise FileExistsError(f"{path} already exists; pass --overwrite to replace it")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def cmd_extract(args):
    include = {t.strip().upper() for t in args.include.split(",") if t.strip()} if args.include else set()
    bad = include - set(TAGS)
    if bad:
        raise UsageError(f"unknown tag(s) in --include: {sorted(bad)}; use {list(TAGS)}")
    if not args.check and not args.out:
        raise UsageError("--out is required unless --check is given")
    root, errors, warnings = read_mindmap(args.mindmap)
    if errors:
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        return emit({"ok": False, "errors": errors}, 1)
    labels = [x.strip() for x in args.labels.split(",") if x.strip()] if args.labels else []
    doc, by_tag, excluded, more = extract(root, include, args.name, args.prefix or "", labels)
    doc["source"] = args.mindmap.name
    written = []
    if not args.check:
        write_file(args.out, json.dumps(doc, indent=2, ensure_ascii=False) + "\n", args.overwrite)
        written.append(str(args.out))
    return emit({
        "ok": True, "source": args.mindmap.name, "suite": {k: doc["suite"][k] for k in ("id", "title", "slug")},
        "test_cases": len(doc["cases"]), "by_tag": by_tag, "excluded_by_include": excluded,
        "open_questions": len(doc["suite"]["open_questions"]),
        "warnings": warnings + more, "written": written,
    }, 0)


def cmd_render(args):
    formats = [f.strip() for f in args.format.split(",") if f.strip()]
    bad = [f for f in formats if f not in FORMATS]
    if bad:
        raise UsageError(f"unknown format(s) {bad}; use {list(FORMATS)}")
    if not args.check and not args.out_dir:
        raise UsageError("--out-dir is required unless --check is given")
    try:
        doc = json.loads(args.cases.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise UsageError(f"cannot read {args.cases}: {e}")
    needs_steps = args.require_steps or any(f in ("qase", "azure") for f in formats)
    errors, warnings = validate(doc, needs_steps)
    if errors:
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        return emit({"ok": False, "errors": errors, "warnings": warnings}, 1)

    rendered = {}
    for f in formats:
        if f == "csv":
            rendered[f] = render_csv(doc, args.preconditions)
        elif f == "md":
            rendered[f] = render_md(doc, args.preconditions)
        elif f == "qase":
            rendered[f] = render_qase(doc, args.qase_suite_id, errors)
        elif f == "azure":
            rendered[f] = render_azure(doc, warnings, errors)
    if errors:
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        return emit({"ok": False, "errors": errors, "warnings": warnings}, 1)

    slug = doc["suite"].get("slug") or slugify(doc["suite"]["name"])
    stem = f"{slug}-{args.suffix.lstrip('-')}" if args.suffix else slug
    targets = {"json": (args.out_dir / f"{stem}-test-cases.json" if args.out_dir else None,
                        json.dumps(doc, indent=2, ensure_ascii=False) + "\n")}
    for f, text in rendered.items():
        ext = FORMATS[f]
        name = f"{stem}-test-cases{ext}" if f in ("csv", "md") else f"{stem}{ext}"
        targets[f] = (args.out_dir / name if args.out_dir else None, text)
    written = []
    if not args.check:
        clashes = [str(p) for p, _ in targets.values() if p.exists()]
        if clashes and not args.overwrite:
            raise FileExistsError(f"{', '.join(clashes)} already exist; pass --overwrite or --suffix v2")
        for path, text in targets.values():
            write_file(path, text, True)
            written.append(str(path))
    by_tag = {}
    for c in doc["cases"]:
        by_tag[c.get("tag", "")] = by_tag.get(c.get("tag", ""), 0) + 1
    return emit({
        "ok": True, "suite": suite_title(doc["suite"]), "test_cases": len(doc["cases"]), "by_tag": by_tag,
        "formats": formats, "warnings": warnings, "written": written,
    }, 0)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Mindmap test cases -> cases file -> CSV, Markdown or API payloads")
    sub = ap.add_subparsers(dest="command", required=True)

    ex = sub.add_parser("extract", help="list the test cases of a mindmap (.txt, .mm or .html)")
    ex.add_argument("mindmap", type=Path)
    ex.add_argument("--out", type=Path, help="where to write the cases file")
    ex.add_argument("--include", help="comma-separated tags to keep, e.g. E2E,API,MANUAL (default: all)")
    ex.add_argument("--name", help="suite name (default: the mindmap's root text)")
    ex.add_argument("--prefix", help="text put before the suite name")
    ex.add_argument("--labels", help="comma-separated labels for the suite and every case")
    ex.add_argument("--check", action="store_true", help="validate and summarise; write nothing")
    ex.add_argument("--overwrite", action="store_true")
    ex.set_defaults(func=cmd_extract)

    rd = sub.add_parser("render", help="write a cases file as csv, md, qase or azure")
    rd.add_argument("cases", type=Path)
    rd.add_argument("--out-dir", type=Path)
    rd.add_argument("--format", default="csv,md", help="comma-separated: csv, md, qase, azure (default csv,md)")
    rd.add_argument("--require-steps", action="store_true", help="fail when a case has no steps")
    rd.add_argument("--qase-suite-id", type=int, help="suite_id to put on every Qase case")
    rd.add_argument("--preconditions", choices=["case", "suite+case"], default="suite+case")
    rd.add_argument("--suffix", default="", help="version label for the file names, e.g. v2 gives auth-042-v2-...")
    rd.add_argument("--check", action="store_true", help="validate and summarise; write nothing")
    rd.add_argument("--overwrite", action="store_true")
    rd.set_defaults(func=cmd_render)

    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except UsageError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except OSError as e:  # includes FileExistsError
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
