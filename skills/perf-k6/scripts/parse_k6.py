#!/usr/bin/env python3
"""Parse k6 results into the normalised load-test results JSON.

Reads a run plan (references/report-format.md) that lists one or more k6 runs. For each run:

  summary  (required) the end-of-test summary as JSON. Three shapes are accepted:
           - --summary-export=<file>        (the default shape in k6 0.x, 1.x and 2.x)
           - JSON.stringify(data) from a handleSummary(data) function
           - the opt-in machine-readable summary (--new-machine-readable-summary, k6 1.5+)
  points   (optional) the --out json=<file> output, plain or gzipped. Gives the per-endpoint
           breakdown, the error breakdown, the timeline and the phase windows.

Python 3.9+ standard library only. Writes one results file for scripts/render_report.py.

usage: parse_k6.py <plan.json> [--out results.json]

Exit codes: 0 = ok, 1 = validation errors (bad plan, unrecognised content), 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors go to stderr.
"""

import argparse
import gzip
import http
import json
import math
import re
import sys
from array import array
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "qa-perf-results/1"
TEST_TYPES = {"load", "stress", "spike", "soak", "scalability"}
MAX_TIMELINE_POINTS = 120
PASS_THROUGH = ("title", "subtitle", "testType", "generatedAt", "environment", "model", "profile", "slos", "notes")
WANTED = ("http_req_duration", "http_req_failed", "vus", "dropped_iterations")
TIME_RE = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(\.\d+)?(Z|[+-]\d\d:?\d\d)?$")


class PlanError(Exception):
    pass


def num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def r1(v):
    return None if v is None else round(v, 1)


def r2(v):
    return None if v is None else round(v, 2)


def pct(part, whole):
    return round(part / whole * 100, 2) if whole else None


def percentile(sorted_values, p):
    """k6's own method (metrics.TrendSink.P): linear interpolation between closest ranks."""
    n = len(sorted_values)
    if n == 0:
        return None
    if n == 1:
        return sorted_values[0]
    i = p * (n - 1)
    lo, hi = sorted_values[int(math.floor(i))], sorted_values[int(math.ceil(i))]
    return lo + (hi - lo) * (i - math.floor(i))


# ---------- summary ----------

def summary_shape(doc):
    if not isinstance(doc, dict):
        raise PlanError("the summary file must contain a JSON object")
    if isinstance(doc.get("results"), dict) and "version" in doc:
        return "machine-readable"
    metrics = doc.get("metrics")
    if not isinstance(metrics, dict):
        raise PlanError("the summary has no 'metrics' object: is it a k6 --summary-export or handleSummary() file?")
    if any(isinstance(m, dict) and isinstance(m.get("values"), dict) for m in metrics.values()):
        return "handle-summary"
    return "summary-export"


def metric_table(doc, shape):
    """{metric name: (values dict, thresholds dict {expression: ok})} for any summary shape."""
    out = {}
    if shape == "machine-readable":
        for m in (doc.get("results") or {}).get("metrics") or []:
            if isinstance(m, dict) and m.get("name"):
                values = dict(m.get("values") or {})
                if m.get("type") == "rate" and "matches" in values:
                    values.setdefault("passes", values.get("matches"))
                    values.setdefault("fails", (values.get("total") or 0) - (values.get("matches") or 0))
                out[m["name"]] = (values, {})
        return out
    for name, m in doc["metrics"].items():
        if not isinstance(m, dict):
            continue
        if shape == "handle-summary":
            values = dict(m.get("values") or {})
            thresholds = {k: bool(v.get("ok")) for k, v in (m.get("thresholds") or {}).items() if isinstance(v, dict)}
        else:
            values = {k: v for k, v in m.items() if k != "thresholds"}
            if "value" in values and "passes" in values:  # rate metrics: 'value' is the rate
                values["rate"] = values["value"]
            # In --summary-export, a threshold's value is true when it FAILED.
            thresholds = {k: not bool(v) for k, v in (m.get("thresholds") or {}).items()}
        out[name] = (values, thresholds)
    return out


def checks_from(doc, shape):
    if shape == "machine-readable":
        res = ((doc.get("results") or {}).get("checks") or {}).get("results") or []
        return [{"name": c.get("name"), "passes": int(c.get("passes") or 0), "fails": int(c.get("fails") or 0)}
                for c in res if isinstance(c, dict)]
    out = []

    def walk(group, trail):
        checks = group.get("checks") or []
        checks = checks.values() if isinstance(checks, dict) else checks
        for c in checks:
            if isinstance(c, dict):
                name = " › ".join(trail + [str(c.get("name"))])
                out.append({"name": name, "passes": int(c.get("passes") or 0), "fails": int(c.get("fails") or 0)})
        groups = group.get("groups") or []
        groups = groups.values() if isinstance(groups, dict) else groups
        for g in groups:
            if isinstance(g, dict):
                walk(g, trail + [str(g.get("name"))])

    if isinstance(doc.get("root_group"), dict):
        walk(doc["root_group"], [])
    return out


def submetric_tags(key):
    m = re.match(r"^([a-z_][\w]*)\{(.*)\}$", key)
    if not m:
        return None, {}
    tags = {}
    for part in re.split(r",(?=[^,:]+:)", m.group(2)):
        k, _, v = part.partition(":")
        tags[k.strip()] = v.strip()
    return m.group(1), tags


def read_summary(path):
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise PlanError(f"{path} is not valid JSON: {e}")
    shape = summary_shape(doc)
    table = metric_table(doc, shape)

    def val(metric, key):
        return num((table.get(metric) or ({}, {}))[0].get(key))

    requests = val("http_reqs", "count")
    rate = val("http_reqs", "rate")
    failures = val("http_req_failed", "passes")
    fail_rate = val("http_req_failed", "rate")
    if shape == "handle-summary":
        duration = num((doc.get("state") or {}).get("testRunDurationMs"))
        duration = duration / 1000 if duration else None
    elif shape == "machine-readable":
        duration = num((doc.get("config") or {}).get("duration"))
    else:
        duration = requests / rate if requests and rate else None
    if rate is None and requests and duration:
        rate = requests / duration  # the machine-readable summary has no counter rates
    summary = {
        "requests": int(requests) if requests is not None else None,
        "failures": int(failures) if failures is not None else None,
        "errorRatePct": round(fail_rate * 100, 2) if fail_rate is not None else (
            pct(failures, requests) if failures is not None else None),
        "rps": r2(rate),
        "avgMs": r1(val("http_req_duration", "avg")),
        "minMs": r1(val("http_req_duration", "min")),
        "p50Ms": r1(val("http_req_duration", "med")),
        "p90Ms": r1(val("http_req_duration", "p(90)")),
        "p95Ms": r1(val("http_req_duration", "p(95)")),
        "p99Ms": r1(val("http_req_duration", "p(99)")),
        "maxMs": r1(val("http_req_duration", "max")),
        "durationS": r1(duration),
    }
    thresholds = []
    for name, (_, ths) in sorted(table.items()):
        for expr, ok in ths.items():
            thresholds.append({"metric": name, "expression": expr, "ok": ok})
    # Per-endpoint figures from sub-metrics ('http_req_duration{name:GET /books}'), used when there are no points.
    sub = {}
    for name, (values, _) in table.items():
        base, tags = submetric_tags(name)
        if not base or "name" not in tags:
            continue
        label = f"{tags['method']} {tags['name']}" if "method" in tags else tags["name"]
        ep = sub.setdefault(label, {"name": label})
        if base == "http_req_duration":
            ep.update({"avgMs": r1(num(values.get("avg"))), "p50Ms": r1(num(values.get("med"))),
                       "p90Ms": r1(num(values.get("p(90)"))), "p95Ms": r1(num(values.get("p(95)"))),
                       "p99Ms": r1(num(values.get("p(99)"))), "maxMs": r1(num(values.get("max")))})
        elif base == "http_req_failed":
            ep["failures"] = int(values.get("passes") or 0)
            if num(values.get("rate")) is not None:
                ep["errorRatePct"] = round(values["rate"] * 100, 2)
        elif base == "http_reqs":
            ep["requests"] = int(values.get("count") or 0)
            ep["rps"] = r2(num(values.get("rate")))
    extras = {
        "shape": shape,
        "vusMax": val("vus_max", "max") or val("vus_max", "value") or val("vus", "max"),
        "droppedIterations": int(val("dropped_iterations", "count") or 0),
        "checks": checks_from(doc, shape),
        "thresholds": thresholds,
        "subEndpoints": [e for e in sub.values() if len(e) > 1],
        "k6Version": ((doc.get("metadata") or {}).get("k6Version") if shape == "machine-readable" else None),
    }
    return summary, extras


# ---------- points (--out json) ----------

_epoch_cache = {}


def to_epoch(stamp):
    m = TIME_RE.match(stamp)
    if not m:
        raise ValueError(f"unrecognised timestamp {stamp!r}")
    base, frac, tz = m.group(1), m.group(2) or "", m.group(3) or "Z"
    key = (base, tz)
    epoch = _epoch_cache.get(key)
    if epoch is None:
        offset = "+00:00" if tz == "Z" else (tz if ":" in tz else tz[:3] + ":" + tz[3:])
        epoch = datetime.fromisoformat(base + offset).timestamp()
        if len(_epoch_cache) > 100000:
            _epoch_cache.clear()
        _epoch_cache[key] = epoch
    return epoch + (float(frac) if frac else 0.0)


def open_points(path):
    with open(path, "rb") as fh:
        magic = fh.read(2)
    if magic == b"\x1f\x8b":
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return open(path, "r", encoding="utf-8", errors="replace")


# k6's documented network error codes (lib/netext/httpext/error_codes.go). The raw 'error' tag carries
# ports, addresses and URLs, so the code gives a better grouping key.
ERROR_CODES = {
    1000: "Unspecified network error", 1010: "Network error (non-TCP)", 1020: "Invalid URL",
    1050: "Request timeout", 1100: "DNS error", 1101: "DNS lookup failed (no such host)",
    1110: "Target IP blocked by k6 (blacklistIPs)", 1111: "Hostname blocked by k6 (blockHostnames)",
    1200: "TCP error", 1201: "TCP broken pipe", 1202: "TCP error (unknown errno)", 1210: "TCP dial error",
    1211: "TCP dial timeout", 1212: "Connection refused", 1213: "TCP dial error (unknown errno)",
    1220: "Connection reset by peer", 1300: "TLS error", 1301: "TLS header error",
    1310: "TLS certificate signed by an unknown authority", 1311: "TLS certificate does not match the hostname",
    1701: "Response decompression error",
}


def error_label(tags):
    status = str(tags.get("status") or "")
    if status.isdigit() and int(status) >= 400:
        code = int(status)
        try:
            return f"HTTP {code} {http.HTTPStatus(code).phrase}"
        except ValueError:
            return f"HTTP {code}"
    code = str(tags.get("error_code") or "")
    if code.isdigit():
        n = int(code)
        name = ERROR_CODES.get(n) or ("HTTP/2 error" if 1600 <= n < 1700 else None)
        if name:
            return f"{name} (k6 error {n})"
    if tags.get("error"):
        return str(tags["error"])[:160]
    if code:
        return f"k6 error code {code}"
    if status == "0":
        return "No response (status 0)"
    return f"Unexpected response (status {status or 'unknown'})"


def endpoint_name(tags):
    name = tags.get("name") or tags.get("url") or "unknown"
    method = tags.get("method")
    return f"{method} {name}" if method and not str(name).startswith(f"{method} ") else str(name)


def read_points(path):
    names, index = [], {}
    t_dur, v_dur, e_dur = array("d"), array("d"), array("i")
    fails = []  # (t, endpoint index, label)
    vus = []    # (t, value)
    dropped = 0.0
    t_min = None
    needles = tuple(f'"{m}"' for m in WANTED)
    with open_points(path) as fh:
        for line in fh:
            # Cheap filter first: most lines are metrics this report does not use.
            if "Point" not in line or not any(n in line for n in needles):
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            metric = rec.get("metric")
            if rec.get("type") != "Point" or metric not in WANTED:
                continue
            data = rec.get("data") or {}
            try:
                t = to_epoch(str(data.get("time")))
            except ValueError:
                continue
            value = data.get("value")
            tags = data.get("tags") or {}
            t_min = t if t_min is None or t < t_min else t_min
            if metric == "http_req_duration":
                ep = endpoint_name(tags)
                if ep not in index:
                    index[ep] = len(names)
                    names.append(ep)
                t_dur.append(t)
                v_dur.append(float(value))
                e_dur.append(index[ep])
            elif metric == "http_req_failed" and value:
                ep = endpoint_name(tags)
                if ep not in index:
                    index[ep] = len(names)
                    names.append(ep)
                fails.append((t, index[ep], error_label(tags)))
            elif metric == "vus":
                vus.append((t, float(value)))
            elif metric == "dropped_iterations":
                dropped += float(value or 0)
    if t_min is None:
        raise PlanError(f"{path} has no k6 data points (is it the --out json output?)")
    return {"names": names, "t": t_dur, "v": v_dur, "e": e_dur, "fails": fails, "vus": sorted(vus),
            "dropped": int(dropped), "t0": t_min}


def window_metrics(pts, start=None, end=None):
    t0 = pts["t0"]
    lo = -math.inf if start is None else t0 + start
    hi = math.inf if end is None else t0 + end
    vals = sorted(v for t, v in zip(pts["t"], pts["v"]) if lo < t <= hi)
    nfail = sum(1 for t, _, _ in pts["fails"] if lo < t <= hi)
    n = len(vals)
    return vals, n, nfail


def endpoints_from_points(pts, duration):
    per = {i: [] for i in range(len(pts["names"]))}
    for v, e in zip(pts["v"], pts["e"]):
        per[e].append(v)
    fails = {}
    for _, e, _ in pts["fails"]:
        fails[e] = fails.get(e, 0) + 1
    out = []
    for i, name in enumerate(pts["names"]):
        vals = sorted(per[i])
        n = len(vals)
        if not n and not fails.get(i):
            continue
        out.append({
            "name": name, "requests": n, "failures": fails.get(i, 0), "errorRatePct": pct(fails.get(i, 0), n),
            "rps": r2(n / duration) if duration else None,
            "avgMs": r1(sum(vals) / n) if n else None, "minMs": r1(vals[0]) if n else None,
            "p50Ms": r1(percentile(vals, 0.5)), "p90Ms": r1(percentile(vals, 0.9)),
            "p95Ms": r1(percentile(vals, 0.95)), "p99Ms": r1(percentile(vals, 0.99)),
            "maxMs": r1(vals[-1]) if n else None,
        })
    return out


def errors_from_points(pts):
    groups = {}
    for _, e, label in pts["fails"]:
        key = (label, pts["names"][e])
        groups[key] = groups.get(key, 0) + 1
    return [{"error": k[0], "endpoint": k[1], "occurrences": v}
            for k, v in sorted(groups.items(), key=lambda kv: (-kv[1], kv[0]))]


def timeline_from_points(pts):
    if not pts["t"]:
        return None
    t0 = pts["t0"]
    span = max(pts["t"]) - t0
    interval = max(1, math.ceil(span / MAX_TIMELINE_POINTS))
    nb = int(span // interval) + 1
    buckets = [[] for _ in range(nb)]
    for t, v in zip(pts["t"], pts["v"]):
        buckets[min(nb - 1, int((t - t0) // interval))].append(v)
    fails = [0] * nb
    for t, _, _ in pts["fails"]:
        fails[min(nb - 1, max(0, int((t - t0) // interval)))] += 1
    users = [None] * nb
    for t, v in pts["vus"]:
        b = min(nb - 1, max(0, int((t - t0) // interval)))
        users[b] = v if users[b] is None else max(users[b], v)
    points = []
    last_users = 0
    for i in range(nb):
        vals = sorted(buckets[i])
        if users[i] is not None:
            last_users = users[i]
        points.append({
            "t": float((i + 1) * interval),
            "users": int(last_users),
            "rps": round(len(vals) / interval, 2),
            "p95Ms": r1(percentile(vals, 0.95)),
            "errorRatePct": pct(fails[i], len(vals)) if vals else None,
        })
    return {"intervalS": float(interval), "p95": "rolling", "points": points}


def phase_from_points(pts, phase):
    vals, n, nfail = window_metrics(pts, phase["fromS"], phase["toS"])
    duration = phase["toS"] - phase["fromS"]
    users = phase.get("users")
    if users is None:
        inside = [v for t, v in pts["vus"] if pts["t0"] + phase["fromS"] < t <= pts["t0"] + phase["toS"]]
        users = int(max(inside)) if inside else None
    out = {
        "label": str(phase["label"]), "fromS": phase["fromS"], "toS": phase["toS"], "users": users,
        "requests": n, "failures": nfail, "errorRatePct": pct(nfail, n),
        "rps": r2(n / duration) if duration else None,
        "avgMs": r1(sum(vals) / n) if n else None,
        "p50Ms": r1(percentile(vals, 0.5)), "p90Ms": r1(percentile(vals, 0.9)),
        "p95Ms": r1(percentile(vals, 0.95)), "p99Ms": r1(percentile(vals, 0.99)),
        "maxMs": r1(vals[-1]) if n else None, "durationS": round(duration, 1),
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
        if not isinstance(run, dict) or not str(run.get("summary", "")).strip():
            problems.append(f"plan.runs[{i}].summary is required (the --summary-export file)")
        elif not str(run.get("label", "")).strip():
            problems.append(f"plan.runs[{i}].label is required")
    phases = plan.get("phases") or []
    if phases and len(runs) != 1:
        problems.append("plan.phases need exactly one run")
    if phases and runs and isinstance(runs[0], dict) and not runs[0].get("points"):
        problems.append("plan.phases need the run's points file (--out json=...)")
    for i, ph in enumerate(phases):
        ok = isinstance(ph, dict) and str(ph.get("label", "")).strip()
        ok = ok and all(isinstance(ph.get(k), (int, float)) for k in ("fromS", "toS")) and ph["toS"] > ph["fromS"]
        if not ok:
            problems.append(f"plan.phases[{i}] needs a label and numeric fromS < toS")
    if problems:
        raise PlanError("; ".join(problems))
    return plan


def resolve(p, base):
    p = Path(p)
    return p if p.is_absolute() else base / p


def build_results(plan, base):
    runs = plan["runs"]
    stages, notes = [], list(plan.get("notes") or [])
    checks, thresholds, dropped, shapes = [], [], 0, set()
    single = None
    version = (plan.get("tool") or {}).get("version")
    for run in runs:
        summary, extras = read_summary(resolve(run["summary"], base))
        shapes.add(extras["shape"])
        version = version or extras["k6Version"]
        pts = read_points(resolve(run["points"], base)) if run.get("points") else None
        if pts:
            endpoints = endpoints_from_points(pts, summary.get("durationS"))
            errors = errors_from_points(pts)
            if summary.get("p99Ms") is None and pts["v"]:
                summary["p99Ms"] = r1(percentile(sorted(pts["v"]), 0.99))
                notes.append(f"{run['label']}: p99 computed from the raw data points (add p(99) to summaryTrendStats).")
        else:
            endpoints, errors = extras["subEndpoints"], []
        dropped += max(extras["droppedIterations"], pts["dropped"] if pts else 0)
        checks += checks_from_label(extras["checks"], run["label"], len(runs))
        thresholds += [dict(t, metric=t["metric"] if len(runs) == 1 else f"{t['metric']} ({run['label']})")
                       for t in extras["thresholds"]]
        stage = {"label": str(run["label"]), **summary, "endpoints": endpoints, "errors": errors}
        for key in ("users", "targetRate"):
            if run.get(key) is not None:
                stage[key] = run[key]
        if stage.get("users") is None and extras["vusMax"]:
            stage["users"] = int(extras["vusMax"])
        if (summary.get("failures") or 0) > 0 and not pts:
            notes.append(f"{run['label']}: {summary['failures']} requests failed; run k6 with --out json=... "
                         "to see which errors and endpoints.")
        stages.append(stage)
        single = (summary, endpoints, errors, pts)

    if "machine-readable" in shapes:
        notes.append("The machine-readable summary carries no thresholds and no p99; the report uses the raw "
                     "points where they were given.")
    results = {"schema": SCHEMA}
    for key in PASS_THROUGH:
        if key in plan:
            results[key] = plan[key]
    results["tool"] = {"name": "k6", "version": str(version) if version else None}
    results.setdefault("model", "closed")
    results.setdefault("slos", {})
    results["notes"] = notes
    results["checks"] = checks
    results["thresholds"] = thresholds
    results["generator"] = {"warnings": list(plan.get("generatorWarnings") or []), "droppedIterations": dropped}
    if len(runs) == 1:
        summary, endpoints, errors, pts = single
        results["summary"] = summary
        results["endpoints"] = endpoints
        results["errors"] = errors
        if pts:
            timeline = timeline_from_points(pts)
            if timeline:
                results["timeline"] = timeline
        results["stages"] = [phase_from_points(pts, ph) for ph in plan.get("phases") or []]
    else:
        results["summary"] = None
        results["stages"] = stages
    return results


def checks_from_label(checks, label, n_runs):
    if n_runs == 1:
        return checks
    return [dict(c, name=f"{c['name']} ({label})") for c in checks]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Parse k6 summary and JSON output into load-test results JSON")
    ap.add_argument("plan", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    try:
        plan = load_plan(args.plan)
        results = build_results(plan, args.plan.resolve().parent)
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
    stages = results.get("stages") or []
    print(json.dumps({
        "ok": True,
        "runs": len(plan["runs"]),
        "stages": len(stages),
        "requests": head.get("requests") if head else sum(s.get("requests") or 0 for s in stages),
        "failures": head.get("failures") if head else sum(s.get("failures") or 0 for s in stages),
        "endpoints": len(results.get("endpoints") or []),
        "errorKinds": len(results.get("errors") or []),
        "thresholdsFailed": sum(1 for t in results["thresholds"] if not t["ok"]),
        "droppedIterations": results["generator"]["droppedIterations"],
        "timelinePoints": len((results.get("timeline") or {}).get("points") or []),
        "written": [str(out)],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
