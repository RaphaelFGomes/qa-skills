#!/usr/bin/env python3
"""Validate every skill in skills/ against the repo conventions (docs/conventions.md).

usage: python3 scripts/validate_skills.py

Banned terms (names that must never be committed, such as internal project or customer names) are
read from two places, so the list itself never has to be committed:
  - .banned-terms.local at the repo root (git-ignored), one term per line, '#' for comments
  - the QA_SKILLS_BANNED_TERMS environment variable, terms separated by newlines or commas

Files git ignores (.gitignore, .git/info/exclude, the global excludes file) are not checked: they
are never committed, such as local reports about other projects. Outside a git work tree, or
without git, every file is checked.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
KNOWN_KEYS = {
    "name", "description", "argument-hint", "allowed-tools", "disallowed-tools", "license",
    "compatibility", "metadata", "disable-model-invocation", "user-invocable", "model",
}
MAX_DESCRIPTION = 1024
MAX_SKILL_LINES = 500
TEXT_SUFFIXES = {".md", ".txt", ".html", ".py", ".json", ".yml", ".yaml", ".ts", ".js", ".mm", ".csv"}
SKIP_DIRS = {".git", "node_modules", "__pycache__"}
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
# Files that several skills ship as identical copies. Each skill must work when copied on its own, so
# shared material is duplicated rather than linked, and this check keeps the copies in sync.
# Each entry is (relative path, skills that ship it); two groups may share a file name with different
# contents, such as the E2E and the API principles.
SHARED_FILES = [
    ("references/principles.md", ("e2e-cypress", "e2e-playwright", "e2e-selenium")),
    ("references/principles.md", ("api-cypress", "api-playwright")),
    ("references/coverage-data.md", ("coverage-report", "risk-prioritization")),
    ("references/trackers.md", ("bug-report", "test-suite-export")),
    ("scripts/render_report.py", ("perf-locust", "perf-k6")),
    ("assets/report-template.html", ("perf-locust", "perf-k6")),
    ("references/report-format.md", ("perf-locust", "perf-k6")),
    ("scripts/parse_results.py", ("test-failure-triage", "release-readiness")),
    ("references/results-schema.md", ("test-failure-triage", "release-readiness")),
]

errors = []
warnings = []


def err(path, msg):
    errors.append(f"{path.relative_to(ROOT)}: {msg}")


def warn(path, msg):
    warnings.append(f"{path.relative_to(ROOT)}: {msg}")


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        err(path, "must start with a '---' frontmatter block")
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        err(path, "frontmatter block is not closed with '---'")
        return {}, text
    meta = {}
    lines = text[4:end].splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip() or line.startswith((" ", "\t")):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            err(path, f"cannot parse frontmatter line: {line!r}")
            continue
        value = value.strip()
        if value in (">", ">-", "|", "|-"):  # YAML block scalar: gather the indented lines
            block = []
            while i < len(lines) and (not lines[i].strip() or lines[i].startswith((" ", "\t"))):
                block.append(lines[i].strip())
                i += 1
            value = (" " if value.startswith(">") else "\n").join(b for b in block if b)
        elif len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        meta[key.strip()] = value
    return meta, text[end + 5:]


def check_skill(skill_dir):
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        err(skill_dir, "missing SKILL.md")
        return
    if not (skill_dir / "README.md").is_file():
        err(skill_dir, "missing README.md (the guide for humans)")

    meta, body = frontmatter(skill_md)
    if "tools" in meta:
        err(skill_md, "'tools' is the subagent field; skills use 'allowed-tools'")
    for key in meta:
        if key not in KNOWN_KEYS and key != "tools":
            warn(skill_md, f"unknown frontmatter key '{key}'")

    name = meta.get("name", "")
    if not name:
        err(skill_md, "frontmatter needs 'name'")
    elif name != skill_dir.name:
        err(skill_md, f"name '{name}' must equal the folder name '{skill_dir.name}'")
    elif not NAME_RE.match(name) or len(name) > 64:
        err(skill_md, f"name '{name}' must be lowercase letters, digits and hyphens, at most 64 chars")

    desc = meta.get("description", "")
    if not desc:
        err(skill_md, "frontmatter needs 'description'")
    else:
        if len(desc) > MAX_DESCRIPTION:
            err(skill_md, f"description is {len(desc)} chars; the limit is {MAX_DESCRIPTION}")
        if "<" in desc or ">" in desc:
            err(skill_md, "description must not contain '<' or '>'")
        if "use when" not in desc.lower() and "use this" not in desc.lower():
            warn(skill_md, "description should say when to use the skill ('Use when ...')")

    if "argument-hint" not in meta:
        warn(skill_md, "frontmatter has no 'argument-hint'")
    tools = meta.get("allowed-tools", "")
    for risky in ("Write", "Edit", "NotebookEdit"):
        if re.search(rf"(^|[\s,\[]){risky}($|[\s,\]])", tools):
            warn(skill_md, f"allowed-tools pre-approves '{risky}'; see docs/conventions.md section 7")
    if re.search(r"(^|[\s,\[])Bash($|[\s,\]])", tools):
        warn(skill_md, "allowed-tools pre-approves bare 'Bash'; scope it, e.g. Bash(python3 ...)")

    lines = body.count("\n") + 1
    if lines > MAX_SKILL_LINES:
        err(skill_md, f"body is {lines} lines; keep it under {MAX_SKILL_LINES} and move detail to references/")

    if not re.search(r"^## Ground rules", body, re.M):
        warn(skill_md, "no '## Ground rules' section (see docs/conventions.md)")


def check_links(md):
    text = md.read_text(encoding="utf-8")
    text = re.sub(r"```.*?```", "", text, flags=re.S)  # ignore links inside code blocks
    for target in LINK_RE.findall(text):
        if re.match(r"^[a-z]+:", target) or target.startswith("#"):
            continue
        path = target.split("#", 1)[0]
        if path and not (md.parent / path).exists():
            err(md, f"broken link: {target}")


def check_shared(skills_dir, shared_files):
    for rel, owners in shared_files:
        copies = []
        for owner in owners:
            path = skills_dir / owner / rel
            if path.is_file():
                copies.append((owner, path.read_bytes()))
            else:
                err(skills_dir / owner, f"missing shared file '{rel}' (listed in SHARED_FILES)")
        if not copies:
            continue
        first, reference = copies[0]
        for owner, content in copies[1:]:
            if content != reference:
                err(
                    skills_dir / owner / rel,
                    f"differs from skills/{first}/{rel}; shared copies must be identical",
                )


def banned_terms():
    terms = []
    local = ROOT / ".banned-terms.local"
    if local.is_file():
        for line in local.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                terms.append(line)
    env = os.environ.get("QA_SKILLS_BANNED_TERMS", "")
    terms += [t.strip() for t in re.split(r"[\n,]", env) if t.strip()]
    return terms


_ignored = None


def ignored_paths():
    """Untracked paths that git ignores, as repo-relative POSIX paths (folders end with '/').

    Empty when git is missing or ROOT is not a work tree, so a copy without git is checked in full.
    Tracked files are never in the list, even when a pattern matches them."""
    global _ignored
    if _ignored is None:
        try:
            out = subprocess.run(
                ["git", "-C", str(ROOT), "ls-files", "--others", "--ignored", "--exclude-standard",
                 "--directory", "-z"],
                capture_output=True, check=True, timeout=60,
            ).stdout
            _ignored = {p for p in out.decode("utf-8", "replace").split("\0") if p}
        except (OSError, subprocess.SubprocessError):
            _ignored = set()
    return _ignored


def is_ignored(path):
    rel = path.relative_to(ROOT).as_posix()
    ignored = ignored_paths()
    if rel in ignored or rel + "/" in ignored:
        return True
    parts = rel.split("/")
    return any("/".join(parts[:i]) + "/" in ignored for i in range(1, len(parts)))


def text_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not is_ignored(Path(dirpath) / d)]
        for f in filenames:
            p = Path(dirpath) / f
            if p.name == ".banned-terms.local" or is_ignored(p):
                continue
            if p.suffix.lower() in TEXT_SUFFIXES or p.name in {"LICENSE", ".gitignore"}:
                yield p


def check_banned(terms):
    if not terms:
        return 0
    patterns = [(t, re.compile(rf"(?<![A-Za-z0-9]){re.escape(t)}(?![A-Za-z0-9])", re.I)) for t in terms]
    for p in text_files():
        try:
            content = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(content.splitlines(), start=1):
            for term, rx in patterns:
                if rx.search(line):
                    err(p, f"line {n}: banned term '{term}'")
    return len(terms)


def check_manifests(skill_names):
    plugin = ROOT / ".claude-plugin" / "plugin.json"
    market = ROOT / ".claude-plugin" / "marketplace.json"
    data = {}
    for path in (plugin, market):
        try:
            data[path.name] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            err(path, f"invalid or missing JSON: {e}")
    if len(data) == 2:
        name = data["plugin.json"].get("name")
        listed = [p.get("name") for p in data["marketplace.json"].get("plugins", [])]
        if name not in listed:
            err(market, f"does not list the plugin '{name}'")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for s in skill_names:
        if f"skills/{s}" not in readme:
            err(ROOT / "README.md", f"skill '{s}' is not linked from the skills table")


def main():
    skill_dirs = sorted(d for d in SKILLS.iterdir() if d.is_dir() and not d.name.startswith("."))
    for d in skill_dirs:
        check_skill(d)
    for md in sorted(ROOT.rglob("*.md")):
        rel = md.relative_to(ROOT)
        # test fixtures are data (some deliberately malicious); their links are not documentation
        if SKIP_DIRS.intersection(rel.parts) or rel.parts[:2] == ("tests", "fixtures") or is_ignored(md):
            continue
        check_links(md)
    check_manifests([d.name for d in skill_dirs])
    check_shared(SKILLS, SHARED_FILES)
    n_terms = check_banned(banned_terms())

    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"error:   {e}")
    skipped = len(ignored_paths())
    print(
        f"\n{len(skill_dirs)} skills checked, {n_terms} banned terms scanned: "
        f"{len(errors)} errors, {len(warnings)} warnings"
        + (f" ({skipped} git-ignored paths not checked)" if skipped else "")
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
