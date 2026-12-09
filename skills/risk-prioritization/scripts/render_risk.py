#!/usr/bin/env python3
"""Render the two risk reports (manager and developer HTML) from score_risk.py output.

Both files are always written together. Every number comes from the scored JSON; the optional
narrative file adds words only. Python 3.9+ standard library only.

usage: render_risk.py --scored FILE [--narrative FILE] [--reports-dir DIR] [--date YYYY-MM-DD]
                      [--force] [--top N]

  --scored       qa-risk/1 JSON from score_risk.py --out
  --narrative    optional JSON: title, project, scope, summary_sentence, recommendation,
                 labels {path: {name, why, test_first}}, notes [str]
  --reports-dir  default docs/qa/reports. Files: risk-prioritization-<date>.html (manager) and
                 risk-prioritization-<date>-dev.html (developer)
  --force        overwrite existing files (otherwise exit 2 so the skill can ask)
  --top          items in the chart and attack cards (default 12)

Exit codes: 0 = ok, 1 = invalid input, 2 = usage or IO error (including "file exists").
"""

import argparse
import datetime
import html
import json
import re
import sys
from pathlib import Path

SCHEMA = "qa-risk/1"
TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "template.html"
BAND_LIGHT = {"HIGH": "red", "MEDIUM": "amber", "LOW": "green"}
COLOUR = {"red": "#c0392b", "amber": "#d68910", "green": "#1e8449"}
BG = {"red": "#fdecea", "amber": "#fef5e7", "green": "#eafaf1"}
BORDER = {"red": "#f5b7b1", "amber": "#f5cba7", "green": "#a9dfbf"}
FRIENDLY = {"B": "How central", "C": "How critical", "H": "Recently changed", "D": "Broke before"}
SIGNAL_NAMES = {"C": "Criticality", "H": "Churn", "B": "Blast radius", "D": "Defect history"}
REVIEW = re.compile(r"\s*<!--\s*REVIEW\s*-->", re.I)


class InputError(Exception):
    pass


def esc(v):
    return html.escape(str(v), quote=True)


def clean(node):
    if isinstance(node, str):
        return REVIEW.sub("", node)
    if isinstance(node, list):
        return [clean(x) for x in node]
    if isinstance(node, dict):
        return {k: clean(v) for k, v in node.items()}
    return node


def json_for_script(obj):
    return (json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def humanise(path):
    stem = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    stem = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", stem).replace("_", " ").replace("-", " ").strip()
    return stem[:1].upper() + stem[1:] if stem else path


def num(v):
    return "n/a" if v is None else f"{v:.2f}"


def pct(v):
    return "n/a" if v is None else f"{v:.2f}".rstrip("0").rstrip(".") + "%"


def chip(band):
    l = BAND_LIGHT[band]
    return (f'<span class="chip" style="color:{COLOUR[l]};background:{BG[l]};border-color:{COLOUR[l]}">'
            f'{esc(band)}</span>')


def table(headers, rows, num_cols=()):
    th = "".join(f'<th class="num">{esc(h)}</th>' if i in num_cols else f"<th>{esc(h)}</th>" for i, h in enumerate(headers))
    body = "".join("<tr>" + "".join(f'<td class="num">{c}</td>' if i in num_cols else f"<td>{c}</td>"
                                    for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def mini_bars(g, friendly=True, numbers=False):
    out = ""
    for k in "BCHD":
        v = g["signals"][k]
        name = FRIENDLY[k] if friendly else f"{k} {SIGNAL_NAMES[k]}"
        if v is None:
            out += f'<div class="m dim">{esc(name)}: not available</div>'
            continue
        label = f"{name} {v:.2f}" if numbers else name
        out += (f'<div class="m">{esc(label)}<span class="track"><span class="fill" '
                f'style="width:{v * 100:.0f}%"></span></span></div>')
    return f'<div class="mini">{out}</div>'


def chart(gaps, top):
    rows = gaps[:top]
    if not rows:
        return ""
    width, left, right, row_h = 760, 250, 150, 28
    height = 40 + row_h * len(rows)
    track = width - left - right
    font = "-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, Helvetica, Arial, sans-serif"
    p = [f'<svg id="risk-chart" xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
         f'viewBox="0 0 {width} {height}" role="img" aria-label="Risk score by gap">',
         f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
         f'<text x="12" y="22" font-family="{font}" font-size="13" font-weight="700" fill="#1f2937">'
         f'Risk score, highest priority first</text>']
    for i, g in enumerate(rows):
        y = 40 + i * row_h
        colour = COLOUR[BAND_LIGHT[g["band"]]]
        p.append(f'<text x="12" y="{y + 14}" font-family="{font}" font-size="12" fill="#374151">'
                 f'{esc(g["_name"][:36])}</text>')
        p.append(f'<rect x="{left}" y="{y + 3}" width="{track}" height="14" rx="4" fill="#e5e7eb"/>')
        p.append(f'<rect x="{left}" y="{y + 3}" width="{track * g["risk"]:.1f}" height="14" rx="4" fill="{colour}"/>')
        p.append(f'<text x="{left + track + 10}" y="{y + 14}" font-family="{font}" font-size="12" fill="#1f2937">'
                 f'{g["risk"]:.2f} {esc(g["band"])}</text>')
    p.append("</svg>")
    buttons = ('<div class="toolbar"><button class="action" id="downloadPng" type="button">Download PNG</button>'
               '<button class="action" id="downloadSvg" type="button">Download SVG</button></div>')
    return f'<h2>Risk at a glance</h2><div class="chart">{"".join(p)}</div>{buttons}'


def method_text(doc):
    w = doc["weights"]
    avail = doc["signal_availability"]
    dropped = [k for k in "CHBD" if avail[k]["available_for"] == 0]
    used = [k for k in "CHBD" if k not in dropped]
    lines = [f"Signals used: {', '.join(f'{k} {SIGNAL_NAMES[k]}' for k in used)}."]
    if dropped:
        lines.append("Dropped and re-normalised (never guessed): " +
                     ", ".join(f"{k} {SIGNAL_NAMES[k]}" for k in dropped) + ".")
    partial = [k for k in used if avail[k]["available_for"] < avail[k]["of"]]
    if partial:
        lines.append("Available for only some gaps: " + ", ".join(
            f"{k} ({avail[k]['available_for']} of {avail[k]['of']})" for k in partial) + ".")
    label = "default weights, not a project rule" if doc["weights_are_default"] else "weights from the settings"
    lines.append(f"Weights ({label}): " + ", ".join(f"{k} {w[k]:g}" for k in "BCHD") + ".")
    return lines


def footer(doc, narrative, scope, extra_lines=()):
    src = doc["source"]
    when = (src.get("artifacts_modified") or src.get("generated_at") or "")[:10]
    lines = [f"Scope: {scope}", f"Coverage source: {src['kind']}" + (f", dated {when}" if when else ", date not recorded")] + method_text(doc)
    assumed = sum(1 for g in doc["gaps"] if "C" in g["assumed"])
    if assumed:
        lines.append(f"Criticality was assumed (default 0.5) for {assumed} gap(s) where nothing in the repo said otherwise.")
    promos = [g for g in doc["gaps"] if g["promoted_by_floor"]]
    if promos:
        lines.append(f"Critical floor applied to {len(promos)} gap(s): high blast radius and about 0% covered, so they "
                     "cannot rank below MEDIUM.")
    lines += list(doc.get("warnings", [])) + list(extra_lines) + list(narrative.get("notes") or [])
    return "<footer>" + "".join(f"<div>{esc(x)}</div>" for x in lines) + "</footer>"


def banner(doc, sentence):
    c = doc["counts"]
    worst = "HIGH" if c["HIGH"] else "MEDIUM" if c["MEDIUM"] else "LOW"
    l = BAND_LIGHT[worst]
    head = (f"{c['HIGH']} high-risk gap{'s' if c['HIGH'] != 1 else ''} to fix first" if c["HIGH"] else
            f"No high-risk gaps; {c['MEDIUM']} to plan for" if c["MEDIUM"] else "No high or medium risk gaps")
    p = f"<p>{esc(sentence)}</p>" if sentence else ""
    return f'<section class="verdict bg-{l}"><div class="headline {l}">{esc(head)}</div>{p}</section>'


def label_of(g):
    return g["_name"]


def prepare(doc, narrative):
    labels = narrative.get("labels") or {}
    for g in doc["gaps"]:
        info = labels.get(g["path"]) or {}
        g["_name"] = info.get("name") or g.get("label") or humanise(g["path"])
        g["_named"] = bool(info.get("name") or g.get("label"))
        g["_why"] = info.get("why") or g.get("why")
        g["_test"] = info.get("test_first") or g.get("test_first")
    return doc


def manager_page(doc, nar, scope, date, top):
    gaps = doc["gaps"]
    by = {b: [g for g in gaps if g["band"] == b] for b in ("HIGH", "MEDIUM", "LOW")}
    body = ("<h2>What this means</h2><p>Each item below is important code that has no automated safety net, or "
            "only a thin one. They are ranked by how much damage a failure could do and how likely a failure is, "
            "not by how easy they are to fix.</p>"
            '<p class="legend"><span><strong class="red">HIGH</strong>: fix first</span>'
            '<span><strong class="amber">MEDIUM</strong>: plan for it</span>'
            '<span><strong class="green">LOW</strong>: fine for now</span></p>')
    if nar.get("recommendation"):
        body += f"<p><strong>What we recommend:</strong> {esc(nar['recommendation'])}</p>"
    if by["HIGH"]:
        body += "<h2>Start here</h2>"
        for g in by["HIGH"]:
            body += (f'<div class="card" style="background:{BG["red"]};border-color:{BORDER["red"]}">'
                     f'<h3>{chip("HIGH")} {esc(g["_name"])}</h3>'
                     f'<p class="why">{esc(g["_why"] or "Ranked high on the scored signals; the detail table shows why.")}</p>'
                     f'<p class="safety">{g["uncovered"]} {esc(g["metric"])} of this code run with no automated test watching them.'
                     f'{" Promoted by the critical floor." if g["promoted_by_floor"] else ""}</p>'
                     f'{mini_bars(g)}</div>')
    if by["MEDIUM"]:
        body += "<h2>Plan for these</h2>" + table(
            ["Area", "Why", "Untested"],
            [[esc(g["_name"]), esc(g["_why"] or ""), f'{g["uncovered"]} {esc(g["metric"])}'] for g in by["MEDIUM"]],
            num_cols=(2,))
    if by["LOW"]:
        body += (f"<h2>Fine for now</h2><p>{len(by['LOW'])} lower-risk gap{'s' if len(by['LOW']) != 1 else ''}, "
                 f"{sum(g['uncovered'] for g in by['LOW'])} untested {esc(by['LOW'][0]['metric'])} in total. "
                 "No action needed yet.</p>")
    rows = [[str(g["rank"]), f'<span class="path">{esc(g["path"])}</span>', num(g["risk"]), esc(g["band"]),
             pct(g["pct"]), str(g["uncovered"]),
             " ".join(f"{k} {num(g['signals'][k])}" for k in "CHBD")] for g in gaps]
    detail = ("<details><summary>For engineers: full score detail</summary>" +
              table(["#", "File", "Score", "Band", "Covered", "Uncovered", "Signals"], rows, num_cols=(0, 2, 4, 5)) +
              "</details>")
    return body, detail


def dev_page(doc, nar, date, top):
    gaps = doc["gaps"]
    c = doc["counts"]
    stats = [("Gaps scored", len(gaps)), ("Uncovered total", doc["total_uncovered"]), ("HIGH", c["HIGH"]),
             ("MEDIUM", c["MEDIUM"]), ("LOW", c["LOW"])]
    body = '<div class="strip">' + "".join(f'<div class="s"><b>{esc(v)}</b>{esc(k)}</div>' for k, v in stats) + "</div>"
    highs = [g for g in gaps if g["band"] == "HIGH"][:top]
    if highs:
        body += "<h2>Attack list</h2>"
        for g in highs:
            raw = g["raw"]
            ch = raw.get("churn") or {}
            git = (f"in diff: {'yes' if ch.get('in_diff') else 'no'}, last change {ch.get('days_since_change', 'n/a')} days ago, "
                   f"{ch.get('commits_in_window', 'n/a')} commit(s) in window" if ch else "no git data")
            body += (f'<div class="card" style="background:{BG["red"]};border-color:{BORDER["red"]}">'
                     f'<h3>{chip("HIGH")} <span class="path">{esc(g["path"])}</span> &nbsp; {num(g["risk"])}</h3>'
                     f'<p class="safety">{pct(g["pct"])} of {esc(g["metric"])} covered, {g["uncovered"]} uncovered. {esc(git)}. '
                     f'Fan-in: {esc(raw.get("fan_in", "n/a"))}. Defects: {esc(raw.get("defects", "n/a"))}.</p>'
                     f'<p class="safety">Blast basis: {esc(g["basis"]["B"])}.</p>'
                     f'{"<p class=why>Test first: " + esc(g["_test"]) + "</p>" if g["_test"] else ""}'
                     f'{mini_bars(g, friendly=False, numbers=True)}</div>')
    rows = []
    for g in gaps:
        ch = g["raw"].get("churn") or {}
        rows.append([str(g["rank"]), f'<span class="path">{esc(g["path"])}</span>', num(g["risk"]), esc(g["band"]),
                     pct(g["pct"]), str(g["uncovered"]), esc(ch.get("days_since_change", "n/a")),
                     esc(ch.get("commits_in_window", "n/a")), "yes" if ch.get("in_diff") else "no",
                     esc(g["raw"].get("defects", "n/a")), esc(g["raw"].get("fan_in", "n/a")),
                     num(g["signals"]["C"]), num(g["signals"]["H"]), num(g["signals"]["B"]), num(g["signals"]["D"]),
                     esc(", ".join(filter(None, ["promoted by floor" if g["promoted_by_floor"] else "",
                                                 "C assumed" if "C" in g["assumed"] else ""])))])
    body += "<h2>All scored gaps</h2>" + table(
        ["#", "File", "Score", "Band", "Cov", "Unc", "Days", "Commits", "Diff", "Bugs", "Fan-in", "C", "H", "B", "D", "Notes"],
        rows, num_cols=(0, 2, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14))
    w = doc["weights"]
    body += ("<h2>Method</h2><ul>"
             f"<li>risk = (wC*C + wH*H + wB*B + wD*D) / sum of the weights of the available signals; weights "
             f"{', '.join(f'{k}={w[k]:g}' for k in 'CHBD')}.</li>"
             f"<li>Bands: HIGH at {esc(doc['bands']['HIGH'])}, MEDIUM at {esc(doc['bands']['MEDIUM'])}, LOW below.</li>"
             f"<li>Critical floor: blast at least {doc['floor']['blast_at_least']} and coverage at most "
             f"{doc['floor']['pct_at_most']:g}% means at least MEDIUM.</li>"
             "<li>Within a band, larger uncovered counts come first.</li>"
             "<li>Churn: in the diff 1.0; else by days since last change (7: 0.8, 30: 0.5, 90: 0.3, older 0.1) plus up to 0.2 "
             "for repeated change.</li>"
             "<li>Blast: the higher of fan-in (0: 0.1, 1-2: 0.3, 3-5: 0.5, 6-10: 0.7, more: 0.9, a heuristic import "
             "scan) and 0.9 for a privileged or irreversible operation named in the path.</li>"
             "<li>Defects: 0: 0, 1-2: 0.4, 3-5: 0.7, 6 or more: 1.0.</li></ul>")
    if doc["commands"]:
        body += "<h3>Commands run</h3><pre>" + esc("\n".join(doc["commands"])) + "</pre>"
    raw_rows = [[f'<span class="path">{esc(g["path"])}</span>', esc(g["basis"]["C"]), esc(g["basis"]["H"]),
                 esc(g["basis"]["B"]), esc(g["basis"]["D"])] for g in gaps]
    detail = ("<details><summary>Raw signal basis per gap</summary>" +
              table(["File", "C basis", "H basis", "B basis", "D basis"], raw_rows) + "</details>")
    return body, detail


def build_page(template, title, header_sub, banner_html, body, chart_html, detail, foot, data):
    out = template
    parts = {"TITLE_TEXT": esc(title), "HEADER": f"<header><h1>{esc(title)}</h1><p class='subtitle'>{esc(header_sub)}</p></header>",
             "BANNER": banner_html, "BODY": body, "CHART": chart_html, "DETAIL": detail, "FOOTER": foot,
             "DATA_JSON": json_for_script(data)}
    for k, v in parts.items():
        out = out.replace("{{" + k + "}}", v)
    left = re.findall(r"\{\{[A-Z_]+\}\}", out)
    if left:
        raise InputError(f"template placeholders left unfilled: {sorted(set(left))}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render the manager and developer risk reports")
    ap.add_argument("--scored", type=Path, required=True)
    ap.add_argument("--narrative", type=Path)
    ap.add_argument("--reports-dir", type=Path, default=Path("docs/qa/reports"))
    ap.add_argument("--date")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--top", type=int, default=12)
    args = ap.parse_args(argv)
    date = args.date or datetime.date.today().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        print("error: --date must be YYYY-MM-DD", file=sys.stderr)
        return 2
    try:
        doc = json.loads(args.scored.read_text(encoding="utf-8"))
        nar = json.loads(args.narrative.read_text(encoding="utf-8")) if args.narrative else {}
        template = TEMPLATE.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"error: cannot read input: {e}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"error: invalid JSON: {e}", file=sys.stderr)
        return 1
    try:
        if not isinstance(doc, dict) or doc.get("schema") != SCHEMA or not isinstance(doc.get("gaps"), list) or not doc["gaps"]:
            raise InputError(f"scored file is not a non-empty {SCHEMA} document (run score_risk.py with --out)")
        if not isinstance(nar, dict):
            raise InputError("the narrative must be a JSON object")
        nar = clean(nar)
        doc = prepare(doc, nar)
        title = nar.get("title") or "Risk-Based Test Priorities"
        scope = nar.get("scope") or "whole repository"
        proj = nar.get("project")
        sub = f"{proj + ' · ' if proj else ''}{scope} · {date}"
        unnamed = sum(1 for g in doc["gaps"] if not g["_named"])
        data = {"title": title, "file_stem": f"risk-prioritization-{date}", "counts": doc["counts"],
                "gaps": [{"rank": g["rank"], "path": g["path"], "risk": g["risk"], "band": g["band"]} for g in doc["gaps"]]}
        extra = [f"{unnamed} gap(s) have no plain-language name; the name shown is derived from the file name."] if unnamed else []
        m_body, m_detail = manager_page(doc, nar, scope, date, args.top)
        manager = build_page(template, title, sub, banner(doc, nar.get("summary_sentence")), m_body,
                             chart(doc["gaps"], args.top), m_detail, footer(doc, nar, scope, extra),
                             {**data, "file_stem": f"risk-prioritization-{date}"})
        d_body, d_detail = dev_page(doc, nar, date, args.top)
        dev = build_page(template, title + " (developer view)", sub, banner(doc, nar.get("summary_sentence")), d_body,
                         chart(doc["gaps"], args.top), d_detail,
                         footer(doc, nar, scope, extra + [f"Manager view: risk-prioritization-{date}.html"]),
                         {**data, "file_stem": f"risk-prioritization-{date}-dev"})
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": [str(e)]}, indent=2))
        return 1
    mpath = args.reports_dir / f"risk-prioritization-{date}.html"
    dpath = args.reports_dir / f"risk-prioritization-{date}-dev.html"
    existing = [str(p) for p in (mpath, dpath) if p.exists()]
    if existing and not args.force:
        print(f"error: already exists: {', '.join(existing)}; pass --force to overwrite", file=sys.stderr)
        return 2
    try:
        args.reports_dir.mkdir(parents=True, exist_ok=True)
        mpath.write_text(manager, encoding="utf-8")
        dpath.write_text(dev, encoding="utf-8")
    except OSError as e:
        print(f"error: cannot write: {e}", file=sys.stderr)
        return 2
    print(json.dumps({"ok": True, "manager": str(mpath), "developer": str(dpath), "counts": doc["counts"],
                      "unnamed_gaps": unnamed, "warnings": doc.get("warnings", [])}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
