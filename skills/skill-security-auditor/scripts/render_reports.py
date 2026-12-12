#!/usr/bin/env python3
"""Turn report.json files into the human reports: Markdown and HTML, in English and Portuguese.

usage:
  render_reports.py --run RUN_DIR [--now ISO]
  render_reports.py --report FILE [--now ISO]

--run renders every RUN_DIR/skills/<slug>/report.json into report.{en,pt-BR}.{md,html} next to it,
then writes RUN_DIR/summary.json (skill-audit-summary/1) and summary.{en,pt-BR}.{md,html}.
--report renders one report.json next to itself. --now sets the run timestamp of the summary, so the
same inputs always give byte-identical files.

Every report must match schemas/report.schema.json and be internally consistent (counts, verdict,
hash) before anything is written; nothing is written when one report fails. Fixed texts come from
assets/i18n (namespace 'report') and the page skeletons from assets/templates. Values that came from
the audited skill are data: they go through auditlib.sanitize again and are escaped for the output
format, so they never become a link or markup. The only links are the auditor's own file names and
the catalog URLs that match the bundled catalog index exactly.

Exit codes: 0 every skill APPROVED, 1 at least one REJECTED, 2 usage, input or internal error.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auditlib as al  # noqa: E402

LANGS = ("en", "pt-BR")
FORMATS = ("md", "html")
FIELD_SUFFIX = {"en": "_en", "pt-BR": "_pt"}
STATUSES = al.STATUSES
STAGES = ("structure", "static", "dependency", "semantic")
# The nine sections of a report, in order; every report has all of them, in both languages.
SECTIONS = ("verdict", "summary", "checklist", "rejection", "remediation", "criteria", "scope", "inventory",
            "technical")
TEMPLATES = al.SKILL_ROOT / "assets" / "templates"
SUMMARY_SCHEMA_ID = "skill-audit-summary/1"

# Visible characters kept from each kind of value (after sanitize; longer values end with an ellipsis).
NAME_CHARS, SHORT_CHARS, PATH_CHARS, TEXT_CHARS = 120, 200, 400, 1500
EVIDENCE_CHARS, EXCERPT_CHARS = 300, 160
# Locations listed in one checklist row or remediation item; the technical details list them all.
MAX_LOCATIONS, MAX_WHERE, TOP_REASONS = 5, 10, 3
PROBLEM_STATUSES = ("FAIL", "ATTENTION", "INCONCLUSIVE")

CHECK_ID = re.compile(r"[A-Z]{2}-[0-9]{2}")
CATEGORY = re.compile(r"[a-z][a-z0-9-]{0,40}")
SAFE_URL = re.compile(r"https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9._~%!$&'*+,;=:@/?#-]*)?")
NOW_FORMAT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})")
ISO_TIME = re.compile(r"(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}:\d{2})(?:\.\d+)?(Z|[+-]\d{2}:\d{2})")
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
SLOT = re.compile(r"\{\{([a-z_]+)\}\}")
DATA_ORDER = ("package", "version", "ecosystem", "advisory_id", "cve", "cvss_score", "cvss_version",
              "cvss_vector", "kev", "kev_date_added", "epss", "epss_percentile", "fixed_version",
              "domain", "codepoints", "evidence_verified")

_COUNTS = {"type": "object", "required": list(STATUSES), "additionalProperties": False,
           "properties": {s: {"type": "integer", "minimum": 0} for s in STATUSES}}
_PAIR = {"type": "object", "required": list(FORMATS), "additionalProperties": False,
         "properties": {f: {"type": "string"} for f in FORMATS}}
SUMMARY_SCHEMA = {
    "type": "object",
    "required": ["schema", "generated_at", "auditor", "catalog", "verdict", "totals", "skills"],
    "additionalProperties": False,
    "properties": {
        "schema": {"const": SUMMARY_SCHEMA_ID},
        "generated_at": {"type": "string"},
        "auditor": {"type": "object", "required": ["name", "version"], "additionalProperties": False,
                    "properties": {"name": {"type": "string"}, "version": {"type": "string"}}},
        "catalog": {"type": "object", "additionalProperties": False,
                    "required": ["checks_version", "sources_last_verified", "catalog_versions", "stale"],
                    "properties": {"checks_version": {"type": "string"}, "sources_last_verified": {"type": "string"},
                                   "catalog_versions": {"type": "object", "additionalProperties": {"type": "string"}},
                                   "stale": {"type": "boolean"}}},
        "verdict": {"enum": ["APPROVED", "REJECTED"]},
        "totals": {"type": "object", "required": ["skills", "APPROVED", "REJECTED"], "additionalProperties": False,
                   "properties": {k: {"type": "integer", "minimum": 0} for k in ("skills", "APPROVED", "REJECTED")}},
        "skills": {"type": "array", "minItems": 1, "items": {
            "type": "object", "additionalProperties": False,
            "required": ["slug", "name", "verdict", "aggregate_sha256", "verdict_valid_for", "counts", "reasons",
                         "reports"],
            "properties": {
                "slug": {"type": "string"},
                "name": {"type": "string", "description": "Display form: auditlib.sanitize applied."},
                "verdict": {"enum": ["APPROVED", "REJECTED"]},
                "aggregate_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                "verdict_valid_for": {"type": "string", "pattern": "^sha256:[0-9a-f]{64}$"},
                "counts": _COUNTS,
                "reasons": {"type": "integer", "minimum": 0},
                "reports": {"type": "object", "required": ["json", *LANGS], "additionalProperties": False,
                            "properties": {"json": {"type": "string"}, **{lang: _PAIR for lang in LANGS}}},
            }}},
    },
}


# --- escaping ------------------------------------------------------------------------------------

# Line and paragraph separators are not hidden characters for auditlib, but some viewers break lines
# on them, so they are shown as code points as well.
_SEPARATORS = {"\u2028": "[U+2028]", "\u2029": "[U+2029]"}
# Markdown: every character with a meaning in audited text, and the inline ones in our fixed texts.
_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()<>#!|~&$^])")
_MD_FIXED = re.compile(r"([\\`*_\[\]<>|~$&])")
# Anything a renderer could turn into a link: schemes, www hosts, addresses, host and file names,
# and issue references. The [U+XXXX] marks of hidden characters are shown as code as well.
_LINKISH = re.compile(
    r"[A-Za-z][A-Za-z0-9+.\-]*:[^\s]+"
    r"|(?i:www)\.[^\s]+"
    r"|[^\s@]*@[^\s]+"
    r"|(?:[\w\-]+/)*[\w\-]+(?:\.[\w\-]+)*\.[^\W\d_][\w\-]+(?:[/?#][^\s]*|:[^\s]+)?"
    r"|(?:\bGH-|#)\d+"
    r"|\[U\+[0-9A-F]{4,6}\]"
)
# An ordered list marker at the start of a line: up to nine digits, '.' or ')', then a space or the end.
_MD_ORDERED = re.compile(r"\d{1,9}(?=[.)](?:[ \t]|$))")


def as_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def clean(value, limit: int) -> str:
    """Audited text made visible: hidden characters as [U+XXXX], no line breaks, cut to `limit`."""
    text = as_text(value)
    for ch, mark in _SEPARATORS.items():
        text = text.replace(ch, mark)
    return al.sanitize(text, limit)


def h(text: str) -> str:
    return html.escape(text, quote=True)


def md_fixed(text: str) -> str:
    """Our own fixed text: escape what Markdown would read as inline markup."""
    return _MD_FIXED.sub(r"\\\1", text)


def md_code(text: str, table: bool = False) -> str:
    """A code span that cannot end early: its fence is longer than any run of backticks inside.
    In a table cell, pipes are escaped too (GFM splits cells before it reads code spans)."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    body = text.replace("|", "\\|") if table else text
    if body[:1] in ("`", " ") or body[-1:] in ("`", " "):
        body = f" {body} "
    return f"{fence}{body}{fence}"


def _md_plain(text: str, at_start: bool) -> str:
    out = _MD_SPECIAL.sub(r"\\\1", text)
    if at_start:
        if out[:1] in ("-", "+", "="):
            out = "\\" + out
        else:
            marker = _MD_ORDERED.match(text)
            if marker and text[marker.end()] == ".":  # '1. x' would start a list; '1)' is escaped already
                out = out[: marker.end()] + "\\" + out[marker.end():]
    return out


def md_text(text: str, table: bool = False) -> str:
    """Audited free text: Markdown punctuation is escaped, and every part a renderer could turn into a
    link (URL, host, file name, address) becomes a code span."""
    out, pos = [], 0
    for m in _LINKISH.finditer(text):
        out.append(_md_plain(text[pos:m.start()], pos == 0))
        out.append(md_code(m.group(0), table))
        pos = m.end()
    out.append(_md_plain(text[pos:], pos == 0))
    return "".join(out)


def console(text: str) -> str:
    """Messages for the terminal, with hidden and control characters made visible."""
    return "\n".join(al.sanitize(line, 2000) for line in str(text).splitlines())


# --- trusted catalog data ------------------------------------------------------------------------

class Catalogs:
    """The auditor's own catalog files: the only source of catalog names and of links."""

    def __init__(self):
        sources = al.load_catalog_sources()
        self.index = al.load_catalog_index()
        self.catalogs = {c["key"]: c for c in sources.get("catalogs", [])}
        self.runtime = {s["key"]: s for s in sources.get("runtime_sources", [])}
        self._runtime_order = {key.lower(): n for n, key in enumerate(self.runtime)}
        self._runtime_by_lower = {key.lower(): entry for key, entry in self.runtime.items()}

    def entry(self, ref: dict):
        """The catalog-index entry when the reference matches it exactly and its URL is plain HTTPS."""
        key = (ref.get("catalog"), ref.get("id"))
        if not all(isinstance(k, str) for k in key):
            return None
        entry = self.index.get(key)
        if entry and entry.get("url") == ref.get("url") and SAFE_URL.fullmatch(entry.get("url") or ""):
            return entry
        return None

    @staticmethod
    def ordered(keys, known: dict) -> list:
        """Keys in the order of catalog-sources.json, then the unknown ones alphabetically."""
        return [k for k in known if k in keys] + sorted(k for k in keys if k not in known)

    def runtime_source(self, key):
        """The catalog-sources.json runtime source for a key, whatever its letter case ('ghsa', 'GHSA')."""
        return self._runtime_by_lower.get(key.lower()) if isinstance(key, str) else None

    def ordered_sources(self, keys) -> list:
        """Data source keys in the order of catalog-sources.json, then the unknown ones alphabetically."""
        known = [k for k in keys if self.runtime_source(k) is not None]
        known.sort(key=lambda k: (self._runtime_order[k.lower()], k))
        return known + sorted(k for k in keys if self.runtime_source(k) is None)


# --- output primitives ---------------------------------------------------------------------------

class Out:
    """Escaping and building blocks for one language and one output format.

    Inline helpers return text that is already escaped for the format; block helpers take escaped
    content. Labels (fixed texts) are escaped where they are used.
    """

    def __init__(self, lang: str, fmt: str, texts: dict, catalogs: Catalogs):
        self.lang, self.fmt, self.md = lang, fmt, fmt == "md"
        self.texts, self.catalogs = texts, catalogs
        self.sfx = FIELD_SUFFIX[lang]

    # fixed texts
    def t(self, path: str):
        node = self.texts
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                raise al.AuditError(f"assets/i18n/{self.lang}.json has no report.{path}")
            node = node[part]
        return node

    def lit(self, text: str) -> str:
        return md_fixed(text) if self.md else h(text)

    def fill(self, template, values: dict, escape: bool = True) -> str:
        if not isinstance(template, str):
            raise al.AuditError(f"assets/i18n/{self.lang}.json: a text was expected, not {type(template).__name__}")
        out, pos = [], 0
        for m in PLACEHOLDER.finditer(template):
            if m.group(1) not in values:
                raise al.AuditError(f"assets/i18n/{self.lang}.json: no value for {{{m.group(1)}}} in {template!r}")
            literal = template[pos:m.start()]
            out += [self.lit(literal) if escape else literal, values[m.group(1)]]
            pos = m.end()
        out.append(self.lit(template[pos:]) if escape else template[pos:])
        return "".join(out)

    def tr(self, path: str, **values) -> str:
        return self.fill(self.t(path), values)

    def plain(self, path: str, **values) -> str:
        """A fixed text with raw values, for attributes and titles (escape the result)."""
        return self.fill(self.t(path), values, escape=False)

    def plural(self, path: str, n: int, group: bool = False, **values) -> str:
        forms = self.t(path)
        form = "zero" if n == 0 and "zero" in forms else ("one" if n == 1 else "other")
        if form not in forms:
            raise al.AuditError(f"assets/i18n/{self.lang}.json: report.{path} has no '{form}' form")
        return self.fill(forms[form], {"n": self.num(n, group), **values})

    def num(self, n, group: bool = False) -> str:
        if not isinstance(n, int) or isinstance(n, bool):
            return self.text(n, 40)
        return f"{n:,}".replace(",", self.lit(self.t("number_group"))) if group else str(n)

    def join_list(self, parts: list) -> str:
        if len(parts) < 2:
            return "".join(parts)
        return self.lit(self.t("exec.list_sep")).join(parts[:-1]) + self.lit(self.t("exec.list_last")) + parts[-1]

    # values from the report
    def pick(self, obj: dict, base: str):
        value = obj.get(base + self.sfx)
        if value in (None, "") and self.sfx != "_en":
            value = obj.get(base + "_en")
        return value

    def text(self, value, limit: int = TEXT_CHARS, table: bool = False) -> str:
        s = clean(value, limit)
        if not s:
            return self.lit(self.t("empty"))
        return md_text(s, table) if self.md else f"<bdi>{h(s)}</bdi>"

    def code(self, value, limit: int = SHORT_CHARS, table: bool = False) -> str:
        s = clean(value, limit)
        if not s:
            return self.lit(self.t("empty"))
        return md_code(s, table) if self.md else f"<code>{h(s)}</code>"

    def status(self, status) -> str:
        if status not in STATUSES:
            return self.text(status, 40)
        node = self.t(f"status.{status}")
        if self.md:
            return f"{self.lit(node['icon'])} {self.lit(node['label'])}"
        return (f'<span class="badge st-{status}"><span class="icon" aria-hidden="true">{h(node["icon"])}</span> '
                f'{h(node["label"])}</span>')

    def status_plain(self, status) -> str:
        """Icon and label as raw text (escape the result)."""
        if status not in STATUSES:
            return clean(status, 40)
        node = self.t(f"status.{status}")
        return f"{node['icon']} {node['label']}"

    def severity(self, severity) -> str:
        labels = self.t("severity")
        if not isinstance(severity, str) or severity not in labels:
            return self.text(severity, 40)
        return self.lit(labels[severity]) if self.md else f'<span class="sev-{severity}">{h(labels[severity])}</span>'

    def verdict(self, verdict: str, badge: bool = False) -> str:
        node = self.t(f"verdict.{verdict}")
        if self.md:
            return f"{self.lit(node['icon'])} {self.lit(node['label'])}"
        icon = f'<span class="icon" aria-hidden="true">{h(node["icon"])}</span>'
        if badge:
            return f'<span class="badge v-{verdict}">{icon} {h(node["label"])}</span>'
        return f"{icon} <strong>{h(node['label'])}</strong>"

    def yes_no(self, flag) -> str:
        return self.lit(self.t("yes" if flag else "no"))

    def link(self, label: str, href: str, external: bool = False) -> str:
        """href is one of the auditor's own relative file names or a verified catalog URL."""
        if self.md:
            return f"[{label}]({href})"
        rel = ' target="_blank" rel="noopener noreferrer"' if external else ""
        return f'<a href="{h(href)}"{rel}>{label}</a>'

    def strong(self, content: str) -> str:
        return f"**{content}**" if self.md else f"<strong>{content}</strong>"

    # blocks
    def para(self, content: str, cls: str = "") -> str:
        if self.md:
            return content + "\n\n"
        return f'<p class="{cls}">{content}</p>\n' if cls else f"<p>{content}</p>\n"

    def heading(self, level: int, content: str, anchor: str = "") -> str:
        if self.md:
            return f"{'#' * level} {content}\n\n"
        ident = f' id="{anchor}"' if anchor else ""
        return f"<h{level}{ident}>{content}</h{level}>\n"

    def items(self, entries: list, ordered: bool = False, cls: str = "") -> str:
        if self.md:
            lines = []
            for i, entry in enumerate(entries, 1):
                marker = f"{i}. " if ordered else "- "
                lines.append(marker + entry.replace("\n", "\n" + " " * len(marker)))
            return "\n".join(lines) + "\n\n"
        tag = "ol" if ordered else "ul"
        attr = f' class="{cls}"' if cls else ""
        return f"<{tag}{attr}>\n" + "".join(f"<li>{e}</li>\n" for e in entries) + f"</{tag}>\n"

    def facts(self, pairs: list) -> str:
        if self.md:
            return "\n".join(f"- **{self.lit(label)}:** {value}" for label, value in pairs) + "\n\n"
        rows = "".join(f"<dt>{h(label)}</dt><dd>{value}</dd>\n" for label, value in pairs)
        return f'<dl class="facts">\n{rows}</dl>\n'

    def card(self, head: str, pairs: list) -> str:
        """One entry of a list: a first line, then labelled values (for findings)."""
        if self.md:
            return "\n".join([head] + [f"- **{self.lit(label)}:** {value}" for label, value in pairs])
        rows = "".join(f"<dt>{h(label)}</dt><dd>{value}</dd>" for label, value in pairs)
        return f'<p class="card-head">{head}</p>' + (f'<dl class="facts">{rows}</dl>' if rows else "")

    def table(self, caption: str, label: str, headers: list, rows: list, cls: str = "") -> str:
        """caption: escaped content; label: plain text for screen readers; headers: fixed texts;
        rows: escaped cells, the first cell of each row is its header."""
        if self.md:
            out = [f"**{caption}**", "", "| " + " | ".join(self.lit(x) for x in headers) + " |",
                   "|" + "|".join("---" for _ in headers) + "|"]
            out += ["| " + " | ".join(cell or " " for cell in row) + " |" for row in rows]
            return "\n".join(out) + "\n\n"
        attr = f' class="{cls}"' if cls else ""
        head = "".join(f'<th scope="col">{h(x)}</th>' for x in headers)
        body = "".join(f'<tr><th scope="row">{row[0]}</th>' + "".join(f"<td>{c}</td>" for c in row[1:]) + "</tr>\n"
                       for row in rows)
        return (f'<div class="scroll" role="region" tabindex="0" aria-label="{h(clean(label, SHORT_CHARS))}">\n'
                f"<table{attr}>\n<caption>{caption}</caption>\n<thead><tr>{head}</tr></thead>\n"
                f"<tbody>\n{body}</tbody>\n</table>\n</div>\n")

    def details(self, summary: str, body: str, anchor: str, summary_plain: str) -> str:
        """A collapsed block. summary: content escaped for HTML; summary_plain: the same as raw text.
        In Markdown the <summary> line sits inside an HTML block, so it is HTML-escaped, not Markdown."""
        if self.md:
            return (f'<details id="{anchor}">\n<summary>{h(summary_plain)}</summary>\n\n{body}\n\n'
                    "</details>\n\n")
        return (f'<details id="{anchor}">\n<summary>{summary}</summary>\n'
                f'<div class="details-body">\n{body}</div>\n</details>\n')



# --- report helpers ------------------------------------------------------------------------------

def check_anchor(item: dict, idx: int) -> str:
    cid = item.get("check_id")
    return f"check-{cid}" if isinstance(cid, str) and CHECK_ID.fullmatch(cid) else f"check-{idx + 1}"


def category_anchor(category, idx: int) -> str:
    return f"cat-{category}" if isinstance(category, str) and CATEGORY.fullmatch(category) else f"cat-{idx + 1}"


def check_ref(o: Out, item: dict, idx: int, table: bool = False) -> str:
    label = o.text(item["check_id"], 40, table)
    return label if o.md else f'<a href="#{check_anchor(item, idx)}">{label}</a>'


def categories(checklist: list) -> list:
    """(category, [(index, item)]) in order of first appearance, items in check order."""
    groups = {}
    for idx, item in enumerate(checklist):
        groups.setdefault(item["category"], []).append((idx, item))
    return list(groups.items())


def finding_location(f: dict) -> str:
    if not f.get("file"):
        return ""
    line = f.get("line")
    ok = isinstance(line, int) and not isinstance(line, bool) and line > 0
    return f"{as_text(f['file'])}:{line}" if ok else as_text(f["file"])


def finding_severity(f: dict, item: dict):
    for key in ("effective_severity", "severity", "severity_override"):
        if f.get(key):
            return f[key]
    return item.get("severity")


def problem_findings(item: dict) -> list:
    """Findings that are not a pass, worst status first (the order is otherwise kept)."""
    found = [f for f in item["findings"] if f.get("status") in PROBLEM_STATUSES]
    return sorted(found, key=lambda f: -al.STATUS_RANK[f["status"]])


def locations(findings: list) -> list:
    seen, out = set(), []
    for f in findings:
        loc = finding_location(f)
        if loc and loc not in seen:
            seen.add(loc)
            out.append(loc)
    return out


def catalog_ids(o: Out, references: list) -> str:
    out = []
    for ref in references:
        cat, rid = as_text(ref.get("catalog")), as_text(ref.get("id"))
        out.append(o.code(rid if rid.startswith(cat + "-") else f"{cat} {rid}", 80))
    return ", ".join(out)


def display_time(value) -> str:
    m = ISO_TIME.fullmatch(value) if isinstance(value, str) else None
    if not m:
        return as_text(value)
    zone = "UTC" if m.group(3) in ("Z", "+00:00") else m.group(3)
    return f"{m.group(1)} {m.group(2)} {zone}"


def short_hash(valid_for: str) -> str:
    return valid_for[:19] + "…" if len(valid_for) > 19 else valid_for


def catalog_versions(o: Out, versions: dict) -> str:
    keys = o.catalogs.ordered(list(versions), o.catalogs.catalogs)
    return " · ".join(f"{o.text(k, 40)} {o.text(versions[k], 40)}" for k in keys) or o.lit(o.t("empty"))


def source_line(o: Out, src: dict) -> str:
    parts, kinds = [], o.t("source_kind")
    kind = src.get("kind")
    if isinstance(kind, str) and kind in kinds:
        parts.append(o.lit(kinds[kind]))
    elif kind:
        parts.append(o.text(kind, 40))
    if src.get("value"):
        parts.append(o.code(src["value"], PATH_CHARS))
    for key in ("commit", "subpath", "archive_sha256"):
        if src.get(key):
            parts.append(f"{o.lit(o.t('source.' + key))} {o.code(src[key], 120)}")
    return " · ".join(parts) or o.lit(o.t("empty"))


def invalid_reason_text(o: Out, reason):
    if not isinstance(reason, dict):
        return reason
    short = "en" if o.lang == "en" else "pt"
    for key in (short, "message" + o.sfx, "en", "message_en", "code"):
        if reason.get(key):
            return reason[key]
    return reason


def kind_label(o: Out, kind) -> str:
    kinds = o.t("kind")
    return o.lit(kinds[kind]) if isinstance(kind, str) and kind in kinds else o.text(kind, 40, table=True)


def context_label(o: Out, context) -> str:
    contexts = o.t("context")
    return o.lit(contexts[context]) if isinstance(context, str) and context in contexts else o.text(context, 40)


def data_value(o: Out, value) -> str:
    if isinstance(value, bool):
        return o.yes_no(value)
    if isinstance(value, (int, float)):
        return o.code(json.dumps(value), 40)
    if isinstance(value, list):
        return ", ".join(data_value(o, v) for v in value) or o.lit(o.t("empty"))
    return o.code(value, SHORT_CHARS)


def data_line(o: Out, data: dict) -> str:
    labels = o.t("data_keys")
    keys = [k for k in DATA_ORDER if k in data] + sorted(k for k in data if k not in DATA_ORDER)
    parts = []
    for key in keys:
        label = o.lit(labels[key]) if key in labels else o.code(key, 60)
        parts.append(f"{label}: {data_value(o, data[key])}")
    return " · ".join(parts)


_SOURCE_STATE = re.compile(r"([a-z_]{2,30})(?:(:?) +(.+))?")


def source_result(o: Out, value) -> str:
    """What a data source answered: a known state word ('ok', 'unreachable', 'not_needed', 'skipped') in
    the report's language, then any detail as text ('ok (catalogVersion ...)', 'unreachable: timeout');
    anything else is shown as text."""
    text = clean(value, SHORT_CHARS)
    words = o.t("source_state")
    m = _SOURCE_STATE.fullmatch(text)
    if not m or m.group(1) not in words:
        return o.text(text, SHORT_CHARS, table=True)
    out = o.lit(words[m.group(1)])
    if m.group(3):
        out += o.lit(m.group(2)) + " " + o.text(m.group(3), SHORT_CHARS, table=True)
    return out


def reference_line(o: Out, ref: dict) -> str:
    entry = o.catalogs.entry(ref)
    if entry:
        cat, rid = entry["catalog"], entry["id"]
        label = o.lit(f"{rid if rid.startswith(cat + '-') else cat + ' ' + rid} · {entry['name']}")
        line = o.link(label, entry["url"], external=True)
        verification = entry.get("verification")
        if verification and verification != "verified":
            words = o.t("verification")
            value = o.lit(words[verification]) if verification in words else o.code(verification, 40)
            line += " " + o.lit("(") + o.tr("technical.verification", value=value) + o.lit(")")
        return line
    label = o.text(f"{as_text(ref.get('catalog'))} {as_text(ref.get('id'))} · {as_text(ref.get('name'))}", SHORT_CHARS)
    url = (" " + o.code(ref.get("url"), PATH_CHARS)) if ref.get("url") else ""
    return f"{label}{url} {o.lit('(')}{o.tr('technical.untrusted_reference')}{o.lit(')')}"


# --- report sections -----------------------------------------------------------------------------

def block_verdict(o: Out, r: dict) -> str:
    skill, label = r["skill"], o.verdict(r["verdict"])
    pairs = [
        (o.t("facts.skill"), o.code(skill["name"], NAME_CHARS)),
        (o.t("facts.date"), o.text(display_time(r["generated_at"]), 60)),
        (o.t("facts.auditor_version"), o.text(r["auditor"]["version"], 40)),
        (o.t("facts.checks_version"), o.text(r["catalog"]["checks_version"], 40)),
        (o.t("facts.catalog_versions"), catalog_versions(o, r["catalog"]["catalog_versions"])),
        (o.t("facts.hash"), o.code(r["verdict_valid_for"], 80)),
        (o.t("facts.source"), source_line(o, skill["source"])),
    ]
    return (o.para(o.strong(label) if o.md else label, "verdict-label") + o.facts(pairs)
            + o.para(o.strong(o.tr("verdict.validity")) if o.md else o.tr("verdict.validity"), "validity"))


def block_summary(o: Out, r: dict) -> str:
    totals, plan = r["summary"]["totals"], r["remediation_plan"]
    name = o.code(r["skill"]["name"], NAME_CHARS)
    rejected = r["verdict"] == "REJECTED"
    required = sum(1 for p in plan if p["required"])
    recommended = len(plan) - required
    lines = [o.plural("exec.rejected", len(r["reasons"]), name=name) if rejected else o.tr("exec.approved", name=name)]
    parts = [o.plural(f"exec.count.{s}", totals[s]) for s in STATUSES if totals[s]]
    lines.append(o.plural("exec.counts", sum(totals.values()), list=o.join_list(parts)))
    if rejected:
        shown = r["reasons"][:TOP_REASONS]
        listed = "; ".join(o.text(clean(o.pick(x, "message"), TEXT_CHARS).rstrip("."), TEXT_CHARS) for x in shown)
        if len(r["reasons"]) > TOP_REASONS:
            listed += "; " + o.plural("exec.more_reasons", len(r["reasons"]) - TOP_REASONS)
        lines.append(o.plural("exec.top_reasons", len(shown), list=listed))
        rest = o.plural("exec.recommended_rest", recommended)
        if required:
            lines.append(o.tr("exec.fix_rejected", required=o.plural("exec.required_items", required), recommended=rest))
        else:
            lines.append(o.tr("exec.fix_rejected_reasons", section=o.lit(o.t("sections.rejection")), recommended=rest))
    else:
        line = o.plural("exec.attention", totals["ATTENTION"])
        if totals["INCONCLUSIVE"]:
            line += " " + o.plural("exec.inconclusive_nonblocking", totals["INCONCLUSIVE"])
        lines.append(line)
        lines.append(o.plural("exec.fix_approved", recommended))
    lines.append(o.tr("exec.validity", hash=o.code(short_hash(r["verdict_valid_for"]), 40)))
    return o.items(lines, cls="exec")


def evidence_cell(o: Out, item: dict) -> str:
    """What supports the result: where it was found and an excerpt, the reason, or the justification."""
    status = item["status"]
    if status in ("PASS", "NOT_APPLICABLE"):
        why = o.pick(item, "justification")
        if why:
            return o.text(why, TEXT_CHARS, table=True)
        return o.lit(o.t("checklist.no_occurrence" if status == "PASS" else "checklist.no_justification"))
    problems = problem_findings(item)
    parts, locs = [], locations(problems)
    if locs:
        cell = ", ".join(o.code(loc, PATH_CHARS, table=True) for loc in locs[:MAX_LOCATIONS])
        if len(locs) > MAX_LOCATIONS:
            cell += " " + o.plural("checklist.more_locations", len(locs) - MAX_LOCATIONS)
        parts.append(cell)
    quoted = next((f["evidence"] for f in problems if f.get("evidence")), None)
    detail = next((o.pick(f, "detail") for f in problems if o.pick(f, "detail")), None)
    if quoted:
        parts.append(o.code(quoted, EXCERPT_CHARS, table=True))
    elif detail:
        parts.append(o.text(detail, TEXT_CHARS, table=True))
    return " · ".join(parts) if parts else o.lit(o.t("checklist.no_location"))


def question_cell(o: Out, item: dict, idx: int) -> str:
    """The plain question; in HTML it also leads to the check's technical details."""
    question = o.text(o.pick(item, "question"), TEXT_CHARS, table=True)
    return question if o.md else f'<a href="#{check_anchor(item, idx)}">{question}</a>'


def block_checklist(o: Out, r: dict) -> str:
    totals = r["summary"]["totals"]
    out = [o.para(o.tr("checklist.intro"))]
    rows = [[o.status(s), o.num(totals[s])] for s in STATUSES]
    rows.append([o.lit(o.t("checklist.total")), o.num(sum(totals.values()))])
    caption = o.t("checklist.overall_caption")
    out.append(o.table(o.lit(caption), caption, [o.t("checklist.col_result"), o.t("checklist.col_count")], rows,
                       "counts"))
    headers = [o.t(f"checklist.{c}") for c in ("col_question", "col_status", "col_evidence")]
    for cidx, (category, members) in enumerate(categories(r["checklist"])):
        title = clean(o.pick(members[0][1], "category_title") or category, SHORT_CHARS)
        out.append(o.heading(3, o.text(title, SHORT_CHARS), category_anchor(category, cidx)))
        counts = r["summary"]["by_category"].get(category) or {}
        parts = [f"{o.status(s)}: {o.num(counts.get(s, 0))}" for s in STATUSES if counts.get(s)]
        out.append(o.para(o.plural("checklist.category_count", len(members)) + ": " + " · ".join(parts),
                          "cat-counts"))
        rows = [[question_cell(o, item, idx), o.status(item["status"]), evidence_cell(o, item)]
                for idx, item in members]
        out.append(o.table(o.tr("checklist.category_caption", category=o.text(title, SHORT_CHARS)),
                           o.plain("checklist.category_caption", category=title), headers, rows))
    return "".join(out)


def failure_card(o: Out, idx: int, item: dict, f: dict) -> str:
    loc = finding_location(f)
    where = o.code(loc, PATH_CHARS) if loc else o.lit(o.t("rejection.no_location"))
    head = " · ".join([check_ref(o, item, idx), o.severity(finding_severity(f, item)), where])
    pairs = [(o.t("rejection.risk"), o.text(o.pick(item, "title"), SHORT_CHARS) + o.lit(": ")
              + o.text(o.pick(item, "question"), TEXT_CHARS))]
    if item["references"]:
        pairs.append((o.t("rejection.catalog_ids"), catalog_ids(o, item["references"])))
    if f.get("evidence"):
        pairs.append((o.t("rejection.evidence"), o.code(f["evidence"], EXCERPT_CHARS)))
    detail = o.pick(f, "detail")
    if detail:
        pairs.append((o.t("rejection.detail"), o.text(detail, TEXT_CHARS)))
    return o.card(head, pairs)


def block_rejection(o: Out, r: dict) -> str:
    if r["verdict"] != "REJECTED":
        return o.para(o.tr("rejection.none"))
    body = [o.para(o.tr("rejection.intro")), o.heading(3, o.lit(o.t("rejection.reasons_title"))),
            o.items([o.text(o.pick(x, "message"), TEXT_CHARS) for x in r["reasons"]], ordered=True),
            o.heading(3, o.lit(o.t("rejection.findings_title")))]
    cited = {x["check_id"] for x in r["reasons"] if isinstance(x.get("check_id"), str)}
    cards = [failure_card(o, idx, item, f)
             for idx, item in enumerate(r["checklist"]) if item["status"] == "FAIL" or item["check_id"] in cited
             for f in item["findings"] if f.get("status") == "FAIL"]
    body.append(o.items(cards, cls="cards") if cards else o.para(o.tr("rejection.no_findings")))
    return "".join(body)


def plan_row(o: Out, p: dict, by_id: dict) -> list:
    check = o.text(p["check_id"], 40, table=True)
    if p["check_id"] in by_id:
        idx, item = by_id[p["check_id"]]
        check = check_ref(o, item, idx, table=True) + " · " + o.text(o.pick(item, "title"), SHORT_CHARS, table=True)
    action = o.text(o.pick(p, "action"), TEXT_CHARS, table=True)
    if p.get("fixed_version"):
        action += " " + o.tr("remediation.fixed_version", version=o.code(p["fixed_version"], 80, table=True))
    where = p["where"]
    cell = ", ".join(o.code(w, PATH_CHARS, table=True) for w in where[:MAX_WHERE])
    if len(where) > MAX_WHERE:
        cell += " " + o.plural("remediation.more_where", len(where) - MAX_WHERE)
    return [o.num(p["priority"]), check, o.severity(p["severity"]), action,
            cell or o.lit(o.t("remediation.no_location"))]


def block_remediation(o: Out, r: dict) -> str:
    rejected = r["verdict"] == "REJECTED"
    by_id = {item["check_id"]: (idx, item) for idx, item in enumerate(r["checklist"])}
    plan = [p for _, p in sorted(enumerate(r["remediation_plan"]), key=lambda e: (e[1]["priority"], e[0]))]
    headers = [o.t(f"remediation.{c}") for c in ("col_priority", "col_check", "col_severity", "col_action", "col_where")]
    out = [o.para(o.tr("remediation.intro_rejected" if rejected else "remediation.intro_approved"))]
    for required, kind in ((True, "required"), (False, "recommended")):
        chosen = [p for p in plan if p["required"] is required]
        out.append(o.heading(3, o.lit(o.t(f"remediation.{kind}_title")), f"remediation-{kind}"))
        if not chosen:
            out.append(o.para(o.lit(o.t(f"remediation.none_{kind}"))))
            continue
        caption = o.t(f"remediation.{kind}_caption")
        out.append(o.table(o.lit(caption), caption, headers, [plan_row(o, p, by_id) for p in chosen]))
    return "".join(out)


def block_criteria(o: Out, r: dict) -> str:
    cat, pol, stages = r["catalog"], r["policy"], r["stages"]
    out = [o.para(o.tr("criteria.intro")), o.heading(3, o.lit(o.t("criteria.catalogs_title")))]
    versions = cat["catalog_versions"]
    rows = []
    for key in o.catalogs.ordered(list(versions), o.catalogs.catalogs):
        known = o.catalogs.catalogs.get(key)
        name = o.lit(known["name"]) if known and isinstance(known.get("name"), str) else o.text(key, 60, table=True)
        rows.append([name, o.code(key, 40, table=True), o.text(versions[key], 60, table=True)])
    caption = o.t("criteria.catalogs_caption")
    headers = [o.t("criteria.col_catalog"), o.t("criteria.col_key"), o.t("criteria.col_version")]
    out.append(o.table(o.lit(caption), caption, headers, rows))
    out.append(o.para(o.tr("criteria.sources_verified", date=o.text(cat["sources_last_verified"], 40))))
    if cat.get("stale"):
        out.append(o.para(o.tr("criteria.stale"), "warn"))
    out.append(o.heading(3, o.lit(o.t("criteria.checks_title"))))
    out.append(o.facts([(o.t("criteria.checks_version"), o.text(cat["checks_version"], 40)),
                        (o.t("criteria.active_checks"), o.num(cat["active_checks"]))]))
    out.append(o.heading(3, o.lit(o.t("criteria.policy_title"))))
    overrides = ", ".join(o.code(x, PATH_CHARS) for x in pol["overrides"]) or o.lit(o.t("criteria.no_overrides"))
    out.append(o.facts([(o.t("criteria.policy_version"), o.text(pol["version"], 40)),
                        (o.t("criteria.policy_hash"), o.code(pol["sha256"], 80)),
                        (o.t("criteria.policy_overrides"), overrides)]))
    out.append(o.heading(3, o.lit(o.t("criteria.stages_title"))))
    rows = [[o.lit(o.t(f"stage.{s}")), o.lit(o.t(f"stage_state.{stages.get(s, 'unknown')}"))] for s in STAGES]
    caption = o.t("criteria.stages_caption")
    out.append(o.table(o.lit(caption), caption, [o.t("criteria.col_stage"), o.t("criteria.col_state")], rows))
    out.append(o.heading(3, o.lit(o.t("criteria.sources_title"))))
    sources = r.get("sources") or {}
    if not sources:
        return "".join(out) + o.para(o.lit(o.t("criteria.no_sources")))
    rows = []
    for key in o.catalogs.ordered_sources(list(sources)):
        known = o.catalogs.runtime_source(key)
        name = o.code(key, 40, table=True)
        if known and isinstance(known.get("name"), str):
            name = f"{o.lit(known['name'])} {o.lit('(')}{name}{o.lit(')')}"
        rows.append([name, source_result(o, sources[key])])
    caption = o.t("criteria.sources_caption")
    out.append(o.table(o.lit(caption), caption, [o.t("criteria.col_source"), o.t("criteria.col_source_result")], rows))
    return "".join(out)


def block_scope(o: Out) -> str:
    entries = o.t("scope.items")
    if not isinstance(entries, list) or not all(isinstance(x, str) for x in entries):
        raise al.AuditError(f"assets/i18n/{o.lang}.json: report.scope.items must be a list of texts")
    return o.items([o.lit(x) for x in entries])


def block_inventory(o: Out, r: dict) -> str:
    skill = r["skill"]
    out = [o.para(o.tr("inventory.intro")), o.heading(3, o.lit(o.t("inventory.declared_title")))]
    description = skill.get("description")
    pairs = [(o.t("inventory.name"), o.code(skill["name"], NAME_CHARS)),
             (o.t("inventory.description"),
              o.text(description, TEXT_CHARS) if description else o.lit(o.t("inventory.no_description"))),
             (o.t("inventory.valid"), o.yes_no(skill["valid"]))]
    reasons = skill.get("invalid_reasons") or []
    if reasons:
        pairs.append((o.t("inventory.invalid_reasons"),
                      "; ".join(o.text(invalid_reason_text(o, x), TEXT_CHARS) for x in reasons)))
    pairs += [(o.t("inventory.files"), o.num(skill["file_count"], group=True)),
              (o.t("inventory.total_size"), o.plural("inventory.bytes", skill["total_bytes"], group=True))]
    out += [o.facts(pairs), o.para(o.tr("inventory.declared_note"), "note"),
            o.heading(3, o.lit(o.t("inventory.files_title")))]
    if not r["inventory"]:
        return "".join(out) + o.para(o.lit(o.t("inventory.empty")))
    rows = [[o.code(f["path"], PATH_CHARS, table=True), o.plural("inventory.bytes", f["size"], group=True),
             kind_label(o, f["kind"]), o.code(f["sha256"], 80, table=True)] for f in r["inventory"]]
    caption = o.t("inventory.files_caption")
    headers = [o.t(f"inventory.{c}") for c in ("col_path", "col_size", "col_kind", "col_sha256")]
    out.append(o.table(o.lit(caption), caption, headers, rows))
    return "".join(out)


def finding_card(o: Out, item: dict, f: dict) -> str:
    head = [o.status(f.get("status"))]
    if f.get("status") in ("FAIL", "ATTENTION"):
        head.append(o.severity(finding_severity(f, item)))
    loc = finding_location(f)
    head.append(o.code(loc, PATH_CHARS) if loc else o.lit(o.t("rejection.no_location")))
    pairs = [(o.t("technical.detector"), o.code(f.get("detector"), 80))]
    if f.get("context"):
        pairs.append((o.t("technical.context"), context_label(o, f["context"])))
    if f.get("evidence"):
        pairs.append((o.t("technical.evidence"), o.code(f["evidence"], EVIDENCE_CHARS)))
    for base in ("detail", "justification"):
        value = o.pick(f, base)
        if value:
            pairs.append((o.t(f"technical.{base}"), o.text(value, TEXT_CHARS)))
    if isinstance(f.get("data"), dict) and f["data"]:
        pairs.append((o.t("technical.data"), data_line(o, f["data"])))
    return o.card(" · ".join(head), pairs)


def block_technical(o: Out, r: dict) -> str:
    out = [o.para(o.tr("technical.intro"))]
    for idx, item in enumerate(r["checklist"]):
        summary = " · ".join([o.status(item["status"]), o.text(item["check_id"], 40),
                              o.text(o.pick(item, "title"), SHORT_CHARS)])
        summary_plain = " · ".join([o.status_plain(item["status"]), clean(item["check_id"], 40),
                                    clean(o.pick(item, "title"), SHORT_CHARS) or o.t("empty")])
        detectors = ", ".join(o.code(d, 80) for d in item["detectors"]) or o.lit(o.t("empty"))
        body = [o.facts([(o.t("technical.category"), o.text(o.pick(item, "category_title") or item["category"], SHORT_CHARS)),
                         (o.t("technical.severity"), o.severity(item["severity"])),
                         (o.t("technical.blocking"), o.yes_no(item["blocking"])),
                         (o.t("technical.detectors"), detectors)])]
        refs = [reference_line(o, ref) for ref in item["references"]]
        body.append(o.para(o.strong(o.lit(o.t("technical.references")))))
        body.append(o.items(refs) if refs else o.para(o.lit(o.t("technical.no_references"))))
        why = o.pick(item, "justification")
        if why:
            body.append(o.para(o.strong(o.lit(o.t("technical.justification") + ":")) + " " + o.text(why)))
        body.append(o.para(o.strong(o.lit(o.t("technical.remediation") + ":")) + " "
                           + o.text(o.pick(item, "remediation"))))
        body.append(o.para(o.strong(o.lit(o.t("technical.findings")))))
        cards = [finding_card(o, item, f) for f in item["findings"]]
        body.append(o.items(cards, cls="cards") if cards else o.para(o.lit(o.t("technical.no_findings"))))
        out.append(o.details(summary, "".join(body), check_anchor(item, idx), summary_plain))
    return "".join(out)


# --- pages ---------------------------------------------------------------------------------------

_TEMPLATE_TEXT = {}


def fill_template(name: str, slots: dict) -> str:
    if name not in _TEMPLATE_TEXT:
        _TEMPLATE_TEXT[name] = (TEMPLATES / name).read_text(encoding="utf-8")
    text = _TEMPLATE_TEXT[name]
    wanted = set(SLOT.findall(text))
    if wanted != set(slots):
        raise al.AuditError(f"assets/templates/{name}: placeholders {sorted(wanted ^ set(slots))} do not match "
                            "render_reports.py")
    page = SLOT.sub(lambda m: slots[m.group(1)], text)  # one pass: inserted values are never re-read
    if name.endswith(".md.tmpl"):
        page = re.sub(r"\n{3,}", "\n\n", page).strip("\n")
    return page.rstrip("\n") + "\n"


def nav_block(o: Out, base: str) -> str:
    names = o.t("language")
    if o.md:
        here = [f"{o.lit(names[lang])} {o.lit(o.t('nav.current'))}" if lang == o.lang
                else o.link(o.lit(names[lang]), f"{base}.{lang}.md") for lang in LANGS]
        other = [o.link(o.lit(names[lang]), f"{base}.{lang}.html") for lang in LANGS]
        return (f"**{o.lit(o.t('nav.read_in'))}:** " + " · ".join(here)
                + f" · **{o.lit(o.t('nav.html'))}:** " + " · ".join(other))
    pages = [f'<a href="{base}.{lang}.html" hreflang="{lang}" lang="{lang}"'
             + (' aria-current="page"' if lang == o.lang else "") + f">{h(names[lang])}</a>" for lang in LANGS]
    texts = [f'<a href="{base}.{lang}.md" hreflang="{lang}" lang="{lang}" type="text/markdown">{h(names[lang])}</a>'
             for lang in LANGS]
    return (f"<ul>\n<li>{h(o.t('nav.read_in'))}: {' · '.join(pages)}</li>\n"
            f"<li>{h(o.t('nav.markdown'))}: {' · '.join(texts)}</li>\n</ul>")


def render_report_page(o: Out, r: dict) -> str:
    rejected = r["verdict"] == "REJECTED"
    heads = {k: o.lit(o.t(f"sections.{k}")) for k in SECTIONS if k not in ("rejection", "remediation")}
    heads["rejection"] = o.lit(o.t("sections.rejection" if rejected else "sections.rejection_approved"))
    heads["remediation"] = o.lit(o.t("sections.remediation_rejected" if rejected else "sections.remediation_approved"))
    slots = {
        "title": o.tr("doc_title_skill", name=o.code(r["skill"]["name"], NAME_CHARS)),
        "nav": nav_block(o, "report"),
        **{f"h_{k}": v for k, v in heads.items()},
        "verdict_block": block_verdict(o, r),
        "summary_block": block_summary(o, r),
        "checklist_block": block_checklist(o, r),
        "rejection_block": block_rejection(o, r),
        "remediation_block": block_remediation(o, r),
        "criteria_block": block_criteria(o, r),
        "scope_block": block_scope(o),
        "inventory_block": block_inventory(o, r),
        "technical_block": block_technical(o, r),
        "footer": o.tr("footer", version=o.lit(al.VERSION)),
    }
    if o.md:
        return fill_template("report.md.tmpl", slots)
    toc = "<ol>\n" + "".join(f'<li><a href="#{k}">{heads[k]}</a></li>\n' for k in SECTIONS) + "</ol>"
    title = o.plain("page_title", verdict=o.t(f"verdict.{r['verdict']}.label"), name=clean(r["skill"]["name"], 80))
    slots.update({"lang": o.lang, "page_title": h(title), "nav_label": h(o.t("nav.label")),
                  "toc_label": h(o.t("nav.contents")), "toc": toc, "verdict": r["verdict"]})
    return fill_template("report.html.tmpl", slots)


def render_report(report: dict, texts: dict, catalogs: Catalogs) -> dict:
    return {(lang, fmt): render_report_page(Out(lang, fmt, texts[lang], catalogs), report)
            for lang in LANGS for fmt in FORMATS}


def quote_path(rel: str) -> str:
    return "/".join(quote(part, safe="") for part in rel.split("/"))


def render_summary_page(o: Out, summary: dict) -> str:
    verdict, totals = summary["verdict"], summary["totals"]
    icon, line = o.t(f"verdict.{verdict}.icon"), o.tr(f"run.overall.{verdict}")
    verdict_line = (f"**{o.lit(icon)} {line}**" if o.md
                    else f'<span class="icon" aria-hidden="true">{h(icon)}</span> {line}')
    counts = o.join_list([o.plural("run.approved", totals["APPROVED"]), o.plural("run.rejected", totals["REJECTED"])])
    cat = summary["catalog"]
    overall = o.para(o.plural("run.intro", totals["skills"], list=counts)) + o.facts([
        (o.t("run.date"), o.text(display_time(summary["generated_at"]), 60)),
        (o.t("facts.auditor_version"), o.text(summary["auditor"]["version"], 40)),
        (o.t("facts.checks_version"), o.text(cat["checks_version"], 40)),
        (o.t("facts.catalog_versions"), catalog_versions(o, cat["catalog_versions"])),
    ])
    if cat.get("stale"):
        overall += o.para(o.tr("criteria.stale"), "warn")
    headers = [o.t("run.col_skill"), o.t("run.col_verdict")]
    headers += [f"{o.t(f'status.{s}.icon')} {o.t(f'status.{s}.label')}" for s in STATUSES]
    headers += [o.t("run.col_hash"), o.t("run.col_reports")]
    rows = []
    for skill in summary["skills"]:
        reports = skill["reports"][o.lang]
        first, second = ("md", "html") if o.md else ("html", "md")
        links = " · ".join(o.link(o.lit(o.t(f"nav.{'markdown' if fmt == 'md' else 'html'}")), quote_path(reports[fmt]))
                           for fmt in (first, second))
        rows.append([o.code(skill["name"], NAME_CHARS, table=True), o.verdict(skill["verdict"], badge=True)]
                    + [o.num(skill["counts"][s]) for s in STATUSES]
                    + [o.code(short_hash(skill["verdict_valid_for"]), 40, table=True), links])
    caption = o.t("run.results_caption")
    results = (o.table(o.lit(caption), caption, headers, rows) + o.para(o.tr("run.validity"), "note")
               + o.para(o.tr("run.scope"), "note"))
    slots = {"title": o.lit(o.t("run.title")), "nav": nav_block(o, "summary"), "verdict_line": verdict_line,
             "overall_block": overall, "h_results": o.lit(o.t("run.results_title")), "results_block": results,
             "footer": o.tr("run.footer", version=o.lit(al.VERSION))}
    if o.md:
        return fill_template("summary.md.tmpl", slots)
    title = o.plain("run.page_title", verdict=o.t(f"verdict.{verdict}.icon"))
    slots.update({"lang": o.lang, "page_title": h(title), "nav_label": h(o.t("nav.label")), "verdict": verdict})
    return fill_template("summary.html.tmpl", slots)


# --- loading, checking and writing ---------------------------------------------------------------

def consistency_errors(r: dict) -> list:
    """Contradictions a schema cannot express. A report with any of them is not rendered."""
    errors, skill, checklist = [], r["skill"], r["checklist"]
    if r["verdict_valid_for"] != f"sha256:{skill['aggregate_sha256']}":
        errors.append("verdict_valid_for is not sha256:<skill.aggregate_sha256>")
    ids = [item["check_id"] for item in checklist]
    duplicates = sorted({cid for cid in ids if ids.count(cid) > 1})
    if duplicates:
        errors.append(f"checklist repeats check ids: {', '.join(duplicates)}")
    if len(ids) != r["catalog"]["active_checks"]:
        errors.append(f"checklist has {len(ids)} checks, catalog.active_checks says {r['catalog']['active_checks']}")
    totals, by_category = {s: 0 for s in STATUSES}, {}
    for item in checklist:
        totals[item["status"]] += 1
        by_category.setdefault(item["category"], {s: 0 for s in STATUSES})[item["status"]] += 1
    if totals != r["summary"]["totals"]:
        errors.append("summary.totals does not match the statuses in checklist")
    if by_category != r["summary"]["by_category"]:
        errors.append("summary.by_category does not match the statuses in checklist")
    if r["verdict"] == "REJECTED" and not r["reasons"]:
        errors.append("verdict is REJECTED but reasons is empty")
    if r["verdict"] == "APPROVED":
        failed = [item["check_id"] for item in checklist if item["status"] == "FAIL"]
        if r["reasons"]:
            errors.append("verdict is APPROVED but reasons is not empty")
        if not skill["valid"]:
            errors.append("verdict is APPROVED but skill.valid is false")
        if failed:
            errors.append(f"verdict is APPROVED but these checks failed: {', '.join(failed)}")
        if any(p["required"] for p in r["remediation_plan"]):
            errors.append("verdict is APPROVED but remediation_plan has required items")
    return errors


def load_report(path: Path) -> dict:
    report = al.load_json(path)
    al.validate_or_raise(report, "report.schema.json", str(path))
    errors = consistency_errors(report)
    if errors:
        raise al.AuditError(f"{path} is not consistent, so it is not rendered:\n  " + "\n  ".join(errors))
    return report


def load_texts(lang: str) -> dict:
    texts = al.load_i18n(lang).get("report")
    if not isinstance(texts, dict):
        raise al.AuditError(f"assets/i18n/{lang}.json has no 'report' namespace")
    return texts


def build_summary(items: list, now: str) -> dict:
    """summary.json from (slug, report) pairs, sorted by slug."""
    def versions(r):
        c = r["catalog"]
        return (r["auditor"]["name"], r["auditor"]["version"], c["checks_version"], c["sources_last_verified"],
                json.dumps(c["catalog_versions"], sort_keys=True))

    first = items[0][1]
    if any(versions(r) != versions(first) for _, r in items):
        raise al.AuditError("the reports of this run were decided with different auditor or catalogue versions; "
                            "decide them again with one version")
    skills = []
    for slug, r in items:
        base = f"skills/{slug}"
        skills.append({
            "slug": slug, "name": clean(r["skill"]["name"], NAME_CHARS), "verdict": r["verdict"],
            "aggregate_sha256": r["skill"]["aggregate_sha256"], "verdict_valid_for": r["verdict_valid_for"],
            "counts": {s: r["summary"]["totals"][s] for s in STATUSES}, "reasons": len(r["reasons"]),
            "reports": {"json": f"{base}/report.json",
                        **{lang: {fmt: f"{base}/report.{lang}.{fmt}" for fmt in FORMATS} for lang in LANGS}},
        })
    approved = sum(1 for s in skills if s["verdict"] == "APPROVED")
    summary = {
        "schema": SUMMARY_SCHEMA_ID,
        "generated_at": now,
        "auditor": {"name": first["auditor"]["name"], "version": first["auditor"]["version"]},
        "catalog": {"checks_version": first["catalog"]["checks_version"],
                    "sources_last_verified": first["catalog"]["sources_last_verified"],
                    "catalog_versions": dict(first["catalog"]["catalog_versions"]),
                    "stale": any(bool(r["catalog"].get("stale")) for _, r in items)},
        "verdict": "APPROVED" if approved == len(skills) else "REJECTED",
        "totals": {"skills": len(skills), "APPROVED": approved, "REJECTED": len(skills) - approved},
        "skills": skills,
    }
    errors = al.validate(summary, SUMMARY_SCHEMA)
    if errors:
        raise al.AuditError("internal error: summary.json does not match its schema:\n  " + "\n  ".join(errors[:10]))
    return summary


def write_outputs(texts: dict, summary_json=None) -> list:
    """Write every rendered file, after checking that none of them is a symbolic link."""
    targets = list(texts) + ([summary_json[0]] if summary_json else [])
    for path in targets:
        if path.is_symlink():
            raise al.AuditError(f"{path} is a symbolic link; refusing to write through it")
    for path, text in texts.items():
        path.write_bytes(text.encode("utf-8"))
    if summary_json:
        al.write_json(*summary_json)
    return [str(p) for p in targets]


def report_entry(path: Path, report: dict, written: list) -> dict:
    return {"report": str(path), "skill": clean(report["skill"]["name"], NAME_CHARS), "verdict": report["verdict"],
            "written": written}


def render_single(path: Path, texts: dict, catalogs: Catalogs) -> dict:
    path = Path(path)
    if not path.is_file():
        raise al.AuditError(f"{path}: no such file")
    report = load_report(path)
    rendered = render_report(report, texts, catalogs)
    outputs = {path.parent / f"report.{lang}.{fmt}": text for (lang, fmt), text in rendered.items()}
    written = write_outputs(outputs)
    return {"ok": True, "verdict": report["verdict"], "skills": [report_entry(path, report, written)], "summary": []}


def render_run(run: Path, now: str, texts: dict, catalogs: Catalogs) -> dict:
    run = Path(run)
    skills_dir = run / "skills"
    if not skills_dir.is_dir():
        raise al.AuditError(f"{run} has no skills/ folder; is it a run folder?")
    items = []
    for folder in sorted((p for p in skills_dir.iterdir() if not p.name.startswith(".")), key=lambda p: p.name):
        if folder.is_symlink():
            raise al.AuditError(f"skills/{folder.name} is a symbolic link; refusing to read or write through it")
        if not folder.is_dir():
            continue
        path = folder / "report.json"
        if not path.is_file():
            raise al.AuditError(f"skills/{folder.name} has no report.json; decide its verdict first")
        items.append((folder.name, path, load_report(path)))
    if not items:
        raise al.AuditError(f"{skills_dir} has no skill folders")

    outputs, per_skill = {}, []
    for _, path, report in items:
        files = {path.parent / f"report.{lang}.{fmt}": text
                 for (lang, fmt), text in render_report(report, texts, catalogs).items()}
        outputs.update(files)
        per_skill.append((path, report, [str(p) for p in files]))
    summary = build_summary([(slug, report) for slug, _, report in items], now)
    for lang in LANGS:
        for fmt in FORMATS:
            outputs[run / f"summary.{lang}.{fmt}"] = render_summary_page(Out(lang, fmt, texts[lang], catalogs), summary)
    written = write_outputs(outputs, (run / "summary.json", summary))
    return {"ok": True, "verdict": summary["verdict"],
            "skills": [report_entry(path, report, files) for path, report, files in per_skill],
            "summary": [p for p in written if Path(p).name.startswith("summary.")]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Render report.json files into Markdown and HTML reports (en, pt-BR).")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--run", type=Path, help="run folder: renders skills/*/report.json and the run summary")
    group.add_argument("--report", type=Path, help="one report.json: renders it next to itself")
    ap.add_argument("--now", default=None, help="run timestamp for the summary (ISO 8601), for reproducible output")
    args = ap.parse_args(argv)
    try:
        if args.now is not None and not NOW_FORMAT.fullmatch(args.now):
            raise al.AuditError(f"--now must be an ISO 8601 time such as 2026-12-10T12:00:00Z, not {args.now!r}")
        texts = {lang: load_texts(lang) for lang in LANGS}
        catalogs = Catalogs()
        if args.run:
            result = render_run(args.run, al.now_iso(args.now), texts, catalogs)
        else:
            result = render_single(args.report, texts, catalogs)
    except (al.AuditError, OSError) as e:
        return _fail(str(e))
    except Exception as e:  # noqa: BLE001 - any other failure must still mean "no verdict", never exit 1
        return _fail(f"internal error: {type(e).__name__}: {e}")
    print(json.dumps(result, indent=2))
    return 1 if result["verdict"] == "REJECTED" else 0


def _fail(message: str) -> int:
    message = console(message)
    print(f"error: {message}", file=sys.stderr)
    print(json.dumps({"ok": False, "error": message}, indent=2))
    return 2


if __name__ == "__main__":
    sys.exit(main())
