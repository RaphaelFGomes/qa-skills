#!/usr/bin/env python3
"""Render a normalised load-test results JSON into a self-contained HTML report.

Shared by the perf-locust and perf-k6 skills: both tools' parsers write the same results format
(references/report-format.md), and this script turns it into the same report. It validates the
input, computes the diagnosis (SLO status, breaking point, scaling efficiency, spike recovery,
soak drift) and fills assets/report-template.html. Python 3.9+ standard library only.

usage: render_report.py <results.json> [--out REPORT.html] [--check]

  --check   validate and print the diagnosis, write nothing
  --out     the HTML file to write (required unless --check)

Exit codes: 0 = ok (warnings may be present), 1 = validation errors, 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors go to stderr.
"""

import argparse
import html
import json
import math
import re
import sys
from pathlib import Path

SCHEMA = "qa-perf-results/1"
TOOLS = {"locust", "k6"}
TEST_TYPES = {"load", "stress", "spike", "soak", "scalability"}
MODELS = {"closed", "open"}
# A metric within its SLO but with less than this much headroom is reported as "near".
NEAR_FRACTION = 0.8
# Scalability: efficiency at or above this is "linear"; a stage whose throughput grows by less than
# THROUGHPUT_GROWTH over the previous stage means the throughput has stopped growing.
LINEAR_EFFICIENCY = 85.0
THROUGHPUT_GROWTH = 1.02
# Spike: recovered when the recovery p95 is within this factor of the baseline p95.
RECOVERY_FACTOR = 1.2
# Soak: p95 growth between the first and last windows that counts as drift / as a failure.
DRIFT_NEAR = 1.2
DRIFT_FAIL = 1.5
STATUS_ORDER = {"na": 0, "pass": 1, "near": 2, "fail": 3}
METRIC_KEYS = ("requests", "failures", "errorRatePct", "rps", "avgMs", "minMs", "p50Ms", "p90Ms",
               "p95Ms", "p99Ms", "maxMs", "durationS")


# ---------- validation ----------

def _num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check_metrics(obj, where, errors):
    if not isinstance(obj, dict):
        errors.append(f"{where} must be an object")
        return
    for key in METRIC_KEYS:
        value = obj.get(key)
        if value is None:
            continue
        if not _num(value):
            errors.append(f"{where}.{key} must be a number or null, got {value!r}")
        elif value < 0:
            errors.append(f"{where}.{key} must not be negative")


def validate(data):
    """Return (errors, warnings) for a results object."""
    errors, warnings = [], []
    if not isinstance(data, dict):
        return ["the results file must contain a JSON object"], warnings
    if data.get("schema") != SCHEMA:
        errors.append(f"schema must be '{SCHEMA}', got {data.get('schema')!r}")
    tool = data.get("tool") if isinstance(data.get("tool"), dict) else {}
    if tool.get("name") not in TOOLS:
        errors.append(f"tool.name must be one of {sorted(TOOLS)}")
    if not isinstance(data.get("title"), str) or not data.get("title", "").strip():
        errors.append("title is required")
    test_type = data.get("testType")
    if test_type not in TEST_TYPES:
        errors.append(f"testType must be one of {sorted(TEST_TYPES)}, got {test_type!r}")
    if data.get("model", "closed") not in MODELS:
        errors.append(f"model must be one of {sorted(MODELS)}")
    slos = data.get("slos", {})
    if not isinstance(slos, dict):
        errors.append("slos must be an object")
        slos = {}
    for key in ("p95Ms", "p99Ms", "errorRatePct", "minRps"):
        value = slos.get(key)
        if value is not None and (not _num(value) or value < 0):
            errors.append(f"slos.{key} must be a non-negative number or null")
    if not any(_num(slos.get(k)) for k in ("p95Ms", "p99Ms", "errorRatePct", "minRps")):
        warnings.append("no SLO is set: statuses will show as informational only")

    summary = data.get("summary")
    stages = data.get("stages") or []
    if summary is not None:
        _check_metrics(summary, "summary", errors)
    if not isinstance(stages, list):
        errors.append("stages must be a list")
        stages = []
    for i, stage in enumerate(stages):
        _check_metrics(stage, f"stages[{i}]", errors)
        if isinstance(stage, dict) and not str(stage.get("label", "")).strip():
            errors.append(f"stages[{i}].label is required")
    if summary is None and not stages:
        errors.append("results need a summary or at least one stage")
    if test_type in ("stress", "scalability", "spike") and len(stages) < 2:
        errors.append(f"a {test_type} test needs at least two stages (runs or phases)")
    if test_type == "scalability" and 2 <= len(stages) < 5:
        warnings.append("fewer than five stages: the shape of the scaling curve is not reliable")
    for i, ep in enumerate(data.get("endpoints") or []):
        _check_metrics(ep, f"endpoints[{i}]", errors)
    for i, err in enumerate(data.get("errors") or []):
        if not isinstance(err, dict) or not _num(err.get("occurrences")):
            errors.append(f"errors[{i}] needs a numeric occurrences")
    timeline = data.get("timeline")
    if timeline is not None:
        if not isinstance(timeline, dict) or not isinstance(timeline.get("points"), list):
            errors.append("timeline must be an object with a points list")
        else:
            for i, p in enumerate(timeline["points"]):
                if not isinstance(p, dict) or not _num(p.get("t")):
                    errors.append(f"timeline.points[{i}] needs a numeric t")
                    break

    if summary and _num(summary.get("failures")) and data.get("errors"):
        listed = sum(e.get("occurrences", 0) for e in data["errors"] if isinstance(e, dict))
        if listed != summary["failures"]:
            warnings.append(
                f"error details add up to {listed} occurrences but the summary counts "
                f"{summary['failures']} failures"
            )
    return errors, warnings


# ---------- formatting ----------

def fmt_ms(value):
    if value is None:
        return "n/a"
    return f"{value:,.0f} ms" if value >= 100 else f"{value:,.1f} ms"


def fmt_pct(value):
    if value is None:
        return "n/a"
    return f"{value:.2f}%" if value < 1 else f"{value:,.1f}%"


def fmt_rps(value):
    return "n/a" if value is None else f"{value:,.1f} req/s"


def fmt_factor(value):
    return "n/a" if value is None else f"{value:,.1f}×"


# ---------- statuses ----------

def status_upper(value, limit):
    """Lower is better (latency, error rate)."""
    if value is None or limit is None:
        return "na"
    if value > limit:
        return "fail"
    if limit > 0 and value > limit * NEAR_FRACTION:
        return "near"
    return "pass"


def status_floor(value, floor):
    """Higher is better (throughput floor)."""
    if value is None or floor is None:
        return "na"
    if value < floor:
        return "fail"
    if value < floor / NEAR_FRACTION:
        return "near"
    return "pass"


def worst(statuses):
    return max(statuses, key=lambda s: STATUS_ORDER[s]) if statuses else "na"


def slo_statuses(metrics, slos):
    return {
        "p95Ms": status_upper(metrics.get("p95Ms"), slos.get("p95Ms")),
        "p99Ms": status_upper(metrics.get("p99Ms"), slos.get("p99Ms")),
        "errorRatePct": status_upper(metrics.get("errorRatePct"), slos.get("errorRatePct")),
        "rps": status_floor(metrics.get("rps"), slos.get("minRps")),
    }


def breaches(metrics, slos):
    """Plain-language list of the SLOs a set of metrics breaks."""
    out = []
    if status_upper(metrics.get("p95Ms"), slos.get("p95Ms")) == "fail":
        out.append(f"p95 {fmt_ms(metrics['p95Ms'])} (SLO {fmt_ms(slos['p95Ms'])})")
    if status_upper(metrics.get("p99Ms"), slos.get("p99Ms")) == "fail":
        out.append(f"p99 {fmt_ms(metrics['p99Ms'])} (SLO {fmt_ms(slos['p99Ms'])})")
    if status_upper(metrics.get("errorRatePct"), slos.get("errorRatePct")) == "fail":
        out.append(f"errors {fmt_pct(metrics['errorRatePct'])} (SLO {fmt_pct(slos['errorRatePct'])})")
    if status_floor(metrics.get("rps"), slos.get("minRps")) == "fail":
        out.append(f"throughput {fmt_rps(metrics['rps'])} (SLO at least {fmt_rps(slos['minRps'])})")
    return out


def stage_load(stage, model):
    if model == "open" and _num(stage.get("targetRate")):
        return stage["targetRate"]
    if _num(stage.get("users")):
        return stage["users"]
    return stage.get("targetRate") if _num(stage.get("targetRate")) else None


def load_unit(model):
    return "req/s offered" if model == "open" else "users"


# ---------- diagnosis per test type ----------

def diagnose(data):
    slos = data.get("slos") or {}
    model = data.get("model", "closed")
    test_type = data["testType"]
    stages = [dict(s) for s in (data.get("stages") or [])]
    for s in stages:
        s["statuses"] = slo_statuses(s, slos)
        s["status"] = worst([v for v in s["statuses"].values() if v != "na"] or ["na"])

    findings, caveats = [], []
    headline_stage = None
    headline = None
    verdict = "na"
    extra = {}

    summary = data.get("summary")
    if summary is None and stages:
        if test_type in ("stress", "scalability"):
            first_fail = next((i for i, s in enumerate(stages) if s["status"] == "fail"), None)
            idx = len(stages) - 1 if first_fail is None else max(first_fail - 1, 0)
            headline_stage = stages[idx]["label"]
            summary = stages[idx]
        elif test_type == "spike":
            idx = _spike_index(stages, model)
            headline_stage = stages[idx]["label"]
            summary = stages[idx]
        else:
            headline_stage = stages[-1]["label"]
            summary = stages[-1]
    summary = summary or {}
    statuses = slo_statuses(summary, slos)
    overall = worst([v for v in statuses.values() if v != "na"] or ["na"])

    if test_type == "load":
        verdict = overall
        headline = _load_headline(summary, slos, overall)
    elif test_type == "stress":
        verdict, headline, more = _stress(stages, slos, model)
        findings += more
    elif test_type == "scalability":
        verdict, headline, more, extra = _scalability(stages, slos, model, data)
        findings += more
    elif test_type == "spike":
        verdict, headline, more = _spike(stages, slos, model, overall)
        findings += more
    elif test_type == "soak":
        verdict, headline, more = _soak(stages, data.get("timeline"), slos, overall)
        findings += more

    findings += _slo_findings(summary, slos, headline_stage)
    findings += _endpoint_findings(data, headline_stage, slos)
    findings += _error_findings(data, stages)
    findings += _tool_findings(data)
    caveats += _caveats(data, stages)
    if verdict == "na" and overall != "na":
        verdict = overall

    return {
        "verdict": verdict,
        "headline": headline or "Measured; no SLO was set to judge it against.",
        "headlineStage": headline_stage,
        "summary": summary,
        "statuses": statuses,
        "stages": stages,
        "findings": findings,
        "caveats": caveats,
        "errorRollup": error_rollup(_all_errors(data, stages)),
        **extra,
    }


def _load_headline(summary, slos, overall):
    if overall == "na":
        return None
    if overall == "fail":
        return "The API breaks its SLOs at this load: " + "; ".join(breaches(summary, slos)) + "."
    if overall == "near":
        return "Within its SLOs at this load, but with less than 20% headroom on at least one of them."
    return "Within its SLOs at this load, with headroom."


def _stress(stages, slos, model):
    unit = load_unit(model)
    findings = []
    first_fail = next((i for i, s in enumerate(stages) if s["status"] == "fail"), None)
    last = stages[-1]
    if first_fail is None:
        verdict = "pass" if all(s["status"] in ("pass", "na") for s in stages) else "near"
        headline = (f"No breaking point up to {last['label']}: every stage stayed within the SLOs. "
                    "The limit is higher than the load this test reached.")
    elif first_fail == 0:
        verdict = "fail"
        headline = (f"The first stage ({stages[0]['label']}) already breaks the SLOs: "
                    + "; ".join(breaches(stages[0], slos))
                    + ". The breaking point is below it; re-run with a lower starting load.")
    else:
        verdict = "fail"
        good, bad = stages[first_fail - 1], stages[first_fail]
        headline = (f"Breaking point between {good['label']} and {bad['label']}. At {bad['label']}: "
                    + "; ".join(breaches(bad, slos)) + ".")
        findings.append(f"Last stage within the SLOs: {good['label']} ({fmt_rps(good.get('rps'))}, "
                        f"p95 {fmt_ms(good.get('p95Ms'))}). Treat it as the tested capacity.")
    if first_fail is not None and first_fail < len(stages) - 1:
        findings.append(f"{len(stages) - first_fail - 1} stage(s) ran past the breaking point.")
    loads = [stage_load(s, model) for s in stages]
    if all(_num(x) for x in loads) and any(b <= a for a, b in zip(loads, loads[1:])):
        findings.append(f"The stages are not in increasing order of {unit}; read the table, not the trend.")
    return verdict, headline, findings


def _scalability(stages, slos, model, data):
    unit = load_unit(model)
    findings = []
    base = stages[0]
    base_load, base_rps, base_p95 = stage_load(base, model), base.get("rps"), base.get("p95Ms")
    if not (_num(base_load) and base_load > 0 and _num(base_rps) and base_rps > 0):
        return "na", f"Scaling efficiency needs the {unit} and throughput of the first stage.", findings, {}
    for s in stages:
        load = stage_load(s, model)
        s["loadFactor"] = round(load / base_load, 2) if _num(load) else None
        s["rpsFactor"] = round(s["rps"] / base_rps, 2) if _num(s.get("rps")) else None
        s["p95Factor"] = round(s["p95Ms"] / base_p95, 2) if _num(s.get("p95Ms")) and base_p95 else None
        s["efficiencyPct"] = (round(s["rpsFactor"] / s["loadFactor"] * 100, 1)
                              if s["loadFactor"] and s["rpsFactor"] is not None else None)

    ceiling = None
    for i in range(1, len(stages)):
        prev, cur = stages[i - 1], stages[i]
        if _num(cur.get("rps")) and _num(prev.get("rps")) and cur["rps"] < prev["rps"] * THROUGHPUT_GROWTH:
            ceiling = (i, "throughput stopped growing")
            break
        if cur["statuses"]["errorRatePct"] == "fail":
            ceiling = (i, "errors broke the SLO")
            break
    effs = [s.get("efficiencyPct") for s in stages[1:] if s.get("efficiencyPct") is not None]
    last = stages[-1]
    shape = (f"{fmt_factor(last.get('loadFactor'))} the {unit} produced "
             f"{fmt_factor(last.get('rpsFactor'))} the throughput ({last.get('efficiencyPct')}% efficiency)")
    if ceiling:
        i, why = ceiling
        verdict, curve = "fail", "ceiling"
        headline = (f"Ceiling reached at {stages[i]['label']}: {why}. Up to {stages[i - 1]['label']}, "
                    f"{fmt_factor(stages[i - 1].get('loadFactor'))} the {unit} produced "
                    f"{fmt_factor(stages[i - 1].get('rpsFactor'))} the throughput.")
    elif effs and min(effs) >= LINEAR_EFFICIENCY:
        verdict, curve = "pass", "linear"
        headline = f"Near-linear scaling to {last['label']}: {shape}."
    else:
        verdict, curve = "near", "sub-linear"
        knee = next((s for s in stages[1:] if (s.get("efficiencyPct") or 100) < LINEAR_EFFICIENCY), last)
        headline = (f"Sub-linear scaling: efficiency decays from {knee['label']} on, while the system keeps "
                    f"serving. Overall, {shape}. The stage where the decay starts is the useful capacity signal.")
    if base_p95 and _num(last.get("p95Ms")):
        findings.append(f"Latency cost of the growth: p95 went from {fmt_ms(base_p95)} to "
                        f"{fmt_ms(last['p95Ms'])} ({fmt_factor(last.get('p95Factor'))}).")
    failing = [s["label"] for s in stages if s["status"] == "fail"]
    if failing:
        findings.append("Stages that break an SLO: " + ", ".join(failing) + ".")
    gen = data.get("generator") or {}
    errors_low = all((s.get("errorRatePct") or 0) <= (slos.get("errorRatePct") or 1) for s in stages)
    if curve != "linear" and (gen.get("warnings") or gen.get("droppedIterations")):
        findings.append("The load generator reported warnings during the run: the curve may show the "
                        "generator's limit, not the system's.")
    elif curve != "linear" and errors_low:
        findings.append("Efficiency fell while errors stayed low. Before concluding the system plateaued, "
                        "check that the load generator was not the ceiling (its CPU, its network).")
    return verdict, headline, findings, {"curve": curve}


def _spike_index(stages, model):
    loads = [stage_load(s, model) for s in stages]
    if all(_num(x) for x in loads):
        return max(range(len(stages)), key=lambda i: loads[i])
    return 1 if len(stages) > 1 else 0


def _spike(stages, slos, model, overall):
    findings = []
    i = _spike_index(stages, model)
    base, spike = stages[0], stages[i]
    if i == 0:
        return overall, "Could not tell the spike stage from the baseline: give each stage its load.", findings
    recovery = stages[-1] if i < len(stages) - 1 else None
    ratio = (spike["p95Ms"] / base["p95Ms"]) if _num(spike.get("p95Ms")) and base.get("p95Ms") else None
    findings.append(f"Baseline ({base['label']}): p95 {fmt_ms(base.get('p95Ms'))}, errors "
                    f"{fmt_pct(base.get('errorRatePct'))}. Spike ({spike['label']}): p95 "
                    f"{fmt_ms(spike.get('p95Ms'))}" + (f" ({fmt_factor(round(ratio, 1))} the baseline)" if ratio else "")
                    + f", errors {fmt_pct(spike.get('errorRatePct'))}.")
    spike_errors = spike["statuses"]["errorRatePct"]
    recovered = None
    if recovery is not None:
        rec_ok_latency = (_num(recovery.get("p95Ms")) and _num(base.get("p95Ms"))
                          and recovery["p95Ms"] <= base["p95Ms"] * RECOVERY_FACTOR)
        recovered = bool(rec_ok_latency and recovery["statuses"]["errorRatePct"] != "fail")
        findings.append(f"Recovery ({recovery['label']}): p95 {fmt_ms(recovery.get('p95Ms'))}, errors "
                        f"{fmt_pct(recovery.get('errorRatePct'))}: "
                        + ("back to baseline levels." if recovered else "not back to baseline levels."))
    if spike_errors == "fail" or recovered is False:
        verdict = "fail"
        parts = []
        if spike_errors == "fail":
            parts.append(f"errors reached {fmt_pct(spike.get('errorRatePct'))} during the spike")
        if recovered is False:
            parts.append("it did not recover within the recovery window")
        headline = "The spike was not absorbed: " + " and ".join(parts) + "."
    elif spike["status"] == "fail":
        verdict = "near"
        headline = ("The spike was absorbed without errors, but with degraded latency: "
                    + "; ".join(breaches(spike, slos)) + ("." if recovered is None else ", then recovered."))
    else:
        verdict = "pass" if spike["status"] in ("pass", "na") else "near"
        headline = "The spike was absorbed within the SLOs" + (" and the system recovered." if recovered else ".")
    if recovery is None:
        findings.append("No recovery window was measured after the spike.")
    return verdict, headline, findings


def _median(values):
    vals = sorted(v for v in values if _num(v))
    if not vals:
        return None
    mid = len(vals) // 2
    return vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2


def _soak(stages, timeline, slos, overall):
    findings = []
    first = last = None
    if len(stages) >= 2:
        first, last = stages[0], stages[-1]
    elif timeline and timeline.get("points"):
        pts = [p for p in timeline["points"] if _num(p.get("p95Ms"))]
        if len(pts) >= 10:
            n = max(1, len(pts) // 10)
            # Skip the first tenth (ramp-up), then compare the next tenth with the last one.
            first = {"label": "start of the run", "p95Ms": _median(p["p95Ms"] for p in pts[n:2 * n]),
                     "errorRatePct": _median(p.get("errorRatePct") for p in pts[n:2 * n])}
            last = {"label": "end of the run", "p95Ms": _median(p["p95Ms"] for p in pts[-n:]),
                    "errorRatePct": _median(p.get("errorRatePct") for p in pts[-n:])}
    if not first or not _num(first.get("p95Ms")) or not _num(last.get("p95Ms")) or not first["p95Ms"]:
        findings.append("Drift over time could not be measured: a soak needs a start and an end window, "
                        "or a timeline with percentiles.")
        if overall == "na":
            return "na", None, findings
        return overall, ("The run breaks its SLOs overall." if overall == "fail"
                         else "Within the SLOs over the whole run."), findings

    drift = last["p95Ms"] / first["p95Ms"]
    creep = (last.get("errorRatePct") or 0) - (first.get("errorRatePct") or 0)
    findings.append(f"p95 went from {fmt_ms(first['p95Ms'])} ({first['label']}) to {fmt_ms(last['p95Ms'])} "
                    f"({last['label']}): {fmt_factor(round(drift, 2))}.")
    if creep > 0:
        findings.append(f"The error rate grew by {creep:.2f} percentage points between the two windows.")
    err_limit = slos.get("errorRatePct")
    creep_fail = err_limit is not None and creep > err_limit
    leak_hint = ("Look for a leak or an exhausted pool (connections, threads, queues) in the server's "
                 "own metrics.")
    if drift >= DRIFT_FAIL or creep_fail:
        verdict = "fail"
        what = []
        if drift >= DRIFT_NEAR:
            what.append(f"p95 grew {fmt_factor(round(drift, 1))}")
        if creep_fail:
            what.append(f"the error rate grew by {creep:.2f} points")
        headline = "Degrading over time: " + " and ".join(what) + " during the run. " + leak_hint
    elif overall == "fail":
        verdict = "fail"
        headline = ("The run breaks its SLOs overall"
                    + (f", and p95 drifted {fmt_factor(round(drift, 2))}." if drift >= DRIFT_NEAR
                       else ", although latency stayed stable over time."))
    elif drift >= DRIFT_NEAR:
        verdict = "near"
        headline = (f"Slow drift: p95 grew {fmt_factor(round(drift, 2))} between the first and last windows. "
                    "Not a failure yet; a longer run would show whether it keeps growing. " + leak_hint)
    else:
        verdict = overall if overall != "na" else "pass"
        headline = "Stable over time: no meaningful drift in latency or errors between the first and last windows."
    return verdict, headline, findings


# ---------- shared findings ----------

def _slo_findings(summary, slos, stage_label):
    where = f" at {stage_label}" if stage_label else ""
    out = []
    for key, label, fmt in (("p95Ms", "p95", fmt_ms), ("p99Ms", "p99", fmt_ms),
                            ("errorRatePct", "Error rate", fmt_pct)):
        limit = slos.get(key)
        value = summary.get(key)
        if limit is None or value is None:
            continue
        st = status_upper(value, limit)
        share = f" ({value / limit * 100:.0f}% of it)" if limit else ""
        word = {"pass": "within", "near": "close to", "fail": "over"}[st]
        out.append(f"{label}{where}: {fmt(value)}, {word} the SLO of {fmt(limit)}{share if st != 'fail' else ''}.")
    if slos.get("minRps") is not None and summary.get("rps") is not None:
        st = status_floor(summary["rps"], slos["minRps"])
        out.append(f"Throughput{where}: {fmt_rps(summary['rps'])}, "
                   + ("below" if st == "fail" else "above") + f" the floor of {fmt_rps(slos['minRps'])}.")
    if slos.get("p99Ms") is not None and summary.get("p99Ms") is None:
        out.append("p99 was not measured, so the p99 SLO could not be checked.")
    return out


def _endpoints_for(data, stage_label):
    if stage_label:
        for s in data.get("stages") or []:
            if s.get("label") == stage_label and s.get("endpoints"):
                return s["endpoints"]
    return data.get("endpoints") or []


def _endpoint_findings(data, stage_label, slos):
    eps = _endpoints_for(data, stage_label)
    out = []
    limit = slos.get("p95Ms")
    if limit is not None:
        slow = sorted((e for e in eps if _num(e.get("p95Ms")) and e["p95Ms"] > limit),
                      key=lambda e: -e["p95Ms"])
        if slow:
            out.append("Endpoints over the p95 SLO: " + ", ".join(
                f"{e['name']} ({fmt_ms(e['p95Ms'])})" for e in slow[:3]) + (" and more." if len(slow) > 3 else "."))
    failing = sorted((e for e in eps if (e.get("failures") or 0) > 0), key=lambda e: -(e.get("errorRatePct") or 0))
    if failing:
        e = failing[0]
        out.append(f"Highest error rate: {e['name']} with {fmt_pct(e.get('errorRatePct'))} "
                   f"({e.get('failures')} of {e.get('requests')} requests).")
    return out


def _all_errors(data, stages):
    errs = list(data.get("errors") or [])
    if not errs:
        for s in stages:
            errs += s.get("errors") or []
    return errs


def error_rollup(errors):
    totals = {}
    for e in errors:
        label = str(e.get("error") or "unknown error")
        totals[label] = totals.get(label, 0) + int(e.get("occurrences") or 0)
    return [{"label": k, "count": v} for k, v in sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))]


def _error_findings(data, stages):
    rollup = error_rollup(_all_errors(data, stages))
    if not rollup:
        return []
    total = sum(r["count"] for r in rollup)
    top = ", ".join(f"{r['label']} ({r['count']:,})" for r in rollup[:3])
    return [f"{total:,} failed requests. Most common: {top}."]


def _tool_findings(data):
    out = []
    thresholds = data.get("thresholds") or []
    if thresholds:
        failed = [t for t in thresholds if not t.get("ok")]
        out.append(f"k6 thresholds: {len(thresholds) - len(failed)} of {len(thresholds)} passed"
                   + (": failed " + ", ".join(f"{t.get('metric')} {t.get('expression')}" for t in failed[:4])
                      if failed else "") + ".")
    checks = data.get("checks") or []
    bad = [c for c in checks if (c.get("fails") or 0) > 0]
    if bad:
        out.append("Checks that failed: " + ", ".join(
            f"{c['name']} ({c['fails']:,} of {c.get('passes', 0) + c['fails']:,})" for c in bad[:4]) + ".")
    gen = data.get("generator") or {}
    if gen.get("droppedIterations"):
        out.append(f"{gen['droppedIterations']:,} iterations were dropped: k6 could not start them at the "
                   "target rate (too few VUs allocated, or the system slowed down).")
    for w in gen.get("warnings") or []:
        out.append(f"Load generator warning: {w}")
    errs = gen.get("scriptErrors") or []
    if errs:
        out.append(f"The test script raised {sum(e.get('count', 0) for e in errs):,} exceptions "
                   "(a test bug, not an API failure): " + "; ".join(str(e.get('message'))[:80] for e in errs[:3]) + ".")
    return out


def _caveats(data, stages):
    out = [
        "Measured from the client side only: server CPU, memory, database and downstream calls were not "
        "observed, so a slow percentile shows where users wait, not where the bottleneck is.",
        "Results depend on the load generator's machine and its network path to the target.",
    ]
    target = str((data.get("environment") or {}).get("target") or "")
    if re.search(r"//(localhost|127\.0\.0\.1|\[::1\]|0\.0\.0\.0)([:/]|$)", target):
        out.append("The target is local: network latency is absent, so production numbers will be higher.")
    tool = (data.get("tool") or {}).get("name")
    if tool == "locust":
        out.append("Locust rounds response times above 100 ms to two significant digits before computing "
                   "percentiles, so percentiles are approximate.")
    if any(s.get("approx") for s in stages):
        out.append("Phase percentiles are derived from Locust's rolling 10-second windows, so they are approximate.")
    return out + [str(n) for n in (data.get("notes") or [])]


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


def render_html(data, diagnosis, template):
    payload = dict(data)
    payload["diagnosis"] = diagnosis
    values = {
        "{{DATA_JSON}}": js_literal(payload),
        "{{TITLE_TEXT}}": html.escape(data["title"]),
    }
    missing = [k for k in values if k not in template]
    if missing:
        raise ValueError(f"template is missing placeholders: {missing}")
    return re.sub(r"\{\{(DATA_JSON|TITLE_TEXT)\}\}", lambda m: values[m.group(0)], template)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render load-test results JSON into an HTML report")
    ap.add_argument("results", type=Path)
    ap.add_argument("--out", type=Path, help="HTML file to write")
    ap.add_argument("--check", action="store_true", help="validate and diagnose only; write nothing")
    args = ap.parse_args(argv)
    if not args.check and not args.out:
        print("error: give --out REPORT.html, or --check to write nothing", file=sys.stderr)
        return 2

    try:
        data = json.loads(args.results.read_text(encoding="utf-8"))
    except OSError as e:
        print(f"error: cannot read {args.results}: {e}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"error: {args.results} is not valid JSON: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": [f"invalid JSON: {e}"]}, indent=2))
        return 1

    errors, warnings = validate(data)
    if errors:
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": errors, "warnings": warnings}, indent=2))
        return 1

    diagnosis = diagnose(data)
    result = {
        "ok": True,
        "testType": data["testType"],
        "verdict": diagnosis["verdict"],
        "headline": diagnosis["headline"],
        "headlineStage": diagnosis["headlineStage"],
        "statuses": diagnosis["statuses"],
        "findings": diagnosis["findings"],
        "caveats": diagnosis["caveats"],
        "warnings": warnings,
        "written": [],
    }
    if not args.check:
        template_path = Path(__file__).resolve().parent.parent / "assets" / "report-template.html"
        try:
            page = render_html(data, diagnosis, template_path.read_text(encoding="utf-8"))
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(page, encoding="utf-8")
        except (OSError, ValueError) as e:
            print(f"error: cannot write the report ({template_path} -> {args.out}): {e}", file=sys.stderr)
            return 2
        result["written"] = [str(args.out)]

    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
