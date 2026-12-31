#!/usr/bin/env python3
"""Discover a repo's QA-relevant stack and print it as JSON, for the qa-setup skill.

usage: python3 discover_stack.py [ROOT]

Reads manifests, lockfiles, framework configs, CI files and .git/config. Never reads the contents of
env or secret files: only their names are reported. Prints a JSON document on stdout.
Exit codes: 0 ok, 2 usage or IO error.
"""

from __future__ import annotations

import fnmatch
import json
import os
import posixpath
import re
import sys
from pathlib import Path

SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "env", "__pycache__", "dist", "build", "target", "out",
    ".next", ".nuxt", ".turbo", ".cache", "coverage", ".gradle", ".idea", ".vscode", "bin", "obj",
    "vendor", ".tox", ".mypy_cache", ".pytest_cache", "playwright-report", "test-results",
}
MAX_FILES = 50_000
MAX_READ = 2_000_000  # bytes; larger files are skipped
SCAN_LIMIT = 200_000  # bytes; source files scanned for imports

# npm packages worth reporting, by role.
NPM_PACKAGES = {
    "cypress": "e2e", "@playwright/test": "e2e", "playwright": "e2e", "selenium-webdriver": "e2e",
    "webdriverio": "e2e", "@wdio/cli": "e2e", "testcafe": "e2e",
    "vitest": "unit", "jest": "unit", "mocha": "unit", "ava": "unit", "jasmine": "unit",
    "@vitest/coverage-v8": "coverage", "@vitest/coverage-istanbul": "coverage", "nyc": "coverage",
    "c8": "coverage",
    "cypress-plugin-api": "api", "supertest": "api", "pactum": "api",
    "@types/k6": "load", "artillery": "load",
    "@axe-core/playwright": "a11y", "cypress-axe": "a11y",
    "@badeball/cypress-cucumber-preprocessor": "bdd", "playwright-bdd": "bdd", "@cucumber/cucumber": "bdd",
    "typescript": "tooling", "eslint": "tooling",
}
PY_PACKAGES = {
    "selenium": "e2e", "pytest-playwright": "e2e", "playwright": "e2e", "locust": "load",
    "pytest": "unit", "pytest-cov": "coverage", "coverage": "coverage", "pytest-bdd": "bdd",
    "behave": "bdd", "requests": "api", "httpx": "api", "pytest-xdist": "tooling", "ruff": "tooling",
    "mypy": "tooling",
}
JVM_ARTIFACTS = {
    "selenium-java": "e2e", "junit-jupiter": "unit", "junit-bom": "unit", "testng": "unit",
    "rest-assured": "api", "cucumber-java": "bdd", "jacoco-maven-plugin": "coverage",
    "assertj-core": "tooling",
}
NUGET_PACKAGES = {
    "Selenium.WebDriver": "e2e", "Microsoft.Playwright": "e2e", "NUnit": "unit", "xunit": "unit",
    "xunit.v3": "unit", "MSTest.TestFramework": "unit", "coverlet.collector": "coverage",
    "Reqnroll": "bdd", "SpecFlow": "bdd",
}

CI_FILES = [
    ".gitlab-ci.yml", "azure-pipelines.yml", "Jenkinsfile", ".circleci/config.yml",
    "bitbucket-pipelines.yml", ".drone.yml", "buildkite.yml",
]
ENV_FILE_RE = re.compile(r"^(\.env(\..+)?|cypress\.env(\..+)?\.json|.*\.env)$")
DOC_DIRS = ["docs/requirements", "docs/specs", "requirements", "specs", "docs/qa", "docs"]


def read(path: Path, limit: int = MAX_READ) -> str:
    try:
        if path.stat().st_size > limit:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def walk(root: Path) -> tuple[list[Path], bool]:
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            files.append(Path(dirpath) / name)
            if len(files) >= MAX_FILES:
                return files, True
    return files, False


def rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


# --- version lookups -----------------------------------------------------------------------------

def npm_versions(root: Path, files: list[Path]) -> dict[str, tuple[str, str]]:
    """package -> (resolved version, source). Lockfiles win over manifests."""
    found: dict[str, tuple[str, str]] = {}
    wanted = set(NPM_PACKAGES)

    def put(name: str, version: str, source: str) -> None:
        if name in wanted and name not in found and re.match(r"^\d", version):
            found[name] = (version, source)

    for f in files:
        name = f.name
        if name == "package-lock.json":
            try:
                data = json.loads(read(f) or "{}")
            except ValueError:
                continue
            for key, meta in (data.get("packages") or {}).items():
                if key.startswith("node_modules/") and isinstance(meta, dict):
                    put(key[len("node_modules/"):], str(meta.get("version", "")), rel(root, f))
            for pkg, meta in (data.get("dependencies") or {}).items():  # lockfile v1
                if isinstance(meta, dict):
                    put(pkg, str(meta.get("version", "")), rel(root, f))
        elif name == "pnpm-lock.yaml":
            for m in re.finditer(r"(?m)^\s+'?/?((?:@[^/\s'@]+/)?[^@\s'/][^@\s']*)@(\d[^\s:'()]*)'?:", read(f)):
                put(m.group(1), m.group(2), rel(root, f))
        elif name == "yarn.lock":
            for m in re.finditer(
                r'(?m)^"?((?:@[^/\s"@]+/)?[^@\s"]+)@[^\n]*:\n(?:\s+[^\n]*\n)*?\s+version:? "?(\d[^"\s]*)"?',
                read(f),
            ):
                put(m.group(1), m.group(2), rel(root, f))
        elif name in ("bun.lock",):
            for m in re.finditer(r'"((?:@[^/"@]+/)?[^@"]+)@(\d[^"]*)"', read(f)):
                put(m.group(1), m.group(2), rel(root, f))
    for f in files:  # declared ranges, only when no lockfile resolved the package
        if f.name != "package.json":
            continue
        try:
            data = json.loads(read(f) or "{}")
        except ValueError:
            continue
        for section in ("dependencies", "devDependencies", "peerDependencies"):
            for pkg, spec in (data.get(section) or {}).items():
                if pkg in wanted and pkg not in found:
                    found[pkg] = (str(spec), rel(root, f) + " (range)")
    return found


def py_versions(root: Path, files: list[Path]) -> dict[str, tuple[str, str]]:
    found: dict[str, tuple[str, str]] = {}
    wanted = set(PY_PACKAGES)
    for f in files:  # lockfiles first
        if f.name in ("poetry.lock", "uv.lock", "pdm.lock"):
            for m in re.finditer(r'(?m)^name = "([^"]+)"\nversion = "([^"]+)"', read(f)):
                pkg = m.group(1).lower()
                if pkg in wanted and pkg not in found:
                    found[pkg] = (m.group(2), rel(root, f))
    for f in files:
        n = f.name
        if not (n.startswith("requirements") and n.endswith((".txt", ".in")) or n in ("pyproject.toml", "setup.cfg", "Pipfile")):
            continue
        for line in read(f).splitlines():
            m = re.match(r"""^[\s"'-]*([A-Za-z0-9_.-]+)\s*(?:\[[^\]]*\])?\s*(.*)$""", line)
            if not m or m.group(1).lower() not in wanted or m.group(1).lower() in found:
                continue
            rest = m.group(2)
            pinned = re.match(r"""(==|>=|~=|<=|>|<)\s*([0-9][^\s"',;#]*)""", rest)
            poetry = re.match(r"""=\s*["']([^"']+)["']""", rest)  # name = "^1.2" (Poetry, Pipfile)
            version = pinned.group(1) + pinned.group(2) if pinned else poetry.group(1) if poetry else "unpinned"
            found[m.group(1).lower()] = (version, rel(root, f))
    return found


def jvm_versions(root: Path, files: list[Path]) -> dict[str, tuple[str, str]]:
    found: dict[str, tuple[str, str]] = {}
    for f in files:
        text = ""
        if f.name == "pom.xml":
            text = read(f)
            props = dict(re.findall(r"<([A-Za-z0-9_.-]+)>([^<${}]+)</\1>", text.split("<dependencies>")[0]))
            for art, ver in re.findall(r"<artifactId>([^<]+)</artifactId>\s*(?:<version>([^<]+)</version>)?", text):
                if art in JVM_ARTIFACTS and art not in found:
                    ver = ver.strip()
                    m = re.match(r"^\$\{(.+)\}$", ver)
                    if m:
                        ver = props.get(m.group(1), ver)
                    found[art] = (ver or "managed", rel(root, f))
        elif f.name in ("build.gradle", "build.gradle.kts", "libs.versions.toml"):
            text = read(f)
            for grp, art, ver in re.findall(r"""["']([\w.-]+):([\w.-]+):([\w.${}-]+)["']""", text):
                if art in JVM_ARTIFACTS and art not in found:
                    found[art] = (ver, rel(root, f))
            for art in JVM_ARTIFACTS:
                if art not in found and re.search(rf"\b{re.escape(art)}\b", text):
                    found[art] = ("declared", rel(root, f))
    return found


def nuget_versions(root: Path, files: list[Path]) -> dict[str, tuple[str, str]]:
    found: dict[str, tuple[str, str]] = {}
    for f in files:
        if f.suffix in (".csproj", ".fsproj") or f.name == "Directory.Packages.props":
            for pkg, ver in re.findall(r'<Package(?:Reference|Version)\s+Include="([^"]+)"\s+Version="([^"]+)"', read(f)):
                if pkg in NUGET_PACKAGES and pkg not in found:
                    found[pkg] = (ver, rel(root, f))
    return found


# --- detectors -----------------------------------------------------------------------------------

def first_literal_url(text: str, key: str) -> str | None:
    m = re.search(rf"""{key}\s*:\s*['"`](https?://[^'"`]+)['"`]""", text)
    return m.group(1) if m else None


# --- test results --------------------------------------------------------------------------------
# Where the runners are set up to write machine-readable results (the formats test-failure-triage
# reads), and the GitHub Actions artifacts that keep them. Workflows are read line by line: the
# standard library has no YAML parser, and the usual workflow layout is all this needs.

MAX_RESULTS = 30
_PATH = r"""["']?([^\s"'`;|&<>(),]+)"""  # a path as written in a command
_JSON = r"""["']?([^\s"'`;|&<>(),]+\.json)\b"""
_XML = r"""["']?([^\s"'`;|&<>(),]+\.xml)\b"""
RESULT_FLAGS = [  # (pattern in a command or config, format of the file it writes)
    (re.compile(r"--junit-?xml[= ]" + _PATH), "junit-xml"),  # pytest
    (re.compile(r"--junitfile[= ]" + _PATH), "junit-xml"),  # gotestsum
    (re.compile(r"--log-junit[= ]" + _PATH), "junit-xml"),  # PHPUnit
    (re.compile(r"mochaFile=" + _PATH), "junit-xml"),  # Cypress, Mocha
    (re.compile(r"--outputFile\.junit[= ]" + _PATH), "junit-xml"),  # Vitest
    (re.compile(r"--outputFile(?:\.json)?[= ]" + _JSON), "jest-json"),  # Jest, Vitest
    (re.compile(r"--outputFile[= ]" + _XML), "junit-xml"),
    (re.compile(r"PLAYWRIGHT_JSON_OUTPUT_(?:NAME|FILE)\s*[=:]\s*" + _PATH), "playwright-json"),
    (re.compile(r"PLAYWRIGHT_JUNIT_OUTPUT_(?:NAME|FILE)\s*[=:]\s*" + _PATH), "junit-xml"),
    (re.compile(r"\bgo test\b[^\n]*?\s-json\b[^\n]*?(?:>>?|\btee(?:\s+-a)?)\s*" + _PATH), "go-test-json"),
]
TRX_RE = re.compile(r"""--logger[= ]\s*["']?trx\b""")
TRX_DIR_RE = re.compile(r"--results-directory[= ]" + _PATH)
PW_REPORTER_RE = re.compile(r"""\[\s*['"`](json|junit)['"`]\s*,\s*\{[^}]*?\boutputFile\s*:\s*['"`]([^'"`]+)['"`]""")
MOCHA_FILE_RE = re.compile(r"""\bmochaFile['"]?\s*:\s*['"`]([^'"`]+)['"`]""")
VITEST_FILE_RE = re.compile(r"""\boutputFile\s*:\s*['"`]([^'"`]+)['"`]""")
VITEST_FILES_RE = re.compile(r"""\boutputFile\s*:\s*\{([^}]*)\}""")
VITEST_KIND_RE = re.compile(r"""\b(junit|json)['"]?\s*:\s*['"`]([^'"`]+)['"`]""")
RESULT_PATH_RE = re.compile(
    r"(^|/)(test-results|test-reports|surefire-reports|failsafe-reports|TestResults|junit[\w.*-]*|results\.json)(/|$)"
    r"|\.(xml|trx)$",
    re.I,
)
NOT_RESULTS_RE = re.compile(
    r"coverage|cobertura|jacoco|lcov|playwright-report|screenshots?|videos?|traces?|(^|/)logs?(/|$)|\.log$", re.I
)
GENERIC_DIRS = {"results", "result", "reports", "report", "out", "output", "build", "target", "tmp", "temp", "artifacts", "logs"}
TEST_COMMANDS = [
    (re.compile(r"\bplaywright test\b"), "playwright test"),
    (re.compile(r"\bcypress run\b"), "cypress run"),
    (re.compile(r"\bpytest\b"), "pytest"),
    (re.compile(r"\bmvnw?\b[^\n]*\b(test|verify)\b"), "mvn"),
    (re.compile(r"\bgradlew?\b[^\n]*\b(test|check)\b"), "gradle"),
    (re.compile(r"\bdotnet test\b"), "dotnet test"),
    (re.compile(r"\bgo test\b"), "go test"),
    (re.compile(r"\b(jest|vitest)\b"), "jest or vitest"),
    (re.compile(r"\b(npm|pnpm|yarn|bun)( run)? test\b"), "the package's test script"),
]


def result_path(base: str, written: str) -> str | None:
    """A result path written in a config or a command run from `base`, made repo-relative. None for
    absolute paths and paths built from variables: those cannot be pinned."""
    w = written.strip().replace("\\", "/")
    if not w or w.startswith(("/", "~")) or re.match(r"^[A-Za-z]:/", w):
        return None
    joined = posixpath.normpath(posixpath.join(base, w))
    if "$" in joined or "{{" in joined or joined in (".", "..") or joined.startswith("../"):
        return None
    return joined + "/" if w.endswith("/") else joined


def result_mark(written: str) -> str | None:
    """What a CI job mentions when it handles a result path: the path's folder, or the path itself when
    the folder alone is too generic to tell (`results`)."""
    w = written[2:] if written.startswith("./") else written
    segments = [s for s in w.strip("/").split("/") if s and s != "."]
    if not w.endswith("/") and len(segments) > 1:
        segments = segments[:-1]  # the folder of a file
    segments = [s for s in segments if not re.search(r"[*?\[]", s)]
    if not segments:
        return None
    mark = "/".join(segments)
    if mark.lower() in GENERIC_DIRS:
        return None if re.search(r"[*?\[]", w) else w.strip("/")
    return mark


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _scalar(text: str) -> str:
    """A YAML scalar written after `key:`, without quotes or a trailing comment ('' for `|` and `>`)."""
    v = text.strip()
    if v[:1] in ("'", '"'):
        end = v.find(v[0], 1)
        return v[1:end] if end > 0 else v[1:]
    v = re.split(r"\s+#", v, maxsplit=1)[0].strip()
    return "" if re.match(r"^[|>][-+0-9]*$", v) else v


def _mapping(lines: list[str]) -> dict[str, tuple[str, list[str]]]:
    """key -> (inline value, the lines under it), for the keys at the block's own indentation."""
    out: dict[str, tuple[str, list[str]]] = {}
    body = [line for line in lines if line.strip() and not line.lstrip().startswith("#")]
    if not body:
        return out
    level, key = _indent(body[0]), None
    for line in body:
        ind = _indent(line)
        m = re.match(r"\s*([A-Za-z_][\w.-]*)\s*:(?:\s|$)(.*)", line) if ind == level else None
        if m:
            key = m.group(1)
            out[key] = (_scalar(m.group(2)), [])
        elif key and (ind > level or line.lstrip().startswith("-")):
            out[key][1].append(line)
        else:
            key = None
    return out


def _items(lines: list[str]) -> list[list[str]]:
    """The entries of a YAML list, each re-indented so that its keys line up (the `- ` becomes spaces)."""
    body = [line for line in lines if line.strip() and not line.lstrip().startswith("#")]
    if not body:
        return []
    level, items = _indent(body[0]), []
    for line in body:
        if _indent(line) == level and line.lstrip().startswith("-"):
            dash = re.match(r"\s*-\s*", line).group(0)
            items.append([" " * len(dash) + line[len(dash):]])
        elif items and _indent(line) > level:
            items[-1].append(line)
    return items


def _working_dir(block: dict[str, tuple[str, list[str]]]) -> str:
    """`defaults.run.working-directory` of a workflow or a job ('' when unset)."""
    run = _mapping(block.get("defaults", ("", []))[1]).get("run", ("", []))
    return _mapping(run[1]).get("working-directory", ("", []))[0]


def workflow_jobs(text: str) -> list[dict]:
    """The jobs of a GitHub Actions workflow: each step's text and folder, and the artifact name and
    paths of each step that uses an action."""
    top = _mapping(text.splitlines())
    top_dir, top_env = _working_dir(top), top.get("env", ("", []))[1]
    jobs = []
    for job_id, (_, job_lines) in _mapping(top.get("jobs", ("", []))[1]).items():
        job = _mapping(job_lines)
        job_dir = _working_dir(job) or top_dir
        steps = []
        for item in _items(job.get("steps", ("", []))[1]):
            step = _mapping(item)
            inline, children = step.get("with", ("", []))
            if inline.startswith("{"):  # with: { name: x, path: y }
                pairs = dict(re.findall(r"([\w-]+)\s*:\s*([^,}]+)", inline))
                name, paths = _scalar(pairs.get("name", "")), [_scalar(pairs.get("path", ""))]
            else:
                args = _mapping(children)
                name = args.get("name", ("", []))[0]
                path_inline, path_lines = args.get("path", ("", []))
                paths = [path_inline] if path_inline else [_scalar(line.strip().lstrip("-")) for line in path_lines]
            steps.append({
                "uses": step.get("uses", ("", []))[0],
                "name": name,
                "paths": [p for p in paths if p and not p.startswith("!")],
                "dir": step.get("working-directory", ("", []))[0] or job_dir,
                "text": "\n".join(item),
            })
        env = "\n".join(top_env + job.get("env", ("", []))[1])
        jobs.append({"id": job_id, "dir": job_dir, "env": env, "text": "\n".join(job_lines), "steps": steps})
    return jobs


def find_test_results(names: dict[str, Path]) -> dict:
    """Result files the runners are set up to write, and the GitHub Actions artifacts that keep them."""
    files: list[dict] = []
    marks: set[str] = set()

    def add(base: str, written: str, fmt: str, source: str) -> str | None:
        written = re.sub(r"\[[A-Za-z]+\]", "*", written.strip())  # mochaFile's [hash] and the like
        path = result_path(base, written)
        if not path:
            return None
        if len(files) < MAX_RESULTS and not any(f["path"] == path and f["format"] == fmt for f in files):
            files.append({"path": path, "format": fmt, "source": source})
        mark = result_mark(written)
        if mark:
            marks.add(mark)
        return path

    def scan(text: str, base: str, source: str) -> list[str]:
        written = [add(base, m.group(1), fmt, source) for rx, fmt in RESULT_FLAGS for m in rx.finditer(text)]
        if TRX_RE.search(text):
            folder = TRX_DIR_RE.search(text)
            written.append(add(base, folder.group(1).rstrip("/") + "/*.trx" if folder else "**/TestResults/*.trx", "trx", source))
        return [p for p in written if p]

    def has_tests(folder: str) -> bool:
        prefix = folder + "/src/test/" if folder else "src/test/"
        return any(p.startswith(prefix) for p in names)

    for path, f in names.items():
        folder, name = posixpath.dirname(path), f.name
        if re.match(r"playwright(\.[\w-]+)*\.config\.(ts|js|mjs|cjs|mts|cts)$", name):
            for kind, out in PW_REPORTER_RE.findall(read(f)):
                add(folder, out, "playwright-json" if kind == "json" else "junit-xml", path)
        elif re.match(r"cypress(\.[\w-]+)*\.config\.(ts|js|mjs|cjs|mts|cts)$|cypress\.json$", name) or (
            name.endswith(".json") and "reporter" in name.lower()
        ):
            for out in MOCHA_FILE_RE.findall(read(f)):
                add(folder, out, "junit-xml", path)
        elif re.match(r"(vitest|vite)(\.[\w-]+)*\.config\.(ts|js|mjs|cjs|mts|cts)$", name):
            text = read(f)
            for out in VITEST_FILE_RE.findall(text):
                if out.endswith((".xml", ".json")):
                    add(folder, out, "junit-xml" if out.endswith(".xml") else "jest-json", path)
            for block in VITEST_FILES_RE.findall(text):
                for kind, out in VITEST_KIND_RE.findall(block):
                    add(folder, out, "junit-xml" if kind == "junit" else "jest-json", path)
        elif name == "package.json":
            try:
                scripts = json.loads(read(f) or "{}").get("scripts") or {}
            except (ValueError, AttributeError):
                scripts = {}
            for script, command in scripts.items() if isinstance(scripts, dict) else ():
                if isinstance(command, str):
                    scan(command, folder, f"{path} (script {script})")
        elif name in ("pytest.ini", "tox.ini", "setup.cfg", "pyproject.toml"):
            scan(read(f), folder, path)
        elif name == "pom.xml":
            text = read(f)
            if "<packaging>pom</packaging>" not in text and (
                re.search(r"<artifactId>(junit[\w.-]*|testng)</artifactId>", text) or has_tests(folder)
            ):
                add(folder, "target/surefire-reports/", "junit-xml", f"{path} (Surefire default)")
                if "maven-failsafe-plugin" in text:
                    add(folder, "target/failsafe-reports/", "junit-xml", f"{path} (Failsafe default)")
        elif name in ("build.gradle", "build.gradle.kts"):
            if has_tests(folder) or re.search(r"\b(junit|testng)\b", read(f), re.I):
                add(folder, "build/test-results/", "junit-xml", f"{path} (Gradle default)")
        elif path in CI_FILES:
            scan(read(f), "", path)

    jobs = []  # every workflow is scanned first, so that each job is judged against all the result paths
    for path in sorted(p for p in names if p.startswith(".github/workflows/") and p.endswith((".yml", ".yaml"))):
        for job in workflow_jobs(read(names[path])):
            written = scan(job["env"], job["dir"], path)
            for step in job["steps"]:
                written += scan(step["text"], step["dir"], path)
            jobs.append((path, job, written))

    def uploads_results(step: dict) -> list[str]:
        evidence = []
        for written_path in step["paths"]:
            uploaded = posixpath.normpath(written_path).rstrip("/")
            for f in files:
                target = f["path"].rstrip("/")
                if target == uploaded or target.startswith(uploaded + "/") or fnmatch.fnmatchcase(target, uploaded):
                    evidence.append(f"uploads {f['path']}")
            if RESULT_PATH_RE.search(uploaded) and not NOT_RESULTS_RE.search(uploaded):
                evidence.append(f"uploads {written_path}")
        return evidence

    artifacts: list[dict] = []
    for path, job, written in jobs:
        uploads = [s for s in job["steps"] if s["uses"].startswith("actions/upload-artifact@")]
        direct = [uploads_results(s) for s in uploads]
        indirect: list[str] = []
        if not any(direct):  # results copied into a folder of other files first (`results/`)
            other = "\n".join([job["env"]] + [s["text"] for s in job["steps"] if s not in uploads])
            indirect = [f"the job writes {p}" for p in written] + [
                f"the job mentions {mark}" for mark in sorted(marks)
                if re.search(r"(?<![\w.-])" + re.escape(mark) + r"(?![\w-])", other)
            ]
        runs = [label for rx, label in TEST_COMMANDS if rx.search(job["text"])]
        for step, evidence in zip(uploads, direct):
            if not evidence and not all(NOT_RESULTS_RE.search(p) for p in step["paths"] or [""]):
                evidence = indirect
            artifact = step["name"] or "artifact"  # upload-artifact's default name
            entry = {
                "workflow": path[len(".github/workflows/"):],
                "job": job["id"],
                "artifact": artifact,
                "paths": step["paths"],
                "holds_results": bool(evidence),
            }
            if "${{" in artifact:
                entry["pattern"] = re.sub(r"\$\{\{[^}]*\}\}", "*", artifact)
            if evidence:
                entry["evidence"] = list(dict.fromkeys(evidence))
            if runs:
                entry["runs"] = runs
            if len(artifacts) < MAX_RESULTS:
                artifacts.append(entry)
    return {"files": files, "ci_artifacts": artifacts}


def detect(root: Path) -> dict:
    files, truncated = walk(root)
    names = {rel(root, f): f for f in files}
    npm = npm_versions(root, files)
    py = py_versions(root, files)
    jvm = jvm_versions(root, files)
    nuget = nuget_versions(root, files)

    def configs(pattern: str) -> list[str]:
        rx = re.compile(pattern)
        return [p for p in names if rx.search(p)]

    def count(pattern: str) -> int:
        rx = re.compile(pattern)
        return sum(1 for p in names if rx.search(p))

    frameworks: dict[str, dict] = {}

    cy_configs = configs(r"(^|/)cypress\.config\.(ts|js|mjs|cjs|mts|cts)$")
    if cy_configs or "cypress" in npm:
        info = {"configs": cy_configs, "specs": count(r"\.cy\.(ts|js|tsx|jsx)$")}
        if "cypress" in npm:
            info["version"], info["version_source"] = npm["cypress"]
        base = None
        for c in cy_configs:
            base = base or first_literal_url(read(names[c]), "baseUrl")
        if base:
            info["base_url"] = base
        frameworks["cypress"] = info

    pw_configs = configs(r"(^|/)playwright\.config\.(ts|js|mjs|cjs|mts|cts)$")
    if pw_configs or "@playwright/test" in npm:
        info = {"configs": pw_configs, "specs": count(r"\.(spec|test)\.(ts|js|mts|mjs)$")}
        if "@playwright/test" in npm:
            info["version"], info["version_source"] = npm["@playwright/test"]
        base = None
        for c in pw_configs:
            base = base or first_literal_url(read(names[c]), "baseURL")
        if base:
            info["base_url"] = base
        if any(p.startswith(".claude/agents/playwright-test-") for p in names):
            info["test_agents"] = True
        frameworks["playwright"] = info

    bindings = {}
    if "selenium-java" in jvm:
        bindings["java"] = {"version": jvm["selenium-java"][0], "version_source": jvm["selenium-java"][1]}
    if "selenium" in py:
        bindings["python"] = {"version": py["selenium"][0], "version_source": py["selenium"][1]}
    if "selenium-webdriver" in npm:
        bindings["javascript"] = {"version": npm["selenium-webdriver"][0], "version_source": npm["selenium-webdriver"][1]}
    if "Selenium.WebDriver" in nuget:
        bindings["csharp"] = {"version": nuget["Selenium.WebDriver"][0], "version_source": nuget["Selenium.WebDriver"][1]}
    for f in files:
        if f.name == "Gemfile.lock":
            m = re.search(r"(?m)^\s+selenium-webdriver \(([\d.]+)\)", read(f))
            if m:
                bindings["ruby"] = {"version": m.group(1), "version_source": rel(root, f)}
    if bindings:
        frameworks["selenium"] = {"bindings": bindings}

    locustfiles = [p for p, f in names.items() if f.suffix == ".py" and re.search(r"^\s*from locust import|^\s*import locust", read(f, SCAN_LIMIT), re.M)]
    if locustfiles or "locust" in py:
        info = {"scripts": locustfiles[:20]}
        if "locust" in py:
            info["version"], info["version_source"] = py["locust"]
        frameworks["locust"] = info

    k6_scripts = [
        p for p, f in names.items()
        if f.suffix in (".js", ".ts", ".mjs") and re.search(r"""from\s+['"]k6(/[\w/-]+)?['"]""", read(f, SCAN_LIMIT))
    ]
    if k6_scripts or "@types/k6" in npm:
        info = {"scripts": k6_scripts[:20], "version": "run `k6 version` (k6 is a binary)"}
        if "@types/k6" in npm:
            info["types_version"] = npm["@types/k6"][0]
        frameworks["k6"] = info

    unit = {}
    for pkg in ("vitest", "jest", "mocha", "ava", "jasmine"):
        if pkg in npm:
            unit[pkg] = npm[pkg][0]
    if "pytest" in py or any(f.name in ("conftest.py", "pytest.ini") for f in files):
        unit["pytest"] = py.get("pytest", ("present", ""))[0]
    for art in ("junit-jupiter", "junit-bom", "testng"):
        if art in jvm:
            unit[art] = jvm[art][0]
    for pkg in ("NUnit", "xunit", "xunit.v3", "MSTest.TestFramework"):
        if pkg in nuget:
            unit[pkg] = nuget[pkg][0]
    if "go.mod" in names and count(r"_test\.go$"):
        unit["go test"] = "built in"

    coverage = {}
    for pkg in ("@vitest/coverage-v8", "@vitest/coverage-istanbul", "nyc", "c8"):
        if pkg in npm:
            coverage[pkg] = npm[pkg][0]
    for pkg in ("pytest-cov", "coverage"):
        if pkg in py:
            coverage[pkg] = py[pkg][0]
    if "jacoco-maven-plugin" in jvm or any(re.search(r"\bjacoco\b", read(f)) for f in files if f.name.startswith("build.gradle")):
        coverage["jacoco"] = jvm.get("jacoco-maven-plugin", ("declared", ""))[0]
    if "coverlet.collector" in nuget:
        coverage["coverlet"] = nuget["coverlet.collector"][0]

    extras = {}
    for pkg, role in NPM_PACKAGES.items():
        if role in ("api", "a11y", "bdd") and pkg in npm:
            extras[pkg] = npm[pkg][0]
    for pkg, role in PY_PACKAGES.items():
        if role in ("api", "bdd") and pkg in py:
            extras[pkg] = py[pkg][0]
    for art, role in JVM_ARTIFACTS.items():
        if role in ("api", "bdd") and art in jvm:
            extras[art] = jvm[art][0]

    languages = sorted({
        lang for lang, hit in (
            ("typescript", any(p.endswith((".ts", ".tsx")) for p in names) or "typescript" in npm),
            ("javascript", any(p.endswith((".js", ".mjs", ".cjs")) for p in names)),
            ("python", any(p.endswith(".py") for p in names)),
            ("java", any(p.endswith(".java") for p in names)),
            ("kotlin", any(p.endswith(".kt") for p in names)),
            ("csharp", any(p.endswith(".cs") for p in names)),
            ("go", "go.mod" in names),
            ("ruby", any(p.endswith(".rb") for p in names)),
        ) if hit
    })

    package_managers = sorted({
        pm for pm, marker in (
            ("npm", "package-lock.json"), ("pnpm", "pnpm-lock.yaml"), ("yarn", "yarn.lock"), ("bun", "bun.lock"),
            ("uv", "uv.lock"), ("poetry", "poetry.lock"), ("pip", "requirements.txt"), ("maven", "pom.xml"),
            ("gradle", "build.gradle"), ("gradle", "build.gradle.kts"),
        ) if any(Path(p).name == marker for p in names)
    })

    ci = [p for p in names if p.startswith(".github/workflows/") and p.endswith((".yml", ".yaml"))]
    ci += [p for p in CI_FILES if p in names]

    env_files = sorted(p for p, f in names.items() if ENV_FILE_RE.match(f.name))

    project_name, project_source = None, None
    if "package.json" in names:
        try:
            project_name = json.loads(read(names["package.json"]) or "{}").get("name")
            project_source = "package.json" if project_name else None
        except ValueError:
            pass
    if not project_name and "pyproject.toml" in names:
        m = re.search(r'(?m)^name\s*=\s*"([^"]+)"', read(names["pyproject.toml"]))
        if m:
            project_name, project_source = m.group(1), "pyproject.toml"
    if not project_name and "pom.xml" in names:
        m = re.search(r"<artifactId>([^<]+)</artifactId>", read(names["pom.xml"]).split("<dependencies>")[0].split("</parent>")[-1])
        if m:
            project_name, project_source = m.group(1), "pom.xml"
    if not project_name:
        project_name, project_source = root.resolve().name, "folder name"

    return {
        "root": str(root.resolve()),
        "truncated": truncated,
        "project": {"name": project_name, "source": project_source},
        "existing_config": ".qa-skills.yml" if (root / ".qa-skills.yml").is_file() else None,
        "languages": languages,
        "package_managers": package_managers,
        "frameworks": frameworks,
        "unit_runners": unit,
        "coverage_tools": coverage,
        "extras": extras,
        "ci": sorted(ci),
        "test_results": find_test_results(names),
        "tracker_hint": tracker_hint(root),
        "env_files": env_files,
        "docs_dirs": [d for d in DOC_DIRS if (root / d).is_dir()],
        "openapi": sorted(p for p in names if re.search(r"(^|/)(openapi|swagger)[\w.-]*\.(ya?ml|json)$", p, re.I))[:10],
    }


def tracker_hint(root: Path) -> dict | None:
    config = root / ".git" / "config"
    text = read(config) if config.is_file() else ""
    m = re.search(r'\[remote "origin"\][^\[]*?url\s*=\s*(\S+)', text)
    if not m:
        return None
    url = m.group(1)
    hosts = (
        (r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?$", "GitHub Issues"),
        (r"gitlab\.com[:/](\S+?)(?:\.git)?$", "GitLab"),
        (r"dev\.azure\.com[:/](?:v3/)?([^/\s]+/[^/\s]+)", "Azure DevOps"),
        (r"([^/.\s]+)\.visualstudio\.com", "Azure DevOps"),
    )
    for pattern, name in hosts:
        h = re.search(pattern, url)
        if h:
            return {"name": name, "project": h.group(1), "source": "git remote origin"}
    return {"name": None, "project": None, "source": "git remote origin (unrecognised host)"}


def main(argv: list[str]) -> int:
    if len(argv) > 2:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    root = Path(argv[1]) if len(argv) == 2 else Path.cwd()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2
    print(json.dumps(detect(root), indent=2, sort_keys=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
