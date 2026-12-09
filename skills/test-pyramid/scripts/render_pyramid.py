#!/usr/bin/env python3
"""Compute the test-pyramid shape of every feature from a classified inventory, and render the report.

The agent classifies the tests (layer and feature); this script does the arithmetic and the drawing,
so counts, ratios and shapes come out the same on every run. Python 3.9+ standard library only.

usage: render_pyramid.py <inventory.json | -> [--out FILE] [--check]

  -           read the inventory from stdin
  --check     validate and print the summary, write nothing
  --out       where to write the HTML (default: next to the inventory, same name, .html)

Exit codes: 0 = ok (warnings may be present), 1 = validation errors, 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors go to stderr.
"""

import argparse
import datetime
import difflib
import html
import json
import re
import sys
from pathlib import Path

LAYERS = ("unit", "api", "e2e")
LAYER_INFO = [
    {"id": "unit", "name": "Unit", "short": "Unit", "tag": "[UNIT]"},
    {"id": "api", "name": "API / integration", "short": "API", "tag": "[API]"},
    {"id": "e2e", "name": "E2E", "short": "E2E", "tag": "[E2E]"},
]
TEST_LAYERS = LAYERS + ("unknown",)
CONFIDENCE = ("high", "medium", "low")
KINDS = ("feature", "shared")
SCOPES = ("repo", "feature", "diff")
EFFORTS = ("S", "M", "L")

DEFAULT_IDEAL = {"unit": 70, "api": 20, "e2e": 10}
DEFAULT_TOP_HEAVY = 40      # percent of E2E above which a feature is Top-heavy
SKIP_FLAG_SHARE = 20        # a feature is flagged when this % of its written tests is skipped
SKIP_COLUMN_SHARE = 5       # the Skipped column appears when skips reach this % of active tests
UNATTRIBUTED_WARN_SHARE = 10
LOW_CONFIDENCE_SHARE = 25   # % of a feature's tests below "high" that lowers its confidence

# Shapes in severity order (used for sorting). The rules that pick one are in classify().
SHAPES = {
    "untested": ("Untested", "red"),
    "hollow": ("Hollow", "red"),
    "inverted": ("Inverted", "red"),
    "top-heavy": ("Top-heavy", "amber"),
    "diamond": ("Diamond", "amber"),
    "redundant": ("Redundant", "amber"),
    "unclassified": ("Unclassified", "grey"),
    "healthy": ("Healthy", "green"),
}
SEVERITY = list(SHAPES)
VERDICT_LABELS = {
    "red": "Needs rebalancing",
    "amber": "Needs attention",
    "green": "Healthy shape",
    "grey": "Not enough data",
}
PHRASE = {  # how a shape reads inside the headline sentence
    "untested": "untested",
    "hollow": "hollow (E2E only)",
    "inverted": "inverted",
    "top-heavy": "top-heavy",
    "diamond": "diamond-shaped",
    "redundant": "redundant",
    "unclassified": "unclassified",
    "healthy": "healthy",
}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def plural(n, word, many=None):
    return f"{n} {word if n == 1 else (many or word + 's')}"


def classify(counts, unknown=0, redundancy=0, top_heavy=DEFAULT_TOP_HEAVY):
    """Return the shape id. Ordered rules: the first that matches wins."""
    u, a, e = counts["unit"], counts["api"], counts["e2e"]
    n = u + a + e
    if n == 0:
        return "unclassified" if unknown else "untested"
    if u == 0 and a == 0:
        return "hollow"
    if e > u:
        return "inverted"
    if e * 100 > top_heavy * n:
        return "top-heavy"
    if a > u:
        return "diamond"
    if redundancy:
        return "redundant"
    return "healthy"


def percents(counts):
    """Whole-number shares per layer that add up to 100 (largest remainder)."""
    n = sum(counts[k] for k in LAYERS)
    if n == 0:
        return {k: 0 for k in LAYERS}
    raw = {k: counts[k] * 100 / n for k in LAYERS}
    out = {k: int(raw[k]) for k in LAYERS}
    rest = 100 - sum(out.values())
    order = sorted(LAYERS, key=lambda k: (-(raw[k] - out[k]), LAYERS.index(k)))
    for k in order[:rest]:
        out[k] += 1
    return out


def gloss(shape, counts, pct, kind, skipped, unknown, redundancy, top_heavy, unit_word):
    """One plain-language sentence saying what the shape means for this feature."""
    u, a, e = counts["unit"], counts["api"], counts["e2e"]
    if shape == "untested":
        text = "No active tests at any layer: nothing here would catch a regression."
        if skipped:
            text += f" All {plural(skipped, 'written ' + unit_word)} are skipped."
        return text
    if shape == "unclassified":
        return (f"{plural(unknown, unit_word)} could not be placed in a layer, so the shape is "
                "unknown. See the appendix.")
    if shape == "hollow":
        return (f"Only E2E tests ({e}): every check runs through the slowest, most brittle layer, "
                "with nothing fast underneath.")
    if shape == "inverted":
        return (f"More E2E tests ({e}) than unit tests ({u}): the pyramid is upside down, so "
                "feedback is slow, failures are vague and the suite is costly to keep green.")
    if shape == "top-heavy":
        return (f"{pct['e2e']}% of the tests are E2E (more than {top_heavy}%): too much is checked "
                "through the UI for the size of the fast base.")
    if shape == "diamond":
        return (f"More API/integration tests ({a}) than unit tests ({u}): most checks need wiring "
                "or a running service. Fine for a thin pass-through service, costly where the "
                "feature has real logic.")
    if shape == "redundant":
        seem = "seems" if redundancy == 1 else "seem"
        return (f"Balanced layers, but {plural(redundancy, 'scenario')} {seem} to be checked at "
                "more than one layer: one change breaks several tests for one behaviour.")
    if kind == "shared":
        return f"Shared code checked mostly by fast unit tests ({u}), as it should be."
    return (f"Wide base of fast unit tests ({u}), {a} API/integration and {e} E2E on top: fast, "
            "cheap and precise feedback.")


# ---------- validation ----------

class Problems:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, where, msg):
        self.errors.append(f"{where}: {msg}")

    def warn(self, where, msg):
        self.warnings.append(f"{where}: {msg}" if where else msg)


def _str(p, where, value, required=False):
    if value is None:
        if required:
            p.error(where, "is required")
        return None
    if not isinstance(value, str) or (required and not value.strip()):
        p.error(where, "must be a non-empty string" if required else "must be a string")
        return None
    return value.strip()


def _int(p, where, value, default):
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        p.error(where, "must be a whole number, 0 or more")
        return default
    return value


def _strings(p, where, value):
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        p.error(where, "must be a list of strings")
        return []
    return [v for v in value if v.strip()]


def _choice(p, where, value, choices, default):
    if value is None:
        return default
    if value not in choices:
        p.error(where, f"{value!r} is not one of {', '.join(choices)}")
        return default
    return value


def _feature_ref(p, where, value, names, allow_none=False):
    if value is None and allow_none:
        return None
    name = _str(p, where, value, required=True)
    if name is None:
        return None
    if name not in names:
        hint = difflib.get_close_matches(name, list(names), n=1)
        p.error(where, f"feature {name!r} is not in features[]" + (f" (did you mean {hint[0]!r}?)" if hint else ""))
        return None
    return name


def _counts(p, where, value):
    if not isinstance(value, dict):
        p.error(where, "must be an object with unit, api and e2e counts")
        return None
    return {k: _int(p, f"{where}.{k}", value.get(k), 0) for k in LAYERS}


def validate(inv):
    """Check the inventory and return (normalised inventory, Problems)."""
    p = Problems()
    if not isinstance(inv, dict):
        p.error("inventory", "must be a JSON object")
        return None, p

    out = {
        "project": _str(p, "project", inv.get("project")) or "this repo",
        "counting_unit": _choice(p, "counting_unit", inv.get("counting_unit"), ("case", "file"), "case"),
        "summary": _strings(p, "summary", inv.get("summary")),
        "attribution_notes": _strings(p, "attribution_notes", inv.get("attribution_notes")),
    }

    date = inv.get("date")
    if date is None:
        out["date"] = datetime.date.today()
    elif isinstance(date, str) and DATE_RE.match(date):
        try:
            out["date"] = datetime.date.fromisoformat(date)
        except ValueError:
            p.error("date", f"{date!r} is not a real date")
            out["date"] = datetime.date.today()
    else:
        p.error("date", "must be YYYY-MM-DD")
        out["date"] = datetime.date.today()

    scope = inv.get("scope", "repo")
    if isinstance(scope, str):
        scope = {"type": scope}
    if not isinstance(scope, dict):
        p.error("scope", "must be 'repo', 'feature', 'diff' or an object with a 'type'")
        scope = {"type": "repo"}
    stype = _choice(p, "scope.type", scope.get("type"), SCOPES, "repo")
    default_label = {"repo": "Whole repo", "feature": "One feature", "diff": "Features changed on this branch"}
    out["scope"] = {
        "type": stype,
        "label": _str(p, "scope.label", scope.get("label")) or default_label[stype],
        "base": _str(p, "scope.base", scope.get("base")),
    }

    ideal = inv.get("ideal", DEFAULT_IDEAL)
    if not isinstance(ideal, dict) or any(
        isinstance(ideal.get(k), bool) or not isinstance(ideal.get(k), (int, float)) or ideal.get(k) < 0
        for k in LAYERS
    ):
        p.error("ideal", "must give unit, api and e2e as numbers, 0 or more")
        ideal = DEFAULT_IDEAL
    total = sum(ideal[k] for k in LAYERS)
    if total <= 0:
        p.error("ideal", "the three shares cannot all be 0")
        ideal, total = DEFAULT_IDEAL, 100
    if abs(total - 100) > 0.01:
        p.warn("ideal", f"shares add up to {total:g}, not 100; scaled to 100")
    out["ideal"] = percents({k: ideal[k] / total for k in LAYERS})

    th = inv.get("top_heavy_share", DEFAULT_TOP_HEAVY)
    if isinstance(th, bool) or not isinstance(th, (int, float)) or not 0 < th < 100:
        p.error("top_heavy_share", "must be a percentage between 1 and 99")
        th = DEFAULT_TOP_HEAVY
    out["top_heavy_share"] = th

    rule = inv.get("layer_rule")
    if rule is None:
        p.warn("layer_rule", "missing: the report cannot say how the layers were decided")
        rule = {}
    if not isinstance(rule, dict):
        p.error("layer_rule", "must be an object")
        rule = {}
    out["layer_rule"] = {
        **{k: _str(p, f"layer_rule.{k}", rule.get(k)) for k in LAYERS},
        "confidence": _choice(p, "layer_rule.confidence", rule.get("confidence"), CONFIDENCE, None),
        "notes": _strings(p, "layer_rule.notes", rule.get("notes")),
    }

    # features
    features = []
    names = set()
    raw_features = inv.get("features")
    if not isinstance(raw_features, list):
        p.error("features", "must be a list (it may be empty)")
        raw_features = []
    for i, f in enumerate(raw_features):
        where = f"features[{i}]"
        if not isinstance(f, dict):
            p.error(where, "must be an object")
            continue
        name = _str(p, f"{where}.name", f.get("name"), required=True)
        if name is None:
            continue
        if name.lower() in {n.lower() for n in names}:
            p.error(f"{where}.name", f"duplicate feature {name!r}")
            continue
        if name.lower() == "unattributed":
            p.error(f"{where}.name", "'Unattributed' is reserved: leave the test's feature empty instead")
            continue
        names.add(name)
        crit = f.get("critical", False)
        if not isinstance(crit, bool):
            p.error(f"{where}.critical", "must be true or false")
            crit = False
        baseline = f.get("baseline")
        features.append({
            "name": name,
            "kind": _choice(p, f"{where}.kind", f.get("kind"), KINDS, "feature"),
            "critical": crit,
            "paths": _strings(p, f"{where}.paths", f.get("paths")),
            "note": _str(p, f"{where}.note", f.get("note")),
            "baseline": None if baseline is None else _counts(p, f"{where}.baseline", baseline),
        })
    out["features"] = features

    # tests
    tests = []
    seen = set()
    raw_tests = inv.get("tests")
    if not isinstance(raw_tests, list):
        p.error("tests", "must be a list")
        raw_tests = []
    file_mode = out["counting_unit"] == "file"
    for i, t in enumerate(raw_tests):
        where = f"tests[{i}]"
        if not isinstance(t, dict):
            p.error(where, "must be an object")
            continue
        file = _str(p, f"{where}.file", t.get("file"), required=True)
        feature = t.get("feature")
        if isinstance(feature, str) and not feature.strip():
            feature = None
        feature = _feature_ref(p, f"{where}.feature", feature, names, allow_none=True)
        layer = _choice(p, f"{where}.layer", t.get("layer"), TEST_LAYERS, None)
        if t.get("layer") is None:
            p.error(f"{where}.layer", "is required (unit, api, e2e or unknown)")
        if t.get("cases") is None and not file_mode:
            p.error(f"{where}.cases", "is required when counting_unit is 'case'")
        cases = _int(p, f"{where}.cases", t.get("cases"), 1 if file_mode else 0)
        skipped = _int(p, f"{where}.skipped", t.get("skipped"), 0)
        only = t.get("only", False)
        if not isinstance(only, bool):
            p.error(f"{where}.only", "must be true or false")
            only = False
        if file is None or layer is None:
            continue
        if cases == 0 and skipped == 0:
            p.warn(where, f"{file} has no active and no skipped tests; is it a test file?")
        key = (file, feature, layer)
        if key in seen:
            p.warn(where, f"{file} is listed twice for the same feature and layer; both are counted")
        seen.add(key)
        if file_mode:  # one file = one unit: active if anything runs, skipped if everything is off
            active_units = 1 if cases > 0 else 0
            skipped_units = 1 if cases == 0 and skipped > 0 else 0
        else:
            active_units, skipped_units = cases, skipped
        tests.append({
            "file": file,
            "feature": feature,
            "layer": layer,
            "cases": cases,
            "skipped": skipped,
            "active_units": active_units,
            "skipped_units": skipped_units,
            "only": only,
            "confidence": _choice(p, f"{where}.confidence", t.get("confidence"), CONFIDENCE, "high"),
            "note": _str(p, f"{where}.note", t.get("note")),
        })
    out["tests"] = tests

    # findings
    raw = inv.get("findings") or {}
    if not isinstance(raw, dict):
        p.error("findings", "must be an object")
        raw = {}
    findings = {"permutations": [], "rule_only_in_e2e": [], "redundancy": [], "mirrored": []}
    for key in findings:
        items = raw.get(key) or []
        if not isinstance(items, list):
            p.error(f"findings.{key}", "must be a list")
            continue
        for i, item in enumerate(items):
            where = f"findings.{key}[{i}]"
            if not isinstance(item, dict):
                p.error(where, "must be an object")
                continue
            if key == "mirrored":
                findings[key].append({
                    "description": _str(p, f"{where}.description", item.get("description"), required=True),
                    "scenarios": _int(p, f"{where}.scenarios", item.get("scenarios"), 0),
                    "counted": _str(p, f"{where}.counted", item.get("counted")),
                    "note": _str(p, f"{where}.note", item.get("note")),
                })
                continue
            feature = _feature_ref(p, f"{where}.feature", item.get("feature"), names)
            if key == "permutations":
                has_unit = item.get("logic_has_unit_test", False)
                if not isinstance(has_unit, bool):
                    p.error(f"{where}.logic_has_unit_test", "must be true or false")
                    has_unit = False
                findings[key].append({
                    "feature": feature,
                    "spec": _str(p, f"{where}.spec", item.get("spec"), required=True),
                    "cases": _int(p, f"{where}.cases", item.get("cases"), 0),
                    "logic": _str(p, f"{where}.logic", item.get("logic")),
                    "logic_has_unit_test": has_unit,
                    "note": _str(p, f"{where}.note", item.get("note")),
                })
            elif key == "rule_only_in_e2e":
                findings[key].append({
                    "feature": feature,
                    "rule": _str(p, f"{where}.rule", item.get("rule"), required=True),
                    "source": _str(p, f"{where}.source", item.get("source")),
                    "e2e": _strings(p, f"{where}.e2e", item.get("e2e")),
                    "note": _str(p, f"{where}.note", item.get("note")),
                })
            else:  # redundancy
                layers = item.get("layers")
                if not isinstance(layers, dict):
                    p.error(f"{where}.layers", "must map layers to lists of tests")
                    layers = {}
                refs = {k: _strings(p, f"{where}.layers.{k}", layers.get(k)) for k in LAYERS}
                extra = [k for k in layers if k not in LAYERS]
                if extra:
                    p.error(f"{where}.layers", f"unknown layer(s) {extra}; use {', '.join(LAYERS)}")
                if sum(1 for k in LAYERS if refs[k]) < 2:
                    p.error(f"{where}.layers", "a cross-layer redundancy needs tests at two or more layers")
                findings[key].append({
                    "feature": feature,
                    "scenario": _str(p, f"{where}.scenario", item.get("scenario"), required=True),
                    "layers": refs,
                    "keep": _choice(p, f"{where}.keep", item.get("keep"), LAYERS, None),
                    "note": _str(p, f"{where}.note", item.get("note")),
                })
    out["findings"] = findings

    rebalancing = []
    raw_rb = inv.get("rebalancing") or []
    if not isinstance(raw_rb, list):
        p.error("rebalancing", "must be a list")
        raw_rb = []
    for i, r in enumerate(raw_rb):
        where = f"rebalancing[{i}]"
        if not isinstance(r, dict):
            p.error(where, "must be an object")
            continue
        prio = r.get("priority", i + 1)
        if isinstance(prio, bool) or not isinstance(prio, int) or prio < 1:
            p.error(f"{where}.priority", "must be a whole number, 1 or more")
            prio = i + 1
        rebalancing.append({
            "priority": prio,
            "feature": _feature_ref(p, f"{where}.feature", r.get("feature"), names, allow_none=True),
            "move": _str(p, f"{where}.move", r.get("move"), required=True),
            "why": _str(p, f"{where}.why", r.get("why")),
            "effort": _choice(p, f"{where}.effort", r.get("effort"), EFFORTS, None),
            "files": _strings(p, f"{where}.files", r.get("files")),
            "order": i,
        })
    rebalancing.sort(key=lambda r: (r["priority"], r["order"]))
    for r in rebalancing:
        del r["order"]
    out["rebalancing"] = rebalancing
    return out, p


# ---------- computation ----------

def _empty_bucket():
    return {
        "counts": {k: 0 for k in LAYERS},
        "skipped_by_layer": {k: 0 for k in TEST_LAYERS},
        "unknown": 0,
        "confidence_units": {c: 0 for c in CONFIDENCE},
        "focused": 0,
        "tests": [],
    }


def _add(bucket, t):
    if t["layer"] == "unknown":
        bucket["unknown"] += t["active_units"]
    else:
        bucket["counts"][t["layer"]] += t["active_units"]
    bucket["skipped_by_layer"][t["layer"]] += t["skipped_units"]
    bucket["confidence_units"][t["confidence"]] += t["active_units"]
    bucket["focused"] += 1 if t["only"] else 0
    bucket["tests"].append({k: t[k] for k in ("file", "layer", "cases", "skipped", "only", "confidence", "note")})


def _confidence(units):
    total = sum(units.values())
    if total == 0:
        return "high"
    if units["low"] * 100 > LOW_CONFIDENCE_SHARE * total:
        return "low"
    if (units["low"] + units["medium"]) * 100 > LOW_CONFIDENCE_SHARE * total:
        return "medium"
    return "high"


def _names(items, limit=3):
    if len(items) > limit:
        items = items[:limit] + [f"{len(items) - limit} others"]
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def _describe(features):
    """'Catalog search and Reservations are inverted; Fines is hollow (E2E only)'."""
    parts = []
    for shape in SEVERITY:
        group = [f["name"] for f in features if f["shape"] == shape]
        if group:
            verb = "is" if len(group) == 1 else "are"
            parts.append(f"{_names(group)} {verb} {PHRASE[shape]}")
    return "; ".join(parts)


def headline(scored):
    if not scored:
        return "grey", "No features in scope."
    n = len(scored)
    by_light = {c: [f for f in scored if f["light"] == c] for c in ("red", "amber", "green", "grey")}
    red, amber, grey = by_light["red"], by_light["amber"], by_light["grey"]
    sentences = []
    if red:
        need = "needs" if len(red) == 1 else "need"
        sentences.append(f"{len(red)} of {n} features {need} rebalancing: {_describe(red)}.")
    if amber:
        need = "needs" if len(amber) == 1 else "need"
        lead = f"{len(amber)} more {need}" if red else f"{len(amber)} of {n} features {need}"
        sentences.append(f"{lead} attention: {_describe(amber)}.")
    green = len(by_light["green"])
    if green and not red and not amber:
        if n == 1:
            sentences.append("The feature has a healthy shape.")
        elif grey:
            sentences.append(f"All {green} classified features have a healthy shape.")
        else:
            sentences.append(f"All {n} features have a healthy shape.")
    if grey:
        names = _names([f["name"] for f in grey])
        sentences.append(f"{plural(len(grey), 'feature')} could not be classified: {names}.")
    light = "red" if red else "amber" if amber else "green" if by_light["green"] else "grey"
    return light, " ".join(sentences)


def compute(inv):
    """Build the report model from a validated inventory. Returns (model, warnings)."""
    warnings = []
    th = inv["top_heavy_share"]
    unit_word = "test case" if inv["counting_unit"] == "case" else "test file"
    buckets = {f["name"]: _empty_bucket() for f in inv["features"]}
    unattributed = _empty_bucket()
    portfolio = _empty_bucket()
    for t in inv["tests"]:
        _add(buckets[t["feature"]] if t["feature"] else unattributed, t)
        _add(portfolio, t)

    redundancy = {}
    rules = {}
    for r in inv["findings"]["redundancy"]:
        redundancy[r["feature"]] = redundancy.get(r["feature"], 0) + 1
    for r in inv["findings"]["rule_only_in_e2e"]:
        rules[r["feature"]] = rules.get(r["feature"], 0) + 1

    permutations = []
    perm_by_feature = {}
    for i, pm in enumerate(inv["findings"]["permutations"]):
        e2e = buckets[pm["feature"]]["counts"]["e2e"] if pm["feature"] in buckets else 0
        share = round(pm["cases"] * 100 / e2e) if e2e else None
        if pm["feature"] in buckets and pm["cases"] > e2e:
            warnings.append(f"findings.permutations[{i}]: {pm['cases']} cases but {pm['feature']!r} has only {e2e} active E2E")
        permutations.append({**pm, "feature_e2e": e2e, "share": share})
        perm_by_feature[pm["feature"]] = perm_by_feature.get(pm["feature"], 0) + pm["cases"]

    features = []
    for f in inv["features"]:
        b = buckets[f["name"]]
        c = b["counts"]
        n = sum(c.values())
        skipped = sum(b["skipped_by_layer"].values())
        written = n + b["unknown"] + skipped
        skip_share = round(skipped * 100 / written) if written else 0
        shape = classify(c, b["unknown"], redundancy.get(f["name"], 0), th)
        label, light = SHAPES[shape]
        pct = percents(c)
        flags = []
        if skipped and skipped * 100 >= SKIP_FLAG_SHARE * written:
            flags.append({"id": "skipped", "text": f"{skipped} of {plural(written, 'written ' + unit_word)} skipped ({skip_share}%), not counted"})
        if b["focused"]:
            flags.append({"id": "focused", "text": f"focus marker (.only) in {plural(b['focused'], 'file')}: other tests may not run"})
        if perm_by_feature.get(f["name"]) and c["e2e"]:
            share = round(perm_by_feature[f["name"]] * 100 / c["e2e"])
            flags.append({"id": "permutations", "text": f"{share}% of its E2E are data permutations of one flow"})
        if rules.get(f["name"]):
            flags.append({"id": "rule-only-in-e2e", "text": f"{plural(rules[f['name']], 'rule')} checked only in E2E (candidate)"})
        if redundancy.get(f["name"]) and shape != "redundant":
            flags.append({"id": "redundancy", "text": f"{plural(redundancy[f['name']], 'scenario')} checked at several layers (candidate)"})
        if b["unknown"] and shape != "unclassified":
            flags.append({"id": "unclassified", "text": f"{plural(b['unknown'], unit_word)} not placed in a layer"})
        conf = _confidence(b["confidence_units"])
        if conf != "high":
            flags.append({"id": "confidence", "text": f"{conf} confidence in the layer split"})
        item = {
            "name": f["name"],
            "kind": f["kind"],
            "critical": f["critical"],
            "paths": f["paths"],
            "note": f["note"],
            "shape": shape,
            "shape_label": label,
            "light": light,
            "counts": c,
            "percent": pct,
            "total": n,
            "skipped": skipped,
            "skipped_by_layer": b["skipped_by_layer"],
            "skipped_share": skip_share,
            "unknown": b["unknown"],
            "focused": b["focused"],
            "confidence": conf,
            "gloss": gloss(shape, c, pct, f["kind"], skipped, b["unknown"], redundancy.get(f["name"], 0), th, unit_word),
            "flags": flags,
            "tests": sorted(b["tests"], key=lambda t: (TEST_LAYERS.index(t["layer"]), t["file"])),
            "baseline": None,
        }
        if f["baseline"] is not None:
            bshape = classify(f["baseline"], 0, redundancy.get(f["name"], 0), th)
            item["baseline"] = {
                "counts": f["baseline"],
                "shape": bshape,
                "shape_label": SHAPES[bshape][0],
                "light": SHAPES[bshape][1],
                "delta": {k: c[k] - f["baseline"][k] for k in LAYERS},
            }
        features.append(item)

    features.sort(key=lambda f: (f["kind"] == "shared", SEVERITY.index(f["shape"]), not f["critical"], -f["counts"]["e2e"], f["name"].lower()))
    scored = [f for f in features if f["kind"] == "feature"]
    light, head = headline(scored)
    changes = []
    for f in scored:
        bl = f["baseline"]
        if bl and bl["shape"] != f["shape"]:
            changes.append(f"{f['name']} went from {bl['shape_label'].lower()} to {f['shape_label'].lower()} on this branch.")

    pc = portfolio["counts"]
    p_skipped = sum(portfolio["skipped_by_layer"].values())
    p_total = sum(pc.values())
    p_shape = classify(pc, portfolio["unknown"], 0, th)
    un_total = sum(unattributed["counts"].values()) + unattributed["unknown"]
    if p_total and un_total * 100 > UNATTRIBUTED_WARN_SHARE * (p_total + portfolio["unknown"]):
        warnings.append(f"{un_total} of {p_total + portfolio['unknown']} {unit_word}s are unattributed; the per-feature slice is not clean")
    show_skipped = bool(p_skipped) and (
        p_skipped * 100 >= SKIP_COLUMN_SHARE * max(p_total, 1) or any(fl["id"] == "skipped" for f in features for fl in f["flags"])
    )

    model = {
        "generator": "test-pyramid",
        "title": f"Test pyramid by feature — {inv['project']}",
        "project": inv["project"],
        "date": inv["date"].isoformat(),
        "date_text": f"{inv['date']:%B} {inv['date'].day}, {inv['date'].year}",
        "scope": inv["scope"],
        "counting_unit": inv["counting_unit"],
        "unit_word": unit_word,
        "ideal": inv["ideal"],
        "top_heavy_share": th,
        "layers": LAYER_INFO,
        "shapes": {k: {"label": v[0], "light": v[1]} for k, v in SHAPES.items()},
        "verdict": {"light": light, "label": VERDICT_LABELS[light], "headline": head, "changes": changes, "summary": inv["summary"]},
        "portfolio": {
            "counts": pc,
            "percent": percents(pc),
            "total": p_total,
            "skipped": p_skipped,
            "skipped_by_layer": portfolio["skipped_by_layer"],
            "unknown": portfolio["unknown"],
            "focused": portfolio["focused"],
            "shape": p_shape,
            "shape_label": SHAPES[p_shape][0],
            "light": SHAPES[p_shape][1],
        },
        "features": features,
        "unattributed": {
            "total": un_total,
            "counts": unattributed["counts"],
            "unknown": unattributed["unknown"],
            "skipped": sum(unattributed["skipped_by_layer"].values()),
            "tests": sorted(unattributed["tests"], key=lambda t: t["file"]),
        },
        "show_skipped_column": show_skipped,
        "show_baseline": any(f["baseline"] for f in features),
        "findings": {**inv["findings"], "permutations": permutations},
        "rebalancing": inv["rebalancing"],
        "layer_rule": inv["layer_rule"],
        "attribution_notes": inv["attribution_notes"],
    }
    return model, warnings


def summary_of(model):
    """The compact JSON printed on stdout (no per-file lists)."""
    return {
        "project": model["project"],
        "date": model["date"],
        "scope": model["scope"]["type"],
        "counting_unit": model["counting_unit"],
        "verdict": {k: model["verdict"][k] for k in ("light", "label", "headline", "changes")},
        "portfolio": {k: model["portfolio"][k] for k in ("counts", "percent", "total", "skipped", "unknown", "shape")},
        "features": [
            {
                "name": f["name"],
                "kind": f["kind"],
                "shape": f["shape"],
                "light": f["light"],
                "counts": f["counts"],
                "percent": f["percent"],
                "skipped": f["skipped"],
                "unknown": f["unknown"],
                "confidence": f["confidence"],
                "gloss": f["gloss"],
                "flags": [fl["text"] for fl in f["flags"]],
                **({"baseline_shape": f["baseline"]["shape"]} if f["baseline"] else {}),
            }
            for f in model["features"]
        ],
        "unattributed": model["unattributed"]["total"],
        "focused_files": model["portfolio"]["focused"],
        "show_skipped_column": model["show_skipped_column"],
    }


# ---------- HTML ----------

def js_literal(value):
    """JSON that is safe to inline inside a <script> element."""
    return (
        json.dumps(value, indent=1, ensure_ascii=False)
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
    ap = argparse.ArgumentParser(description="Compute per-feature test-pyramid shapes and render the HTML report")
    ap.add_argument("inventory", help="inventory JSON file, or - for stdin")
    ap.add_argument("--out", type=Path, help="HTML file to write (default: next to the inventory)")
    ap.add_argument("--check", action="store_true", help="validate and summarise; write nothing")
    args = ap.parse_args(argv)

    from_stdin = args.inventory == "-"
    try:
        source = sys.stdin.read() if from_stdin else Path(args.inventory).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"error: cannot read {args.inventory}: {e}", file=sys.stderr)
        return 2
    if not args.check and from_stdin and not args.out:
        print("error: --out is required when the inventory comes from stdin", file=sys.stderr)
        return 2

    try:
        data = json.loads(source.lstrip("\ufeff"))
    except json.JSONDecodeError as e:
        errors = [f"inventory is not valid JSON: line {e.lineno}, column {e.colno}: {e.msg}"]
        print(f"error: {errors[0]}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": errors}, indent=2))
        return 1

    inv, problems = validate(data)
    if problems.errors:
        for e in problems.errors:
            print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": problems.errors, "warnings": problems.warnings}, indent=2, ensure_ascii=False))
        return 1

    model, more = compute(inv)
    warnings = problems.warnings + more
    result = {"ok": True, **summary_of(model), "warnings": warnings, "written": []}

    if not args.check:
        template_path = Path(__file__).resolve().parent.parent / "assets" / "template.html"
        try:
            page = render_html(model, template_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"error: template problem ({template_path}): {e}", file=sys.stderr)
            return 2
        out = args.out or Path(args.inventory).with_suffix(".html")
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(page, encoding="utf-8")
        except OSError as e:
            print(f"error: cannot write {out}: {e}", file=sys.stderr)
            return 2
        result["written"] = [str(out)]

    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
