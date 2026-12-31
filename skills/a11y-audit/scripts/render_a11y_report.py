#!/usr/bin/env python3
"""Turn an a11y-audit file (JSON) into a self-contained HTML accessibility report.

The audit file holds what the browser collectors and tools returned, untouched (inline, or as the path of
the file the adapter saved a result to). This script does every derived step: it merges the scan, reflow,
keyboard and Lighthouse results per target, drops rules above the chosen WCAG level, applies accepted
exceptions, de-duplicates issues seen on several targets, counts issues by impact, builds the WCAG 2.2
success-criterion table and writes the plain-language headline, so the same audit always gives the same
report. Python 3.9+ standard library only.

usage: render_a11y_report.py <audit.json | -> [--out REPORT.html] [--check]

  -           read the audit from stdin
  --check     validate and print the summary, write nothing (used for the preview)
  --out       where to write the HTML (default: next to the input, same stem, .html)

Exit codes: 0 = ok (warnings may be present), 1 = validation errors, 2 = usage / IO error.
stdout carries a JSON summary; human-readable errors and warnings go to stderr.
"""

import argparse
import html
import json
import re
import sys
from collections import OrderedDict
from pathlib import Path
from urllib.parse import urlsplit

LEVELS = {"A": 1, "AA": 2}
IMPACTS = ["critical", "serious", "moderate", "minor"]
ADAPTERS = {
    "chrome-devtools": "Chrome DevTools MCP",
    "playwright": "Playwright MCP",
    "safari": "Safari MCP",
    "manual": "Manual (browser console)",
}
OUTCOMES = ("fail", "review", "pass")
MAX_NODES = 20  # elements listed per group in the report; counts stay exact

# WCAG 2.2 success criteria at levels A and AA (4.1.1 Parsing is obsolete and removed in 2.2).
# number, name, level, what a person still has to check. Kept in sync with references/wcag-map.md
# and references/manual-checks.md (the tests compare them).
SC = [
    ("1.1.1", "Non-text Content", "A", "Check that each image's text alternative says what the image conveys, and that decorative images are silent for screen readers."),
    ("1.2.1", "Audio-only and Video-only (Prerecorded)", "A", "Check that recorded audio has a transcript and silent video has a text or audio alternative."),
    ("1.2.2", "Captions (Prerecorded)", "A", "Check that recorded videos with sound have accurate, synchronised captions."),
    ("1.2.3", "Audio Description or Media Alternative (Prerecorded)", "A", "Check that videos have audio description or a full text alternative of what is shown."),
    ("1.3.1", "Info and Relationships", "A", "Check with a screen reader that headings, lists, tables, groups and labels are announced the way they look."),
    ("1.3.2", "Meaningful Sequence", "A", "Read the page with a screen reader: the reading order must keep the meaning."),
    ("1.3.3", "Sensory Characteristics", "A", "Check that instructions do not rely only on shape, colour, size, position or sound."),
    ("1.4.1", "Use of Color", "A", "Check that colour is never the only way to convey information (errors, required fields, links in text, chart series)."),
    ("1.4.2", "Audio Control", "A", "Check that any sound that plays by itself for more than 3 seconds can be paused or muted."),
    ("2.1.1", "Keyboard", "A", "Operate every control and flow with the keyboard alone (Tab, Shift+Tab, Enter, Space, arrow keys, Esc)."),
    ("2.1.2", "No Keyboard Trap", "A", "Tab through the page, menus and dialogs: focus must always be able to move on, or leave with Esc."),
    ("2.1.4", "Character Key Shortcuts", "A", "If single-key shortcuts exist, check they can be turned off or remapped, or only work while their control has focus."),
    ("2.2.1", "Timing Adjustable", "A", "Check that time limits (session expiry, timed steps) can be turned off, adjusted or extended."),
    ("2.2.2", "Pause, Stop, Hide", "A", "Check that moving, blinking, scrolling or auto-updating content can be paused, stopped or hidden."),
    ("2.3.1", "Three Flashes or Below Threshold", "A", "Check that nothing flashes more than three times per second."),
    ("2.4.1", "Bypass Blocks", "A", "Check that a skip link, landmarks or headings let keyboard and screen reader users jump past repeated blocks."),
    ("2.4.2", "Page Titled", "A", "Check that each page title says where the user is."),
    ("2.4.3", "Focus Order", "A", "Tab through the page: focus must follow an order that keeps the meaning, and dialogs must take and give back focus."),
    ("2.4.4", "Link Purpose (In Context)", "A", "Check that each link's purpose is clear from its text or its sentence (no bare 'click here')."),
    ("2.5.1", "Pointer Gestures", "A", "Check that multi-point or path gestures (pinch, swipe) have a single-pointer alternative."),
    ("2.5.2", "Pointer Cancellation", "A", "Check that actions run when the pointer is released, not pressed, or can be aborted or undone."),
    ("2.5.3", "Label in Name", "A", "Check with speech input or a screen reader that each control's spoken name contains its visible label."),
    ("2.5.4", "Motion Actuation", "A", "Check that shake or tilt features have a button alternative and can be turned off."),
    ("3.1.1", "Language of Page", "A", "Check that the language set on the html element matches the content."),
    ("3.2.1", "On Focus", "A", "Tab through the page: moving focus alone must not submit, navigate or open something unexpected."),
    ("3.2.2", "On Input", "A", "Change each field, checkbox and select: nothing unexpected may happen unless the user was told before."),
    ("3.2.6", "Consistent Help", "A", "Check that help (contact, chat, FAQ) sits in the same relative place on every page that has it."),
    ("3.3.1", "Error Identification", "A", "Submit forms with mistakes: each error must be described in text and tied to its field."),
    ("3.3.2", "Labels or Instructions", "A", "Check that fields have visible labels, and that formats and required fields are explained before input."),
    ("3.3.7", "Redundant Entry", "A", "Check that information already given in the same process is filled in or selectable, not asked again."),
    ("4.1.2", "Name, Role, Value", "A", "Check with a screen reader that custom controls announce their name, role and state (expanded, checked, selected)."),
    ("1.2.4", "Captions (Live)", "AA", "Check that live video with sound has real-time captions."),
    ("1.2.5", "Audio Description (Prerecorded)", "AA", "Check that recorded videos have audio description of the important visual content."),
    ("1.3.4", "Orientation", "AA", "Rotate the device or viewport: the content must work in portrait and landscape, unless one is essential."),
    ("1.3.5", "Identify Input Purpose", "AA", "Check that fields for the user's own data (name, email, address) have the right autocomplete value."),
    ("1.4.3", "Contrast (Minimum)", "AA", "Check the text the scan could not judge: over images and gradients, and in states it did not see (hover, errors)."),
    ("1.4.4", "Resize Text", "AA", "Zoom the browser to 200%: all text must grow without losing content or function."),
    ("1.4.5", "Images of Text", "AA", "Check that text is real text, not a picture of text (logos excepted)."),
    ("1.4.10", "Reflow", "AA", "At 320 px wide (or 400% zoom), nothing may need sideways scrolling except tables, maps or diagrams."),
    ("1.4.11", "Non-text Contrast", "AA", "Check that control borders, focus indicators, icons and chart parts have 3:1 contrast against what is next to them."),
    ("1.4.12", "Text Spacing", "AA", "Apply line height 1.5, paragraph spacing 2, letter spacing 0.12 and word spacing 0.16 (em): nothing may be cut off or overlap."),
    ("1.4.13", "Content on Hover or Focus", "AA", "Check that tooltips and popovers can be dismissed with Esc, can be hovered, and stay until dismissed."),
    ("2.4.5", "Multiple Ways", "AA", "Check that pages can be reached in more than one way (navigation, search, site map), except steps of a process."),
    ("2.4.6", "Headings and Labels", "AA", "Check that headings and labels describe their topic or purpose."),
    ("2.4.7", "Focus Visible", "AA", "Tab through the page: the focused element must always be visibly marked."),
    ("2.4.11", "Focus Not Obscured (Minimum)", "AA", "Tab through the page: sticky headers, banners and chat widgets must never fully hide the focused element."),
    ("2.5.7", "Dragging Movements", "AA", "Check that anything done by dragging (sliders, sorting, maps) can also be done with single clicks or taps."),
    ("2.5.8", "Target Size (Minimum)", "AA", "Check the small controls the scan reported or could not judge: 24 by 24 px at least, or enough space around them."),
    ("3.1.2", "Language of Parts", "AA", "Check that passages in another language are marked with their own lang attribute."),
    ("3.2.3", "Consistent Navigation", "AA", "Check that repeated navigation appears in the same order on every page."),
    ("3.2.4", "Consistent Identification", "AA", "Check that components with the same function are labelled the same way on every page."),
    ("3.3.3", "Error Suggestion", "AA", "Submit forms with mistakes: where a correction is known, the message must suggest it."),
    ("3.3.4", "Error Prevention (Legal, Financial, Data)", "AA", "Check that legal, financial or data-changing submissions can be reviewed, corrected or reversed."),
    ("3.3.8", "Accessible Authentication (Minimum)", "AA", "Check that signing in needs no memory or transcription test, or allows paste and password managers."),
    ("4.1.3", "Status Messages", "AA", "Trigger status messages (saved, results found, errors): a screen reader must announce them without moving focus."),
]
SC_INFO = {num: {"num": num, "name": name, "level": lvl, "human": human} for num, name, lvl, human in SC}

# rule id -> what the report says about it. `sc` empty = best practice (not a WCAG failure).
RULES = OrderedDict([
    ("image-alt", {"title": "Images without a text alternative", "sc": ["1.1.1"], "impact": "critical",
                   "who": "Screen reader users get no description of these images.",
                   "fix": "Add an alt attribute that says what the image conveys; use alt=\"\" for purely decorative images."}),
    ("label", {"title": "Form fields without a name", "sc": ["4.1.2", "1.3.1", "3.3.2"], "impact": "critical",
               "who": "Screen reader and voice control users cannot tell what to enter.",
               "fix": "Give the field a visible label element (for/id, or wrapping it); use aria-labelledby or aria-label only when a visible label is impossible. A placeholder is not a label."}),
    ("button-name", {"title": "Buttons without a name", "sc": ["4.1.2"], "impact": "critical",
                     "who": "Screen reader users hear only \"button\", with no purpose.",
                     "fix": "Give the button text, or an aria-label when it shows only an icon; hide decorative icons with aria-hidden=\"true\"."}),
    ("link-name", {"title": "Links without a name", "sc": ["2.4.4", "4.1.2"], "impact": "serious",
                   "who": "Screen reader users cannot tell where these links go.",
                   "fix": "Put meaningful text inside the link, or an aria-label on icon-only links."}),
    ("frame-title", {"title": "Frames without a title", "sc": ["4.1.2"], "impact": "serious",
                     "who": "Screen reader users cannot tell what the embedded frame contains.",
                     "fix": "Add a title attribute that describes the frame's content."}),
    ("color-contrast", {"title": "Text with too little contrast", "sc": ["1.4.3"], "impact": "serious",
                        "who": "People with low vision, or reading in bright light, struggle to read this text.",
                        "fix": "Darken the text or lighten the background until the ratio reaches 4.5:1 (3:1 for large text)."}),
    ("document-title", {"title": "Page without a title", "sc": ["2.4.2"], "impact": "serious",
                        "who": "Screen reader users cannot tell which page or tab they are on.",
                        "fix": "Set a title element that names the page and the site."}),
    ("html-has-lang", {"title": "Page language not set", "sc": ["3.1.1"], "impact": "serious",
                       "who": "Screen readers may read the page with the wrong language rules.",
                       "fix": "Add lang to the html element, for example lang=\"en\"."}),
    ("html-lang-valid", {"title": "Page language not valid", "sc": ["3.1.1"], "impact": "serious",
                         "who": "Screen readers may read the page with the wrong language rules.",
                         "fix": "Use a valid BCP 47 language tag, for example en, en-GB or pt-BR."}),
    ("meta-viewport", {"title": "Zoom blocked by the viewport settings", "sc": ["1.4.4"], "impact": "critical",
                       "who": "People who need to enlarge the page cannot zoom in on mobile browsers.",
                       "fix": "Remove user-scalable=no and any maximum-scale below 2 from the viewport meta tag."}),
    ("aria-hidden-focus", {"title": "Focusable elements hidden from screen readers", "sc": ["4.1.2"], "impact": "serious",
                           "who": "Keyboard users land on elements that screen readers say do not exist.",
                           "fix": "Make them unfocusable (tabindex=\"-1\", disabled or inert), move them out of the aria-hidden region, or drop aria-hidden."}),
    ("aria-roles", {"title": "Invalid ARIA roles", "sc": ["4.1.2"], "impact": "critical",
                    "who": "Assistive technologies cannot tell what these elements are.",
                    "fix": "Use a valid, non-abstract WAI-ARIA role, or a native HTML element instead."}),
    ("aria-valid-attr", {"title": "Unknown ARIA attributes", "sc": ["4.1.2"], "impact": "critical",
                         "who": "The attribute is ignored, so the state or property it was meant to convey is lost.",
                         "fix": "Fix the attribute name (a typo such as aria-labeledby is common) or remove it."}),
    ("aria-reference", {"title": "References to missing or duplicated ids", "sc": ["1.3.1", "4.1.2"], "impact": "serious",
                        "who": "Labels, descriptions or relationships that point at a missing element are lost.",
                        "fix": "Point the attribute at an id that exists exactly once in the page."}),
    ("label-content-name-mismatch", {"title": "Spoken name differs from the visible label", "sc": ["2.5.3"], "impact": "serious",
                                     "who": "Voice control users say the visible label and nothing happens.",
                                     "fix": "Make the accessible name start with, or at least contain, the visible text."}),
    ("bypass", {"title": "No way to skip repeated content", "sc": ["2.4.1"], "impact": "serious",
                "who": "Keyboard and screen reader users must go through every repeated block on each page.",
                "fix": "Add a main landmark, headings, or a \"Skip to content\" link at the top."}),
    ("target-size", {"title": "Targets too small and too close together", "sc": ["2.5.8"], "impact": "serious",
                     "who": "People with tremors or limited dexterity hit the wrong control.",
                     "fix": "Make each target at least 24 by 24 CSS px, or leave enough space around it."}),
    ("tabindex", {"title": "Positive tabindex values", "sc": ["2.4.3"], "impact": "moderate",
                  "who": "Keyboard focus jumps in an order that does not follow the page.",
                  "fix": "Remove positive tabindex values; order the DOM like the screen and use only tabindex=\"0\" or \"-1\"."}),
    ("heading-order", {"title": "Heading levels skipped or no level-1 heading", "sc": [], "impact": "minor",
                       "who": "Screen reader users who navigate by headings get a confusing outline.",
                       "fix": "Start the content with one h1 and do not skip heading levels."}),
    ("autoplay-media", {"title": "Media that plays sound by itself", "sc": ["1.4.2"], "impact": "serious",
                        "who": "Sound that starts by itself drowns out the screen reader.",
                        "fix": "Do not autoplay sound, stop it within 3 seconds, or put a pause or mute control at the start of the page."}),
    ("pointer-only", {"title": "Clickable elements the keyboard cannot reach", "sc": ["2.1.1"], "impact": "serious",
                      "who": "Keyboard users cannot reach or operate these elements.",
                      "fix": "Use a native button or link, or add a role, tabindex=\"0\" and Enter and Space key handlers."}),
    ("focus-visible", {"title": "No visible focus indicator", "sc": ["2.4.7"], "impact": "serious",
                       "who": "Keyboard users cannot see where they are on the page.",
                       "fix": "Keep or design a visible focus style (:focus-visible) with enough contrast; never remove the outline without a replacement."}),
    ("focus-obscured", {"title": "Focused element hidden by fixed content", "sc": ["2.4.11"], "impact": "serious",
                        "who": "Keyboard users lose sight of the focused element behind sticky headers or banners.",
                        "fix": "Keep fixed headers, banners and chat widgets from covering the focused element (scroll-padding, or move or close them)."}),
    ("reflow", {"title": "Sideways scrolling at 320 px wide", "sc": ["1.4.10"], "impact": "serious",
                "who": "People who zoom in must scroll sideways to read each line.",
                "fix": "Let content wrap at 320 px: responsive layout, max-width: 100%, long words wrapped; keep sideways scrolling for tables, maps and diagrams only."}),
    ("keyboard-trap", {"title": "Keyboard traps", "sc": ["2.1.2"], "impact": "critical",
                       "who": "Keyboard users get stuck and cannot move on.",
                       "fix": "Let Tab and Shift+Tab move out of the component, or give a standard way out (Esc) and say so."}),
    ("focus-order", {"title": "Focus order that jumps around", "sc": ["2.4.3"], "impact": "moderate",
                     "who": "Keyboard users get a focus order that does not follow the page.",
                     "fix": "Make the focus order follow the visual and reading order."}),
    ("keyboard-unreachable", {"title": "Controls the Tab key never reached", "sc": ["2.1.1"], "impact": "serious",
                              "who": "Keyboard users cannot reach some controls.",
                              "fix": "Make every interactive element reachable with Tab (a native element, or tabindex=\"0\")."}),
])

# The collectors return short reason codes; these are the sentences the report shows.
WHY = {
    "no-alt": "No alt attribute.",
    "no-name": "No accessible name.",
    "placeholder-only": "Named only by its placeholder, which disappears while typing.",
    "bg-image": "Background image or gradient: the ratio is approximate.",
    "bg-scheme": "The page background depends on the browser colour scheme: the ratio is approximate.",
    "opacity": "Partly transparent: the ratio is approximate.",
    "text-shadow": "A text shadow may add enough contrast.",
    "no-title": "The page has no title.",
    "no-lang": "The html element has no lang attribute.",
    "zoom-disabled": "Zoom is disabled.",
    "max-scale": "Maximum zoom is below 200%.",
    "hidden-focusable": "Focusable inside aria-hidden=\"true\".",
    "abstract-role": "Abstract role: authors must not use it.",
    "unknown-role": "Not a WAI-ARIA role.",
    "missing-id": "No element has this id.",
    "duplicate-id": "The id is used more than once.",
    "no-bypass": "No main landmark, no heading and no same-page skip link.",
    "too-close": "Smaller than 24 by 24 px and too close to another target.",
    "positive-tabindex": "A positive tabindex changes the focus order.",
    "no-h1": "The page has no level-1 heading.",
    "skipped-level": "A heading level is skipped.",
    "autoplay-sound": "Plays sound by itself: check it stops within 3 seconds or can be paused or muted.",
    "pointer-cursor": "Looks clickable (pointer cursor) but cannot be reached with the keyboard.",
    "no-focus-change": "No visible change when focused: outline, shadow, border, colour and background stay the same.",
    "no-focus-change-keyboard": "No visible change under real keyboard focus.",
    "covered": "Entirely hidden behind a fixed or sticky element when focused.",
    "offscreen": "Outside the visible area when focused.",
    "overflow": "Makes the page scroll sideways at 320 px.",
    "two-d": "Scrolls sideways at 320 px, but it is a table, code, media or diagram that may need two-dimensional layout.",
    "overflow-unknown": "The page scrolls sideways at 320 px; the element causing it was not identified.",
    "trap": "Focus did not move on after repeated Tab presses.",
    "trap-escape": "Tab did not move focus on, but Esc released it: check that this way out is standard or explained.",
    "jumps-back": "Focus jumps back up the page.",
    "not-reached": "Never reached with the Tab key during a complete walk.",
}
# What the report says for an element the collector gave no reason code for.
DEFAULT_WHY = {
    "color-contrast": "Contrast below the minimum for its size.",
    "html-lang-valid": "Not a valid language tag.",
    "aria-valid-attr": "Not a WAI-ARIA attribute.",
    "label-content-name-mismatch": "The accessible name does not contain the visible text.",
}
SC_STATUS = OrderedDict([
    ("fail", "Issues found"),
    ("accepted", "Issues found, accepted as exceptions"),
    ("review", "Needs review"),
    ("clean", "No issues found by automated checks"),
    ("not_run", "Not checked in this run"),
    ("manual", "Not checked automatically"),
])


class Invalid(Exception):
    pass


# ---------- small helpers ----------

def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def plural(n, word, many=None):
    return f"{n} {word if n == 1 else (many or word + 's')}"


def rule_level(rule):
    scs = RULES[rule]["sc"]
    return min(LEVELS[SC_INFO[s]["level"]] for s in scs) if scs else 1


def url_path(url):
    try:
        return urlsplit(url).path.rstrip("/") or "/"
    except ValueError:
        return None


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
    return "WebKit" if "AppleWebKit" in ua else None


def num_text(v):
    if not is_num(v):
        return str(v)
    return f"{v:g}" if isinstance(v, float) else str(v)


def detail_of(rule, data):
    """One readable line for a node's data, so the template never formats numbers itself."""
    if not isinstance(data, dict) or not data:
        return ""
    g = data.get
    if rule == "color-contrast" and is_num(g("ratio")):
        size = f"{num_text(g('font_px'))} px" if is_num(g("font_px")) else "size unknown"
        if g("bold"):
            size += " bold"
        if g("large"):
            size += " (large text)"
        return f"{g('ratio'):.2f}:1, needs {num_text(g('required'))}:1 · text {g('fg')} on {g('bg')} · {size}"
    if rule == "target-size" and is_num(g("width")):
        near = f", close to {g('near')}" if g("near") else ""
        return f"{num_text(g('width'))} × {num_text(g('height'))} px{near}"
    if rule == "aria-reference":
        extra = f", used {g('matches')} times" if is_num(g("matches")) and g("matches") > 1 else ""
        return f"{g('attribute')}=\"{g('id')}\"{extra}"
    if rule == "label-content-name-mismatch":
        return f"visible \"{g('visible')}\", name \"{g('name')}\""
    if rule == "heading-order":
        if g("previous"):
            return f"h{g('level')} after h{g('previous')}"
        return f"first heading is level {g('level')}"
    if rule == "reflow" and is_num(g("right")):
        return f"right edge at {g('right')} px, viewport {num_text(g('viewport'))} px"
    if rule == "keyboard-trap" and is_num(g("repeats")):
        return f"focus stayed here for {g('repeats')} Tab presses"
    if rule == "focus-order" and g("from"):
        return f"after {g('from')}"
    if rule == "focus-obscured" and g("by"):
        return f"covered by {g('by')}"
    if rule == "autoplay-media":
        return f"duration {g('duration')} s" if is_num(g("duration")) else "duration unknown"
    simple = {"aria-roles": "role", "aria-valid-attr": "attribute", "html-lang-valid": "lang",
              "meta-viewport": "content", "tabindex": "tabindex"}
    if rule in simple and g(simple[rule]) is not None:
        key = simple[rule]
        return f"{key}=\"{g(key)}\"" if key != "attribute" else str(g(key))
    return " · ".join(f"{k} {v}" for k, v in data.items() if v is not None and not isinstance(v, (dict, list)))


# ---------- validation ----------

def load_json_file(path):
    """A collector result the adapter saved to a file. Tolerates text around the JSON object."""
    text = path.read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise
        return json.loads(text[start:end + 1])


def resolve_files(d, base):
    """Replace `scan`, `reflow` and `keyboard.install` given as a file path with the JSON object in that file."""
    errors = []
    if not isinstance(d, dict) or not isinstance(d.get("targets"), list):
        return errors
    for i, t in enumerate(d["targets"]):
        if not isinstance(t, dict):
            continue
        holders = [(t, "scan"), (t, "reflow")]
        if isinstance(t.get("keyboard"), dict):
            holders.append((t["keyboard"], "install"))
        for holder, key in holders:
            ref = holder.get(key)
            if not isinstance(ref, str):
                continue
            path = Path(ref).expanduser()
            path = path if path.is_absolute() else base / path
            try:
                holder[key] = load_json_file(path)
            except (OSError, ValueError) as e:
                errors.append(f"targets[{i}]: cannot read the `{key}` file {path}: {e}")
    return errors


def need(cond, msg):
    if not cond:
        raise Invalid(msg)


def validate(d):
    errors = []

    def check(fn):
        try:
            fn()
        except Invalid as e:
            errors.append(str(e))

    if not isinstance(d, dict):
        return ["the audit must be a JSON object"]
    check(lambda: need(isinstance(d.get("title"), str) and d["title"].strip(), "`title` is required"))
    check(lambda: need(isinstance(d.get("generated_at"), str) and re.match(r"^\d{4}-\d{2}-\d{2}", d["generated_at"]),
                       "`generated_at` is required, starting with the date (YYYY-MM-DD) taken from the browser"))
    check(lambda: need(d.get("adapter") in ADAPTERS, f"`adapter` must be one of {', '.join(ADAPTERS)}"))
    check(lambda: need(d.get("level") in LEVELS, "`level` must be A or AA"))
    if "notes" in d:
        check(lambda: need(isinstance(d["notes"], list) and all(isinstance(x, str) for x in d["notes"]), "`notes` must be a list of strings"))
    exceptions = d.get("exceptions", [])
    if not isinstance(exceptions, list):
        errors.append("`exceptions` must be a list")
        exceptions = []
    for i, ex in enumerate(exceptions):
        where = f"exceptions[{i}]"
        if not isinstance(ex, dict):
            errors.append(f"{where} must be an object")
            continue
        check(lambda: need(isinstance(ex.get("rule"), str) and ex["rule"], f"{where}: `rule` is required"))
        check(lambda: need(isinstance(ex.get("reason"), str) and ex["reason"].strip(), f"{where}: `reason` is required (why the issue is accepted)"))
        for key in ("selector", "page"):
            if ex.get(key) is not None:
                check(lambda: need(isinstance(ex[key], str) and ex[key], f"{where}: `{key}` must be a non-empty string"))
        if ex.get("until") is not None:
            check(lambda: need(isinstance(ex["until"], str) and re.match(r"^\d{4}-\d{2}-\d{2}$", ex["until"]), f"{where}: `until` must be YYYY-MM-DD"))
    targets = d.get("targets")
    if not isinstance(targets, list) or not targets:
        errors.append("`targets` must be a non-empty list")
        return errors
    names = set()
    for i, t in enumerate(targets):
        where = f"targets[{i}]"
        if not isinstance(t, dict):
            errors.append(f"{where} must be an object")
            continue
        name = t.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{where}: `name` is required")
        elif name in names:
            errors.append(f"{where}: the name {name!r} is used twice; target names must be unique")
        else:
            names.add(name)
            where = f"target {name!r}"
        check(lambda: need(isinstance(t.get("url"), str) and t["url"].strip(), f"{where}: `url` is required"))
        if "kind" in t:
            check(lambda: need(t["kind"] in ("page", "state"), f"{where}: `kind` must be page or state"))
        if "steps" in t:
            check(lambda: need(isinstance(t["steps"], list) and all(isinstance(s, dict) for s in t["steps"]), f"{where}: `steps` must be a list of objects"))
        scan = t.get("scan")
        if not isinstance(scan, dict):
            errors.append(f"{where}: `scan` is missing: run assets/collectors/a11y-scan.js on it and keep its output")
            continue
        check(lambda: need(scan.get("collector") == "a11y-scan", f"{where}: `scan` is not the output of a11y-scan.js"))
        if scan.get("hidden") is True:
            errors.append(f"{where}: scanned while the page was hidden (background tab or window); bring it to the front and scan again")
        results = scan.get("results")
        if not isinstance(results, list):
            errors.append(f"{where}: `scan.results` must be a list")
        else:
            for j, r in enumerate(results):
                rw = f"{where}: scan.results[{j}]"
                if not isinstance(r, dict):
                    errors.append(f"{rw} must be an object")
                    continue
                check(lambda: need(isinstance(r.get("rule"), str) and r["rule"], f"{rw}: `rule` is required"))
                check(lambda: need(r.get("outcome") in OUTCOMES, f"{rw}: `outcome` must be fail, review or pass"))
                check(lambda: need(isinstance(r.get("count"), int) and not isinstance(r.get("count"), bool) and r["count"] >= 0, f"{rw}: `count` must be a whole number"))
                check(lambda: need(isinstance(r.get("nodes", []), list) and all(isinstance(n, dict) for n in r.get("nodes", [])), f"{rw}: `nodes` must be a list of objects"))
        reflow = t.get("reflow")
        if reflow is not None:
            if not isinstance(reflow, dict):
                errors.append(f"{where}: `reflow` must be an object")
            else:
                check(lambda: need(is_num(reflow.get("width")), f"{where}: `reflow.width` is required"))
                check(lambda: need(isinstance(reflow.get("overflow"), bool), f"{where}: `reflow.overflow` must be true or false"))
                check(lambda: need(isinstance(reflow.get("offenders", []), list), f"{where}: `reflow.offenders` must be a list"))
                if reflow.get("hidden") is True:
                    errors.append(f"{where}: the reflow probe ran while the page was hidden")
        kb = t.get("keyboard")
        if kb is not None:
            if not isinstance(kb, dict):
                errors.append(f"{where}: `keyboard` must be an object")
            else:
                check(lambda: need(isinstance(kb.get("stops"), list) and all(isinstance(s, dict) for s in kb["stops"]),
                                   f"{where}: `keyboard.stops` must be a list of focus-probe results"))
                check(lambda: need(isinstance(kb.get("completed"), bool), f"{where}: `keyboard.completed` must be true or false"))
                check(lambda: need(isinstance(kb.get("install", {}), dict), f"{where}: `keyboard.install` must be the focus probe's first result"))
                check(lambda: need(isinstance(kb.get("escape_released", []), list), f"{where}: `keyboard.escape_released` must be a list of selectors"))
                if isinstance(kb.get("install"), dict) and kb["install"].get("hidden") is True:
                    errors.append(f"{where}: the keyboard walk ran while the page was hidden; bring it to the front and walk it again")
        lh = t.get("lighthouse")
        if lh is not None:
            if not isinstance(lh, dict):
                errors.append(f"{where}: `lighthouse` must be an object")
            else:
                check(lambda: need(isinstance(lh.get("audits", []), list) and all(isinstance(a, dict) and isinstance(a.get("id"), str)
                                                                                  and isinstance(a.get("nodes", []), list) for a in lh.get("audits", [])),
                                   f"{where}: `lighthouse.audits` must be a list of objects with an `id` (and `nodes` as a list)"))
                if lh.get("score") is not None:
                    check(lambda: need(is_num(lh["score"]) and 0 <= lh["score"] <= 100, f"{where}: `lighthouse.score` must be a number from 0 to 100 (or 0 to 1)"))
    return errors


# ---------- model ----------

def node_of(raw, source):
    n = {"selector": str(raw.get("selector") or ""), "snippet": str(raw.get("snippet") or "")[:200], "source": source}
    if isinstance(raw.get("data"), dict):
        n["data"] = raw["data"]
    why = raw.get("why") or raw.get("explanation")
    if why:
        n["why"] = str(why)[:300]
    return n


def add_finding(store, target, rule, outcome, nodes, count=None):
    """Add elements to the (target, rule, outcome) finding.

    With `count` (the scan, Lighthouse): the exact count and the listed elements, kept as they are.
    Without it (reflow, keyboard walk): one per new element. An element already listed for the same page and
    rule (same selector) is not counted twice; when that list was cut short, unmatched elements may be among
    the unlisted ones, so they are not added either.
    """
    f = store.setdefault((target, rule, outcome), {"target": target, "rule": rule, "outcome": outcome, "count": 0, "nodes": []})
    if count is not None:
        f["nodes"].extend(nodes)
        f["count"] += count
        return f
    have = {n["selector"] for n in f["nodes"] if n["selector"]}
    cut = f["count"] > len(f["nodes"])
    for n in nodes:
        if (n["selector"] and n["selector"] in have) or cut:
            continue
        have.add(n["selector"])
        f["nodes"].append(n)
        f["count"] += 1
    return f


def first_real(stops):
    return next((i for i, s in enumerate(stops) if not s.get("is_body") and s.get("selector")), None)


def walk_completed(kb):
    """True when the Tab walk went all the way round: back to its first stop after others.

    A walk that began at the top of the page (its first stop is the page's first focusable element) is
    also round at the end of the page, when focus is back on the page itself. One that began further
    down, where a state's steps left focus, passes the end of the page on its way back to its first stop.
    """
    stops = kb.get("stops", [])
    i0 = first_real(stops)
    if i0 is None:
        return False
    focusables = [f for f in ((kb.get("install") or {}).get("focusables") or []) if isinstance(f, str)]
    first, other = stops[i0]["selector"], False
    from_top = focusables[:1] == [first]
    for s in stops[i0 + 1:]:
        if s.get("is_body"):
            if from_top:
                return True
            other = True
        elif s.get("selector") != first:
            other = True
        elif other:
            return True
    return False


def keyboard_findings(kb, viewport_h):
    """keyboard-trap, focus-order, keyboard-unreachable, focus-visible and focus-obscured, from the Tab walk."""
    out = []  # (rule, outcome, nodes)
    stops = kb.get("stops", [])
    real = [s for s in stops if not s.get("is_body") and s.get("selector")]
    focusables = [f for f in ((kb.get("install") or {}).get("focusables") or []) if isinstance(f, str)]
    released = {x for x in kb.get("escape_released") or [] if isinstance(x, str)}
    snip = lambda s: str(s.get("snippet") or "")[:200]
    # keyboard trap: the same element for 3 Tab presses in a row (a page with one focusable element just wraps)
    traps, soft, i = [], [], 0
    while i < len(stops):
        sel = None if stops[i].get("is_body") else stops[i].get("selector")
        j = i
        while sel and j + 1 < len(stops) and not stops[j + 1].get("is_body") and stops[j + 1].get("selector") == sel:
            j += 1
        if sel and j - i + 1 >= 3 and len(focusables) != 1 and sel not in {n["selector"] for n in traps + soft}:
            node = {"selector": sel, "snippet": snip(stops[i]), "source": "keyboard", "data": {"repeats": j - i + 1}}
            if sel in released:
                soft.append(dict(node, why="trap-escape"))
            else:
                traps.append(dict(node, why="trap"))
        i = j + 1
    if traps:
        out.append(("keyboard-trap", "fail", traps))
    if soft:
        out.append(("keyboard-trap", "review", soft))
    # focus order: a jump back up the page by more than one viewport height (the wrap round excepted: back to
    # the first stop, or to the page's first focusable element when the walk began further down)
    first = real[0]["selector"] if real else None
    top = focusables[0] if focusables else None
    jumps = OrderedDict()
    for a, b in zip(stops, stops[1:]):
        if a.get("is_body") or b.get("is_body") or not a.get("selector") or not b.get("selector") or b["selector"] in (first, top, a["selector"]):
            continue
        ya, yb = (a.get("rect") or {}).get("y"), (b.get("rect") or {}).get("y")
        if is_num(ya) and is_num(yb) and yb < ya - viewport_h:
            jumps.setdefault(b["selector"], {"selector": b["selector"], "snippet": snip(b), "source": "keyboard",
                                             "data": {"from": a["selector"]}, "why": "jumps-back"})
    if jumps:
        out.append(("focus-order", "review", list(jumps.values())))
    # focus indicator and obscured focus under real keyboard focus
    seen, no_ind, covered = set(), [], []
    for s in real:
        if s["selector"] in seen:
            continue
        seen.add(s["selector"])
        base = {"selector": s["selector"], "snippet": snip(s), "source": "keyboard"}
        if s.get("indicator") is False and s.get("role") != "iframe":  # focus moves into a frame's own document
            no_ind.append(dict(base, why="no-focus-change-keyboard"))
        if s.get("obscured") is True:
            by = s.get("obscured_by")
            covered.append(dict(base, data={"by": by}, why="covered") if by else dict(base, why="offscreen"))
    if no_ind:
        out.append(("focus-visible", "review", no_ind))
    if covered:
        out.append(("focus-obscured", "review", covered))
    # unreachable: only when the walk went all the way round
    if kb.get("completed"):
        reached = {s["selector"] for s in real}
        missing = [f for f in focusables if f not in reached]
        if missing:
            out.append(("keyboard-unreachable", "review",
                        [{"selector": m, "snippet": "", "source": "keyboard", "why": "not-reached"} for m in missing]))
    return out


def reflow_finding(store, ran, warnings, name, reflow):
    """Turn the reflow probe into the `reflow` rule; returns the text for the pages table."""
    if reflow is None:
        return "not checked"
    width = reflow["width"]
    if not 300 <= width <= 340:
        warnings.append(f"{name}: the reflow probe saw a {num_text(width)} px wide viewport, not about 320 px, so its result "
                        "was not used; set the viewport to 320 px wide and run it again")
        return f"not checked (the viewport was {num_text(width)} px wide)"
    ran["reflow"].add(name)
    if not reflow["overflow"]:
        return "no sideways scrolling at 320 px"
    offs = [o for o in reflow.get("offenders", []) if isinstance(o, dict)]
    node = lambda o, why: {"selector": str(o.get("selector") or ""), "snippet": str(o.get("snippet") or "")[:200], "source": "reflow",
                           "data": {"right": o.get("right"), "viewport": width}, "why": why}
    flat = [o for o in offs if not o.get("two_d")]
    if flat:
        add_finding(store, name, "reflow", "fail", [node(o, "overflow") for o in flat], len(flat))
        return "scrolls sideways at 320 px"
    if offs:
        add_finding(store, name, "reflow", "review", [node(o, "two-d") for o in offs], len(offs))
        return "scrolls sideways at 320 px (tables, code or diagrams only)"
    add_finding(store, name, "reflow", "review", [{"selector": "html", "snippet": "", "source": "reflow", "why": "overflow-unknown"}], 1)
    return "scrolls sideways at 320 px (cause not found)"


def node_key(f, n):
    return (f["rule"], f["outcome"], n["selector"], n["snippet"], json.dumps(n.get("data"), sort_keys=True))


def build(d):
    warnings = []
    level = d["level"]
    lv = LEVELS[level]
    gen_date = d["generated_at"][:10]
    store = OrderedDict()  # (target, rule, outcome) -> finding
    ran = {r: set() for r in RULES}
    lighthouse_other, target_info, caveat_extra = [], [], []
    unknown_rules, browsers = set(), set()
    any_keyboard = any_lighthouse = False
    viewport = (d.get("conditions") or {}).get("viewport")

    for t in d["targets"]:
        name, scan = t["name"], t["scan"]
        vp = scan.get("viewport") or {}
        if browser_name(scan.get("ua")):
            browsers.add(browser_name(scan.get("ua")))
        if not viewport and is_num(vp.get("w")) and is_num(vp.get("h")):
            viewport = f"{vp['w']}x{vp['h']}"
        landed = scan.get("url") if isinstance(scan.get("url"), str) else ""
        moved = landed.startswith("http") and url_path(landed) != url_path(t["url"])
        if moved:
            warnings.append(f"{name}: the scan ran on {landed}, not on {t['url']} (a sign-in page or a redirect?)")
        for err in scan.get("errors") or []:
            if isinstance(err, dict):
                warnings.append(f"{name}: the check {err.get('rule')} failed to run: {err.get('message')}")
                caveat_extra.append(f"The check {err.get('rule')} could not run on {name}, so it was not checked there.")
        checks = 0
        for r in scan.get("results", []):
            rule = r["rule"]
            if rule not in RULES:
                unknown_rules.add(rule)
                continue
            ran[rule].add(name)
            checks += r["count"]
            if r["outcome"] != "pass" and r["count"] > 0:
                add_finding(store, name, rule, r["outcome"], [node_of(n, "scan") for n in r.get("nodes", [])], r["count"])
        reflow_text = reflow_finding(store, ran, warnings, name, t.get("reflow"))
        kb_text = "not walked"
        kb = t.get("keyboard")
        if kb is not None:
            any_keyboard = True
            completed = kb["completed"] and walk_completed(kb)
            if kb["completed"] and not completed:
                warnings.append(f"{name}: the keyboard walk is marked complete but never came back to the start, so "
                                "controls the Tab key did not reach were not judged")
            for rule in ("keyboard-trap", "focus-order", "focus-visible", "focus-obscured") + (("keyboard-unreachable",) if completed else ()):
                ran[rule].add(name)
            vh = ((kb.get("install") or {}).get("viewport") or {}).get("h") or vp.get("h")
            for rule, outcome, nodes in keyboard_findings(dict(kb, completed=completed), vh if is_num(vh) and vh > 0 else 768):
                add_finding(store, name, rule, outcome, nodes)
            presses = len(kb.get("stops", []))
            kb_text = f"{plural(presses, 'Tab press', 'Tab presses')}, " + ("went all the way round" if completed else "stopped before the end")
        score = None
        lh = t.get("lighthouse")
        if lh is not None:
            any_lighthouse = True
            if is_num(lh.get("score")):
                score = round(lh["score"] * 100) if lh["score"] <= 1 else round(lh["score"])
            for a in lh.get("audits", []):
                nodes = [node_of(n, "lighthouse") for n in a.get("nodes", []) if isinstance(n, dict)]
                if a["id"] in RULES:
                    ran[a["id"]].add(name)
                    mine = store.get((name, a["id"], "fail"))
                    if mine and mine["count"]:
                        mine["lighthouse"] = len(nodes) or 1  # the scan already counts these; keep Lighthouse's number as a cross-check
                    else:
                        add_finding(store, name, a["id"], "fail", nodes or [{"selector": "", "snippet": "", "source": "lighthouse"}], len(nodes) or 1)
                else:
                    lighthouse_other.append({"target": name, "id": a["id"], "title": str(a.get("title") or a["id"]),
                                             "count": len(nodes), "selectors": [n["selector"] for n in nodes if n["selector"]][:MAX_NODES]})
        if scan.get("truncated"):
            caveat_extra.append(f"The scan of {name} stopped at its size limits (a very large page): some elements were not checked.")
        target_info.append({
            "name": name, "kind": t.get("kind", "page"), "url": t["url"], "landed": landed if moved else None,
            "page_title": str(scan.get("title") or ""), "checks": checks, "reflow": reflow_text, "keyboard": kb_text,
            "lighthouse_score": score, "truncated": bool(scan.get("truncated")), "focus_checked": scan.get("focus_checked", True) is not False,
            "steps": [str(s.get("label") or s.get("do") or "") for s in t.get("steps", []) if isinstance(s, dict)],
        })
    for r in sorted(unknown_rules):
        warnings.append(f"unknown rule id {r!r} in the scan results (collector and script from different versions?); it was left out")

    # WCAG level: rules whose success criteria are all above the chosen level are left out
    hidden_by_level = 0
    for key in [k for k in store if rule_level(k[1]) > lv]:
        hidden_by_level += store.pop(key)["count"]

    # accepted exceptions
    accepted = []
    for i, ex in enumerate(d.get("exceptions", [])):
        label = ex["rule"] + (f" on {ex['selector']}" if ex.get("selector") else "") + (f" ({ex['page']})" if ex.get("page") else "")
        if ex["rule"] not in RULES:
            warnings.append(f"exceptions[{i}]: {ex['rule']!r} is not one of this audit's rules (see references/wcag-map.md); it was ignored")
            continue
        if rule_level(ex["rule"]) > lv:
            continue  # a level AA rule in a level A audit: nothing to accept
        if ex.get("until") and ex["until"] < gen_date:
            warnings.append(f"the exception for {label} expired on {ex['until']}; its issues are reported again")
            continue
        matched = 0
        for f in store.values():
            if f["rule"] != ex["rule"] or (ex.get("page") and ex["page"] != f["target"]) or f["count"] <= 0:
                continue
            if ex.get("selector"):
                hit = [n for n in f["nodes"] if n["selector"] == ex["selector"]]
                if not hit:
                    continue
                f["nodes"] = [n for n in f["nodes"] if n["selector"] != ex["selector"]]
                n_acc = len(hit)
                f["count"] -= n_acc
            else:
                hit, n_acc = f["nodes"], f["count"]
                f["nodes"], f["count"] = [], 0
            matched += n_acc
            accepted.append({"rule": f["rule"], "title": RULES[f["rule"]]["title"], "target": f["target"], "outcome": f["outcome"],
                             "count": n_acc, "selectors": [n["selector"] for n in hit if n["selector"]][:MAX_NODES],
                             "reason": ex["reason"], "until": ex.get("until")})
        if not matched:
            warnings.append(f"the exception for {label} matched nothing in this audit")

    # site-wide: the same element (rule, selector, snippet, details) on two or more targets becomes one issue
    tindex = {ti["name"]: k for k, ti in enumerate(target_info)}
    seen = {}
    for f in store.values():
        if f["count"] > 0:
            for n in f["nodes"]:
                if n["selector"]:
                    seen.setdefault(node_key(f, n), set()).add(f["target"])
    site_keys = {k for k, ts in seen.items() if len(ts) >= 2}
    per_target = {ti["name"]: {"impact": {i: 0 for i in IMPACTS}, "review": 0, "rules": set()} for ti in target_info}
    instances = {"fail": 0, "review": 0}
    groups, site = [], OrderedDict()
    for f in store.values():
        if f["count"] <= 0:
            continue
        pt = per_target[f["target"]]
        instances[f["outcome"]] += f["count"]
        if f["outcome"] == "fail":
            pt["impact"][RULES[f["rule"]]["impact"]] += f["count"]
            pt["rules"].add(f["rule"])
        else:
            pt["review"] += f["count"]
        keep = []
        for n in f["nodes"]:
            k = node_key(f, n)
            if k in site_keys:
                entry = site.setdefault((f["rule"], f["outcome"]), OrderedDict()).setdefault(k, dict(n, targets=[]))
                if f["target"] not in entry["targets"]:
                    entry["targets"].append(f["target"])
            else:
                keep.append(dict(n, targets=[f["target"]]))
        count = f["count"] - (len(f["nodes"]) - len(keep))
        if count > 0:
            groups.append(make_group(f["rule"], f["outcome"], f["target"], [f["target"]], count, keep, f.get("lighthouse")))
    for (rule, outcome), entries in site.items():
        nodes = list(entries.values())
        ts = sorted({t for n in nodes for t in n["targets"]}, key=tindex.get)
        groups.append(make_group(rule, outcome, "site-wide", ts, len(nodes), nodes))
    order = {imp: k for k, imp in enumerate(IMPACTS)}
    groups.sort(key=lambda g: (-1 if g["scope"] == "site-wide" else tindex[g["scope"]], order[g["impact"]], -g["count"], g["rule"]))
    issues = [g for g in groups if g["outcome"] == "fail"]
    reviews = [g for g in groups if g["outcome"] == "review"]
    by_impact = {imp: sum(g["count"] for g in issues if g["impact"] == imp) for imp in IMPACTS}
    distinct = sum(by_impact.values())
    review_distinct = sum(g["count"] for g in reviews)
    site_wide = sum(g["count"] for g in issues if g["scope"] == "site-wide")

    # WCAG 2.2 success-criterion table for the chosen level
    sc_rows = []
    for num, sc_name, sc_level, human in SC:
        if LEVELS[sc_level] > lv:
            continue
        rules = [r for r, info in RULES.items() if num in info["sc"]]
        if not rules:
            status = "manual"
        elif any(g["rule"] in rules for g in issues):
            status = "fail"
        elif any(a["rule"] in rules and a["outcome"] == "fail" for a in accepted):
            status = "accepted"
        elif any(g["rule"] in rules for g in reviews):
            status = "review"
        elif any(ran[r] for r in rules):
            status = "clean"
        else:
            status = "not_run"
        sc_rows.append({"num": num, "name": sc_name, "level": sc_level, "status": status, "status_label": SC_STATUS[status],
                        "rules": [{"id": r, "title": RULES[r]["title"]} for r in rules], "human": human})
    sc_rows.sort(key=lambda r: tuple(int(x) for x in r["num"].split(".")))
    sc_counts = {st: sum(1 for r in sc_rows if r["status"] == st) for st in SC_STATUS}
    sc_total = len(sc_rows)
    not_auto = sc_counts["manual"] + sc_counts["not_run"]
    levels_text = "A" if level == "A" else "A and AA"

    # headline and the plain-language points
    n_targets = len(target_info)
    places = plural(n_targets, "page") if all(ti["kind"] == "page" for ti in target_info) else plural(n_targets, "page or state", "pages and states")
    if distinct:
        parts = [f"{by_impact[imp]} {imp}" for imp in IMPACTS if by_impact[imp]]
        text = f"{plural(distinct, 'accessibility issue')} found on {places}: {', '.join(parts)}."
        tone = "bad" if by_impact["critical"] or by_impact["serious"] else "warn"
    elif review_distinct:
        text = f"No automated check failed on {places}, but {plural(review_distinct, 'finding needs', 'findings need')} a person to decide."
        tone = "warn"
    else:
        text = f"No automated check found an issue on {places}."
        tone = "good"
    per_rule = OrderedDict()
    for g in issues:
        per_rule[g["rule"]] = per_rule.get(g["rule"], 0) + g["count"]
    top = sorted(per_rule.items(), key=lambda kv: (order[RULES[kv[0]]["impact"]], -kv[1], kv[0]))
    points = [f"{RULES[r]['title']} ({plural(n, 'element')}): {RULES[r]['who']}" for r, n in top[:2]]
    if site_wide:
        points.append(f"{plural(site_wide, 'issue repeats', 'issues repeat')} on several pages (a shared header, footer or component): "
                      f"one fix removes {'it' if site_wide == 1 else 'them'} everywhere.")
    if review_distinct and len(points) < 3:
        points.append(f"{plural(review_distinct, 'finding needs', 'findings need')} a person to decide: the checks could not judge "
                      f"{'it' if review_distinct == 1 else 'them'}.")
    points.append(f"{not_auto} of the {sc_total} WCAG 2.2 success criteria at level {levels_text} cannot be checked automatically or were "
                  "not checked in this run, and the rest still need a person to confirm them: this report is not a conformance claim.")

    adapter_label = ADAPTERS[d["adapter"]]
    browser = ", ".join(sorted(browsers)) or None
    caveats = [
        "Automated checks cover only part of WCAG 2.2. Every success criterion still needs a person to confirm it; the ones marked "
        "\"Not checked automatically\" need a human check from scratch.",
        f"Audited in {browser or 'a browser the collectors could not identify'} through {adapter_label}"
        + (f", viewport {viewport}" if viewport else "") + ". Results can differ in other browsers, screen sizes and assistive technologies.",
        "Only the pages and states listed were audited. Other states (hover, error messages, other roles, signed-out pages) were not.",
        "The checks do not look inside iframes or shadow DOM.",
    ]
    if not any_keyboard:
        caveats.append("No keyboard walk was done, so keyboard traps and controls the Tab key cannot reach were not checked.")
    skipped = [ti["name"] for ti in target_info if not ti["focus_checked"]]
    if skipped:
        caveats.append("The scan's focus checks were turned off on " + ", ".join(skipped) + ".")
    if any_lighthouse:
        caveats.append("Lighthouse scores and audits cover its automated checks only; a high score does not mean a page is accessible.")
    if d["adapter"] == "manual":
        caveats.append("No tool controlled the browser: the collectors ran in the user's own browser console.")
    if hidden_by_level:
        caveats.append(f"{plural(hidden_by_level, 'finding')} for level AA criteria {'is' if hidden_by_level == 1 else 'are'} left out "
                       "because the audit level is A.")
    caveats.extend(caveat_extra)
    caveats.extend(d.get("notes", []))

    for ti in target_info:
        pt = per_target[ti["name"]]
        ti["issues"] = sum(pt["impact"].values())
        ti["review"] = pt["review"]
        ti["rules_failing"] = sorted(pt["rules"], key=lambda r: (order[RULES[r]["impact"]], r))
    chart = [dict(per_target[ti["name"]]["impact"], target=ti["name"], review=per_target[ti["name"]]["review"]) for ti in target_info]

    model = {
        "title": d["title"], "subtitle": d.get("subtitle") or "", "generated_at": d["generated_at"],
        "adapter": adapter_label, "browser": browser, "level": level, "levels_text": levels_text, "viewport": viewport,
        "conditions": {k: str(v) for k, v in (d.get("conditions") or {}).items()},
        "headline": {"tone": tone, "text": text, "points": points},
        "totals": {"issues": distinct, "instances": instances["fail"], "review": review_distinct, "review_instances": instances["review"],
                   "by_impact": by_impact, "site_wide": site_wide, "accepted": sum(a["count"] for a in accepted if a["outcome"] == "fail"),
                   "lighthouse_other": len(lighthouse_other), "hidden_by_level": hidden_by_level, "targets": n_targets},
        "issues": issues, "reviews": reviews, "lighthouse_other": lighthouse_other,
        "sc": sc_rows, "sc_counts": sc_counts, "sc_total": sc_total,
        "manual": [r for r in sc_rows if r["status"] in ("manual", "not_run")],
        "targets": target_info, "accepted": accepted, "caveats": caveats, "chart": chart, "impacts": IMPACTS,
    }
    return model, warnings


def make_group(rule, outcome, scope, targets, count, nodes, lighthouse=None):
    info = RULES[rule]
    shown = [{"selector": n["selector"], "snippet": n["snippet"], "detail": detail_of(rule, n.get("data")),
              "why": WHY.get(n.get("why"), n.get("why") or DEFAULT_WHY.get(rule, "")), "targets": n.get("targets", []),
              "source": n.get("source", "scan")}
             for n in nodes[:MAX_NODES]]
    return {
        "rule": rule, "title": info["title"], "impact": info["impact"], "outcome": outcome, "scope": scope, "targets": targets,
        "count": count, "more": max(0, count - len(shown)), "nodes": shown, "fix": info["fix"], "who": info["who"],
        "best_practice": not info["sc"], "lighthouse": lighthouse,
        "sc": [{"num": s, "name": SC_INFO[s]["name"], "level": SC_INFO[s]["level"]} for s in info["sc"]],
    }


def summary_of(model, warnings):
    t = model["totals"]
    return {
        "ok": True,
        "level": model["level"],
        "adapter": model["adapter"],
        "browser": model["browser"],
        "headline": model["headline"]["text"],
        "issues": t["issues"],
        "instances": t["instances"],
        "by_impact": t["by_impact"],
        "review": t["review"],
        "site_wide": t["site_wide"],
        "accepted": t["accepted"],
        "lighthouse_other": t["lighthouse_other"],
        "hidden_by_level": t["hidden_by_level"],
        "targets": [{"name": x["name"], "issues": x["issues"], "review": x["review"], "rules_failing": x["rules_failing"],
                     "reflow": x["reflow"], "keyboard": x["keyboard"], "lighthouse_score": x["lighthouse_score"]} for x in model["targets"]],
        "top_issues": [{"rule": g["rule"], "title": g["title"], "impact": g["impact"], "scope": g["scope"], "count": g["count"],
                        "first": g["nodes"][0]["selector"] if g["nodes"] else None} for g in model["issues"][:8]],
        "sc": model["sc_counts"],
        "needs_human": [f"{r['num']} {r['name']}" for r in model["manual"]],
        "warnings": warnings,
        "written": [],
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
    ap = argparse.ArgumentParser(description="Render an a11y-audit file into an HTML accessibility report")
    ap.add_argument("audit", help="audit .json, or - for stdin")
    ap.add_argument("--out", type=Path, help="HTML file to write (default: next to the input)")
    ap.add_argument("--check", action="store_true", help="validate and summarise only; write nothing")
    ap.add_argument("--bundle", type=Path, help="also write the audit with every result file inlined, to keep next to the report")
    args = ap.parse_args(argv)
    if args.check and args.bundle:
        print("error: --bundle writes a file, so it cannot be combined with --check", file=sys.stderr)
        return 2

    try:
        source = sys.stdin.read() if args.audit == "-" else Path(args.audit).read_text(encoding="utf-8")
    except OSError as e:
        print(f"error: cannot read {args.audit}: {e}", file=sys.stderr)
        return 2
    try:
        data = json.loads(source)
    except json.JSONDecodeError as e:
        print(f"error: not valid JSON: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": [f"not valid JSON: {e}"]}, indent=2))
        return 1

    errors = resolve_files(data, Path.cwd() if args.audit == "-" else Path(args.audit).resolve().parent)
    errors = errors or validate(data)
    if errors:
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": errors}, indent=2, ensure_ascii=False))
        return 1

    try:
        model, warnings = build(data)
    except (KeyError, TypeError, AttributeError, ValueError) as e:
        print(f"error: the audit has an unexpected shape ({type(e).__name__}: {e}); compare it with references/audit-schema.md", file=sys.stderr)
        print(json.dumps({"ok": False, "errors": [f"unexpected shape: {e}"]}, indent=2, ensure_ascii=False))
        return 1
    summary = summary_of(model, warnings)

    if not args.check:
        out = args.out
        if out is None:
            if args.audit == "-":
                print("error: --out is required when reading from stdin", file=sys.stderr)
                return 2
            out = Path(args.audit).with_suffix(".html")
        template_path = Path(__file__).resolve().parent.parent / "assets" / "template.html"
        try:
            page = render_html(model, template_path.read_text(encoding="utf-8"))
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(page, encoding="utf-8")
            summary["written"] = [str(out)]
            if args.bundle:
                args.bundle.parent.mkdir(parents=True, exist_ok=True)
                args.bundle.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
                summary["written"].append(str(args.bundle))
        except (OSError, ValueError) as e:
            print(f"error: cannot write the report ({template_path} -> {out}): {e}", file=sys.stderr)
            return 2

    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
