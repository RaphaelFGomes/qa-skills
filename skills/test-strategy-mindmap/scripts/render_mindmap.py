#!/usr/bin/env python3
"""Render a tab-indented QA mindmap (.txt) into a visual HTML page and a Freeplane .mm file.

The .txt is the single source of truth; the .html and .mm are always regenerated from it, so the
three formats can never drift apart. Python 3.9+ standard library only.

usage: render_mindmap.py <mindmap.txt> [--out-dir DIR] [--check]

  --check     validate and print the summary, write nothing
  --out-dir   where to write the .html/.mm (default: next to the .txt)

Exit codes: 0 = ok (warnings may be present), 1 = validation errors, 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors go to stderr.
"""

import argparse
import html
import json
import re
import sys
from pathlib import Path

# Tag -> (category used by the HTML template, colour shared by the HTML template and the .mm).
# Keep these colours identical to COLORS in assets/template.html (tests enforce it).
TAGS = {
    "E2E": ("e2e", "#2FA36B"),
    "API": ("api", "#3B82F6"),
    "E2E-COSTLY": ("e2e-costly", "#E5A94A"),
    "UNIT": ("unit", "#8B5CF6"),
    "MANUAL": ("manual", "#111827"),
}
TAG_RE = re.compile(r"^\[(E2E-COSTLY|E2E|API|UNIT|MANUAL)\]\s+(.+)$")
TAG_LIKE_RE = re.compile(r"^\[([A-Z0-9 _-]+)\](\s*)")
EXPECTED = "Expected results:"

TOP_LEVEL = ["Strategy", "Risks", "Test data", "Environments", "Scenarios", "Open questions"]
SCENARIO_BRANCHES = ["Happy path", "Edge cases", "Non-functional"]
# Branch names produced by older versions of this mindmap format. Accepted, never emitted.
LEGACY = {
    "data mass": "Test data",
    "environment": "Environments",
    "outlines": "Edge cases",
    "non function requirements": "Non-functional",
    "non-functional requirements": "Non-functional",
}


class Node:
    __slots__ = ("text", "line", "children", "tag", "title")

    def __init__(self, text, line):
        self.text = text
        self.line = line
        self.children = []
        self.tag = None
        self.title = text
        m = TAG_RE.match(text)
        if m:
            self.tag = m.group(1)
            self.title = m.group(2).strip()


def parse(source):
    """Parse tab-indented text into a Node tree. Returns (root, errors)."""
    errors = []
    text = source.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    while lines and lines[-1].strip() == "":
        lines.pop()

    root = None
    stack = []  # (depth, node)
    for i, raw in enumerate(lines, start=1):
        if raw.strip() == "":
            errors.append(f"line {i}: blank line inside the mindmap (Miro reads it as a break)")
            continue
        indent = raw[: len(raw) - len(raw.lstrip(" \t"))]
        if " " in indent:
            errors.append(f"line {i}: indentation contains spaces; use one tab per level")
            continue
        depth = len(indent)
        content = raw.strip()

        tag_like = TAG_LIKE_RE.match(content)
        if tag_like and tag_like.group(1) not in TAGS:
            errors.append(f"line {i}: unknown tag [{tag_like.group(1)}]; use one of {list(TAGS)}")
        elif tag_like and not tag_like.group(2):
            errors.append(f"line {i}: add a space after the tag [{tag_like.group(1)}]")

        node = Node(content, i)
        if depth == 0:
            if root is not None:
                errors.append(f"line {i}: second root node; the mindmap must have exactly one root")
                continue
            root = node
            stack = [(0, node)]
            continue
        if root is None:
            errors.append(f"line {i}: first line must be the root node (no indentation)")
            continue
        parent_depth = stack[-1][0]
        if depth > parent_depth + 1:
            errors.append(f"line {i}: indented {depth - parent_depth} levels deeper than the line above")
            continue
        while stack and stack[-1][0] >= depth:
            stack.pop()
        stack[-1][1].children.append(node)
        stack.append((depth, node))

    if root is None and not errors:
        errors.append("the file is empty")
    return root, errors


def canonical(name):
    low = name.strip().lower()
    return LEGACY.get(low, name.strip())


def walk(node, path=()):
    yield node, path
    for c in node.children:
        yield from walk(c, path + (node,))


def analyse(root):
    """Return (summary dict, warnings list) for a parsed tree."""
    warnings = []
    counts = {t: 0 for t in TAGS}
    areas = set()

    names = [canonical(c.text) for c in root.children]
    for c in root.children:
        cn = canonical(c.text)
        if cn not in TOP_LEVEL:
            warnings.append(f"line {c.line}: unexpected top-level branch '{c.text}' (expected {TOP_LEVEL[:-1]})")
        elif cn != c.text:
            warnings.append(f"line {c.line}: legacy branch name '{c.text}'; prefer '{cn}'")
    for required in TOP_LEVEL[:-1]:
        if required not in names:
            warnings.append(f"missing top-level branch '{required}'")

    for node, path in walk(root):
        if node.tag:
            counts[node.tag] += 1
            if not any(c.text == EXPECTED for c in node.children):
                warnings.append(f"line {node.line}: test case has no '{EXPECTED}' child")
            branch = [canonical(p.text) for p in path]
            if "Happy path" in branch:
                idx = branch.index("Happy path")
                if idx + 1 < len(path):
                    areas.add(path[idx + 1].text)
        elif any(c.text == EXPECTED for c in node.children):
            warnings.append(f"line {node.line}: node has '{EXPECTED}' but no tag {list(TAGS)}")

    summary = {
        "title": root.text,
        "test_cases": sum(counts.values()),
        "by_tag": counts,
        "happy_path_areas": len(areas),
    }
    return summary, warnings


# ---------- HTML ----------

def to_json_tree(node):
    out = {"name": node.title if node.tag else node.text}
    if node.tag:
        out["category"] = TAGS[node.tag][0]
    if node.children:
        out["children"] = [to_json_tree(c) for c in node.children]
    return out


def js_literal(value):
    """JSON that is safe to inline inside a <script> element."""
    return (
        json.dumps(value, indent=2, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_html(root, template):
    values = {
        "{{JSON_DATA}}": js_literal(to_json_tree(root)),
        "{{TITLE_JSON}}": js_literal(root.text),
        "{{TITLE_TEXT}}": html.escape(root.text),
    }
    missing = [k for k in values if k not in template]
    if missing:
        raise ValueError(f"template is missing placeholders: {missing}")
    return re.sub(r"\{\{(JSON_DATA|TITLE_JSON|TITLE_TEXT)\}\}", lambda m: values[m.group(0)], template)


# ---------- Freeplane .mm ----------

def xml_attr(s):
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_mm(root):
    out = ['<map version="freeplane 1.9.0">']

    def emit(node, depth, position=None):
        attrs = f'TEXT="{xml_attr(node.text)}"'  # the .mm keeps the tag visible in the text
        if position:
            attrs += f' POSITION="{position}"'
        if node.tag:
            attrs += f' COLOR="{TAGS[node.tag][1]}"'
        if not node.children:
            out.append(f"<node {attrs}/>")
            return
        out.append(f"<node {attrs}>")
        for i, c in enumerate(node.children):
            pos = ("right" if i % 2 == 0 else "left") if depth == 0 else None
            emit(c, depth + 1, pos)
        out.append("</node>")

    emit(root, 0)
    out.append("</map>")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render a QA mindmap .txt into .html and .mm")
    ap.add_argument("mindmap", type=Path)
    ap.add_argument("--out-dir", type=Path)
    ap.add_argument("--check", action="store_true", help="validate only; write nothing")
    args = ap.parse_args(argv)

    try:
        source = args.mindmap.read_text(encoding="utf-8")
    except OSError as e:
        print(f"error: cannot read {args.mindmap}: {e}", file=sys.stderr)
        return 2

    root, errors = parse(source)
    if errors:
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": errors}, indent=2))
        return 1

    summary, warnings = analyse(root)
    result = {"ok": True, **summary, "warnings": warnings, "written": []}

    if not args.check:
        template_path = Path(__file__).resolve().parent.parent / "assets" / "template.html"
        try:
            template = template_path.read_text(encoding="utf-8")
            page = render_html(root, template)
        except (OSError, ValueError) as e:
            print(f"error: template problem ({template_path}): {e}", file=sys.stderr)
            return 2
        out_dir = args.out_dir or args.mindmap.parent
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = args.mindmap.stem
        html_path = out_dir / f"{stem}.html"
        mm_path = out_dir / f"{stem}.mm"
        html_path.write_text(page, encoding="utf-8")
        mm_path.write_text(render_mm(root), encoding="utf-8")
        result["written"] = [str(html_path), str(mm_path)]

    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
