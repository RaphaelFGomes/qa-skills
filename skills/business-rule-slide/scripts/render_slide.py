#!/usr/bin/env python3
"""Render a business-rule slide spec (.json) into one self-contained HTML slide.

The .json spec is the single source of truth; the .html is always regenerated from it. The spec
format is in references/slide-spec.md, the theme keys in references/themes.md. The HTML lays the
slide out as SVG at 1280x720 and offers Download PNG (2x) and Download SVG, with no network access.
Python 3.9+ standard library only.

usage: render_slide.py <slug>-rule-slide.json [--out-dir DIR] [--check]

  --check     validate and print the summary, write nothing
  --out-dir   where to write the .html (default: next to the .json)

Exit codes: 0 = ok (warnings may be present), 1 = validation errors, 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors and warnings go to stderr.
"""

import argparse
import copy
import html
import json
import re
import sys
from pathlib import Path

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
COLOR_KEYS = (
    "background", "background_end", "surface", "border", "text", "muted", "accent",
    "pass", "block", "warn", "skip", "actor", "batch", "integration",
)
# Keep in sync with the preset table in references/themes.md (tests enforce it).
PRESETS = {
    "light": {
        "font": SANS,
        "font_mono": MONO,
        "logo_text": "",
        "colors": {
            "background": "#FFFFFF",
            "background_end": "#EEF2FF",
            "surface": "#F8FAFC",
            "border": "#E2E8F0",
            "text": "#0F172A",
            "muted": "#475569",
            "accent": "#4338CA",
            "pass": "#15803D",
            "block": "#B91C1C",
            "warn": "#B45309",
            "skip": "#64748B",
            "actor": "#2563EB",
            "batch": "#7C3AED",
            "integration": "#0E7490",
        },
    },
    "dark": {
        "font": SANS,
        "font_mono": MONO,
        "logo_text": "",
        "colors": {
            "background": "#0F172A",
            "background_end": "#312E81",
            "surface": "#FFFFFF14",
            "border": "#FFFFFF33",
            "text": "#F8FAFC",
            "muted": "#CBD5E1",
            "accent": "#FACC15",
            "pass": "#4ADE80",
            "block": "#F87171",
            "warn": "#FBBF24",
            "skip": "#94A3B8",
            "actor": "#60A5FA",
            "batch": "#C084FC",
            "integration": "#22D3EE",
        },
    },
}
STATES = ("pass", "block", "warn", "skip")
PILL_STATES = STATES + ("info",)
KINDS = ("actor", "batch", "integration")
DEFAULT_LEGEND = {"pass": "Allowed", "block": "Blocked", "warn": "Needs review", "skip": "Not applied"}
DEFAULT_LANES = {"entry": "Entry points", "conditions": "Conditions", "outcomes": "Outcome"}
MAX_CARDS = 4
MAX_SEPARATORS = 2
MAX_PILLS = 3

HEX_RE = re.compile(r"^#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$")
FONT_RE = re.compile(r"^[A-Za-z0-9 ,'\"._-]+$")
BADGE_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]*$")
REVIEW_RE = re.compile(r"<!--\s*REVIEW", re.I)

TOP_KEYS = {
    "title", "kicker", "subtitle", "note", "lanes", "order_hint", "entry", "conditions",
    "outcomes", "footer", "legend", "theme",
}
ENTRY_KEYS = {"badge", "kind", "name", "detail", "code"}
CONDITION_KEYS = {"tag", "name", "text", "pills_label", "pills"}
OUTCOME_KEYS = {"state", "name", "detail", "badges"}
THEME_KEYS = {"preset", "font", "font_mono", "logo_text", "colors"}


class Checker:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, where, msg):
        self.errors.append(f"{where}: {msg}")

    def warn(self, where, msg):
        self.warnings.append(f"{where}: {msg}")

    def keys(self, obj, allowed, where):
        for k in obj:
            if k not in allowed:
                self.warn(where, f"unknown key '{k}' is ignored (expected one of {sorted(allowed)})")

    def text(self, obj, key, where, required=False, words=None, chars=None, highlight=False):
        """Validate a one-line string field; return it (or None)."""
        value = obj.get(key)
        path = f"{where}.{key}" if where else key
        if value is None or value == "":
            if required:
                self.error(path, "is required")
            return None
        if not isinstance(value, str):
            self.error(path, "must be a string")
            return None
        if "\n" in value or "\r" in value:
            self.error(path, "must be one line")
        if REVIEW_RE.search(value):
            self.error(path, "REVIEW marker left in the spec; markers belong in the preview only")
        marks = value.count("**")
        if marks and not highlight:
            self.warn(path, "'**' highlighting is only drawn in subtitle, conditions[].text and footer")
        if marks % 2:
            self.error(path, "unbalanced '**' highlight markers")
        plain = value.replace("**", "")
        if words and len(plain.split()) > words:
            self.warn(path, f"has {len(plain.split())} words; keep it to {words} or fewer so it fits")
        if chars and len(plain) > chars:
            self.warn(path, f"has {len(plain)} characters; keep it to {chars} or fewer so it fits")
        return value


def hex_rgba(value):
    h = value[1:]
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
    return r, g, b, a


def over(top, bottom):
    """Composite colour `top` (r, g, b, a) over the opaque colour `bottom`."""
    r, g, b, a = top
    return tuple(a * c + (1 - a) * d for c, d in zip((r, g, b), bottom[:3])) + (1.0,)


def luminance(rgb):
    def ch(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (ch(c) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def resolve_theme(spec_theme, ck):
    """Merge the user's theme overrides onto a preset. Returns (theme, preset name, overrides)."""
    if spec_theme is None:
        spec_theme = {}
    if not isinstance(spec_theme, dict):
        ck.error("theme", "must be an object")
        spec_theme = {}
    ck.keys(spec_theme, THEME_KEYS, "theme")
    preset = spec_theme.get("preset", "light")
    if preset not in PRESETS:
        ck.error("theme.preset", f"'{preset}' is not a preset; use one of {sorted(PRESETS)}")
        preset = "light"
    theme = copy.deepcopy(PRESETS[preset])
    overrides = []
    for key in ("font", "font_mono"):
        value = spec_theme.get(key)
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip() or len(value) > 200 or not FONT_RE.match(value):
            ck.error(f"theme.{key}", "must be a font stack of installed fonts, e.g. \"Inter, 'Segoe UI', sans-serif\"")
            continue
        theme[key] = value.strip()
        overrides.append(key)
    logo = spec_theme.get("logo_text")
    if logo is not None:
        if not isinstance(logo, str) or "\n" in logo or len(logo) > 40:
            ck.error("theme.logo_text", "must be one line of at most 40 characters")
        else:
            theme["logo_text"] = logo.strip()
            overrides.append("logo_text")
    colors = spec_theme.get("colors", {})
    if not isinstance(colors, dict):
        ck.error("theme.colors", "must be an object")
        colors = {}
    for key, value in colors.items():
        if key not in COLOR_KEYS:
            ck.warn("theme.colors", f"unknown colour '{key}' is ignored (expected one of {list(COLOR_KEYS)})")
            continue
        if key == "background_end" and value in ("", None):
            theme["colors"][key] = ""
            overrides.append(f"colors.{key}")
            continue
        if not isinstance(value, str) or not HEX_RE.match(value):
            ck.error(f"theme.colors.{key}", f"'{value}' is not a hex colour (#RGB, #RRGGBB or #RRGGBBAA)")
            continue
        theme["colors"][key] = value.upper()
        overrides.append(f"colors.{key}")
    if not ck.errors:
        check_contrast(theme["colors"], ck)
    return theme, preset, overrides


def check_contrast(c, ck):
    bgs = [hex_rgba(c["background"])]
    if c.get("background_end"):
        bgs.append(hex_rgba(c["background_end"]))
    bgs = [over(b, (1.0, 1.0, 1.0)) if b[3] < 1 else b for b in bgs]
    surfaces = [over(hex_rgba(c["surface"]), b) for b in bgs]
    checks = [
        ("text", "background", bgs, 4.5),
        ("text", "surface", surfaces, 4.5),
        ("muted", "surface", surfaces, 4.5),
        ("accent", "surface", surfaces, 3.0),
    ]
    for fg_key, bg_key, backs, minimum in checks:
        worst = None
        for back in backs:
            fg = over(hex_rgba(c[fg_key]), back)
            ratio = contrast(fg, back)
            worst = ratio if worst is None else min(worst, ratio)
        if worst < minimum:
            ck.warn(
                f"theme.colors.{fg_key}",
                f"contrast with {bg_key} is {worst:.1f}:1; aim for at least {minimum}:1 so the text stays readable",
            )


def validate(spec):
    """Validate a spec. Returns (normalized spec, theme, preset, overrides, checker)."""
    ck = Checker()
    if not isinstance(spec, dict):
        ck.error("spec", "must be a JSON object")
        return None, None, None, [], ck
    ck.keys(spec, TOP_KEYS, "spec")
    out = {}
    out["title"] = ck.text(spec, "title", "", required=True, chars=60)
    out["kicker"] = ck.text(spec, "kicker", "", chars=60) or ""
    out["subtitle"] = ck.text(spec, "subtitle", "", chars=110, highlight=True) or ""
    out["note"] = ck.text(spec, "note", "", chars=40) or ""
    out["order_hint"] = ck.text(spec, "order_hint", "", chars=32) or ""
    out["footer"] = ck.text(spec, "footer", "", chars=120, highlight=True) or ""

    lanes = spec.get("lanes", {})
    if not isinstance(lanes, dict):
        ck.error("lanes", "must be an object")
        lanes = {}
    ck.keys(lanes, set(DEFAULT_LANES), "lanes")
    out["lanes"] = {k: ck.text(lanes, k, "lanes", chars=24) or v for k, v in DEFAULT_LANES.items()}

    entry = spec.get("entry", [])
    if not isinstance(entry, list):
        ck.error("entry", "must be a list")
        entry = []
    if len(entry) > MAX_CARDS:
        ck.error("entry", f"has {len(entry)} cards; at most {MAX_CARDS} fit a lane. Split the rule into two slides")
    out["entry"] = []
    badges = []
    for i, e in enumerate(entry):
        where = f"entry[{i}]"
        if not isinstance(e, dict):
            ck.error(where, "must be an object")
            continue
        ck.keys(e, ENTRY_KEYS, where)
        badge = ck.text(e, "badge", where, required=True, chars=8)
        if badge and not BADGE_RE.match(badge):
            ck.error(f"{where}.badge", "use capitals, digits and hyphens only, e.g. FORM or API")
        if badge in badges:
            ck.error(f"{where}.badge", f"'{badge}' is used twice; each entry point has its own badge")
        badges.append(badge)
        kind = e.get("kind", "actor")
        if kind not in KINDS:
            ck.error(f"{where}.kind", f"'{kind}' is not one of {list(KINDS)}")
        out["entry"].append({
            "badge": badge or "",
            "kind": kind if kind in KINDS else "actor",
            "name": ck.text(e, "name", where, required=True, words=5, chars=36) or "",
            "detail": ck.text(e, "detail", where, words=8, chars=60) or "",
            "code": ck.text(e, "code", where, chars=40) or "",
        })

    conditions = spec.get("conditions")
    if not isinstance(conditions, list) or not conditions:
        ck.error("conditions", "is required: a list of 1 to 4 conditions")
        conditions = []
    if len(conditions) > MAX_CARDS:
        ck.error("conditions", f"has {len(conditions)} cards; at most {MAX_CARDS} fit a lane. Split the rule into two slides")
    out["conditions"] = []
    used_states = set()
    for i, c in enumerate(conditions):
        where = f"conditions[{i}]"
        if not isinstance(c, dict):
            ck.error(where, "must be an object")
            continue
        ck.keys(c, CONDITION_KEYS, where)
        text = ck.text(c, "text", where, required=True, words=16, chars=110, highlight=True)
        if text is not None and text.count("**") != 2:
            ck.warn(f"{where}.text", "highlight exactly one decisive phrase with **...**")
        pills = c.get("pills", [])
        if not isinstance(pills, list):
            ck.error(f"{where}.pills", "must be a list")
            pills = []
        if len(pills) > MAX_PILLS:
            ck.warn(f"{where}.pills", f"has {len(pills)} pills; keep it to {MAX_PILLS} or fewer")
        norm_pills = []
        for j, p in enumerate(pills):
            pw = f"{where}.pills[{j}]"
            if not isinstance(p, dict):
                ck.error(pw, "must be an object with 'text' and 'state'")
                continue
            ck.keys(p, {"text", "state"}, pw)
            state = p.get("state", "info")
            if state not in PILL_STATES:
                ck.error(f"{pw}.state", f"'{state}' is not one of {list(PILL_STATES)}")
            elif state != "info":
                used_states.add(state)
            norm_pills.append({"text": ck.text(p, "text", pw, required=True, words=6, chars=36) or "", "state": state})
        out["conditions"].append({
            "tag": ck.text(c, "tag", where, chars=10) or "",
            "name": ck.text(c, "name", where, required=True, words=5, chars=36) or "",
            "text": text or "",
            "pills_label": ck.text(c, "pills_label", where, words=3, chars=18) or "",
            "pills": norm_pills,
        })

    outcomes = spec.get("outcomes")
    if not isinstance(outcomes, list) or not outcomes:
        ck.error("outcomes", "is required: a list of outcome cards (and optional separators)")
        outcomes = []
    out["outcomes"] = []
    cards = seps = 0
    produced = set()
    for i, o in enumerate(outcomes):
        where = f"outcomes[{i}]"
        if not isinstance(o, dict):
            ck.error(where, "must be an object")
            continue
        if "separator" in o:
            ck.keys(o, {"separator"}, where)
            seps += 1
            out["outcomes"].append({"separator": ck.text(o, "separator", where, required=True, words=4, chars=28) or ""})
            continue
        cards += 1
        ck.keys(o, OUTCOME_KEYS, where)
        state = o.get("state")
        if state not in STATES:
            ck.error(f"{where}.state", f"'{state}' is not one of {list(STATES)}")
        else:
            used_states.add(state)
        obadges = o.get("badges", [])
        if not isinstance(obadges, list) or not all(isinstance(b, str) for b in obadges):
            ck.error(f"{where}.badges", "must be a list of entry-point badges")
            obadges = []
        for b in obadges:
            if b not in badges:
                ck.error(f"{where}.badges", f"'{b}' is not the badge of an entry point {[x for x in badges if x]}")
            produced.add(b)
        out["outcomes"].append({
            "state": state if state in STATES else "skip",
            "name": ck.text(o, "name", where, required=True, words=5, chars=36) or "",
            "detail": ck.text(o, "detail", where, words=8, chars=60) or "",
            "badges": obadges,
        })
    if outcomes and cards == 0:
        ck.error("outcomes", "needs at least one outcome card")
    if cards > MAX_CARDS:
        ck.error("outcomes", f"has {cards} cards; at most {MAX_CARDS} fit a lane. Split the rule into two slides")
    if seps > MAX_SEPARATORS:
        ck.warn("outcomes", f"has {seps} separators; at most {MAX_SEPARATORS} keep the lane readable")
    for b in badges:
        if b and b not in produced:
            ck.warn("entry", f"badge '{b}' appears on no outcome; repeat it on the outcomes that entry point produces")

    legend = spec.get("legend", {})
    if not isinstance(legend, dict):
        ck.error("legend", "must be an object")
        legend = {}
    ck.keys(legend, set(STATES), "legend")
    for state in legend:
        if state in STATES and state not in used_states:
            ck.warn(f"legend.{state}", "is set but no outcome or pill uses this state")
    out["legend"] = [
        {"state": s, "label": ck.text(legend, s, "legend", words=3, chars=24) or DEFAULT_LEGEND[s]}
        for s in STATES if s in used_states
    ]

    theme, preset, overrides = resolve_theme(spec.get("theme"), ck)
    return out, theme, preset, overrides, ck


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


PLACEHOLDERS = ("{{SPEC_JSON}}", "{{THEME_JSON}}", "{{FILE_STEM_JSON}}", "{{TITLE_TEXT}}")


def render_html(spec, theme, stem, template):
    values = {
        "{{SPEC_JSON}}": js_literal(spec),
        "{{THEME_JSON}}": js_literal(theme),
        "{{FILE_STEM_JSON}}": js_literal(stem),
        "{{TITLE_TEXT}}": html.escape(spec["title"].replace("**", "")),
    }
    missing = [k for k in PLACEHOLDERS if k not in template]
    if missing:
        raise ValueError(f"template is missing placeholders: {missing}")
    return re.sub(r"\{\{(SPEC_JSON|THEME_JSON|FILE_STEM_JSON|TITLE_TEXT)\}\}", lambda m: values[m.group(0)], template)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render a business-rule slide spec (.json) into a self-contained HTML slide")
    ap.add_argument("spec", type=Path)
    ap.add_argument("--out-dir", type=Path)
    ap.add_argument("--check", action="store_true", help="validate only; write nothing")
    args = ap.parse_args(argv)

    try:
        raw = args.spec.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"error: cannot read {args.spec}: {e}", file=sys.stderr)
        return 2
    try:
        spec = json.loads(raw)
    except json.JSONDecodeError as e:
        msg = f"line {e.lineno}: invalid JSON: {e.msg}"
        print(f"error: {msg}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": [msg]}, indent=2))
        return 1

    norm, theme, preset, overrides, ck = validate(spec)
    if ck.errors:
        for e in ck.errors:
            print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": ck.errors}, indent=2, ensure_ascii=False))
        return 1

    cards = [o for o in norm["outcomes"] if "separator" not in o]
    result = {
        "ok": True,
        "title": norm["title"],
        "lanes": 3 if norm["entry"] else 2,
        "entry_points": len(norm["entry"]),
        "conditions": len(norm["conditions"]),
        "outcomes": len(cards),
        "states": [s["state"] for s in norm["legend"]],
        "theme": preset,
        "theme_overrides": overrides,
        "warnings": ck.warnings,
        "written": [],
    }

    if not args.check:
        template_path = Path(__file__).resolve().parent.parent / "assets" / "template.html"
        try:
            page = render_html(norm, theme, args.spec.stem, template_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"error: template problem ({template_path}): {e}", file=sys.stderr)
            return 2
        out_dir = args.out_dir or args.spec.parent
        target = out_dir / f"{args.spec.stem}.html"
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            target.write_text(page, encoding="utf-8")
        except OSError as e:
            print(f"error: cannot write {target}: {e}", file=sys.stderr)
            return 2
        result["written"] = [str(target)]

    for w in ck.warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
