#!/usr/bin/env python3
"""Intake stage of skill-security-auditor: snapshot each input, inventory each skill, check structure.

usage: normalize_input.py --out RUN_DIR [--work-dir DIR] [--policy FILE] [--git-ref REF] [--now ISO]
                          [--pasted FILE --name NAME] INPUT...

INPUT is a skill folder, a folder that holds skills, a SKILL.md file, an archive (zip, .skill, tar,
tar.gz or tgz, tar.bz2, tar.xz; recognised by its first bytes, not only its name) or a Git URL
(https, ssh, or the user@host:path form). Pasted text is passed as a file with --pasted and a folder
name with --name; both can be repeated in pairs. --policy can be repeated; each file may only make
the bundled policy stricter (auditlib.load_policy).

Every input is copied into a work folder (the snapshot, the only copy later stages read). Every
folder with a SKILL.md becomes one audited skill; nested skills are audited on their own and their
files also belong to the parent. An input with no SKILL.md still yields one invalid entry. Per skill
the script writes <RUN_DIR>/skills/<slug>/inventory.json (schemas/inventory.schema.json) and
findings.structure.json (stage 'structure', checks HY-01 and FS-05), then <RUN_DIR>/run.json, and
prints a JSON summary on stdout.

Exit codes: 0 every skill is valid; 1 at least one skill is invalid (it will be REJECTED); 2 usage,
input or internal error, and no run folder was written.

Safety: nothing from the input is executed, imported, sourced or installed; files are read as bytes.
Links are recorded and never followed or created. Snapshot files are written read-only and without
execute bits. The only program started is git, for Git URL inputs, with hooks, submodules, symbolic
links, LFS filters and local transports disabled.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # running the auditor must never add compiled files to the skill

import argparse  # noqa: E402
import bz2  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
import lzma  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import stat  # noqa: E402
import struct  # noqa: E402
import subprocess  # noqa: E402
import tarfile  # noqa: E402
import tempfile  # noqa: E402
import unicodedata  # noqa: E402
import urllib.parse  # noqa: E402
import zipfile  # noqa: E402
import zlib  # noqa: E402
from dataclasses import dataclass, field  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Optional  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auditlib  # noqa: E402

VERSION = auditlib.VERSION
CHECK_STRUCTURE = "HY-01"
CHECK_ARCHIVE = "FS-05"
DETECTOR_STRUCTURE = "structure:skill_structure"
DETECTOR_ARCHIVE = "structure:archive_safety"

NAME_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
MAX_NAME_CHARS = 64
MAX_DESCRIPTION_CHARS = 1024
MAX_COMPATIBILITY_CHARS = 500

RATIO_GRACE_BYTES = 1 << 20     # compression ratios are only judged after this many output bytes
MAX_LINK_TARGET_BYTES = 4096
MAX_ISSUES_PER_CODE = 100       # further occurrences of one rule are counted, not listed
GIT_TIMEOUT_SECONDS = 600
CHUNK = 1 << 16
READ_ONLY = stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH
_O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_O_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
_O_BINARY = getattr(os, "O_BINARY", 0)
_DATA_FILTER = getattr(tarfile, "data_filter", None)   # Python 3.12+ (and some security backports)
_NULL_WORDS = ("~", "null", "Null", "NULL")


class InputError(auditlib.AuditError):
    """A problem with the command line or with an input: exit code 2, no verdict."""


# =================================================================================================
# Small helpers
# =================================================================================================

def _json_safe(text: str) -> str:
    """Undecodable bytes in names (surrogate escapes) become visible \\xNN text."""
    try:
        text.encode("utf-8")
        return text
    except UnicodeEncodeError:
        try:
            return text.encode("utf-8", "surrogateescape").decode("utf-8", "backslashreplace")
        except UnicodeEncodeError:
            return text.encode("utf-8", "surrogatepass").decode("utf-8", "backslashreplace")


def _disp(text) -> str:
    """Untrusted text shortened and made visible, for messages and evidence."""
    return auditlib.sanitize(_json_safe(str(text)), 120)


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _fold(path: str) -> str:
    """Collision key: case and Unicode compatibility differences ignored."""
    return unicodedata.normalize("NFKC", unicodedata.normalize("NFKC", path).casefold())


def _err(exc: BaseException):
    text = _disp(f"{type(exc).__name__}: {exc}")
    return (text, text)


def _inside(path: str, folder: str) -> bool:
    return folder == "" or path == folder or path.startswith(folder + "/")


def _rel_to(path: str, folder: str) -> str:
    return path if folder == "" else path[len(folder) + 1:]


def _parent(path: str) -> str:
    return path.rsplit("/", 1)[0] if "/" in path else ""


def _basename(path: str) -> str:
    return path.rsplit("/", 1)[-1]


# =================================================================================================
# Frontmatter: a strict, safe subset of YAML
# =================================================================================================

_FM_MESSAGES = {
    "fm_missing": ("SKILL.md does not start with a '---' line that opens a YAML frontmatter block",
                   "o SKILL.md não começa com uma linha '---' que abre um bloco de frontmatter YAML"),
    "fm_not_closed": ("the block is not closed by a '---' line",
                      "o bloco não é fechado por uma linha '---'"),
    "fm_cr": ("there is a carriage return that is not followed by a line feed",
              "há um retorno de carro (CR) sem a quebra de linha (LF) logo depois"),
    "fm_control": ("there is the control character U+{cp}",
                   "há o caractere de controle U+{cp}"),
    "fm_tab_indent": ("tabs are used for indentation",
                      "há tabulações na indentação"),
    "fm_tab": ("a tab appears outside a quoted or block value",
               "há uma tabulação fora de um valor entre aspas ou em bloco"),
    "fm_marker": ("the sequence '---' or a '...' line appears inside the block, which makes its end "
                  "ambiguous (more than one document)",
                  "a sequência '---' ou uma linha '...' aparece dentro do bloco, o que deixa o fim "
                  "dele ambíguo (mais de um documento)"),
    "fm_directive": ("YAML directives (lines that start with '%') are not allowed",
                     "diretivas YAML (linhas que começam com '%') não são permitidas"),
    "fm_anchor": ("anchors ('&') and aliases ('*') are not allowed",
                  "âncoras ('&') e aliases ('*') não são permitidos"),
    "fm_tag": ("tags ('!' and '!!') are not allowed",
               "tags ('!' e '!!') não são permitidas"),
    "fm_merge": ("merge keys ('<<') are not allowed",
                 "chaves de mesclagem ('<<') não são permitidas"),
    "fm_complex_key": ("complex keys ('?') are not allowed",
                       "chaves complexas ('?') não são permitidas"),
    "fm_quoted_key": ("keys in quotes are not allowed",
                      "chaves entre aspas não são permitidas"),
    "fm_bad_key": ("expected a 'key: value' line, with a key made of letters, digits, '_', '.' and '-'",
                   "era esperada uma linha 'chave: valor', com a chave formada por letras, dígitos, "
                   "'_', '.' e '-'"),
    "fm_colon_space": ("a key must be followed by a colon and a space",
                       "a chave precisa ser seguida de dois-pontos e um espaço"),
    "fm_duplicate": ("the key '{key}' appears more than once",
                     "a chave '{key}' aparece mais de uma vez"),
    "fm_nesting": ("nesting deeper than one level (a map of text values) is not allowed",
                   "aninhamento com mais de um nível (um mapa de valores de texto) não é permitido"),
    "fm_not_mapping": ("the frontmatter must be a set of 'key: value' lines",
                       "o frontmatter precisa ser um conjunto de linhas 'chave: valor'"),
    "fm_indent": ("unexpected indentation",
                  "indentação inesperada"),
    "fm_plain_colon": ("a value without quotes cannot contain ': ' or end with ':'; put it in quotes",
                       "um valor sem aspas não pode conter ': ' nem terminar com ':'; coloque-o entre "
                       "aspas"),
    "fm_plain_start": ("a value without quotes cannot start with '{ch}'; put it in quotes",
                       "um valor sem aspas não pode começar com '{ch}'; coloque-o entre aspas"),
    "fm_unclosed_quote": ("a quoted value must end on the same line",
                          "um valor entre aspas precisa terminar na mesma linha"),
    "fm_after_quote": ("unexpected text after a quoted value or a list",
                       "há texto inesperado depois de um valor entre aspas ou de uma lista"),
    "fm_escape": ("unknown or invalid escape sequence '{esc}'",
                  "sequência de escape desconhecida ou inválida '{esc}'"),
    "fm_escape_hidden": ("an escape sequence produces the invisible or control character U+{cp}",
                         "uma sequência de escape gera o caractere invisível ou de controle U+{cp}"),
    "fm_flow": ("a list or map in brackets must close on the same line and hold only plain or quoted "
                "text",
                "uma lista ou um mapa entre colchetes ou chaves precisa fechar na mesma linha e ter "
                "apenas texto simples ou entre aspas"),
    "fm_flow_empty": ("a list or map in brackets has an empty item",
                      "uma lista ou um mapa entre colchetes ou chaves tem um item vazio"),
    "fm_block_header": ("invalid block value header '{h}'",
                        "cabeçalho de valor em bloco inválido '{h}'"),
    "fm_block_indent": ("a blank line at the start of a block value has more spaces than its first "
                        "line of text",
                        "uma linha em branco no início de um valor em bloco tem mais espaços que a "
                        "primeira linha de texto"),
    "fm_block_in_list": ("block values ('|' or '>') inside lists are not supported",
                         "valores em bloco ('|' ou '>') dentro de listas não são suportados"),
    "fm_comment_inside": ("a comment cannot interrupt a multi-line value",
                          "um comentário não pode interromper um valor de várias linhas"),
    "fm_continuation": ("a continuation line cannot start with '{ch}'; put the value in quotes",
                        "uma linha de continuação não pode começar com '{ch}'; coloque o valor entre "
                        "aspas"),
}

_KEY_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
_KEYISH_RE = re.compile(r"(?:[A-Za-z0-9_][A-Za-z0-9_.-]*|\"[^\"]*\"|'[^']*') *:(?: |$)")
_BLOCK_HEADER_RE = re.compile(r"([|>])(?:([1-9])([+-])?|([+-])([1-9])?)?(?: +#.*| *)")
_SIMPLE_ESCAPES = {
    "0": "\x00", "a": "\x07", "b": "\x08", "t": "\t", "\t": "\t", "n": "\n", "v": "\x0b",
    "f": "\x0c", "r": "\r", "e": "\x1b", " ": " ", '"': '"', "/": "/", "\\": "\\", "N": "\x85",
    "_": "\xa0", "L": "\u2028", "P": "\u2029",
}
_HEX_ESCAPES = {"x": 2, "u": 4, "U": 8}


@dataclass
class FrontmatterIssue:
    line: int
    code: str
    en: str
    pt: str

    def text(self) -> str:
        return f"line {self.line}: {self.en}"


class _FMError(Exception):
    def __init__(self, line: int, code: str, **fmt):
        super().__init__(code)
        en, pt = _FM_MESSAGES[code]
        self.issue = FrontmatterIssue(line, code, en.format(**fmt), pt.format(**fmt))


def parse_frontmatter(text: str):
    """Parse the YAML frontmatter at the top of a SKILL.md with a strict, safe subset of YAML.

    Returns (data, issues). `data` is a dict, or None when the frontmatter is missing or cannot be
    read safely; `issues` lists 'line N: problem' strings and is empty when `data` is usable.

    The block starts with a '---' line on line 1 and ends at the next '---' line (trailing spaces
    allowed on both; a leading byte order mark and CRLF line ends are accepted).

    Supported: 'key: value' lines with plain or quoted values ("..." with YAML escapes, '...' with
    '' for a quote), plain values that continue on more-indented lines (folded with spaces), '|' and
    '>' block values with chomping and indentation indicators, block lists ('- item') and one-line
    flow lists ('[a, "b"]') of text, one level of nested text maps (block or one-line flow), and
    comments. Every value stays a string; a plain ~ or null becomes "".

    Rejected, which makes the frontmatter unusable: anchors and aliases, tags, directives, more than
    one document (a '---' sequence or a '...' line inside the block), complex and merge keys, quoted
    keys, duplicate keys at any level (a smuggling vector), nesting deeper than one map of text,
    tabs in indentation or outside quoted and block values, control characters, line separators,
    carriage returns without a line feed, multi-line quoted or flow values, plain values with ': ',
    and escapes that produce invisible or control characters.
    """
    data, issues, _ = _parse_frontmatter(text)
    return data, [i.text() for i in issues]


def _parse_frontmatter(text: str):
    """(data or None, [FrontmatterIssue], {top-level key: line number in SKILL.md})."""
    try:
        lines = _frontmatter_lines(text)
        parser = _FMParser(lines)
        data = parser.parse()
    except _FMError as e:
        return None, [e.issue], {}
    return data, [], parser.key_lines


def _frontmatter_lines(text: str):
    """The (line number, text) pairs between the opening and the closing '---' lines."""
    if text.startswith("\ufeff"):
        text = text[1:]
    raw = text.split("\n")
    first = raw[0][:-1] if raw[0].endswith("\r") else raw[0]
    if first.rstrip(" \t") != "---":
        raise _FMError(1, "fm_missing")
    out = []
    for idx in range(1, len(raw)):
        line = raw[idx][:-1] if raw[idx].endswith("\r") else raw[idx]
        number = idx + 1
        if line.rstrip(" \t") == "---":
            return out
        _check_raw_line(line, number)
        out.append((number, line))
    raise _FMError(len(raw), "fm_not_closed")


def _check_raw_line(line: str, number: int) -> None:
    if "\r" in line:
        raise _FMError(number, "fm_cr")
    for ch in line:
        cp = ord(ch)
        if (cp < 32 and ch != "\t") or cp == 127 or 0x80 <= cp <= 0x9F or ch in "\u2028\u2029\ufeff":
            raise _FMError(number, "fm_control", cp=f"{cp:04X}")
    if "---" in line or line == "..." or line.startswith(("... ", "...\t")):
        raise _FMError(number, "fm_marker")
    lead = line[: len(line) - len(line.lstrip(" \t"))]
    if "\t" in lead:
        raise _FMError(number, "fm_tab_indent")


def _indent(s: str) -> int:
    return len(s) - len(s.lstrip(" "))


def _blank(s: str) -> bool:
    return s.strip(" ") == ""


class _FMParser:
    """Line-based recursive parser; every method raises _FMError on the first problem."""

    def __init__(self, lines):
        self.lines = lines
        self.key_lines = {}

    def _skip(self, i: int) -> int:
        """Index of the next line that is neither blank nor a comment."""
        while i < len(self.lines):
            s = self.lines[i][1]
            if not _blank(s) and not s.lstrip(" ").startswith("#"):
                break
            i += 1
        return i

    def parse(self) -> dict:
        data = {}
        i = self._skip(0)
        while i < len(self.lines):
            number, s = self.lines[i]
            if _indent(s) != 0:
                raise _FMError(number, "fm_indent")
            self._key_line_start(s, number, top=True)
            key, rest = self._key(s, 0, number)
            if key in data:
                raise _FMError(number, "fm_duplicate", key=key)
            value, i = self._value(i, 0, rest, depth=1)
            data[key] = value
            self.key_lines[key] = number
            i = self._skip(i)
        return data

    @staticmethod
    def _key_line_start(content: str, number: int, top: bool) -> None:
        c = content[:1]
        if top and c == "%":
            raise _FMError(number, "fm_directive")
        if content == "-" or content.startswith("- "):
            raise _FMError(number, "fm_not_mapping" if top else "fm_indent")
        if c == "?" and (len(content) == 1 or content[1] == " "):
            raise _FMError(number, "fm_complex_key")
        if content.startswith("<<"):
            raise _FMError(number, "fm_merge")
        if c in ("&", "*"):
            raise _FMError(number, "fm_anchor")
        if c == "!":
            raise _FMError(number, "fm_tag")
        if c in ("'", '"'):
            raise _FMError(number, "fm_quoted_key")
        if c and c in "[{|>":
            raise _FMError(number, "fm_not_mapping")

    @staticmethod
    def _key(s: str, indent: int, number: int):
        m = _KEY_RE.match(s, indent)
        if not m:
            raise _FMError(number, "fm_bad_key")
        after = s[m.end():]
        if not after.startswith(":"):
            raise _FMError(number, "fm_colon_space" if after.lstrip(" ").startswith(":") else "fm_bad_key")
        after = after[1:]
        if after and after[0] != " ":
            raise _FMError(number, "fm_tab" if after[0] == "\t" else "fm_colon_space")
        return m.group(0), after

    def _value(self, i: int, key_indent: int, rest: str, depth: int):
        """Parse the value of the key on line i; returns (value, index of the next line)."""
        number = self.lines[i][0]
        text = rest.lstrip(" ")
        if text == "" or text.startswith("#"):
            return self._nested(i, key_indent, depth)
        c = text[0]
        if c in "|>":
            return self._block_scalar(i, key_indent, text, number)
        if c in "[{":
            if depth > 1:
                raise _FMError(number, "fm_nesting")
            value, after = (self._flow_list if c == "[" else self._flow_map)(text, number)
            self._end_of_value(after, number)
            return value, i + 1
        if c in "'\"":
            value, after = self._quoted(text, number)
            self._end_of_value(after, number)
            return value, i + 1
        return self._plain(i, key_indent, text, number)

    def _nested(self, i: int, key_indent: int, depth: int):
        """A key with nothing after the colon: a list, a map or a scalar on the next lines, or ''."""
        j = self._skip(i + 1)
        if j >= len(self.lines):
            return "", i + 1
        number, s = self.lines[j]
        ind = _indent(s)
        content = s[ind:]
        if (content == "-" or content.startswith("- ")) and ind >= key_indent:
            if depth > 1:
                raise _FMError(number, "fm_nesting")
            return self._block_list(j, ind)
        if ind <= key_indent:
            return "", i + 1
        if content.startswith("<<") or (content[:1] == "?" and content[1:2] in ("", " ")):
            self._key_line_start(content, number, top=False)  # merge or complex key: say so
        if _KEYISH_RE.match(content):
            if depth > 1:
                raise _FMError(number, "fm_nesting")
            return self._block_map(j, ind)
        c = content[0]
        if c in "[{":
            if depth > 1:
                raise _FMError(number, "fm_nesting")
            value, after = (self._flow_list if c == "[" else self._flow_map)(content, number)
            self._end_of_value(after, number)
            return value, j + 1
        if c in "'\"":
            value, after = self._quoted(content, number)
            self._end_of_value(after, number)
            return value, j + 1
        if c in "|>":
            raise _FMError(number, "fm_block_header", h=_disp(content))
        return self._plain(j, key_indent, content, number)

    def _block_map(self, j: int, map_indent: int):
        result = {}
        while j < len(self.lines):
            number, s = self.lines[j]
            ind = _indent(s)
            if ind < map_indent:
                break
            if ind > map_indent:
                raise _FMError(number, "fm_indent")
            self._key_line_start(s[ind:], number, top=False)
            key, rest = self._key(s, ind, number)
            if key in result:
                raise _FMError(number, "fm_duplicate", key=key)
            value, j = self._value(j, map_indent, rest, depth=2)
            result[key] = value
            j = self._skip(j)
        return result, j

    def _block_list(self, j: int, list_indent: int):
        items = []
        while j < len(self.lines):
            number, s = self.lines[j]
            ind = _indent(s)
            if ind < list_indent:
                break
            content = s[ind:]
            is_item = content == "-" or content.startswith("- ")
            if ind > list_indent:
                raise _FMError(number, "fm_indent")
            if not is_item:
                if list_indent == 0:
                    break  # a list at column 0 ends at the next top-level key
                raise _FMError(number, "fm_indent")
            text = content[1:].lstrip(" ")
            if text.startswith("\t"):
                raise _FMError(number, "fm_tab")
            if text == "" or text.startswith("#"):
                k = self._skip(j + 1)
                if k < len(self.lines) and _indent(self.lines[k][1]) > list_indent:
                    raise _FMError(self.lines[k][0], "fm_nesting")
                items.append("")
                j = self._skip(j + 1)
                continue
            c = text[0]
            if text == "-" or text.startswith("- ") or c in "[{" or _KEYISH_RE.match(text):
                raise _FMError(number, "fm_nesting")
            if c in "|>":
                raise _FMError(number, "fm_block_in_list")
            if c in "'\"":
                value, after = self._quoted(text, number)
                self._end_of_value(after, number)
                j += 1
            else:
                value, j = self._plain(j, list_indent, text, number)
            items.append(value)
            j = self._skip(j)
        return items, j

    @staticmethod
    def _end_of_value(after: str, number: int) -> None:
        """After a quoted value or a flow list only spaces and a comment may follow."""
        if after == "":
            return
        if after[0] == " ":
            tail = after.lstrip(" ")
            if tail == "" or tail.startswith("#"):
                return
        if "\t" in after:
            raise _FMError(number, "fm_tab")
        raise _FMError(number, "fm_after_quote")

    def _plain(self, i: int, base_indent: int, text: str, number: int):
        """A plain value, folded over more-indented continuation lines."""
        first, ended = self._plain_segment(text, number, first=True)
        parts = [first]
        last = i
        pending = 0
        j = i + 1
        while j < len(self.lines):
            number_j, s = self.lines[j]
            if _blank(s):
                pending += 1
                j += 1
                continue
            ind = _indent(s)
            if ind <= base_indent:
                break
            content = s[ind:]
            if content.startswith("#"):
                k = self._skip(j)
                if k < len(self.lines) and _indent(self.lines[k][1]) > base_indent:
                    raise _FMError(self.lines[k][0], "fm_comment_inside")
                break
            if ended:
                raise _FMError(number_j, "fm_comment_inside")
            segment, ended = self._plain_segment(content, number_j, first=False)
            parts.extend([""] * pending)
            parts.append(segment)
            pending = 0
            last = j
            j += 1
        if len(parts) == 1 and parts[0] in _NULL_WORDS:
            return "", last + 1
        out = parts[0]
        blanks = 0
        for part in parts[1:]:
            if part == "":
                blanks += 1
                continue
            out += ("\n" * blanks) if blanks else " "
            out += part
            blanks = 0
        return out, last + 1

    @staticmethod
    def _plain_segment(text: str, number: int, first: bool):
        if "\t" in text:
            raise _FMError(number, "fm_tab")
        ended = False
        cut = text.find(" #")
        if cut >= 0:
            text = text[:cut]
            ended = True
        text = text.rstrip(" ")
        c = text[:1]
        if first:
            if c in ("&", "*"):
                raise _FMError(number, "fm_anchor")
            if c == "!":
                raise _FMError(number, "fm_tag")
            if c and c in "%@`,]}":
                raise _FMError(number, "fm_plain_start", ch=c)
            if c and c in "-?:" and (len(text) == 1 or text[1] == " "):
                raise _FMError(number, "fm_plain_start", ch=c)
        elif c and c in "-?:,[]{}#&*!|>'\"%@`":
            raise _FMError(number, "fm_continuation", ch=c)
        if ": " in text or text.endswith(":"):
            raise _FMError(number, "fm_plain_colon")
        return text, ended

    def _quoted(self, text: str, number: int):
        """A quoted value that ends on this line; returns (value, text after the closing quote)."""
        if text[0] == "'":
            out = []
            k = 1
            while True:
                end = text.find("'", k)
                if end < 0:
                    raise _FMError(number, "fm_unclosed_quote")
                out.append(text[k:end])
                if text[end + 1:end + 2] == "'":
                    out.append("'")
                    k = end + 2
                    continue
                return "".join(out), text[end + 1:]
        out = []
        k = 1
        while k < len(text):
            ch = text[k]
            if ch == '"':
                return "".join(out), text[k + 1:]
            if ch == "\\":
                k, piece = self._escape(text, k, number)
                out.append(piece)
                continue
            out.append(ch)
            k += 1
        raise _FMError(number, "fm_unclosed_quote")

    @staticmethod
    def _escape(text: str, k: int, number: int):
        nxt = text[k + 1:k + 2]
        if nxt == "":
            raise _FMError(number, "fm_unclosed_quote")
        if nxt in _SIMPLE_ESCAPES:
            ch, end = _SIMPLE_ESCAPES[nxt], k + 2
        elif nxt in _HEX_ESCAPES:
            width = _HEX_ESCAPES[nxt]
            digits = text[k + 2:k + 2 + width]
            if len(digits) != width or not all(d in "0123456789abcdefABCDEF" for d in digits):
                raise _FMError(number, "fm_escape", esc=_disp("\\" + nxt + digits))
            cp = int(digits, 16)
            if 0xD800 <= cp <= 0xDFFF or cp > 0x10FFFF:
                raise _FMError(number, "fm_escape", esc=_disp("\\" + nxt + digits))
            ch, end = chr(cp), k + 2 + width
        else:
            raise _FMError(number, "fm_escape", esc=_disp("\\" + nxt))
        if ch not in "\t\n" and auditlib.invisible_class(ch):
            raise _FMError(number, "fm_escape_hidden", cp=f"{ord(ch):04X}")
        return end, ch

    def _flow_scalar(self, text: str, k: int, number: int, stops: str):
        """One item of a flow list or map, starting at text[k]; returns (value, index after it)."""
        c = text[k]
        if c in "[{":
            raise _FMError(number, "fm_nesting")
        if c in "'\"":
            value, after = self._quoted(text[k:], number)
            return value, len(text) - len(after)
        end = k
        while end < len(text) and text[end] not in stops + "[]{}":
            end += 1
        if end < len(text) and text[end] not in stops:
            raise _FMError(number, "fm_flow")
        item = text[k:end].rstrip(" ")
        if "\t" in item:
            raise _FMError(number, "fm_tab")
        if " #" in item or item.startswith("#"):
            raise _FMError(number, "fm_flow")
        first = item[:1]
        if first in ("&", "*"):
            raise _FMError(number, "fm_anchor")
        if first == "!":
            raise _FMError(number, "fm_tag")
        if first and first in "%@`":
            raise _FMError(number, "fm_plain_start", ch=first)
        if first and first in "-?:" and (len(item) == 1 or item[1] == " "):
            raise _FMError(number, "fm_plain_start", ch=first)
        if ": " in item or item.endswith(":"):
            raise _FMError(number, "fm_nesting")
        return ("" if item in _NULL_WORDS else item), end

    def _flow_list(self, text: str, number: int):
        items = []
        k = 1
        expect_item = True
        while True:
            while k < len(text) and text[k] == " ":
                k += 1
            if k >= len(text):
                raise _FMError(number, "fm_flow")
            c = text[k]
            if c == "]":
                return items, text[k + 1:]
            if not expect_item:
                if c != ",":
                    raise _FMError(number, "fm_flow")
                expect_item = True
                k += 1
                continue
            if c == ",":
                raise _FMError(number, "fm_flow_empty")
            value, k = self._flow_scalar(text, k, number, stops=",]")
            items.append(value)
            expect_item = False

    def _flow_map(self, text: str, number: int):
        result = {}
        k = 1
        expect_item = True
        while True:
            while k < len(text) and text[k] == " ":
                k += 1
            if k >= len(text):
                raise _FMError(number, "fm_flow")
            c = text[k]
            if c == "}":
                return result, text[k + 1:]
            if not expect_item:
                if c != ",":
                    raise _FMError(number, "fm_flow")
                expect_item = True
                k += 1
                continue
            if c == ",":
                raise _FMError(number, "fm_flow_empty")
            self._key_line_start(text[k:], number, top=False)
            m = _KEY_RE.match(text, k)
            if not m:
                raise _FMError(number, "fm_bad_key")
            key = m.group(0)
            k = m.end()
            if text[k:k + 2] != ": ":
                raise _FMError(number, "fm_colon_space")
            k += 2
            while k < len(text) and text[k] == " ":
                k += 1
            if k >= len(text):
                raise _FMError(number, "fm_flow")
            if text[k] in ",}":
                value = ""
            else:
                value, k = self._flow_scalar(text, k, number, stops=",}")
            if key in result:
                raise _FMError(number, "fm_duplicate", key=key)
            result[key] = value
            expect_item = False

    def _block_scalar(self, i: int, parent_indent: int, header: str, number: int):
        """'|' (literal) or '>' (folded) value; follows YAML 1.2 folding and chomping."""
        m = _BLOCK_HEADER_RE.fullmatch(header)
        if not m:
            raise _FMError(number, "fm_tab" if "\t" in header else "fm_block_header", h=_disp(header))
        style = m.group(1)
        explicit = m.group(2) or m.group(5)
        chomp = m.group(3) or m.group(4) or ""
        content_indent = parent_indent + int(explicit) if explicit else None
        collected = []
        leading_max = 0
        j = i + 1
        while j < len(self.lines):
            number_j, s = self.lines[j]
            if _blank(s):
                if content_indent is None:
                    leading_max = max(leading_max, len(s))
                collected.append(s)
                j += 1
                continue
            ind = _indent(s)
            if content_indent is None:
                if ind <= parent_indent:
                    break
                if leading_max > ind:
                    raise _FMError(number_j, "fm_block_indent")
                content_indent = ind
            if ind < content_indent:
                break
            collected.append(s)
            j += 1
        if content_indent is None:
            return ("\n" * len(collected) if chomp == "+" else ""), j
        texts = [None if (_blank(s) and len(s) <= content_indent) else s[content_indent:]
                 for s in collected]
        trailing = 0
        while texts and texts[-1] is None:
            texts.pop()
            trailing += 1
        if not texts:
            return ("\n" * trailing if chomp == "+" else ""), j
        if style == "|":
            body = "\n".join("" if t is None else t for t in texts)
        else:
            body = _fold_block(texts)
        if chomp == "-":
            return body, j
        if chomp == "+":
            return body + "\n" + "\n" * trailing, j
        return body + "\n", j


def _fold_block(texts) -> str:
    """Folding of a '>' value: a single line break between two unindented lines becomes a space."""
    out = []
    prev = None
    breaks = 0
    for t in texts:
        if t is None:
            breaks += 1
            continue
        if prev is None:
            out.append("\n" * breaks)
        elif prev[:1] not in (" ", "\t") and t[:1] not in (" ", "\t"):
            out.append(" " if breaks == 0 else "\n" * breaks)
        else:
            out.append("\n" * (breaks + 1))
        out.append(t)
        prev = t
        breaks = 0
    return "".join(out)


# =================================================================================================
# File classification
# =================================================================================================

_MARKDOWN = ("markdown", "markdown")
_EXTENSIONS = {}


def _ext(kind: str, language, *suffixes: str) -> None:
    for s in suffixes:
        _EXTENSIONS[s] = (kind, language)


_ext("markdown", "markdown", ".md", ".markdown", ".mdown", ".mkd", ".mkdn", ".mdx")
_ext("code", "python", ".py", ".pyw", ".pyi")
_ext("code", "jupyter", ".ipynb")
_ext("code", "shell", ".sh", ".bash", ".zsh", ".ksh", ".dash", ".ash", ".csh", ".tcsh", ".fish",
     ".command")
_ext("code", "javascript", ".js", ".mjs", ".cjs", ".jsx", ".jse", ".vue", ".svelte", ".astro")
_ext("code", "typescript", ".ts", ".mts", ".cts", ".tsx")
_ext("code", "powershell", ".ps1", ".psm1", ".psd1")
_ext("code", "ruby", ".rb", ".rake", ".gemspec", ".ru")
_ext("code", "go", ".go")
_ext("code", "java", ".java")
_ext("code", "kotlin", ".kt", ".kts")
_ext("code", "scala", ".scala", ".sc")
_ext("code", "groovy", ".groovy", ".gradle")
_ext("code", "php", ".php", ".phtml", ".php3", ".php4", ".php5", ".php7", ".php8")
_ext("code", "perl", ".pl", ".pm")
_ext("code", "batch", ".bat", ".cmd")
_ext("code", "vbscript", ".vbs", ".vbe", ".wsf")
_ext("code", "html", ".html", ".htm", ".xhtml", ".shtml", ".hta")
_ext("code", "svg", ".svg")
_ext("code", "applescript", ".applescript")
_ext("code", "lua", ".lua")
_ext("code", "r", ".r")
_ext("code", "julia", ".jl")
_ext("code", "elixir", ".ex", ".exs")
_ext("code", "erlang", ".erl")
_ext("code", "haskell", ".hs")
_ext("code", "swift", ".swift")
_ext("code", "objective-c", ".m")
_ext("code", "c", ".c", ".h")
_ext("code", "cpp", ".cc", ".cpp", ".cxx", ".hpp", ".hh", ".hxx")
_ext("code", "csharp", ".cs", ".csx")
_ext("code", "fsharp", ".fs", ".fsx")
_ext("code", "vbnet", ".vb")
_ext("code", "rust", ".rs")
_ext("code", "dart", ".dart")
_ext("code", "zig", ".zig")
_ext("code", "nim", ".nim")
_ext("code", "crystal", ".cr")
_ext("code", "clojure", ".clj", ".cljs", ".cljc")
_ext("code", "lisp", ".lisp", ".el", ".scm")
_ext("code", "tcl", ".tcl")
_ext("code", "awk", ".awk")
_ext("code", "sed", ".sed")
_ext("code", "vim", ".vim")
_ext("code", "sql", ".sql")
_ext("code", "hcl", ".tf", ".hcl")
_ext("code", "nix", ".nix")
_ext("code", "starlark", ".bzl", ".star")
_ext("code", "cmake", ".cmake")
_ext("code", "makefile", ".mk")
_ext("code", "dockerfile", ".dockerfile")
_ext("code", "registry", ".reg")
_ext("data", "json", ".json", ".jsonc", ".json5", ".jsonl", ".ndjson", ".geojson")
_ext("data", "yaml", ".yaml", ".yml")
_ext("data", "toml", ".toml")
_ext("data", "ini", ".ini", ".cfg", ".conf", ".properties", ".env", ".desktop", ".service",
     ".timer", ".socket")
_ext("data", "csv", ".csv", ".tsv")
_ext("data", "xml", ".xml", ".xsd", ".xsl", ".xslt", ".plist", ".xaml", ".resx", ".csproj",
     ".fsproj", ".vbproj", ".props", ".targets", ".nuspec")
_ext("data", "css", ".css", ".scss", ".sass", ".less")
_ext("data", "graphql", ".graphql", ".gql")
_ext("data", "protobuf", ".proto")
_ext("data", None, ".lock", ".sum")
_ext("text", None, ".txt", ".text", ".rst", ".adoc", ".asciidoc", ".org", ".tex", ".log")

_NAMES = {
    "makefile": ("code", "makefile"), "gnumakefile": ("code", "makefile"),
    "dockerfile": ("code", "dockerfile"), "containerfile": ("code", "dockerfile"),
    "justfile": ("code", "just"), "jenkinsfile": ("code", "groovy"),
    "cmakelists.txt": ("code", "cmake"), "meson.build": ("code", "meson"),
    ".bashrc": ("code", "shell"), ".bash_profile": ("code", "shell"), ".bash_login": ("code", "shell"),
    ".bash_logout": ("code", "shell"), ".profile": ("code", "shell"), ".zshrc": ("code", "shell"),
    ".zprofile": ("code", "shell"), ".zshenv": ("code", "shell"), ".zlogin": ("code", "shell"),
    ".kshrc": ("code", "shell"), ".envrc": ("code", "shell"),
    "pipfile": ("data", "toml"), "pipfile.lock": ("data", "json"), "go.mod": ("data", None),
    "go.sum": ("data", None), "yarn.lock": ("data", None), "gemfile.lock": ("data", None),
    ".npmrc": ("data", "ini"), ".pypirc": ("data", "ini"), ".gitconfig": ("data", "ini"),
    ".editorconfig": ("data", "ini"), ".gitignore": ("data", None), ".gitattributes": ("data", None),
    ".gitmodules": ("data", "ini"), ".dockerignore": ("data", None), ".npmignore": ("data", None),
}
for _ruby_name in ("rakefile", "gemfile", "vagrantfile", "brewfile", "podfile", "fastfile", "guardfile",
                   "capfile"):
    _NAMES[_ruby_name] = ("code", "ruby")
_TEXT_NAMES = {"license", "licence", "copying", "notice", "authors", "readme", "changelog", "changes",
               "contributing", "history", "version", "security", "code_of_conduct", "maintainers",
               "codeowners"}
for _text_name in _TEXT_NAMES:
    _NAMES[_text_name] = ("text", None)

_INTERPRETERS = {
    "python": "python", "pypy": "python", "sh": "shell", "bash": "shell", "zsh": "shell",
    "ksh": "shell", "mksh": "shell", "dash": "shell", "ash": "shell", "fish": "shell", "csh": "shell",
    "tcsh": "shell", "node": "javascript", "nodejs": "javascript", "bun": "javascript",
    "deno": "typescript", "ts-node": "typescript", "tsx": "typescript", "ruby": "ruby", "perl": "perl",
    "php": "php", "pwsh": "powershell", "powershell": "powershell", "lua": "lua", "luajit": "lua",
    "rscript": "r", "osascript": "applescript", "awk": "awk", "gawk": "awk", "make": "makefile",
    "tclsh": "tcl", "wish": "tcl", "groovy": "groovy", "julia": "julia", "elixir": "elixir",
    "escript": "erlang", "scala": "scala", "kotlin": "kotlin", "swift": "swift",
}

# Archive formats by their first bytes. The first group has bytes no text file starts with; the
# second group is only trusted for content that is not text.
_STRONG_MAGIC = (
    (b"PK\x03\x04", "zip"), (b"PK\x05\x06", "zip"), (b"PK\x07\x08", "zip"), (b"\x1f\x8b", "gzip"),
    (b"\xfd7zXZ\x00", "xz"), (b"7z\xbc\xaf\x27\x1c", "7z"), (b"Rar!\x1a\x07", "rar"),
    (b"\x28\xb5\x2f\xfd", "zstd"), (b"\x04\x22\x4d\x18", "lz4"), (b"\x1f\x9d", "compress"),
    (b"\xed\xab\xee\xdb", "rpm"),
)
_WEAK_MAGIC = (
    (b"!<arch>\n", "ar"), (b"MSCF", "cab"), (b"xar!", "xar"), (b"LZIP", "lzip"), (b"hsqs", "squashfs"),
    (b"070707", "cpio"), (b"070701", "cpio"), (b"070702", "cpio"), (b"\xc7\x71", "cpio"),
    (b"\x71\xc7", "cpio"),
)


def archive_format(data: bytes, text_like: bool = False) -> Optional[str]:
    """Archive or compressed format named by the first bytes, or None."""
    for magic, name in _STRONG_MAGIC:
        if data.startswith(magic):
            return name
    if text_like:
        return None
    if data[:3] == b"BZh" and data[3:4].isdigit() and data[3:4] != b"0":
        return "bzip2"
    if data[257:262] == b"ustar":
        return "tar"
    for magic, name in _WEAK_MAGIC:
        if data.startswith(magic):
            return name
    if len(data) > 0x8006 and data[0x8001:0x8006] == b"CD001":
        return "iso"
    return None


def decode_text(data: bytes):
    """(text, encoding) or (None, None) when the bytes are not text.

    Byte order marks select utf-32-le/be, utf-8-sig and utf-16-le/be (UTF-32 is tried before UTF-16).
    For the -le/-be encodings the decoded text keeps the leading U+FEFF. Without a BOM the bytes must
    be strict UTF-8 with no NUL byte; anything else is binary.
    """
    if not data:
        return "", "utf-8"
    candidates = []
    if data.startswith(b"\x00\x00\xfe\xff"):
        candidates.append("utf-32-be")
    if data.startswith(b"\xff\xfe\x00\x00"):
        candidates.append("utf-32-le")
    if data.startswith(b"\xef\xbb\xbf"):
        candidates.append("utf-8-sig")
    elif data.startswith(b"\xff\xfe"):
        candidates.append("utf-16-le")
    elif data.startswith(b"\xfe\xff"):
        candidates.append("utf-16-be")
    for encoding in candidates:
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            continue
        if encoding == "utf-8-sig" and b"\x00" in data:
            return None, None
        if "\x00" in text:
            return None, None
        return text, encoding
    if candidates and candidates != ["utf-8-sig"]:
        return None, None
    if b"\x00" in data:
        return None, None
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return None, None


def _count_lines(text: str) -> int:
    """Lines separated by LF (CRLF counts once); a last line without LF counts."""
    if not text:
        return 0
    n = text.count("\n")
    return n if text.endswith("\n") else n + 1


def _kind_by_name(path: str):
    name = _basename(path).lower()
    if name in _NAMES:
        return _NAMES[name]
    if name == ".env" or name.startswith(".env."):
        return ("data", "ini")
    if name.endswith(".gradle.kts"):
        return ("code", "kotlin")
    dot = name.rfind(".")
    if dot > 0 and name[dot:] in _EXTENSIONS:
        return _EXTENSIONS[name[dot:]]
    if dot == 0 and name in _EXTENSIONS:
        return _EXTENSIONS[name]
    return ("text", None)


def _shebang_language(first_line: str):
    parts = first_line[2:].strip().split()
    if not parts:
        return None
    prog = parts[0].rsplit("/", 1)[-1]
    args = parts[1:]
    if prog == "env":
        while args and (args[0].startswith("-") or "=" in args[0]):
            args = args[1:]
        if not args:
            return None
        prog = args[0].rsplit("/", 1)[-1]
        args = args[1:]
    base = re.sub(r"[0-9.]+$", "", prog.lower())
    if base == "uv" and args[:1] == ["run"]:
        return "python"
    return _INTERPRETERS.get(base)


def classify_content(path: str, data: bytes, executable: bool = False):
    """(kind, language, is_text, encoding, lines, text) for one file of a skill.

    kind: 'archive' by magic bytes (language is the format), 'binary' when the bytes have a NUL or
    cannot be decoded, otherwise 'markdown', 'code', 'data' or 'text' by extension or file name. A
    text file that starts with '#!' and has no code extension is 'code' in the interpreter's
    language; an executable text file without an extension or a known name is 'code' (shell).
    """
    fmt = archive_format(data, text_like=True)
    if fmt:
        return "archive", fmt, False, None, None, None
    text, encoding = decode_text(data)
    if text is None:
        fmt = archive_format(data)
        if fmt:
            return "archive", fmt, False, None, None, None
        return "binary", None, False, None, None, None
    kind, language = _kind_by_name(path)
    body = text[1:] if text.startswith("\ufeff") else text
    if body.startswith("#!") and (kind in ("text", "data") or (kind == "code" and language is None)):
        kind, language = "code", _shebang_language(body.split("\n", 1)[0]) or language
    name = _basename(path).lower()
    if kind == "text" and executable and "." not in name and name not in _TEXT_NAMES:
        kind, language = "code", "shell"
    return kind, language, True, encoding, _count_lines(text), text


# =================================================================================================
# Facts (inputs for applies_when conditions)
# =================================================================================================

_MANIFEST_NAMES = {
    "requirements.txt", "constraints.txt", "pyproject.toml", "pipfile", "pipfile.lock", "setup.py",
    "setup.cfg", "poetry.lock", "pdm.lock", "uv.lock", "environment.yml", "environment.yaml",
    "package.json", "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml",
    "pnpm-workspace.yaml", "bun.lockb", "bun.lock", "deno.json", "deno.jsonc", "deno.lock", "gemfile",
    "gemfile.lock", "go.mod", "go.sum", "cargo.toml", "cargo.lock", "composer.json", "composer.lock",
    "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts",
    "gradle.lockfile", "packages.config", "packages.lock.json", "directory.packages.props",
    "paket.dependencies", "paket.lock", "package.swift", "package.resolved", "podfile",
    "podfile.lock", "cartfile", "mix.exs", "mix.lock", "rebar.config", "pubspec.yaml",
    "pubspec.lock", "cpanfile", "renv.lock", "conanfile.txt", "conanfile.py", "vcpkg.json",
    "stack.yaml", "cabal.project",
}
_MANIFEST_SUFFIXES = (".csproj", ".fsproj", ".vbproj", ".gemspec", ".gradle", ".nuspec", ".cabal",
                      ".opam")
_REQUIREMENTS_RE = re.compile(r"(?:.*[-_.])?requirements(?:[-_.].*)?\.(?:txt|in)")
# Package managers as 'managers=verbs'. The pairs are kept apart so that the regular expressions
# built from them are the only place where a manager and a verb meet.
_PACKAGE_MANAGERS = (
    "pip|pip3=install|download|wheel", "pipx=install|run|inject", "uv=add|sync|run|tool|pip",
    "poetry|pdm=add|install", "conda|mamba|micromamba=install|create", "npm=install|i|ci|add|exec|x",
    "pnpm=add|install|i|dlx|exec", "yarn=add|install|dlx", "bun=add|install|i|x",
    "deno=install|add|run", "gem=install", "bundle|bundler=install|add|exec", "go=install|get|run",
    "cargo=install|add", "composer=require|install", "mvn=install|dependency:get", "dotnet=add|tool",
    "nuget=install", "brew=install", "apt|apt-get=install", "yum|dnf|zypper=install", "apk=add",
    "choco|winget|scoop=install", "cpan|cpanm=install", "luarocks|opam|cabal|stack=install",
    "mix=deps.get",
)
_PACKAGE_RUNNERS = ("npx", "pnpx", "bunx", "uvx")


def _install_regexes():
    spaced, listed = [], []
    for row in _PACKAGE_MANAGERS:
        managers, verbs = row.split("=")
        m = "|".join(re.escape(x) for x in managers.split("|"))
        v = "|".join(re.escape(x) for x in verbs.split("|"))
        spaced.append(rf"(?<![\w.-])(?:{m})(?:\s+-{{1,2}}[\w-]+(?:=\S+)?)*\s+(?:{v})(?![\w-])")
        listed.append(rf"[\"'](?:{m})[\"']\s*,\s*(?:[\"']-{{1,2}}[\w-]+[\"']\s*,\s*)*[\"'](?:{v})[\"']")
    runners = "|".join(_PACKAGE_RUNNERS)
    spaced.append(rf"(?<![\w.-])(?:{runners})\s+[\w@./:-]")
    spaced.append(r"\binstall\.packages\s*\(|\bPkg\.add\s*\(|\bInstall-(?:Module|Package|Script)\b")
    return re.compile("|".join(spaced)), re.compile("|".join(listed))


_INSTALL_RE, _INSTALL_LIST_RE = _install_regexes()
_INLINE_SCRIPT_DEPS_RE = re.compile(r"(?m)^# /// script\s*$")
_URL_RE = re.compile(r"\b(?:https?|ftps?|sftp|wss?|ssh|git|rsync|smb|telnet|ldaps?)://[^\s'\"<>()]+", re.I)
_NET_TOOLS = ("curl", "wget", "ncat", "netcat", "socat", "telnet", "ssh", "scp", "sftp", "rsync", "tftp",
              "nslookup", "nc")
_NET_RE = re.compile(
    r"(?<![\w.-])(?:" + "|".join(_NET_TOOLS) + r")\s+[-\w\"'$./:@~]"
    r"|(?i:\b(?:Invoke-WebRequest|Invoke-RestMethod|Start-BitsTransfer|bitsadmin)\b)"
    r"|\b(?:requests|httpx|aiohttp|urllib3)\.(?:get|post|put|patch|delete|head|request|Session|Client"
    r"|AsyncClient|ClientSession|PoolManager)\b"
    r"|\burllib\.request\b|\burlopen\s*\(|\bhttp\.client\b|\bsocket\.(?:socket|create_connection"
    r"|getaddrinfo|gethostbyname)\b|\bfetch\s*\(|\baxios\b|\bXMLHttpRequest\b|\bWebSocket\s*\("
    r"|\bNet::HTTP\b|\bopen-uri\b|\bHttpClient\b|\bWebClient\b|\bhttp\.(?:Get|Post|NewRequest)\b"
    r"|\b(?:smtp|ftp|telnet)lib\b|\bparamiko\b|\bgit\s+(?:clone|fetch|pull|push|ls-remote)\b"
)
_ALLOWED_TOOLS_RAW_RE = re.compile(r"(?m)^allowed-tools\s*:")


def is_dependency_manifest(path: str) -> bool:
    name = _basename(path).lower()
    return (name in _MANIFEST_NAMES or name.endswith(_MANIFEST_SUFFIXES)
            or bool(_REQUIREMENTS_RE.fullmatch(name)))


def _revealed(text: str) -> str:
    """NFKC view without invisible characters, so a split word cannot hide a command."""
    if text.isascii():
        return text
    return "".join(ch for ch in unicodedata.normalize("NFKC", text) if not auditlib.invisible_class(ch))


class _Facts:
    """Heuristics for applies_when, deliberately broad (a false positive only makes more checks run).

    - has_code: some file has kind 'code'.
    - has_dependencies: a dependency manifest by name (requirements files, pyproject.toml, Pipfile,
      setup.py/cfg, conda environments, package.json and its lockfiles, Gemfile, gemspecs, go.mod,
      Cargo.toml, composer.json, pom.xml, Gradle and .NET project files, Swift, Dart, Elixir, R, Perl
      and Haskell manifests); or, in any text file, a package-manager install or run command, either
      typed ('<manager> <verb>') or as list arguments of a process call, a package runner, an R,
      Julia or PowerShell install call, or a Python inline script metadata block.
    - has_network_refs: a URL with a network scheme, a network tool followed by an argument, or a
      network API of a common language or library, in any text file.
    Both text checks also run on an NFKC view without invisible characters.
    """

    def __init__(self):
        self.has_code = False
        self.has_dependencies = False
        self.has_network_refs = False

    def add(self, path: str, kind: str, language, text) -> None:
        if kind == "code":
            self.has_code = True
        if is_dependency_manifest(path):
            self.has_dependencies = True
        if text is None:
            return
        for view in {text, _revealed(text)}:
            if not self.has_dependencies and (
                    _INSTALL_RE.search(view) or _INSTALL_LIST_RE.search(view)
                    or (language == "python" and _INLINE_SCRIPT_DEPS_RE.search(view))):
                self.has_dependencies = True
            if not self.has_network_refs and (_URL_RE.search(view) or _NET_RE.search(view)):
                self.has_network_refs = True


# =================================================================================================
# Intake: names, limits, snapshot writing
# =================================================================================================

_FS_MESSAGES = {
    "unsafe_path": ("'{p}' has an unsafe name ({why}) and was skipped.",
                    "'{p}' tem um nome inseguro ({why}) e foi ignorado."),
    "duplicate_name": ("'{p}' collides with '{q}' when letter case and Unicode normalisation are "
                       "ignored, so only '{q}' was kept.",
                       "'{p}' colide com '{q}' quando se ignoram maiúsculas, minúsculas e a "
                       "normalização Unicode, então só '{q}' foi mantido."),
    "duplicate_same": ("'{p}' appears more than once; only the first copy was kept.",
                       "'{p}' aparece mais de uma vez; só a primeira cópia foi mantida."),
    "path_too_long": ("'{p}' has a path of {n} characters; the limit is {limit}.",
                      "'{p}' tem um caminho de {n} caracteres; o limite é {limit}."),
    "file_too_large": ("'{p}' is larger than the limit of {limit} bytes and was not copied.",
                       "'{p}' é maior que o limite de {limit} bytes e não foi copiado."),
    "too_many_files": ("The input has more than {limit} files, or more than {limit} folders; intake "
                       "stopped.",
                       "A entrada tem mais de {limit} arquivos, ou mais de {limit} pastas; a leitura "
                       "foi interrompida."),
    "total_size_exceeded": ("The input holds more than {limit} bytes; intake stopped.",
                            "A entrada tem mais de {limit} bytes; a leitura foi interrompida."),
    "special_file": ("'{p}' is a {what}; special files are not allowed, and it was not copied.",
                     "'{p}' é {what}; arquivos especiais não são permitidos, e ele não foi copiado."),
    "link_member": ("Archive member '{p}' is a {what} to '{t}'; links are recorded but never created.",
                    "O item '{p}' do arquivo compactado é {what} para '{t}'; links são registrados, "
                    "mas nunca criados."),
    "unsupported_member": ("Archive member '{p}' has a type that cannot be inspected ({what}).",
                           "O item '{p}' do arquivo compactado tem um tipo que não pode ser "
                           "inspecionado ({what})."),
    "encrypted_member": ("Archive member '{p}' is encrypted, so it cannot be inspected.",
                         "O item '{p}' do arquivo compactado é criptografado, então não pode ser "
                         "inspecionado."),
    "unsupported_compression": ("Archive member '{p}' uses a compression method that cannot be read.",
                                "O item '{p}' do arquivo compactado usa um método de compressão que "
                                "não pode ser lido."),
    "conflicting_member_name": ("Archive member '{p}' carries a different name in its {where} ('{q}'), "
                                "so extraction tools may disagree on where it goes.",
                                "O item '{p}' do arquivo compactado traz um nome diferente no {where} "
                                "('{q}'), então ferramentas de extração podem discordar sobre onde "
                                "ele fica."),
    "overlapping_members": ("Archive members '{p}' and '{q}' point to the same data, a technique used "
                            "by archive bombs.",
                            "Os itens '{p}' e '{q}' do arquivo compactado apontam para os mesmos "
                            "dados, uma técnica usada em bombas de compactação."),
    "too_many_members": ("The archive has more than {limit} members; extraction stopped.",
                         "O arquivo compactado tem mais de {limit} itens; a extração foi interrompida."),
    "compression_ratio": ("'{p}' expands to more than {limit} times its compressed size; extraction "
                          "stopped.",
                          "'{p}' se expande para mais de {limit} vezes o tamanho compactado; a "
                          "extração foi interrompida."),
    "archive_ratio": ("The archive expands to more than {limit} times its own size; extraction "
                      "stopped.",
                      "O arquivo compactado se expande para mais de {limit} vezes o próprio tamanho; "
                      "a extração foi interrompida."),
    "archive_too_large": ("The archive file is larger than {limit} bytes, so it was not extracted.",
                          "O arquivo compactado é maior que {limit} bytes, então não foi extraído."),
    "archive_unreadable": ("The archive could not be read completely ({why}); extraction stopped.",
                           "O arquivo compactado não pôde ser lido por completo ({why}); a extração "
                           "foi interrompida."),
    "member_unreadable": ("Archive member '{p}' could not be read ({why}).",
                          "O item '{p}' do arquivo compactado não pôde ser lido ({why})."),
    "archive_type_mismatch": ("The file name says {expected}, but the content is {actual}.",
                              "O nome do arquivo indica {expected}, mas o conteúdo é {actual}."),
    "unsupported_archive": ("'{p}' is a {what} archive, which cannot be inspected safely; only zip, "
                            ".skill and tar (plain, gzip, bzip2 or xz) are supported.",
                            "'{p}' é um arquivo compactado {what}, que não pode ser inspecionado com "
                            "segurança; só são suportados zip, .skill e tar (sem compressão, gzip, "
                            "bzip2 ou xz)."),
    "archive_depth": ("'{p}' is an archive at nesting level {n}; the limit is {limit}.",
                      "'{p}' é um arquivo compactado no nível de aninhamento {n}; o limite é {limit}."),
    "read_error": ("'{p}' could not be read ({why}) and was not copied.",
                   "'{p}' não pôde ser lido ({why}) e não foi copiado."),
    "write_error": ("'{p}' could not be written to the snapshot ({why}).",
                    "'{p}' não pôde ser gravado na cópia de análise ({why})."),
    "vcs_folder_excluded": ("The '.git' folder at the root of the input holds version-control data; "
                            "it was not copied or audited. To audit a repository, pass its Git URL.",
                            "A pasta '.git' na raiz da entrada guarda dados de controle de versão; "
                            "ela não foi copiada nem auditada. Para auditar um repositório, informe "
                            "a URL Git dele."),
    "more_occurrences": ("{n} more occurrences of this problem were not listed.",
                         "Mais {n} ocorrências deste problema não foram listadas."),
}

_WHY = {
    "nul": ("a NUL byte", "um byte NUL"),
    "utf8": ("bytes that are not valid UTF-8", "bytes que não são UTF-8 válido"),
    "backslash": ("a backslash", "uma barra invertida"),
    "absolute": ("an absolute path", "um caminho absoluto"),
    "drive": ("a drive letter", "uma letra de unidade"),
    "empty": ("an empty path segment", "um segmento de caminho vazio"),
    "dot": ("a '.' segment", "um segmento '.'"),
    "parent": ("a '..' segment that points to a parent folder",
               "um segmento '..' que aponta para uma pasta acima"),
    "root": ("a name that points to the root folder itself", "um nome que aponta para a própria pasta raiz"),
}
_SPECIAL_WHAT = {
    "fifo": ("FIFO (named pipe)", "um FIFO (pipe nomeado)"),
    "socket": ("socket", "um socket"),
    "char_device": ("character device", "um dispositivo de caractere"),
    "block_device": ("block device", "um dispositivo de bloco"),
    "unknown": ("special file of an unknown type", "um arquivo especial de tipo desconhecido"),
}
_LINK_WHAT = {False: ("symbolic link", "um link simbólico"), True: ("hard link", "um link físico")}
_FORMAT_WORDS = {
    "zip": ("a zip archive", "um arquivo zip"), "tar": ("a tar archive", "um arquivo tar"),
    "gzip": ("a gzip-compressed tar archive", "um arquivo tar com gzip"),
    "bzip2": ("a bzip2-compressed tar archive", "um arquivo tar com bzip2"),
    "xz": ("an xz-compressed tar archive", "um arquivo tar com xz"),
    None: ("not a supported archive", "algo que não é um arquivo compactado suportado"),
}


def _hidden_why(ch: str):
    cp = f"{ord(ch):04X}"
    return (f"the control or invisible character U+{cp}", f"o caractere de controle ou invisível U+{cp}")


@dataclass
class Entry:
    """One recorded item of an input, relative to the snapshot root."""
    path: str
    kind: str = "file"              # file | symlink | gitlink
    executable: bool = False
    target: Optional[str] = None    # link target, or the commit of a gitlink
    link_type: Optional[str] = None
    read_path: Optional[str] = None


@dataclass
class Issue:
    """One FS-05 problem found at intake."""
    code: str
    en: str
    pt: str
    path: Optional[str] = None      # safe NFC path relative to the input root, when known
    member: Optional[str] = None    # the name as found, made visible, for evidence
    status: str = "FAIL"
    data: dict = field(default_factory=dict)
    count: int = 1


def _make_issue(code: str, *, path=None, member=None, status="FAIL", data=None, template=None,
                **fmt) -> Issue:
    en_t, pt_t = _FS_MESSAGES[template or code]
    en = en_t.format(**{k: (v[0] if isinstance(v, tuple) else v) for k, v in fmt.items()})
    pt = pt_t.format(**{k: (v[1] if isinstance(v, tuple) else v) for k, v in fmt.items()})
    return Issue(code, _cut(en, 600), _cut(pt, 660), path, member, status, dict(data or {}))


def check_path(raw: str):
    """(problem, normalised path). The problem is a (en, pt) pair, or None for a safe name.

    Unsafe: NUL bytes, undecodable bytes, backslashes, absolute paths, drive letters, control or
    invisible characters, empty, '.' or '..' segments. Leading './' segments and a trailing '/' are
    dropped; each segment is NFC-normalised. The root itself gives ''.
    """
    if "\x00" in raw:
        return _WHY["nul"], None
    if any(0xD800 <= ord(c) <= 0xDFFF for c in raw):
        return _WHY["utf8"], None
    if "\\" in raw:
        return _WHY["backslash"], None
    if raw.startswith("/"):
        return _WHY["absolute"], None
    if re.match(r"[A-Za-z]:", raw):
        return _WHY["drive"], None
    for ch in raw:
        if ch in "\t\n\r\u2028\u2029" or auditlib.invisible_class(ch):
            return _hidden_why(ch), None
    s = raw
    while s.startswith("./"):
        s = s[2:]
    if s in ("", "."):
        return None, ""
    if s.endswith("/"):
        s = s[:-1]
    parts = s.split("/")
    for part in parts:
        if part == "":
            return _WHY["empty"], None
        if part == "..":
            return _WHY["parent"], None
        if part == ".":
            return _WHY["dot"], None
    return None, "/".join(_nfc(p) for p in parts)


def _open_regular(path, ):
    """Open a regular file for reading without following a final symbolic link."""
    fd = os.open(path, os.O_RDONLY | _O_NOFOLLOW | _O_NONBLOCK | _O_BINARY)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("not a regular file")
        return os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise


def _read_limited(path, limit: int) -> bytes:
    with _open_regular(path) as fh:
        data = fh.read(limit + 1)
    if len(data) > limit:
        raise OSError(f"larger than {limit} bytes")
    return data


class _StreamLimit(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class Intaker:
    """Collects the entries of one input, enforces policy.limits and writes the snapshot.

    copy=False only records (used to inventory a folder in place). Names are validated with
    check_path, NFC-normalised (changes recorded in `renamed`) and checked for collisions that
    ignore case and Unicode normalisation. Counts and sizes are checked against max_files (files and
    folders counted separately), max_file_bytes, max_total_bytes and max_path_length; for archives
    also the compression ratio, per member (zip) and for the whole archive, but only once
    RATIO_GRACE_BYTES of output exist, so small, highly repetitive files are not flagged. Bytes are
    counted as they are produced, not from headers. A limit that makes the snapshot incomplete
    stops intake.
    """

    def __init__(self, root: Path, limits: dict, *, copy: bool = True, archive: bool = False,
                 archive_size: Optional[int] = None):
        self.root = Path(root)
        self.limits = limits
        self.copy = copy
        self.archive = archive
        self.archive_size = archive_size
        self.entries = []
        self.issues = []
        self.renamed = []
        self.excluded = []
        self.stopped = False
        self.files = 0
        self.dirs = 0
        self.bytes = 0
        self._keys = {}
        self._per_code = {}
        self._suppressed = {}

    # -- issues ------------------------------------------------------------------------------------

    def add_issue(self, issue: Issue) -> None:
        n = self._per_code.get(issue.code, 0)
        if n >= MAX_ISSUES_PER_CODE:
            self._suppressed[issue.code] = self._suppressed.get(issue.code, 0) + 1
            return
        self._per_code[issue.code] = n + 1
        self.issues.append(issue)

    def stop(self, code: str, **kw) -> None:
        if not self.stopped:
            self.add_issue(_make_issue(code, **kw))
            self.stopped = True

    def finish(self) -> list:
        for code, n in sorted(self._suppressed.items()):
            issue = _make_issue(code, template="more_occurrences", n=n, data={"suppressed": n})
            issue.count = n
            self.issues.append(issue)
        self._suppressed = {}
        return self.issues

    def _problem(self, code: str, raw: str, rel: Optional[str] = None, **fmt) -> None:
        why, norm = check_path(raw) if rel is None else (None, rel)
        shown = rel if rel is not None else (norm if why is None and norm else raw)
        self.add_issue(_make_issue(code, path=norm if why is None and norm else None,
                                   member=_disp(raw), p=_disp(shown), **fmt))

    # -- names and counts --------------------------------------------------------------------------

    def _count(self, is_dir: bool = False) -> bool:
        limit = self.limits["max_files"]
        if is_dir:
            self.dirs += 1
            over = self.dirs > limit
        else:
            self.files += 1
            over = self.files > limit
        if over:
            self.stop("too_many_files", limit=limit, data={"limit": limit})
        return not over

    def _name(self, raw: str, is_dir: bool) -> Optional[str]:
        why, norm = check_path(raw)
        if why is not None:
            self.add_issue(_make_issue("unsafe_path", member=_disp(raw), p=_disp(raw), why=why))
            return None
        if norm == "":
            return ""
        limit = self.limits["max_path_length"]
        if len(norm) > limit:
            self.add_issue(_make_issue("path_too_long", member=_disp(raw), p=_disp(norm), n=len(norm),
                                       limit=limit, data={"length": len(norm), "limit": limit}))
            return None
        parts = norm.split("/")
        for i in range(1, len(parts)):
            ancestor = "/".join(parts[:i])
            prev = self._keys.get(_fold(ancestor))
            if prev is None:
                self._keys[_fold(ancestor)] = (ancestor, True)
            elif not prev[1] or prev[0] != ancestor:
                self._collision(raw, norm, prev[0])
                return None
        key = _fold(norm)
        prev = self._keys.get(key)
        if prev is not None:
            if is_dir and prev[1] and prev[0] == norm:
                return norm
            self._collision(raw, norm, prev[0])
            return None
        self._keys[key] = (norm, is_dir)
        stripped = raw
        while stripped.startswith("./"):
            stripped = stripped[2:]
        stripped = stripped.rstrip("/")
        if stripped != norm:
            self.renamed.append({"original": _json_safe(stripped), "normalized": norm})
        return norm

    def _collision(self, raw: str, norm: str, other: str) -> None:
        template = "duplicate_same" if norm == other else "duplicate_name"
        self.add_issue(_make_issue("duplicate_name", template=template, path=None, member=_disp(raw),
                                   p=_disp(norm), q=_disp(other), data={"other": _cut(other, 300)}))

    def _entry_name(self, raw: str) -> Optional[str]:
        """Checked name of a file or link; a name that means the root folder itself is unsafe."""
        rel = self._name(raw, is_dir=False)
        if rel == "":
            self.add_issue(_make_issue("unsafe_path", member=_disp(raw), p=_disp(raw), why=_WHY["root"]))
            return None
        return rel

    def reject_name(self, raw: str) -> None:
        """Count an entry and record why its name is unsafe, without reading anything."""
        if self.stopped or not self._count():
            return
        self._entry_name(raw)

    def _dest(self, rel: str) -> Path:
        return self.root.joinpath(*rel.split("/"))

    # -- entry kinds -------------------------------------------------------------------------------

    def directory(self, raw: str, precheck=None) -> Optional[str]:
        if self.stopped or not self._count(is_dir=True):
            return None
        rel = self._name(raw, is_dir=True)
        if rel is None:
            return None
        if precheck is not None:
            why = precheck()
            if why:
                self.add_issue(_make_issue("unsafe_path", member=_disp(raw), p=_disp(raw), why=why))
                return None
        if rel and self.copy:
            try:
                self._dest(rel).mkdir(parents=True, exist_ok=True)
            except OSError as e:
                self.add_issue(_make_issue("write_error", path=rel, member=_disp(raw), p=_disp(rel),
                                           why=_err(e)))
                return None
        return rel

    def excluded_folder(self, name: str) -> None:
        self.excluded.append(name)
        self.add_issue(_make_issue("vcs_folder_excluded", status="ATTENTION", member=name,
                                   data={"path": name}))

    def special(self, raw: str, what: str) -> None:
        if self.stopped or not self._count():
            return
        self._problem("special_file", raw, what=_SPECIAL_WHAT[what], data={"type": what})

    def reject(self, raw: str, code: str, **fmt) -> None:
        if self.stopped or not self._count():
            return
        self._problem(code, raw, **fmt)

    def link(self, raw: str, target: str, hard: bool = False) -> None:
        if self.stopped or not self._count():
            return
        rel = self._entry_name(raw)
        if not rel:
            return
        target = _json_safe(target)
        link_type = "hard" if hard else "symbolic"
        self.entries.append(Entry(rel, "symlink", target=target, link_type=link_type, read_path=rel))
        if self.archive:
            self.add_issue(_make_issue("link_member", path=rel, member=_disp(raw), p=_disp(rel),
                                       t=_disp(target), what=_LINK_WHAT[hard],
                                       data={"link_type": link_type, "target": _cut(target, 300)}))

    def gitlink(self, raw: str, commit: str) -> None:
        if self.stopped or not self._count():
            return
        rel = self._entry_name(raw)
        if rel:
            self.entries.append(Entry(rel, "gitlink", target=commit, read_path=rel))

    def file(self, raw: str, opener, size: Optional[int], executable: bool,
             compress_size: Optional[int] = None, precheck=None, read_path: Optional[str] = None) -> None:
        """Record (and, with copy=True, copy) one regular file. `opener` returns a binary stream."""
        if self.stopped or not self._count():
            return
        rel = self._entry_name(raw)
        if not rel:
            return
        if precheck is not None:
            why = precheck()
            if why:
                self.add_issue(_make_issue("unsafe_path", member=_disp(raw), p=_disp(raw), why=why))
                return
        max_file = self.limits["max_file_bytes"]
        if size is not None and size > max_file:
            self.add_issue(_make_issue("file_too_large", path=rel, member=_disp(raw), p=_disp(rel),
                                       limit=max_file, data={"size": size, "limit": max_file}))
            return
        if not self.copy:
            self.bytes += size or 0
            if self.bytes > self.limits["max_total_bytes"]:
                self.stop("total_size_exceeded", limit=self.limits["max_total_bytes"],
                          data={"limit": self.limits["max_total_bytes"]})
                return
            self.entries.append(Entry(rel, "file", executable, read_path=read_path or rel))
            return
        if self._copy(raw, rel, opener, compress_size):
            self.entries.append(Entry(rel, "file", executable, read_path=rel))

    def _open_source(self, raw: str, rel: str, opener):
        try:
            src = opener()
            if src is None:
                raise OSError("no data stream")
            return src
        except NotImplementedError:
            self.add_issue(_make_issue("unsupported_compression", path=rel, member=_disp(raw),
                                       p=_disp(rel)))
        except zipfile.BadZipFile as e:
            if "differ" in str(e):
                self.add_issue(_make_issue("conflicting_member_name", path=rel, member=_disp(raw),
                                           p=_disp(rel), q="?", where=("local header", "cabeçalho local")))
            else:
                self.add_issue(_make_issue("member_unreadable", path=rel, member=_disp(raw), p=_disp(rel),
                                           why=_err(e)))
        except (OSError, RuntimeError, EOFError, ValueError, zlib.error, lzma.LZMAError,
                tarfile.TarError) as e:
            code = "member_unreadable" if self.archive else "read_error"
            self.add_issue(_make_issue(code, path=rel, member=_disp(raw), p=_disp(rel), why=_err(e)))
        return None

    def _copy(self, raw: str, rel: str, opener, compress_size: Optional[int]) -> bool:
        limits = self.limits
        dest = self._dest(rel)
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self.add_issue(_make_issue("write_error", path=rel, member=_disp(raw), p=_disp(rel), why=_err(e)))
            return False
        src = self._open_source(raw, rel, opener)
        if src is None:
            return False
        problem = None
        written = 0
        ratio = limits["max_archive_ratio"]
        try:
            try:
                fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | _O_NOFOLLOW | _O_BINARY, READ_ONLY)
            except OSError as e:
                self.add_issue(_make_issue("write_error", path=rel, member=_disp(raw), p=_disp(rel),
                                           why=_err(e)))
                return False
            with os.fdopen(fd, "wb") as out:
                while True:
                    try:
                        chunk = src.read(CHUNK)
                    except _StreamLimit:
                        problem = ("stream", None)
                        raise
                    except (OSError, RuntimeError, EOFError, ValueError, zlib.error, lzma.LZMAError,
                            tarfile.TarError, zipfile.BadZipFile) as e:
                        problem = ("member_unreadable" if self.archive else "read_error", _err(e))
                        break
                    if not chunk:
                        break
                    written += len(chunk)
                    self.bytes += len(chunk)
                    if written > limits["max_file_bytes"]:
                        problem = ("file_too_large", None)
                        break
                    if self.bytes > limits["max_total_bytes"]:
                        problem = ("total_size_exceeded", None)
                        break
                    if (compress_size is not None and written > RATIO_GRACE_BYTES
                            and written > ratio * max(compress_size, 1)):
                        problem = ("compression_ratio", None)
                        break
                    if (self.archive_size is not None and self.bytes > RATIO_GRACE_BYTES
                            and self.bytes > ratio * max(self.archive_size, 1)):
                        problem = ("archive_ratio", None)
                        break
                    out.write(chunk)
        finally:
            try:
                src.close()
            except Exception:  # closing a broken stream must not hide the real problem
                pass
            if problem is not None:
                try:
                    os.unlink(dest)
                except OSError:
                    pass
        if problem is None:
            return True
        code, why = problem
        if code == "file_too_large":
            self.add_issue(_make_issue(code, path=rel, member=_disp(raw), p=_disp(rel),
                                       limit=limits["max_file_bytes"], data={"limit": limits["max_file_bytes"]}))
        elif code == "total_size_exceeded":
            self.stop(code, limit=limits["max_total_bytes"], data={"limit": limits["max_total_bytes"]})
        elif code == "compression_ratio":
            self.stop(code, path=rel, member=_disp(raw), p=_disp(rel), limit=ratio,
                      data={"limit": ratio, "compressed_bytes": compress_size})
        elif code == "archive_ratio":
            self.stop(code, limit=ratio, data={"limit": ratio, "archive_bytes": self.archive_size})
        else:
            self.add_issue(_make_issue(code, path=rel, member=_disp(raw), p=_disp(rel), why=why))
        return False


# -- folders ---------------------------------------------------------------------------------------

def _special_kind(mode: int) -> str:
    if stat.S_ISFIFO(mode):
        return "fifo"
    if stat.S_ISSOCK(mode):
        return "socket"
    if stat.S_ISCHR(mode):
        return "char_device"
    if stat.S_ISBLK(mode):
        return "block_device"
    return "unknown"


def _walk_folder(src_root: Path, intaker: Intaker, exclude_root_git: bool = True) -> None:
    """Depth-first walk in name order; links are recorded, never followed."""
    stack = [("", str(src_root))]
    while stack and not intaker.stopped:
        rel_dir, abs_dir = stack.pop()
        try:
            with os.scandir(abs_dir) as it:
                items = sorted(it, key=lambda e: e.name)
        except OSError as e:
            intaker.add_issue(_make_issue("read_error", member=_disp(rel_dir or "."),
                                          p=_disp(rel_dir or "."), why=_err(e)))
            continue
        subdirs = []
        for item in items:
            if intaker.stopped:
                break
            raw = f"{rel_dir}/{item.name}" if rel_dir else item.name
            if not rel_dir and item.name == ".git" and exclude_root_git:
                intaker.excluded_folder(".git")
                continue
            try:
                mode = item.stat(follow_symlinks=False).st_mode
            except OSError as e:
                intaker.reject(raw, "read_error", why=_err(e))
                continue
            if stat.S_ISLNK(mode):
                try:
                    target = os.readlink(item.path)
                except OSError as e:
                    intaker.reject(raw, "read_error", why=_err(e))
                    continue
                intaker.link(raw, target)
            elif stat.S_ISDIR(mode):
                rel = intaker.directory(raw)
                if rel:
                    subdirs.append((raw, item.path))
            elif stat.S_ISREG(mode):
                size = item.stat(follow_symlinks=False).st_size
                intaker.file(raw, (lambda p=item.path: _open_regular(p)), size, bool(mode & 0o111),
                             read_path=raw)
            else:
                intaker.special(raw, _special_kind(mode))
        stack.extend(reversed(subdirs))


# -- archives --------------------------------------------------------------------------------------

_NAME_FORMATS = ((".tar.gz", "gzip"), (".tgz", "gzip"), (".tar.bz2", "bzip2"), (".tbz2", "bzip2"),
                 (".tbz", "bzip2"), (".tar.xz", "xz"), (".txz", "xz"), (".tar", "tar"), (".zip", "zip"),
                 (".skill", "zip"))
_SUPPORTED_ARCHIVES = ("zip", "tar", "gzip", "bzip2", "xz")


def _format_from_name(name: str):
    lower = name.lower()
    for suffix, fmt in _NAME_FORMATS:
        if lower.endswith(suffix) and len(lower) > len(suffix):
            return fmt, name[: -len(suffix)]
    return None, None


def sniff_archive(path: Path) -> Optional[str]:
    with open(path, "rb") as fh:
        head = fh.read(0x8010)
    return archive_format(head)


def _zip_unicode_name(extra: bytes) -> Optional[str]:
    """The Info-ZIP Unicode Path extra field (0x7075), which some tools prefer to the main name."""
    i = 0
    while i + 4 <= len(extra):
        hid, size = struct.unpack("<HH", extra[i:i + 4])
        body = extra[i + 4:i + 4 + size]
        if hid == 0x7075 and len(body) >= 5:
            return body[5:].decode("utf-8", "replace")
        i += 4 + size
    return None


def _zip_link_target(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> str:
    try:
        with zf.open(info) as fh:
            data = fh.read(MAX_LINK_TARGET_BYTES + 1)
    except Exception:  # an unreadable link target is still recorded as a link
        return ""
    return _json_safe(data[:MAX_LINK_TARGET_BYTES].decode("utf-8", "surrogateescape"))


def _intake_zip(path: Path, intaker: Intaker, limits: dict) -> None:
    try:
        zf = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, ValueError, EOFError,
            NotImplementedError) as e:
        intaker.stop("archive_unreadable", why=_err(e))
        return
    with zf:
        infos = zf.infolist()
        max_members = limits["max_archive_members"]
        if len(infos) > max_members:
            intaker.stop("too_many_members", limit=max_members, data={"members": len(infos),
                                                                       "limit": max_members})
            return
        offsets = {}
        for info in infos:
            if intaker.stopped:
                break
            raw = info.orig_filename
            alt = _zip_unicode_name(info.extra)
            if alt is not None and _nfc(alt) != _nfc(info.filename):
                intaker.reject(raw, "conflicting_member_name", q=_disp(alt),
                               where=("Unicode path field", "campo de caminho Unicode"))
                continue
            if info.header_offset in offsets:
                intaker.reject(raw, "overlapping_members", q=_disp(offsets[info.header_offset]))
                continue
            offsets[info.header_offset] = raw
            # Unix modes live in the high 16 bits. Some extractors honour them whatever 'made by'
            # system the member names, so a file type found there is always believed.
            mode = (info.external_attr >> 16) & 0xFFFF
            if info.create_system != 3 and not stat.S_IFMT(mode):
                mode = 0
            ftype = stat.S_IFMT(mode)
            if raw.endswith("/") or ftype == stat.S_IFDIR:
                intaker.directory(raw)
            elif ftype == stat.S_IFLNK:
                intaker.link(raw, _zip_link_target(zf, info))
            elif ftype not in (0, stat.S_IFREG):
                intaker.special(raw, _special_kind(mode))
            elif info.flag_bits & 0x1:
                intaker.reject(raw, "encrypted_member")
            else:
                intaker.file(raw, (lambda i=info: zf.open(i)), info.file_size, bool(mode & 0o111),
                             compress_size=info.compress_size)


class _BoundedStream:
    """Decompressed tar stream that stops at a byte limit and at the archive compression ratio.

    Every byte tarfile reads (headers, extended headers and data) is counted, so oversized headers
    cannot exhaust memory either.
    """

    def __init__(self, raw, limit: int, archive_size: Optional[int], ratio: int):
        self.raw = raw
        self.limit = limit
        self.archive_size = archive_size
        self.ratio = ratio
        self.count = 0

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            size = CHUNK
        data = self.raw.read(size)
        self.count += len(data)
        if self.count > self.limit:
            raise _StreamLimit("total_size_exceeded")
        if (self.archive_size is not None and self.count > RATIO_GRACE_BYTES
                and self.count > self.ratio * max(self.archive_size, 1)):
            raise _StreamLimit("archive_ratio")
        return data


def _tar_filter_problem(member: tarfile.TarInfo, root: Path):
    """Second opinion from tarfile's 'data' extraction filter where Python has it (3.12+)."""
    if _DATA_FILTER is None:
        return None
    try:
        _DATA_FILTER(member, str(root))
    except Exception as e:  # any refusal by the filter is an unsafe member
        name = type(e).__name__
        return (f"rejected by the tar data filter: {name}", f"rejeitado pelo filtro de dados do tar: {name}")
    return None


def _intake_tar(path: Path, compression: str, intaker: Intaker, limits: dict, archive_size: int) -> None:
    max_members = limits["max_archive_members"]
    stream_limit = limits["max_total_bytes"] + max_members * 3 * 512 + RATIO_GRACE_BYTES
    try:
        raw = open(path, "rb")
    except OSError as e:
        intaker.stop("archive_unreadable", why=_err(e))
        return
    dec = None
    try:
        if compression == "gzip":
            dec = gzip.GzipFile(fileobj=raw, mode="rb")
        elif compression == "bzip2":
            dec = bz2.BZ2File(raw, mode="rb")
        elif compression == "xz":
            dec = lzma.LZMAFile(raw, mode="rb")
        stream = _BoundedStream(dec or raw, stream_limit, archive_size if dec else None,
                                limits["max_archive_ratio"])
        with tarfile.open(fileobj=stream, mode="r|", encoding="utf-8", errors="surrogateescape") as tf:
            count = 0
            for member in tf:
                count += 1
                if count > max_members:
                    intaker.stop("too_many_members", limit=max_members, data={"limit": max_members})
                    break
                _tar_member(tf, member, intaker)
                if intaker.stopped:
                    break
    except _StreamLimit as e:
        if e.code == "archive_ratio":
            ratio = limits["max_archive_ratio"]
            intaker.stop("archive_ratio", limit=ratio, data={"limit": ratio, "archive_bytes": archive_size})
        else:
            intaker.stop("total_size_exceeded", limit=limits["max_total_bytes"],
                         data={"limit": limits["max_total_bytes"]})
    except (tarfile.TarError, EOFError, OSError, zlib.error, lzma.LZMAError, ValueError,
            UnicodeError) as e:
        intaker.stop("archive_unreadable", why=_err(e))
    finally:
        if dec is not None:
            try:
                dec.close()
            except Exception:  # the stream may already be broken
                pass
        raw.close()


def _tar_member(tf: tarfile.TarFile, member: tarfile.TarInfo, intaker: Intaker) -> None:
    name = member.name
    if member.isdir():
        intaker.directory(name, precheck=lambda: _tar_filter_problem(member, intaker.root))
    elif member.isreg():
        intaker.file(name, (lambda: tf.extractfile(member)), member.size, bool(member.mode & 0o111),
                     precheck=lambda: _tar_filter_problem(member, intaker.root))
    elif member.issym():
        intaker.link(name, member.linkname, hard=False)
    elif member.islnk():
        intaker.link(name, member.linkname, hard=True)
    elif member.ischr():
        intaker.special(name, "char_device")
    elif member.isblk():
        intaker.special(name, "block_device")
    elif member.isfifo():
        intaker.special(name, "fifo")
    else:
        what = _disp(f"type {member.type!r}")
        intaker.reject(name, "unsupported_member", what=(what, what))


# -- Git -------------------------------------------------------------------------------------------

@dataclass
class GitUrl:
    clone_url: str      # what git receives (may hold credentials the user typed)
    recorded: str       # credentials removed; what reports show
    repo_name: str


_SCP_RE = re.compile(r"(?P<user>[A-Za-z0-9][A-Za-z0-9._-]*)@(?P<host>[A-Za-z0-9][A-Za-z0-9.-]*)"
                     r":(?P<path>[A-Za-z0-9._~][A-Za-z0-9._~/-]*)")
_HOST_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)*")
_URL_PATH_RE = re.compile(r"/[A-Za-z0-9._~/-]+")
_USERINFO_RE = re.compile(r"[A-Za-z0-9._~%!$&'()*+,;=-]*")
_URLISH_RE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:(?://|:)")
_SCPISH_RE = re.compile(r"[^/\s:]+@[^/\s:]+:")
_REF_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/+-]{0,199}")
_COMMIT_RE = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")


def looks_like_url(value: str) -> bool:
    return bool(_URLISH_RE.match(value) or _SCPISH_RE.match(value))


def _url_problem(message: str) -> InputError:
    return InputError(f"unsupported Git URL: {message}. Only https://, ssh:// and user@host:path "
                      f"URLs of remote repositories are accepted.")


def _repo_name(path: str) -> str:
    name = path.rstrip("/").rsplit("/", 1)[-1]
    if name.lower().endswith(".git"):
        name = name[:-4]
    return name or "repository"


def validate_git_url(url: str) -> GitUrl:
    """Check a Git URL and return it with credentials removed for the record.

    Accepted: https://host[:port]/path, ssh://[user@]host[:port]/path and user@host:path, with a
    plain host name. Rejected: every other scheme or transport (including local and external
    command transports), whitespace or control characters, values or hosts that start with '-',
    '..' path segments, query strings and fragments. For https the whole user part is dropped from
    the record (it usually holds a token); for ssh only a password is dropped.
    """
    if not url or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in url):
        raise _url_problem("it is empty or contains spaces or control characters")
    if url.startswith("-"):
        raise _url_problem("it starts with '-'")
    m = _SCP_RE.fullmatch(url)
    if m:
        path = m.group("path")
        if ".." in path.split("/") or "//" in path:
            raise _url_problem("the path has '..' or empty segments")
        return GitUrl(url, url, _repo_name(path))
    if "://" not in url:
        raise _url_problem("it is not a remote URL")
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError as e:
        raise _url_problem(f"it cannot be parsed ({e})") from e
    scheme = parts.scheme.lower()
    if scheme not in ("https", "ssh"):
        raise _url_problem(f"the scheme '{_disp(scheme)}' is not allowed")
    if parts.query or parts.fragment or "?" in url or "#" in url:
        raise _url_problem("query strings and fragments are not allowed")
    netloc = parts.netloc
    userinfo, _, hostport = netloc.rpartition("@")
    host = hostport.rsplit(":", 1)[0] if port is not None else hostport
    if not _HOST_RE.fullmatch(host or ""):
        raise _url_problem("the host name is not a plain DNS name")
    if userinfo and not _USERINFO_RE.fullmatch(userinfo.replace(":", "", 1)):
        raise _url_problem("the user part has characters that are not allowed")
    path = parts.path
    if not _URL_PATH_RE.fullmatch(path or "") or ".." in path.split("/") or "//" in path or path == "/":
        raise _url_problem("the repository path is missing or has characters that are not allowed")
    user = parts.username or ""
    if scheme == "ssh" and user and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", user):
        raise _url_problem("the ssh user name is not allowed")
    recorded_host = host.lower() + (f":{port}" if port is not None else "")
    if scheme == "ssh" and user:
        recorded_host = f"{user}@{recorded_host}"
    return GitUrl(url, f"{scheme}://{recorded_host}{path}", _repo_name(path))


def validate_git_ref(ref: str) -> str:
    """A branch or tag name for --branch: no option-like start, '..', '//', '@{' or '.lock' end."""
    if (not _REF_RE.fullmatch(ref) or ".." in ref or "//" in ref or "@{" in ref
            or ref.endswith(("/", ".", ".lock"))):
        raise InputError(f"--git-ref {_disp(ref)!r} is not a safe branch or tag name")
    return ref


# Hardening settings passed with -c to every git command, as (section, key, value). A value of None
# is replaced by the empty hooks folder. The configuration is also isolated (build_git_env), so no
# filter, helper or hook can come from the user's or the system's git configuration; the LFS filter
# is emptied here as well, in case a git-lfs installation registers itself in another way.
GIT_HARDENING = (
    ("core", "hooksPath", None),
    ("core", "symlinks", "false"),
    ("core", "fsmonitor", "false"),
    ("core", "protectNTFS", "true"),
    ("core", "protectHFS", "true"),
    ("protocol", "allow", "never"),
    ("protocol.https", "allow", "always"),
    ("protocol.ssh", "allow", "always"),
    ("protocol.file", "allow", "never"),
    ("protocol.ext", "allow", "never"),
    ("submodule", "recurse", "false"),
    ("filter.lfs", "smudge", ""),
    ("filter.lfs", "process", ""),
    ("filter.lfs", "required", "false"),
    ("credential", "helper", ""),
    ("transfer", "fsckObjects", "true"),
)
_GIT_ENV_PASSTHROUGH = (
    "PATH", "TMPDIR", "TMP", "TEMP", "SYSTEMROOT", "COMSPEC", "PATHEXT", "WINDIR", "SSH_AUTH_SOCK",
    "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "no_proxy",
    "all_proxy", "SSL_CERT_FILE", "SSL_CERT_DIR", "GIT_SSL_CAINFO", "GIT_SSL_CAPATH",
)


def build_git_command(git: str, hooks_dir: str, args) -> list:
    command = [git]
    for section, key, value in GIT_HARDENING:
        command += ["-c", f"{section}.{key}={hooks_dir if value is None else value}"]
    return command + list(args)


def build_git_clone_command(git: str, url: str, dest: str, ref: Optional[str], hooks_dir: str,
                            template_dir: str) -> list:
    """The clone command: shallow, one branch, no submodules, an empty template, '--' before the URL."""
    args = ["clone", "--depth", "1", "--no-recurse-submodules", "--single-branch",
            f"--template={template_dir}"]
    if ref:
        args += ["--branch", ref]
    return build_git_command(git, hooks_dir, args + ["--", url, dest])


def build_git_env(home: str, global_config: str, base_env=None) -> dict:
    """A minimal environment: no prompts, no system or user configuration, no LFS downloads."""
    base = os.environ if base_env is None else base_env
    env = {k: base[k] for k in _GIT_ENV_PASSTHROUGH if k in base}
    env.update({
        "HOME": home,
        "XDG_CONFIG_HOME": os.path.join(home, ".config"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": global_config,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_LFS_SKIP_SMUDGE": "1",
        "GIT_SSH_COMMAND": "ssh -o BatchMode=yes",
        "LC_ALL": "C",
    })
    return env


def run_git(command: list, env: dict, timeout: int):
    """Default runner: (return code, stdout bytes, stderr bytes); list arguments, never a shell."""
    proc = subprocess.run(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=timeout, check=False)
    return proc.returncode, proc.stdout, proc.stderr


def parse_ls_files(output: bytes) -> list:
    """(mode, object id, path) triples from 'git ls-files -s -z'."""
    entries = []
    for record in output.split(b"\0"):
        if not record:
            continue
        meta, sep, path = record.partition(b"\t")
        fields = meta.split(b" ")
        if not sep or len(fields) != 3:
            raise InputError("git ls-files returned output that cannot be parsed")
        entries.append((fields[0].decode("ascii", "replace"), fields[1].decode("ascii", "replace"),
                        path.decode("utf-8", "surrogateescape")))
    return entries


def _git_failure(step: str, url: GitUrl, stderr: bytes) -> InputError:
    text = stderr.decode("utf-8", "replace")
    if url.clone_url != url.recorded:
        text = text.replace(url.clone_url, url.recorded)
    text = re.sub(r"//[^/\s@]+@", "//", text)
    lines = [auditlib.sanitize(line, 200) for line in text.splitlines() if line.strip()][-8:]
    detail = ("\n  " + "\n  ".join(lines)) if lines else ""
    return InputError(f"git {step} failed for {url.recorded}; no verdict was produced{detail}")


def _snapshot_git(url: GitUrl, ref: Optional[str], intaker: Intaker, git: str, runner) -> str:
    """Clone into a temporary folder, copy the tracked files, return the commit."""
    with tempfile.TemporaryDirectory(prefix="skill-audit-git-") as tmp:
        tmp_path = Path(tmp)
        home, hooks, template = tmp_path / "home", tmp_path / "hooks", tmp_path / "template"
        for folder in (home, hooks, template):
            folder.mkdir()
        global_config = tmp_path / "gitconfig"
        global_config.write_bytes(b"")
        checkout = tmp_path / "checkout"
        env = build_git_env(str(home), str(global_config))
        try:
            code, _, err = runner(build_git_clone_command(git, url.clone_url, str(checkout), ref,
                                                          str(hooks), str(template)),
                                  env, GIT_TIMEOUT_SECONDS)
            if code != 0:
                raise _git_failure("clone", url, err)
            code, out, err = runner(build_git_command(git, str(hooks), ["-C", str(checkout), "rev-parse",
                                                                        "HEAD"]), env, 60)
            commit = out.decode("ascii", "replace").strip()
            if code != 0 or not _COMMIT_RE.fullmatch(commit):
                raise _git_failure("rev-parse", url, err)
            code, out, err = runner(build_git_command(git, str(hooks), ["-C", str(checkout), "ls-files",
                                                                        "-s", "-z"]), env, 120)
            if code != 0:
                raise _git_failure("ls-files", url, err)
        except subprocess.TimeoutExpired as e:
            raise InputError(f"git timed out for {url.recorded}; no verdict was produced") from e
        except OSError as e:
            raise InputError(f"git could not be started ({e}); no verdict was produced") from e
        for mode, obj, path in parse_ls_files(out):
            if intaker.stopped:
                break
            if check_path(path)[0] is not None:
                intaker.reject_name(path)  # never touch the checkout through an unsafe name
                continue
            source = checkout.joinpath(*path.split("/"))
            if mode in ("100644", "100755", "100664"):
                try:
                    size = os.lstat(source).st_size
                except OSError as e:
                    intaker.reject(path, "read_error", why=_err(e))
                    continue
                intaker.file(path, (lambda p=source: _open_regular(p)), size, mode == "100755")
            elif mode == "120000":
                try:
                    target = _read_limited(source, MAX_LINK_TARGET_BYTES).decode("utf-8", "surrogateescape")
                except OSError as e:
                    intaker.reject(path, "read_error", why=_err(e))
                    continue
                intaker.link(path, target)
            elif mode == "160000":
                intaker.gitlink(path, obj)
            else:
                what = _disp(f"git mode {mode}")
                intaker.reject(path, "unsupported_member", what=(what, what))
        return commit


# =================================================================================================
# Skills: discovery, inventory and structure findings
# =================================================================================================

_HY_MESSAGES = {
    "skill_md_missing_input": ("No SKILL.md was found in this input, so it holds no skill to audit.",
                               "Nenhum SKILL.md foi encontrado nesta entrada, então ela não contém "
                               "nenhuma skill para auditar."),
    "skill_md_missing": ("This skill folder has no readable SKILL.md.",
                         "Esta pasta de skill não tem um SKILL.md legível."),
    "note_near_miss": (" Found '{found}', but the file must be named exactly SKILL.md.",
                       " Foi encontrado '{found}', mas o arquivo precisa se chamar exatamente SKILL.md."),
    "note_single_file": (" The input is a single file that is not SKILL.md; pass the skill folder or "
                         "its SKILL.md.",
                         " A entrada é um único arquivo que não é o SKILL.md; informe a pasta da "
                         "skill ou o SKILL.md dela."),
    "note_incomplete": (" Intake stopped early because of a package safety problem, so part of the "
                        "input was not read.",
                        " A leitura parou antes do fim por causa de um problema de segurança do "
                        "pacote, então parte da entrada não foi lida."),
    "note_rejected": (" SKILL.md itself failed a package safety check and was not copied.",
                      " O próprio SKILL.md falhou em uma verificação de segurança do pacote e não "
                      "foi copiado."),
    "skill_md_symlink": ("SKILL.md is a symbolic link. Links are never followed, so the skill has no "
                         "readable SKILL.md.",
                         "O SKILL.md é um link simbólico. Links nunca são seguidos, então a skill não "
                         "tem um SKILL.md legível."),
    "skill_md_encoding": ("SKILL.md is not UTF-8 text.", "O SKILL.md não é um texto em UTF-8."),
    "frontmatter_missing": ("SKILL.md does not start with a YAML frontmatter block opened by a '---' "
                            "line.",
                            "O SKILL.md não começa com um bloco de frontmatter YAML aberto por uma "
                            "linha '---'."),
    "frontmatter_unusable": ("The frontmatter cannot be read safely (line {line}): {issue}.",
                             "O frontmatter não pode ser lido com segurança (linha {line}): {issue}."),
    "name_missing": ("The frontmatter has no 'name', or it is empty.",
                     "O frontmatter não tem o campo 'name', ou ele está vazio."),
    "name_type": ("The 'name' field must be a single text value, not a list or a map.",
                  "O campo 'name' precisa ser um único texto, não uma lista nem um mapa."),
    "name_invalid": ("The name '{name}' does not follow the Agent Skills rules: 1 to 64 characters, "
                     "only lowercase letters a-z, digits and hyphens, no hyphen at the start or the "
                     "end, and no double hyphen.",
                     "O nome '{name}' não segue as regras do Agent Skills: de 1 a 64 caracteres, "
                     "apenas letras minúsculas de a a z, dígitos e hífens, sem hífen no início ou no "
                     "fim e sem hífen duplo."),
    "name_mismatch": ("The name '{name}' is not equal to the folder name '{folder}'.",
                      "O nome '{name}' não é igual ao nome da pasta '{folder}'."),
    "description_missing": ("The frontmatter has no 'description' field.",
                            "O frontmatter não tem o campo 'description'."),
    "description_invalid": ("The 'description' field must be text, not a list or a map.",
                            "O campo 'description' precisa ser um texto, não uma lista nem um mapa."),
    "description_empty": ("The 'description' field is empty.", "O campo 'description' está vazio."),
    "description_too_long": ("The description has {n} characters; the limit is 1024.",
                             "A descrição tem {n} caracteres; o limite é 1024."),
    "compatibility_invalid": ("The 'compatibility' field must be text.",
                              "O campo 'compatibility' precisa ser um texto."),
    "compatibility_too_long": ("The 'compatibility' field has {n} characters; the limit is 500.",
                               "O campo 'compatibility' tem {n} caracteres; o limite é 500."),
    "metadata_invalid": ("The 'metadata' field must be a map from text keys to text values.",
                         "O campo 'metadata' precisa ser um mapa de chaves de texto para valores de "
                         "texto."),
}


@dataclass
class _Problem:
    code: str
    en: str
    pt: str
    file: Optional[str] = None
    line: Optional[int] = None
    evidence: Optional[str] = None
    context: str = "frontmatter"


def _hy(code: str, template: Optional[str] = None, **kw) -> _Problem:
    fields = {k: kw.pop(k) for k in ("file", "line", "evidence", "context") if k in kw}
    en_t, pt_t = _HY_MESSAGES[template or code]
    en = en_t.format(**{k: (v[0] if isinstance(v, tuple) else v) for k, v in kw.items()})
    pt = pt_t.format(**{k: (v[1] if isinstance(v, tuple) else v) for k, v in kw.items()})
    return _Problem(code, _cut(en, 600), _cut(pt, 660), **fields)


@dataclass
class _SkillView:
    """What one skill gets from its input: entries and issues relative to the skill folder."""
    entries: list
    issues: list
    folder_name: str
    archive_depth_base: int = 0
    context: str = "inventory"
    nested: list = field(default_factory=list)
    renamed: list = field(default_factory=list)
    excluded: list = field(default_factory=list)
    input_level: bool = False
    single_file: bool = False
    incomplete: bool = False


def _normalise_source(source: Optional[dict], skill_dir: Path) -> dict:
    source = dict(source or {"kind": "path", "value": str(skill_dir)})
    out = {"kind": source.get("kind", "path"), "value": str(source.get("value", skill_dir))}
    for key in ("commit", "archive_sha256", "subpath"):
        out[key] = source.get(key)
    return out


def _check_frontmatter_fields(fm: dict, key_lines: dict, folder_name: str, problems: list) -> None:
    def at(key):
        return {"file": "SKILL.md", "line": key_lines.get(key), "context": "frontmatter"}

    name = fm.get("name")
    if name is None or name == "":
        problems.append(_hy("name_missing", file="SKILL.md", line=None, context="frontmatter"))
    elif not isinstance(name, str):
        problems.append(_hy("name_invalid", template="name_type", **at("name"), evidence="name"))
    else:
        shown = _disp(name)
        if len(name) > MAX_NAME_CHARS or not NAME_RE.fullmatch(name):
            problems.append(_hy("name_invalid", name=shown, **at("name"), evidence=f"name: {name}"))
        if name != folder_name:
            problems.append(_hy("name_mismatch", name=shown, folder=_disp(folder_name), **at("name"),
                                evidence=f"name: {name}"))
    desc = fm.get("description")
    if desc is None:
        problems.append(_hy("description_missing", file="SKILL.md", line=None, context="frontmatter"))
    elif not isinstance(desc, str):
        problems.append(_hy("description_invalid", **at("description"), evidence="description"))
    elif desc.strip() == "":
        problems.append(_hy("description_empty", **at("description"), evidence="description:"))
    elif len(desc) > MAX_DESCRIPTION_CHARS:
        problems.append(_hy("description_too_long", n=len(desc), **at("description"),
                            evidence=f"description: {desc}"))
    compat = fm.get("compatibility")
    if compat not in (None, ""):
        if not isinstance(compat, str):
            problems.append(_hy("compatibility_invalid", **at("compatibility"), evidence="compatibility"))
        elif len(compat) > MAX_COMPATIBILITY_CHARS:
            problems.append(_hy("compatibility_too_long", n=len(compat), **at("compatibility"),
                                evidence=f"compatibility: {compat}"))
    meta = fm.get("metadata")
    if meta not in (None, ""):
        if not isinstance(meta, dict) or not all(isinstance(v, str) for v in meta.values()):
            problems.append(_hy("metadata_invalid", **at("metadata"), evidence="metadata"))


def _structure_problems(view: _SkillView, files_by_path: dict, skill_md: Optional[bytes]):
    """HY-01: (problems, frontmatter or None, frontmatter issue strings, raw frontmatter text)."""
    problems = []
    record = files_by_path.get("SKILL.md")
    if record is None:
        notes_en, notes_pt = [], []
        near = sorted(p for p in files_by_path if "/" not in p and p.lower() == "skill.md")
        if view.input_level and not near:
            near = sorted(p for p in files_by_path if _basename(p).lower() == "skill.md")
        if near:
            notes_en.append(_HY_MESSAGES["note_near_miss"][0].format(found=_disp(near[0])))
            notes_pt.append(_HY_MESSAGES["note_near_miss"][1].format(found=_disp(near[0])))
        if any(i.path == "SKILL.md" and i.status == "FAIL" for i in view.issues):
            notes_en.append(_HY_MESSAGES["note_rejected"][0])
            notes_pt.append(_HY_MESSAGES["note_rejected"][1])
        if view.single_file:
            notes_en.append(_HY_MESSAGES["note_single_file"][0])
            notes_pt.append(_HY_MESSAGES["note_single_file"][1])
        if view.incomplete:
            notes_en.append(_HY_MESSAGES["note_incomplete"][0])
            notes_pt.append(_HY_MESSAGES["note_incomplete"][1])
        base_en, base_pt = _HY_MESSAGES["skill_md_missing_input" if view.input_level else "skill_md_missing"]
        problems.append(_Problem("skill_md_missing", _cut(base_en + "".join(notes_en), 600),
                                 _cut(base_pt + "".join(notes_pt), 660), context="inventory"))
        return problems, None, [], ""
    if record["kind"] == "symlink":
        problems.append(_hy("skill_md_symlink", file="SKILL.md", context="inventory",
                            evidence=f"SKILL.md -> {record.get('symlink_target') or ''}"))
        return problems, None, [], ""
    try:
        text = (skill_md or b"").decode("utf-8")
    except UnicodeDecodeError:
        problems.append(_hy("skill_md_encoding", file="SKILL.md", context="inventory"))
        return problems, None, [], ""
    if text.startswith("\ufeff"):
        text = text[1:]
    fm, fm_issues, key_lines = _parse_frontmatter(text)
    raw_block = text.split("\n---", 1)[0] if text.startswith("---") else ""
    if fm is None:
        issue = fm_issues[0]
        lines = text.split("\n")
        evidence = lines[issue.line - 1] if 0 < issue.line <= len(lines) else ""
        if issue.code == "fm_missing":
            problems.append(_hy("frontmatter_missing", file="SKILL.md", line=1, evidence=lines[0]))
        else:
            en_t, pt_t = _HY_MESSAGES["frontmatter_unusable"]
            problems.append(_Problem("frontmatter_unusable",
                                     _cut(en_t.format(line=issue.line, issue=issue.en), 600),
                                     _cut(pt_t.format(line=issue.line, issue=issue.pt), 660),
                                     file="SKILL.md", line=issue.line, evidence=evidence))
        return problems, None, [i.text() for i in fm_issues], raw_block
    _check_frontmatter_fields(fm, key_lines, view.folder_name, problems)
    return problems, fm, [], raw_block


def _file_record(entry: Entry, data: Optional[bytes]):
    """(inventory file record, decoded text or None)."""
    if entry.kind == "symlink":
        raw = (entry.target or "").encode("utf-8", "surrogatepass")
        return {"path": entry.path, "size": len(raw), "sha256": auditlib.sha256_bytes(raw),
                "kind": "symlink", "language": None, "is_text": False, "encoding": None,
                "executable": False, "symlink_target": entry.target or "", "lines": None}, None
    if entry.kind == "gitlink":
        digest = auditlib.sha256_bytes(f"gitlink:{entry.target}".encode("utf-8"))
        return {"path": entry.path, "size": 0, "sha256": digest, "kind": "other", "language": None,
                "is_text": False, "encoding": None, "executable": False, "symlink_target": None,
                "lines": None}, None
    kind, language, is_text, encoding, lines, text = classify_content(entry.path, data, entry.executable)
    return {"path": entry.path, "size": len(data), "sha256": auditlib.sha256_bytes(data), "kind": kind,
            "language": language, "is_text": is_text, "encoding": encoding,
            "executable": bool(entry.executable), "symlink_target": None, "lines": lines}, text


def _finding_from_problem(p: _Problem) -> dict:
    out = {"check_id": CHECK_STRUCTURE, "status": "FAIL", "detector": DETECTOR_STRUCTURE,
           "file": p.file, "line": p.line, "context": p.context}
    if p.evidence:
        out["evidence"] = auditlib.sanitize(_json_safe(p.evidence))
    out.update({"detail_en": p.en, "detail_pt": p.pt, "data": {"rule": p.code}})
    return out


def _finding_from_issue(issue: Issue, context: str) -> dict:
    out = {"check_id": CHECK_ARCHIVE, "status": issue.status, "detector": DETECTOR_ARCHIVE,
           "file": _cut(issue.path, 400) if issue.path else None, "line": None, "context": context}
    if issue.member:
        out["evidence"] = auditlib.sanitize(issue.member)
    data = {"rule": issue.code}
    data.update(issue.data)
    out.update({"detail_en": issue.en, "detail_pt": issue.pt, "data": data})
    return out


def _invalid_reasons(problems: list, issues: list) -> list:
    grouped = {}
    order = []
    for code, en, pt, count in ([(p.code, p.en, p.pt, 1) for p in problems]
                                + [(i.code, i.en, i.pt, i.count) for i in issues if i.status == "FAIL"]):
        if code not in grouped:
            grouped[code] = [en, pt, 0]
            order.append(code)
        grouped[code][2] += count
    reasons = []
    for code in order:
        en, pt, n = grouped[code]
        if n > 1:
            en = f"{en} This problem occurs {n} times."
            pt = f"{pt} Este problema ocorre {n} vezes."
        reasons.append({"code": code, "en": en, "pt": pt})
    return reasons


def _analyse(skill_dir: Path, source: dict, policy: dict, view: _SkillView):
    """(inventory, structure findings) for one skill whose files are in skill_dir."""
    limits = policy["limits"]
    files = []
    issues = list(view.issues)
    facts = _Facts()
    skill_md = None
    raw_fm_text = ""
    max_depth = limits["max_archive_depth"]
    for entry in sorted(view.entries, key=lambda e: e.path):
        data = None
        if entry.kind == "file":
            try:
                data = _read_limited(skill_dir.joinpath(*(entry.read_path or entry.path).split("/")),
                                     limits["max_file_bytes"])
            except OSError as e:
                issues.append(_make_issue("read_error", path=entry.path, member=_disp(entry.path),
                                          p=_disp(entry.path), why=_err(e)))
                continue
        record, text = _file_record(entry, data)
        files.append(record)
        facts.add(entry.path, record["kind"], record["language"], text)
        if record["kind"] == "archive":
            depth = view.archive_depth_base + 1
            if depth > max_depth:
                issues.append(_make_issue("archive_depth", path=entry.path, member=_disp(entry.path),
                                          p=_disp(entry.path), n=depth, limit=max_depth,
                                          data={"depth": depth, "limit": max_depth}))
        if entry.path == "SKILL.md" and entry.kind == "file":
            skill_md = data
    aggregate = auditlib.aggregate_sha256(files)
    files_by_path = {f["path"]: f for f in files}
    problems, fm, fm_issue_texts, raw_fm_text = _structure_problems(view, files_by_path, skill_md)

    name = fm.get("name") if fm else None
    if isinstance(name, str) and name.strip():
        skill_name = name if NAME_RE.fullmatch(name) else auditlib.sanitize(_json_safe(name), 100)
    else:
        skill_name = auditlib.sanitize(_json_safe(view.folder_name), 100) or "skill"
    if fm is not None:
        tools = fm.get("allowed-tools")
        has_tools = bool(tools.strip()) if isinstance(tools, str) else bool(tools)
    else:
        has_tools = bool(_ALLOWED_TOOLS_RAW_RE.search(raw_fm_text))
    reasons = _invalid_reasons(problems, issues)
    inventory = {
        "schema": "inventory/1",
        "auditor_version": VERSION,
        "skill_name": skill_name,
        "skill_dir": str(skill_dir),
        "source": source,
        "valid": not reasons,
        "invalid_reasons": reasons,
        "frontmatter": fm,
        "frontmatter_issues": fm_issue_texts,
        "files": files,
        "aggregate_sha256": aggregate,
        "facts": {
            "has_code": facts.has_code,
            "has_dependencies": facts.has_dependencies,
            "has_network_refs": facts.has_network_refs,
            "has_allowed_tools": has_tools,
            "has_archive_input": source["kind"] == "archive",
            "has_git_input": source["kind"] == "git",
            "total_bytes": sum(f["size"] for f in files if f["kind"] not in ("symlink", "other")),
            "file_count": len(files),
            "nested_skills": sorted(view.nested),
            "nfc_renamed": sorted(view.renamed, key=lambda r: r["normalized"]),
            "excluded_paths": sorted(view.excluded),
        },
    }
    findings = [_finding_from_problem(p) for p in problems]
    findings += [_finding_from_issue(i, view.context) for i in issues]
    findings.sort(key=auditlib.finding_key)
    structure = {
        "schema": "stage-findings/1",
        "stage": "structure",
        "auditor_version": VERSION,
        "skill": {"name": skill_name, "aggregate_sha256": aggregate},
        "evaluated_checks": [CHECK_STRUCTURE, CHECK_ARCHIVE],
        "inconclusive_checks": [],
        "findings": findings,
    }
    return inventory, structure


def _skill_dirs_from(paths) -> list:
    return sorted({_parent(p) for p in paths if _basename(p) == "SKILL.md"})


def discover_skills(path) -> list:
    """Every folder at or below `path` that holds an entry named exactly SKILL.md (a file or a link).

    Links are never followed. Returns absolute paths, sorted by their path relative to `path`, so a
    skill comes before the skills nested in it.
    """
    root = Path(path).absolute()
    found = []
    stack = [("", str(root))]
    while stack:
        rel, folder = stack.pop()
        try:
            with os.scandir(folder) as it:
                items = sorted(it, key=lambda e: e.name)
        except OSError:
            continue
        if any(e.name == "SKILL.md" and not e.is_dir(follow_symlinks=False) for e in items):
            found.append(rel)
        for item in reversed(items):
            if item.is_dir(follow_symlinks=False):
                stack.append((f"{rel}/{item.name}" if rel else item.name, item.path))
    return [root.joinpath(*r.split("/")) if r else root for r in sorted(found)]


def analyse_skill(skill_dir, source: Optional[dict] = None, policy: Optional[dict] = None):
    """(inventory, structure findings) for a skill folder on disk, read in place (no snapshot).

    Uses the same rules as the command line: links recorded and not followed, special files and
    limits reported under FS-05, and HY-01 checked against the folder's own name.
    """
    skill_dir = Path(skill_dir).absolute()
    policy = policy if policy is not None else auditlib.load_policy()[0]
    intaker = Intaker(skill_dir, policy["limits"], copy=False)
    _walk_folder(skill_dir, intaker, exclude_root_git=True)
    paths = [e.path for e in intaker.entries]
    nested = [d for d in _skill_dirs_from(paths) if d]
    view = _SkillView(entries=intaker.entries, issues=intaker.finish(), folder_name=_nfc(skill_dir.name),
                      nested=nested, renamed=intaker.renamed, excluded=intaker.excluded,
                      incomplete=intaker.stopped)
    return _analyse(skill_dir, _normalise_source(source, skill_dir), policy, view)


def build_inventory(skill_dir, source: Optional[dict] = None, policy: Optional[dict] = None) -> dict:
    """The inventory (schemas/inventory.schema.json) of a skill folder on disk, read in place."""
    return analyse_skill(skill_dir, source, policy)[0]


# =================================================================================================
# Inputs and the run folder
# =================================================================================================

@dataclass
class _Plan:
    kind: str                       # path | archive | git | pasted
    value: str                      # what the user gave (credentials removed for URLs)
    path: Optional[Path] = None
    git: Optional[GitUrl] = None
    name: Optional[str] = None
    single_file: bool = False
    archive_format: Optional[str] = None
    name_format: Optional[str] = None
    stem: Optional[str] = None


@dataclass
class _Intake:
    index: int
    plan: _Plan
    kind: str
    value: str
    root: Path
    folder_name: str
    intaker: Intaker
    archive_sha256: Optional[str] = None
    commit: Optional[str] = None


def shown_path(typed: str, path: Path) -> str:
    """How a local input is recorded in run files and reports, which users commit and share.

    A relative path stays as typed; an absolute path inside the temporary folder is reduced to its
    name and one inside the home folder starts with ~, so a report never reveals account names or
    machine-specific folders. Other absolute paths are kept."""
    if not os.path.isabs(typed):
        return os.path.normpath(typed)
    try:
        if Path(tempfile.gettempdir()).resolve() in path.parents:
            return path.name
    except OSError:
        pass
    try:
        home = Path.home().resolve()
    except (OSError, RuntimeError):
        return str(path)
    if path == home:
        return "~"
    if home in path.parents:
        return "~/" + path.relative_to(home).as_posix()
    return str(path)


def _plan_input(value: str) -> _Plan:
    if looks_like_url(value):
        url = validate_git_url(value)
        return _Plan("git", url.recorded, git=url)
    path = Path(value)
    if not os.path.lexists(path):
        raise InputError(f"input not found: {value}")
    path = path.resolve()
    if path.is_dir():
        return _Plan("path", shown_path(value, path), path=path)
    if not path.is_file():
        raise InputError(f"input is not a folder, a file or a Git URL: {value}")
    if path.name.lower() == "skill.md":
        return _Plan("path", shown_path(os.path.dirname(value) or ".", path.parent), path=path.parent)
    try:
        fmt = sniff_archive(path)
    except OSError as e:
        raise InputError(f"cannot read {value}: {e}") from e
    name_fmt, stem = _format_from_name(path.name)
    if fmt is None and name_fmt is None:
        return _Plan("path", shown_path(value, path), path=path, single_file=True, stem=path.stem or path.name)
    return _Plan("archive", path.name, path=path, archive_format=fmt, name_format=name_fmt,
                 stem=stem or path.stem or path.name)


def _safe_folder(name: str, fallback: str) -> str:
    why, norm = check_path(name)
    if why is not None or not norm or "/" in norm or norm.startswith("."):
        return fallback
    return norm


def _take_input(index: int, plan: _Plan, work_dir: Path, policy: dict, git_ref, git_runner, git_path):
    limits = policy["limits"]
    slot = work_dir / f"input-{index}"
    slot.mkdir()
    if plan.kind == "pasted":
        root = slot / plan.name
        root.mkdir()
        intaker = Intaker(root, limits)
        intaker.file("SKILL.md", (lambda: _open_regular(plan.path)), plan.path.stat().st_size, False)
        return _Intake(index, plan, "pasted", "pasted", root, plan.name, intaker)
    if plan.kind == "git":
        git = git_path or shutil.which("git")
        if not git:
            raise InputError("git is not installed or not on PATH; it is needed for Git URL inputs")
        root = slot / _safe_folder(plan.git.repo_name, "repository")
        root.mkdir()
        intaker = Intaker(root, limits)
        commit = _snapshot_git(plan.git, git_ref, intaker, git, git_runner or run_git)
        return _Intake(index, plan, "git", plan.git.recorded, root, _nfc(plan.git.repo_name), intaker,
                       commit=commit)
    if plan.kind == "path" and not plan.single_file:
        folder = _nfc(plan.path.name) or "root"
        root = slot / _safe_folder(folder, "input")
        root.mkdir()
        intaker = Intaker(root, limits)
        _walk_folder(plan.path, intaker, exclude_root_git=True)
        return _Intake(index, plan, "path", _json_safe(plan.value), root, folder, intaker)
    stem = _nfc(plan.stem or plan.path.name)
    root = slot / _safe_folder(stem, "input")
    root.mkdir()
    size = plan.path.stat().st_size
    if plan.single_file:
        intaker = Intaker(root, limits)
        intaker.file(plan.path.name, (lambda: _open_regular(plan.path)), size, False)
        return _Intake(index, plan, "path", _json_safe(plan.value), root, stem, intaker)
    intaker = Intaker(root, limits, archive=True, archive_size=size)
    digest = auditlib.sha256_file(plan.path)
    intake = _Intake(index, plan, "archive", _json_safe(plan.path.name), root, stem, intaker,
                     archive_sha256=digest)
    fmt = plan.archive_format
    if plan.name_format and plan.name_format != fmt:
        expected = _FORMAT_WORDS.get(plan.name_format)
        actual = _FORMAT_WORDS.get(fmt if fmt in _SUPPORTED_ARCHIVES else None)
        if fmt and fmt not in _SUPPORTED_ARCHIVES:
            actual = (f"a {fmt} archive", f"um arquivo {fmt}")
        intaker.add_issue(_make_issue("archive_type_mismatch", expected=expected, actual=actual,
                                      member=_disp(plan.path.name),
                                      data={"expected": plan.name_format, "actual": fmt}))
    if size > limits["max_total_bytes"]:
        intaker.stop("archive_too_large", limit=limits["max_total_bytes"],
                     data={"size": size, "limit": limits["max_total_bytes"]})
    elif fmt == "zip":
        _intake_zip(plan.path, intaker, limits)
    elif fmt in ("tar", "gzip", "bzip2", "xz"):
        _intake_tar(plan.path, "" if fmt == "tar" else fmt, intaker, limits, size)
    else:
        if fmt is not None:
            intaker.add_issue(_make_issue("unsupported_archive", member=_disp(plan.path.name),
                                          p=_disp(plan.path.name), what=(fmt, fmt), data={"format": fmt}))
        copy = Intaker(root, limits)
        copy.file(plan.path.name, (lambda: _open_regular(plan.path)), size, False)
        intaker.entries.extend(copy.entries)
        intaker.issues.extend(copy.finish())
        intaker.stopped = intaker.stopped or copy.stopped
    return intake


def _views(intake: _Intake) -> list:
    """(skill folder relative to the snapshot root, _SkillView) for every skill of an input."""
    intaker = intake.intaker
    issues = intaker.finish()
    entry_paths = [e.path for e in intaker.entries]
    candidates = set(_skill_dirs_from(entry_paths))
    candidates |= set(_skill_dirs_from([i.path for i in issues if i.path and i.status == "FAIL"]))
    skills = sorted(candidates)
    is_archive = intake.kind == "archive"
    depth_base = 1 if is_archive else 0
    context = "archive" if is_archive else "inventory"
    if not skills:
        return [("", _SkillView(entries=list(intaker.entries), issues=list(issues),
                                folder_name=intake.folder_name, archive_depth_base=depth_base,
                                context=context, renamed=list(intaker.renamed),
                                excluded=list(intaker.excluded), input_level=True,
                                single_file=intake.plan.single_file, incomplete=intaker.stopped))]
    out = []
    for rel in skills:
        entries = []
        for e in intaker.entries:
            if _inside(e.path, rel) and e.path != rel:
                sub = _rel_to(e.path, rel)
                entries.append(Entry(sub, e.kind, e.executable, e.target, e.link_type, sub))
        mine = []
        for issue in issues:
            applies = (is_archive or issue.path is None or _inside(issue.path, rel)
                       or not any(_inside(issue.path, s) for s in skills))
            if not applies:
                continue
            copy = Issue(issue.code, issue.en, issue.pt, None, issue.member, issue.status,
                         dict(issue.data), issue.count)
            if issue.path is not None and _inside(issue.path, rel) and issue.path != rel:
                copy.path = _rel_to(issue.path, rel)
            mine.append(copy)
        nested = [_rel_to(s, rel) for s in skills if s != rel and _inside(s, rel)]
        renamed = [{"original": r["original"], "normalized": _rel_to(r["normalized"], rel)}
                   for r in intaker.renamed if _inside(r["normalized"], rel) and r["normalized"] != rel]
        out.append((rel, _SkillView(entries=entries, issues=mine,
                                    folder_name=_basename(rel) if rel else intake.folder_name,
                                    archive_depth_base=depth_base, context=context, nested=nested,
                                    renamed=renamed, excluded=list(intaker.excluded) if rel == "" else [],
                                    incomplete=intaker.stopped)))
    return out


def make_slug(name: str, aggregate: str) -> str:
    """Safe lowercase name, '-', and the first 8 hex digits of the aggregate hash."""
    base = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", name).lower()).strip("-")
    base = base[:48].strip("-") or "skill"
    return f"{base}-{aggregate[:8]}"


_NOW_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})")
_PASTED_NAME_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def _ensure_empty_target(path: Path, label: str) -> None:
    if os.path.lexists(path):
        if not path.is_dir() or path.is_symlink():
            raise InputError(f"the {label} {path} exists and is not a folder")
        if any(path.iterdir()):
            raise InputError(f"the {label} {path} is not empty")


def _overlaps(a: Path, b: Path) -> bool:
    return a == b or a in b.parents or b in a.parents


def _catalog_versions() -> dict:
    out = {}
    for key, name, field_name in (("index_generated_on", "catalog-index.json", "generated_on"),
                                  ("sources_last_verified", "catalog-sources.json", "last_verified")):
        try:
            out[key] = auditlib.load_json(auditlib.SKILL_ROOT / name).get(field_name)
        except (auditlib.AuditError, OSError, AttributeError):
            out[key] = None
    return out


def _parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="normalize_input.py",
        description="Snapshot, inventory and structure-check skills for skill-security-auditor.")
    parser.add_argument("inputs", nargs="*", metavar="INPUT",
                        help="skill folder, folder of skills, SKILL.md, archive or Git URL")
    parser.add_argument("--out", required=True, metavar="RUN_DIR", help="run folder (new or empty)")
    parser.add_argument("--work-dir", metavar="DIR",
                        help="folder for the snapshots (new or empty); default: a new temporary folder")
    parser.add_argument("--policy", action="append", default=[], metavar="FILE",
                        help="stricter policy override; repeat for several files")
    parser.add_argument("--git-ref", metavar="REF", help="branch or tag to clone for Git URL inputs")
    parser.add_argument("--now", metavar="ISO", help="timestamp to record, for reproducible output")
    parser.add_argument("--pasted", action="append", default=[], metavar="FILE",
                        help="file holding pasted SKILL.md text; pair each with --name")
    parser.add_argument("--name", action="append", default=[], metavar="NAME",
                        help="folder name for the matching --pasted file")
    return parser.parse_intermixed_args(argv)


def _run(args, git_runner, git_path) -> int:
    policy, policy_sha, overrides = auditlib.load_policy(args.policy)
    if args.now is not None and not _NOW_RE.fullmatch(args.now):
        raise InputError(f"--now must be an ISO 8601 UTC timestamp such as 2026-12-10T00:00:00Z, "
                         f"got {_disp(args.now)!r}")
    now = auditlib.now_iso(args.now)
    if len(args.pasted) != len(args.name):
        raise InputError("--pasted and --name must be given in pairs")
    if not args.inputs and not args.pasted:
        raise InputError("give at least one INPUT or a --pasted file")
    out_dir = Path(args.out).absolute()
    _ensure_empty_target(out_dir, "run folder")
    out_dir = out_dir.resolve()
    plans = [_plan_input(v) for v in args.inputs]
    for pasted, name in zip(args.pasted, args.name):
        if not _PASTED_NAME_RE.fullmatch(name) or len(name) > MAX_NAME_CHARS:
            raise InputError(f"--name {_disp(name)!r} is not a safe skill name (lowercase letters, "
                             f"digits and single hyphens, at most {MAX_NAME_CHARS} characters)")
        path = Path(pasted)
        if not path.is_file():
            raise InputError(f"pasted file not found: {pasted}")
        plans.append(_Plan("pasted", "pasted", path=path.resolve(), name=name))
    git_ref = validate_git_ref(args.git_ref) if args.git_ref else None
    if git_ref and not any(p.kind == "git" for p in plans):
        raise InputError("--git-ref needs a Git URL input")
    if args.work_dir:
        work_dir = Path(args.work_dir).absolute()
        _ensure_empty_target(work_dir, "work folder")
        work_dir = work_dir.resolve()
    else:
        work_dir = None
    for plan in plans:
        if plan.kind == "path" and not plan.single_file:
            for other, label in ((out_dir, "run folder"), (work_dir, "work folder")):
                if other is not None and _overlaps(plan.path, other):
                    raise InputError(f"the {label} must be outside the input {plan.path}, and the input "
                                     f"outside it")
    if work_dir is not None and _overlaps(work_dir, out_dir):
        raise InputError("the work folder and the run folder must be separate")

    created = work_dir is None
    if created:
        work_dir = Path(tempfile.mkdtemp(prefix="skill-audit-")).resolve()
    else:
        work_dir.mkdir(parents=True, exist_ok=True)
    try:
        intakes = [_take_input(i, plan, work_dir, policy, git_ref, git_runner, git_path)
                   for i, plan in enumerate(plans, start=1)]
        results = _build_results(intakes, policy)
        _check_schemas(results)
    except BaseException:
        if created:
            shutil.rmtree(work_dir, ignore_errors=True)  # only the temporary folder made above
        raise

    out_dir.mkdir(parents=True, exist_ok=True)
    skills_json, inputs_json = [], []
    for intake in intakes:
        mine = [r for r in results if r[0] is intake]
        intaker = intake.intaker
        assigned = set()
        for _, inventory, _s, _slug in mine:
            sub = inventory["source"]["subpath"]
            prefix = "" if sub == "." else sub
            assigned |= {e.path for e in intaker.entries if _inside(e.path, prefix)}
        outside = sorted(e.path for e in intaker.entries if e.path not in assigned)
        inputs_json.append({
            "index": intake.index,
            "kind": intake.kind,
            "value": intake.value,
            "snapshot_dir": _json_safe(str(intake.root)),
            "complete": not intaker.stopped,
            "archive_sha256": intake.archive_sha256,
            "commit": intake.commit,
            "skills": [slug for _, _, _, slug in mine],
            "files_outside_skills": len(outside),
            "files_outside_skills_sample": outside[:20],
            "excluded_paths": list(intaker.excluded),
            "nfc_renamed": sorted(intaker.renamed, key=lambda r: r["normalized"]),
        })
    for intake, inventory, structure, slug in results:
        folder = out_dir / "skills" / slug
        folder.mkdir(parents=True)
        auditlib.write_json(folder / "inventory.json", inventory)
        auditlib.write_json(folder / "findings.structure.json", structure)
        skills_json.append({
            "slug": slug,
            "name": inventory["skill_name"],
            "valid": inventory["valid"],
            "input_index": intake.index,
            "source": inventory["source"],
            "aggregate_sha256": inventory["aggregate_sha256"],
            "skill_dir": inventory["skill_dir"],
            "dir": f"skills/{slug}",
            "inventory": f"skills/{slug}/inventory.json",
            "structure_findings": f"skills/{slug}/findings.structure.json",
            "invalid_reasons": [r["code"] for r in inventory["invalid_reasons"]],
        })
    run = {
        "schema": "run/1",
        "auditor_version": VERSION,
        "generated_at": now,
        "catalog": _catalog_versions(),
        "policy_sha256": policy_sha,
        "policy_overrides": overrides,
        "work_dir": _json_safe(str(work_dir)),
        "work_dir_created": created,
        "git_ref": git_ref,
        "inputs": inputs_json,
        "skills": skills_json,
    }
    auditlib.write_json(out_dir / "run.json", run)
    summary = {
        "run_dir": _json_safe(str(out_dir)),
        "work_dir": _json_safe(str(work_dir)),
        "skills": [{"slug": s["slug"], "name": s["name"], "valid": s["valid"],
                    "source": s["source"]["kind"], "subpath": s["source"]["subpath"],
                    "invalid_reasons": s["invalid_reasons"]} for s in skills_json],
        "valid": sum(1 for s in skills_json if s["valid"]),
        "invalid": sum(1 for s in skills_json if not s["valid"]),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0 if summary["invalid"] == 0 else 1


def _build_results(intakes: list, policy: dict) -> list:
    """(intake, inventory, structure findings, slug) for every skill, in input order."""
    results = []
    used = set()
    for intake in intakes:
        for rel, view in _views(intake):
            skill_dir = intake.root.joinpath(*rel.split("/")) if rel else intake.root
            source = {"kind": intake.kind, "value": intake.value, "commit": intake.commit,
                      "archive_sha256": intake.archive_sha256, "subpath": rel or "."}
            inventory, structure = _analyse(skill_dir, source, policy, view)
            slug = make_slug(inventory["skill_name"], inventory["aggregate_sha256"])
            base, n = slug, 2
            while slug in used:
                slug = f"{base}-{n}"
                n += 1
            used.add(slug)
            results.append((intake, inventory, structure, slug))
    return results


def _check_schemas(results: list) -> None:
    inventory_schema = auditlib.load_schema("inventory.schema.json")
    findings_schema = auditlib.load_schema("stage-findings.schema.json")
    for _, inventory, structure, _slug in results:
        errors = (auditlib.validate(inventory, inventory_schema)
                  + auditlib.validate(structure, findings_schema))
        if errors:
            raise auditlib.AuditError("internal error: output does not match the schemas:\n  "
                                      + "\n  ".join(errors[:20]))


def _console(text) -> str:
    """Error text for the terminal, with hidden and control characters made visible."""
    return "\n".join(auditlib.sanitize(line, 2000) for line in str(text).splitlines())


def main(argv=None, git_runner=None, git_path=None) -> int:
    """Command line entry point. git_runner and git_path let tests replace git."""
    try:
        args = _parse_args(argv)
        return _run(args, git_runner, git_path)
    except (auditlib.AuditError, OSError) as e:
        print(f"normalize_input: {_console(e)}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 - any other failure must still mean "no verdict", never exit 1
        print(f"normalize_input: internal error: {type(e).__name__}: {_console(e)}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
