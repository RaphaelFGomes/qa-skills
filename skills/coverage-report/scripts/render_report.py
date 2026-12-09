#!/usr/bin/env python3
"""Render the coverage report (HTML) from normalised coverage JSON plus a narrative spec.

The numbers (traffic lights, gates, gaps to target, worklist ranking, bars, chart) are computed
here from the data; the words (area names, what is working, risks, next steps, which test to add)
come from the spec the skill writes after reading the repo. Nothing numeric is ever taken from the
spec. Formats: references/coverage-data.md (input) and references/report-spec.md (spec).
Python 3.9+ standard library only.

usage: render_report.py [--coverage FILE] [--spec FILE] [--reports-dir DIR] [--out FILE]
                        [--date YYYY-MM-DD] [--force] [--top N]

  --coverage     qa-coverage/1 JSON from parse_coverage.py (omit for a static-mode-only report)
  --spec         narrative and settings JSON (optional; sections without input are left out)
  --reports-dir  where the report goes (default docs/qa/reports); the file is
                 <reports-dir>/coverage-report-<date>.html
  --out          write exactly here instead (use it for a -v2 file)
  --date         report date, default today
  --force        overwrite an existing file (otherwise exit 2 so the skill can ask)
  --top          rows in the "biggest wins" table per package (default 15)

Exit codes: 0 = ok, 1 = invalid input, 2 = usage or IO error (including "file exists").
stdout carries a JSON summary; human-readable errors go to stderr.
"""

import argparse
import datetime
import html
import json
import math
import re
import sys
from pathlib import Path

SCHEMA = "qa-coverage/1"
HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "template.html"
DEFAULT_THRESHOLD = 80
MARGIN = 10
STATIC_GREEN, STATIC_AMBER = 90, 60
METRIC_LABEL = {"lines": "lines", "branches": "decision paths (branches)", "functions": "functions",
                "statements": "statements", "instructions": "instructions"}
GATE_ORDER = ("lines", "statements", "branches", "functions", "instructions")
RANK = {"green": 0, "amber": 1, "red": 2}
LIGHT_LABEL = {"green": "Well tested", "amber": "OK, thin margin", "red": "At risk", "grey": "Not measured"}
VERDICT = {"green": "Healthy", "amber": "Passing, thin margins", "red": "At risk", "grey": "Not measured"}
COLOUR = {"green": "#1e8449", "amber": "#d68910", "red": "#c0392b", "grey": "#9ca3af"}
REVIEW = re.compile(r"\s*<!--\s*REVIEW\s*-->", re.I)
GLOSSARY = [
    ("Coverage", "the share of the code that runs while the automated tests run. Code that never runs "
                 "has no safety net."),
    ("Decision paths (branches)", "the different ways the code can go at an if/else or a switch. "
                                  "Untested paths are where surprises hide."),
    ("End-to-end (E2E)", "tests that drive the real application like a user. They have no percentage: "
                         "they are counted as scenarios exercised."),
    ("Threshold (gate)", "the minimum coverage the team agreed on. Below it, the area is marked at risk."),
]


class InputError(Exception):
    pass


def esc(value):
    return html.escape(str(value), quote=True)


def fmt_pct(p):
    if p is None:
        return "n/a"
    return f"{p:.2f}".rstrip("0").rstrip(".") + "%"


def strip_review(node, counter):
    """Remove <!-- REVIEW --> markers from every string in the spec: they never reach a saved file."""
    if isinstance(node, str):
        cleaned, n = REVIEW.subn("", node)
        counter[0] += n
        return cleaned
    if isinstance(node, list):
        return [strip_review(x, counter) for x in node]
    if isinstance(node, dict):
        return {k: strip_review(v, counter) for k, v in node.items()}
    return node


def json_for_script(obj):
    return (json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def primary(entry):
    for m in ("lines", "statements", "instructions"):
        if m in entry:
            return m
    return None


def covered_enough(c, threshold):
    return c["covered"] * 100 >= threshold * c["total"]


# ---------- gates and lights ----------

def thresholds_for(spec, name):
    cfg = spec.get("thresholds") or {}
    own = cfg.get(name)
    if isinstance(own, dict):
        values = {k: v for k, v in own.items() if k in GATE_ORDER and isinstance(v, (int, float))}
        if values:
            return values, False, own.get("source")
    fallback = cfg.get("default")
    if isinstance(fallback, dict):
        values = {k: v for k, v in fallback.items() if k in GATE_ORDER and isinstance(v, (int, float))}
        if values:
            return values, False, fallback.get("source", "repo-wide default from the settings")
    return {}, True, None


def evaluate(pkg, spec):
    """Gate result for one package: per-metric status, worst light, the weakest gating metric."""
    values, is_default, source = thresholds_for(spec, pkg["name"])
    totals = pkg.get("totals", {})
    if not values:
        m = next((x for x in ("lines", "statements", "instructions") if x in totals), None)
        values = {m: DEFAULT_THRESHOLD} if m else {}
    gates = []
    for m in GATE_ORDER:
        if m not in values or m not in totals or not totals[m]["total"]:
            continue
        c, t = totals[m], values[m]
        if not covered_enough(c, t):
            light = "red"
        elif t >= 100 or covered_enough(c, t + MARGIN):
            light = "green"
        else:
            light = "amber"
        gates.append({"metric": m, "threshold": t, "pct": c["pct"], "covered": c["covered"],
                      "total": c["total"], "light": light, "margin": (c["pct"] or 0) - t})
    if not gates:
        return {"name": pkg["name"], "light": "grey", "gates": [], "weakest": None,
                "default_threshold": is_default, "threshold_source": source}
    worst = max(gates, key=lambda g: RANK[g["light"]])["light"]
    weakest = min(gates, key=lambda g: g["margin"])
    return {"name": pkg["name"], "light": worst, "gates": gates, "weakest": weakest,
            "default_threshold": is_default, "threshold_source": source}


def meaning(ev, area_note):
    if not ev["gates"]:
        return area_note or "No metric could be measured."
    failing = [g for g in ev["gates"] if g["light"] == "red"]
    if failing:
        parts = [f"{METRIC_LABEL[g['metric']]} coverage {fmt_pct(g['pct'])} is below the {g['threshold']:g}% bar"
                 for g in failing]
        text = "; ".join(parts) + "."
    else:
        w = ev["weakest"]
        text = (f"Passes the gate; the tightest metric is {METRIC_LABEL[w['metric']]} at {fmt_pct(w['pct'])} "
                f"against a {w['threshold']:g}% bar.")
    if ev["default_threshold"]:
        text += " The bar is a stated default, not a project rule."
    return text + (f" {area_note}" if area_note else "")


# ---------- worklist ----------

def ranges(lines, limit=8):
    if not lines:
        return ""
    out, start, prev = [], lines[0], lines[0]
    for n in lines[1:] + [None]:
        if n is not None and n == prev + 1:
            prev = n
            continue
        out.append(str(start) if start == prev else f"{start}-{prev}")
        start = prev = n
    shown = out[:limit]
    return ", ".join(shown) + (f" (+{len(out) - limit} more)" if len(out) > limit else "")


def folder(path):
    return path.rsplit("/", 1)[0] if "/" in path else "."


def worklist(pkg, ev, spec, top, min_zero):
    m = primary_metric_for_gate(pkg, ev)
    if not m:
        return None
    t = next((g["threshold"] for g in ev["gates"] if g["metric"] == m), DEFAULT_THRESHOLD)
    tot = pkg["totals"][m]
    need = max(0, math.ceil(tot["total"] * t / 100 - 1e-9) - tot["covered"])
    files = []
    for f in pkg["files"]:
        if m in f and f[m]["total"] > f[m]["covered"]:
            files.append({"path": f["path"], "pct": f[m]["pct"], "uncovered": f[m]["total"] - f[m]["covered"],
                          "total": f[m]["total"], "covered": f[m]["covered"],
                          "uncovered_lines": f.get("uncovered_lines")})
    by_folder = {}
    for f in files:
        by_folder[folder(f["path"])] = by_folder.get(folder(f["path"]), 0) + f["uncovered"]
    hot = None
    if by_folder:
        name, unc = max(by_folder.items(), key=lambda kv: (kv[1], kv[0]))
        hot = {"folder": name, "uncovered": unc, "of": sum(by_folder.values())}
    ranked = sorted(files, key=lambda f: (-f["uncovered"], f["path"]))
    zero = [f for f in ranked if f["covered"] == 0 and f["total"] >= min_zero]
    tests = (spec.get("worklist") or {}).get("tests") or {}
    wins = []
    for f in ranked[:top]:
        info = tests.get(f["path"]) or {}
        wins.append({**f, "kind": "create" if f["covered"] == 0 else "deepen",
                     "test": info.get("test"), "effort": info.get("effort")})
    return {"metric": m, "threshold": t, "need": need, "hot": hot, "zero": zero, "wins": wins,
            "under": [f for f in ranked if not covered_enough({"covered": f["covered"], "total": f["total"]}, t)]}


def primary_metric_for_gate(pkg, ev):
    for m in ("lines", "statements", "instructions"):
        if m in pkg.get("totals", {}) and pkg["totals"][m]["total"]:
            return m
    return None


# ---------- static mode ----------

def static_layers(spec):
    out = []
    for layer in (spec.get("static") or {}).get("layers") or []:
        den = list(dict.fromkeys(layer.get("denominator") or []))
        cov = set(layer.get("covered") or [])
        covered = [x for x in den if x in cov]
        untested = [x for x in den if x not in cov]
        ratio = (len(covered) * 100 // len(den)) if den else None
        if ratio is None:
            light = "grey"
        elif ratio >= STATIC_GREEN:
            light = "green"
        elif ratio >= STATIC_AMBER:
            light = "amber"
        else:
            light = "red"
        out.append({"layer": layer.get("layer", "layer"), "unit": layer.get("unit", "modules"),
                    "total": len(den), "covered": len(covered), "ratio": ratio, "light": light,
                    "untested": untested, "confidence": layer.get("confidence", "medium"),
                    "note": layer.get("note")})
    return out


# ---------- HTML pieces ----------

def chip(light, text=None):
    c = COLOUR[light]
    bg = {"green": "#eafaf1", "amber": "#fef5e7", "red": "#fdecea", "grey": "#f3f4f6"}[light]
    return f'<span class="chip" style="color:{c};background:{bg};border-color:{c}">{esc(text or LIGHT_LABEL[light])}</span>'


def bar(pct, light, label, tick=None):
    width = 0 if pct is None else max(0, min(100, pct))
    tk = f'<span class="tick" style="left:{tick:g}%"></span>' if tick is not None else ""
    return (f'<div class="bar"><div class="track"><div class="fill {light}" style="width:{width:g}%"></div>{tk}</div>'
            f'<span class="label">{esc(label)}</span></div>')


def table(headers, rows, num=()):
    th = "".join(f'<th class="num">{esc(h)}</th>' if i in num else f"<th>{esc(h)}</th>" for i, h in enumerate(headers))
    body = ""
    for row in rows:
        body += "<tr>" + "".join(
            f'<td class="num">{c}</td>' if i in num else f"<td>{c}</td>" for i, c in enumerate(row)) + "</tr>"
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def path_cell(p):
    return f'<span class="path">{esc(p)}</span>'


def chart_svg(rows):
    """rows: (label, pct, light, value_text, threshold). Everything exported is drawn in the SVG."""
    if not rows:
        return ""
    width, left, right, row_h = 760, 230, 170, 30
    height = 40 + row_h * len(rows)
    track = width - left - right
    font = "-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, Helvetica, Arial, sans-serif"
    parts = [f'<svg id="coverage-chart" xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" role="img" aria-label="Coverage by area">',
             f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
             f'<text x="12" y="22" font-family="{font}" font-size="13" font-weight="700" fill="#1f2937">'
             f'Coverage by area (tick = threshold)</text>']
    for i, (label, pct, light, value, thr) in enumerate(rows):
        y = 40 + i * row_h
        w = 0 if pct is None else track * max(0, min(100, pct)) / 100
        parts.append(f'<text x="12" y="{y + 15}" font-family="{font}" font-size="12" fill="#374151">{esc(label[:34])}</text>')
        parts.append(f'<rect x="{left}" y="{y + 4}" width="{track}" height="14" rx="4" fill="#e5e7eb"/>')
        parts.append(f'<rect x="{left}" y="{y + 4}" width="{w:.1f}" height="14" rx="4" fill="{COLOUR[light]}"/>')
        if thr is not None:
            tx = left + track * thr / 100
            parts.append(f'<rect x="{tx:.1f}" y="{y + 1}" width="2" height="20" fill="#111827"/>')
        parts.append(f'<text x="{left + track + 10}" y="{y + 15}" font-family="{font}" font-size="12" fill="#1f2937">{esc(value)}</text>')
    parts.append("</svg>")
    buttons = ('<div class="toolbar"><button class="action" id="downloadPng" type="button">Download PNG</button>'
               '<button class="action" id="downloadSvg" type="button">Download SVG</button></div>')
    return f'<div class="chart">{"".join(parts)}</div>{buttons}'


# ---------- assembly ----------

def build(cov, spec, date, top):
    packages = cov["packages"] if cov else []
    areas = spec.get("areas") or {}
    min_zero = int((spec.get("worklist") or {}).get("min_zero_lines", 10))
    evals = [evaluate(p, spec) for p in packages]
    layers = static_layers(spec)
    unmeasured = spec.get("unmeasured") or []
    lights = [e["light"] for e in evals if e["light"] != "grey"] + [x["light"] for x in layers if x["light"] != "grey"]
    overall = max(lights, key=lambda x: RANK[x]) if lights else "grey"
    missing = []

    def label(name):
        return (areas.get(name) or {}).get("label") or name

    # glance rows and chart
    glance, chart_rows = [], []
    for p, ev in zip(packages, evals):
        w = ev["weakest"]
        note = (areas.get(p["name"]) or {}).get("meaning")
        if w:
            text = f"{fmt_pct(w['pct'])} of {METRIC_LABEL[w['metric']]} ({w['covered']}/{w['total']})"
            cell = bar(w["pct"], ev["light"], text, w["threshold"])
            chart_rows.append((label(p["name"]), w["pct"], ev["light"], text, w["threshold"]))
        else:
            cell = "<span class='muted'>no percentage available</span>"
        glance.append([esc(label(p["name"])), chip(ev["light"]), cell, esc(meaning(ev, note))])
    for x in layers:
        text = f"{x['covered']} of {x['total']} {x['unit']} have at least one test"
        cell = bar(x["ratio"], x["light"], text)
        chart_rows.append((x["layer"], x["ratio"], x["light"], f"{x['covered']} of {x['total']} {x['unit']}", None))
        extra = " Breadth only: not a coverage percentage, and not depth."
        if x["confidence"] == "low":
            extra += " Low confidence: the mapping is heuristic."
        glance.append([esc(x["layer"]), chip(x["light"]), cell,
                       esc((x["note"] or f"{len(x['untested'])} of {x['total']} {x['unit']} have no test at all.") + extra)])
    for u in unmeasured:
        glance.append([esc(u.get("area", "area")), chip("grey"),
                       "<span class='muted'>not measured</span>", esc(u.get("reason", "No reason given."))])
    for item in spec.get("e2e_inventory") or []:
        st = {"covered": "green", "partial": "amber", "none": "red"}.get(item.get("status"), "grey")
        glance.append([esc(item.get("suite", "E2E suite")),
                       chip(st, LIGHT_LABEL[st] if item.get("status") in ("covered", "partial", "none") else "Inventory only"),
                       f"<span class='muted'>{esc(item.get('specs', '?'))} specs, {esc(item.get('scenarios', '?'))} scenarios (no %)</span>",
                       esc(item.get("areas", "Behavioural coverage: scenarios exercised, not a percentage."))])

    headline = VERDICT[overall]
    if unmeasured and overall != "grey":
        headline += f" ({len(unmeasured)} area{'s' if len(unmeasured) != 1 else ''} not measured)"
    sentence = spec.get("verdict_sentence")
    if not sentence:
        missing.append("verdict_sentence")
    verdict = (f'<section class="verdict bg-{overall}"><div class="headline {overall}">{esc(headline)}</div>'
               f'{"<p>" + esc(sentence) + "</p>" if sentence else ""}</section>')

    source = spec.get("source") or {}
    newest = max((p["artifact_modified"] for p in packages), default=None)
    if source.get("kind") == "fresh":
        provenance = "fresh measurement"
    elif source.get("kind") in ("cached", "ci"):
        provenance = source.get("note") or f"figures cached from {(newest or date)[:10]}"
    elif packages:
        provenance = f"read from artifacts dated {(newest or date)[:10]}"
    else:
        provenance = "static mapping, no tests were run"
    title = spec.get("title") or "Test Coverage Report"
    scope = spec.get("scope") or "whole repository"
    project = spec.get("project")
    header = (f"<header><h1>{esc(title)}</h1><p class='subtitle'>{esc(project + ' · ' if project else '')}"
              f"{esc(scope)} · {esc(date)} · {esc(provenance)}</p></header>")

    glance_html = "<h2>At a glance</h2>" + (
        table(["Area", "Health", "How well tested", "What it means"], glance) if glance else
        "<p class='muted'>Nothing was measured.</p>")

    # executive half
    ex = ""
    if spec.get("working_well"):
        ex += "<h2>What is working well</h2><ul>" + "".join(f"<li>{esc(x)}</li>" for x in spec["working_well"]) + "</ul>"
    else:
        missing.append("working_well")
    if spec.get("risks"):
        ex += "<h2>Where the risk is</h2><ul>" + "".join(
            f"<li><strong>{esc(r.get('area', ''))}</strong>: {esc(r.get('text', ''))}</li>"
            if isinstance(r, dict) else f"<li>{esc(r)}</li>" for r in spec["risks"]) + "</ul>"
    else:
        missing.append("risks")
    if spec.get("next_steps"):
        rows = [[str(i), esc(s.get("action", "")), esc(s.get("why", "")), esc(s.get("effort", ""))]
                for i, s in enumerate(spec["next_steps"], 1)]
        ex += "<h2>Recommended next steps</h2>" + table(["Priority", "Action", "Why it matters", "Rough effort"], rows)
    else:
        missing.append("next_steps")
    ex += "<h2>What the terms mean</h2><ul>" + "".join(
        f"<li><strong>{esc(a)}</strong>: {esc(b)}</li>" for a, b in GLOSSARY) + "</ul>"

    # developer worklist
    wl_html = "<h2>Where to focus to raise coverage (developer worklist)</h2>"
    wl_data = []
    for p, ev in zip(packages, evals):
        wl = worklist(p, ev, spec, top, min_zero)
        if not wl:
            continue
        wl_data.append((p, wl))
        kpis = [("Gap to target",
                 f"~{wl['need']} more covered {wl['metric']}" if wl["need"] else "Target already met",
                 f"to reach {wl['threshold']:g}% of {wl['metric']}"),
                ("Hot spot", wl["hot"]["folder"] if wl["hot"] else "none",
                 f"{wl['hot']['uncovered']} of {wl['hot']['of']} uncovered {wl['metric']}" if wl["hot"] else "")]
        wl_html += f"<h3>{esc(label(p['name']))}</h3><div class='kpis'>" + "".join(
            f"<div class='kpi'><div class='k'>{esc(k)}</div><div class='v'>{esc(v)}</div><div class='d'>{esc(d)}</div></div>"
            for k, v, d in kpis) + "</div>"
        if wl["zero"]:
            wl_html += "<p><strong>Completely untested (0%):</strong></p>" + table(
                ["File", wl["metric"].capitalize(), "Test to add"],
                [[path_cell(f["path"]), str(f["total"]), esc(((spec.get("worklist") or {}).get("tests") or {})
                                                            .get(f["path"], {}).get("test", "not specified"))]
                 for f in wl["zero"]], num=(1,))
        if wl["wins"]:
            rows = [[path_cell(f["path"]), fmt_pct(f["pct"]), str(f["uncovered"]), f["kind"],
                     esc(f["test"] or "not specified"), esc(f["effort"] or "")] for f in wl["wins"]]
            wl_html += "<p><strong>Biggest wins, by uncovered " + esc(wl["metric"]) + ":</strong></p>" + table(
                ["File", "Now", "To gain", "Kind", "Concrete test to add", "Effort"], rows, num=(1, 2))
            if any(not f["test"] for f in wl["wins"]):
                missing.append("worklist.tests")
    if not wl_data:
        wl_html += "<p class='muted'>No per-file numbers are available, so there is no line-level worklist.</p>"
        if layers:
            wl_html += "<h3>Untested, from the static map</h3>" + "".join(
                f"<p><strong>{esc(x['layer'])}</strong> ({len(x['untested'])})</p><ul>"
                + "".join(f"<li>{path_cell(u)}</li>" for u in x["untested"]) + "</ul>" for x in layers if x["untested"])

    # appendix
    ap = "<h3>Numeric coverage versus thresholds</h3>"
    rows = []
    for p, ev in zip(packages, evals):
        t = p["totals"]
        cells = [esc(p["name"])]
        for m in ("lines", "branches", "functions", "statements"):
            cells.append(fmt_pct(t[m]["pct"]) if m in t else "-")
        if ev["gates"]:
            thr = ", ".join(f"{g['metric']} {g['threshold']:g}%" for g in ev["gates"]) + (" (default)" if ev["default_threshold"] else "")
            fails = [g["metric"] for g in ev["gates"] if g["light"] == "red"]
            gate = "Fail: " + ", ".join(fails) if fails else "Pass"
        else:
            thr, gate = "-", "n/a"
        cells += [esc(thr + (f" [{ev['threshold_source']}]" if ev["threshold_source"] else "")), esc(gate),
                  esc(f"{p['format']}, {p['artifact_modified'][:10]}")]
        rows.append(cells)
    if rows:
        ap += table(["Package", "Lines", "Branches", "Functions", "Statements", "Threshold", "Gate", "Source"], rows, num=(1, 2, 3, 4))
    else:
        ap += "<p class='muted'>No numeric coverage in this report.</p>"
    for p, wl in wl_data:
        if wl["under"]:
            ap += f"<h3>Files under threshold: {esc(p['name'])}</h3>" + table(
                ["File", "Now", "Uncovered", "Uncovered lines"],
                [[path_cell(f["path"]), fmt_pct(f["pct"]), str(f["uncovered"]), esc(ranges(f["uncovered_lines"] or []) or "n/a")]
                 for f in wl["under"]], num=(1, 2))
    if spec.get("e2e_inventory"):
        ap += "<h3>Behavioural E2E inventory</h3>" + table(
            ["Suite", "Framework", "Specs", "Scenarios", "Areas"],
            [[esc(i.get("suite", "")), esc(i.get("framework", "")), esc(i.get("specs", "?")),
              esc(i.get("scenarios", "?")), esc(i.get("areas", ""))] for i in spec["e2e_inventory"]], num=(2, 3))
    if spec.get("e2e_missing"):
        ap += "<h3>Expected-but-missing E2E scenarios</h3>" + table(
            ["Feature", "Expected scenario", "Note"],
            [[esc(i.get("feature", "")), esc(i.get("scenario", "")), esc(i.get("note", ""))] for i in spec["e2e_missing"]])
    for x in layers:
        ap += f"<h3>Static map: {esc(x['layer'])}</h3><p>{x['covered']} of {x['total']} {esc(x['unit'])} have at least one test (breadth, not depth).</p>"
        if x["untested"]:
            ap += "<ul>" + "".join(f"<li>{path_cell(u)}</li>" for u in x["untested"]) + "</ul>"
    appendix = f"<details><summary>Technical appendix (for engineers)</summary>{ap}</details>"

    notes = list(spec.get("notes") or [])
    foot = [f"Scope: {scope}", f"Source: {provenance}"]
    if any(e["default_threshold"] for e in evals):
        foot.append(f"Where no threshold was configured, {DEFAULT_THRESHOLD}% is used as a stated default, not a project rule.")
    foot.append("Light rule: green when every gated metric is at least 10 points above its threshold, amber when it passes "
                "within 10 points, red below. Static presence maps use 90% / 60% cut-offs, also defaults.")
    foot_html = "<footer>" + "".join(f"<div>{esc(x)}</div>" for x in foot + notes) + "</footer>"

    data = {"title": title, "file_stem": "coverage-report-" + date, "date": date, "verdict": overall,
            "areas": [{"name": e["name"], "light": e["light"],
                       "weakest": e["weakest"]} for e in evals]}
    summary = {
        "overall": overall,
        "areas": [{"name": e["name"], "light": e["light"],
                   **({"weakest_metric": e["weakest"]["metric"], "pct": e["weakest"]["pct"],
                       "threshold": e["weakest"]["threshold"]} if e["weakest"] else {}),
                   "default_threshold": e["default_threshold"],
                   "gap_to_target": next((wl["need"] for p, wl in wl_data if p["name"] == e["name"]), None)}
                  for e in evals],
        "static_layers": [{k: x[k] for k in ("layer", "total", "covered", "ratio", "light")} for x in layers],
        "unmeasured": len(unmeasured),
        "missing_narrative": sorted(set(missing)),
    }
    return {"TITLE_TEXT": esc(title), "HEADER": header, "VERDICT": verdict, "GLANCE": glance_html,
            "CHART": chart_svg(chart_rows), "EXECUTIVE": ex, "WORKLIST": wl_html, "APPENDIX": appendix,
            "FOOTER": foot_html, "DATA_JSON": json_for_script(data)}, summary


def validate_coverage(cov):
    if not isinstance(cov, dict) or cov.get("schema") != SCHEMA or not isinstance(cov.get("packages"), list):
        raise InputError(f"coverage file is not {SCHEMA} (run parse_coverage.py with --out)")
    for p in cov["packages"]:
        for key in ("name", "totals", "files", "artifact_modified", "format"):
            if key not in p:
                raise InputError(f"package {p.get('name', '?')!r} lacks '{key}'")


def render(template_text, parts):
    out = template_text
    for key, value in parts.items():
        out = out.replace("{{" + key + "}}", value)
    left = re.findall(r"\{\{[A-Z_]+\}\}", out)
    if left:
        raise InputError(f"template placeholders left unfilled: {sorted(set(left))}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render the coverage report HTML")
    ap.add_argument("--coverage", type=Path)
    ap.add_argument("--spec", type=Path)
    ap.add_argument("--reports-dir", type=Path, default=Path("docs/qa/reports"))
    ap.add_argument("--out", type=Path)
    ap.add_argument("--date")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--top", type=int, default=15)
    args = ap.parse_args(argv)

    date = args.date or datetime.date.today().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        print("error: --date must be YYYY-MM-DD", file=sys.stderr)
        return 2
    try:
        cov = json.loads(args.coverage.read_text(encoding="utf-8")) if args.coverage else None
        spec = json.loads(args.spec.read_text(encoding="utf-8")) if args.spec else {}
        template = TEMPLATE.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"error: cannot read input: {e}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"error: invalid JSON: {e}", file=sys.stderr)
        return 1
    try:
        if not isinstance(spec, dict):
            raise InputError("the spec must be a JSON object")
        if cov is not None:
            validate_coverage(cov)
        elif not (spec.get("static") or {}).get("layers"):
            raise InputError("nothing to report: pass --coverage, or a spec with static.layers")
        counter = [0]
        spec = strip_review(spec, counter)
        parts, summary = build(cov, spec, date, args.top)
        html_text = render(template, parts)
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": [str(e)]}, indent=2))
        return 1

    out = args.out or (args.reports_dir / f"coverage-report-{date}.html")
    if out.exists() and not args.force:
        print(f"error: {out} already exists; pass --force to overwrite or choose another --out (for example -v2)",
              file=sys.stderr)
        return 2
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html_text, encoding="utf-8")
    except OSError as e:
        print(f"error: cannot write {out}: {e}", file=sys.stderr)
        return 2
    summary.update({"ok": True, "written": str(out), "review_markers_removed": counter[0]})
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
