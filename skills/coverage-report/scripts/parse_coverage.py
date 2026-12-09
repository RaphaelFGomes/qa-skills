#!/usr/bin/env python3
"""Parse coverage artifacts into one normalised JSON document (schema "qa-coverage/1").

Supported formats (auto-detected): lcov tracefiles, Cobertura XML, JaCoCo XML, Istanbul
coverage-summary.json and coverage-final.json, coverage.py JSON, Go coverprofile.
The schema is documented in references/coverage-data.md. Python 3.9+ standard library only.

usage: parse_coverage.py [NAME=]ARTIFACT [[NAME=]ARTIFACT ...] [--root DIR] [--format FORMAT]
                         [--include GLOB ...] [--files-from FILE] [--out FILE] [--top N]

  NAME=        package or suite name for this artifact (default: derived from its folder)
  --root       repository root; file paths are made relative to it (default: current folder)
  --format     force one format for every artifact instead of auto-detecting it
  --include    keep only files whose repo-relative path matches this glob (repeatable)
  --files-from keep only the files listed in this file, one repo-relative path per line
  --out        write the normalised JSON here (without it, only the summary is printed)
  --top        how many of the largest gaps to list in the summary (default 10)

Exit codes: 0 = ok, 1 = an artifact could not be parsed, 2 = usage or IO error.
stdout carries a JSON summary; human-readable errors and warnings go to stderr.
"""

import argparse
import datetime
import fnmatch
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

SCHEMA = "qa-coverage/1"
FORMATS = ("lcov", "cobertura", "jacoco", "istanbul-summary", "istanbul-final", "coveragepy", "go")
METRICS = ("lines", "branches", "functions", "statements", "instructions")
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".tox", "vendor", "dist",
             "build", "target", "bin", "obj", "coverage", ".next", ".nuxt", ".gradle", ".idea"}
OUTPUT_ROOTS = {"coverage", "target", "build", "testresults", "htmlcov", "reports"}
GO_LINE = re.compile(r"^(.+):(\d+)\.(\d+),(\d+)\.(\d+) (\d+) (\d+)$")
CONDITION = re.compile(r"\((\d+)\s*/\s*(\d+)\)")


class ParseError(Exception):
    pass


def pct(covered, total):
    """Percentage truncated to two decimals (never rounded up), None when nothing is measurable."""
    if not total:
        return None
    return (covered * 10000 // total) / 100


def counter(covered, total):
    covered, total = int(covered), int(total)
    return {"covered": covered, "total": total, "pct": pct(covered, total)}


def to_int(value, default=0):
    if value is None or value == "" or value == "-":
        return default
    try:
        return int(value)
    except ValueError:
        return int(float(value))


# ---------- format parsers: each returns (records, extras) ----------
# A record is {"candidates": [reported path, ...], "metrics": {name: (covered, total)},
# "uncovered_lines": [int, ...] or None}.

def parse_lcov(text):
    files = {}
    order = []
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line == "end_of_record":
            current = None
            continue
        tag, _, value = line.partition(":")
        if tag in ("SF", "KF"):
            if value not in files:
                files[value] = {"da": {}, "brda": {}, "fn": {}, "fnl": {}, "sum": {}}
                order.append(value)
            current = files[value]
            continue
        if current is None:
            continue  # TN, VER or stray records outside a section carry no coverage
        if tag == "DA":
            parts = value.split(",")
            ln = to_int(parts[0])
            current["da"][ln] = current["da"].get(ln, 0) + to_int(parts[1] if len(parts) > 1 else 0)
        elif tag == "BRDA":
            parts = value.split(",")
            if len(parts) < 4:
                raise ParseError(f"malformed BRDA record: {line!r}")
            block = parts[1]
            if "U" in block:
                continue  # unreachable / excluded branch: lcov does not count it
            key = (parts[0], block, ",".join(parts[2:-1]))
            current["brda"][key] = current["brda"].get(key, 0) + to_int(parts[-1])
        elif tag == "FN":
            parts = value.split(",")
            name = ",".join(parts[2:]) if len(parts) > 2 and parts[1].isdigit() else ",".join(parts[1:])
            current["fn"].setdefault(name, 0)
        elif tag == "FNDA":
            count, _, name = value.partition(",")
            current["fn"][name] = current["fn"].get(name, 0) + to_int(count)
        elif tag == "FNL":
            current["fnl"].setdefault(value.split(",")[0], 0)
        elif tag == "FNA":
            parts = value.split(",", 2)
            current["fnl"][parts[0]] = current["fnl"].get(parts[0], 0) + to_int(parts[1] if len(parts) > 1 else 0)
        elif tag in ("LF", "LH", "BRF", "BRH", "FNF", "FNH"):
            current["sum"][tag] = current["sum"].get(tag, 0) + to_int(value)
    if not files:
        raise ParseError("no SF: records found; this is not an lcov tracefile")

    records = []
    for path in order:
        acc = files[path]
        metrics = {}
        if acc["da"]:
            metrics["lines"] = (sum(1 for h in acc["da"].values() if h > 0), len(acc["da"]))
        elif "LF" in acc["sum"]:
            metrics["lines"] = (acc["sum"].get("LH", 0), acc["sum"]["LF"])
        if acc["brda"]:
            metrics["branches"] = (sum(1 for h in acc["brda"].values() if h > 0), len(acc["brda"]))
        elif acc["sum"].get("BRF"):
            metrics["branches"] = (acc["sum"].get("BRH", 0), acc["sum"]["BRF"])
        funcs = acc["fnl"] or acc["fn"]
        if funcs:
            metrics["functions"] = (sum(1 for h in funcs.values() if h > 0), len(funcs))
        elif "FNF" in acc["sum"]:
            metrics["functions"] = (acc["sum"].get("FNH", 0), acc["sum"]["FNF"])
        uncovered = sorted(ln for ln, h in acc["da"].items() if h == 0) if acc["da"] else None
        records.append({"candidates": [path], "metrics": metrics, "uncovered_lines": uncovered})
    return records, {}


def parse_xml(text):
    try:
        return ET.fromstring(text)
    except ET.ParseError as e:
        raise ParseError(f"invalid XML: {e}")


def parse_cobertura(text):
    root = parse_xml(text)
    if root.tag != "coverage":
        raise ParseError(f"root element is <{root.tag}>, expected <coverage>")
    if root.find("project") is not None or "clover" in root.attrib:
        raise ParseError("this is Clover XML, which is not supported; ask the tool for lcov or Cobertura")
    sources = [s.text.strip() for s in root.iter("source") if s.text and s.text.strip()]
    files = {}
    order = []
    any_methods = False
    for cls in root.iter("class"):
        filename = cls.get("filename")
        if not filename:
            continue
        if filename not in files:
            files[filename] = {"lines": {}, "methods": [0, 0]}
            order.append(filename)
        acc = files[filename]
        line_elems = cls.findall("./lines/line") or cls.findall("./methods/method/lines/line")
        for el in line_elems:
            n = to_int(el.get("number"))
            hits = to_int(el.get("hits"))
            b_cov = b_tot = 0
            if el.get("branch", "false").lower() == "true":
                m = CONDITION.search(el.get("condition-coverage", ""))
                if m:
                    b_cov, b_tot = int(m.group(1)), int(m.group(2))
            prev = acc["lines"].get(n)
            if prev:
                hits = max(hits, prev[0])
                b_cov, b_tot = max(b_cov, prev[1]), max(b_tot, prev[2])
            acc["lines"][n] = (hits, b_cov, b_tot)
        for method in cls.findall("./methods/method"):
            any_methods = True
            acc["methods"][1] += 1
            hit = any(to_int(l.get("hits")) > 0 for l in method.findall("./lines/line"))
            if hit or float(method.get("line-rate", "0") or 0) > 0:
                acc["methods"][0] += 1
    if not files and root.find("packages") is None:
        raise ParseError("no <packages> or <class> elements; this is not a Cobertura report")

    records = []
    for filename in order:
        lines = files[filename]["lines"]
        metrics = {"lines": (sum(1 for v in lines.values() if v[0] > 0), len(lines))}
        b_tot = sum(v[2] for v in lines.values())
        if b_tot:
            metrics["branches"] = (sum(v[1] for v in lines.values()), b_tot)
        if any_methods:
            metrics["functions"] = tuple(files[filename]["methods"])
        candidates = [os.path.join(s, filename) for s in sources] + [filename]
        uncovered = sorted(n for n, v in lines.items() if v[0] == 0)
        records.append({"candidates": candidates, "metrics": metrics, "uncovered_lines": uncovered})
    return records, {}


def parse_jacoco(text):
    root = parse_xml(text)
    if root.tag != "report":
        raise ParseError(f"root element is <{root.tag}>, expected <report>")
    kinds = {"LINE": "lines", "BRANCH": "branches", "METHOD": "functions", "INSTRUCTION": "instructions"}

    def packages(el, group):
        for child in el:
            if child.tag == "group":
                yield from packages(child, child.get("name"))
            elif child.tag == "package":
                yield child, group

    def counters(el):
        out = {}
        for c in el.findall("counter"):
            kind = kinds.get(c.get("type"))
            if kind:
                covered, missed = to_int(c.get("covered")), to_int(c.get("missed"))
                out[kind] = (covered, covered + missed)
        return out

    records = []
    for pkg, group in packages(root, None):
        pname = (pkg.get("name") or "").strip("/")
        sourcefiles = pkg.findall("sourcefile")
        if sourcefiles:
            items = []
            for sf in sourcefiles:
                uncovered = sorted(
                    to_int(l.get("nr")) for l in sf.findall("line")
                    if to_int(l.get("ci")) == 0 and to_int(l.get("mi")) > 0
                )
                items.append((sf.get("name"), counters(sf), uncovered))
        else:  # no <sourcefile> elements: roll class counters up by source file name
            merged = {}
            for cls in pkg.findall("class"):
                name = cls.get("sourcefilename") or (cls.get("name", "").split("/")[-1] + ".java")
                acc = merged.setdefault(name, {})
                for kind, (cov, tot) in counters(cls).items():
                    pc, pt = acc.get(kind, (0, 0))
                    acc[kind] = (pc + cov, pt + tot)
            items = [(name, m, None) for name, m in merged.items()]
        for name, metrics, uncovered in items:
            rel = f"{pname}/{name}" if pname else name
            candidates = [f"{group}/{rel}", rel] if group else [rel]
            records.append({"candidates": candidates, "metrics": metrics, "uncovered_lines": uncovered,
                            "hint": group})
    if not records and root.find("package") is None and root.find("group") is None:
        raise ParseError("no <package> elements; this is not a JaCoCo XML report")
    return records, {}


def parse_istanbul_summary(data):
    records = []
    for key, value in data.items():
        if key == "total" or not isinstance(value, dict):
            continue
        metrics = {}
        for m in ("lines", "statements", "functions", "branches"):
            if isinstance(value.get(m), dict) and "total" in value[m]:
                metrics[m] = (to_int(value[m].get("covered")), to_int(value[m].get("total")))
        records.append({"candidates": [key], "metrics": metrics, "uncovered_lines": None})
    return records, {}


def parse_istanbul_final(data):
    records = []
    for key, fc in data.items():
        if not isinstance(fc, dict) or "statementMap" not in fc:
            raise ParseError(f"entry {key!r} has no statementMap; this is not a coverage-final.json")
        statement_map = fc.get("statementMap") or {}
        s = fc.get("s") or {}
        line_hits = {}
        for sid, count in s.items():
            loc = statement_map.get(sid)
            if not loc:
                continue
            line = loc["start"]["line"]
            if line not in line_hits or line_hits[line] < count:
                line_hits[line] = count
        f = fc.get("f") or {}
        b = fc.get("b") or {}
        metrics = {
            "lines": (sum(1 for c in line_hits.values() if c > 0), len(line_hits)),
            "statements": (sum(1 for c in s.values() if c > 0), len(s)),
            "functions": (sum(1 for c in f.values() if c > 0), len(f)),
            "branches": (sum(1 for arr in b.values() for c in arr if c > 0), sum(len(arr) for arr in b.values())),
        }
        uncovered = sorted(ln for ln, c in line_hits.items() if c == 0)
        records.append({"candidates": [fc.get("path") or key], "metrics": metrics, "uncovered_lines": uncovered})
    return records, {}


def parse_coveragepy(data):
    records = []
    branch = bool((data.get("meta") or {}).get("branch_coverage"))
    for path, f in (data.get("files") or {}).items():
        s = f.get("summary") or {}
        metrics = {"lines": (to_int(s.get("covered_lines")), to_int(s.get("num_statements")))}
        if branch and "num_branches" in s:
            metrics["branches"] = (to_int(s.get("covered_branches")), to_int(s.get("num_branches")))
        records.append({"candidates": [path], "metrics": metrics,
                        "uncovered_lines": sorted(f.get("missing_lines") or [])})
    meta = data.get("meta") or {}
    extras = {"reported_total_pct": (data.get("totals") or {}).get("percent_covered")}
    if meta.get("version"):
        extras["producer"] = f"coverage.py {meta['version']}"
    return records, extras


def parse_go(text):
    lines = text.splitlines()
    if not lines or not lines[0].startswith("mode: ") or lines[0] == "mode: ":
        raise ParseError("first line must be 'mode: set|count|atomic'; this is not a Go coverprofile")
    mode = lines[0][len("mode: "):].strip()
    files = {}
    order = []
    for n, raw in enumerate(lines[1:], start=2):
        raw = raw.strip()
        if not raw or raw.startswith("mode: "):
            continue  # profiles concatenated from several runs repeat the mode line
        m = GO_LINE.match(raw)
        if not m:
            raise ParseError(f"line {n} does not match 'file:l.c,l.c stmts count': {raw!r}")
        name = m.group(1)
        key = tuple(int(m.group(i)) for i in range(2, 6))
        stmts, count = int(m.group(6)), int(m.group(7))
        if name not in files:
            files[name] = {}
            order.append(name)
        blocks = files[name]
        if key in blocks:
            if blocks[key][0] != stmts:
                raise ParseError(f"line {n}: inconsistent statement count for the same block in {name}")
            blocks[key][1] = (blocks[key][1] | count) if mode == "set" else blocks[key][1] + count
        else:
            blocks[key] = [stmts, count]
    records = []
    for name in order:
        blocks = files[name]
        covered = sum(v[0] for v in blocks.values() if v[1] > 0)
        total = sum(v[0] for v in blocks.values())
        hit_lines, zero_lines = set(), set()
        for (sl, _sc, el, _ec), (_st, count) in blocks.items():
            (hit_lines if count > 0 else zero_lines).update(range(sl, el + 1))
        records.append({"candidates": [name], "metrics": {"statements": (covered, total)},
                        "uncovered_lines": sorted(zero_lines - hit_lines), "go": True})
    return records, {"go_mode": mode}


# ---------- detection ----------

def detect_format(path, text):
    head = text.lstrip("\ufeff").lstrip()[:4096]
    if head.startswith("<"):
        m = re.search(r"<(coverage|report)[\s>]", head)
        if m:
            return "cobertura" if m.group(1) == "coverage" else "jacoco"
        raise ParseError("XML file is neither Cobertura (<coverage>) nor JaCoCo (<report>)")
    if head.startswith("{"):
        try:
            data = json.loads(text.lstrip("\ufeff"))
        except json.JSONDecodeError as e:
            raise ParseError(f"invalid JSON: {e}")
        if isinstance(data, dict) and {"meta", "files", "totals"} <= set(data):
            return "coveragepy"
        if isinstance(data, dict) and isinstance(data.get("total"), dict) and "lines" in data["total"]:
            return "istanbul-summary"
        if isinstance(data, dict) and data and all(isinstance(v, dict) and "statementMap" in v for v in data.values()):
            return "istanbul-final"
        raise ParseError("JSON file is not coverage.py JSON or Istanbul coverage-summary/coverage-final JSON")
    if head.startswith("mode: "):
        return "go"
    if re.search(r"^(TN|SF|KF):", head, re.M):
        return "lcov"
    raise ParseError(f"cannot tell the format of {path.name}; pass --format ({', '.join(FORMATS)})")


def parse_artifact(path, text, fmt):
    if fmt == "lcov":
        return parse_lcov(text)
    if fmt == "cobertura":
        return parse_cobertura(text)
    if fmt == "jacoco":
        return parse_jacoco(text)
    if fmt == "go":
        return parse_go(text)
    try:
        data = json.loads(text.lstrip("\ufeff"))
    except json.JSONDecodeError as e:
        raise ParseError(f"invalid JSON: {e}")
    if not isinstance(data, dict):
        raise ParseError("expected a JSON object")
    if fmt == "istanbul-summary":
        return parse_istanbul_summary(data)
    if fmt == "istanbul-final":
        return parse_istanbul_final(data)
    return parse_coveragepy(data)


# ---------- path resolution ----------

class Resolver:
    """Turns the paths a tool reported into paths relative to the repository root."""

    def __init__(self, root):
        self.root = root.resolve()
        self._index = None
        self._go_modules = None

    def rel(self, path):
        try:
            return Path(os.path.normpath(str(path))).resolve().relative_to(self.root).as_posix()
        except (ValueError, OSError):
            return None

    def index(self):
        if self._index is None:
            self._index = {}
            for dirpath, dirnames, filenames in os.walk(self.root):
                dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
                for f in filenames:
                    rel = Path(dirpath, f).relative_to(self.root).as_posix()
                    self._index.setdefault(f, []).append(rel)
        return self._index

    def go_modules(self):
        if self._go_modules is None:
            self._go_modules = []
            for rel in self.index().get("go.mod", []):
                try:
                    text = (self.root / rel).read_text(encoding="utf-8")
                except OSError:
                    continue
                m = re.search(r"^module\s+(\S+)", text, re.M)
                if m:
                    self._go_modules.append((m.group(1).strip('"'), str(PurePosixPath(rel).parent)))
            self._go_modules.sort(key=lambda mod: -len(mod[0]))
        return self._go_modules

    def resolve(self, record, artifact_dir):
        candidates = [c.replace("\\", "/") for c in record["candidates"] if c]
        if record.get("go"):
            for module, folder in self.go_modules():
                c = candidates[0]
                if c == module or c.startswith(module + "/"):
                    rest = c[len(module):].lstrip("/")
                    candidates.insert(0, rest if folder == "." else f"{folder}/{rest}")
                    break
        for c in candidates:
            found = self._direct(c, artifact_dir)
            if found:
                return found, True
        for c in candidates:
            found = self._by_suffix(c, artifact_dir, record.get("hint"))
            if found:
                return found, True
        return candidates[-1], False

    def _direct(self, c, artifact_dir):
        if re.match(r"^[A-Za-z]:/", c) or c.startswith("/"):
            p = Path(c)
            if p.is_file():
                rel = self.rel(p)
                if rel:
                    return rel
            parts = [x for x in re.sub(r"^[A-Za-z]:", "", c).split("/") if x]
            for i in range(1, len(parts) - 1):  # CI path such as /home/runner/work/<repo>/<repo>/src/x.ts
                p = self.root.joinpath(*parts[i:])
                if p.is_file():
                    return self.rel(p)
            return None
        base = artifact_dir
        while True:
            p = base / c
            if p.is_file():
                rel = self.rel(p)
                if rel:
                    return rel
            if base == self.root or self.root not in base.parents:
                break
            base = base.parent
        p = self.root / c
        return self.rel(p) if p.is_file() else None

    def _by_suffix(self, c, artifact_dir, hint):
        c = clean_rel(c)
        name = c.rsplit("/", 1)[-1]
        if c.startswith("/") or re.match(r"^[A-Za-z]:/", c) or "/" not in c:
            return None
        matches = [m for m in self.index().get(name, []) if m == c or m.endswith("/" + c)]
        if len(matches) == 1:
            return matches[0]
        if hint:
            hinted = [m for m in matches if hint in m.split("/")]
            if len(hinted) == 1:
                return hinted[0]
        art = self.rel(artifact_dir) or ""
        if matches and art:
            def shared(m):
                a, b = art.split("/"), m.split("/")
                n = 0
                while n < min(len(a), len(b)) and a[n] == b[n]:
                    n += 1
                return n
            best = max(shared(m) for m in matches)
            top = [m for m in matches if shared(m) == best]
            if len(top) == 1 and best > 0:
                return top[0]
        return None


# ---------- assembly ----------

def clean_rel(path):
    path = path.strip().replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    return path


def default_name(artifact_rel):
    """'web/coverage/lcov.info' -> 'web': the folder above the tool's output folder."""
    parts = [p for p in PurePosixPath(artifact_rel).parent.parts if p not in (".", "")]
    for i, part in enumerate(parts):
        if part.lower() in OUTPUT_ROOTS:
            parts = parts[:i]
            break
    return "/".join(parts) or "root"


def totals(files, metrics):
    out = {}
    for m in metrics:
        have = [f[m] for f in files if m in f]
        if have:
            out[m] = counter(sum(c["covered"] for c in have), sum(c["total"] for c in have))
    return out


def primary(entry):
    """The metric that measures 'how much code is untested' for this file: lines, else statements."""
    for m in ("lines", "statements", "instructions"):
        if m in entry:
            return m
    return None


def build_package(name, artifact, root, resolver, fmt, include, only):
    text = artifact.read_text(encoding="utf-8", errors="replace")
    fmt = fmt or detect_format(artifact, text)
    records, extras = parse_artifact(artifact, text, fmt)
    files = []
    seen = {}
    unresolved = 0
    for rec in records:
        path, ok = resolver.resolve(rec, artifact.parent.resolve())
        if not ok:
            unresolved += 1
        if include and not any(fnmatch.fnmatchcase(path, g) for g in include):
            continue
        if only is not None and path not in only:
            continue
        entry = {"path": path}
        reported = rec["candidates"][-1].replace("\\", "/")
        if reported != path:
            entry["reported_path"] = reported
        if not ok:
            entry["resolved"] = False
        for m in METRICS:
            if m in rec["metrics"]:
                entry[m] = counter(*rec["metrics"][m])
        if rec.get("uncovered_lines") is not None:
            entry["uncovered_lines"] = rec["uncovered_lines"]
        if path in seen:  # the same file reported twice (two source roots): keep the larger record
            prev = seen[path]
            pm = primary(entry)
            if pm and pm in prev and prev[pm]["total"] >= entry[pm]["total"]:
                continue
            files.remove(prev)
        seen[path] = entry
        files.append(entry)
    files.sort(key=lambda f: f["path"])
    present = [m for m in METRICS if any(m in f for f in files)]
    pkg = {
        "name": name,
        "artifact": resolver.rel(artifact) or str(artifact),
        "format": fmt,
        "artifact_modified": datetime.datetime.fromtimestamp(artifact.stat().st_mtime, datetime.timezone.utc)
        .replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "metrics": present,
        "totals": totals(files, present),
        "files": files,
        "unresolved_paths": unresolved,
    }
    if extras.get("producer"):
        pkg["producer"] = extras["producer"]
    if extras.get("go_mode"):
        pkg["go_mode"] = extras["go_mode"]
    if extras.get("reported_total_pct") is not None:
        pkg["reported_total_pct"] = None if (include or only is not None) else extras["reported_total_pct"]
    return pkg


def summary(doc, top):
    gaps = []
    for pkg in doc["packages"]:
        for f in pkg["files"]:
            m = primary(f)
            if m and f[m]["total"] > f[m]["covered"]:
                gaps.append({"package": pkg["name"], "path": f["path"], "metric": m, "pct": f[m]["pct"],
                             "uncovered": f[m]["total"] - f[m]["covered"]})
    gaps.sort(key=lambda g: (-g["uncovered"], g["path"]))
    return {
        "ok": True,
        "schema": SCHEMA,
        "packages": [
            {
                "name": p["name"], "format": p["format"], "artifact": p["artifact"],
                "artifact_modified": p["artifact_modified"], "files": len(p["files"]),
                "unresolved_paths": p["unresolved_paths"], "totals": p["totals"],
                "zero_coverage_files": sum(
                    1 for f in p["files"] if primary(f) and f[primary(f)]["total"] and not f[primary(f)]["covered"]
                ),
                **({"reported_total_pct": p["reported_total_pct"]} if "reported_total_pct" in p else {}),
            }
            for p in doc["packages"]
        ],
        "largest_gaps": gaps[:top],
        "warnings": doc["warnings"],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Normalise coverage artifacts into qa-coverage/1 JSON")
    ap.add_argument("artifacts", nargs="+", metavar="[NAME=]ARTIFACT")
    ap.add_argument("--root", type=Path, default=Path.cwd())
    ap.add_argument("--format", choices=FORMATS)
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--files-from", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--top", type=int, default=10)
    args = ap.parse_args(argv)

    root = args.root
    if not root.is_dir():
        print(f"error: --root {root} is not a folder", file=sys.stderr)
        return 2
    resolver = Resolver(root)
    only = None
    if args.files_from:
        try:
            listed = args.files_from.read_text(encoding="utf-8").splitlines()
        except OSError as e:
            print(f"error: cannot read {args.files_from}: {e}", file=sys.stderr)
            return 2
        only = {clean_rel(l) for l in listed if l.strip()}

    jobs = []
    for spec in args.artifacts:
        name, sep, path = spec.partition("=")
        if not sep or not name or Path(spec).is_file():
            name, path = None, spec
        p = Path(path)
        if not p.is_file():
            print(f"error: artifact not found: {path}", file=sys.stderr)
            return 2
        jobs.append((name, p))

    doc = {"schema": SCHEMA,
           "generated_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()
           .replace("+00:00", "Z"),
           "packages": [], "warnings": []}
    errors = []
    for name, p in jobs:
        try:
            pkg = build_package(name or default_name(resolver.rel(p) or p.name), p, root, resolver,
                                args.format, args.include, only)
        except ParseError as e:
            errors.append(f"{p}: {e}")
            continue
        except OSError as e:
            print(f"error: cannot read {p}: {e}", file=sys.stderr)
            return 2
        if not pkg["files"]:
            doc["warnings"].append(f"{pkg['name']}: no files left after filtering ({p})")
        if pkg["unresolved_paths"]:
            doc["warnings"].append(
                f"{pkg['name']}: {pkg['unresolved_paths']} reported path(s) not found under --root; kept as reported"
            )
        doc["packages"].append(pkg)

    names = [p["name"] for p in doc["packages"]]
    for dup in sorted({n for n in names if names.count(n) > 1}):
        doc["warnings"].append(f"package name '{dup}' is used by more than one artifact; pass NAME=ARTIFACT")

    if errors:
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": errors}, indent=2))
        return 1

    result = summary(doc, args.top)
    result["written"] = None
    if args.out:
        try:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        except OSError as e:
            print(f"error: cannot write {args.out}: {e}", file=sys.stderr)
            return 2
        result["written"] = str(args.out)
    for w in doc["warnings"]:
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
