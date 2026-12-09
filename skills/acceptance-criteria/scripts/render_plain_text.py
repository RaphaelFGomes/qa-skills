#!/usr/bin/env python3
"""Validate Gherkin acceptance criteria (.md) and derive the wiki-safe plain-text copy (.txt).

The .md is the single source of truth; the .txt is always regenerated from it, so the two files
can never drift apart. The .md must follow references/ac-format.md. The .txt carries zero
Markdown syntax, so it pastes cleanly into wikis and trackers that do not render Markdown.
Python 3.9+ standard library only.

usage: render_plain_text.py <slug>-acceptance-criteria.md [--out-dir DIR] [--check]

  --check     validate and print the summary, write nothing
  --out-dir   where to write the .txt (default: next to the .md)

Exit codes: 0 = ok (warnings may be present), 1 = validation errors, 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors and warnings go to stderr.
"""

import argparse
import json
import re
import sys
from pathlib import Path

LAYER_TAGS = ("e2e", "api", "e2e-costly", "unit", "manual")
OPEN_QUESTIONS = "open questions"
MAX_STEPS = 8

TITLE_RE = re.compile(r"^# (\S.*)$")
META_RE = re.compile(r"^- ([^:`]+): (\S.*)$")
SECTION_RE = re.compile(r"^## (\S.*)$")
AC_RE = re.compile(r"^### AC (\d+)\. (\S.*)$")
QUESTION_RE = re.compile(r"^(\d+)\. (\S.*)$")
FENCE_OPEN_RE = re.compile(r"^```\s*gherkin\s*$")
SCENARIO_RE = re.compile(r"^(Scenario Outline|Scenario):\s*(\S.*)$")
EXAMPLES_RE = re.compile(r"^Examples:")
STEP_RE = re.compile(r"^(Given|When|Then|And|But) (\S.*)$")
PLACEHOLDER_RE = re.compile(r"<([^<>]+)>")
REVIEW_RE = re.compile(r"<!--\s*REVIEW", re.I)

# Markdown syntax that must never reach the plain-text copy.
MD_INLINE = [
    ("`", "backtick"),
    ("**", "bold marker"),
    ("__", "underscore emphasis"),
    ("~~", "strikethrough"),
    ("<!--", "HTML comment"),
    ("](", "link"),
    ("|", "table pipe"),
]
MD_LINE_START = re.compile(r"^\s*(#{1,6}(\s|$)|>|[-+*]\s|\d+[.)]\s)")
MD_RULE = re.compile(r"^\s*([-=_*])(\s*\1){2,}\s*$")
KEYWORD_ORDER = {"Given": 0, "When": 1, "Then": 2}


class Step:
    __slots__ = ("keyword", "text", "line", "table", "docstring")

    def __init__(self, keyword, text, line):
        self.keyword = keyword
        self.text = text
        self.line = line
        self.table = []       # list of (line, cells)
        self.docstring = None  # list of (line, text) including the delimiters


class AC:
    __slots__ = ("number", "title", "line", "body", "tags", "kind", "name", "steps", "examples")

    def __init__(self, number, title, line):
        self.number = number
        self.title = title
        self.line = line
        self.body = []        # (line, raw) inside the gherkin fence
        self.tags = []
        self.kind = None      # "Scenario" | "Scenario Outline"
        self.name = None
        self.steps = []
        self.examples = None  # list of (line, cells), header first


class Section:
    __slots__ = ("name", "line", "acs", "questions")

    def __init__(self, name, line):
        self.name = name
        self.line = line
        self.acs = []
        self.questions = []   # (line, number, text)


class Doc:
    def __init__(self):
        self.title = None
        self.meta = []        # (line, label, value)
        self.sections = []


def table_cells(text):
    """Split a Gherkin table row into cells, honouring \\| escapes. None if not a row."""
    if len(text) < 2 or not (text.startswith("|") and text.endswith("|")):
        return None
    cells, cur, i, inner = [], "", 0, text[1:-1]
    while i < len(inner):
        ch = inner[i]
        if ch == "\\" and i + 1 < len(inner) and inner[i + 1] in "|\\":
            cur += inner[i + 1]
            i += 2
            continue
        if ch == "|":
            cells.append(cur.strip())
            cur = ""
        else:
            cur += ch
        i += 1
    cells.append(cur.strip())
    return cells


def parse(source):
    """Parse the Markdown into a Doc. Returns (doc, errors)."""
    errors = []
    text = source.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")

    for n, raw in enumerate(lines, start=1):
        if REVIEW_RE.search(raw):
            errors.append(f"line {n}: REVIEW marker left in the file; markers belong in the preview only")

    doc = Doc()
    section = None
    ac = None
    state = "start"  # start | preamble | section | await_fence | fence
    for n, raw in enumerate(lines, start=1):
        s = raw.strip()
        if state == "fence":
            if s == "```":
                state = "section"
                ac = None
            else:
                ac.body.append((n, raw))
            continue
        if not s:
            continue
        if state == "start":
            m = TITLE_RE.match(s)
            if m:
                doc.title = m.group(1).strip()
            else:
                errors.append(f"line {n}: the file must start with the '# <ID> - <Title> — Acceptance criteria' title")
            state = "preamble"
            continue
        if state == "await_fence":
            if FENCE_OPEN_RE.match(s):
                state = "fence"
                continue
            errors.append(f"line {n}: 'AC {ac.number}' must be followed by a ```gherkin block")
            state = "section"
            ac = None
            # fall through: read this line as a section line
        if TITLE_RE.match(s):
            errors.append(f"line {n}: second '# ' title; the file has exactly one")
            continue
        m = SECTION_RE.match(s)
        if m:
            section = Section(m.group(1).strip(), n)
            doc.sections.append(section)
            state = "section"
            continue
        if state == "preamble":
            m = META_RE.match(s)
            if m:
                doc.meta.append((n, m.group(1).strip(), m.group(2).strip()))
            elif AC_RE.match(s):
                errors.append(f"line {n}: an AC must sit under a '## <Area>' section")
            else:
                errors.append(f"line {n}: before the first '## ' section only '- Label: value' lines are allowed")
            continue
        # state == "section"
        m = AC_RE.match(s)
        if m:
            if section.name.lower() == OPEN_QUESTIONS:
                errors.append(f"line {n}: 'Open questions' holds questions only, no ACs")
            ac = AC(int(m.group(1)), m.group(2).strip(), n)
            section.acs.append(ac)
            state = "await_fence"
            continue
        if section.name.lower() == OPEN_QUESTIONS:
            m = QUESTION_RE.match(s)
            if m:
                section.questions.append((n, int(m.group(1)), m.group(2).strip()))
                continue
        if s.startswith("```"):
            errors.append(f"line {n}: code block outside an AC; each block sits right under its '### AC <n>. <title>'")
            continue
        errors.append(f"line {n}: unexpected line '{s[:60]}'; see references/ac-format.md")

    if state == "fence":
        errors.append(f"line {ac.line}: the gherkin block of 'AC {ac.number}' is never closed with ```")
    elif state == "await_fence":
        errors.append(f"line {ac.line}: 'AC {ac.number}' has no ```gherkin block")
    if doc.title is None and not errors:
        errors.append("the file is empty")

    for sec in doc.sections:
        for item in sec.acs:
            parse_block(item, errors)
    check_document(doc, errors)
    return doc, errors


def parse_block(ac, errors):
    """Parse the Gherkin inside one AC's fence into tags, scenario line, steps and examples."""
    mode = "head"
    step = None
    i = 0
    body = ac.body
    while i < len(body):
        n, raw = body[i]
        s = raw.strip()
        i += 1
        if not s:
            continue
        if s.startswith("#"):
            errors.append(f"line {n}: Gherkin comments are not used in acceptance criteria")
            continue
        if mode == "head":
            if s.startswith("@"):
                for tag in s.split():
                    if not tag.startswith("@") or len(tag) == 1:
                        errors.append(f"line {n}: '{tag}' is not a tag; tags look like @api")
                    else:
                        ac.tags.append(tag)
                continue
            m = SCENARIO_RE.match(s)
            if m:
                ac.kind, ac.name = m.group(1), m.group(2).strip()
                mode = "steps"
                continue
            errors.append(f"line {n}: expected tags or a 'Scenario:' / 'Scenario Outline:' line")
            continue
        if SCENARIO_RE.match(s):
            errors.append(f"line {n}: one scenario per AC; give this one its own '### AC <n>. <title>'")
            continue
        if mode == "steps" and s.startswith('"""'):
            if step is None:
                errors.append(f"line {n}: a doc string must follow a step")
            indent = len(raw) - len(raw.lstrip(" "))
            block = [(n, s)]
            closed = False
            while i < len(body):
                n2, raw2 = body[i]
                i += 1
                if raw2.strip() == '"""':
                    block.append((n2, '"""'))
                    closed = True
                    break
                block.append((n2, raw2[indent:] if raw2[:indent].strip() == "" else raw2.strip()))
            if not closed:
                errors.append(f"line {n}: doc string is never closed with \"\"\"")
            if step is not None:
                step.docstring = block
            continue
        if s.startswith("|"):
            cells = table_cells(s)
            if cells is None:
                errors.append(f"line {n}: table rows start and end with '|'")
                continue
            if mode == "examples":
                ac.examples.append((n, cells))
            elif step is not None:
                step.table.append((n, cells))
            else:
                errors.append(f"line {n}: a table must follow a step or 'Examples:'")
            continue
        if mode == "examples":
            errors.append(f"line {n}: only table rows may follow 'Examples:' (one Examples table per outline)")
            continue
        if EXAMPLES_RE.match(s):
            ac.examples = []
            mode = "examples"
            continue
        m = STEP_RE.match(s)
        if m:
            step = Step(m.group(1), m.group(2).strip(), n)
            ac.steps.append(step)
            continue
        if s.startswith("* "):
            errors.append(f"line {n}: use Given / When / Then / And / But instead of '*'")
            continue
        errors.append(f"line {n}: unexpected line in the scenario: '{s[:60]}'")

    if ac.kind is None:
        errors.append(f"line {ac.line}: 'AC {ac.number}' has no 'Scenario:' or 'Scenario Outline:' line")


def check_table(rows, what, errors):
    width = len(rows[0][1])
    for n, cells in rows[1:]:
        if len(cells) != width:
            errors.append(f"line {n}: {what} row has {len(cells)} cells; the first row has {width}")


def check_document(doc, errors):
    expected = 1
    names = {}
    for idx, sec in enumerate(doc.sections):
        low = sec.name.lower()
        if low in names:
            errors.append(f"line {sec.line}: section '{sec.name}' appears twice (first at line {names[low]})")
        names[low] = sec.line
        if low == OPEN_QUESTIONS:
            if idx != len(doc.sections) - 1:
                errors.append(f"line {sec.line}: 'Open questions' must be the last section")
            if not sec.questions:
                errors.append(f"line {sec.line}: 'Open questions' has no numbered questions; remove the section")
            for k, (n, num, _) in enumerate(sec.questions, start=1):
                if num != k:
                    errors.append(f"line {n}: question numbered {num}; expected {k}")
        elif not sec.acs:
            errors.append(f"line {sec.line}: section '{sec.name}' has no ACs")
        for ac in sec.acs:
            if ac.number != expected:
                errors.append(f"line {ac.line}: AC numbered {ac.number}; expected {expected} (numbering is continuous)")
            expected = ac.number + 1
            if ac.kind is None:
                continue
            if ac.name != ac.title:
                errors.append(
                    f"line {ac.line}: heading title and scenario name differ "
                    f"('{ac.title}' vs '{ac.name}'); keep them identical"
                )
            if not any(st.keyword == "Then" for st in ac.steps):
                errors.append(f"line {ac.line}: 'AC {ac.number}' has no Then step; an AC needs an observable outcome")
            for st in ac.steps:
                if len(st.table) > 1:
                    check_table(st.table, "data table", errors)
            if ac.kind == "Scenario Outline":
                check_outline(ac, errors)
            elif ac.examples is not None:
                errors.append(f"line {ac.line}: 'Examples:' needs a 'Scenario Outline:', not 'Scenario:'")
    if not any(sec.acs for sec in doc.sections) and doc.title is not None:
        errors.append("no ACs found; each AC is '### AC <n>. <title>' followed by a ```gherkin block")


def outline_texts(ac):
    yield ac.name
    for st in ac.steps:
        yield st.text
        for _, cells in st.table:
            yield from cells
        for _, line in st.docstring or []:
            yield line


def check_outline(ac, errors):
    if not ac.examples or len(ac.examples) < 2:
        errors.append(f"line {ac.line}: Scenario Outline 'AC {ac.number}' needs Examples with a header row and at least one row")
        return
    check_table(ac.examples, "Examples", errors)
    header = ac.examples[0][1]
    if any(not h for h in header):
        errors.append(f"line {ac.examples[0][0]}: Examples header has an empty column name")
    used = set()
    for text in outline_texts(ac):
        for name in PLACEHOLDER_RE.findall(text):
            used.add(name)
            if name not in header:
                errors.append(f"line {ac.line}: placeholder <{name}> in 'AC {ac.number}' is not an Examples column {header}")


def lint(doc):
    """Style warnings: they never block rendering."""
    warnings = []
    for sec in doc.sections:
        for ac in sec.acs:
            if ac.kind is None:
                continue
            where = f"line {ac.line}: AC {ac.number}"
            layers = [t for t in ac.tags if t[1:].lower() in LAYER_TAGS]
            if len(layers) > 1:
                warnings.append(f"{where} has more than one layer tag {layers}")
            effective, last, seen = [], None, set()
            for st in ac.steps:
                kw = st.keyword if st.keyword in KEYWORD_ORDER else last
                if kw is None:
                    warnings.append(f"line {st.line}: '{st.keyword}' starts the scenario; start with Given, When or Then")
                    kw = "Given"
                effective.append(kw)
                seen.add(kw)
                last = kw
            if "Given" not in seen:
                warnings.append(f"{where} has no Given; state the starting context")
            if "When" not in seen:
                warnings.append(f"{where} has no When; name the action or event that triggers the behaviour")
            for a, b in zip(effective, effective[1:]):
                if KEYWORD_ORDER[b] < KEYWORD_ORDER[a]:
                    warnings.append(f"{where} goes back from {a} to {b}; one behaviour per scenario, so split it")
                    break
            if len(ac.steps) > MAX_STEPS:
                warnings.append(f"{where} has {len(ac.steps)} steps; more than {MAX_STEPS} usually means more than one behaviour")
            if ac.kind == "Scenario Outline" and ac.examples and len(ac.examples) >= 2:
                used = {p for t in outline_texts(ac) for p in PLACEHOLDER_RE.findall(t)}
                for col in ac.examples[0][1]:
                    if col and col not in used:
                        warnings.append(f"{where}: Examples column '{col}' is never used as <{col}>")
            elif ac.kind == "Scenario":
                if any(PLACEHOLDER_RE.search(t) for t in outline_texts(ac)):
                    warnings.append(f"{where} contains <...> but is not a Scenario Outline")
    return warnings


def summary(doc):
    by_tag = {t: 0 for t in LAYER_TAGS}
    by_tag["untagged"] = 0
    scenarios = outlines = rows = 0
    for sec in doc.sections:
        for ac in sec.acs:
            scenarios += 1
            if ac.kind == "Scenario Outline":
                outlines += 1
                rows += max(0, len(ac.examples or []) - 1)
            layers = [t[1:].lower() for t in ac.tags if t[1:].lower() in LAYER_TAGS]
            if layers:
                by_tag[layers[0]] += 1
            else:
                by_tag["untagged"] += 1
    questions = sum(len(sec.questions) for sec in doc.sections)
    return {
        "title": doc.title,
        "sections": [sec.name for sec in doc.sections if sec.name.lower() != OPEN_QUESTIONS],
        "scenarios": scenarios,
        "outlines": outlines,
        "examples_rows": rows,
        "by_tag": by_tag,
        "open_questions": questions,
    }


# ---------- plain text ----------

def plain(text):
    """Inline Markdown that may appear in titles, headings and metadata: drop it."""
    return text.replace("**", "").replace("`", "")


def render_text(doc):
    """Return a list of (text, source line) for the plain-text copy."""
    out = [(plain(doc.title).upper(), 1)]
    if doc.meta:
        out.append(("", 0))
        for n, label, value in doc.meta:
            out.append((f"{plain(label)}: {plain(value)}", n))
    for sec in doc.sections:
        out += [("", 0), ("", 0), (plain(sec.name).upper(), sec.line), ("", 0)]
        for _, num, q in sec.questions:
            out.append((f"Q{num}. {plain(q)}", sec.line))
        for k, ac in enumerate(sec.acs):
            if k:
                out += [("", 0), ("", 0)]
            out.append((f"AC {ac.number}. {plain(ac.title)}", ac.line))
            if ac.tags:
                out.append(("Tags: " + " ".join(ac.tags), ac.line))
            out.append(("", 0))
            for st in ac.steps:
                out.append((f"  {st.keyword} {st.text}", st.line))
                for n, cells in st.table:
                    out.append(("    " + "; ".join(cells), n))
                for n, line in st.docstring or []:
                    out.append(("    " + line, n))
            if ac.examples:
                header = ac.examples[0][1]
                out += [("", 0), ("  Examples:", ac.examples[0][0])]
                for n, cells in ac.examples[1:]:
                    pairs = [f"{h}: {v}" for h, v in zip(header, cells)]
                    out.append(("    " + "; ".join(pairs), n))
    return out


def check_plain(lines):
    """Errors for any Markdown syntax that would survive into the plain-text copy."""
    errors = []
    prev_blank = True
    for text, src in lines:
        where = f"line {src}" if src else "generated text"
        if text.strip():
            for token, what in MD_INLINE:
                if token in text:
                    errors.append(f"{where}: the plain-text copy would contain a {what} ('{token}'); rephrase the source")
            if MD_LINE_START.match(text) or MD_RULE.match(text):
                errors.append(f"{where}: '{text.strip()[:40]}' would read as Markdown in a wiki; rephrase the source")
            if prev_blank and len(text) - len(text.lstrip(" ")) >= 4:
                errors.append(f"{where}: a line indented 4+ spaces after a blank line renders as a code block")
        prev_blank = not text.strip()
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate acceptance criteria (.md) and write the plain-text copy (.txt)")
    ap.add_argument("markdown", type=Path)
    ap.add_argument("--out-dir", type=Path)
    ap.add_argument("--check", action="store_true", help="validate only; write nothing")
    args = ap.parse_args(argv)

    try:
        source = args.markdown.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"error: cannot read {args.markdown}: {e}", file=sys.stderr)
        return 2

    doc, errors = parse(source)
    lines = []
    if not errors:
        lines = render_text(doc)
        errors = check_plain(lines)
    if errors:
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": errors}, indent=2, ensure_ascii=False))
        return 1

    warnings = lint(doc)
    result = {"ok": True, **summary(doc), "warnings": warnings, "written": []}
    if not args.check:
        out_dir = args.out_dir or args.markdown.parent
        target = out_dir / (args.markdown.stem + ".txt")
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            target.write_text("\n".join(t for t, _ in lines) + "\n", encoding="utf-8")
        except OSError as e:
            print(f"error: cannot write {target}: {e}", file=sys.stderr)
            return 2
        result["written"] = [str(target)]

    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
