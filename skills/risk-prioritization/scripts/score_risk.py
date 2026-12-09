#!/usr/bin/env python3
"""Score coverage gaps by risk: criticality, churn, blast radius and defect history.

Input is a gap list: the qa-coverage/1 JSON written by a coverage report, or a plain list of
{"path", "uncovered", "pct"} items taken from a real report. This script never runs tests and
never invents a gap. Signals it cannot collect are dropped and the weights of the others are
re-normalised; every drop is declared in the output. Python 3.9+ standard library only.

usage: score_risk.py --gaps FILE [--root DIR] [--signals FILE] [--weights C=0.3,H=0.2,B=0.35,D=0.15]
                     [--critical-glob GLOB ...] [--low-glob GLOB ...] [--danger-keyword WORD ...]
                     [--include GLOB ...] [--diff-base REF | --no-diff] [--window-days 90]
                     [--git-defects] [--max-gaps 200] [--floor-pct 5] [--now ISO] [--out FILE]

Output schema "qa-risk/1": references/risk-model.md. Exit codes: 0 = ok, 1 = invalid input,
2 = usage or IO error. stdout carries a JSON summary; errors and warnings go to stderr.
"""

import argparse
import datetime
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SCHEMA = "qa-risk/1"
DEFAULT_WEIGHTS = {"B": 0.35, "C": 0.30, "H": 0.20, "D": 0.15}
HIGH_AT, MEDIUM_AT = 0.66, 0.33
DANGER_SCORE = 0.9
FLOOR_BLAST = 0.8
DEFECT_WINDOW_DAYS = 365
SIGNAL_NAMES = {"C": "Criticality", "H": "Churn", "B": "Blast radius", "D": "Defect history"}
CRITICAL_WORDS = ("auth", "security", "permission", "payment", "billing", "invoice", "checkout", "refund",
                  "password", "session", "token", "crypto", "money", "ledger", "account")
CORE_WORDS = ("service", "controller", "handler", "rule", "domain", "model", "state", "workflow", "validate",
              "validator", "policy", "core", "engine")
LOW_WORDS = ("util", "utils", "log", "logger", "logging", "config", "constant", "constants", "types", "mock",
             "fixture", "generated", "format", "formatter", "helper", "helpers")
DANGER_WORDS = ("delete", "remove", "drop", "purge", "publish", "migrate", "migration", "auth", "login",
                "password", "payment", "refund", "charge", "transfer", "lock", "override", "permission",
                "cancel", "revoke", "waive")
SOURCE_EXT = {".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".java", ".kt", ".go", ".rs", ".cs", ".rb",
              ".php", ".c", ".h", ".cpp", ".hpp", ".swift", ".scala"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "vendor", "dist", "build", "target", "bin",
             "obj", "coverage", ".next", ".gradle", ".idea"}
GENERIC_STEMS = {"index", "__init__", "main", "mod", "lib", "init", "app"}
IMPORT_LINE = re.compile(r"^\s*(import|from|require|use|using|include|package|load|extern)\b|require\s*\(|"
                         r"import\s*\(|#\s*include|^\s*@import|\bfrom\s+['\"]", re.I)
FIX_COMMIT = re.compile(r"\b(fix|fixes|fixed|bugfix|hotfix)\b", re.I)


class InputError(Exception):
    pass


# ---------- input ----------

def load_gaps(data):
    """Return (gaps, source_info) from a qa-coverage/1 document or a plain gap list."""
    gaps, warnings = {}, []
    if isinstance(data, dict) and data.get("schema") == "qa-coverage/1":
        for pkg in data.get("packages", []):
            for f in pkg.get("files", []):
                m = next((x for x in ("lines", "statements", "instructions") if x in f), None)
                if not m or f[m]["total"] <= f[m]["covered"]:
                    continue
                gap = {"path": f["path"], "package": pkg.get("name"), "uncovered": f[m]["total"] - f[m]["covered"],
                       "pct": f[m]["pct"], "metric": m}
                prev = gaps.get(gap["path"])
                if prev:
                    warnings.append(f"{gap['path']} appears in more than one package; the larger gap is kept")
                    if prev["uncovered"] >= gap["uncovered"]:
                        continue
                gaps[gap["path"]] = gap
        mtimes = [p.get("artifact_modified") for p in data.get("packages", []) if p.get("artifact_modified")]
        source = {"kind": "qa-coverage/1", "generated_at": data.get("generated_at"),
                  "artifacts_modified": max(mtimes) if mtimes else None}
    else:
        items = data.get("gaps") if isinstance(data, dict) else data
        if not isinstance(items, list):
            raise InputError("gap list must be a qa-coverage/1 document, a JSON list, or {\"gaps\": [...]}")
        for i, it in enumerate(items):
            if not isinstance(it, dict) or not isinstance(it.get("path"), str):
                raise InputError(f"gap {i} needs a 'path'")
            unc = it.get("uncovered", it.get("uncovered_lines"))
            if not isinstance(unc, int) or isinstance(unc, bool) or unc < 0:
                raise InputError(f"gap {it['path']!r} needs an integer 'uncovered' count")
            pct = it.get("pct", it.get("current_pct"))
            if pct is not None and not isinstance(pct, (int, float)):
                raise InputError(f"gap {it['path']!r}: 'pct' must be a number")
            if unc > 0:
                gaps[it["path"]] = {"path": it["path"], "package": it.get("package"), "uncovered": unc, "pct": pct,
                                    "metric": it.get("metric", "lines")}
        source = {"kind": "gap-list", "generated_at": data.get("generated_at") if isinstance(data, dict) else None}
    return list(gaps.values()), source, warnings


def parse_weights(text):
    weights = dict(DEFAULT_WEIGHTS)
    if not text:
        return weights
    for part in text.split(","):
        key, sep, val = part.partition("=")
        key = key.strip().upper()
        try:
            number = float(val)
        except ValueError:
            number = -1
        if not sep or key not in weights or number < 0:
            raise InputError(f"bad --weights entry {part!r}; use C=0.3,H=0.2,B=0.35,D=0.15 with non-negative numbers")
        weights[key] = number
    if sum(weights.values()) <= 0:
        raise InputError("at least one weight must be above zero")
    return weights


# ---------- git ----------

class Git:
    def __init__(self, root, now):
        self.root = root
        self.now = now
        self.commands = []
        self.ok = self._run(["rev-parse", "--is-inside-work-tree"], record=False) == "true"

    def _run(self, args, record=True):
        try:
            r = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if r.returncode != 0:
            return None
        if record:
            self.commands.append("git " + " ".join(args))
        return r.stdout.strip("\n") if args[0] != "log" else r.stdout

    def history(self, days):
        """path -> list of (epoch, subject), commits newer than `days`."""
        since = int(self.now.timestamp()) - days * 86400
        out = self._run(["log", f"--since={since}", "--no-renames", "--relative", "--format=%x01%ct%x02%s",
                         "--name-only"])
        files, cur = {}, None
        for line in (out or "").splitlines():
            if line.startswith("\x01"):
                ts, _, subject = line[1:].partition("\x02")
                cur = (int(ts), subject)
            elif line.strip() and cur:
                files.setdefault(line.strip(), []).append(cur)
        return files if out is not None else None

    def last_change(self, path):
        out = self._run(["log", "-1", "--format=%ct", "--", path], record=False)
        return int(out) if out and out.strip().isdigit() else None

    def base(self, requested):
        if requested:
            return requested if self._run(["rev-parse", "--verify", "--quiet", requested], record=False) else None
        head = self._run(["symbolic-ref", "--short", "refs/remotes/origin/HEAD"], record=False)
        for cand in ([head] if head else []) + ["main", "master", "develop"]:
            if self._run(["rev-parse", "--verify", "--quiet", cand], record=False):
                return cand
        return None

    def changed(self, base):
        files = set()
        if base:
            out = self._run(["diff", "--name-only", "--relative", f"{base}...HEAD"])
            if out is None:
                out = self._run(["diff", "--name-only", "--relative", base, "HEAD"])
            files |= {x for x in (out or "").splitlines() if x}
        prefix = self._run(["rev-parse", "--show-prefix"], record=False) or ""
        out = self._run(["status", "--porcelain", "--untracked-files=all"]) or ""
        for line in out.splitlines():
            p = line[3:].split(" -> ")[-1].strip().strip('"')
            if p.startswith(prefix):
                files.add(p[len(prefix):])
        return files


# ---------- signals ----------

def tokens(path):
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", path)
    return [t for t in re.split(r"[^A-Za-z0-9]+", spaced.lower()) if t]


def has_word(path, words):
    toks = tokens(path)
    return any(t == w or t.startswith(w) for t in toks for w in words)


def matches(path, globs):
    return any(fnmatch.fnmatchcase(path, g) or fnmatch.fnmatchcase(path.rsplit("/", 1)[-1], g) for g in globs)


def criticality(path, override, critical_globs, low_globs):
    if override and isinstance(override.get("criticality"), (int, float)):
        return float(override["criticality"]), override.get("criticality_reason") or "set by the skill from the repo", False
    if matches(path, critical_globs):
        return 1.0, "matches a critical glob from the settings", False
    if matches(path, low_globs):
        return 0.1, "matches a low-criticality glob from the settings", False
    if has_word(path, CRITICAL_WORDS):
        return 0.9, "path names a security, money or account concern", False
    if has_word(path, LOW_WORDS):
        return 0.2, "path looks like utility, config or formatting code", False
    if has_word(path, CORE_WORDS):
        return 0.7, "path looks like core business logic", False
    return 0.5, "no signal in the path; default value", True


def build_import_index(root):
    """module stem -> set of importing files (tests excluded). None when the repo has no source files."""
    sources = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for f in filenames:
            if Path(f).suffix.lower() in SOURCE_EXT:
                sources.append(Path(dirpath, f))
    if not sources:
        return None
    importers = []
    for p in sources:
        rel = p.relative_to(root).as_posix()
        if re.search(r"(^|/)(tests?|__tests__|spec|specs)(/|$)|\.(test|spec)\.|_test\.|test_", rel):
            continue
        try:
            if p.stat().st_size > 1_000_000:
                continue
            lines = [l for l in p.read_text(encoding="utf-8", errors="ignore").splitlines() if IMPORT_LINE.search(l)]
        except OSError:
            continue
        importers.append((rel, "\n".join(lines)))
    return importers


def fan_in(path, importers):
    p = Path(path)
    stem = p.stem
    if stem.lower() in GENERIC_STEMS and p.parent.name:
        stem = p.parent.name
    rx = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(stem)}(?![A-Za-z0-9_])")
    return sum(1 for rel, text in importers if rel != path and rx.search(text))


def fan_in_score(n):
    return 0.1 if n == 0 else 0.3 if n <= 2 else 0.5 if n <= 5 else 0.7 if n <= 10 else 0.9


def churn(path, in_diff, hist, git, now, window):
    entries = hist.get(path, []) if hist is not None else []
    in_window = [e for e in entries if e[0] >= int(now.timestamp()) - window * 86400]
    last_ts = max((e[0] for e in entries), default=None) or git.last_change(path)
    info = {"in_diff": in_diff, "commits_in_window": len(in_window),
            "days_since_change": None if last_ts is None else max(0, int((now.timestamp() - last_ts) // 86400))}
    if in_diff:
        return 1.0, info
    if last_ts is None:
        return None, info
    days = info["days_since_change"]
    base = 0.8 if days <= 7 else 0.5 if days <= 30 else 0.3 if days <= 90 else 0.1
    bonus = min(0.2, 0.04 * (len(in_window) - 1)) if len(in_window) >= 2 else 0.0
    return round(min(1.0, base + bonus), 4), info


def defect_score(n):
    return 0.0 if n == 0 else 0.4 if n <= 2 else 0.7 if n <= 5 else 1.0


def band_of(risk):
    return "HIGH" if risk >= HIGH_AT else "MEDIUM" if risk >= MEDIUM_AT else "LOW"


# ---------- main scoring ----------

def score(gaps, root, opts, now, overrides, queried, git, importers, changed, hist, hist_defects):
    weights = opts["weights"]
    scored = []
    for g in gaps:
        path = g["path"]
        ov = overrides.get(path) or {}
        sig, basis, raw, assumed = {}, {}, {}, []
        sig["C"], basis["C"], was_assumed = criticality(path, ov, opts["critical_globs"], opts["low_globs"])
        if was_assumed:
            assumed.append("C")
        # H
        if git.ok:
            sig["H"], raw["churn"] = churn(path, path in changed, hist, git, now, opts["window_days"])
            basis["H"] = ("in the current diff" if raw["churn"]["in_diff"] else
                          "no history found for this file" if sig["H"] is None else
                          f"last changed {raw['churn']['days_since_change']} days ago, "
                          f"{raw['churn']['commits_in_window']} commit(s) in {opts['window_days']} days")
        else:
            sig["H"], basis["H"] = None, "not a git repository"
        # B
        danger_words = opts["danger_words"]
        danger = has_word(path, danger_words)
        n_in = fan_in(path, importers) if importers is not None else None
        if isinstance(ov.get("blast"), (int, float)):
            sig["B"], basis["B"] = float(ov["blast"]), ov.get("blast_reason") or "set by the skill from the repo"
        else:
            parts = []
            if n_in is not None:
                parts.append((fan_in_score(n_in), f"imported by {n_in} file(s) (heuristic)"))
            if danger:
                parts.append((DANGER_SCORE, "path names a privileged or irreversible operation"))
            if parts:
                sig["B"], basis["B"] = max(parts)[0], max(parts)[1]
            else:
                sig["B"], basis["B"] = None, "no import index and no danger keyword"
        raw["fan_in"] = n_in
        # D
        if isinstance(ov.get("defects"), int):
            raw["defects"], sig["D"] = ov["defects"], defect_score(ov["defects"])
            basis["D"] = f"{ov['defects']} defect(s) from the tracker"
        elif queried:
            raw["defects"], sig["D"], basis["D"] = 0, 0.0, "tracker queried, no defects found for this file"
        elif hist_defects is not None:
            n = sum(1 for ts, subj in hist_defects.get(path, []) if FIX_COMMIT.search(subj))
            raw["defects"], sig["D"], basis["D"] = n, defect_score(n), f"{n} fix commit(s) in {DEFECT_WINDOW_DAYS} days"
        else:
            sig["D"], basis["D"] = None, "no tracker data and git defect counting not requested"
        avail = {k: v for k, v in sig.items() if v is not None}
        total_w = sum(weights[k] for k in avail)
        if total_w <= 0:
            raise InputError(f"no signal with a positive weight is available for {path}")
        risk = round(sum(weights[k] * v for k, v in avail.items()) / total_w, 4)
        band = band_of(risk)
        promoted = False
        pct = g["pct"]
        if band == "LOW" and sig["B"] is not None and sig["B"] >= FLOOR_BLAST and pct is not None and pct <= opts["floor_pct"]:
            band, promoted = "MEDIUM", True
        scored.append({"path": path, "package": g.get("package"), "uncovered": g["uncovered"], "pct": pct,
                       "metric": g.get("metric", "lines"), "signals": sig, "basis": basis, "assumed": assumed,
                       "raw": raw, "risk": risk, "band": band, "promoted_by_floor": promoted,
                       "label": ov.get("label"), "why": ov.get("why"), "test_first": ov.get("test_first")})
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    scored.sort(key=lambda s: (order[s["band"]], -s["uncovered"], -s["risk"], s["path"]))
    for i, s in enumerate(scored, 1):
        s["rank"] = i
    return scored


def main(argv=None):
    ap = argparse.ArgumentParser(description="Score coverage gaps by risk")
    ap.add_argument("--gaps", type=Path, required=True)
    ap.add_argument("--root", type=Path, default=Path.cwd())
    ap.add_argument("--signals", type=Path)
    ap.add_argument("--weights")
    ap.add_argument("--critical-glob", action="append", default=[])
    ap.add_argument("--low-glob", action="append", default=[])
    ap.add_argument("--danger-keyword", action="append", default=[])
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--diff-base")
    ap.add_argument("--no-diff", action="store_true")
    ap.add_argument("--window-days", type=int, default=90)
    ap.add_argument("--git-defects", action="store_true")
    ap.add_argument("--max-gaps", type=int, default=200)
    ap.add_argument("--floor-pct", type=float, default=5.0)
    ap.add_argument("--now")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)

    if not args.root.is_dir():
        print(f"error: --root {args.root} is not a folder", file=sys.stderr)
        return 2
    try:
        now = (datetime.datetime.fromisoformat(args.now.replace("Z", "+00:00")) if args.now
               else datetime.datetime.now(datetime.timezone.utc))
        if now.tzinfo is None:
            now = now.replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        print("error: --now must be an ISO date or time", file=sys.stderr)
        return 2
    try:
        data = json.loads(args.gaps.read_text(encoding="utf-8"))
        sig_doc = json.loads(args.signals.read_text(encoding="utf-8")) if args.signals else {}
    except (OSError, UnicodeDecodeError) as e:
        print(f"error: cannot read input: {e}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"error: invalid JSON: {e}", file=sys.stderr)
        return 1
    try:
        weights = parse_weights(args.weights)
        gaps, source, warnings = load_gaps(data)
        if args.include:
            gaps = [g for g in gaps if matches(g["path"], args.include)]
        if not gaps:
            raise InputError("the gap list is empty after filtering; there is nothing to rank")
        if len(gaps) > args.max_gaps:
            gaps.sort(key=lambda g: (-g["uncovered"], g["path"]))
            warnings.append(f"{len(gaps)} gaps found; only the {args.max_gaps} largest were scored (--max-gaps)")
            gaps = gaps[:args.max_gaps]
        overrides = (sig_doc.get("files") or {}) if isinstance(sig_doc, dict) else {}
        queried = bool(sig_doc.get("defects_queried")) if isinstance(sig_doc, dict) else False
        opts = {"weights": weights, "critical_globs": args.critical_glob, "low_globs": args.low_glob,
                "danger_words": tuple(w.lower() for w in args.danger_keyword) or DANGER_WORDS,
                "window_days": args.window_days, "floor_pct": args.floor_pct}
        git = Git(args.root, now)
        hist = hist_defects = changed = None
        base = None
        if git.ok:
            hist = git.history(max(args.window_days, DEFECT_WINDOW_DAYS))
            hist_defects = hist if args.git_defects else None
            if args.no_diff:
                changed = set()
            else:
                base = git.base(args.diff_base)
                if not base:
                    warnings.append("no base branch found; only uncommitted changes count as 'in the diff'")
                changed = git.changed(base)
        else:
            warnings.append("not a git repository: the churn signal (H) is dropped and re-normalised")
            changed = set()
        importers = build_import_index(args.root)
        if importers is None:
            warnings.append("no source files found under --root: blast radius uses danger keywords only")
        scored = score(gaps, args.root, opts, now, overrides, queried, git, importers, changed, hist, hist_defects)
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": [str(e)]}, indent=2))
        return 1

    availability = {}
    for k in "CHBD":
        have = sum(1 for s in scored if s["signals"][k] is not None)
        availability[k] = {"name": SIGNAL_NAMES[k], "weight": weights[k], "available_for": have, "of": len(scored)}
        if have == 0:
            warnings.append(f"signal {k} ({SIGNAL_NAMES[k]}) is unavailable for every gap and was dropped")
        elif have < len(scored):
            warnings.append(f"signal {k} ({SIGNAL_NAMES[k]}) is available for {have} of {len(scored)} gaps")
    counts = {b: sum(1 for s in scored if s["band"] == b) for b in ("HIGH", "MEDIUM", "LOW")}
    doc = {"schema": SCHEMA, "generated_at": now.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
           "source": source, "weights": weights, "weights_are_default": args.weights is None,
           "bands": {"HIGH": f">= {HIGH_AT}", "MEDIUM": f">= {MEDIUM_AT}", "LOW": f"< {MEDIUM_AT}"},
           "floor": {"blast_at_least": FLOOR_BLAST, "pct_at_most": args.floor_pct, "minimum_band": "MEDIUM"},
           "window_days": args.window_days, "diff_base": base, "signal_availability": availability,
           "defects_source": ("tracker" if (queried or any(isinstance(v, dict) and "defects" in v for v in overrides.values()))
                              else "git fix commits" if args.git_defects else None),
           "critical_globs": args.critical_glob, "low_globs": args.low_glob,
           "commands": git.commands, "counts": counts, "total_uncovered": sum(s["uncovered"] for s in scored),
           "gaps": scored, "warnings": warnings}
    result = {"ok": True, "schema": SCHEMA, "counts": counts, "scored": len(scored),
              "signals_dropped": [k for k in "CHBD" if availability[k]["available_for"] == 0],
              "floor_promotions": sum(1 for s in scored if s["promoted_by_floor"]),
              "assumed_criticality": sum(1 for s in scored if "C" in s["assumed"]),
              "top": [{"rank": s["rank"], "path": s["path"], "band": s["band"], "risk": s["risk"]} for s in scored[:5]],
              "warnings": warnings, "written": None}
    if args.out:
        try:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        except OSError as e:
            print(f"error: cannot write {args.out}: {e}", file=sys.stderr)
            return 2
        result["written"] = str(args.out)
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
