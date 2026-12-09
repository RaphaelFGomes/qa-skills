#!/usr/bin/env python3
"""Parse Locust's --csv output into the normalised load-test results JSON.

Reads a run plan (references/report-format.md) that lists one or more Locust runs by CSV prefix,
then reads each run's <prefix>_stats.csv (required), <prefix>_failures.csv,
<prefix>_stats_history.csv and <prefix>_exceptions.csv (optional), and writes one results file
for scripts/render_report.py. Python 3.9+ standard library only. Works with the CSV layout of
Locust 2.x (failures.csv gained "First Seen"/"Last Seen" in 2.44; both layouts are accepted).

usage: parse_locust.py <plan.json> [--out results.json]

  --out   where to write the results (default: results.json next to the plan)

Exit codes: 0 = ok, 1 = validation errors (bad plan, unreadable CSV content), 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors go to stderr.
"""

import argparse
import ast
import csv
import http
import io
import json
import math
import re
import sys
from pathlib import Path

SCHEMA = "qa-perf-results/1"
TEST_TYPES = {"load", "stress", "spike", "soak", "scalability"}
MAX_TIMELINE_POINTS = 240
PASS_THROUGH = ("title", "subtitle", "testType", "generatedAt", "environment", "model", "profile", "slos", "notes")


class PlanError(Exception):
    pass


# ---------- small helpers ----------

def num(value):
    """A CSV cell as a float, or None for blanks and Locust's 'N/A'."""
    if value is None:
        return None
    value = str(value).strip()
    if value in ("", "N/A", "None", "nan"):
        return None
    try:
        out = float(value)
    except ValueError:
        return None
    return out if math.isfinite(out) else None


def r1(v):
    return None if v is None else round(v, 1)


def r2(v):
    return None if v is None else round(v, 2)


def pct(part, whole):
    return round(part / whole * 100, 2) if whole else None


def read_rows(path):
    """Rows of a Locust CSV as dicts. Accepts a BOM, CRLF and the stray CR of old Windows output."""
    text = path.read_text(encoding="utf-8-sig", errors="replace").replace("\r\r\n", "\n")
    rows = list(csv.DictReader(io.StringIO(text, newline="")))
    return [r for r in rows if any((v or "").strip() for v in r.values() if isinstance(v, str))]


def percentile_column(row, label):
    """Locust names percentile columns '95%', '99.9%' (2.48 fixed '55.0%'-style labels)."""
    for key in (label, label.replace("%", ".0%")):
        if key in row:
            return num(row[key])
    return None


# ---------- errors ----------

def humanize_error(raw):
    """Turn Locust's repr()-style error strings into a short, groupable label."""
    text = (raw or "").strip()
    m = re.match(r"^CatchResponseError\((.*)\)$", text, re.S)
    if m:
        inner = m.group(1).strip()
        try:
            inner = str(ast.literal_eval(inner))
        except (ValueError, SyntaxError):
            inner = inner.strip("'\"")
        return humanize_error(inner) if re.match(r"^\w+(Error|Exception)\(", inner) else inner[:160]
    m = re.search(r"(\d{3}) (?:Client|Server) Error: (.*?)(?: for url:|'\)|\"\)|$)", text)
    if m:
        return f"HTTP {m.group(1)} {m.group(2).strip()}".strip()
    m = re.search(r"BadStatusCode\(.*?code=(\d{3})", text)
    if m:
        code = int(m.group(1))
        try:
            phrase = http.HTTPStatus(code).phrase
        except ValueError:
            phrase = ""
        return f"HTTP {code} {phrase}".strip()
    cls_m = re.match(r"^([A-Za-z_][\w.]*)\(", text)
    cls = cls_m.group(1).rsplit(".", 1)[-1] if cls_m else None
    m = re.search(r"IncompleteRead\((\d+) bytes read, (\d+) more expected\)", text)
    if m:
        got, more = int(m.group(1)), int(m.group(2))
        return f"{cls or 'Error'}: IncompleteRead ({got} of {got + more} bytes)"
    for needle, label in (
        ("Connection refused", "Connection refused"),
        ("Connection reset", "Connection reset by peer"),
        ("RemoteDisconnected", "Remote end closed the connection"),
        ("Read timed out", "Read timed out"),
        ("timed out", "Timed out"),
        ("Name or service not known", "DNS lookup failed"),
        ("nodename nor servname", "DNS lookup failed"),
        ("getaddrinfo failed", "DNS lookup failed"),
        ("CERTIFICATE_VERIFY_FAILED", "TLS certificate verification failed"),
        ("Operation not permitted", "Operation not permitted (blocked by a sandbox or proxy?)"),
        ("Max retries exceeded", "Could not connect"),
    ):
        if needle in text:
            return f"{cls}: {label}" if cls else label
    if cls:
        inner = text[len(cls_m.group(0)):-1] if text.endswith(")") else text[len(cls_m.group(0)):]
        inner = inner.strip().strip("'\"")
        return f"{cls}: {inner[:120]}" if inner else cls
    return text[:160] or "unknown error"


def read_failures(prefix):
    path = Path(f"{prefix}_failures.csv")
    if not path.is_file():
        return []
    out = []
    for row in read_rows(path):
        occ = num(row.get("Occurrences"))
        if not occ:
            continue
        endpoint = f"{(row.get('Method') or '').strip()} {(row.get('Name') or '').strip()}".strip()
        raw = row.get("Error") or ""
        out.append({"error": humanize_error(raw), "endpoint": endpoint, "occurrences": int(occ), "raw": raw[:300]})
    return out


def read_exceptions(prefix):
    path = Path(f"{prefix}_exceptions.csv")
    if not path.is_file():
        return []
    out = []
    for row in read_rows(path):
        count = num(row.get("Count"))
        if count:
            out.append({"message": (row.get("Message") or "").strip()[:200], "count": int(count)})
    return out


# ---------- stats ----------

def metrics_from_row(row):
    requests = num(row.get("Request Count")) or 0
    failures = num(row.get("Failure Count")) or 0
    p50 = percentile_column(row, "50%")
    return {
        "requests": int(requests),
        "failures": int(failures),
        "errorRatePct": pct(failures, requests),
        "rps": r2(num(row.get("Requests/s"))),
        "avgMs": r1(num(row.get("Average Response Time"))),
        "minMs": r1(num(row.get("Min Response Time"))) if requests else None,
        "p50Ms": r1(p50 if p50 is not None else num(row.get("Median Response Time"))) if requests else None,
        "p90Ms": r1(percentile_column(row, "90%")),
        "p95Ms": r1(percentile_column(row, "95%")),
        "p99Ms": r1(percentile_column(row, "99%")),
        "maxMs": r1(num(row.get("Max Response Time"))) if requests else None,
    }


def read_stats(prefix):
    path = Path(f"{prefix}_stats.csv")
    if not path.is_file():
        raise FileNotFoundError(f"{path} not found (was Locust run with --csv {prefix}?)")
    rows = read_rows(path)
    required = {"Name", "Request Count", "Failure Count"}
    if not rows or not required.issubset(rows[0].keys()):
        raise PlanError(f"{path} does not look like a Locust stats CSV (columns {sorted(required)} missing)")
    aggregate, endpoints = None, []
    for row in rows:
        name = (row.get("Name") or "").strip()
        if name == "Aggregated":
            aggregate = metrics_from_row(row)
            continue
        method = (row.get("Type") or "").strip()
        ep = {"name": f"{method} {name}".strip()}
        ep.update(metrics_from_row(row))
        endpoints.append(ep)
    if aggregate is None:
        raise PlanError(f"{path} has no 'Aggregated' row")
    return aggregate, endpoints


def read_history(prefix):
    """Aggregated rows of <prefix>_stats_history.csv as (t, users, total_requests, total_failures, p50, p95, p99).

    Percentiles are only meaningful when Locust ran with --csv-full-history: then the Aggregated row
    carries rolling ~10 s percentiles. Without it they are cumulative since the start, so they are dropped.
    """
    path = Path(f"{prefix}_stats_history.csv")
    if not path.is_file():
        return None, False
    rows = read_rows(path)
    full = any((r.get("Name") or "").strip() not in ("Aggregated", "") for r in rows)
    out = []
    for r in rows:
        if (r.get("Name") or "").strip() != "Aggregated":
            continue
        ts = num(r.get("Timestamp"))
        if ts is None:
            continue
        def p(label):
            v = percentile_column(r, label) if full else None
            return v if v else None  # 0 means "no request in the window"
        out.append((ts, num(r.get("User Count")) or 0, num(r.get("Total Request Count")) or 0,
                    num(r.get("Total Failure Count")) or 0, p("50%"), p("95%"), p("99%")))
    out.sort(key=lambda x: x[0])
    return out, full


def timeline_from_history(hist, full):
    if not hist or len(hist) < 2:
        return None
    t0 = hist[0][0]
    steps = []
    for prev, cur in zip(hist, hist[1:]):
        dt = cur[0] - prev[0]
        if dt <= 0:
            continue
        steps.append({"t": cur[0] - t0, "dt": dt, "users": cur[1], "dreq": max(0.0, cur[2] - prev[2]),
                      "dfail": max(0.0, cur[3] - prev[3]), "p95": cur[5]})
    if not steps:
        return None
    size = max(1, math.ceil(len(steps) / MAX_TIMELINE_POINTS))
    points = []
    for i in range(0, len(steps), size):
        chunk = steps[i:i + size]
        dt = sum(c["dt"] for c in chunk)
        dreq = sum(c["dreq"] for c in chunk)
        dfail = sum(c["dfail"] for c in chunk)
        p95s = [c["p95"] for c in chunk if c["p95"] is not None]
        points.append({
            "t": round(chunk[-1]["t"], 1),
            "users": int(chunk[-1]["users"]),
            "rps": round(dreq / dt, 2),
            "p95Ms": max(p95s) if p95s else None,
            "errorRatePct": pct(dfail, dreq) if dreq else None,
        })
    interval = sum(s["dt"] for s in steps) / len(steps) * size
    return {"intervalS": round(interval, 1), "p95": "rolling" if full else "cumulative", "points": points}


def phase_stats(hist, full, phase):
    """Requests and failures are exact (cumulative counters); percentiles are approximate."""
    if not hist:
        raise PlanError(f"phase '{phase.get('label')}' needs <prefix>_stats_history.csv")
    t0 = hist[0][0]
    rel = [(h[0] - t0,) + h[1:] for h in hist]
    start, end = phase["fromS"], phase["toS"]
    before = [h for h in rel if h[0] <= start]
    upto = [h for h in rel if h[0] <= end]
    inside = [h for h in rel if start < h[0] <= end]
    if not inside:
        raise PlanError(f"phase '{phase.get('label')}' ({start}-{end} s) has no samples in the history file")
    base = before[-1] if before else (0, 0, 0, 0, None, None, None)
    last = upto[-1]
    requests = max(0.0, last[2] - base[2])
    failures = max(0.0, last[3] - base[3])
    duration = last[0] - base[0] or (end - start)

    def median(idx):
        vals = sorted(h[idx] for h in inside if h[idx] is not None)
        if not vals:
            return None
        mid = len(vals) // 2
        return vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2

    out = {
        "label": str(phase["label"]),
        "fromS": start,
        "toS": end,
        "users": phase.get("users") if phase.get("users") is not None else int(max(h[1] for h in inside)),
        "requests": int(requests),
        "failures": int(failures),
        "errorRatePct": pct(failures, requests),
        "rps": round(requests / duration, 2) if duration else None,
        "p50Ms": r1(median(4)) if full else None,
        "p95Ms": r1(median(5)) if full else None,
        "p99Ms": r1(median(6)) if full else None,
        "durationS": round(duration, 1),
        "approx": True,
    }
    if phase.get("targetRate") is not None:
        out["targetRate"] = phase["targetRate"]
    return out


# ---------- plan ----------

def load_plan(path):
    try:
        plan = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise PlanError(f"{path} is not valid JSON: {e}")
    if not isinstance(plan, dict):
        raise PlanError("the plan must be a JSON object")
    problems = []
    if not str(plan.get("title", "")).strip():
        problems.append("plan.title is required")
    if plan.get("testType") not in TEST_TYPES:
        problems.append(f"plan.testType must be one of {sorted(TEST_TYPES)}")
    runs = plan.get("runs")
    if not isinstance(runs, list) or not runs:
        problems.append("plan.runs must list at least one run")
        runs = []
    for i, run in enumerate(runs):
        if not isinstance(run, dict) or not str(run.get("csvPrefix", "")).strip():
            problems.append(f"plan.runs[{i}].csvPrefix is required (the value given to --csv)")
        elif not str(run.get("label", "")).strip():
            problems.append(f"plan.runs[{i}].label is required")
    phases = plan.get("phases") or []
    if phases and len(runs) != 1:
        problems.append("plan.phases need exactly one run")
    for i, ph in enumerate(phases):
        ok = isinstance(ph, dict) and str(ph.get("label", "")).strip()
        ok = ok and all(isinstance(ph.get(k), (int, float)) for k in ("fromS", "toS")) and ph["toS"] > ph["fromS"]
        if not ok:
            problems.append(f"plan.phases[{i}] needs a label and numeric fromS < toS")
    if problems:
        raise PlanError("; ".join(problems))
    return plan


def resolve(prefix, base):
    p = Path(prefix)
    return p if p.is_absolute() else base / p


def build_results(plan, base):
    runs = plan["runs"]
    stages, all_script_errors = [], []
    single = None
    for run in runs:
        prefix = resolve(run["csvPrefix"], base)
        aggregate, endpoints = read_stats(prefix)
        errors = read_failures(prefix)
        all_script_errors += read_exceptions(prefix)
        hist, full = read_history(prefix)
        if hist and len(hist) >= 2:
            aggregate["durationS"] = round(hist[-1][0] - hist[0][0], 1)
        elif aggregate.get("rps"):
            aggregate["durationS"] = round(aggregate["requests"] / aggregate["rps"], 1)
        stage = {"label": str(run["label"]), **aggregate, "endpoints": endpoints, "errors": errors}
        for key in ("users", "spawnRate", "targetRate"):
            if run.get(key) is not None:
                stage[key] = run[key]
        stages.append(stage)
        single = (aggregate, endpoints, errors, hist, full)

    results = {"schema": SCHEMA}
    for key in PASS_THROUGH:
        if key in plan:
            results[key] = plan[key]
    results["tool"] = {"name": "locust", "version": str((plan.get("tool") or {}).get("version") or "") or None}
    results.setdefault("model", "closed")
    results.setdefault("slos", {})
    results["generator"] = {"warnings": list(plan.get("generatorWarnings") or []), "scriptErrors": all_script_errors}

    if len(runs) == 1:
        aggregate, endpoints, errors, hist, full = single
        results["summary"] = aggregate
        results["endpoints"] = endpoints
        results["errors"] = errors
        timeline = timeline_from_history(hist, full)
        if timeline:
            results["timeline"] = timeline
        phases = plan.get("phases") or []
        results["stages"] = [phase_stats(hist, full, ph) for ph in phases]
        if phases and not full:
            results.setdefault("notes", [])
            results["notes"] = list(results["notes"]) + [
                "Phase percentiles need --csv-full-history; only counts and rates are shown per phase."]
    else:
        results["summary"] = None
        results["stages"] = stages
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description="Parse Locust CSV output into load-test results JSON")
    ap.add_argument("plan", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    try:
        plan = load_plan(args.plan)
        results = build_results(plan, args.plan.resolve().parent)
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except PlanError as e:
        print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": [str(e)]}, indent=2))
        return 1

    out = args.out or args.plan.resolve().parent / "results.json"
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError as e:
        print(f"error: cannot write {out}: {e}", file=sys.stderr)
        return 2
    head = results["summary"] or {}
    summary = {
        "ok": True,
        "runs": len(plan["runs"]),
        "stages": len(results.get("stages") or []),
        "requests": head.get("requests") if head else sum(s.get("requests", 0) for s in results["stages"]),
        "failures": head.get("failures") if head else sum(s.get("failures", 0) for s in results["stages"]),
        "endpoints": len(results.get("endpoints") or []),
        "errorKinds": len(results.get("errors") or []),
        "timelinePoints": len((results.get("timeline") or {}).get("points") or []),
        "scriptErrors": sum(e["count"] for e in results["generator"]["scriptErrors"]),
        "written": [str(out)],
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
