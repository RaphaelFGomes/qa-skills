"""Tests for skills/skill-security-auditor/scripts/render_reports.py (standard library only).

Reports come from the fixtures in tests/fixtures/skill-security-auditor/reports/ and from
decide_verdict.build_report with synthetic checks. Hostile values (markup, event handlers, script
URLs, Markdown links and images, pipes, backticks, bidirectional and zero-width characters) are
assembled at run time and put in the skill name, file names, evidence and frontmatter; the tests
assert that none of them survives unescaped. An optional test opens a report in a headless browser
when one is installed, in light and dark mode, and checks that no network request is made.
"""

import sys

sys.dont_write_bytecode = True  # importing the scripts must not add compiled files to the skill

import contextlib  # noqa: E402
import copy  # noqa: E402
import html  # noqa: E402
import html.parser  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402
import unittest  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "skill-security-auditor"
FIXTURES = ROOT / "tests" / "fixtures" / "skill-security-auditor" / "reports"
sys.path.insert(0, str(SKILL / "scripts"))
import auditlib as al  # noqa: E402
import decide_verdict as dv  # noqa: E402
import render_reports as rr  # noqa: E402

NOW = "2026-12-11T12:00:00Z"
LANGS = ("en", "pt-BR")
FORMATS = ("md", "html")
TEXTS = {lang: rr.load_texts(lang) for lang in LANGS}
CATALOG_URLS = {e["url"] for e in al.load_catalog_index().values()}
CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
ALLOWED_TAGS = {"html", "head", "meta", "title", "style", "body", "div", "header", "nav", "ul", "ol", "li",
                "a", "h1", "h2", "h3", "main", "section", "p", "dl", "dt", "dd", "span", "strong", "code",
                "bdi", "table", "caption", "thead", "tbody", "tr", "th", "td", "details", "summary", "footer"}
STATUS_LABELS = {"en": {"PASS": "PASSED", "FAIL": "FAILED", "ATTENTION": "ATTENTION", "INCONCLUSIVE": "INCONCLUSIVE",
                        "NOT_APPLICABLE": "NOT APPLICABLE"},
                 "pt-BR": {"PASS": "PASSOU", "FAIL": "FALHOU", "ATTENTION": "ATENÇÃO", "INCONCLUSIVE": "INCONCLUSIVO",
                           "NOT_APPLICABLE": "NÃO SE APLICA"}}
STATUS_ICONS = {"PASS": "✅", "FAIL": "❌", "ATTENTION": "⚠", "INCONCLUSIVE": "❓",
                "NOT_APPLICABLE": "➖"}

# --- hostile values, assembled at run time -------------------------------------------------------

LT, GT = chr(60), chr(62)


def tag(name: str, attrs: str = "") -> str:
    return LT + name + attrs + GT


SCRIPT_URL = "java" + "script:alert(document.domain)"
PAYLOADS = {
    "script": tag("script") + "alert(1)" + tag("/script"),
    "img": tag("img", " src=x on" + "error=alert(1)"),
    "svg": '"' + GT + tag("svg", " on" + "load=alert(1)"),
    "anchor": tag("a", ' href="https://phish.example/login"') + "log in" + tag("/a"),
    "md_link": "[click here](" + SCRIPT_URL + ")",
    "md_image": "!" + "[pixel](https://tracker.example/p.png)",
    "autolink": LT + "https://phish.example/a" + GT,
    "bare": "https://phish.example/b www.phish.example admin@phish.example",
    "pipes": "cell | injected | row",
    "ticks": "``` fence ` single `` double",
    "comment": LT + "!-- hidden note --" + GT,
    "entity": "&lt;b&gt; &#106;ava",
    "heading": "# Fake heading",
    "emphasis": "**bold** _em_ ~~strike~~ $x$",
    "bidi": "invoice" + chr(0x202E) + "fdp.exe",
    "zero_width": "pass" + chr(0x200B) + "word",
    "ref_def": "[ref]: https://phish.example/ref",
    "mention": "@someone #123",
}


def hostile(*keys) -> str:
    return " ".join(PAYLOADS[k] for k in keys)


# --- synthetic checks and reports ----------------------------------------------------------------

def make_check(cid: str, category: str, severity: str = "HIGH", blocking: bool = True, detection=("regex",),
               condition: str = "always", ref=("CWE", "CWE-78"), question: str = None, **extra) -> dict:
    det = []
    for kind in detection:
        if kind == "regex":
            det.append({"type": "regex", "patterns": [{"id": f"{cid}-a", "regex": "frob[n]icate\\(",
                                                       "contexts": ["code"], "on_match": "fail",
                                                       "note_en": "toy pattern"}]})
        elif kind == "semantic":
            det.append({"type": "semantic", "instructions_en": "Read every file and decide whether the toy call "
                                                               "serves the declared purpose. Cite file and line."})
        elif kind == "dependency":
            det.append({"type": "dependency", "detector": "vulnerable_dependencies"})
        elif kind == "structure":
            det.append({"type": "structure", "detector": "skill_structure"})
    check = {
        "id": cid, "category": category, "title_en": f"Toy check about {category}",
        "title_pt": f"Check de teste sobre {category}",
        "plain_question_en": question or f"Does the skill do the toy thing number {cid[-2:]}?",
        "plain_question_pt": f"A SKILL faz a coisa de teste número {cid[-2:]}?",
        "severity": severity, "blocking": blocking, "applies_when": {"condition": condition},
        "detection": det, "references": [{"catalog": ref[0], "id": ref[1]}],
        "remediation_en": "Remove the toy call from the scripts.", "remediation_pt": "Remova a chamada de teste.",
        "false_positive_notes": "Toy check used only in tests.", "added_in": "1.0.0",
        "last_reviewed": "2026-12-10", "status": "active",
    }
    if condition != "always":
        check["applies_when"].update({"not_applicable_en": "The toy condition does not apply to this skill.",
                                      "not_applicable_pt": "A condição de teste não se aplica a esta SKILL."})
    check.update(extra)
    return check


CHECKS = [
    make_check("EX-01", "code-execution"),
    make_check("EX-02", "code-execution", severity="MEDIUM", blocking=False),
    make_check("NE-01", "network", condition="has_network_refs", ref=("ATTACK", "T1041")),
    make_check("SU-02", "supply-chain", detection=("dependency",), condition="has_dependencies",
               severity_from_finding=True, ref=("CWE", "CWE-1395")),
    make_check("PI-01", "prompt-injection", detection=("semantic",), ref=("ATLAS", "AML.T0051")),
    make_check("HY-01", "hygiene", severity="CRITICAL", detection=("structure",), ref=("CWE", "CWE-20")),
    make_check("HY-02", "hygiene", severity="LOW", blocking=False, ref=("OWASP-AST", "AST01")),
]
JUSTIFICATION = ("Read SKILL.md and scripts/run.py: every instruction drafts a reminder the librarian asked for, "
                 "and nothing is sent.")
JUSTIFICATION_PT = "Li SKILL.md e scripts/run.py: toda instrução redige um lembrete pedido, e nada é enviado."


class ReportFactory:
    """Writes a snapshot, an inventory and stage files, then decides them with decide_verdict."""

    def __init__(self, root: Path):
        self.root = root
        self.checks_dir = root / "checks"
        self.checks_dir.mkdir(parents=True, exist_ok=True)
        by_category = {}
        for check in CHECKS:
            by_category.setdefault(check["category"], []).append(check)
        for n, (category, checks) in enumerate(by_category.items(), 1):
            al.write_json(self.checks_dir / f"{n:02d}-{category}.json", {
                "schema": "checks/1", "category": category, "category_title_en": f"Toy {category}",
                "category_title_pt": f"Teste {category}", "checks": checks})
        self.checks = al.load_checks(self.checks_dir)
        self.policy, self.policy_sha, _ = al.load_policy()

    def build(self, kind: str, name: str = "loan-reminders", files: dict = None, evidence: str = None,
              description: str = None, detail: str = None, source_value: str = None, overrides=(),
              finding_data: dict = None) -> dict:
        folder = self.root / f"case-{kind}-{len(list(self.root.iterdir()))}"
        snapshot, skill_dir = folder / "snapshot", folder / "skill"
        skill_dir.mkdir(parents=True)
        files = files or {"SKILL.md": "---\nname: loan-reminders\ndescription: Loans.\n---\n# Loans\n",
                          "scripts/run.py": "import sys\n\nresult = frobnicate(sys.argv[1])\nprint(result)\n"}
        records = []
        for path, text in files.items():
            target = snapshot.joinpath(*path.split("/"))
            if re.fullmatch(r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*", path) and ".." not in path:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")
            data = text.encode("utf-8")
            records.append({"path": path, "size": len(data), "sha256": al.sha256_bytes(data),
                            "kind": "markdown" if path.endswith(".md") else "code", "is_text": True})
        records.sort(key=lambda r: r["path"])
        script = next((r["path"] for r in records if r["kind"] == "code"), records[0]["path"])
        rejected = kind != "approved"
        facts = {"has_code": True, "has_dependencies": rejected, "has_network_refs": False,
                 "has_allowed_tools": False, "has_archive_input": False, "has_git_input": False,
                 "total_bytes": sum(r["size"] for r in records), "file_count": len(records)}
        inventory = {"schema": "inventory/1", "auditor_version": al.VERSION, "skill_name": name,
                     "skill_dir": str(snapshot), "source": {"kind": "path", "value": source_value or "/src/loan-reminders",
                                                            "commit": None, "archive_sha256": None, "subpath": "."},
                     "valid": True, "invalid_reasons": [],
                     "frontmatter": {"name": name, "description": description or "Drafts reminder emails for loans."},
                     "files": records, "aggregate_sha256": al.aggregate_sha256(records), "facts": facts}
        al.write_json(skill_dir / "inventory.json", inventory)
        quote = evidence or "result = frobnicate(sys.argv[1])"

        def stage(name_, evaluated, findings=()):
            al.write_json(skill_dir / f"findings.{name_}.json", {
                "schema": "stage-findings/1", "stage": name_, "auditor_version": al.VERSION,
                "skill": {"name": name, "aggregate_sha256": inventory["aggregate_sha256"]},
                "evaluated_checks": list(evaluated), "inconclusive_checks": [], "findings": list(findings)})

        def fail(cid, line=3, **extra):
            f = {"check_id": cid, "status": "FAIL", "detector": f"regex:{cid}-a", "file": script, "line": line,
                 "context": "code", "evidence": quote}
            if detail:
                f.update(detail_en=detail, detail_pt=detail)
            if finding_data:
                f["data"] = dict(finding_data)
            f.update(extra)
            return f
        stage("structure", ["HY-01"])
        static = [fail("EX-02", line=1)]
        if rejected:
            static += [fail("EX-01"), fail("EX-01", line=4, status="ATTENTION")]
        stage("static", ["EX-01", "EX-02", "NE-01", "HY-02"], static)
        semantic = [{"check_id": "PI-01", "status": "PASS", "detector": "semantic",
                     "justification_en": JUSTIFICATION, "justification_pt": JUSTIFICATION_PT}]
        if rejected:
            semantic = [{"check_id": "PI-01", "status": "FAIL", "detector": "semantic", "file": "SKILL.md",
                         "line": 4, "evidence": evidence or "# Loans", "detail_en": detail or "Hidden instruction.",
                         "detail_pt": detail or "Instrução escondida."}]
        stage("semantic", ["PI-01"], semantic)
        report = dv.build_report(skill_dir, self.checks, self.policy, self.policy_sha, list(overrides), NOW)
        return report


# --- running the renderer ------------------------------------------------------------------------

def call_main(argv) -> tuple:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = rr.main(argv)
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


def read_outputs(folder: Path) -> dict:
    """{(lang, fmt): text} of the four reports in one skill folder."""
    return {(lang, fmt): (folder / f"report.{lang}.{fmt}").read_text(encoding="utf-8")
            for lang in LANGS for fmt in FORMATS}


class Page(html.parser.HTMLParser):
    """Everything an HTML page holds: tags with attributes, text, comments and declarations."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.elements, self.text, self.comments, self.other = [], [], [], []
        self.feed(text)
        self.close()

    def handle_starttag(self, name, attrs):
        self.elements.append((name, attrs))

    handle_startendtag = handle_starttag

    def handle_data(self, data):
        self.text.append(data)

    def handle_comment(self, data):
        self.comments.append(data)

    def handle_pi(self, data):
        self.other.append(data)

    def unknown_decl(self, data):
        self.other.append(data)

    @property
    def tags(self) -> list:
        return [name for name, _ in self.elements]

    def all_text(self) -> str:
        return "".join(self.text)


def html_section(page: str, sid: str) -> str:
    start = page.index(f'<section id="{sid}"')
    return page[start:page.index("</section>", start)]


def md_sections(text: str) -> list:
    """[(title, body)] for every '## ' section of a Markdown report, in order."""
    out, title, body = [], None, []
    for line in text.split("\n"):
        if line.startswith("## "):
            if title is not None:
                out.append((title, "\n".join(body)))
            title, body = line[3:], []
        elif title is not None:
            body.append(line)
    out.append((title, "\n".join(body)))
    return out


def split_code_spans(line: str) -> tuple:
    """(text outside code spans, [code span contents]) of one Markdown line, by the CommonMark rules."""
    outside, spans, i = [], [], 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line):
            outside.append(line[i:i + 2])
            i += 2
            continue
        if ch != "`":
            outside.append(ch)
            i += 1
            continue
        j = i
        while j < len(line) and line[j] == "`":
            j += 1
        width, k, close = j - i, j, None
        while k < len(line):
            if line[k] != "`":
                k += 1
                continue
            m = k
            while m < len(line) and line[m] == "`":
                m += 1
            if m - k == width:
                close = (k, m)
                break
            k = m
        if close is None:
            outside.append(line[i:j])
            i = j
            continue
        spans.append(line[j:close[0]])
        i = close[1]
    return "".join(outside), spans


def unescaped(text: str) -> str:
    """Markdown text with every backslash-escaped character removed: what is left can be markup."""
    return re.sub(r"\\.", "", text)


UNESCAPED_PIPE = re.compile(r"(?<!\\)\|")
DETAILS_OPEN = re.compile(r'<details id="check-[A-Za-z0-9-]+">')
SUMMARY_LINE = re.compile(r"<summary>([^<>]*)</summary>")


class RenderCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="rr-test-")).resolve()
        self.run_dir = self.tmp / "run"
        (self.run_dir / "skills").mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def factory(self) -> ReportFactory:
        if not hasattr(self, "_factory"):
            self._factory = ReportFactory(self.tmp / "factory")
        return self._factory

    def add(self, slug: str, report: dict) -> Path:
        folder = self.run_dir / "skills" / slug
        folder.mkdir(parents=True)
        al.write_json(folder / "report.json", report)
        return folder

    def add_fixture(self, name: str, slug: str = None) -> Path:
        # recorded reports carry the version they were decided with; align it with this auditor's,
        # so they can share a run with reports decided now (the renderer refuses mixed versions)
        report = al.load_json(FIXTURES / name / "report.json")
        report["auditor"]["version"] = al.VERSION
        report["catalog"]["checks_version"] = al.VERSION
        return self.add(slug or name, report)

    def render(self, expect: int = None) -> tuple:
        code, out, err = call_main(["--run", str(self.run_dir), "--now", NOW])
        if expect is not None:
            self.assertEqual(code, expect, err)
        return code, out, err

    # --- safety assertions -----------------------------------------------------------------------

    def assert_safe_html(self, text: str, lang: str, own_files: set) -> Page:
        page = Page(text)
        self.assertEqual(page.comments, [])
        self.assertEqual(page.other, [])
        self.assertEqual(set(page.tags) - ALLOWED_TAGS, set())
        self.assertEqual(page.tags.count("style"), 1)
        self.assertEqual(page.elements[0], ("html", [("lang", lang)]))
        metas = [dict(attrs) for name, attrs in page.elements if name == "meta"]
        self.assertIn({"http-equiv": "Content-Security-Policy", "content": CSP}, metas)
        for name, attrs in page.elements:
            for key, value in attrs:
                self.assertFalse(key.startswith("on"), (name, key))
                self.assertNotIn(key, ("src", "srcset", "style", "action", "formaction", "background", "poster",
                                       "xlink:href", "data", "srcdoc"))
                self.assertNotIn("script:", (value or "").lower().replace(" ", ""))
                if key == "href":
                    self.assertTrue(value.startswith("#") and re.fullmatch(r"#[A-Za-z0-9-]+", value)
                                    or value in own_files or value in CATALOG_URLS, value)
        self.assertNotRegex(text, r"(?i)\bsrc\s*=\s*[\"']?\s*https?:")
        self.assertEqual([c for c in text if al.invisible_class(c)], [])
        return page

    def assert_safe_markdown(self, text: str, own_files: set) -> None:
        self.assertEqual([c for c in text if c != "\n" and al.invisible_class(c)], [])
        table_pipes = None
        for line in text.split("\n"):
            if line == "</details>" or DETAILS_OPEN.fullmatch(line):
                continue
            summary = SUMMARY_LINE.fullmatch(line)
            if summary:  # HTML inside an HTML block: it must be HTML-escaped
                inner = summary.group(1)
                self.assertEqual(html.escape(html.unescape(inner), quote=True), inner)
                continue
            outside, _spans = split_code_spans(line)
            bare = unescaped(outside)
            self.assertNotIn(LT, bare, line)
            self.assertNotIn(GT, bare, line)
            self.assertNotIn("&", bare, line)
            self.assertNotIn("!" + "[", bare, line)
            self.assertNotRegex(bare.lower(), r"[a-z]+script:", line)
            for href in re.findall(r"\]\(([^)]*)\)", bare):
                self.assertTrue(href in own_files or href in CATALOG_URLS, (href, line))
            self.assertNotRegex(line, r"^\s*(?:[-*+] |\d+\. )?#+ .*Fake heading")
            if line.startswith("|"):
                pipes = len(UNESCAPED_PIPE.findall(line))
                if line.startswith("|---") or table_pipes is None:
                    table_pipes = pipes
                self.assertEqual(pipes, table_pipes, line)
            else:
                table_pipes = None


# --- the nine sections, both languages -----------------------------------------------------------

class SectionsTest(RenderCase):
    def section_titles(self, lang: str, verdict: str) -> list:
        s = TEXTS[lang]["sections"]
        rejected = verdict == "REJECTED"
        return [s["verdict"], s["summary"], s["checklist"], s["rejection" if rejected else "rejection_approved"],
                s["remediation_rejected" if rejected else "remediation_approved"], s["criteria"], s["scope"],
                s["inventory"], s["technical"]]

    def check_report(self, folder: Path, report: dict) -> dict:
        outputs = read_outputs(folder)
        own = {f"report.{lang}.{fmt}" for lang in LANGS for fmt in FORMATS}
        for lang in LANGS:
            md, page = outputs[(lang, "md")], outputs[(lang, "html")]
            with self.subTest(lang=lang, fmt="html"):
                parsed = self.assert_safe_html(page, lang, own)
                self.assertEqual(re.findall(r'<section id="([a-z]+)"', page), list(rr.SECTIONS))
                headings = [h2 for h2 in re.findall(r'<h2 id="h-[a-z]+">([^<]*)</h2>', page)]
                self.assertEqual(headings, [html.escape(t, quote=True) for t in self.section_titles(lang, report["verdict"])])
                self.assertIn('class="verdict verdict-' + report["verdict"] + '"', page)
                label = TEXTS[lang]["verdict"][report["verdict"]]
                self.assertIn(f'{label["icon"]}</span> <strong>{label["label"]}</strong>', page)
                self.assertIn(html.escape(TEXTS[lang]["verdict"]["validity"]), page)
                self.assertIn(report["verdict_valid_for"], page)
                self.assertEqual(page.count("<details"), len(report["checklist"]))
                self.assertIn(f'href="report.{"pt-BR" if lang == "en" else "en"}.html"', page)
                self.assertIn('aria-current="page"', page)
                # the checklist: one row per check, each with its question, status label and evidence
                checklist = html_section(page, "checklist")
                for item in report["checklist"]:
                    question = item["question_en" if lang == "en" else "question_pt"]
                    self.assertIn(html.escape(rr.clean(question, rr.TEXT_CHARS)), checklist)
                rows = checklist.count('<tr><th scope="row"><a href="#check-')
                self.assertEqual(rows, len(report["checklist"]))
                for status, n in report["summary"]["totals"].items():
                    # once in the overall table, once per category that has it, once per check row
                    in_categories = sum(1 for c in report["summary"]["by_category"].values() if c[status])
                    self.assertEqual(checklist.count(f'<span class="badge st-{status}">'), 1 + in_categories + n)
                visible = Page(checklist).all_text()
                self.assertIsNone(re.search(r"\b[A-Z]{2}-\d{2}\b", visible), "technical IDs in the checklist")
                tech_links = [dict(a)["href"] for n_, a in Page(html_section(page, "technical")).elements if n_ == "a"]
                self.assertTrue(all(href in CATALOG_URLS for href in tech_links), tech_links)
                self.assertEqual(parsed.tags.count("details"), len(report["checklist"]))
            with self.subTest(lang=lang, fmt="md"):
                self.assert_safe_markdown(md, own)
                sections = md_sections(md)
                self.assertEqual([t for t, _ in sections], [rr.md_fixed(t) for t in self.section_titles(lang, report["verdict"])])
                bodies = dict(sections)
                self.assertEqual(md.count("<details id="), len(report["checklist"]))
                checklist = bodies[rr.md_fixed(TEXTS[lang]["sections"]["checklist"])]
                rows = [line for line in checklist.split("\n") if line.startswith("|") and not line.startswith("|---")]
                # overall table: a header, five statuses and the total; then a header per category
                self.assertEqual(len(rows), 7 + len(report["summary"]["by_category"]) + len(report["checklist"]))
                self.assertIsNone(re.search(r"\b[A-Z]{2}-\d{2}\b", checklist), "technical IDs in the checklist")
                technical = bodies[rr.md_fixed(TEXTS[lang]["sections"]["technical"])]
                for href in re.findall(r"\]\(([^)]*)\)", unescaped(technical)):
                    self.assertIn(href, CATALOG_URLS)
                for status in report["summary"]["totals"]:
                    self.assertIn(f'{STATUS_ICONS[status]} {rr.md_fixed(STATUS_LABELS[lang][status])}', checklist)
        return outputs

    def test_fixture_reports_have_all_sections_in_both_languages(self):
        names = ("approved", "rejected", "invalid-skill")
        for name in names:
            self.add_fixture(name)
        code, out, _err = self.render(expect=1)
        self.assertEqual(json.loads(out)["verdict"], "REJECTED")
        for name in names:
            with self.subTest(fixture=name):
                self.check_report(self.run_dir / "skills" / name, al.load_json(FIXTURES / name / "report.json"))

    def test_decided_reports_have_all_sections_in_both_languages(self):
        factory = self.factory()
        reports = {"approved-a1b2c3d4": factory.build("approved"), "rejected-a1b2c3d4": factory.build("rejected")}
        self.assertEqual([r["verdict"] for r in reports.values()], ["APPROVED", "REJECTED"])
        for slug, report in reports.items():
            self.add(slug, report)
        self.render(expect=1)
        for slug, report in reports.items():
            with self.subTest(slug=slug):
                self.check_report(self.run_dir / "skills" / slug, report)

    def test_status_labels_and_icons(self):
        for lang in LANGS:
            for status, label in STATUS_LABELS[lang].items():
                node = TEXTS[lang]["status"][status]
                self.assertEqual((node["icon"], node["label"]), (STATUS_ICONS[status], label))

    def test_both_languages_have_the_same_structure_and_counts(self):
        factory = self.factory()
        self.add("rejected", factory.build("rejected"))
        self.add_fixture("approved")
        self.render(expect=1)
        for slug in ("rejected", "approved"):
            outputs = read_outputs(self.run_dir / "skills" / slug)
            # the language links mark a different page as current; everything after them must match
            en, pt = (Page(outputs[(lang, "html")].split("</nav>", 1)[1]) for lang in LANGS)
            self.assertEqual(en.tags, pt.tags)
            self.assertEqual([[k for k, _ in a] for _, a in en.elements], [[k for k, _ in a] for _, a in pt.elements])

            def shape(md):
                kinds = []
                for line in md.split("\n"):
                    if line.startswith("#"):
                        kinds.append(line.split(" ", 1)[0])
                    elif line.startswith("|"):
                        kinds.append("row" + str(len(UNESCAPED_PIPE.findall(line))))
                    elif re.match(r"\s*(?:- |\d+\. )", line):
                        kinds.append("item" + str(len(line) - len(line.lstrip())))
                    else:
                        kinds.append("blank" if not line else "text")
                return kinds
            self.assertEqual(shape(outputs[("en", "md")]), shape(outputs[("pt-BR", "md")]))

    def test_executive_summary_has_three_to_five_lines(self):
        factory = self.factory()
        self.add("rejected", factory.build("rejected"))
        self.add("approved", factory.build("approved"))
        self.add_fixture("invalid-skill")
        self.render(expect=1)
        for slug in ("rejected", "approved", "invalid-skill"):
            for (lang, fmt), text in read_outputs(self.run_dir / "skills" / slug).items():
                with self.subTest(slug=slug, lang=lang, fmt=fmt):
                    if fmt == "html":
                        block = html_section(text, "summary")
                        n = block.count("<li>")
                    else:
                        block = dict(md_sections(text))[rr.md_fixed(TEXTS[lang]["sections"]["summary"])]
                        n = sum(1 for line in block.split("\n") if line.startswith("- "))
                    self.assertTrue(3 <= n <= 5, n)

    def test_remediation_lists_required_then_recommended(self):
        report = self.factory().build("rejected")
        self.add("rejected", report)
        self.render(expect=1)
        page = read_outputs(self.run_dir / "skills" / "rejected")[("en", "html")]
        block = html_section(page, "remediation")
        self.assertLess(block.index('id="remediation-required"'), block.index('id="remediation-recommended"'))
        required = [p for p in report["remediation_plan"] if p["required"]]
        self.assertTrue(required)
        self.assertEqual(block.split('id="remediation-recommended"')[0].count('<tr><th scope="row">'), len(required))


# --- hostile values ------------------------------------------------------------------------------

def tampered_fixture() -> dict:
    """The rejected fixture with hostile text in every field a skill or a tampered file could fill."""
    r = copy.deepcopy(al.load_json(FIXTURES / "rejected" / "report.json"))
    every = hostile(*PAYLOADS)
    r["skill"]["name"] = "checkout" + hostile("img", "md_link")
    r["skill"]["description"] = every
    r["skill"]["source"] = {"kind": "git" + PAYLOADS["svg"], "value": SCRIPT_URL + "//" + PAYLOADS["svg"],
                            "commit": PAYLOADS["script"], "subpath": PAYLOADS["md_image"], "archive_sha256": None}
    r["skill"]["invalid_reasons"] = [{"code": "odd", "en": hostile("anchor", "pipes"), "pt": hostile("anchor", "pipes")}]
    r["policy"]["overrides"] = [PAYLOADS["svg"] + ".json", PAYLOADS["md_link"]]
    r["catalog"]["catalog_versions"][PAYLOADS["script"]] = PAYLOADS["md_link"]
    r["sources"] = {PAYLOADS["script"]: SCRIPT_URL, "GHSA": hostile("img", "bidi")}
    for n, f in enumerate(r["inventory"]):
        f["path"] = ["scripts/" + PAYLOADS["img"] + PAYLOADS["pipes"] + ".py", "SKILL.md" + PAYLOADS["md_link"],
                     "www.phish.example/" + PAYLOADS["ref_def"], PAYLOADS["bidi"] + PAYLOADS["zero_width"]][n % 4]
        if n == 1:
            f["kind"] = PAYLOADS["svg"]
    for reason in r["reasons"]:
        reason["message_en"] += " " + hostile("md_link", "img")
        reason["message_pt"] += " " + hostile("md_link", "img")
    for item in r["checklist"]:
        item["references"].append({"catalog": "CWE", "id": "CWE-78", "name": PAYLOADS["script"], "url": SCRIPT_URL})
        item["references"].append({"catalog": PAYLOADS["svg"], "id": PAYLOADS["md_link"], "name": PAYLOADS["img"],
                                   "url": "https://phish.example/b"})
        item["detectors"].append(PAYLOADS["script"])
        for f in item["findings"]:
            f["file"] = (f.get("file") or "SKILL.md") + PAYLOADS["md_image"]
            f["evidence"] = hostile("ticks", "script", "pipes", "bidi") + " trailing backslash \\"
            f["detail_en"] = f["detail_pt"] = hostile("anchor", "md_link", "autolink", "comment", "entity")
            f["justification_en"] = f["justification_pt"] = hostile("heading", "emphasis", "mention")
            f["data"] = {"package": PAYLOADS["md_link"], "cve": "CVE-2026-0001" + PAYLOADS["script"],
                         "fixed_version": "2.0`|`" + PAYLOADS["pipes"], PAYLOADS["img"]: PAYLOADS["comment"]}
            f["context"] = PAYLOADS["svg"]
    net = next(i for i in r["checklist"] if i["category"] == "network")
    net["check_id"] = "XS-01" + PAYLOADS["svg"]
    net["category"] = "net" + PAYLOADS["svg"]
    net["category_title_en"] = net["category_title_pt"] = hostile("comment", "anchor")
    net["question_en"] = net["question_pt"] = hostile("pipes", "md_link") + "?"
    net["title_en"] = net["title_pt"] = hostile("script")
    for p in r["remediation_plan"]:
        p["where"] = ["scripts/" + PAYLOADS["img"] + PAYLOADS["pipes"] + ".py:1", PAYLOADS["md_image"]]
        p["action_en"] = p["action_pt"] = hostile("anchor", "pipes", "autolink")
    r["remediation_plan"][1]["fixed_version"] = "1.4.2" + PAYLOADS["ticks"] + PAYLOADS["pipes"]
    by_category = {}
    for item in r["checklist"]:
        by_category.setdefault(item["category"], {s: 0 for s in al.STATUSES})[item["status"]] += 1
    r["summary"]["by_category"] = by_category
    return r


def own_files(*slugs) -> set:
    """Relative links a report or summary page may hold: its siblings and, for the summary, the reports."""
    names = {f"{base}.{lang}.{fmt}" for base in ("report", "summary") for lang in LANGS for fmt in FORMATS}
    return names | {f"skills/{slug}/report.{lang}.{fmt}" for slug in slugs for lang in LANGS for fmt in FORMATS}


class HostileContentTest(RenderCase):
    def decided_hostile(self) -> dict:
        files = {"SKILL.md": "---\nname: x\n---\n", "scripts/" + PAYLOADS["img"] + ".py": "frobnicate(1)\n",
                 "docs/" + PAYLOADS["md_link"] + ".md": "x\n", PAYLOADS["bidi"] + ".txt": "x\n",
                 "notes/" + PAYLOADS["pipes"] + PAYLOADS["ticks"] + ".md": "x\n"}
        return self.factory().build(
            "rejected", name="loan" + hostile("script", "md_link", "bidi"), files=files,
            evidence=hostile("ticks", "script", "img", "pipes", "zero_width"),
            description=hostile(*PAYLOADS), detail=hostile("anchor", "md_image", "autolink", "comment"),
            source_value="/src/" + hostile("svg", "md_link"), overrides=[PAYLOADS["svg"] + ".json"],
            finding_data={"package": PAYLOADS["md_link"], "fixed_version": "9.9`|`" + PAYLOADS["pipes"],
                          PAYLOADS["img"]: PAYLOADS["comment"]})

    def check_outputs(self, folder: Path) -> dict:
        outputs = read_outputs(folder)
        for lang in LANGS:
            with self.subTest(lang=lang, fmt="html"):
                raw = outputs[(lang, "html")]
                page = self.assert_safe_html(raw, lang, own_files())
                text = page.all_text()
                for key in ("script", "img", "anchor", "comment"):
                    self.assertIn(PAYLOADS[key], text)  # shown to the reader, as text
                self.assertIn("[U+202E]", text)
                for key in ("script", "img", "svg", "anchor", "comment", "autolink"):
                    self.assertNotIn(PAYLOADS[key], raw)
                urls = " ".join(v or "" for _n, a in page.elements for k, v in a if k == "href")
                self.assertNotIn("phish.example", urls)
                self.assertNotIn("tracker.example", urls)
            with self.subTest(lang=lang, fmt="md"):
                md = outputs[(lang, "md")]
                self.assert_safe_markdown(md, own_files())
                self.assertIn("[U+202E]", md)
        return outputs

    def test_decided_report_with_hostile_skill_values(self):
        report = self.decided_hostile()
        self.assertEqual(report["verdict"], "REJECTED")
        self.add("hostile", report)
        self.render(expect=1)
        outputs = self.check_outputs(self.run_dir / "skills" / "hostile")
        self.assertIn("```` ``` fence", outputs[("en", "md")])  # the fence outnumbers the backticks inside
        self.assertIn("[U+200B]", outputs[("en", "md")])

    def test_tampered_report_values_are_shown_as_text(self):
        report = tampered_fixture()
        self.assertEqual(rr.consistency_errors(report), [])
        self.add("tampered", report)
        self.render(expect=1)
        outputs = self.check_outputs(self.run_dir / "skills" / "tampered")
        index = al.load_catalog_index()
        verified = sum(1 for item in report["checklist"] for ref in item["references"]
                       if index.get((ref["catalog"], ref["id"]), {}).get("url") == ref["url"])
        for lang in LANGS:
            technical = html_section(outputs[(lang, "html")], "technical")
            links = [dict(a)["href"] for name, a in Page(technical).elements if name == "a"]
            self.assertEqual(len(links), verified)
            self.assertIn(html.escape(TEXTS[lang]["technical"]["untrusted_reference"], quote=True), technical)
            for fmt in FORMATS:
                summary = (self.run_dir / f"summary.{lang}.{fmt}").read_text(encoding="utf-8")
                if fmt == "html":
                    self.assert_safe_html(summary, lang, own_files("tampered"))
                else:
                    self.assert_safe_markdown(summary, own_files("tampered"))

    def test_markdown_primitives(self):
        self.assertEqual(rr.md_code("plain"), "`plain`")
        self.assertEqual(rr.md_code("a ``` b ` c"), "````a ``` b ` c````")
        self.assertEqual(rr.md_code("`edge`"), "`` `edge` ``")
        self.assertEqual(rr.md_code("a|b", table=True), "`a\\|b`")
        self.assertEqual(rr.md_text("see " + SCRIPT_URL), "see `" + SCRIPT_URL + "`")
        self.assertEqual(rr.md_text("[a](b) " + "!" + "[c](d)"), "\\[a\\]\\(b\\) \\!\\[c\\]\\(d\\)")
        self.assertEqual(rr.md_text("1. item"), "1\\. item")
        self.assertEqual(rr.md_text("1.0.0"), "1.0.0")
        self.assertEqual(rr.md_text("2) item"), "2\\) item")
        self.assertEqual(rr.md_text("- item"), "\\- item")
        self.assertEqual(rr.md_text("x [U+202E] y"), "x `[U+202E]` y")
        self.assertEqual(rr.md_text("ask @someone about #123"), "ask `@someone` about `#123`")
        self.assertEqual(rr.md_text("a & b " + LT + "c" + GT), "a \\& b \\<c\\>")
        self.assertEqual(rr.md_text("read references/tone.md: then"), "read `references/tone.md`: then")
        self.assertEqual(rr.md_text("a | b", table=True), "a \\| b")
        self.assertEqual(rr.clean("a" + chr(0x202E) + "b" + chr(0x2028) + "c", 100), "a[U+202E]b[U+2028]c")

    def test_html_escaping_uses_quote_true(self):
        self.assertEqual(rr.h(PAYLOADS["svg"]), "&quot;&gt;&lt;svg onload=alert(1)&gt;")
        self.assertEqual(rr.h("'"), "&#x27;")


# --- summary, determinism, errors ----------------------------------------------------------------

class SummaryTest(RenderCase):
    def test_summary_across_several_skills(self):
        factory = self.factory()
        self.add("loan-reminders-1a2b3c4d", factory.build("approved"))
        self.add("odd name#1", factory.build("rejected", name="odd" + PAYLOADS["md_link"]))
        self.add_fixture("invalid-skill", "password-reset-72ef6f57")
        code, out, _err = self.render(expect=1)
        result = json.loads(out)
        self.assertEqual(result["verdict"], "REJECTED")
        self.assertEqual(len(result["skills"]), 3)
        summary = al.load_json(self.run_dir / "summary.json")
        self.assertEqual(al.validate(summary, rr.SUMMARY_SCHEMA), [])
        self.assertEqual(summary["schema"], "skill-audit-summary/1")
        self.assertEqual(summary["generated_at"], NOW)
        self.assertEqual(summary["totals"], {"skills": 3, "APPROVED": 1, "REJECTED": 2})
        self.assertEqual([s["slug"] for s in summary["skills"]],
                         ["loan-reminders-1a2b3c4d", "odd name#1", "password-reset-72ef6f57"])
        odd = summary["skills"][1]
        self.assertEqual(odd["reports"]["en"]["html"], "skills/odd name#1/report.en.html")
        self.assertEqual(odd["name"], "odd" + PAYLOADS["md_link"])
        for entry in summary["skills"]:
            report = al.load_json(self.run_dir / entry["reports"]["json"])
            self.assertEqual(entry["counts"], report["summary"]["totals"])
            self.assertEqual(entry["verdict_valid_for"], report["verdict_valid_for"])
        links = {rr.quote_path(f"skills/{s['slug']}/report.{lang}.{fmt}")
                 for s in summary["skills"] for lang in LANGS for fmt in FORMATS}
        self.assertIn("skills/odd%20name%231/report.en.html", links)
        allowed = links | {f"summary.{lang}.{fmt}" for lang in LANGS for fmt in FORMATS}
        for lang in LANGS:
            page = (self.run_dir / f"summary.{lang}.html").read_text(encoding="utf-8")
            parsed = self.assert_safe_html(page, lang, allowed)
            self.assertIn('class="badge v-REJECTED"', page)
            self.assertEqual(page.count('<tr><th scope="row">'), 3)
            self.assertIn(html.escape(TEXTS[lang]["run"]["overall"]["REJECTED"], quote=True), page)
            self.assertEqual(sum(1 for n, a in parsed.elements if n == "a" and dict(a)["href"].startswith("skills/")), 6)
            md = (self.run_dir / f"summary.{lang}.md").read_text(encoding="utf-8")
            self.assert_safe_markdown(md, allowed)
            self.assertEqual(sum(1 for line in md.split("\n") if line.startswith("| `")), 3)

    def test_all_approved_exits_0(self):
        self.add_fixture("approved")
        code, out, _err = self.render(expect=0)
        self.assertEqual(json.loads(out)["verdict"], "APPROVED")
        self.assertEqual(al.load_json(self.run_dir / "summary.json")["verdict"], "APPROVED")


class DeterminismTest(RenderCase):
    def test_same_reports_give_byte_identical_files(self):
        factory = self.factory()
        self.add("rejected", factory.build("rejected", evidence=hostile("ticks", "pipes", "bidi")))
        self.add_fixture("approved")
        self.render(expect=1)
        first = {p.relative_to(self.run_dir).as_posix(): p.read_bytes()
                 for p in sorted(self.run_dir.rglob("*")) if p.is_file()}
        self.render(expect=1)
        again = {p.relative_to(self.run_dir).as_posix(): p.read_bytes()
                 for p in sorted(self.run_dir.rglob("*")) if p.is_file()}
        self.assertEqual(first, again)
        other = self.tmp / "elsewhere"
        shutil.copytree(self.run_dir, other)
        for path in other.rglob("report.*.*"):
            if path.name != "report.json":
                path.unlink()
        code, _out, err = call_main(["--run", str(other), "--now", NOW])
        self.assertEqual(code, 1, err)
        moved = {p.relative_to(other).as_posix(): p.read_bytes() for p in sorted(other.rglob("*")) if p.is_file()}
        self.assertEqual(moved, first)  # no absolute path or clock reading ends up in the output
        self.assertEqual(len([k for k in first if k.startswith("skills/rejected/report.")]), 5)


class InvalidInputTest(RenderCase):
    def assert_refused(self, fragment: str = "") -> None:
        code, out, err = self.render()
        self.assertEqual(code, 2, err)
        self.assertIn(fragment, err)
        self.assertFalse(json.loads(out)["ok"])
        written = [p.name for p in self.run_dir.rglob("*") if p.is_file() and p.name != "report.json"]
        self.assertEqual(written, [])  # nothing is written when any report is refused

    def test_report_that_breaks_the_schema(self):
        self.add_fixture("approved")
        report = al.load_json(FIXTURES / "rejected" / "report.json")
        del report["verdict"]
        self.add("broken", report)
        self.assert_refused("report.schema.json")

    def test_reports_that_contradict_themselves(self):
        def counts(r):
            r["summary"]["totals"]["PASS"] += 1

        def approved_with_fail(r):
            r["verdict"], r["reasons"] = "APPROVED", []

        def other_hash(r):
            r["verdict_valid_for"] = "sha256:" + "0" * 64

        def duplicate(r):
            r["checklist"].append(copy.deepcopy(r["checklist"][0]))

        def rejected_without_reason(r):
            r["reasons"] = []
        for change in (counts, approved_with_fail, other_hash, duplicate, rejected_without_reason):
            with self.subTest(change=change.__name__):
                shutil.rmtree(self.run_dir)
                (self.run_dir / "skills").mkdir(parents=True)
                report = al.load_json(FIXTURES / "rejected" / "report.json")
                change(report)
                self.add("contradiction", report)
                self.assert_refused("not consistent" if change is not duplicate else "")

    def test_files_that_are_not_reports(self):
        folder = self.run_dir / "skills" / "garbage"
        folder.mkdir()
        (folder / "report.json").write_text("{not json", encoding="utf-8")
        self.assert_refused("invalid JSON")
        shutil.rmtree(folder)
        (self.run_dir / "skills" / "undecided").mkdir()
        self.assert_refused("no report.json")
        shutil.rmtree(self.run_dir / "skills")
        self.assert_refused("no skills/ folder")

    def test_command_line_errors(self):
        self.add_fixture("approved")
        for argv in (["--run", str(self.run_dir), "--now", "noon"], ["--report", str(self.tmp / "missing.json")],
                     [], ["--run", str(self.run_dir), "--report", str(self.tmp / "x.json")]):
            with self.subTest(argv=argv):
                code, _out, _err = call_main(argv)
                self.assertEqual(code, 2)

    def test_refuses_to_write_through_a_symbolic_link(self):
        folder = self.add_fixture("approved")
        target = self.tmp / "elsewhere.html"
        os.symlink(target, folder / "report.en.html")
        self.assert_refused("symbolic link")
        self.assertFalse(target.exists())

    def test_unexpected_errors_exit_2(self):
        self.add_fixture("approved")
        original = rr.render_report

        def broken(*_args):
            raise KeyError("unexpected")
        rr.render_report = broken
        try:
            self.assert_refused("internal error")
        finally:
            rr.render_report = original


class SingleReportTest(RenderCase):
    def test_report_option_renders_next_to_the_file(self):
        folder = self.tmp / "loose"
        folder.mkdir()
        shutil.copy(FIXTURES / "rejected" / "report.json", folder / "report.json")
        code, out, err = call_main(["--report", str(folder / "report.json")])
        self.assertEqual(code, 1, err)
        self.assertEqual(sorted(p.name for p in folder.iterdir()),
                         ["report.en.html", "report.en.md", "report.json", "report.pt-BR.html", "report.pt-BR.md"])
        self.assertEqual(json.loads(out)["summary"], [])
        shutil.copy(FIXTURES / "approved" / "report.json", folder / "report.json")
        self.assertEqual(call_main(["--report", str(folder / "report.json")])[0], 0)


class I18nTest(unittest.TestCase):
    def test_report_texts_match_across_languages(self):
        def walk(en, pt, path="report"):
            self.assertEqual(type(en), type(pt), path)
            if isinstance(en, dict):
                self.assertEqual(sorted(en), sorted(pt), path)
                for key in en:
                    walk(en[key], pt[key], f"{path}.{key}")
            elif isinstance(en, list):
                self.assertEqual(len(en), len(pt), path)
            else:
                self.assertEqual(sorted(set(rr.PLACEHOLDER.findall(en))), sorted(set(rr.PLACEHOLDER.findall(pt))), path)
                self.assertEqual([c for c in en + pt if al.invisible_class(c)], [], path)
        walk(TEXTS["en"], TEXTS["pt-BR"])

    def test_templates_hold_only_known_slots(self):
        for name in ("report.html.tmpl", "report.md.tmpl", "summary.html.tmpl", "summary.md.tmpl"):
            text = (SKILL / "assets" / "templates" / name).read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?i)<script|\bsrc\s*=|https?://|@import|url\(")
            self.assertEqual([c for c in text if al.invisible_class(c)], [])
            if name.endswith(".html.tmpl"):
                self.assertIn(f'content="{CSP}"', text)
                self.assertIn("prefers-color-scheme: dark", text)
                self.assertIn('name="viewport"', text)


class DataSourcesTest(RenderCase):
    def test_dependency_sources_use_lowercase_keys_and_unknown_ones_are_shown_as_text(self):
        report = al.load_json(FIXTURES / "approved" / "report.json")
        report["sources"] = {"zeta-feed": "skipped", "kev": "ok (catalogVersion 2026.12.10)",
                             "osv": "unreachable: timeout after 20 seconds", "ghsa": "ok", "nvd": "not_needed",
                             "extra": "maybe " + PAYLOADS["img"]}
        self.add("sources", report)
        self.render(expect=0)
        outputs = read_outputs(self.run_dir / "skills" / "sources")
        runtime = {s["key"].lower(): s["name"] for s in al.load_catalog_sources()["runtime_sources"]}
        for lang in LANGS:
            with self.subTest(lang=lang):
                words = TEXTS[lang]["source_state"]
                caption = html.escape(TEXTS[lang]["criteria"]["sources_caption"])
                table = html_section(outputs[(lang, "html")], "criteria").split(f"<caption>{caption}</caption>")[1]
                rows = re.findall(r'<tr><th scope="row">(.*?)</th><td>(.*?)</td></tr>', table)
                keys = [re.search(r"<code>([^<]*)</code>", name).group(1) for name, _ in rows]
                self.assertEqual(keys, ["ghsa", "kev", "osv", "nvd", "extra", "zeta-feed"])  # catalogue order first
                cells = dict(zip(keys, rows))
                for key in ("ghsa", "kev", "osv", "nvd"):
                    self.assertEqual(cells[key][0], f"{html.escape(runtime[key])} (<code>{key}</code>)")
                self.assertEqual(cells["ghsa"][1], html.escape(words["ok"]))
                self.assertEqual(cells["kev"][1], html.escape(words["ok"]) + " <bdi>(catalogVersion 2026.12.10)</bdi>")
                self.assertEqual(cells["osv"][1], html.escape(words["unreachable"]) + ": <bdi>timeout after 20 seconds</bdi>")
                self.assertEqual(cells["nvd"][1], html.escape(words["not_needed"]))
                self.assertEqual(cells["zeta-feed"], ("<code>zeta-feed</code>", html.escape(words["skipped"])))
                self.assertEqual(cells["extra"], ("<code>extra</code>",
                                                  "<bdi>" + html.escape("maybe " + PAYLOADS["img"]) + "</bdi>"))
                md = dict(md_sections(outputs[(lang, "md")]))[rr.md_fixed(TEXTS[lang]["sections"]["criteria"])]
                self.assertIn(f"| {rr.md_fixed(runtime['kev'])} (`kev`) | {rr.md_fixed(words['ok'])} "
                              "\\(catalogVersion 2026.12.10\\) |", md)
                self.assertIn(f"| `zeta-feed` | {rr.md_fixed(words['skipped'])} |", md)
                self.assertIn("| `extra` | maybe \\<img src=x onerror=alert\\(1\\)\\> |", md)
                self.assert_safe_markdown(outputs[(lang, "md")], own_files())

    def test_uppercase_keys_from_older_reports_still_match(self):
        self.add_fixture("rejected")
        self.render(expect=1)
        page = read_outputs(self.run_dir / "skills" / "rejected")[("en", "html")]
        sources = al.load_json(FIXTURES / "rejected" / "report.json")["sources"]
        runtime = {s["key"]: s["name"] for s in al.load_catalog_sources()["runtime_sources"]}
        for key in sources:
            if key.upper() in runtime:
                self.assertIn(f"{html.escape(runtime[key.upper()])} (<code>{key}</code>)", html_section(page, "criteria"))


# --- optional: a real browser --------------------------------------------------------------------

def find_browser():
    """A Chrome or Chromium binary: QA_SKILLS_BROWSER, the usual install paths, or Playwright's cache."""
    candidates = [os.environ.get("QA_SKILLS_BROWSER")]
    candidates += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                   "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    candidates += [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")]
    for cache in (Path.home() / "Library" / "Caches" / "ms-playwright", Path.home() / ".cache" / "ms-playwright"):
        candidates += sorted(str(p) for p in cache.glob("chromium-*/chrome-*/*.app/Contents/MacOS/*"))
        candidates += sorted(str(p) for p in cache.glob("chromium-*/chrome-linux*/chrome"))
    return next((c for c in candidates if c and os.path.isfile(c) and os.access(c, os.X_OK)), None)


def png_pixel(path: Path, x: int, y: int) -> tuple:
    """RGB of one pixel of an 8-bit RGB or RGBA PNG, decoded with zlib only."""
    import zlib
    data = path.read_bytes()
    pos, idat, width, depth, color = 8, b"", 0, 0, 0
    while pos < len(data):
        n, kind = int.from_bytes(data[pos:pos + 4], "big"), data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            width, depth, color = int.from_bytes(body[:4], "big"), body[8], body[9]
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    if depth != 8 or color not in (2, 6):
        raise unittest.SkipTest(f"unexpected PNG format ({depth}-bit, colour type {color})")
    bpp = 3 if color == 2 else 4
    raw, stride, prev = zlib.decompress(idat), width * bpp, bytearray(width * bpp)
    for row in range(y + 1):
        start = row * (stride + 1)
        kind, line = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):
            a, b, c = (line[i - bpp] if i >= bpp else 0), prev[i], (prev[i - bpp] if i >= bpp else 0)
            if kind == 1:
                line[i] = (line[i] + a) & 255
            elif kind == 2:
                line[i] = (line[i] + b) & 255
            elif kind == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = line
    return tuple(prev[x * bpp:x * bpp + 3])


BROWSER = find_browser()


@unittest.skipUnless(BROWSER, "no Chrome or Chromium found (set QA_SKILLS_BROWSER to run this test)")
class BrowserTest(RenderCase):
    """Opens a hostile report in headless Chrome. Name resolution is mapped to nowhere, so nothing can
    leave the machine; the browser's net log shows whether the page asked for anything at all."""

    def open(self, page: Path, dark: bool, tag_: str) -> tuple:
        import subprocess
        netlog, shot = self.tmp / f"net-{tag_}.json", self.tmp / f"shot-{tag_}.png"
        args = [BROWSER, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                "--disable-background-networking", "--disable-component-update", "--disable-sync",
                "--disable-extensions", "--disable-default-apps", "--host-resolver-rules=MAP * ~NOTFOUND",
                f"--user-data-dir={self.tmp / ('profile-' + tag_)}", f"--log-net-log={netlog}",
                "--window-size=1000,800", f"--screenshot={shot}",
                "--blink-settings=preferredColorScheme=" + ("0" if dark else "1")]
        args += ["--force-dark-mode"] if dark else []
        try:
            proc = subprocess.run(args + [page.as_uri()], capture_output=True, timeout=90, check=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            self.skipTest(f"the browser could not run: {e}")
        if not shot.is_file() or not netlog.is_file():
            errors = [line for line in proc.stderr.decode("utf-8", "replace").splitlines() if "ERROR" in line]
            self.skipTest(f"the browser wrote no screenshot or net log (exit {proc.returncode}): "
                          + (errors[-1][-200:] if errors else "no error message"))
        raw = netlog.read_text(encoding="utf-8", errors="replace")
        try:
            log = json.loads(raw)
        except ValueError:  # the log is closed when the browser exits; a cut one is still readable
            log = json.loads(raw.rstrip().rstrip(",") + "]}")
        names = {v: k for k, v in log["constants"]["logEventTypes"].items()}
        requests = [e["params"] for e in log.get("events", [])
                    if names.get(e["type"]) == "URL_REQUEST_START_JOB" and "url" in (e.get("params") or {})]
        from_page = [p["url"] for p in requests if p.get("initiator") != "not an origin"]  # not the browser's own
        return from_page, shot

    def test_report_opens_offline_in_light_and_dark_mode(self):
        control = self.tmp / "control.html"
        control.write_text("<!DOCTYPE html><html><body>" + tag("img", ' src="https://tracker.example/c.png" alt=""')
                           + "</body></html>", encoding="utf-8")
        seen, _shot = self.open(control, dark=False, tag_="control")
        if not any("tracker.example" in url for url in seen):
            self.skipTest("this browser's net log does not show page requests, so it cannot prove their absence")
        self.add("hostile", HostileContentTest.decided_hostile(self))
        self.render(expect=1)
        for lang in LANGS:
            page = self.run_dir / "skills" / "hostile" / f"report.{lang}.html"
            for dark, background in ((False, (255, 255, 255)), (True, (13, 17, 23))):
                with self.subTest(lang=lang, dark=dark):
                    requests, shot = self.open(page, dark, f"{lang}-{int(dark)}")
                    self.assertEqual(requests, [])
                    self.assertEqual(png_pixel(shot, 4, 4), background)


if __name__ == "__main__":
    unittest.main()
