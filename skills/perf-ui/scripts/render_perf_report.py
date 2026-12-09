#!/usr/bin/env python3
"""Turn perf-ui measurements (JSON) into a self-contained HTML performance report.

The measurements file holds the raw samples exactly as the browser collectors returned them. This
script computes every derived number (medians, budget status, first-run and spread flags, API vs
browser split, compare deltas, the plain-language diagnosis), so the report never depends on
arithmetic done by hand. Python 3.9+ standard library only.

usage: render_perf_report.py <measurements.json | -> [--out REPORT.html] [--check]

  -           read the measurements from stdin
  --check     validate and print the summary, write nothing (used for the preview)
  --out       where to write the HTML (default: next to the input, same stem, .html)

Exit codes: 0 = ok (warnings may be present), 1 = validation errors, 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors and warnings go to stderr.
"""

import argparse
import html
import json
import re
import statistics
import sys
from pathlib import Path
from urllib.parse import urlsplit

# key, label, unit, default budget (good, poor) or None. Defaults are the Core Web Vitals / Web
# Vitals rating thresholds published by the web-vitals library (GoogleChrome/web-vitals, v6).
LOAD_METRICS = [
    ("ttfb", "Time to First Byte", "ms", (800, 1800)),
    ("fcp", "First Contentful Paint", "ms", (1800, 3000)),
    ("lcp", "Largest Contentful Paint", "ms", (2500, 4000)),
    ("cls", "Cumulative Layout Shift", "", (0.1, 0.25)),
    ("dcl", "DOMContentLoaded", "ms", None),
    ("load", "Load event", "ms", None),
    ("transfer_kb", "Transferred", "KB", None),
    ("requests", "Requests", "", None),
]
FLOW_METRICS = [
    ("inp", "Interaction latency (INP-style)", "ms", (200, 500)),
    ("step", "Time to result, per step", "ms", None),
]
METRIC_INFO = {k: (label, unit, default) for k, label, unit, default in LOAD_METRICS + FLOW_METRICS}
SUPPORT_KEYS = ("lcp", "cls")  # metrics a browser may not implement (collector reports `supported`)

ADAPTERS = {
    "chrome-devtools": "Chrome DevTools MCP",
    "playwright": "Playwright MCP",
    "safari": "Safari MCP",
    "manual": "Manual (browser console)",
}
WARN_FACTOR = 1.25      # a single-number budget: warn up to 25% over, fail beyond
MIN_RUNS = 3            # a median needs at least three samples
COLD_RATIO = 1.8        # first run this many times the median of the others -> flagged
SPREAD_RATIO = 0.5      # (max - min) / median above this -> "runs vary a lot"
SAME_PCT = 5            # compare: |delta| under this percentage -> "about the same"
SPLIT_PCT = 65          # one side at or above this share -> "most of the wait is ..."
# Perceived-wait scale for a step (rule of thumb: ~0.1 s feels instant, ~1 s keeps the flow).
VERDICTS = [(100, "instant", "good"), (300, "fast", "good"), (1000, "noticeable", "warn")]


class Invalid(Exception):
    pass


# ---------- small helpers ----------

def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def med(values):
    nums = [v for v in values if is_num(v)]
    return statistics.median(nums) if nums else None


def strip_query(url):
    if not isinstance(url, str):
        return url
    return re.split(r"[?#]", url, maxsplit=1)[0]


def url_path(url):
    try:
        return urlsplit(url).path.rstrip("/") or "/"
    except ValueError:
        return None


def fmt(value, unit):
    if value is None:
        return "—"
    if unit == "KB":
        if value >= 10000:
            return f"{value / 1024:,.2f} MB"
        return f"{value:,.0f} KB" if value >= 100 else f"{value:,.1f} KB"
    if unit == "ms":
        return f"{round(value):,} ms"
    if isinstance(value, float) and not value.is_integer():
        if value < 10:  # unitless scores such as CLS: up to 3 decimals, never rounded across a threshold
            return f"{value:.3f}".rstrip("0").rstrip(".")
        return f"{value:,.1f}"
    return f"{round(value):,}"


def status_of(value, budget):
    if budget is None:
        return "none"
    if value is None:
        return "na"
    good, poor = budget
    if value <= good:
        return "pass"
    if value <= poor:
        return "warn"
    return "fail"


def browser_name(ua):
    if not isinstance(ua, str) or not ua:
        return None
    for pattern, name in (
        (r"Edg/(\d+)", "Edge"),
        (r"Firefox/(\d+(?:\.\d+)?)", "Firefox"),
        (r"HeadlessChrome/(\d+)", "Chrome (headless)"),
        (r"Chrome/(\d+)", "Chrome"),
        (r"Version/(\d+(?:\.\d+)?).*Safari/", "Safari"),
    ):
        m = re.search(pattern, ua)
        if m:
            return f"{name} {m.group(1)}"
    if "AppleWebKit" in ua:
        return "WebKit"
    return None


# ---------- validation ----------

def need(cond, msg):
    if not cond:
        raise Invalid(msg)


def check_number_or_null(obj, key, where, errors):
    v = obj.get(key)
    if v is not None and not (is_num(v) and v >= 0):
        errors.append(f"{where}: '{key}' must be a number >= 0 or null, got {v!r}")


def parse_budgets(raw, errors):
    budgets = {k: info[2] for k, info in METRIC_INFO.items()}
    sources = {k: ("default" if info[2] else None) for k, info in METRIC_INFO.items()}
    if raw is None:
        return budgets, sources
    if not isinstance(raw, dict):
        errors.append("'budgets' must be an object")
        return budgets, sources
    for key, val in raw.items():
        if key not in METRIC_INFO:
            errors.append(f"budgets: unknown metric '{key}' (known: {', '.join(METRIC_INFO)})")
            continue
        if val is None:
            budgets[key], sources[key] = None, None
        elif is_num(val) and val > 0:
            budgets[key], sources[key] = (val, val * WARN_FACTOR), "config"
        elif (isinstance(val, list) and len(val) == 2 and all(is_num(x) and x > 0 for x in val)
              and val[0] <= val[1]):
            budgets[key], sources[key] = (val[0], val[1]), "config"
        else:
            errors.append(f"budgets.{key}: use a number, [good, poor] with good <= poor, or null")
    return budgets, sources


def validate(data):
    """Return a list of errors (empty when the measurements are usable)."""
    errors = []
    if not isinstance(data, dict):
        return ["the measurements must be a JSON object"]
    for key in ("title", "generated_at"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append(f"'{key}' is required (a non-empty string)")
    if data.get("adapter") not in ADAPTERS:
        errors.append(f"'adapter' must be one of {list(ADAPTERS)}")
    parse_budgets(data.get("budgets"), errors)
    if "conditions" in data and not isinstance(data["conditions"], dict):
        errors.append("'conditions' must be an object")
    if "notes" in data and not (isinstance(data["notes"], list) and all(isinstance(n, str) for n in data["notes"])):
        errors.append("'notes' must be a list of strings")
    targets = data.get("targets")
    if not isinstance(targets, list) or not 1 <= len(targets) <= 2:
        errors.append("'targets' must list one target, or two to compare")
        return errors
    for ti, t in enumerate(targets, start=1):
        where = f"target {ti}"
        if not isinstance(t, dict):
            errors.append(f"{where}: must be an object")
            continue
        if not isinstance(t.get("label"), str) or not t["label"].strip():
            errors.append(f"{where}: 'label' is required")
        else:
            where = f"target '{t['label']}'"
        if "loads" not in t and "flow" not in t:
            errors.append(f"{where}: needs 'loads', 'flow', or both")
        loads = t.get("loads")
        if loads is not None:
            if not isinstance(loads, list) or not all(isinstance(r, dict) for r in loads):
                errors.append(f"{where}: 'loads' must be a list of collector results")
            else:
                if len(loads) < MIN_RUNS:
                    errors.append(f"{where}: {len(loads)} load(s); at least {MIN_RUNS} are needed for a median")
                for ri, run in enumerate(loads, start=1):
                    rw = f"{where}, load {ri}"
                    for key, *_ in LOAD_METRICS:
                        check_number_or_null(run, key, rw, errors)
                    if run.get("hidden") is True:
                        errors.append(f"{rw}: measured while the page was hidden (paint metrics are wrong); measure it again with the window in front")
                    if "top" in run and not isinstance(run["top"], list):
                        errors.append(f"{rw}: 'top' must be a list")
        flow = t.get("flow")
        if flow is not None:
            if not isinstance(flow, dict):
                errors.append(f"{where}: 'flow' must be an object")
                continue
            steps = flow.get("steps")
            runs = flow.get("runs")
            if not isinstance(steps, list) or not steps or not all(isinstance(s, str) and s.strip() for s in steps):
                errors.append(f"{where}: flow 'steps' must be a non-empty list of step labels")
                continue
            if not isinstance(runs, list):
                errors.append(f"{where}: flow 'runs' must be a list (one list of step results per run)")
                continue
            if len(runs) < MIN_RUNS:
                errors.append(f"{where}: {len(runs)} flow run(s); at least {MIN_RUNS} are needed for a median")
            for ri, run in enumerate(runs, start=1):
                if not isinstance(run, list) or len(run) != len(steps):
                    errors.append(f"{where}, flow run {ri}: must hold exactly {len(steps)} step results")
                    continue
                for si, res in enumerate(run, start=1):
                    sw = f"{where}, flow run {ri}, step {si}"
                    if not isinstance(res, dict):
                        errors.append(f"{sw}: must be the probe's result object")
                        continue
                    for key in ("result_ms", "latency_ms", "api_ms"):
                        check_number_or_null(res, key, sw, errors)
                    if res.get("hidden") is True:
                        errors.append(f"{sw}: measured while the page was hidden; measure it again with the window in front")
                    if "error" in res:
                        errors.append(f"{sw}: the probe returned an error ({res['error']}); fix the step and measure it again")
        if "insights" in t:
            ins = t["insights"]
            if not (isinstance(ins, list) and all(isinstance(i, dict) and isinstance(i.get("name"), str) for i in ins)):
                errors.append(f"{where}: 'insights' must be a list of {{name, text}} objects")
    if len(targets) == 2 and all(isinstance(t, dict) for t in targets):
        a, b = targets
        if bool(a.get("loads")) != bool(b.get("loads")) or bool(a.get("flow")) != bool(b.get("flow")):
            errors.append("compare: both targets must be measured the same way (both with loads, both with a flow)")
    return errors


# ---------- computation ----------

def series(values, budget):
    nums = [v for v in values if is_num(v)]
    m = med(values)
    out = {
        "runs": values,
        "median": m,
        "min": min(nums) if nums else None,
        "max": max(nums) if nums else None,
        "status": status_of(m, budget),
        "first_run_ratio": None,
        "warm_median": None,
        "spread": None,
    }
    if len(values) >= MIN_RUNS and is_num(values[0]):
        rest = med(values[1:])
        if rest:
            out["first_run_ratio"] = round(values[0] / rest, 2)
            out["warm_median"] = rest
    if m and len(nums) >= 2:
        out["spread"] = round((out["max"] - out["min"]) / m, 2)
    return out


def compute_loads(loads, budgets, sources, warnings, label, target_url):
    metrics = []
    for key, name, unit, _ in LOAD_METRICS:
        values = [run.get(key) for run in loads]
        s = series(values, budgets[key])
        unsupported = key in SUPPORT_KEYS and all(
            isinstance(run.get("supported"), dict) and run["supported"].get(key) is False for run in loads
        )
        s.update({
            "key": key, "label": name, "unit": unit,
            "budget": list(budgets[key]) if budgets[key] else None,
            "budget_source": sources[key],
            "unsupported": unsupported,
        })
        metrics.append(s)

    by_key = {m["key"]: m for m in metrics}
    headline = next((by_key[k] for k in ("load", "lcp", "fcp") if by_key[k]["median"] is not None), None)

    # Slowest requests, from the run whose headline value is closest to the median.
    top = []
    if headline:
        idx = min(
            (i for i, v in enumerate(headline["runs"]) if is_num(v)),
            key=lambda i: abs(headline["runs"][i] - headline["median"]),
        )
        rows = loads[idx].get("top") or []
        for r in sorted((r for r in rows if isinstance(r, dict)), key=lambda r: -(r.get("ms") or 0))[:10]:
            top.append({
                "name": strip_query(r.get("name")),
                "type": r.get("type"),
                "ms": r.get("ms"),
                "size_kb": r.get("size_kb"),
                "status": r.get("status"),
            })

    cached = [run.get("cached") for run in loads]
    cold_cache = None
    if len(cached) >= MIN_RUNS and all(is_num(c) for c in cached):
        cold_cache = cached[0] < (med(cached[1:]) or 0)

    flags = {
        "headline_key": headline["key"] if headline else None,
        "first_run_slow": bool(headline and headline["first_run_ratio"] and headline["first_run_ratio"] >= COLD_RATIO),
        "first_run_ratio": headline["first_run_ratio"] if headline else None,
        "cold_cache": cold_cache,
        "noisy": bool(headline and headline["spread"] is not None and headline["spread"] > SPREAD_RATIO),
        "spread": headline["spread"] if headline else None,
        "dev_markers": sorted({m for run in loads for m in (run.get("dev_markers") or []) if isinstance(m, str)}),
        "buffer_full": any(run.get("buffer_full") is True for run in loads),
        "unsupported": [m["label"] for m in metrics if m["unsupported"]],
    }
    if flags["dev_markers"]:
        warnings.append(f"{label}: dev-server markers found ({', '.join(flags['dev_markers'])}); timings from a hot-reloading dev server are not representative")
    if flags["buffer_full"]:
        warnings.append(f"{label}: the Resource Timing buffer was full (250 entries); request count and transfer size are lower bounds")
    expected = url_path(target_url) if target_url else None
    if expected:
        landed = sorted({url_path(run["url"]) for run in loads if isinstance(run.get("url"), str)} - {expected})
        if landed:
            warnings.append(f"{label}: some loads ended on {', '.join(landed)} instead of {expected} (redirect? login page?)")
    viewports = sorted({run.get("viewport") for run in loads if isinstance(run.get("viewport"), str)})
    if len(viewports) > 1:
        warnings.append(f"{label}: the viewport changed between runs ({', '.join(viewports)})")
    return {"metrics": metrics, "top_requests": top, "flags": flags, "viewport": viewports[0] if viewports else None}


def compute_flow(flow, budgets, warnings, label):
    steps_out = []
    runs = flow["runs"]
    n_steps = len(flow["steps"])
    for si, name in enumerate(flow["steps"]):
        results = [run[si] for run in runs]
        res = series([r.get("result_ms") for r in results], budgets["step"])
        lat = series([r.get("latency_ms") for r in results], budgets["inp"])
        api = series([r.get("api_ms") for r in results], None)
        browser = None
        if res["median"] is not None and api["median"] is not None:
            browser = max(0, res["median"] - api["median"])
        # Requests shown for the run closest to the median result.
        requests = []
        valid = [i for i, r in enumerate(results) if is_num(r.get("result_ms"))]
        if valid:
            idx = min(valid, key=lambda i: abs(results[i]["result_ms"] - res["median"]))
            for q in results[idx].get("requests") or []:
                if isinstance(q, dict):
                    requests.append({"url": strip_query(q.get("url")), "ms": q.get("ms"), "status": q.get("status")})
        trusted = [r.get("trusted") for r in results]
        step = {
            "label": name,
            "result": res,
            "latency": lat,
            "api_ms": api["median"],
            "browser_ms": browser,
            "request_count": med([len(r.get("requests") or []) for r in results if is_num(r.get("result_ms"))]),
            "requests": requests,
            "synthetic": any(t is False for t in trusted),
            "inconclusive": sum(1 for r in results if not is_num(r.get("result_ms"))),
            "no_input": sum(1 for r in results if r.get("no_input") is True),
        }
        if step["inconclusive"]:
            warnings.append(f"{label}: step '{name}' never reached its done condition in {step['inconclusive']} of {len(runs)} runs")
        if step["synthetic"]:
            warnings.append(f"{label}: step '{name}' used synthetic input; the browser reports no interaction latency for it")
        steps_out.append(step)

    total_runs, api_runs, inp_runs = [], [], []
    for run in runs:
        vals = [r.get("result_ms") for r in run]
        total_runs.append(sum(vals) if all(is_num(v) for v in vals) else None)
        apis = [r.get("api_ms") for r in run]
        api_runs.append(sum(apis) if all(is_num(v) for v in apis) else None)
        lats = [r.get("latency_ms") for r in run if is_num(r.get("latency_ms"))]
        inp_runs.append(max(lats) if lats else None)
    total = series(total_runs, None)
    total_api = med(api_runs)
    total["api_ms"] = total_api
    total["browser_ms"] = max(0, total["median"] - total_api) if total["median"] is not None and total_api is not None else None
    return {
        "name": flow.get("name") or "Flow",
        "steps": steps_out,
        "total": total if n_steps > 1 else None,
        "inp": series(inp_runs, budgets["inp"]),
        "runs": len(runs),
    }


def compare_targets(a, b):
    rows = []

    def row(label, unit, sa, sb):
        av, bv = sa["median"], sb["median"]
        out = {"label": label, "unit": unit, "a": av, "b": bv, "delta": None, "pct": None, "verdict": "na", "within_spread": None}
        if av is None or bv is None:
            return out
        delta = bv - av
        out["delta"] = delta
        if av:
            out["pct"] = round(delta / av * 100, 1)
            same = abs(out["pct"]) < SAME_PCT
        else:
            same = bv == 0
        out["verdict"] = "same" if same else ("worse" if delta > 0 else "better")
        if None not in (sa["min"], sa["max"], sb["min"], sb["max"]):
            out["within_spread"] = not (sb["min"] > sa["max"] or sa["min"] > sb["max"])
        return out

    if a.get("load") and b.get("load"):
        for ma, mb in zip(a["load"]["metrics"], b["load"]["metrics"]):
            rows.append(row(ma["label"], ma["unit"], ma, mb))
    fa, fb = a.get("flow"), b.get("flow")
    if fa and fb and [s["label"] for s in fa["steps"]] == [s["label"] for s in fb["steps"]]:
        for sa, sb in zip(fa["steps"], fb["steps"]):
            rows.append(row(f"Step: {sa['label']}", "ms", sa["result"], sb["result"]))
        if fa["total"] and fb["total"]:
            rows.append(row("Flow total (app time)", "ms", fa["total"], fb["total"]))
    return rows


# ---------- diagnosis (plain language, computed, never hand-written) ----------

def verdict_for(ms):
    if ms is None:
        return "inconclusive", "neutral"
    for limit, word, tone in VERDICTS:
        if ms <= limit:
            return word, tone
    return "slow", "bad"


PERCEPTION = {
    "instant": "Under about 100 ms a user perceives it as immediate.",
    "fast": "Under about 300 ms it still feels responsive; no loading indicator is needed.",
    "noticeable": "Above about 300 ms the delay is visible; a loading indicator is advisable.",
    "slow": "Above about 1 s users start to lose the feeling of direct control.",
    "inconclusive": "The result never appeared on screen, so no time can be quoted.",
}


def plural(n, one, many=None):
    return f"{n} {one if n == 1 else (many or one + 's')}"


def runs_phrase(s):
    n = sum(1 for v in s["runs"] if is_num(v))
    if n < 2:
        return ""
    complete = " complete" if n < len(s["runs"]) else ""
    return f" (median of {n}{complete} runs, {fmt(s['min'], 'ms')}–{fmt(s['max'], 'ms')})"


def flow_block(flow):
    steps = flow["steps"]
    total = flow["total"]
    main = total if total else steps[0]["result"]
    big = max(steps, key=lambda s: s["result"]["median"] or 0)
    if total:
        # People perceive each wait on its own, so the verdict comes from the longest step;
        # the total says what the whole task costs.
        word, tone = verdict_for(big["result"]["median"])
        headline = f"Diagnosis: the longest wait in this flow feels {word}"
        lead = (f"Completing “{flow['name']}” costs about {fmt(main['median'], 'ms')} of app time across "
                f"{len(steps)} steps, from the first input until the last result is on screen{runs_phrase(main)}. "
                f"The longest wait is “{big['label']}” at {fmt(big['result']['median'], 'ms')}. ")
        api, browser = total["api_ms"], total["browser_ms"]
    else:
        word, tone = verdict_for(main["median"])
        headline = f"Diagnosis: the interaction feels {word}"
        lead = (f"“{steps[0]['label']}” takes about {fmt(main['median'], 'ms')} from the input until the "
                f"result is on screen{runs_phrase(main)}. ")
        api, browser = steps[0]["api_ms"], steps[0]["browser_ms"]
    lead += PERCEPTION[word]
    points, split = [], None
    if api is not None and browser is not None and main["median"]:
        api_pct = round(api / main["median"] * 100)
        api_pct = max(0, min(100, api_pct))
        split = {"api_ms": api, "browser_ms": browser, "api_pct": api_pct, "browser_pct": 100 - api_pct}
        if total and len(steps) > 2:
            points.append(f"Where the time goes: spread across {len(steps)} steps, {api_pct}% waiting for the API and {100 - api_pct}% browser work overall.")
        elif api_pct >= SPLIT_PCT:
            points.append("Where the time goes: the back end. Most of the wait is the API answering.")
        elif 100 - api_pct >= SPLIT_PCT:
            points.append("Where the time goes: the front end. Most of the wait is JavaScript and rendering.")
        else:
            points.append("Where the time goes: shared roughly evenly between the API and the browser.")
        if total and big["result"]["median"]:
            share = round(big["result"]["median"] / main["median"] * 100) if main["median"] else None
            big_api = round(big["api_ms"] / big["result"]["median"] * 100) if big["api_ms"] is not None else None
            side = (f"; {big_api}% of it is the API, so look at the endpoint first" if big_api is not None and big_api >= SPLIT_PCT
                    else f"; {100 - big_api}% of it is browser work, so look at the rendering first" if big_api is not None and 100 - big_api >= SPLIT_PCT
                    else "")
            points.append(f"“{big['label']}” is " + (f"{share}% of the flow" if share is not None else "the biggest step")
                          + side + ".")
        elif api_pct >= SPLIT_PCT:
            points.append("To make it faster, start with the query or endpoint behind this action.")
        elif 100 - api_pct >= SPLIT_PCT:
            points.append("To make it faster, start with the re-render: memoisation, virtualisation, or a smaller payload means less DOM work.")
    elif main["median"] is not None:
        points.append("No API time could be attributed to this step, so the whole wait is browser work or untracked requests.")
    ratio = main["first_run_ratio"]
    if ratio and ratio >= COLD_RATIO:
        points.append(f"The first run was {ratio}× slower than the median of the others: caches were being warmed, so the first use costs more.")
    else:
        slow_first = [s for s in steps if (s["result"]["first_run_ratio"] or 0) >= COLD_RATIO]
        if slow_first:
            s0 = max(slow_first, key=lambda s: s["result"]["first_run_ratio"])
            points.append(f"The first run of “{s0['label']}” was {s0['result']['first_run_ratio']}× slower than the others: a cache or connection was being warmed.")
    multi = [s for s in steps if (s["request_count"] or 0) > 1]
    if multi:
        names = ", ".join(f"“{s['label']}”" for s in multi[:3])
        points.append(f"More than one API call per action in {names}: check whether they can be combined or run in parallel.")
    inp = flow["inp"]
    if inp["median"] is not None:
        rating = {"pass": "good", "warn": "needs improvement", "fail": "poor"}.get(inp["status"], "")
        points.append(f"Interaction latency (how quickly the page reacts to the input, INP-style): {fmt(inp['median'], 'ms')}"
                      + (f", rated {rating}." if rating else "."))
    elif any(s["synthetic"] for s in steps):
        points.append("Interaction latency was not measured: synthetic input does not produce Event Timing entries.")
    bad_steps = [s for s in steps if s["inconclusive"]]
    if bad_steps:
        points.append(f"{plural(len(bad_steps), 'step')} never reached the done condition in some runs; those runs are inconclusive and left out of the medians.")
    return {"tone": tone, "headline": headline, "lead": lead, "split": split, "points": points}


def load_block(load):
    metrics = [m for m in load["metrics"] if m["status"] in ("pass", "warn", "fail")]
    over = [m for m in metrics if m["status"] != "pass"]
    fails = [m for m in over if m["status"] == "fail"]
    if not metrics:
        tone, headline = "neutral", "Diagnosis: no budgeted metric could be measured"
        lead = "None of the metrics with a budget returned a value, so the page cannot be judged against its budgets."
    elif over:
        tone = "bad" if fails else "warn"
        noun = "metric is" if len(over) == 1 else "metrics are"
        headline = f"Diagnosis: {len(over)} of {len(metrics)} budgeted {noun} outside budget"
        parts = [f"{m['label']} {fmt(m['median'], m['unit'])} (budget {fmt(m['budget'][0], m['unit'])})" for m in over]
        lead = ("Outside budget: " + "; ".join(parts) + ". Users on slower devices or networks will feel this more than this lab run shows.")
    else:
        tone, headline = "good", "Diagnosis: page load is within every budget"
        lead = f"All {len(metrics)} budgeted metrics are inside their budget in this lab run."
    points = []
    f = load["flags"]
    head = next((m for m in load["metrics"] if m["key"] == f["headline_key"]), None)
    if f["cold_cache"] and head and f["first_run_ratio"]:
        points.append(f"The first load ran with an empty cache: {head['label']} {fmt(head['runs'][0], head['unit'])}, against "
                      f"{fmt(head['warm_median'], head['unit'])} once cached ({f['first_run_ratio']}×). First-time visitors pay that cost.")
    elif f["first_run_slow"]:
        points.append(f"The first load was {f['first_run_ratio']}× slower than the others: first-time visitors pay that cost.")
    if f["noisy"]:
        points.append(f"Runs vary a lot (spread {round(f['spread'] * 100)}% of the median): add runs or check for background load before trusting small differences.")
    if f["unsupported"]:
        points.append("Not available in this browser: " + ", ".join(f["unsupported"]) + ". Shown as “—”, never estimated.")
    if f["dev_markers"]:
        points.append("A hot-reloading dev server was detected: measure a production build before acting on these numbers.")
    return {"tone": tone, "headline": headline, "lead": lead, "split": None, "points": points}


def compare_block(rows, a_label, b_label):
    worse = [r for r in rows if r["verdict"] == "worse"]
    better = [r for r in rows if r["verdict"] == "better"]
    clear_worse = [r for r in worse if r["within_spread"] is False]
    tone = "bad" if clear_worse else ("warn" if worse else "good")
    headline = f"Diagnosis: {b_label} compared with {a_label}"
    lead = (f"{plural(len(worse), 'measure')} worse, {len(better)} better and "
            f"{sum(1 for r in rows if r['verdict'] == 'same')} about the same (within {SAME_PCT}%).")
    points = []
    for r in sorted(worse, key=lambda r: -(abs(r["pct"]) if r["pct"] is not None else 0))[:4]:
        pct = f" ({r['pct']:+.0f}%)" if r["pct"] is not None else ""
        noise = " — within the run-to-run spread, so it may be noise" if r["within_spread"] else ""
        points.append(f"{r['label']}: {fmt(r['a'], r['unit'])} → {fmt(r['b'], r['unit'])}{pct}{noise}.")
    points.append("A comparison is only fair when both targets were measured back to back, on the same machine, browser and conditions.")
    return {"tone": tone, "headline": headline, "lead": lead, "split": None, "points": points}


# ---------- report model ----------

def build(data):
    errors = []
    budgets, sources = parse_budgets(data.get("budgets"), errors)
    warnings = []
    targets = []
    browsers = set()
    for t in data["targets"]:
        out = {"label": t["label"], "url": strip_query(t.get("url")), "environment": t.get("environment")}
        if t.get("loads"):
            out["load"] = compute_loads(t["loads"], budgets, sources, warnings, t["label"], t.get("url"))
            for run in t["loads"]:
                name = browser_name(run.get("ua"))
                if name:
                    browsers.add(name)
        if t.get("flow"):
            out["flow"] = compute_flow(t["flow"], budgets, warnings, t["label"])
        out["insights"] = [
            {"name": str(i["name"]), "text": str(i.get("text") or "")[:1200]} for i in (t.get("insights") or [])
        ]
        targets.append(out)

    mode = "compare" if len(targets) == 2 else ("flow" if targets[0].get("flow") else "load")
    diagnosis = []
    compare = None
    if mode == "compare":
        compare = compare_targets(targets[0], targets[1])
        diagnosis.append(compare_block(compare, targets[0]["label"], targets[1]["label"]))
    else:
        t = targets[0]
        if t.get("flow"):
            diagnosis.append(flow_block(t["flow"]))
        if t.get("load"):
            diagnosis.append(load_block(t["load"]))

    caveats = []
    adapter = data["adapter"]
    if adapter in ("playwright", "safari", "manual"):
        caveats.append(f"No CPU or network throttling with {ADAPTERS[adapter]}: numbers reflect this machine and network.")
    if mode == "compare" and any(t.get("load", {}).get("flags", {}).get("unsupported") for t in targets):
        caveats.append("Metrics this browser does not implement are shown as “—”.")
    if any(t.get("flow") for t in targets):
        caveats.append("Flow steps are timed from the input event to the painted result; the time an operator or agent spends between steps is not counted, and OS-level input latency is not observable from the page.")
    caveats.append("Default budgets are the \"good\" rating thresholds of the web-vitals library: LCP, INP and CLS are the Core Web Vitals, FCP and TTFB are supporting metrics. They are defined for real-user data at the 75th percentile; here they are applied to lab medians.")
    caveats.append("URLs are shown without query strings or fragments.")
    caveats += warnings_for_report(warnings)
    caveats += [n for n in data.get("notes") or [] if n.strip()]

    conditions = data.get("conditions") or {}
    if "viewport" not in conditions:
        vp = next((t["load"]["viewport"] for t in targets if t.get("load") and t["load"]["viewport"]), None)
        if vp:
            conditions = dict(conditions, viewport=vp)
    runs = max([len(tt.get("loads") or []) for tt in data["targets"]] + [len((tt.get("flow") or {}).get("runs") or []) for tt in data["targets"]])
    model = {
        "title": data["title"],
        "subtitle": data.get("subtitle") or "",
        "generated_at": data["generated_at"],
        "mode": mode,
        "adapter": ADAPTERS[adapter],
        "browser": ", ".join(sorted(browsers)) or None,
        "conditions": {str(k): str(v) for k, v in conditions.items() if v not in (None, "")},
        "runs": runs,
        "targets": targets,
        "compare": compare,
        "diagnosis": diagnosis,
        "caveats": caveats,
    }
    return model, warnings


def warnings_for_report(warnings):
    return [w for w in warnings if "dev-server" in w or "Resource Timing" in w or "instead of" in w or "viewport changed" in w]


def summary_of(model, warnings):
    targets = []
    for t in model["targets"]:
        entry = {"label": t["label"]}
        if t.get("load"):
            counts = {"pass": 0, "warn": 0, "fail": 0, "na": 0}
            for m in t["load"]["metrics"]:
                if m["status"] in counts:
                    counts[m["status"]] += 1
            entry["budget"] = counts
            entry["metrics"] = [
                {"key": m["key"], "median": m["median"], "display": fmt(m["median"], m["unit"]),
                 "budget": fmt(m["budget"][0], m["unit"]) if m["budget"] else None, "status": m["status"]}
                for m in t["load"]["metrics"]
            ]
            entry["slowest_requests"] = t["load"]["top_requests"][:3]
            entry["first_run_slow"] = t["load"]["flags"]["first_run_slow"]
        if t.get("flow"):
            f = t["flow"]
            entry["flow"] = {
                "name": f["name"],
                "steps": [{"label": s["label"], "result": fmt(s["result"]["median"], "ms"),
                           "api": fmt(s["api_ms"], "ms"), "browser": fmt(s["browser_ms"], "ms"),
                           "latency": fmt(s["latency"]["median"], "ms"), "status": s["result"]["status"],
                           "inconclusive_runs": s["inconclusive"]} for s in f["steps"]],
                "total": fmt(f["total"]["median"], "ms") if f["total"] else None,
                "inp": fmt(f["inp"]["median"], "ms"),
            }
        targets.append(entry)
    return {
        "ok": True,
        "mode": model["mode"],
        "adapter": model["adapter"],
        "browser": model["browser"],
        "runs": model["runs"],
        "diagnosis": [d["headline"] for d in model["diagnosis"]],
        "targets": targets,
        "compare": [
            {"label": r["label"], "a": fmt(r["a"], r["unit"]), "b": fmt(r["b"], r["unit"]),
             "pct": r["pct"], "verdict": r["verdict"], "within_spread": r["within_spread"]}
            for r in model["compare"]
        ] if model["compare"] else None,
        "warnings": warnings,
        "written": [],
    }


# ---------- HTML ----------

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


def render_html(model, template):
    values = {"{{DATA_JSON}}": js_literal(model), "{{TITLE_TEXT}}": html.escape(model["title"])}
    missing = [k for k in values if k not in template]
    if missing:
        raise ValueError(f"template is missing placeholders: {missing}")
    return re.sub(r"\{\{(DATA_JSON|TITLE_TEXT)\}\}", lambda m: values[m.group(0)], template)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render perf-ui measurements into an HTML report")
    ap.add_argument("measurements", help="measurements .json, or - for stdin")
    ap.add_argument("--out", type=Path, help="HTML file to write (default: next to the input)")
    ap.add_argument("--check", action="store_true", help="validate and summarise only; write nothing")
    args = ap.parse_args(argv)

    try:
        source = sys.stdin.read() if args.measurements == "-" else Path(args.measurements).read_text(encoding="utf-8")
    except OSError as e:
        print(f"error: cannot read {args.measurements}: {e}", file=sys.stderr)
        return 2
    try:
        data = json.loads(source)
    except json.JSONDecodeError as e:
        print(f"error: not valid JSON: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": [f"not valid JSON: {e}"]}, indent=2))
        return 1

    errors = validate(data)
    if errors:
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": errors}, indent=2, ensure_ascii=False))
        return 1

    model, warnings = build(data)
    summary = summary_of(model, warnings)

    if not args.check:
        out = args.out
        if out is None:
            if args.measurements == "-":
                print("error: --out is required when reading from stdin", file=sys.stderr)
                return 2
            out = Path(args.measurements).with_suffix(".html")
        template_path = Path(__file__).resolve().parent.parent / "assets" / "template.html"
        try:
            page = render_html(model, template_path.read_text(encoding="utf-8"))
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(page, encoding="utf-8")
        except (OSError, ValueError) as e:
            print(f"error: cannot write the report ({template_path} -> {out}): {e}", file=sys.stderr)
            return 2
        summary["written"] = [str(out)]

    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
