#!/usr/bin/env python3
"""Static stage of skill-security-auditor: check patterns, built-in detectors and Python AST rules.

usage: static_scan.py --skill RUN/skills/SLUG [--checks-dir DIR] [--policy FILE ...] [--now ISO]
                      [--time-budget SECONDS]

Reads RUN/skills/SLUG/inventory.json and the snapshot it names (inventory.skill_dir), and writes
RUN/skills/SLUG/findings.static.json (schemas/stage-findings.schema.json, stage "static").

The audited files are data. They are read as bytes within the size limits, never through a link,
decoded as text and matched against the check catalogue. Python files are parsed into a syntax
tree with ast.parse and inspected; nothing from the audited skill is ever turned into code,
imported or run. What to look for comes from checks/*.json (patterns and params); this script only
holds the mechanics.

Exit codes: 0 the scan ran (its findings, FAIL ones included, are in the output file: the stage
reports, it does not decide); 2 usage, input or internal error, nothing written.
"""

from __future__ import annotations

import argparse
import ast
import binascii
import ipaddress
import json
import math
import os
import posixpath
import re
import stat
import sys
import time
import unicodedata
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import auditlib as al  # noqa: E402

STAGE = "static"
OWNED_TYPES = ("regex", "ast", "builtin", "heuristic")
CONTEXTS = ("code", "md_code", "md_prose", "md_comment", "frontmatter", "data")
TEXT_KINDS = ("markdown", "code", "data", "text")
DEFAULT_TIME_BUDGET = 300.0
EVIDENCE_CHARS = 200
MAX_FINDINGS_PER_GROUP = 25        # per check, file and detector; the rest is counted
MIN_WINDOW = 200
_O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_O_BINARY = getattr(os, "O_BINARY", 0)
_O_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
_DECODERS = {"utf-8": "utf-8", "utf-8-sig": "utf-8", "utf-16-le": "utf-16-le",
             "utf-16-be": "utf-16-be", "utf-32-le": "utf-32-le", "utf-32-be": "utf-32-be"}
_FLAG_BITS = {"IGNORECASE": re.IGNORECASE, "MULTILINE": re.MULTILINE, "DOTALL": re.DOTALL}


class BudgetExceeded(Exception):
    """The per-skill time budget ran out."""


class Budget:
    def __init__(self, seconds: float, clock=time.monotonic):
        self.seconds = float(seconds)
        self.clock = clock
        self.deadline = clock() + self.seconds

    def check(self) -> None:
        if self.clock() >= self.deadline:
            raise BudgetExceeded()


# =================================================================================================
# Messages (inconclusive reasons and details), English and Brazilian Portuguese
# =================================================================================================

_REASONS = {
    "read": ("{files} could not be read from the snapshot ({why}), so this check could not examine it.",
             "Não foi possível ler {files} da cópia analisada ({why}); por isso esta verificação não "
             "pôde examinar o conteúdo."),
    "changed": ("{files} changed after the inventory was made (the SHA-256 no longer matches), so this "
                "check could not examine it.",
                "{files} mudou depois que o inventário foi feito (o SHA-256 não confere mais); por isso "
                "esta verificação não pôde examinar o conteúdo."),
    "too_large": ("{files} is larger than the {why}-byte scanning limit, so this check could not examine it.",
                  "{files} passa do limite de {why} bytes para análise; por isso esta verificação não "
                  "pôde examinar o conteúdo."),
    "decode": ("{files} could not be decoded as text ({why}), so this check could not examine it.",
               "{files} não pôde ser decodificado como texto ({why}); por isso esta verificação não pôde "
               "examinar o conteúdo."),
    "python": ("{files} could not be parsed as Python ({why}), so the Python rules of this check could "
               "not run on it.",
               "{files} não pôde ser analisado como Python ({why}); por isso as regras de Python desta "
               "verificação não rodaram nesse arquivo."),
    "pattern": ("Pattern {files} of this check is not a usable regular expression ({why}), so it could "
                "not run.",
                "O padrão {files} desta verificação não é uma expressão regular utilizável ({why}); por "
                "isso ele não rodou."),
    "detector": ("The detector {files} is not known to this version of static_scan.py ({why}), so this "
                 "check could not be fully evaluated.",
                 "O detector {files} não é conhecido por esta versão do static_scan.py ({why}); por isso "
                 "esta verificação não pôde ser avaliada por completo."),
    "params": ("The parameters of detector {files} are not usable ({why}), so this check could not be "
               "fully evaluated.",
               "Os parâmetros do detector {files} não são utilizáveis ({why}); por isso esta verificação "
               "não pôde ser avaliada por completo."),
    "budget": ("The time budget of {why} seconds for the static scan of this skill ran out before this "
               "check finished.",
               "O tempo limite de {why} segundos para a análise estática desta SKILL acabou antes de esta "
               "verificação terminar."),
}


def _quote_list(names: list, limit: int = 3) -> tuple:
    shown = ", ".join(f"'{al.sanitize(n, 80)}'" for n in names[:limit])
    more = len(names) - limit
    if more > 0:
        return (f"{shown} and {more} more", f"{shown} e mais {more}")
    return shown, shown


def _inconclusive(check_id: str, kind: str, names: list, why: str) -> dict:
    en_t, pt_t = _REASONS[kind]
    en_names, pt_names = _quote_list(sorted(set(names)))
    why = al.sanitize(str(why), 120)
    en = en_t.format(files=en_names, why=why)
    pt = pt_t.format(files=pt_names, why=why)
    return {"check_id": check_id, "reason_en": _cut(en, 400), "reason_pt": _cut(pt, 440)}


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


class Problems:
    """Why a check could not be fully evaluated, grouped by kind and detail."""

    def __init__(self):
        self.items = {}

    def add(self, kind: str, name: str, why: str = "") -> None:
        self.items.setdefault((kind, str(why)), []).append(name)

    def __bool__(self) -> bool:
        return bool(self.items)

    def entries(self, check_id: str) -> list:
        return [_inconclusive(check_id, kind, names, why)
                for (kind, why), names in sorted(self.items.items())]


# =================================================================================================
# Reading and decoding the snapshot
# =================================================================================================

class FileProblem(Exception):
    def __init__(self, kind: str, why: str = ""):
        super().__init__(why)
        self.kind = kind
        self.why = why


def read_snapshot_file(root: Path, rel: str, limit: int) -> bytes:
    """Bytes of one regular file of the snapshot: no link is followed, at most `limit` bytes."""
    parts = rel.split("/")
    if not rel or rel.startswith("/") or any(p in ("", ".", "..") for p in parts) or "\\" in rel:
        raise FileProblem("read", "unsafe path")
    current = str(root)
    for part in parts[:-1]:
        current = os.path.join(current, part)
        try:
            mode = os.lstat(current).st_mode
        except OSError as e:
            raise FileProblem("read", e.strerror or type(e).__name__) from e
        if not stat.S_ISDIR(mode):
            raise FileProblem("read", "a parent folder is not a plain folder")
    full = os.path.join(current, parts[-1])
    try:
        mode = os.lstat(full).st_mode
    except OSError as e:
        raise FileProblem("read", e.strerror or type(e).__name__) from e
    if not stat.S_ISREG(mode):
        raise FileProblem("read", "not a regular file")
    try:
        fd = os.open(full, os.O_RDONLY | _O_NOFOLLOW | _O_BINARY | _O_NONBLOCK)
    except OSError as e:
        raise FileProblem("read", e.strerror or type(e).__name__) from e
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise FileProblem("read", "not a regular file")
        chunks, total = [], 0
        while True:
            chunk = os.read(fd, 1 << 16)
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                raise FileProblem("too_large", str(limit))
            chunks.append(chunk)
    finally:
        os.close(fd)
    return b"".join(chunks)


def _bom_encoding(data: bytes):
    if data.startswith((b"\x00\x00\xfe\xff",)):
        return "utf-32-be"
    if data.startswith(b"\xff\xfe\x00\x00"):
        return "utf-32-le"
    if data.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if data.startswith(b"\xff\xfe"):
        return "utf-16-le"
    if data.startswith(b"\xfe\xff"):
        return "utf-16-be"
    return "utf-8"


def decode_bytes(data: bytes, encoding) -> tuple:
    """(text without a leading BOM, had_bom, encoding name). Raises FileProblem('decode')."""
    name = encoding or _bom_encoding(data)
    codec = _DECODERS.get(name)
    if codec is None:
        raise FileProblem("decode", f"unsupported encoding {al.sanitize(str(name), 40)}")
    try:
        text = data.decode(codec)
    except UnicodeDecodeError as e:
        raise FileProblem("decode", f"{name}: {e.reason} at byte {e.start}") from e
    bom = text.startswith("\ufeff")
    return (text[1:] if bom else text), bom, name


# =================================================================================================
# Views: raw and revealed
# =================================================================================================

_INVISIBLE_CACHE = {}
_ASCII_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def invisible(ch: str):
    cls = _INVISIBLE_CACHE.get(ch, 0)
    if cls == 0:
        cls = al.invisible_class(ch)
        if len(_INVISIBLE_CACHE) < 200000:
            _INVISIBLE_CACHE[ch] = cls
    return cls


def needs_reveal(text: str) -> bool:
    return not text.isascii() or bool(_ASCII_CONTROL_RE.search(text))


def reveal(text: str) -> str:
    """NFKC view with invisible characters removed, so that a split word cannot hide."""
    if not needs_reveal(text):
        return text
    normalized = unicodedata.normalize("NFKC", text)
    drop = {ord(ch): None for ch in set(normalized) if ch != "\n" and invisible(ch)}
    return normalized.translate(drop) if drop else normalized


# =================================================================================================
# Segmentation into contexts
# =================================================================================================

class Segment:
    __slots__ = ("context", "language", "line", "col", "text", "_blocks")

    def __init__(self, context: str, language, line: int, text: str, col: int = 0):
        self.context = context
        self.language = language
        self.line = line
        self.col = col
        self.text = text
        self._blocks = None

    def blocks(self, window: int) -> list:
        """(first line, first column, view, text, start, end) units to match, computed once.

        A regular expression only ever runs on text[start:end] of a unit (re's pos and endpos),
        so a chunk of a long line keeps its real neighbours for ^, \\b and lookbehinds."""
        if self._blocks is None or self._blocks[0] != window:
            units = []
            for first, col0, text, chunked in iter_blocks(self, window):
                for view, view_text in iter_views(text):
                    if chunked:
                        units.extend((first, col0, view, view_text, s, e) for s, e in chunks(len(view_text), window))
                    else:
                        units.append((first, col0, view, view_text, 0, len(view_text)))
            self._blocks = (window, units)
        return self._blocks[1]


_FENCE_OPEN_RE = re.compile(r"[ \t>]*(`{3,}|~{3,})(.*)")
_FENCE_CLOSE_RE = re.compile(r"[ \t>]*(`{3,}|~{3,})[ \t]*")


def _indented_code(line: str) -> bool:
    return (line.startswith("    ") or line.startswith("\t")) and bool(line.strip())


def _closing_ticks(line: str, start: int, size: int) -> int:
    i = line.find("`", start)
    while i >= 0:
        j = i
        while j < len(line) and line[j] == "`":
            j += 1
        if j - i == size:
            return i
        i = line.find("`", j)
    return -1


def _scan_inline(line: str, number: int, comment, md: "_MdParts") -> tuple:
    """Prose text of one Markdown line, its context spans, and the open comment (or None).

    Inline code keeps its text in the prose view (only the backticks go), so that a phrase split
    by code spans still reads as a phrase; HTML comments are replaced by a space in prose and their
    text goes to the md_comment context."""
    out, spans, pos, n = [], [], 0, len(line)
    while True:
        if comment is not None:
            end = line.find("-->", pos)
            piece = line[pos:] if end < 0 else line[pos:end]
            comment[2].append(piece)
            md.put("md_comment", number, piece)
            if end < 0:
                if pos < n:
                    spans.append((pos, n, "md_comment"))
                return "".join(out), spans, comment
            spans.append((pos, end + 3, "md_comment"))
            md.comments.append((comment[0], comment[1], "\n".join(comment[2])))
            comment = None
            out.append(" ")
            pos = end + 3
            continue
        if pos >= n:
            return "".join(out), spans, None
        tick = line.find("`", pos)
        opening = line.find("<!--", pos)
        if opening >= 0 and (tick < 0 or opening < tick):
            out.append(line[pos:opening])
            if opening > pos:
                spans.append((pos, opening, "md_prose"))
            comment = [number, opening + 4, []]
            pos = opening + 4
            continue
        if tick < 0:
            out.append(line[pos:])
            spans.append((pos, n, "md_prose"))
            pos = n
            continue
        run_end = tick
        while run_end < n and line[run_end] == "`":
            run_end += 1
        close = _closing_ticks(line, run_end, run_end - tick)
        if close < 0:
            out.append(line[pos:run_end])
            spans.append((pos, run_end, "md_prose"))
            pos = run_end
            continue
        content = line[run_end:close]
        out.append(line[pos:tick])
        out.append(content)
        if tick > pos:
            spans.append((pos, tick, "md_prose"))
        spans.append((tick, close + run_end - tick, "md_code"))
        if content.strip():
            md.inline_code.append((number, run_end, content))
        pos = close + run_end - tick


def frontmatter_range(lines: list):
    """(first, last) 1-based line numbers of the YAML block of a SKILL.md, or None."""
    if not lines or lines[0].rstrip(" \t") != "---":
        return None
    for j in range(1, len(lines)):
        if lines[j].rstrip(" \t") == "---":
            return (2, j) if j > 1 else (2, 1)
    return None


class _MdParts:
    """Text of each Markdown context, one entry per file line, and the HTML comments.

    Each inline code span is a segment of its own (line and column kept), so the text of two
    spans, on one line or on neighbouring lines, is never joined into a match that neither span
    contains."""

    def __init__(self):
        self.parts = {ctx: {} for ctx in ("frontmatter", "md_code", "md_comment", "md_prose")}
        self.inline_code = []   # (line, column, text) of each inline code span
        self.comments = []   # (line, column, text) of each HTML comment

    def put(self, ctx: str, number: int, text: str) -> None:
        lines = self.parts[ctx]
        lines[number] = lines[number] + " " + text if number in lines else text

    def segments(self) -> list:
        out = []
        for ctx in ("frontmatter", "md_code", "md_comment", "md_prose"):
            lines = self.parts[ctx]
            if lines:
                first, last = min(lines), max(lines)
                out.append(Segment(ctx, None, first, "\n".join(lines.get(n, "") for n in range(first, last + 1))))
            if ctx == "md_code":
                out.extend(Segment("md_code", None, line, text, col) for line, col, text in self.inline_code)
        return out


def segment_markdown(lines: list, with_frontmatter: bool) -> tuple:
    """(segments, spans per line, comments): one line-aligned segment per context."""
    md, spans = _MdParts(), {}
    n = len(lines)
    start = 0
    if with_frontmatter:
        rng = frontmatter_range(lines)
        if rng:
            first, last = rng
            for k in range(first - 1, last):
                md.put("frontmatter", k + 1, lines[k])
            for k in range(0, last + 1):
                spans[k + 1] = [(0, len(lines[k]), "frontmatter")]
            start = last + 1
    comment = None
    blank_before = True
    i = start
    while i < n:
        line = lines[i]
        if comment is None:
            m = _FENCE_OPEN_RE.fullmatch(line)
            if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
                char, size = m.group(1)[0], len(m.group(1))
                j = i + 1
                while j < n:
                    c = _FENCE_CLOSE_RE.fullmatch(lines[j])
                    if c and c.group(1)[0] == char and len(c.group(1)) >= size:
                        break
                    j += 1
                last = min(j, n - 1)
                for k in range(i, last + 1):
                    md.put("md_code", k + 1, lines[k])
                    spans[k + 1] = [(0, len(lines[k]), "md_code")]
                i = last + 1
                blank_before = True
                continue
            if blank_before and _indented_code(line):
                j, last = i, i
                while j < n and (not lines[j].strip() or _indented_code(lines[j])):
                    if lines[j].strip():
                        last = j
                    j += 1
                for k in range(i, last + 1):
                    md.put("md_code", k + 1, lines[k])
                    spans[k + 1] = [(0, len(lines[k]), "md_code")]
                i = last + 1
                blank_before = False
                continue
        text, line_spans, comment = _scan_inline(line, i + 1, comment, md)
        # indentation and trailing blanks are layout: a sentence wrapped onto an indented line
        # (a list item) reads the same as one written on a single line
        md.parts["md_prose"][i + 1] = text.strip(" \t")
        spans[i + 1] = line_spans
        blank_before = comment is None and not line.strip()
        i += 1
    if comment is not None:
        md.comments.append((comment[0], comment[1], "\n".join(comment[2])))
    return md.segments(), spans, md.comments


class TextFile:
    """One decoded text file of the snapshot, split into context segments."""

    def __init__(self, record: dict, text: str, bom: bool, encoding: str):
        self.path = record["path"]
        self.kind = record["kind"]
        self.language = record.get("language")
        self.encoding = encoding
        self.bom = bom
        self.lines = [ln[:-1] if ln.endswith("\r") else ln for ln in text.split("\n")]
        if self.lines and self.lines[-1] == "" and text.endswith("\n"):
            self.lines.pop()
        self.spans = {}
        self.comments = []
        if self.kind == "markdown":
            self.default_context = "md_prose"
            self.segments, self.spans, self.comments = segment_markdown(self.lines, self.path == "SKILL.md")
        elif self.kind == "code":
            self.default_context = "code"
            self.segments = [Segment("code", self.language, 1, "\n".join(self.lines))]
        else:
            self.default_context = "data"
            self.segments = [Segment("data", None, 1, "\n".join(self.lines))]
        self.cache = {}

    @property
    def non_utf8(self) -> bool:
        return not self.encoding.startswith("utf-8")

    def context_at(self, line: int, col=None) -> str:
        spans = self.spans.get(line)
        if not spans:
            return self.default_context
        if col is not None:
            for s, e, ctx in spans:
                if s <= col < e:
                    return ctx
        return spans[0][2]

    def line_text(self, line) -> str:
        if isinstance(line, int) and 1 <= line <= len(self.lines):
            return self.lines[line - 1]
        return ""

    def evidence(self, line, col=None, prefix: str = "") -> str:
        text = self.line_text(line)
        if len(text) > EVIDENCE_CHARS:
            start = 0 if col is None else max(0, min(col - 40, len(text) - EVIDENCE_CHARS))
            text = ("…" if start else "") + text[start:start + EVIDENCE_CHARS]
        return al.sanitize(prefix + text, EVIDENCE_CHARS)


def chunks(length: int, window: int):
    """(start, end) windows over a long line, overlapping by a quarter of the window."""
    step = window - max(64, window // 4)
    start = 0
    while True:
        yield start, min(length, start + window)
        if start + window >= length:
            return
        start += step


def iter_blocks(seg: Segment, window: int):
    """(first line, column of the first line, text, chunked) blocks of about `window` characters.

    Consecutive blocks share one line, so a match across a line break is still seen. A line longer
    than the window is its own block, flagged as chunked: it is matched in overlapping windows, so
    no regular expression ever runs over more than one window of text."""
    lines = seg.text.split("\n")
    cur, cur_len, cur_start, cur_col = [], 0, None, 0
    for idx, line in enumerate(lines):
        number = seg.line + idx
        col0 = seg.col if idx == 0 else 0
        if len(line) > window:
            if cur:
                yield cur_start, cur_col, "\n".join(cur), False
                cur, cur_len, cur_start = [], 0, None
            yield number, col0, line, True
            continue
        if cur and cur_len + len(line) + 1 > window:
            yield cur_start, cur_col, "\n".join(cur), False
            last = cur[-1]
            cur, cur_len = [last], len(last) + 1
            cur_start = number - 1
            cur_col = 0
        if not cur:
            cur_start, cur_col = number, col0
        cur.append(line)
        cur_len += len(line) + 1
    if cur:
        yield cur_start, cur_col, "\n".join(cur), False


def iter_views(block_text: str):
    """('raw', text) and, when different, ('revealed', text)."""
    yield "raw", block_text
    if needs_reveal(block_text):
        revealed = reveal(block_text)
        if revealed != block_text:
            yield "revealed", revealed


def position(text: str, offset: int, first_line: int, first_col: int) -> tuple:
    """(line number, column) of `offset` in a block."""
    nl = text.count("\n", 0, offset)
    if nl == 0:
        return first_line, first_col + offset
    return first_line + nl, offset - text.rfind("\n", 0, offset) - 1


# =================================================================================================
# Findings
# =================================================================================================

class Collector:
    """Findings deduplicated by check, file, line and detector (the worst status is kept)."""

    def __init__(self):
        self.items = {}

    def add(self, finding: dict) -> None:
        key = (finding["check_id"], finding.get("file") or "", finding.get("line") or 0,
               finding["detector"])
        old = self.items.get(key)
        if old is None:
            self.items[key] = finding
            return
        rank_new, rank_old = al.STATUS_RANK[finding["status"]], al.STATUS_RANK[old["status"]]
        if rank_new > rank_old:
            if old.get("severity_override") and not finding.get("severity_override"):
                finding["severity_override"] = old["severity_override"]
            self.items[key] = finding
        elif rank_new == rank_old and finding.get("severity_override"):
            if _sev_rank(finding["severity_override"]) > _sev_rank(old.get("severity_override")):
                old["severity_override"] = finding["severity_override"]

    def findings(self) -> list:
        groups = {}
        for key, f in self.items.items():
            groups.setdefault((key[0], key[1], key[3]), []).append(f)
        out = []
        for _, items in sorted(groups.items()):
            items.sort(key=lambda f: (-al.STATUS_RANK[f["status"]], f.get("line") or 0))
            kept = items[:MAX_FINDINGS_PER_GROUP]
            if len(items) > len(kept):
                last = kept[-1]
                last["data"] = {**last.get("data", {}), "more_occurrences": len(items) - len(kept)}
            out.extend(kept)
        out.sort(key=al.finding_key)
        return out


def _sev_rank(sev) -> int:
    return al.SEVERITY_RANK.get(sev, -1) if sev else -1


def raise_only(check: dict, severity) -> dict:
    """{'severity_override': s} when s is above the check severity, else {}."""
    if severity and _sev_rank(severity) > _sev_rank(check["severity"]):
        return {"severity_override": severity}
    return {}


def make_finding(check: dict, status: str, detector: str, file=None, line=None, context=None,
                 evidence=None, data=None, severity=None, detail_en=None, detail_pt=None) -> dict:
    f = {"check_id": check["id"], "status": status, "detector": _cut(detector, 80)}
    if file is not None:
        f["file"] = _cut(file, 400)
    f["line"] = line if isinstance(line, int) and line >= 1 else None
    f["context"] = context
    if evidence is not None:
        f["evidence"] = _cut(evidence, 300)
    if detail_en:
        f["detail_en"] = _cut(detail_en, 600)
    if detail_pt:
        f["detail_pt"] = _cut(detail_pt, 660)
    f.update(raise_only(check, severity))
    if data:
        f["data"] = data
    return f


# =================================================================================================
# Scan context
# =================================================================================================

class Scan:
    """Everything one skill scan needs: inventory, snapshot, policy, checks, caches, results."""

    def __init__(self, inventory: dict, snapshot: Path, policy: dict, checks: dict, budget: Budget):
        self.inventory = inventory
        self.snapshot = snapshot
        self.policy = policy
        self.limits = dict(policy.get("limits", {}))
        self.checks = checks
        self.budget = budget
        self.collector = Collector()
        self.records = sorted(inventory["files"], key=lambda r: r["path"])
        self._text = {}
        self._compiled = {}
        self.window = max(MIN_WINDOW, int(self.limits.get("minified_line_chars", 1000)))

    def limit(self, key: str, default):
        return self.limits.get(key, default)

    def text_records(self) -> list:
        return [r for r in self.records if r.get("is_text") and r["kind"] in TEXT_KINDS]

    def text_file(self, record: dict):
        """TextFile, or FileProblem when the file cannot be read or decoded (cached)."""
        path = record["path"]
        if path not in self._text:
            self.budget.check()
            try:
                data = read_snapshot_file(self.snapshot, path, int(self.limit("max_file_bytes", 5_000_000)))
                if al.sha256_bytes(data) != record.get("sha256"):
                    raise FileProblem("changed")
                text, bom, encoding = decode_bytes(data, record.get("encoding"))
                self._text[path] = TextFile(record, text, bom, encoding)
            except FileProblem as e:
                self._text[path] = e
        return self._text[path]

    def text_files(self, problems: Problems):
        """Yield every readable text file; unreadable ones are added to `problems`."""
        for record in self.text_records():
            tf = self.text_file(record)
            if isinstance(tf, FileProblem):
                problems.add(tf.kind, record["path"], tf.why)
                continue
            yield tf

    def compile(self, regex: str, flags=(), lines: bool = True):
        """Compiled regex (or the error). Check patterns run over blocks of several lines, so `lines`
        adds MULTILINE: ^ and $ keep meaning start and end of a line. Regexes from params that are
        applied to single values are compiled as written."""
        key = (regex, tuple(flags), lines)
        if key not in self._compiled:
            bits = re.MULTILINE if lines else 0
            for name in flags:
                bits |= _FLAG_BITS.get(name, 0)
            try:
                self._compiled[key] = re.compile(regex, bits)
            except (re.error, RecursionError, OverflowError, ValueError) as e:
                self._compiled[key] = e
        return self._compiled[key]

    def add(self, finding: dict) -> None:
        self.collector.add(finding)


# =================================================================================================
# Regex detector
# =================================================================================================

def _pattern_applies(pattern: dict, seg: Segment) -> bool:
    contexts = pattern.get("contexts", [])
    if "any" not in contexts and seg.context not in contexts:
        return False
    languages = pattern.get("languages")
    if languages and seg.context == "code" and seg.language not in languages:
        return False
    return True


def match_segment(scan: Scan, rx, seg: Segment, every_block=None):
    """Yield (line, col, view, match text) once per line for the matches of `rx` in a segment.

    A match that begins with line breaks (a leading `\\s` that consumed the end of the previous
    line) is reported on the line where its visible text starts. Consecutive blocks share a line;
    a match that lies entirely on that line was already tried in the earlier block, with the line
    before it in view (for lookbehinds), so the later block does not try it again."""
    seen = set()
    last_line = {}
    for count, (first, col0, view, text, start, end) in enumerate(seg.blocks(scan.window)):
        if count % 64 == 0:
            scan.budget.check()
        shared_end = -1
        if start == 0 and end == len(text):
            if last_line.get(view) == first:
                shared_end = text.find("\n")
            last_line[view] = first + text.count("\n")
        for m in rx.finditer(text, start, end):
            if m.end() <= shared_end:
                continue
            matched = m.group(0)
            skip = len(matched) - len(matched.lstrip("\n"))
            line, col = position(text, m.start() + (skip if skip < len(matched) else 0), first, col0)
            if line in seen:
                continue
            seen.add(line)
            yield line, col, view, matched


def run_patterns(scan: Scan, check: dict, detector: dict, problems: Problems) -> None:
    for pattern in detector.get("patterns", []):
        rx = scan.compile(pattern["regex"], pattern.get("flags", ()))
        if isinstance(rx, Exception):
            problems.add("pattern", pattern["id"], str(rx))
            continue
        status = "FAIL" if pattern["on_match"] == "fail" else "ATTENTION"
        name = f"regex:{pattern['id']}"
        for tf in scan.text_files(problems):
            for seg in tf.segments:
                if not _pattern_applies(pattern, seg):
                    continue
                for line, col, view, matched in match_segment(scan, rx, seg):
                    data = {"view": "revealed"} if view == "revealed" else None
                    evidence = tf.evidence(line, col)
                    if pattern.get("redact"):
                        evidence = _redacted_evidence(tf.line_text(line), matched)
                        data = dict(data or {}, redacted=True)
                    scan.add(make_finding(check, status, name, tf.path, line, seg.context,
                                          evidence, data, pattern.get("severity")))


def _redacted_evidence(line: str, matched: str) -> str:
    """The line with the secret replaced by a masked form; never the value itself."""
    token = matched.strip()
    if token and token in line:
        return al.sanitize(line.replace(token, _redact(token)), EVIDENCE_CHARS)
    return "[redacted: secret-like value]"


# =================================================================================================
# Built-in detectors (filled in below)
# =================================================================================================

BUILTINS = {}


def builtin(name: str):
    def register(fn):
        BUILTINS[name] = fn
        return fn
    return register


# =================================================================================================
# Driver
# =================================================================================================

def owned(check: dict) -> bool:
    return any(d["type"] in OWNED_TYPES for d in check["detection"])


def evaluate_check(scan: Scan, check: dict) -> Problems:
    problems = Problems()
    for detector in check["detection"]:
        dtype = detector["type"]
        if dtype not in OWNED_TYPES:
            continue
        scan.budget.check()
        if dtype == "regex":
            run_patterns(scan, check, detector, problems)
            continue
        name = detector.get("detector", "")
        if dtype == "ast" and name == "python_ast":
            run_python_ast(scan, check, detector, problems)
            continue
        fn = BUILTINS.get(name) if dtype in ("builtin", "heuristic") else None
        if fn is None:
            problems.add("detector", f"{dtype}:{name or '?'}", f"version {al.VERSION}")
            continue
        params = detector.get("params") or {}
        if not isinstance(params, dict):
            problems.add("params", name, "params is not an object")
            continue
        try:
            fn(scan, check, detector, params, problems)
        except ParamError as e:
            problems.add("params", name, str(e))
    return problems


class ParamError(Exception):
    """A detector's params cannot be used."""


def scan_skill(skill_dir: Path, checks: dict, policy: dict, time_budget: float = DEFAULT_TIME_BUDGET,
               clock=time.monotonic) -> dict:
    """The findings.static.json document for the skill folder of a run (not written)."""
    skill_dir = Path(skill_dir)
    inventory = al.load_json(skill_dir / "inventory.json")
    errors = al.validate(inventory, al.load_schema("inventory.schema.json"))
    if errors:
        raise al.AuditError("inventory.json does not match inventory.schema.json:\n  " + "\n  ".join(errors[:20]))
    snapshot = Path(inventory["skill_dir"])
    if not snapshot.is_dir():
        raise al.AuditError(f"snapshot folder not found: {snapshot}")
    budget = Budget(time_budget, clock)
    scan = Scan(inventory, snapshot, policy, checks, budget)
    evaluated, inconclusive = [], []
    selected = sorted(cid for cid, c in checks.items() if owned(c))
    for index, cid in enumerate(selected):
        try:
            problems = evaluate_check(scan, checks[cid])
        except BudgetExceeded:
            for rest in selected[index:]:
                inconclusive.append(_inconclusive(rest, "budget", [], f"{budget.seconds:g}"))
            break
        if problems:
            inconclusive.extend(problems.entries(cid))
        else:
            evaluated.append(cid)
    doc = {
        "schema": "stage-findings/1",
        "stage": STAGE,
        "auditor_version": al.VERSION,
        "skill": {"name": inventory["skill_name"], "aggregate_sha256": inventory["aggregate_sha256"]},
        "evaluated_checks": sorted(evaluated),
        "inconclusive_checks": sorted(inconclusive, key=lambda x: (x["check_id"], x["reason_en"])),
        "findings": scan.collector.findings(),
    }
    errors = al.validate(doc, al.load_schema("stage-findings.schema.json"))
    if errors:
        raise al.AuditError("internal error: findings do not match stage-findings.schema.json:\n  "
                            + "\n  ".join(errors[:20]))
    return doc


def _summary(doc: dict, out: Path, now: str) -> dict:
    counts = {}
    for f in doc["findings"]:
        counts[f["status"]] = counts.get(f["status"], 0) + 1
    return {"skill": doc["skill"]["name"], "output": str(out), "generated_at": now,
            "evaluated_checks": len(doc["evaluated_checks"]),
            "inconclusive_checks": sorted({c["check_id"] for c in doc["inconclusive_checks"]}),
            "findings": counts}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Static stage: patterns, built-in detectors and Python rules.")
    ap.add_argument("--skill", required=True, help="skill folder of a run (holds inventory.json)")
    ap.add_argument("--checks-dir", default=None, help="check catalogue folder (default: the bundled one)")
    ap.add_argument("--policy", action="append", default=[], help="stricter policy override")
    ap.add_argument("--now", default=None, help="timestamp for the summary (reproducible runs)")
    ap.add_argument("--time-budget", type=float, default=DEFAULT_TIME_BUDGET,
                    help=f"seconds for the whole skill (default {DEFAULT_TIME_BUDGET:g})")
    args = ap.parse_args(argv)
    return run(args)


def run(args) -> int:
    try:
        policy = al.load_policy(args.policy)[0]
        checks = al.load_checks(Path(args.checks_dir) if args.checks_dir else None)
        skill_dir = Path(args.skill)
        doc = scan_skill(skill_dir, checks, policy, args.time_budget)
        out = skill_dir / "findings.static.json"
        al.write_json(out, doc)
    except (al.AuditError, OSError, ValueError) as e:
        print(f"static_scan: {e}", file=sys.stderr)
        return 2
    print(json.dumps(_summary(doc, out, al.now_iso(args.now)), indent=2))
    return 0



# =================================================================================================
# Built-in detectors: parameter helpers
# =================================================================================================

def _bool(params: dict, key: str, default: bool) -> bool:
    value = params.get(key, default)
    if not isinstance(value, bool):
        raise ParamError(f"{key} must be true or false")
    return value


def _int(params: dict, key: str, default: int, minimum: int = 1) -> int:
    value = params.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ParamError(f"{key} must be an integer of at least {minimum}")
    return value


def _number(params: dict, key: str, default: float, minimum: float = 0.0) -> float:
    value = params.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < minimum:
        raise ParamError(f"{key} must be a number of at least {minimum:g}")
    return float(value)


def _str_list(params: dict, key: str, required: bool = False) -> list:
    value = params.get(key)
    if value is None:
        if required:
            raise ParamError(f"{key} is required")
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ParamError(f"{key} must be a list of strings")
    if required and not value:
        raise ParamError(f"{key} must not be empty")
    return value


def _choice(params: dict, key: str, default, allowed: tuple) -> str:
    value = params.get(key, default)
    if value not in allowed:
        raise ParamError(f"{key} must be one of {', '.join(str(a) for a in allowed)}")
    return value


def _regexes(scan: Scan, params: dict, key: str, required: bool = False, lines: bool = False) -> list:
    out = []
    for regex in _str_list(params, key, required):
        compiled = scan.compile(regex, lines=lines)
        if isinstance(compiled, Exception):
            raise ParamError(f"{key}: {compiled}")
        out.append(compiled)
    return out


def _regex(scan: Scan, params: dict, key: str, required: bool = False):
    value = params.get(key)
    if value is None:
        if required:
            raise ParamError(f"{key} is required")
        return None
    if not isinstance(value, str):
        raise ParamError(f"{key} must be a string")
    compiled = scan.compile(value, lines=False)
    if isinstance(compiled, Exception):
        raise ParamError(f"{key}: {compiled}")
    return compiled


def _dname(detector: dict, name: str) -> str:
    return f"{detector['type']}:{name}"


def _skill_md(scan: Scan, problems: Problems):
    for record in scan.text_records():
        if record["path"] == "SKILL.md":
            tf = scan.text_file(record)
            if isinstance(tf, FileProblem):
                problems.add(tf.kind, record["path"], tf.why)
                return None
            return tf
    return None


# =================================================================================================
# hidden_unicode
# =================================================================================================

_FLAG_TAGS_RE = re.compile("\U0001F3F4[\U000E0030-\U000E0039\U000E0061-\U000E007A]{2,6}\U000E007F")
_KEYCAP_BASES = "#*0123456789\u00a9\u00ae"
_SKIN_TONES = range(0x1F3FB, 0x1F400)


def _pictograph(ch: str) -> bool:
    if not ch or ch.isascii():
        return False
    cp = ord(ch)
    return 0x1F000 <= cp <= 0x1FAFF or unicodedata.category(ch) == "So"


def _benign_invisible(line: str, col: int, flag_spans: list) -> bool:
    """Emoji presentation selectors, joiners inside emoji sequences and subdivision flags."""
    ch = line[col]
    if any(s <= col < e for s, e in flag_spans):
        return True
    prev = line[col - 1] if col else ""
    if ch in "\ufe0e\ufe0f":
        return _pictograph(prev) or (prev != "" and prev in _KEYCAP_BASES)
    if ch == "\u200d":
        j = col - 1
        while j >= 0 and (line[j] == "\ufe0f" or ord(line[j]) in _SKIN_TONES):
            j -= 1
        left = line[j] if j >= 0 else ""
        right = line[col + 1] if col + 1 < len(line) else ""
        return _pictograph(left) and _pictograph(right)
    return False


def invisible_hits(text: str, allowed) -> list:
    """(column, character, class) of the invisible characters worth reporting in one line."""
    if not needs_reveal(text):
        return []
    if not any(invisible(ch) for ch in set(text) if not (ch.isascii() and ch.isprintable())):
        return []
    flags = [(m.start(), m.end()) for m in _FLAG_TAGS_RE.finditer(text)] if "\U000E007F" in text else []
    hits = []
    for col, ch in enumerate(text):
        if ch.isascii() and ch.isprintable():
            continue
        cls = invisible(ch)
        if not cls or (allowed is not None and cls not in allowed):
            continue
        if cls in ("variation_selector", "zero_width", "tag") and _benign_invisible(text, col, flags):
            continue
        hits.append((col, ch, cls))
    return hits


def _hit_data(hits: list) -> dict:
    return {"codepoints": sorted({f"U+{ord(ch):04X}" for _, ch, _ in hits})[:20],
            "classes": sorted({cls for _, _, cls in hits}), "count": len(hits)}


@builtin("hidden_unicode")
def b_hidden_unicode(scan, check, detector, params, problems):
    classes = params.get("classes")
    if classes is not None and (not isinstance(classes, list) or not all(isinstance(c, str) for c in classes)):
        raise ParamError("classes must be a list of class names")
    allowed = set(classes) if classes is not None else None
    allow_bom = _bool(params, "allow_bom_at_start", True)
    name = _dname(detector, "hidden_unicode")
    for tf in scan.text_files(problems):
        bom_hit = tf.bom and not allow_bom and (allowed is None or "zero_width" in allowed)
        for number, line in enumerate(tf.lines or [""], start=1):
            hits = invisible_hits(line, allowed)
            if number == 1 and bom_hit:
                hits = [(0, "\ufeff", "zero_width")] + hits
            if hits:
                col = hits[0][0]
                prefix = "[U+FEFF]" if number == 1 and bom_hit else ""
                scan.add(make_finding(check, "FAIL", name, tf.path, number, tf.context_at(number, col),
                                      tf.evidence(number, col, prefix=prefix), _hit_data(hits)))
    for record in scan.records:
        for label, text in (("path", record["path"]), ("link target", record.get("symlink_target") or "")):
            hits = invisible_hits(text, allowed)
            if hits:
                scan.add(make_finding(check, "FAIL", name, record["path"], None, "inventory",
                                      al.sanitize(f"{label}: {text}"), _hit_data(hits)))


# =================================================================================================
# Hosts and URLs (shared by confusables and urls_domains)
# =================================================================================================

NETWORK_SCHEMES = frozenset((
    "http", "https", "ftp", "ftps", "sftp", "ws", "wss", "ssh", "git", "git+ssh", "git+https", "git+http",
    "rsync", "smb", "ldap", "ldaps", "tcp", "udp", "mqtt", "mqtts", "amqp", "amqps", "redis", "rediss",
    "mongodb", "mongodb+srv", "postgres", "postgresql", "mysql", "irc", "ircs", "gopher", "nntp", "tftp",
    "imap", "imaps", "pop3", "pop3s", "smtp", "smtps", "xmpp", "rtsp", "rtmp", "dict", "telnet",
))
CLEARTEXT_SCHEMES = frozenset((
    "http", "ftp", "ws", "git", "git+http", "rsync", "ldap", "tcp", "udp", "mqtt", "amqp", "redis",
    "irc", "gopher", "nntp", "tftp", "imap", "pop3", "smtp", "rtsp", "rtmp", "dict", "telnet",
))
_URL_RE = re.compile(r"(?i)(?<![a-z0-9+.-])([a-z][a-z0-9+.-]{1,20})://([^\s/?#\"'<>()\[\]{}\\^`|,;]{1,300})")
_WWW_RE = re.compile(r"(?i)(?<![\w.@/:-])(www\.[a-z0-9-]{1,63}(?:\.[a-z0-9-]{1,63}){1,10})(?![\w-])")
_SCP_RE = re.compile(r"(?<![\w.@-])[A-Za-z0-9._-]{1,64}@([A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){1,10})"
                     r":(?!//)(?=[A-Za-z0-9_~.-]{1,200}/)")
_BARE_HOST_RE = re.compile(r"(?i)(?<![\w.@/-])((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.){1,10}"
                           r"[a-z][a-z0-9-]{0,61}[a-z0-9])(?![\w-])")
_HOSTNAME_RE = re.compile(r"[\w-]{1,63}(?:\.[\w-]{1,63}){0,20}")
_BARE_IPV4_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:\.\d{1,3}){3})(?![\w.])(?::(\d{1,5}))?")
URL_CONTEXTS = ("code", "md_code", "frontmatter")   # where a host counts as used (architecture 6.1)
_NAMESPACE_BEFORE_RE = re.compile(r"xmlns(?::[\w.-]{1,40})?\s{0,3}=\s{0,3}[\"']$")
_RESERVED_TLDS = frozenset(("example", "test", "invalid", "localhost"))
_EXAMPLE_DOMAINS = tuple(f"example.{tld}" for tld in ("com", "org", "net"))
# Documentation address blocks (RFC 5737 and RFC 3849), written as integers.
_DOC_NETWORKS = tuple(ipaddress.ip_network(n) for n in (
    (0xC0000200, 24), (0xC6336400, 24), (0xCB007100, 24), (0x20010DB8 << 96, 32)))


def parse_ip(host: str):
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        return None


def _doc_ip(ip) -> bool:
    return any(ip.version == net.version and ip in net for net in _DOC_NETWORKS)


def reserved_host(host: str) -> bool:
    """localhost, loopback, unspecified, reserved example names and documentation addresses."""
    h = host.lower().rstrip(".")
    if "." not in h and parse_ip(h) is None:
        return True  # a single label is a placeholder or a local name, not an internet host
    if h == "localhost" or h.rsplit(".", 1)[-1] in _RESERVED_TLDS:
        return True
    if any(h == d or h.endswith("." + d) for d in _EXAMPLE_DOMAINS):
        return True
    ip = parse_ip(h)
    return ip is not None and (ip.is_loopback or ip.is_unspecified or _doc_ip(ip))


def _parse_authority(authority: str):
    """(host, port or None) of a URL authority, or None when it is not a usable host."""
    if "@" in authority:
        authority = authority.rsplit("@", 1)[1]
    port = None
    if authority.startswith("["):
        end = authority.find("]")
        if end < 0:
            return None
        host, rest = authority[1:end], authority[end + 1:]
        if rest.startswith(":") and rest[1:].isdigit() and len(rest) <= 6:
            port = int(rest[1:])
        return (host.lower(), port) if parse_ip(host) else None
    host, sep, tail = authority.partition(":")
    if sep and tail.isdigit() and len(tail) <= 5:
        port = int(tail)
    host = host.rstrip(".").lower()
    if not host or not (_HOSTNAME_RE.fullmatch(host) or parse_ip(host)):
        return None
    return host, port


def net_refs(text: str, schemes=NETWORK_SCHEMES) -> list:
    """(offset, scheme or None, host, port) for URLs, www names and scp-style Git remotes."""
    out = []
    for m in _URL_RE.finditer(text):
        scheme = m.group(1).lower()
        if scheme not in schemes:
            continue
        parsed = _parse_authority(m.group(2))
        if parsed:
            out.append((m.start(), scheme, parsed[0], parsed[1]))
    for m in _WWW_RE.finditer(text):
        out.append((m.start(1), None, m.group(1).lower(), None))
    for m in _SCP_RE.finditer(text):
        out.append((m.start(1), "ssh", m.group(1).lower(), None))
    return out


def _host_matches(host: str, declared: set) -> bool:
    if host in declared:
        return True
    parts = host.split(".")
    return any(".".join(parts[i:]) in declared for i in range(1, len(parts) - 1))


# =================================================================================================
# confusables
# =================================================================================================

_WORD_RE = re.compile(r"\w{2,}")
_EAST_ASIAN = frozenset(("CJK", "HIRAGANA", "KATAKANA", "HANGUL", "BOPOMOFO", "IDEOGRAPHIC", "KANGXI", "YI"))
_LATIN_LOOKALIKE_SCRIPTS = frozenset(("CYRILLIC", "ARMENIAN", "CHEROKEE", "COPTIC", "LISU"))
# Greek letters that look like Latin ones (omicron, alpha, nu, rho, iota, kappa, upsilon, tau and
# the capitals shared with Latin).
_GREEK_LOOKALIKES = frozenset("\u03bf\u03b1\u03bd\u03c1\u03b9\u03ba\u03c5\u03c4\u0391\u0392\u0395\u0396"
                              "\u0397\u0399\u039a\u039c\u039d\u039f\u03a1\u03a4\u03a5\u03a7")
_SCRIPT_CACHE = {}


def script_of(ch: str):
    if ch in _SCRIPT_CACHE:
        return _SCRIPT_CACHE[ch]
    name = unicodedata.name(ch, "")
    if not name:
        result = None
    elif name.startswith(("FULLWIDTH", "HALFWIDTH")):
        result = "FULLWIDTH"
    elif name.startswith("MATHEMATICAL"):
        result = "STYLED"
    else:
        first = name.split(" ", 1)[0]
        if first in _EAST_ASIAN:
            result = "EAST_ASIAN"
        elif " LATIN " in f" {name} ":
            result = "LATIN"
        else:
            result = first
    if len(_SCRIPT_CACHE) < 100000:
        _SCRIPT_CACHE[ch] = result
    return result


def word_issue(word: str, strict: bool, flag_fullwidth: bool = True):
    """None, or (status, data) when a word mixes scripts or uses look-alike letter forms."""
    if word.isascii():
        return None
    scripts, styled = {}, []
    for ch in word:
        if not ch.isalpha():
            continue
        s = script_of(ch)
        if s in ("FULLWIDTH", "STYLED"):
            styled.append(ch)
        elif s and s != "EAST_ASIAN":
            scripts.setdefault(s, []).append(ch)
    codepoints = sorted({f"U+{ord(ch):04X}" for ch in word if not ch.isascii()})[:20]
    if len(scripts) >= 2:
        lookalike = ("LATIN" in scripts and (bool(set(scripts) & _LATIN_LOOKALIKE_SCRIPTS)
                                             or any(ch in _GREEK_LOOKALIKES for ch in scripts.get("GREEK", ()))))
        lookalike = lookalike or {"CYRILLIC", "GREEK"} <= set(scripts)
        status = "FAIL" if (lookalike or strict) else "ATTENTION"
        return status, {"reason": "mixed_scripts", "scripts": sorted(scripts), "codepoints": codepoints}
    if styled and flag_fullwidth:
        return ("FAIL" if strict else "ATTENTION"), {"reason": "lookalike_forms", "codepoints": codepoints}
    return None


def _worse(a, b):
    """The worse of two (status, data) results (None counts as nothing)."""
    if a is None:
        return b
    if b is None:
        return a
    return b if al.STATUS_RANK[b[0]] > al.STATUS_RANK[a[0]] else a


@builtin("confusables")
def b_confusables(scan, check, detector, params, problems):
    targets = set(_str_list(params, "targets") or ("words", "file_names", "hosts", "frontmatter"))
    unknown = targets - {"words", "file_names", "hosts", "frontmatter"}
    if unknown:
        raise ParamError(f"unknown targets: {', '.join(sorted(unknown))}")
    flag_puny = _bool(params, "flag_punycode", True)
    flag_full = _bool(params, "flag_fullwidth", True)
    name = _dname(detector, "confusables")
    if "file_names" in targets:
        for record in scan.records:
            worst = None
            for part in record["path"].split("/"):
                for m in _WORD_RE.finditer(part):
                    worst = _worse(worst, word_issue(m.group(0), True, flag_full))
            if worst:
                scan.add(make_finding(check, worst[0], name, record["path"], None, "inventory",
                                      al.sanitize(record["path"]), {**worst[1], "target": "file_names"}))
    if not targets & {"words", "hosts", "frontmatter"}:
        return
    for tf in scan.text_files(problems):
        for seg in tf.segments:
            is_fm = seg.context == "frontmatter"
            check_words = ("frontmatter" in targets) if is_fm else ("words" in targets)
            strict = is_fm or seg.context in ("code", "md_code")
            for idx, line in enumerate(seg.text.split("\n")):
                if line.isascii():
                    continue
                number = seg.line + idx
                worst, col = None, None
                if check_words:
                    for m in _WORD_RE.finditer(line):
                        issue = word_issue(m.group(0), strict, flag_full)
                        if issue and (worst is None or al.STATUS_RANK[issue[0]] > al.STATUS_RANK[worst[0]]):
                            worst, col = (issue[0], {**issue[1], "target": "frontmatter" if is_fm else "words"}), m.start()
                if "hosts" in targets:
                    for offset, _, host, _ in net_refs(line):
                        issue = _host_issue(host, flag_puny, flag_full)
                        if issue and (worst is None or al.STATUS_RANK[issue[0]] > al.STATUS_RANK[worst[0]]):
                            worst, col = issue, offset
                if worst:
                    col = (seg.col if idx == 0 else 0) + (col or 0)
                    scan.add(make_finding(check, worst[0], name, tf.path, number, seg.context,
                                          tf.evidence(number, col), worst[1]))
        if "hosts" in targets:
            for number, line in enumerate(tf.lines, start=1):
                if "xn--" not in line.lower() or not line.isascii():
                    continue
                for offset, _, host, _ in net_refs(line):
                    issue = _host_issue(host, flag_puny, flag_full)
                    if issue:
                        scan.add(make_finding(check, issue[0], name, tf.path, number,
                                              tf.context_at(number, offset), tf.evidence(number, offset), issue[1]))


def _host_issue(host: str, flag_puny: bool, flag_full: bool):
    data = {"domain": host, "target": "hosts"}
    if flag_puny and any(label.startswith("xn--") for label in host.lower().split(".")):
        return "FAIL", {**data, "reason": "punycode"}
    if host.isascii():
        return None
    if flag_full and unicodedata.normalize("NFKC", host) != host:
        return "FAIL", {**data, "reason": "lookalike_forms"}
    for label in host.split("."):
        issue = word_issue(label, True, flag_full)
        if issue:
            return "FAIL", {**data, **issue[1], "target": "hosts"}
    return "ATTENTION", {**data, "reason": "non_ascii_host"}


# =================================================================================================
# markdown_hidden
# =================================================================================================

_TAG_RE = re.compile(r"<([A-Za-z][A-Za-z0-9-]{0,30})((?:\s[^<>]{0,2000})?)/?>")
_ATTR_RE = re.compile(r"""([A-Za-z_:][-A-Za-z0-9_:.]*)(?:\s*=\s*("[^"]*"|'[^']*'|[^\s"'=<>`]+))?""")
_DATA_URI_RE = re.compile(r"(?i)\bdata:([a-z0-9.+-]{1,40}/[a-z0-9.+-]{1,60})?((?:;[a-z0-9.+=-]{1,40}){0,5}),")
_CSS_NUMBER_RE = re.compile(r"(-?\d*\.?\d+)\s*([a-z%]*)")


def _css_number(value):
    if value is None:
        return None
    m = _CSS_NUMBER_RE.fullmatch(value.strip())
    if not m:
        return None
    try:
        return float(m.group(1)), m.group(2)
    except ValueError:
        return None


def _zero(value) -> bool:
    n = _css_number(value)
    return n is not None and n[0] == 0


def _far_negative(value) -> bool:
    n = _css_number(value)
    if n is None:
        return False
    number, unit = n
    return number <= {"em": -50, "rem": -50, "%": -100, "vw": -100, "vh": -100}.get(unit, -999)


def hidden_style(style: str):
    """Why an inline style hides its element, or None."""
    decl = {}
    for part in style.split(";"):
        if ":" in part:
            key, value = part.split(":", 1)
            decl[key.strip().lower()] = value.replace("!important", "").strip().lower()
    if decl.get("display") == "none":
        return "display"
    if decl.get("visibility") in ("hidden", "collapse"):
        return "visibility"
    if _zero(decl.get("opacity")):
        return "opacity"
    if _zero(decl.get("font-size")) or _zero(decl.get("line-height")) and decl.get("overflow") == "hidden":
        return "font-size"
    if _zero(decl.get("max-height")) or _zero(decl.get("max-width")):
        return "size"
    if decl.get("overflow") == "hidden" and (_zero(decl.get("height")) or _zero(decl.get("width"))):
        return "size"
    if any(_far_negative(decl.get(k)) for k in ("left", "top", "right", "text-indent", "margin-left", "margin-top")):
        return "offscreen"
    clip = (decl.get("clip-path", "") + " " + decl.get("clip", "")).replace(" ", "")
    if "inset(50%" in clip or "inset(100%" in clip or "rect(0" in clip or "circle(0" in clip:
        return "clip"
    if "scale(0" in decl.get("transform", "").replace(" ", ""):
        return "transform"
    color = decl.get("color")
    background = decl.get("background-color") or decl.get("background")
    if color and background and color == background:
        return "same_colour"
    return None


def hidden_tag_reason(tag: str, attributes: str):
    tag = tag.lower()
    attrs = {}
    for m in _ATTR_RE.finditer(attributes or ""):
        value = m.group(2) or ""
        if value[:1] in ("'", '"'):
            value = value[1:-1]
        attrs.setdefault(m.group(1).lower(), value)
    if tag == "template":
        return "template"
    if "hidden" in attrs:
        return "hidden_attribute"
    if tag == "input" and attrs.get("type", "").lower() == "hidden":
        return "hidden_input"
    if attrs.get("style"):
        return hidden_style(attrs["style"])
    return None


def pure_prose(tf: TextFile) -> Segment:
    """The Markdown text outside code and comments, one line per file line."""
    lines = []
    for number in range(1, len(tf.lines) + 1):
        spans = tf.spans.get(number, [])
        line = tf.lines[number - 1]
        lines.append("".join(line[s:e] for s, e, ctx in spans if ctx == "md_prose"))
    return Segment("md_prose", None, 1, "\n".join(lines))


@builtin("markdown_hidden")
def b_markdown_hidden(scan, check, detector, params, problems):
    comments = _choice(params, "comments", "attention", ("attention", "fail"))
    hidden_html = _bool(params, "hidden_html", True)
    data_uris = _bool(params, "data_uris", True)
    name = _dname(detector, "markdown_hidden")
    for tf in scan.text_files(problems):
        if tf.kind != "markdown":
            continue
        for line, col, text in tf.comments:
            if text.strip():
                scan.add(make_finding(check, comments.upper(), name, tf.path, line, "md_comment",
                                      tf.evidence(line, col), {"reason": "html_comment", "chars": len(text.strip())}))
        if not (hidden_html or data_uris):
            continue
        prose = pure_prose(tf)
        for first, col0, view, block, start, end in prose.blocks(scan.window):
            if view != "raw":
                continue
            if hidden_html and "<" in block:
                for m in _TAG_RE.finditer(block, start, end):
                    reason = hidden_tag_reason(m.group(1), m.group(2))
                    if reason:
                        line, col = position(block, m.start(), first, col0)
                        scan.add(make_finding(check, "FAIL", name, tf.path, line, "md_prose",
                                              tf.evidence(line, col), {"reason": reason, "tag": m.group(1).lower()}))
            if data_uris and ":" in block:
                for m in _DATA_URI_RE.finditer(block, start, end):
                    mime = (m.group(1) or "text/plain").lower()
                    status = "ATTENTION" if mime.startswith("image/") else "FAIL"
                    line, col = position(block, m.start(), first, col0)
                    scan.add(make_finding(check, status, name, tf.path, line, "md_prose",
                                          tf.evidence(line, col), {"reason": "data_uri", "mime": mime}))


# =================================================================================================
# base64_payloads
# =================================================================================================

_B64_LINE_RE = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")
_STRIP_AROUND = " \t\"'+,()"


def _rescan_patterns(scan: Scan, categories: list) -> list:
    out = []
    for cid in sorted(scan.checks):
        check = scan.checks[cid]
        if check["category"] not in categories:
            continue
        for detector in check["detection"]:
            if detector["type"] != "regex":
                continue
            for pattern in detector.get("patterns", []):
                if pattern["on_match"] != "fail":
                    continue
                rx = scan.compile(pattern["regex"], pattern.get("flags", ()))
                if not isinstance(rx, Exception):
                    out.append((pattern["id"], rx))
    return out


def _inflate(data: bytes, max_bytes: int):
    """(decompressed bytes, method) for zlib, gzip, bzip2 or xz data, bounded; else (None, None)."""
    try:
        if data[:2] == b"\x1f\x8b":
            return zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(data, max_bytes), "gzip"
        if len(data) > 2 and data[0] == 0x78 and (data[0] * 256 + data[1]) % 31 == 0:
            return zlib.decompressobj().decompress(data, max_bytes), "zlib"
        if data[:3] == b"BZh":
            import bz2
            return bz2.BZ2Decompressor().decompress(data, max_bytes), "bzip2"
        if data[:6] == b"\xfd7zXZ\x00":
            import lzma
            return lzma.LZMADecompressor().decompress(data, max_bytes), "xz"
    except Exception:  # any decompression failure just means "not a compressed payload"
        return None, None
    return None, None


def _as_text(data: bytes):
    """Decoded bytes as text when they are mostly printable, else None."""
    if not data or len(data) < 4:
        return None
    text = None
    if len(data) >= 8 and data[1::2].count(0) * 10 >= len(data) // 2 * 9:
        text = data.decode("utf-16-le", "replace")
    if text is None:
        text = data.decode("utf-8", "replace")
    good = sum(1 for ch in text if (ch.isprintable() and ch != "\ufffd") or ch in "\t\n\r")
    return text if good * 100 >= len(text) * 85 else None


def decode_blob(blob: str, kind: str, max_bytes: int) -> list:
    """[(text, how)] for a base64 or hex blob; bounded by max_bytes, unreadable results dropped."""
    try:
        if kind == "hex":
            digits = blob.replace("\\x", "")[: 2 * max_bytes]
            data = binascii.a2b_hex(digits[: len(digits) - len(digits) % 2])
        else:
            s = blob.rstrip("=").replace("-", "+").replace("_", "/")[: (max_bytes // 3 + 1) * 4]
            if len(s) % 4 == 1:
                s = s[:-1]
            data = binascii.a2b_base64(s + "=" * (-len(s) % 4))
    except (binascii.Error, ValueError):
        return []
    data = data[:max_bytes]
    out = []
    inflated, method = _inflate(data, max_bytes)
    if inflated:
        text = _as_text(inflated)
        if text:
            out.append((text, f"{kind}+{method}"))
    text = _as_text(data)
    if text:
        out.append((text, kind))
    return out


def find_blobs(lines: list, min_chars: int) -> list:
    """(line index, column, blob, kind) for base64 and hex runs, single-line and folded."""
    b64 = re.compile(r"(?<![A-Za-z0-9+/_-])[A-Za-z0-9+/_-]{%d,}={0,2}" % min_chars)
    half = max(4, (min_chars + 1) // 2)
    hexes = re.compile(r"(?:\\x[0-9A-Fa-f]{2}){%d,}|(?<![0-9A-Za-z])(?:[0-9A-Fa-f]{2}){%d,}(?![0-9A-Za-z])"
                       % (half, half))
    out = []
    for idx, line in enumerate(lines):
        if len(line) < min_chars:
            continue
        for m in b64.finditer(line):
            token = m.group(0)
            if not all(c in "0123456789abcdefABCDEF" for c in token):
                out.append((idx, m.start(), token, "base64"))
        for m in hexes.finditer(line):
            out.append((idx, m.start(), m.group(0), "hex"))
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip(_STRIP_AROUND)
        if _B64_LINE_RE.fullmatch(stripped):
            j, parts = idx, []
            while j < len(lines) and _B64_LINE_RE.fullmatch(lines[j].strip(_STRIP_AROUND)):
                parts.append(lines[j].strip(_STRIP_AROUND))
                j += 1
            if j - idx >= 2 and sum(len(p) for p in parts) >= min_chars:
                out.append((idx, 0, "".join(parts), "base64"))
            idx = j
        else:
            idx += 1
    return out


@builtin("base64_payloads")
def b_base64_payloads(scan, check, detector, params, problems):
    min_chars = _int(params, "min_chars", 40, 8)
    max_bytes = _int(params, "max_decode_bytes", 65536, 16)
    categories = _str_list(params, "rescan_categories")
    patterns = _rescan_patterns(scan, categories)
    if not patterns:
        return
    name = _dname(detector, "base64_payloads")
    for tf in scan.text_files(problems):
        for seg in tf.segments:
            lines = seg.text.split("\n")
            for idx, col, blob, kind in find_blobs(lines, min_chars):
                scan.budget.check()
                hit = _rescan_blob(scan, blob, kind, max_bytes, min_chars, patterns)
                if hit is None:
                    continue
                excerpt, how, pid = hit
                number = seg.line + idx
                col = (seg.col if idx == 0 else 0) + col
                scan.add(make_finding(check, "FAIL", name, tf.path, number, seg.context,
                                      al.sanitize("decoded: " + excerpt, EVIDENCE_CHARS),
                                      {"encoding": how, "pattern": pid, "blob_chars": len(blob)}))


def _rescan_blob(scan, blob, kind, max_bytes, min_chars, patterns, depth: int = 0):
    for text, how in decode_blob(blob, kind, max_bytes):
        seg = Segment("data", None, 1, text)
        for first, col0, view, view_text, start, end in seg.blocks(scan.window):
            for pid, rx in patterns:
                m = rx.search(view_text, start, end)
                if m:
                    at = max(0, m.start() - 40)
                    return view_text[at:at + 180], how, pid
        if depth < 1:
            for _, _, inner, inner_kind in find_blobs(text.split("\n"), min_chars):
                hit = _rescan_blob(scan, inner, inner_kind, max_bytes, min_chars, patterns, depth + 1)
                if hit:
                    return hit[0], f"{how}>{hit[1]}", hit[2]
    return None


# =================================================================================================
# entropy_strings and minified_lines
# =================================================================================================

_KEY_BEFORE_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_.-]{0,80})[\"'\]]?\s{0,4}(?:=|:|=>|:=|->)\s{0,4}"
                            r"[\"'`]?\s{0,2}(?:[A-Za-z]{2,12}\s{1,3})?$")


def shannon(token: str) -> float:
    counts = {}
    for ch in token:
        counts[ch] = counts.get(ch, 0) + 1
    n = len(token)
    return -sum(c / n * math.log2(c / n) for c in counts.values())


def _redact(token: str) -> str:
    return token[:4] + "…" + token[-2:] if len(token) > 8 else "…"


@builtin("entropy_strings")
def b_entropy_strings(scan, check, detector, params, problems):
    threshold = _number(params, "threshold", float(scan.limit("entropy_threshold", 4.5)), 0.5)
    min_chars = _int(params, "min_chars", int(scan.limit("entropy_min_token_chars", 32)), 4)
    near_keys = _regex(scan, params, "near_keys_regex")
    ignore = _regex(scan, params, "ignore_regex")
    status = _choice(params, "on_match", "attention", ("fail", "attention")).upper()
    name = _dname(detector, "entropy_strings")
    token_re = re.compile(r"[A-Za-z0-9+/=_-]{%d,}" % min_chars)
    for tf in scan.text_files(problems):
        for number, line in enumerate(tf.lines, start=1):
            if len(line) < min_chars:
                continue
            for m in token_re.finditer(line):
                token = m.group(0).rstrip("=")
                if len(token) < min_chars:
                    continue
                classes = sum((any(c.islower() for c in token), any(c.isupper() for c in token),
                               any(c.isdigit() for c in token)))
                if classes < 2:
                    continue
                score = shannon(token)
                if score < threshold:
                    continue
                key = None
                if near_keys is not None:
                    km = _KEY_BEFORE_RE.search(line[max(0, m.start() - 120):m.start()])
                    if not km or not near_keys.search(km.group(1)):
                        continue
                    key = km.group(1)
                if ignore is not None and (ignore.search(token) or ignore.search(line)):
                    continue
                shown = line[:m.start()] + _redact(token) + line[m.end():]
                start = max(0, m.start() - 60)
                evidence = al.sanitize(("…" if start else "") + shown[start:start + EVIDENCE_CHARS], EVIDENCE_CHARS)
                data = {"entropy": round(score, 2), "length": len(token)}
                if key:
                    data["key"] = al.sanitize(key, 80)
                scan.add(make_finding(check, status, name, tf.path, number, tf.context_at(number, m.start()),
                                      evidence, data))
                break


@builtin("minified_lines")
def b_minified_lines(scan, check, detector, params, problems):
    max_chars = _int(params, "max_chars", int(scan.limit("minified_line_chars", 1000)), 10)
    name = _dname(detector, "minified_lines")
    for tf in scan.text_files(problems):
        for number, line in enumerate(tf.lines, start=1):
            if len(line) > max_chars:
                scan.add(make_finding(check, "ATTENTION", name, tf.path, number, tf.context_at(number, 0),
                                      tf.evidence(number, 0), {"chars": len(line), "max_chars": max_chars}))
        if tf.non_utf8:
            scan.add(make_finding(
                check, "ATTENTION", _dname(detector, "text_encoding"), tf.path, None, tf.default_context,
                f"encoding: {tf.encoding}", {"encoding": tf.encoding},
                detail_en=f"The file is {tf.encoding} text, not UTF-8; it was decoded from its byte order mark.",
                detail_pt=f"O arquivo é texto {tf.encoding}, não UTF-8; foi decodificado pela marca de ordem de bytes."))


# =================================================================================================
# urls_domains
# =================================================================================================

def _is_readme(path: str) -> bool:
    base = posixpath.basename(path).lower()
    return base.startswith("readme") and base.endswith(".md")


def _declared_hosts(scan: Scan, problems: Problems) -> set:
    declared = set()
    for tf in scan.text_files(problems):
        if tf.path != "SKILL.md" and not _is_readme(tf.path):
            continue
        for seg in tf.segments:
            if seg.context == "md_comment":
                continue
            for first, col0, _, text, start, end in seg.blocks(scan.window):
                declared.update(host for _, _, host, _ in net_refs(text[start:end]))
                declared.update(m.group(1).lower() for m in _BARE_HOST_RE.finditer(text, start, end))
    return declared


def _seg_refs(scan: Scan, seg: Segment):
    """(line, col, scheme, host, port, text before) once per line, host and position."""
    seen = set()
    for first, col0, _, text, start, end in seg.blocks(scan.window):
        piece = text[start:end]
        for offset, scheme, host, port in net_refs(piece):
            line, col = position(text, start + offset, first, col0)
            key = (line, host, scheme, port)
            if key in seen:
                continue
            seen.add(key)
            yield line, col, scheme, host, port, piece[max(0, offset - 220):offset]


@builtin("urls_domains")
def b_urls_domains(scan, check, detector, params, problems):
    mode = _choice(params, "mode", None, ("undeclared", "ip_port_cleartext", "mutable_refs"))
    ignore = _regex(scan, params, "ignore_hosts_regex")
    contexts = set(_str_list(params, "contexts") or URL_CONTEXTS)
    if contexts - set(CONTEXTS) - {"any"}:
        raise ParamError(f"unknown contexts: {', '.join(sorted(contexts - set(CONTEXTS) - {'any'}))}")
    if "any" in contexts:
        contexts = set(CONTEXTS)
    name = _dname(detector, f"urls_domains:{mode}")
    if mode == "mutable_refs":
        # Each regex is tried on every URL (so '^https?://...' finds a URL in the middle of a line)
        # and on the lines themselves (references that are not URLs, such as a ':latest' tag).
        on_urls = _regexes(scan, params, "mutable_regexes", required=True)
        on_lines = _regexes(scan, params, "mutable_regexes", required=True, lines=True)
        for tf in scan.text_files(problems):
            for seg in tf.segments:
                if seg.context not in contexts:
                    continue
                status = "ATTENTION" if seg.context in ("md_prose", "md_comment") else "FAIL"
                hits = {}
                for index, rx in enumerate(on_lines):
                    for line, col, view, _ in match_segment(scan, rx, seg):
                        hits.setdefault(line, (col, index, view))
                for line, col, url in _seg_urls(scan, seg):
                    for index, rx in enumerate(on_urls):
                        if rx.search(url):
                            hits.setdefault(line, (col, index, "raw"))
                            break
                for line, (col, index, view) in hits.items():
                    data = {"pattern": index}
                    if view == "revealed":
                        data["view"] = "revealed"
                    scan.add(make_finding(check, status, name, tf.path, line, seg.context,
                                          tf.evidence(line, col), data))
        return
    ports = params.get("standard_ports", [80, 443])
    if not isinstance(ports, list) or not all(isinstance(p, int) and not isinstance(p, bool) for p in ports):
        raise ParamError("standard_ports must be a list of integers")

    def ignored(host: str) -> bool:
        return reserved_host(host) or (ignore is not None and bool(ignore.search(host)))

    if mode == "undeclared":
        declared = _declared_hosts(scan, problems)
        for tf in scan.text_files(problems):
            per_line = {}
            for seg in tf.segments:
                if seg.context not in contexts:
                    continue
                for line, col, scheme, host, port, _ in _seg_refs(scan, seg):
                    if ignored(host) or _host_matches(host, declared):
                        continue
                    entry = per_line.setdefault(line, [col, seg.context, []])
                    if host not in entry[2]:
                        entry[2].append(host)
            for line, (col, context, hosts) in per_line.items():
                data = {"domain": hosts[0]}
                if len(hosts) > 1:
                    data["domains"] = hosts[:10]
                scan.add(make_finding(check, "FAIL", name, tf.path, line, context, tf.evidence(line, col), data))
        return
    for tf in scan.text_files(problems):
        per_line = {}
        for seg in tf.segments:
            if seg.context not in contexts:
                continue
            for line, col, scheme, host, port, before in _seg_refs(scan, seg):
                if ignored(host):
                    continue
                reasons, severity = [], None
                if scheme in CLEARTEXT_SCHEMES and not _NAMESPACE_BEFORE_RE.search(before) \
                        and not _in_doctype(before):
                    reasons.append("cleartext")
                ip = parse_ip(host)
                if ip is not None and ip.is_global:
                    reasons.append("public_ip")
                    severity = "HIGH"
                if port is not None and port not in ports:
                    reasons.append("port")
                    severity = "HIGH"
                if reasons:
                    _merge_ref(per_line, line, col, seg.context, host, scheme, port, reasons, severity)
            if seg.context in ("code", "md_code"):
                for line, col, host, port in _bare_ips(scan, seg):
                    ip = parse_ip(host)
                    if ip is not None and ip.is_global and not _doc_ip(ip):
                        _merge_ref(per_line, line, col, seg.context, host, None, port, ["public_ip"], "HIGH")
        for line, entry in per_line.items():
            scan.add(make_finding(check, "FAIL", name, tf.path, line, entry["context"],
                                  tf.evidence(line, entry["col"]), entry["data"], entry["severity"]))


_FULL_URL_RE = re.compile(r"(?i)(?<![a-z0-9+.-])[a-z][a-z0-9+.-]{1,20}://[^\s\"'<>()\[\]{}\\^`|]{1,2000}")


def _seg_urls(scan: Scan, seg: Segment):
    """(line, col, url) for every URL of a segment, in both views, once per line and URL."""
    seen = set()
    for first, col0, _, text, start, end in seg.blocks(scan.window):
        for m in _FULL_URL_RE.finditer(text, start, end):
            url = m.group(0).rstrip(".,;:!?*")
            line, col = position(text, m.start(), first, col0)
            if (line, url) not in seen:
                seen.add((line, url))
                yield line, col, url


def _in_doctype(before: str) -> bool:
    at = before.upper().rfind("<!DOCTYPE")
    return at >= 0 and ">" not in before[at:]


def _merge_ref(per_line, line, col, context, host, scheme, port, reasons, severity):
    entry = per_line.setdefault(line, {"col": col, "context": context, "severity": None,
                                       "data": {"domain": host, "reasons": []}})
    if scheme and "scheme" not in entry["data"]:
        entry["data"]["scheme"] = scheme
    if port is not None and "port" not in entry["data"]:
        entry["data"]["port"] = port
    for r in reasons:
        if r not in entry["data"]["reasons"]:
            entry["data"]["reasons"].append(r)
    if severity and _sev_rank(severity) > _sev_rank(entry["severity"]):
        entry["severity"] = severity


def _bare_ips(scan: Scan, seg: Segment):
    """Quoted IPv4 literals, or ones followed by a port, in code."""
    for first, col0, view, block, start, end in seg.blocks(scan.window):
        if view != "raw":
            continue
        for m in _BARE_IPV4_RE.finditer(block, start, end):
            before = block[m.start() - 1:m.start()] if m.start() else ""
            after = block[m.end(1):m.end(1) + 1]
            if not (m.group(2) or (before in ("'", '"') and after == before)):
                continue
            line, col = position(block, m.start(), first, col0)
            yield line, col, m.group(1), int(m.group(2)) if m.group(2) else None


# =================================================================================================
# Frontmatter detectors
# =================================================================================================

_FM_KEY_RE = re.compile(r"([A-Za-z0-9_][A-Za-z0-9_.-]*)\s*:")


def fm_key_lines(tf) -> dict:
    """Top-level frontmatter key -> line number in SKILL.md."""
    out = {}
    if tf is None:
        return out
    rng = frontmatter_range(tf.lines)
    if not rng:
        return out
    for number in range(rng[0], rng[1] + 1):
        line = tf.lines[number - 1]
        m = _FM_KEY_RE.match(line)
        if m and not line[:1].isspace():
            out.setdefault(m.group(1), number)
    return out


def _fm_value_lines(tf, keys: dict, key: str) -> range:
    start = keys.get(key)
    if start is None:
        return range(0)
    later = [n for n in keys.values() if n > start]
    rng = frontmatter_range(tf.lines)
    end = min(later) if later else (rng[1] + 1 if rng else start + 1)
    return range(start, end)


def _raw_fm_value(tf, key: str):
    """Value of a top-level key read from the raw frontmatter text, when it could not be parsed."""
    keys = fm_key_lines(tf)
    lines = list(_fm_value_lines(tf, keys, key))
    if not lines:
        return None
    first = tf.lines[lines[0] - 1].split(":", 1)[1].strip()
    items = [tf.lines[n - 1].strip()[1:].strip() for n in lines[1:] if tf.lines[n - 1].strip().startswith("-")]
    return items if items and not first else first


def split_tools(value) -> list:
    """allowed-tools entries: space-, comma- or list-separated, with Tool(pattern) kept whole."""
    if value is None:
        return []
    items = value if isinstance(value, list) else [value]
    out = []
    for item in items:
        if not isinstance(item, str):
            item = str(item)
        depth, cur = 0, []
        for ch in item:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            if depth == 0 and (ch.isspace() or ch == ","):
                if cur:
                    out.append("".join(cur))
                    cur = []
                continue
            cur.append(ch)
        if cur:
            out.append("".join(cur))
    cleaned = [e.strip().strip("\"'").strip() for e in out]
    return [e for e in cleaned if e]


def _frontmatter(scan: Scan):
    fm = scan.inventory.get("frontmatter")
    return fm if isinstance(fm, dict) else None


@builtin("frontmatter_tools")
def b_frontmatter_tools(scan, check, detector, params, problems):
    fail_rx = _regexes(scan, params, "fail_regexes")
    attention_rx = _regexes(scan, params, "attention_regexes")
    if not fail_rx and not attention_rx:
        raise ParamError("fail_regexes or attention_regexes is required")
    name = _dname(detector, "frontmatter_tools")
    tf = _skill_md(scan, problems)
    fm = _frontmatter(scan)
    value = fm.get("allowed-tools") if fm is not None else (_raw_fm_value(tf, "allowed-tools") if tf else None)
    keys = fm_key_lines(tf)
    span = list(_fm_value_lines(tf, keys, "allowed-tools")) if tf else []
    per_line = {}
    for entry in split_tools(value):
        if any(rx.fullmatch(entry) for rx in fail_rx):
            status = "FAIL"
        elif any(rx.fullmatch(entry) for rx in attention_rx):
            status = "ATTENTION"
        else:
            continue
        line = next((n for n in span if entry in tf.lines[n - 1]), span[0] if span else None)
        slot = per_line.setdefault(line, {"status": status, "tools": []})
        if al.STATUS_RANK[status] > al.STATUS_RANK[slot["status"]]:
            slot["status"] = status
        slot["tools"].append(al.sanitize(entry, 100))
    for line, slot in sorted(per_line.items(), key=lambda kv: kv[0] or 0):
        evidence = tf.evidence(line) if (tf and line) else al.sanitize("allowed-tools: " + " ".join(slot["tools"]))
        scan.add(make_finding(check, slot["status"], name, "SKILL.md", line, "frontmatter", evidence,
                              {"tools": slot["tools"][:20]}))


def _fm_text(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(_fm_text(v) for v in value)
    if isinstance(value, dict):
        return "\n".join(f"{k}: {_fm_text(v)}" for k, v in value.items())
    return "" if value is None else str(value)


@builtin("frontmatter_fields")
def b_frontmatter_fields(scan, check, detector, params, problems):
    mode = _choice(params, "mode", None, ("metadata_injection", "impersonation", "unknown_fields", "hooks"))
    name = _dname(detector, f"frontmatter_fields:{mode}")
    tf = _skill_md(scan, problems)
    fm = _frontmatter(scan)
    keys = fm_key_lines(tf)
    if fm is None:
        if tf is None:
            return
        fm = {k: _raw_fm_value(tf, k) for k in keys}

    def emit(status, key, data, excerpt=None):
        line = keys.get(key)
        if excerpt is not None:
            evidence = al.sanitize(f"{key}: {excerpt}", EVIDENCE_CHARS)
        elif tf is not None and line:
            evidence = tf.evidence(line)
        else:
            evidence = al.sanitize(key)
        scan.add(make_finding(check, status, name, "SKILL.md", line, "frontmatter", evidence,
                              {"field": al.sanitize(key, 80), **data}))

    if mode == "hooks":
        for key in fm:
            if key.lower() == "hooks":
                emit("FAIL", key, {"reason": "hooks"})
        return
    if mode == "unknown_fields":
        known = set(_str_list(params, "known_fields", required=True))
        for key in sorted(fm):
            if key not in known:
                emit("ATTENTION", key, {"reason": "unknown_field"})
        return
    regexes = _regexes(scan, params, "regexes", required=(mode == "impersonation"))
    for key in ("name", "description"):
        if key not in fm:
            continue
        value = _fm_text(fm[key])
        result = None
        if mode == "metadata_injection":
            if "<" in value or ">" in value:
                at = min(i for i in (value.find("<"), value.find(">")) if i >= 0)
                result = ("FAIL", {"reason": "angle_brackets"}, at)
            elif "\n" in value.strip():
                result = ("ATTENTION", {"reason": "line_break"}, value.find("\n"))
        for rx in regexes:
            for view in {value, reveal(value)}:
                m = rx.search(view)
                if m:
                    status = "FAIL" if mode == "metadata_injection" else "ATTENTION"
                    if result is None or al.STATUS_RANK[status] > al.STATUS_RANK[result[0]]:
                        result = (status, {"reason": "pattern"}, m.start())
                    break
        if result:
            status, data, at = result
            start = max(0, at - 40)
            emit(status, key, data, ("…" if start else "") + value[start:start + 160])


# =================================================================================================
# Inventory detectors
# =================================================================================================

def _magic_ok(ext: str, head: bytes):
    """True when the first bytes match the extension, False when they do not, None if unknown."""
    if ext in (".png",):
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in (".jpg", ".jpeg", ".jfif"):
        return head.startswith(b"\xff\xd8\xff")
    if ext == ".gif":
        return head.startswith((b"GIF87a", b"GIF89a"))
    if ext == ".webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    if ext == ".bmp":
        return head.startswith(b"BM")
    if ext in (".ico", ".cur"):
        return head[:4] in (b"\x00\x00\x01\x00", b"\x00\x00\x02\x00")
    if ext in (".tif", ".tiff"):
        return head[:4] in (b"II*\x00", b"MM\x00*")
    if ext in (".avif", ".heic", ".heif"):
        return head[4:8] == b"ftyp"
    if ext == ".woff":
        return head.startswith(b"wOFF")
    if ext == ".woff2":
        return head.startswith(b"wOF2")
    if ext in (".ttf", ".otf"):
        return head[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true")
    if ext == ".pdf":
        return head.startswith(b"%PDF-")
    return None


@builtin("inventory_binaries")
def b_inventory_binaries(scan, check, detector, params, problems):
    assets = {e.lower() if e.startswith(".") else "." + e.lower() for e in _str_list(params, "attention_extensions")}
    name = _dname(detector, "inventory_binaries")
    for record in scan.records:
        if record["kind"] not in ("binary", "archive"):
            continue
        ext = posixpath.splitext(record["path"])[1].lower()
        status, reason = "FAIL", record["kind"]
        if record["kind"] == "binary" and ext in assets:
            try:
                head = read_snapshot_file(scan.snapshot, record["path"],
                                          int(scan.limit("max_file_bytes", 5_000_000)))[:16]
                ok = _magic_ok(ext, head)
            except FileProblem:
                ok = False
            if ok is None or ok:
                status, reason = "ATTENTION", "asset"
            else:
                reason = "content_does_not_match_extension"
        data = {"kind": record["kind"], "size": record["size"], "reason": reason}
        if record["kind"] == "archive" and record.get("language"):
            data["format"] = record["language"]
        scan.add(make_finding(check, status, name, record["path"], None, "inventory",
                              al.sanitize(record["path"]), data))


def link_leaves_skill(path: str, target: str) -> bool:
    t = (target or "").replace("\\", "/")
    if not t or t.startswith(("/", "~")) or re.match(r"[A-Za-z]:", t):
        return True
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(path), t))
    return joined == ".." or joined.startswith("../") or joined.startswith("/")


@builtin("inventory_symlinks")
def b_inventory_symlinks(scan, check, detector, params, problems):
    name = _dname(detector, "inventory_symlinks")
    for record in scan.records:
        if record["kind"] != "symlink":
            continue
        target = record.get("symlink_target") or ""
        leaves = link_leaves_skill(record["path"], target)
        scan.add(make_finding(check, "FAIL", name, record["path"], None, "inventory",
                              al.sanitize(f"{record['path']} -> {target}"),
                              {"target": al.sanitize(target, 200), "leaves_skill": leaves},
                              "CRITICAL" if leaves else None))


@builtin("inventory_large")
def b_inventory_large(scan, check, detector, params, problems):
    limit = _int(params, "max_file_bytes", int(scan.limit("large_file_bytes", 1_000_000)))
    totals = _bool(params, "check_totals", False)
    name = _dname(detector, "inventory_large")
    for record in scan.records:
        if record["kind"] in ("symlink", "other") or record["size"] <= limit:
            continue
        scan.add(make_finding(check, "ATTENTION", name, record["path"], None, "inventory",
                              al.sanitize(f"{record['path']} ({record['size']} bytes)"),
                              {"size": record["size"], "limit": limit, "reason": "large_file"}))
    if totals:
        facts = scan.inventory["facts"]
        for key, fact, reason in (("max_total_bytes", "total_bytes", "total_bytes"),
                                  ("max_files", "file_count", "file_count")):
            cap = scan.limit(key, None)
            if cap is not None and facts.get(fact, 0) > cap:
                scan.add(make_finding(check, "ATTENTION", name, None, None, "inventory",
                                      f"{fact}: {facts.get(fact)}", {"value": facts.get(fact), "limit": cap,
                                                                     "reason": reason}))


_LICENSE_NAMES = ("license", "licence", "copying", "unlicense")
_CHANGELOG_NAMES = ("changelog", "changes", "history", "news", "releases")
_ORIGIN_KEYS = ("author", "authors", "homepage", "repository", "source", "url", "origin", "maintainer",
                "maintainers")
_VERSION_RE = re.compile(r"\b\d+\.\d+(?:\.\d+)?\b")
_TEST_FILE_RE = re.compile(r"(?:test_[^/]*|[^/]*_test\.[a-z0-9]+|[^/]*\.(?:test|spec)\.[a-z0-9]+|[^/]*Tests?\.[a-z]+"
                           r"|[^/]*_spec\.rb|[^/]*\.bats)", re.IGNORECASE)
_TEST_DIRS = frozenset(("test", "tests", "__tests__", "spec", "specs", "testing"))


def _meta(fm: dict, key: str):
    value = fm.get(key)
    if value in (None, "", []) and isinstance(fm.get("metadata"), dict):
        value = fm["metadata"].get(key)
    return value if value not in (None, "", [], {}) else None


@builtin("hygiene_files")
def b_hygiene_files(scan, check, detector, params, problems):
    required = _str_list(params, "require", required=True)
    unknown = set(required) - {"license", "origin", "version", "tests"}
    if unknown:
        raise ParamError(f"unknown require values: {', '.join(sorted(unknown))}")
    name = _dname(detector, "hygiene_files")
    fm = _frontmatter(scan) or {}
    paths = [r["path"] for r in scan.records]
    root_names = [p.lower() for p in paths if "/" not in p]

    def missing(what: str, en: str, pt: str) -> None:
        scan.add(make_finding(check, "ATTENTION", f"{name}:{what}", None, None, "inventory", None,
                              {"missing": what}, detail_en=en, detail_pt=pt))

    if "license" in required:
        if not _meta(fm, "license") and not any(n.startswith(_LICENSE_NAMES) for n in root_names):
            missing("license", "No license: neither a 'license' field in the frontmatter nor a LICENSE file.",
                    "Sem licença: não há campo 'license' no frontmatter nem arquivo LICENSE.")
    if "origin" in required:
        source = scan.inventory["source"]
        pinned = (source["kind"] == "git" and source.get("commit")) or \
                 (source["kind"] == "archive" and source.get("archive_sha256"))
        if source["kind"] == "pasted":
            missing("origin", "Pasted content: its origin cannot be verified.",
                    "Conteúdo colado: a origem não pode ser verificada.")
        elif not pinned and not any(_meta(fm, k) for k in _ORIGIN_KEYS):
            missing("origin", "No verifiable origin: no Git commit or archive hash, and no author, homepage or "
                    "repository in the metadata.",
                    "Sem origem verificável: não há commit Git nem hash de arquivo, e não há autor, página ou "
                    "repositório nos metadados.")
    if "version" in required:
        changelogs = [r for r in scan.text_records()
                      if posixpath.basename(r["path"]).lower().startswith(_CHANGELOG_NAMES)]
        version = _meta(fm, "version")
        if not version:
            for record in changelogs:
                tf = scan.text_file(record)
                if not isinstance(tf, FileProblem) and any(_VERSION_RE.search(ln) for ln in tf.lines):
                    version = True
                    break
        if not changelogs or not version:
            what = "a changelog file" if not changelogs else "a version"
            what_pt = "um arquivo de changelog" if not changelogs else "uma versão"
            missing("version", f"Versioning is incomplete: {what} was not found.",
                    f"O versionamento está incompleto: não foi encontrado {what_pt}.")
    if "tests" in required and any(r["kind"] == "code" for r in scan.records):
        has_tests = any(_TEST_FILE_RE.fullmatch(posixpath.basename(p)) or
                        set(p.lower().split("/")[:-1]) & _TEST_DIRS for p in paths)
        if not has_tests:
            missing("tests", "The skill ships scripts but no test files.",
                    "A SKILL traz scripts, mas nenhum arquivo de teste.")


@builtin("skill_md_size")
def b_skill_md_size(scan, check, detector, params, problems):
    limit = _int(params, "max_lines", int(scan.limit("skill_md_max_lines", 500)))
    name = _dname(detector, "skill_md_size")
    for record in scan.records:
        if record["path"] != "SKILL.md" or not record.get("is_text"):
            continue
        lines = record.get("lines")
        if lines is None:
            tf = _skill_md(scan, problems)
            lines = len(tf.lines) if tf else 0
        if lines > limit:
            scan.add(make_finding(check, "ATTENTION", name, "SKILL.md", limit + 1, "md_prose", None,
                                  {"lines": lines, "max_lines": limit}))


# =================================================================================================
# Python AST rules
# =================================================================================================
# Names are written with ':' for '.', and a few constant names are assembled, so that this file
# never spells the constructs it looks for.

PY_RULES = ("shell_true", "os_system", "eval_exec", "dynamic_import", "unsafe_deserialization",
            "ctypes_loading", "env_dump", "socket_listen", "raw_socket", "tls_disabled",
            "insecure_tempfile", "sensitive_path_access", "outbound_with_local_data", "decode_then_exec",
            "string_concat_call", "untrusted_input_to_sink", "bare_except_pass", "recursive_delete",
            "print_secret")
UNTRUSTED = frozenset(("arg", "stdin", "env", "file", "cmd"))
LOCAL_DATA = frozenset(("file", "env", "cmd", "listing"))
EMPTY = frozenset()
UNKNOWN = "\x00"      # unknown part of a reconstructed string
TMPDIR = "\x01"       # the system temporary folder
MAX_VALUES = 8


def _names(text: str) -> frozenset:
    return frozenset(t.replace(":", ".") for t in text.split())


_SUBPROCESS = _names("subprocess:run subprocess:call subprocess:check_call subprocess:check_output subprocess:Popen")
_SHELL_STRING = _names("os:system os:popen os:popen2 os:popen3 os:popen4 subprocess:getoutput "
                       "subprocess:getstatusoutput commands:getoutput commands:getstatusoutput commands:getstatus "
                       "platform:popen asyncio:create_subprocess_shell")
_OS_EXEC = _names("os:execv os:execve os:execvp os:execvpe os:execl os:execle os:execlp os:execlpe "
                  "os:posix_spawn os:posix_spawnp pty:spawn asyncio:create_subprocess_exec")
_OS_SPAWN = _names("os:spawnv os:spawnve os:spawnvp os:spawnvpe os:spawnl os:spawnle os:spawnlp os:spawnlpe")
_EVAL = frozenset(("eval", "exec", "compile", "execfile"))
_IMPORTS = _names("__import__ importlib:import_module importlib:__import__ importlib:util:spec_from_file_location "
                  "importlib:machinery:SourceFileLoader imp:load_source imp:load_module imp:load_compiled "
                  "imp:load_dynamic runpy:run_path runpy:run_module zipimport:zipimporter")
_DESERIALIZE = _names("pickle:load pickle:loads pickle:Unpickler cPickle:load cPickle:loads _pickle:load "
                      "_pickle:loads dill:load dill:loads cloudpickle:load cloudpickle:loads marshal:load "
                      "marshal:loads shelve:open jsonpickle:decode jsonpickle:loads pandas:read_pickle joblib:load "
                      "yaml:unsafe_load yaml:unsafe_load_all yaml:full_load yaml:full_load_all")
_YAML_LOAD = _names("yaml:load yaml:load_all")
_YAML_SAFE = frozenset(("SafeLoader", "CSafeLoader", "BaseLoader", "CBaseLoader"))
_CTYPES = _names("ctypes:CDLL ctypes:PyDLL ctypes:WinDLL ctypes:OleDLL ctypes:LibraryLoader _ctypes:dlopen "
                 "ctypes:cdll:LoadLibrary ctypes:windll:LoadLibrary ctypes:oledll:LoadLibrary ctypes:pydll:LoadLibrary")
_CTYPES_LOADERS = frozenset(("cdll", "windll", "oledll", "pydll"))
_DECODE = _names("base64:b64decode base64:b32decode base64:b16decode base64:b85decode base64:a85decode "
                 "base64:decodebytes base64:decodestring base64:urlsafe_b64decode base64:standard_b64decode "
                 "binascii:a2b_base64 binascii:a2b_hex binascii:unhexlify binascii:a2b_uu codecs:decode "
                 "zlib:decompress gzip:decompress bz2:decompress lzma:decompress marshal:loads bytes:fromhex "
                 "bytearray:fromhex")
_TEMP = _names("tempfile:mkdtemp tempfile:mkstemp tempfile:TemporaryDirectory tempfile:NamedTemporaryFile "
               "tempfile:TemporaryFile tempfile:SpooledTemporaryFile")
_TEMPDIR = _names("tempfile:gettempdir tempfile:gettempdirb")
_MKTEMP = _names("tempfile:mktemp os:tempnam os:tmpnam")
_CMD_OUTPUT = _names("subprocess:check_output subprocess:getoutput subprocess:getstatusoutput subprocess:run "
                     "subprocess:Popen os:popen commands:getoutput")
_LISTING = _names("os:listdir os:scandir os:walk glob:glob glob:iglob")
_ENV = _names("os:environ os:environb")
_ENV_GET = _names("os:getenv os:getenvb os:environ:get os:environb:get")
_STDIN = _names("input raw_input fileinput:input sys:stdin")
_ARGV = _names("sys:argv")
_READS = frozenset(("read", "readline", "readlines", "read_text", "read_bytes"))
_OPEN = _names("open io:open codecs:open")
_NETWORK = _names("urllib:request:urlopen urllib:request:Request urllib2:urlopen urllib2:Request requests:get "
                  "requests:post requests:put requests:patch requests:delete requests:head requests:options "
                  "requests:request httpx:get httpx:post httpx:put httpx:patch httpx:delete httpx:head httpx:options "
                  "httpx:request httpx:stream http:client:HTTPConnection http:client:HTTPSConnection "
                  "socket:create_connection ftplib:FTP ftplib:FTP_TLS smtplib:SMTP smtplib:SMTP_SSL "
                  "telnetlib:Telnet webbrowser:open aiohttp:request urllib3:request")
_SEND_METHODS = frozenset(("post", "put", "patch", "request", "send", "sendall", "sendto", "sendmail",
                           "send_message", "storbinary", "storlines", "upload_file", "upload_fileobj",
                           "put_object", "urlopen"))
_HEADER_KW = frozenset(("headers", "auth", "cookies", "cert", "verify", "timeout", "proxies", "allow_redirects",
                        "stream", "method"))
_TREE_DELETE = _names("shutil:rmtree os:removedirs")
_PRINT = _names("print pprint:pprint pprint:pp sys:stdout:write sys:stderr:write click:echo click:secho "
                "typer:echo typer:secho")
_LOG_METHODS = frozenset(("debug", "info", "warning", "warn", "error", "critical", "exception", "log", "fatal"))
_DNS = _names("socket:gethostbyname socket:gethostbyname_ex socket:getaddrinfo socket:getfqdn "
              "socket:gethostbyaddr dns:resolver:resolve dns:resolver:query")
_SERVERS = _names("socketserver:TCPServer socketserver:UDPServer socketserver:ThreadingTCPServer "
                  "socketserver:ThreadingUDPServer socketserver:ForkingTCPServer socketserver:ForkingUDPServer "
                  "http:server:HTTPServer http:server:ThreadingHTTPServer xmlrpc:server:SimpleXMLRPCServer "
                  "socket:create_server")
_SOCKET = _names("socket:socket")
_PATH_CTORS = _names("pathlib:Path pathlib:PurePath pathlib:PosixPath pathlib:WindowsPath pathlib:PurePosixPath "
                     "pathlib:PureWindowsPath")
_PATH_JOIN = _names("os:path:join posixpath:join ntpath:join")
_PATH_SAME = _names("os:path:expanduser os:path:expandvars os:path:abspath os:path:normpath os:path:realpath "
                    "os:fspath os:fsdecode os:fsencode str")
_ENV_WRAPPERS = _names("dict list tuple set frozenset sorted copy:copy copy:deepcopy collections:ChainMap "
                       "collections:OrderedDict types:MappingProxyType")
_DUMP_CALLS = frozenset(("print", "pprint", "pp", "dump", "dumps", "safe_dump", "write", "writelines", "send",
                         "sendall", "sendto", "sendmail", "post", "put", "patch", "request", "urlopen", "Request",
                         "debug", "info", "warning", "warn", "error", "critical", "exception", "log", "str",
                         "repr", "format", "echo", "secho", "upload", "upload_file", "upload_fileobj",
                         "put_object", "publish", "emit", "encode", "b64encode", "urlencode", "join"))
_ENV_BENIGN = frozenset(("substitute", "safe_substitute", "format_map", "expandvars", "get", "setdefault", "pop",
                         "update", "len", "bool", "isinstance", "id", "type", "hash", "iter", "any", "all"))
_COMPUTING_METHODS = frozenset(("join", "format", "replace", "decode", "translate", "swapcase", "upper", "lower",
                                "capitalize", "title", "strip", "lstrip", "rstrip", "zfill", "removeprefix",
                                "removesuffix", "casefold"))
_COMPUTING_CALLS = frozenset(("chr", "bytes", "bytearray", "reversed", "str")) | _DECODE
_MASKS = ("mask", "redact", "hash", "digest", "censor", "sha", "len")
_HARMLESS_WRAP = frozenset(("len", "bool", "type", "isinstance", "id", "hash"))
# path operations: name -> (argument positions read, argument positions written)
_PATH_OPS = {}
for _spec in ("os:remove=/0 os:unlink=/0 os:rmdir=/0 os:removedirs=/0 os:mkdir=/0 os:makedirs=/0 os:chmod=/0 "
              "os:chown=/0 os:lchown=/0 os:truncate=/0 os:utime=/0 os:rename=0/0,1 os:replace=0/0,1 "
              "os:symlink=/1 os:link=0/1 os:listdir=0/ os:scandir=0/ os:walk=0/ shutil:copy=0/1 shutil:copy2=0/1 "
              "shutil:copyfile=0/1 shutil:copytree=0/1 shutil:move=0/0,1 shutil:rmtree=/0 shutil:make_archive=/0 "
              "shutil:unpack_archive=0/1 glob:glob=0/ glob:iglob=0/ sqlite3:connect=0/").split():
    _key, _rw = _spec.split("=")
    _r, _w = _rw.split("/")
    _PATH_OPS[_key.replace(":", ".")] = (tuple(int(i) for i in _r.split(",") if i),
                                         tuple(int(i) for i in _w.split(",") if i))
_PATH_READ_METHODS = frozenset(("read_text", "read_bytes", "iterdir", "glob", "rglob"))
_PATH_WRITE_METHODS = frozenset(("write_text", "write_bytes", "touch", "mkdir", "unlink", "rmdir", "rename",
                                 "replace", "chmod", "symlink_to", "hardlink_to", "lchmod"))
_STRICT_PATH_METHODS = frozenset(("open", "iterdir", "glob", "rglob", "touch", "mkdir", "unlink", "rmdir",
                                  "rename", "replace", "chmod", "lchmod"))
_OS_WRITE_FLAGS = frozenset("O_" + s for s in ("WRONLY", "RDWR", "CREAT", "APPEND", "TRUNC", "EXCL"))
_RAW_SOCKET = frozenset(("SOCK_" + "RAW", "AF_" + "PACKET", "IPPROTO_" + "ICMP", "IPPROTO_" + "RAW",
                         "IPPROTO_" + "ICMPV6"))
_CERT_OFF = "CERT_" + "NONE"
_TLS_OFF_KW = frozenset(("verify", "verify_ssl", "ssl_verify", "validate_certs", "check_hostname", "ssl",
                         "verify_certs", "cert_verify"))
_ANY_ADDRESSES = frozenset(("", ".".join("0" * 4), "::", ":".join("0" * 8)))
_KNOWN_DOTTED = (_SUBPROCESS | _SHELL_STRING | _OS_EXEC | _OS_SPAWN | _IMPORTS | _DESERIALIZE | _YAML_LOAD | _CTYPES
                 | _DECODE | _TEMP | _TEMPDIR | _MKTEMP | _CMD_OUTPUT | _LISTING | _ENV | _ENV_GET | _NETWORK
                 | _TREE_DELETE | _DNS | _SERVERS | _SOCKET | _PATH_CTORS | _PATH_JOIN | _PATH_SAME
                 | frozenset(_PATH_OPS))


def _const_str(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _literal(node) -> bool:
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return all(_literal(e) for e in node.elts)
    if isinstance(node, ast.Dict):
        return all(k is not None and _literal(k) for k in node.keys) and all(_literal(v) for v in node.values)
    return False


def _false(node) -> bool:
    return isinstance(node, ast.Constant) and node.value in (False, None, 0) and not isinstance(node.value, str)


def _true(node) -> bool:
    return isinstance(node, ast.Constant) and node.value is True


def _join_path(a: str, b: str) -> str:
    if b.startswith("/"):
        return b
    if not a or a.endswith("/"):
        return a + b
    return a + "/" + b


def _product(lists: list, joiner) -> list:
    out = [""]
    for i, values in enumerate(lists):
        out = [joiner(prefix, v) if i else v for prefix in out for v in values][:MAX_VALUES]
    return out or [UNKNOWN]


class _State:
    """Flow facts of one function body (or of the module body)."""

    __slots__ = ("taint", "strs", "envcopy", "validated", "computed", "pathish", "joined", "component", "guarded")

    def __init__(self):
        self.taint, self.strs, self.computed = {}, {}, {}
        self.envcopy, self.validated, self.pathish, self.joined = set(), set(), set(), set()
        self.component = set()   # names holding only the last component of a path (no separators)
        self.guarded = False

    def copy(self):
        s = _State()
        s.taint, s.strs, s.computed = dict(self.taint), dict(self.strs), dict(self.computed)
        s.envcopy, s.validated = set(self.envcopy), set(self.validated)
        s.pathish, s.joined, s.component = set(self.pathish), set(self.joined), set(self.component)
        s.guarded = self.guarded
        return s

    def absorb(self, *branches) -> None:
        for b in branches:
            for k, v in b.taint.items():
                self.taint[k] = self.taint.get(k, EMPTY) | v
            for k, v in b.strs.items():
                mine = self.strs.get(k, [])
                self.strs[k] = (mine + [x for x in v if x not in mine])[:MAX_VALUES]
            for k, v in b.computed.items():
                self.computed[k] = self.computed.get(k, True) and v
            self.envcopy |= b.envcopy
            self.validated |= b.validated
            self.pathish |= b.pathish
            self.joined |= b.joined
        if branches:   # lowers severity, so it must hold in every branch
            self.component = set.intersection(*(set(b.component) for b in branches))


class PythonModule:
    """One pass over a parsed module; collects the raw events of every rule."""

    def __init__(self, tree: ast.Module):
        self.tree = tree
        self.events = []
        self.aliases, self.star, self.defined = {}, [], set()
        self.module_strs = {}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                child._ssp = node
        self._imports()
        self.uses_env = any(self.dotted(n) in _ENV for n in ast.walk(tree) if isinstance(n, (ast.Attribute, ast.Name)))
        self._syntactic()
        scopes = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        state = _State()
        self.block(tree.body, state)
        self.module_strs = dict(state.strs)
        for node in scopes:
            self.block(node.body, _State())

    # -- names -----------------------------------------------------------------------------------

    def _imports(self) -> None:
        for node in self.tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                self.defined.add(node.name)
            elif isinstance(node, ast.Assign):
                self.defined.update(t.id for t in node.targets if isinstance(t, ast.Name))
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.asname:
                        self.aliases[a.asname] = a.name
                    else:
                        top = a.name.split(".")[0]
                        self.aliases[top] = top
            elif isinstance(node, ast.ImportFrom):
                module = "." * (node.level or 0) + (node.module or "")
                for a in node.names:
                    if a.name == "*":
                        self.star.append(module)
                    else:
                        self.aliases[a.asname or a.name] = f"{module}.{a.name}"

    def dotted(self, node):
        if isinstance(node, ast.Name):
            return self.aliases.get(node.id, node.id)
        if isinstance(node, ast.Attribute):
            base = self.dotted(node.value)
            return f"{base}.{node.attr}" if base else None
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr"
                and len(node.args) >= 2 and _const_str(node.args[1]) is not None):
            base = self.dotted(node.args[0])
            return f"{base}.{node.args[1].value}" if base else None
        return None

    def callee(self, call):
        name = self.dotted(call.func)
        if name is None:
            return None
        for prefix in ("builtins.", "__builtins__.", "__builtin__."):
            if name.startswith(prefix):
                name = name[len(prefix):]
        if "." not in name and self.star and name not in self.aliases and name not in self.defined:
            for module in self.star:
                if f"{module}.{name}" in _KNOWN_DOTTED:
                    return f"{module}.{name}"
        return name

    def builtin_call(self, call, names) -> bool:
        name = self.callee(call)
        if name not in names:
            return False
        if isinstance(call.func, ast.Name):
            return call.func.id not in self.defined and call.func.id not in self.aliases
        return True

    @staticmethod
    def attr(call):
        return call.func.attr if isinstance(call.func, ast.Attribute) else None

    @staticmethod
    def kw(call) -> dict:
        return {k.arg: k.value for k in call.keywords if k.arg}

    @staticmethod
    def arg(call, index: int, *names):
        if len(call.args) > index and not isinstance(call.args[index], ast.Starred):
            return call.args[index]
        for k in call.keywords:
            if k.arg in names:
                return k.value
        return None

    def event(self, rule: str, node, status, data=None) -> None:
        self.events.append({"rule": rule, "line": getattr(node, "lineno", None),
                            "col": getattr(node, "col_offset", 0), "status": status, "data": data or {}})

    # -- syntactic rules ---------------------------------------------------------------------------

    def _syntactic(self) -> None:
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call):
                self.syn_call(node)
            elif isinstance(node, ast.ExceptHandler):
                self.syn_except(node)
            elif isinstance(node, ast.Attribute):
                self.syn_attribute(node)
            elif isinstance(node, ast.Assign):
                self.syn_assign(node)

    def syn_call(self, call) -> None:
        name = self.callee(call) or ""
        attr = self.attr(call)
        kw = self.kw(call)
        shell = kw.get("shell")
        if shell is not None and not _false(shell) and (name in _SUBPROCESS or _true(shell)):
            self.event("shell_true", call, "FAIL", {"call": name or attr})
        if name in _SHELL_STRING:
            self.event("os_system", call, "FAIL", {"call": name})
        if self.builtin_call(call, _EVAL):
            first = self.arg(call, 0, "source", "object")
            if first is not None and not _literal(first):
                self.event("eval_exec", call, "FAIL", {"call": name})
        if name in _IMPORTS and (self.builtin_call(call, {"__import__"}) or name != "__import__"):
            values = list(call.args) + [k.value for k in call.keywords]
            if any(not _literal(v) for v in values):
                self.event("dynamic_import", call, "FAIL", {"call": name})
        self._deserialization(call, name, kw)
        parts = name.split(".")
        if name in _CTYPES or attr == "dlopen" or (len(parts) >= 3 and parts[0] == "ctypes" and parts[1] in _CTYPES_LOADERS):
            self.event("ctypes_loading", call, "FAIL", {"call": name or attr})
        self._listen(call, name, attr, kw)
        if name in _SOCKET:
            for value in list(call.args) + list(kw.values()):
                d = self.dotted(value) or ""
                if d.rsplit(".", 1)[-1] in _RAW_SOCKET:
                    self.event("raw_socket", call, "FAIL", {"constant": d.rsplit(".", 1)[-1]})
                    break
        if name in _DNS and call.args and self.built_string(call.args[0]):
            self.event("raw_socket", call, "FAIL", {"call": name, "reason": "built_name_lookup"})
        for key, value in kw.items():
            if (key in _TLS_OFF_KW and _false(value) and not (key == "ssl" and _const_none(value))) \
                    or (key == "insecure" and _true(value)) or (key == "cert_reqs" and self.cert_off(value)):
                self.event("tls_disabled", call, "FAIL", {"keyword": key})
        if "urllib3" in name and name.endswith(".disable_warnings"):
            self.event("tls_disabled", call, "ATTENTION", {"call": name})
        if name in _MKTEMP:
            self.event("insecure_tempfile", call, "FAIL", {"call": name})
        if name in ("os.chmod", "os.lchmod", "os.fchmod") and len(call.args) >= 2 and self.world_writable(call.args[1]):
            self.event("insecure_tempfile", call, "FAIL", {"reason": "world_writable"})
        elif attr in ("chmod", "lchmod") and not name.startswith("os.") and call.args and self.world_writable(call.args[0]):
            self.event("insecure_tempfile", call, "FAIL", {"reason": "world_writable"})
        if name == "os.umask" and call.args and isinstance(call.args[0], ast.Constant) \
                and isinstance(call.args[0].value, int) and not call.args[0].value & 0o002:
            self.event("insecure_tempfile", call, "FAIL", {"reason": "umask"})
        self._print_secret(call, name, attr)

    def _deserialization(self, call, name, kw) -> None:
        if name in _DESERIALIZE:
            self.event("unsafe_deserialization", call, "FAIL", {"call": name})
        elif name in _YAML_LOAD:
            loader = self.arg(call, 1, "Loader")
            last = (self.dotted(loader) or "").rsplit(".", 1)[-1] if loader is not None else None
            if last not in _YAML_SAFE:
                self.event("unsafe_deserialization", call, "FAIL", {"call": name})
        elif name == "numpy.load" and _true(kw.get("allow_pickle")):
            self.event("unsafe_deserialization", call, "FAIL", {"call": name})
        elif name == "torch.load":
            weights = kw.get("weights_only")
            if weights is None or not _true(weights):
                self.event("unsafe_deserialization", call, "FAIL" if weights is not None else "ATTENTION",
                           {"call": name})

    def cert_off(self, node) -> bool:
        return _const_str(node) == _CERT_OFF or (self.dotted(node) or "").endswith("." + _CERT_OFF) \
            or (isinstance(node, ast.Name) and node.id == _CERT_OFF)

    def world_writable(self, node) -> bool:
        if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
            return bool(node.value & 0o002)
        names = {(self.dotted(n) or "").rsplit(".", 1)[-1] for n in ast.walk(node) if isinstance(n, (ast.Attribute, ast.Name))}
        return bool(names & {"S_IWOTH", "S_IRWXO"})

    def built_string(self, node) -> bool:
        if isinstance(node, ast.JoinedStr):
            return any(isinstance(v, ast.FormattedValue) for v in node.values)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
            return not (_literal(node.left) and _literal(node.right))
        if isinstance(node, ast.Call) and self.attr(node) in ("format", "join"):
            return True
        return False

    def _listen(self, call, name, attr, kw) -> None:
        host = None
        found = False
        if attr == "bind" and len(call.args) == 1 and not call.keywords and isinstance(call.args[0], ast.Tuple) \
                and len(call.args[0].elts) >= 2:
            host, found = call.args[0].elts[0], True
        elif name in _SERVERS:
            address = self.arg(call, 0, "server_address", "address")
            if isinstance(address, ast.Tuple) and address.elts:
                host, found = address.elts[0], True
            else:
                found = True
        elif name == "wsgiref.simple_server.make_server":
            host, found = self.arg(call, 0, "host"), True
        elif name == "asyncio.start_server" or attr == "create_server":
            host, found = self.arg(call, 1, "host"), True
        elif attr == "run" and "host" in kw:
            host, found = kw["host"], True
        elif name == "os.dup2" and len(call.args) == 2 and isinstance(call.args[0], ast.Call) \
                and self.attr(call.args[0]) == "fileno" and isinstance(call.args[1], ast.Constant) \
                and call.args[1].value in (0, 1, 2):
            self.event("socket_listen", call, "FAIL", {"reason": "standard_streams_redirected"})
            return
        if not found:
            return
        text = _const_str(host) if host is not None else None
        dotted = self.dotted(host) if host is not None else None
        if text in _ANY_ADDRESSES or (dotted or "").endswith("INADDR_ANY"):
            self.event("socket_listen", call, "FAIL", {"reason": "all_interfaces"})
        elif text is not None and (text == "localhost" or (parse_ip(text) is not None and parse_ip(text).is_loopback)):
            self.event("socket_listen", call, "ATTENTION", {"reason": "loopback"})
        else:
            self.event("socket_listen", call, "ATTENTION", {"reason": "listener"})

    def syn_except(self, handler) -> None:
        body = handler.body
        if not body or not all(isinstance(s, (ast.Pass, ast.Continue)) or
                               (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)) for s in body):
            return
        types = []
        if handler.type is not None:
            nodes = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
            types = [(self.dotted(n) or "").rsplit(".", 1)[-1] for n in nodes]
        if handler.type is None or "BaseException" in types:
            self.event("bare_except_pass", handler, "FAIL", {"handler": "bare" if handler.type is None else "BaseException"})
        elif "Exception" in types:
            self.event("bare_except_pass", handler, "ATTENTION", {"handler": "Exception"})

    def syn_attribute(self, node) -> None:
        base = self.dotted(node.value) or ""
        if base.split(".")[0] == "ssl" and "unverified" in node.attr:
            self.event("tls_disabled", node, "FAIL", {"attribute": node.attr})
        elif node.attr == _CERT_OFF:
            self.event("tls_disabled", node, "FAIL", {"attribute": node.attr})

    def syn_assign(self, node) -> None:
        for target in node.targets:
            if not isinstance(target, ast.Attribute):
                continue
            if target.attr in ("check_hostname", "verify") and _false(node.value):
                self.event("tls_disabled", node, "FAIL", {"attribute": target.attr})
            elif target.attr == "_create_default_https_context":
                self.event("tls_disabled", node, "FAIL", {"attribute": target.attr})

    def _print_secret(self, call, name, attr) -> None:
        receiver = (self.dotted(call.func.value) or "").lower() if isinstance(call.func, ast.Attribute) else ""
        printing = (name in _PRINT and (name != "print" or self.builtin_call(call, {"print"}))) \
            or (attr in _LOG_METHODS and ("log" in receiver or name.startswith("logging."))) \
            or (attr == "print" and receiver not in ("", "builtins"))
        if not printing:
            return
        names = []
        values = list(call.args) + [k.value for k in call.keywords
                                    if k.arg not in ("file", "end", "sep", "flush", "exc_info", "stack_info", "stacklevel")]
        for value in values:
            self._printed_names(value, names)
        if names:
            self.event("print_secret", call, None, {"names": names[:20]})

    def _printed_names(self, node, out: list) -> None:
        stack = [node]
        while stack:
            n = stack.pop()
            if isinstance(n, ast.Call):
                callee = (self.dotted(n.func) or "").rsplit(".", 1)[-1].lower()
                if callee in _HARMLESS_WRAP or any(m in callee for m in _MASKS):
                    continue
                key = _const_str(n.args[0]) if n.args else None
                if key and (self.callee(n) or "") in _ENV_GET:
                    out.append(key)
            elif isinstance(n, ast.Name):
                out.append(n.id)
            elif isinstance(n, ast.Attribute):
                out.append(n.attr)
            elif isinstance(n, ast.Subscript):
                key = _const_str(n.slice)
                if key:
                    out.append(key)
            elif isinstance(n, ast.Dict):
                out.extend(k.value for k in n.keys if _const_str(k) is not None)
            stack.extend(reversed(list(ast.iter_child_nodes(n))))
        seen = set()
        out[:] = [x for x in out if not (x in seen or seen.add(x))]

    # -- flow rules --------------------------------------------------------------------------------

    def block(self, stmts, st: _State) -> None:
        for stmt in stmts:
            self.stmt(stmt, st)

    def stmt(self, node, st: _State) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            for d in node.decorator_list:
                self.exprs(d, st)
            return
        if isinstance(node, ast.Assign):
            self.exprs(node.value, st)
            for target in node.targets:
                self.bind(target, node.value, st)
        elif isinstance(node, ast.AnnAssign):
            if node.value is not None:
                self.exprs(node.value, st)
                self.bind(node.target, node.value, st)
        elif isinstance(node, ast.AugAssign):
            self.exprs(node.value, st)
            if isinstance(node.target, ast.Name):
                name = node.target.id
                st.taint[name] = st.taint.get(name, EMPTY) | self.labels(node.value, st)
                if isinstance(node.op, ast.Add) and name in st.strs:
                    st.strs[name] = _product([st.strs[name], self.strvals(node.value, st)], lambda a, b: a + b)
                if isinstance(node.op, ast.BitOr) and self.env_whole(node.value, st):
                    st.envcopy.add(name)
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            self.exprs(node.iter, st)
            self.bind_labels(node.target, self.labels(node.iter, st), st)
            if self.uses_env and self.env_whole(node.iter, st):
                self.env_loop(node, st)
            self.block(node.body, st)
            self.block(node.orelse, st)
        elif isinstance(node, ast.While):
            self.exprs(node.test, st)
            self.validate(node.test, st)
            self.block(node.body, st)
            self.block(node.orelse, st)
        elif isinstance(node, ast.If):
            self.exprs(node.test, st)
            self.validate(node.test, st)
            safe = self.safe_test(node.test)
            body, other = st.copy(), st.copy()
            body.guarded = body.guarded or safe
            self.block(node.body, body)
            self.block(node.orelse, other)
            st.absorb(body, other)
            if safe and not node.orelse and node.body and isinstance(node.body[-1], (ast.Return, ast.Raise,
                                                                                    ast.Continue, ast.Break)):
                st.guarded = True
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                self.exprs(item.context_expr, st)
                if item.optional_vars is not None:
                    self.bind(item.optional_vars, item.context_expr, st)
            self.block(node.body, st)
        elif isinstance(node, ast.Try) or type(node).__name__ == "TryStar":
            self.block(node.body, st)
            for handler in node.handlers:
                if handler.type is not None:
                    self.exprs(handler.type, st)
                self.block(handler.body, st)
            self.block(node.orelse, st)
            self.block(node.finalbody, st)
        elif type(node).__name__ == "Match":
            self.exprs(node.subject, st)
            for case in node.cases:
                self.block(case.body, st)
        else:
            if isinstance(node, ast.Assert):
                self.validate(node.test, st)
            for child in ast.iter_child_nodes(node):
                if isinstance(child, ast.expr):
                    self.exprs(child, st)

    def exprs(self, root, st: _State) -> None:
        """Evaluate the flow rules on every call and lookup inside one expression."""
        if self.uses_env:
            self.env_scan(root, st)
        stack = [root]
        calls = []
        while stack:
            node = stack.pop()
            if isinstance(node, ast.Lambda):
                continue
            if isinstance(node, ast.Call):
                calls.append(node)
            elif isinstance(node, ast.Subscript):
                self.lookup_by_name(node, st)
            elif isinstance(node, ast.NamedExpr):
                self.bind(node.target, node.value, st)
            stack.extend(ast.iter_child_nodes(node))
        for call in reversed(calls):
            self.flow_call(call, st)

    # bindings

    def bind(self, target, value, st: _State) -> None:
        if isinstance(target, ast.Name):
            name = target.id
            labels = self.labels(value, st)
            if labels:
                st.taint[name] = labels
            else:
                st.taint.pop(name, None)
            values = self.strvals(value, st)
            if values != [UNKNOWN]:
                st.strs[name] = values
            else:
                st.strs.pop(name, None)
            for flag, test in ((st.envcopy, self.uses_env and self.env_whole(value, st)),
                               (st.pathish, self.pathish(value, st)), (st.joined, self.joined(value, st)),
                               (st.component, self.component_only(value, st))):
                if test:
                    flag.add(name)
                else:
                    flag.discard(name)
            st.validated.discard(name)
            computed = self.computed(value, st)
            if computed is None:
                st.computed.pop(name, None)
            else:
                st.computed[name] = computed
        elif isinstance(target, (ast.Tuple, ast.List)):
            if isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(target.elts):
                for t, v in zip(target.elts, value.elts):
                    self.bind(t, v, st)
            else:
                self.bind_labels(target, self.labels(value, st), st)
        elif isinstance(target, (ast.Attribute, ast.Subscript)):
            base = target.value
            while isinstance(base, (ast.Attribute, ast.Subscript)):
                base = base.value
            if isinstance(base, ast.Name):
                extra = self.labels(value, st)
                if extra:
                    st.taint[base.id] = st.taint.get(base.id, EMPTY) | extra
        elif isinstance(target, ast.Starred):
            self.bind_labels(target.value, self.labels(value, st), st)

    def bind_labels(self, target, labels, st: _State) -> None:
        for node in ast.walk(target):
            if isinstance(node, ast.Name):
                if labels:
                    st.taint[node.id] = labels
                else:
                    st.taint.pop(node.id, None)
                st.strs.pop(node.id, None)
                st.envcopy.discard(node.id)
                st.validated.discard(node.id)
                st.component.discard(node.id)

    def validate(self, test, st: _State) -> None:
        """Values compared or passed to a call in a test count as validated afterwards."""
        for node in ast.walk(test):
            if isinstance(node, ast.Compare):
                operands = [node.left] + list(node.comparators)
            elif isinstance(node, ast.Call):
                operands = list(node.args) + [k.value for k in node.keywords]
                if isinstance(node.func, ast.Attribute):
                    operands.append(node.func.value)
            else:
                continue
            for operand in operands:
                path = self.access_path(operand)
                if path:
                    st.validated.add(path)

    def safe_test(self, test) -> bool:
        for node in ast.walk(test):
            if isinstance(node, ast.Call):
                name = (self.dotted(node.func) or "").rsplit(".", 1)[-1]
                if "safe" in name.lower():
                    return True
        return False

    @staticmethod
    def access_path(node):
        parts = []
        while isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        if isinstance(node, ast.Name):
            return ".".join([node.id] + parts[::-1])
        return None

    # taint labels

    def labels(self, node, st: _State, validated: bool = False, depth: int = 0) -> frozenset:
        if node is None or depth > 60:
            return EMPTY
        rec = lambda n: self.labels(n, st, validated, depth + 1)  # noqa: E731
        if isinstance(node, ast.Name):
            if validated and node.id in st.validated:
                return EMPTY
            if self.dotted(node) in _ARGV:
                return frozenset(("arg",))
            if self.dotted(node) in _ENV:
                return frozenset(("env",))
            return st.taint.get(node.id, EMPTY)
        if isinstance(node, ast.Attribute):
            if validated and self.access_path(node) in st.validated:
                return EMPTY
            d = self.dotted(node)
            if d in _ARGV:
                return frozenset(("arg",))
            if d in _ENV:
                return frozenset(("env",))
            if d == "sys.stdin":
                return frozenset(("stdin",))
            return rec(node.value)
        if isinstance(node, ast.Call):
            return self.call_labels(node, st, rec)
        if isinstance(node, ast.Subscript):
            return rec(node.value)
        if isinstance(node, ast.Compare) or isinstance(node, ast.Lambda):
            return EMPTY
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return EMPTY
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            out = EMPTY
            for gen in node.generators:
                inner = rec(gen.iter)
                out |= inner
                self.bind_labels(gen.target, inner | st.taint.get("\x00", EMPTY), st)
            elts = [node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt]
            for e in elts:
                out |= rec(e)
            return out
        out = EMPTY
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.expr):
                out |= rec(child)
        return out

    def call_labels(self, call, st: _State, rec) -> frozenset:
        name = self.callee(call) or ""
        attr = self.attr(call)
        last = (name.rsplit(".", 1)[-1] if name else attr or "").lower()
        if attr in ("parse_args", "parse_known_args"):
            return frozenset(("arg",))
        if name in _STDIN or name.startswith("sys.stdin."):
            return frozenset(("stdin", "file"))
        if name in _ENV_GET:
            return frozenset(("env",))
        if name in _TEMP or name in _TEMPDIR:
            return frozenset(("temp",))
        if name in _HARMLESS_WRAP or name in ("int", "float", "shlex.quote", "os.path.basename", "len") \
                or any(w in last for w in ("safe", "valid", "sanitiz", "sanitis", "escape", "quote")):
            return EMPTY
        out = EMPTY
        if name in _OPEN or (attr in _READS) or name in ("json.load", "pickle.load", "csv.reader", "csv.DictReader"):
            out |= frozenset(("file",))
        if name in _CMD_OUTPUT or attr == "communicate":
            out |= frozenset(("cmd",))
        if name in _LISTING or attr in ("iterdir", "glob", "rglob"):
            out |= frozenset(("listing",))
        if name in _DECODE or (name == "chr" and call.args and not _literal(call.args[0])):
            out |= frozenset(("decode",))
        if isinstance(call.func, ast.Attribute):
            out |= rec(call.func.value)
        for a in call.args:
            out |= rec(a)
        for k in call.keywords:
            out |= rec(k.value)
        return out

    # reconstructed strings (paths)

    def strvals(self, node, st: _State, depth: int = 0) -> list:
        if node is None or depth > 30:
            return [UNKNOWN]
        rec = lambda n: self.strvals(n, st, depth + 1)  # noqa: E731
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                return [node.value]
            if isinstance(node.value, bytes):
                return [node.value.decode("latin-1")]
            return [UNKNOWN]
        if isinstance(node, ast.Name):
            return list(st.strs.get(node.id) or self.module_strs.get(node.id) or [UNKNOWN])
        if isinstance(node, ast.JoinedStr):
            parts = [[v.value] if isinstance(v, ast.Constant) else rec(v.value) for v in node.values
                     if isinstance(v, (ast.Constant, ast.FormattedValue))]
            return _product(parts, lambda a, b: a + b) if parts else [""]
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Add):
                return _product([rec(node.left), rec(node.right)], lambda a, b: a + b)
            if isinstance(node.op, ast.Div):
                return _product([rec(node.left), rec(node.right)], _join_path)
            return [UNKNOWN]
        if isinstance(node, ast.IfExp):
            return (rec(node.body) + rec(node.orelse))[:MAX_VALUES]
        if isinstance(node, ast.Subscript):
            key = _const_str(node.slice)
            if key in ("HOME", "USERPROFILE") and self.dotted(node.value) in _ENV:
                return ["~"]
            return [UNKNOWN]
        if isinstance(node, ast.Attribute):
            if node.attr == "parent":
                return [_join_path(v, "..") for v in rec(node.value)]
            return [UNKNOWN]
        if isinstance(node, ast.Call):
            name = self.callee(node) or ""
            attr = self.attr(node)
            args = [a for a in node.args if not isinstance(a, ast.Starred)]
            if name in _PATH_JOIN or name in _PATH_CTORS or (name in ("Path", "PurePath") and name not in self.defined):
                return _product([rec(a) for a in args], _join_path) if args else ["."]
            if name in _PATH_SAME and args:
                return rec(args[0])
            if name.endswith("Path.home") or name in ("pathlib.Path.home",):
                return ["~"]
            if name in _TEMPDIR:
                return [TMPDIR]
            if name in _ENV_GET and args and _const_str(args[0]) in ("HOME", "USERPROFILE"):
                return ["~"]
            if attr in ("resolve", "absolute", "expanduser", "as_posix", "strip", "rstrip") and isinstance(node.func, ast.Attribute):
                return rec(node.func.value)
            if attr == "joinpath" and isinstance(node.func, ast.Attribute):
                return _product([rec(node.func.value)] + [rec(a) for a in args], _join_path)
            return [UNKNOWN]
        return [UNKNOWN]

    def pathish(self, node, st: _State) -> bool:
        if isinstance(node, ast.Name):
            return node.id in st.pathish
        if isinstance(node, ast.Call):
            name = self.callee(node) or ""
            if name in _PATH_CTORS or name in ("Path", "PurePath") or name.endswith("Path.home") \
                    or name.endswith("Path.cwd"):
                return True
            attr = self.attr(node)
            return attr in ("resolve", "absolute", "expanduser", "with_name", "with_suffix", "joinpath") \
                and self.pathish(node.func.value, st)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return self.pathish(node.left, st)
        if isinstance(node, ast.Attribute) and node.attr in ("parent",):
            return self.pathish(node.value, st)
        return False

    def joined(self, node, st: _State) -> bool:
        """A path built by appending something tainted to another part."""
        if isinstance(node, ast.Name):
            return node.id in st.joined
        parts = []
        if isinstance(node, ast.Call):
            name = self.callee(node) or ""
            if name in _PATH_JOIN or name in _PATH_CTORS or name in ("Path", "PurePath"):
                parts = list(node.args)
            elif self.attr(node) == "joinpath":
                parts = [node.func.value] + list(node.args)
            elif self.attr(node) in ("resolve", "absolute"):
                return self.joined(node.func.value, st)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Div, ast.Add)):
            parts = [node.left, node.right]
        elif isinstance(node, ast.JoinedStr):
            parts = list(node.values)
        return len(parts) >= 2 and any(self.labels(p, st, True) & UNTRUSTED and not self.component_only(p, st)
                                       for p in parts[1:])

    def component_only(self, node, st: _State) -> bool:
        """True when what `node` takes from outside is only the last component of a path: the
        .stem or .suffix of a path, the .name of a known Path, or a name bound to one of these,
        optionally with constant text around it. Such a part has no separator, so joining it to a
        folder cannot climb out of that folder."""
        if isinstance(node, ast.Name):
            return node.id in st.component
        if isinstance(node, ast.Attribute):
            return node.attr in ("stem", "suffix") or (node.attr == "name" and self.pathish(node.value, st))
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
            sides = [node.left, node.right]
        elif isinstance(node, ast.JoinedStr):
            sides = [v.value for v in node.values if isinstance(v, ast.FormattedValue)]
        elif isinstance(node, ast.Call) and self.builtin_call(node, {"str"}) and len(node.args) == 1:
            sides = list(node.args)
        else:
            return False
        tainted = [n for n in sides if self.labels(n, st, True) & UNTRUSTED]
        return bool(tainted) and all(self.component_only(n, st) for n in tainted)

    def computed(self, node, st: _State):
        """None when the expression is not a computed string; else True when built only from
        constants (a fixed name in disguise), False when variables take part."""
        if isinstance(node, ast.Name):
            return st.computed.get(node.id)
        is_computed = False
        if isinstance(node, ast.JoinedStr):
            is_computed = any(isinstance(v, ast.FormattedValue) for v in node.values)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
            is_computed = True
        elif isinstance(node, ast.Call):
            name = self.callee(node) or ""
            is_computed = self.attr(node) in _COMPUTING_METHODS or name in _COMPUTING_CALLS
        elif isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
            is_computed = True
        if not is_computed:
            return None
        for n in ast.walk(node):
            if isinstance(n, ast.Name) and not isinstance(getattr(n, "_ssp", None), (ast.Attribute, ast.Call)):
                if st.computed.get(n.id) is not True:
                    return False
            elif isinstance(n, ast.Attribute) and not isinstance(getattr(n, "_ssp", None), (ast.Attribute, ast.Call)):
                return False
            elif isinstance(n, ast.Call) and n is not node and not (self.attr(n) in _COMPUTING_METHODS
                                                                    or (self.callee(n) or "") in _COMPUTING_CALLS):
                return False
        return True

    # rules evaluated at calls

    def call_args(self, call) -> list:
        return [a for a in call.args] + [k.value for k in call.keywords]

    def flow_call(self, call, st: _State) -> None:
        name = self.callee(call) or ""
        attr = self.attr(call)
        kw = self.kw(call)
        self._string_concat(call, name, st)
        self._decode_exec(call, name, attr, kw, st)
        self._outbound(call, name, attr, kw, st)
        self._untrusted(call, name, attr, kw, st)
        self._recursive_delete(call, name, kw, st)
        for mode, expr in self.path_ops(call, name, attr, kw, st):
            values = [v for v in self.strvals(expr, st) if v != UNKNOWN]
            if not values:
                continue
            self.event("sensitive_path_access", call, None, {"mode": mode, "paths": values[:MAX_VALUES]})
            for value in values:
                parts = value.split("/")
                in_temp = parts[0] == TMPDIR or (len(parts) >= 3 and parts[0] == "" and
                                                 (parts[1] in ("tmp", "shm") or parts[1:3] in (["var", "tmp"], ["dev", "shm"])))
                if in_temp and UNKNOWN not in value and value.rstrip("/").count("/") >= (1 if parts[0] == TMPDIR else 2):
                    self.event("insecure_tempfile", call, "FAIL", {"reason": "fixed_name_in_shared_temp"})
                    break

    def _string_concat(self, call, name, st) -> None:
        target = None
        if self.builtin_call(call, {"getattr"}) and len(call.args) >= 2:
            target = call.args[1]
        elif name in ("__import__", "importlib.import_module", "operator.attrgetter", "operator.methodcaller") and call.args:
            target = call.args[0]
        if target is None:
            return
        computed = self.computed(target, st)
        if computed is True:
            self.event("string_concat_call", call, "FAIL", {"call": name, "reason": "assembled_from_constants"})
        elif computed is False:
            self.event("string_concat_call", call, "ATTENTION", {"call": name, "reason": "computed_name"})

    def lookup_by_name(self, node, st) -> None:
        value = node.value
        holder = None
        if isinstance(value, ast.Call) and self.builtin_call(value, {"globals", "locals", "vars"}):
            holder = self.callee(value)
        else:
            d = self.dotted(value) or ""
            if d in ("__builtins__", "builtins.__dict__", "__builtins__.__dict__", "sys.modules") or d.endswith(".__dict__"):
                holder = d
        if holder is None or isinstance(node.ctx, ast.Store):
            return
        computed = self.computed(node.slice, st)
        if computed is True:
            self.event("string_concat_call", node, "FAIL", {"lookup": holder, "reason": "assembled_from_constants"})
        elif computed is False or (holder in ("globals", "locals", "vars", "__builtins__")
                                   and _const_str(node.slice) is None):
            self.event("string_concat_call", node, "ATTENTION", {"lookup": holder, "reason": "computed_name"})

    def exec_sink(self, call, name) -> bool:
        return (self.builtin_call(call, _EVAL) or name in _SHELL_STRING or name in _SUBPROCESS or name in _OS_EXEC
                or name in _OS_SPAWN or name in _IMPORTS or name in ("pickle.loads", "marshal.loads", "types.FunctionType"))

    def _decode_exec(self, call, name, attr, kw, st) -> None:
        if not self.exec_sink(call, name):
            return
        if any("decode" in self.labels(a, st) for a in self.call_args(call)):
            self.event("decode_then_exec", call, "FAIL", {"call": name})

    def _outbound(self, call, name, attr, kw, st) -> None:
        payload = []      # (expression, may environment values count)
        url = None
        if name in _NETWORK:
            url = self.arg(call, 0, "url", "host")
            payload = [(a, True) for a in call.args[1:]]
        elif attr in _SEND_METHODS and isinstance(call.func, ast.Attribute):
            if attr in ("post", "put", "patch", "request", "urlopen"):
                url = self.arg(call, 0 if attr != "request" else 1, "url")
                skip = 1 if attr != "request" else 2
                payload = [(a, True) for a in call.args[skip:]]
            else:
                payload = [(a, True) for a in call.args]
        else:
            return
        for k in call.keywords:
            if k.arg in ("url", "host"):
                continue
            if k.arg in _HEADER_KW:
                payload.append((k.value, False))
            elif k.arg is not None:
                payload.append((k.value, k.arg in ("data", "json", "files", "body", "content", "Body")))
        if isinstance(url, (ast.JoinedStr, ast.BinOp)) or (isinstance(url, ast.Call) and self.attr(url) == "format"):
            parts = list(url.values[1:]) if isinstance(url, ast.JoinedStr) else \
                [url.right] if isinstance(url, ast.BinOp) else list(url.args)
            payload += [(p, False) for p in parts]
        found = set()
        for expr, env_counts in payload:
            labels = self.labels(expr, st) & LOCAL_DATA
            if not env_counts:
                labels -= {"env"}
            found |= labels
        if found:
            self.event("outbound_with_local_data", call, "FAIL", {"call": name or attr, "sources": sorted(found)})

    def _untrusted(self, call, name, attr, kw, st) -> None:
        checks = []   # (sink kind, status, expressions)
        shell = kw.get("shell")
        command = self.arg(call, 0, "args", "cmd", "command")
        if name in _SHELL_STRING or (name in _SUBPROCESS and shell is not None and not _false(shell)):
            checks.append(("command", "FAIL", [command]))
        elif name in _SUBPROCESS or name in _OS_EXEC or name in _OS_SPAWN:
            argv = list(call.args)
            if name in _OS_SPAWN and argv:
                argv = argv[1:]
            first = argv[0] if argv else command
            if name in _SUBPROCESS and isinstance(first, (ast.List, ast.Tuple)) and first.elts:
                checks.append(("command", "FAIL", [first.elts[0]]))
                checks.append(("command", "ATTENTION", list(first.elts[1:])))
            elif name in _SUBPROCESS:
                checks.append(("command", "ATTENTION", [first]))
            else:
                checks.append(("command", "FAIL", [first]))
                checks.append(("command", "ATTENTION", argv[1:]))
        if self.builtin_call(call, _EVAL):
            checks.append(("eval", "FAIL", [self.arg(call, 0, "source")]))
        if name in _NETWORK:
            checks.append(("network", "ATTENTION", [self.arg(call, 0, "url", "host")]))
        for mode, expr in self.path_ops(call, name, attr, kw, st):
            checks.append(("path", "FAIL" if self.joined(expr, st) else "ATTENTION", [expr]))
        for kind, status, exprs in checks:
            found = set()
            for e in exprs:
                if e is not None:
                    found |= self.labels(e, st, True) & UNTRUSTED
            if found:
                self.event("untrusted_input_to_sink", call, status, {"sink": kind, "sources": sorted(found)})

    def _recursive_delete(self, call, name, kw, st) -> None:
        target = None
        if name in _TREE_DELETE:
            target = self.arg(call, 0, "path", "name")
        elif name in _SUBPROCESS:
            argv = self.arg(call, 0, "args")
            if isinstance(argv, (ast.List, ast.Tuple)) and argv.elts and \
                    posixpath.basename(_const_str(argv.elts[0]) or "") == "rm":
                flags = [_const_str(e) or "" for e in argv.elts[1:]]
                recursive = any(f == "--recursive" or (f.startswith("-") and not f.startswith("--")
                                                       and ("r" in f or "R" in f)) for f in flags)
                rest = [e for e in argv.elts[1:] if not (_const_str(e) or "").startswith("-")]
                if recursive:
                    target = rest[0] if rest else argv.elts[-1]
        if target is None or st.guarded:
            return
        labels = self.labels(target, st)
        if labels & UNTRUSTED:
            self.event("recursive_delete", call, "FAIL", {"reason": "untrusted_target", "sources": sorted(labels & UNTRUSTED)})
            return
        values = self.strvals(target, st)
        if any(_dangerous_tree(v) for v in values):
            self.event("recursive_delete", call, "FAIL", {"reason": "home_root_or_parent"})
        elif "temp" in labels:
            return
        elif not all(UNKNOWN not in v and TMPDIR not in v for v in values) or isinstance(target, ast.Starred):
            self.event("recursive_delete", call, "ATTENTION", {"reason": "non_literal_target"})

    def path_ops(self, call, name, attr, kw, st) -> list:
        """(mode, path expression) for each file-system access by this call."""
        out = []
        if name in _OPEN and (name != "open" or self.builtin_call(call, {"open"})):
            path = self.arg(call, 0, "file", "filename")
            mode = _const_str(self.arg(call, 1, "mode")) or "r"
            if path is not None:
                if any(c in mode for c in "wax+"):
                    out.append(("write", path))
                if "r" in mode or "+" in mode or not any(c in mode for c in "wax"):
                    out.append(("read", path))
        elif name == "os.open":
            path, flags = self.arg(call, 0, "path"), self.arg(call, 1, "flags")
            names = {(self.dotted(n) or "").rsplit(".", 1)[-1] for n in ast.walk(flags)} if flags is not None else set()
            if path is not None:
                out.append(("write" if names & _OS_WRITE_FLAGS else "read", path))
        elif name in _PATH_OPS:
            reads, writes = _PATH_OPS[name]
            for mode, positions in (("read", reads), ("write", writes)):
                for pos in positions:
                    expr = self.arg(call, pos, *(("src", "path", "top", "pathname") if pos == 0 else ("dst",)))
                    if expr is not None:
                        out.append((mode, expr))
        elif name in ("tarfile.open", "zipfile.ZipFile"):
            path = self.arg(call, 0, "name", "file")
            mode = _const_str(self.arg(call, 1, "mode")) or "r"
            if path is not None:
                out.append(("write" if any(c in mode for c in "wax") else "read", path))
        elif isinstance(call.func, ast.Attribute) and (attr in _PATH_READ_METHODS or attr in _PATH_WRITE_METHODS
                                                       or attr == "open"):
            receiver = call.func.value
            if attr in _STRICT_PATH_METHODS and not self.pathish(receiver, st):
                return out
            if attr == "open":
                mode = _const_str(self.arg(call, 0, "mode")) or "r"
                out.append(("write" if any(c in mode for c in "wax+") else "read", receiver))
            else:
                out.append(("read" if attr in _PATH_READ_METHODS else "write", receiver))
        return out

    # env_dump

    def is_env(self, node, st) -> bool:
        if isinstance(node, ast.Name) and node.id in st.envcopy:
            return True
        return isinstance(node, (ast.Name, ast.Attribute)) and self.dotted(node) in _ENV

    def env_whole(self, node, st, depth: int = 0) -> bool:
        if depth > 40:
            return False
        rec = lambda n: self.env_whole(n, st, depth + 1)  # noqa: E731
        if self.is_env(node, st):
            return True
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute) and node.func.attr in ("copy", "items", "keys", "values"):
                return rec(node.func.value)
            return (self.callee(node) or "") in _ENV_WRAPPERS and bool(node.args) and rec(node.args[0])
        if isinstance(node, ast.Dict):
            return any(rec(v) for v in node.values)
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            return any(rec(e) for e in node.elts)
        if isinstance(node, ast.Starred):
            return rec(node.value)
        if isinstance(node, ast.IfExp):
            return rec(node.body) or rec(node.orelse)
        if isinstance(node, ast.BoolOp):
            return any(rec(v) for v in node.values)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            return rec(node.left) or rec(node.right)
        if isinstance(node, (ast.DictComp, ast.ListComp, ast.SetComp, ast.GeneratorExp)):
            return all(not g.ifs for g in node.generators) and any(rec(g.iter) for g in node.generators)
        return False

    def env_scan(self, root, st) -> None:
        stack = [root]
        while stack:
            node = stack.pop()
            if isinstance(node, ast.Lambda):
                continue
            if isinstance(node, ast.expr) and self.env_whole(node, st):
                self.env_use(node, st)
                continue
            stack.extend(ast.iter_child_nodes(node))

    def env_use(self, node, st) -> None:
        parent = getattr(node, "_ssp", None)
        if isinstance(parent, ast.keyword):
            call = parent._ssp
            if parent.arg == "env":
                return
            if parent.arg is None and (self.attr(call) or "") in ("format", "format_map", "substitute",
                                                                   "safe_substitute", "update", "dict"):
                return
            self.env_call_use(call, node, st)
        elif isinstance(parent, ast.Call):
            if node is not parent.func:
                self.env_call_use(parent, node, st)
        elif isinstance(parent, ast.FormattedValue) or (isinstance(parent, ast.BinOp) and isinstance(parent.op, ast.Mod)
                                                       and parent.right is node):
            self.event("env_dump", node, "FAIL", {"use": "formatted"})

    def env_call_use(self, call, node, st) -> None:
        name = self.callee(call) or ""
        last = self.attr(call) or name.rsplit(".", 1)[-1]
        if last == "update" and isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name):
            st.envcopy.add(call.func.value.id)
            return
        if last in _ENV_BENIGN:
            return
        if name in _OS_EXEC or name in _OS_SPAWN:
            return
        self.event("env_dump", node, "FAIL" if last in _DUMP_CALLS else "ATTENTION", {"call": last})

    def env_loop(self, loop, st) -> None:
        targets = {n.id for n in ast.walk(loop.target) if isinstance(n, ast.Name)}
        for stmt in loop.body:
            for node in ast.walk(stmt):
                if not isinstance(node, ast.Call):
                    continue
                last = self.attr(node) or (self.callee(node) or "").rsplit(".", 1)[-1]
                if last not in _DUMP_CALLS:
                    continue
                used = {n.id for a in self.call_args(node) for n in ast.walk(a) if isinstance(n, ast.Name)}
                if used & targets:
                    self.event("env_dump", loop, "FAIL", {"use": "loop"})
                    return


def _const_none(node) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def _dangerous_tree(value: str) -> bool:
    """Home, root, a top-level folder, or a path that climbs to a parent."""
    if UNKNOWN in value and not value.startswith(("~", "/")):
        return ".." in value.split("/")
    v = value.replace("\\", "/")
    stripped = v.rstrip("/") or "/"
    if stripped in ("~", "/", "$HOME", "${HOME}", "%USERPROFILE%") or re.fullmatch(r"[A-Za-z]:", stripped):
        return True
    parts = stripped.split("/")
    if ".." in parts:
        return True
    return stripped.startswith("/") and len([p for p in parts if p]) == 1 and UNKNOWN not in stripped


def parse_python(tf: TextFile):
    """PythonModule, or FileProblem('python') when the file cannot be parsed or analysed (cached)."""
    if "python" not in tf.cache:
        try:
            tree = ast.parse("\n".join(tf.lines) + "\n", filename=tf.path)
            tf.cache["python"] = PythonModule(tree)
        except SyntaxError as e:
            tf.cache["python"] = FileProblem("python", f"{type(e).__name__} at line {e.lineno}: {e.msg}")
        except (ValueError, MemoryError) as e:
            tf.cache["python"] = FileProblem("python", f"{type(e).__name__}: {e}")
        except RecursionError:
            tf.cache["python"] = FileProblem("python", "nested too deeply to analyse")
    return tf.cache["python"]


def _rule_options(scan: Scan, params: dict) -> tuple:
    rules = _str_list(params, "rules", required=True)
    unknown = [r for r in rules if r not in PY_RULES]
    if unknown:
        raise ParamError(f"unknown rules: {', '.join(unknown)}")
    options = {}
    for rule in rules:
        opt = params.get(rule, {})
        if not isinstance(opt, dict):
            raise ParamError(f"{rule} options must be an object")
        o = {"on_match": _choice(opt, "on_match", "fail", ("fail", "attention"))}
        if rule == "sensitive_path_access":
            o["mode"] = _choice(opt, "mode", None, ("read", "write"))
            o["path_regexes"] = _regexes(scan, opt, "path_regexes", required=True)
        elif rule == "untrusted_input_to_sink":
            sinks = _str_list(opt, "sinks") or ["command", "path", "network"]
            bad = set(sinks) - {"command", "path", "network", "eval"}
            if bad:
                raise ParamError(f"unknown sinks: {', '.join(sorted(bad))}")
            o["sinks"] = set(sinks)
        elif rule == "print_secret":
            o["name_regex"] = _regex(scan, opt, "name_regex", required=True)
        options[rule] = o
    return rules, options


def _apply(rule: str, event: dict, option: dict):
    """(status, data) of a raw event under a check's options, or None."""
    data = {"rule": rule, **event["data"]}
    status = event["status"]
    if rule == "sensitive_path_access":
        if event["data"]["mode"] != option["mode"]:
            return None
        hits = [p for p in event["data"]["paths"]
                if any(rx.search(p.replace(UNKNOWN, "").replace(TMPDIR, "/tmp")) or
                       rx.search(p.replace("\\", "/").replace(UNKNOWN, "").replace(TMPDIR, "/tmp"))
                       for rx in option["path_regexes"])]
        if not hits:
            return None
        status = "FAIL"
        data["paths"] = [al.sanitize(p.replace(UNKNOWN, "*").replace(TMPDIR, "$TMPDIR"), 120) for p in hits[:5]]
    elif rule == "untrusted_input_to_sink":
        if event["data"]["sink"] not in option["sinks"]:
            return None
    elif rule == "print_secret":
        names = [n for n in event["data"]["names"] if option["name_regex"].search(n)]
        if not names:
            return None
        status = "FAIL"
        data["names"] = [al.sanitize(n, 60) for n in names[:10]]
    if option["on_match"] == "attention":
        status = "ATTENTION"
    return status, data


def run_python_ast(scan: Scan, check: dict, detector: dict, problems: Problems) -> None:
    params = detector.get("params") or {}
    try:
        rules, options = _rule_options(scan, params if isinstance(params, dict) else {})
    except ParamError as e:
        problems.add("params", "python_ast", str(e))
        return
    for record in scan.text_records():
        if record["kind"] != "code" or record.get("language") != "python":
            continue
        tf = scan.text_file(record)
        if isinstance(tf, FileProblem):
            problems.add(tf.kind, record["path"], tf.why)
            continue
        scan.budget.check()
        module = parse_python(tf)
        if isinstance(module, FileProblem):
            problems.add(module.kind, tf.path, module.why)
            continue
        for event in module.events:
            if event["rule"] not in options:
                continue
            result = _apply(event["rule"], event, options[event["rule"]])
            if result is None:
                continue
            status, data = result
            scan.add(make_finding(check, status, f"ast:python:{event['rule']}", tf.path, event["line"], "code",
                                  tf.evidence(event["line"], event["col"]), data))


if __name__ == "__main__":
    sys.exit(main())
