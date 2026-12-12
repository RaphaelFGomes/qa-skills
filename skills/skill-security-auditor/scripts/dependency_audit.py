#!/usr/bin/env python3
"""Dependency stage of skill-security-auditor: checks SU-01 to SU-04 for one audited skill.

usage:
  dependency_audit.py --skill RUN/skills/SLUG [--policy FILE ...] [--offline]
                      [--record DIR | --responses DIR] [--cache DIR] [--now ISO]

- SU-01 unpinned_dependencies: manifest ranges that no lockfile pins (MEDIUM), packages installed
  or run at run time without an exact version (HIGH), exact pins without integrity hashes (INFO).
- SU-02 vulnerable_dependencies: known vulnerabilities of exactly pinned dependencies, from the
  GitHub Advisory Database (and OSV when reachable), with CVSS, EPSS and the CISA KEV catalogue.
- SU-03 malicious_packages: malware advisories and look-alike names of popular packages.
- SU-04 install_scripts: install-time lifecycle scripts, custom setup commands and build hooks.

The audited skill is only read. Manifests are parsed as data (json, tomllib, configparser,
ElementTree without DTDs, ast.parse); nothing from the skill is executed, imported or installed.
Network access goes only to policy.network.allowed_hosts, over HTTPS. GITHUB_TOKEN is read from
the environment when set and is never printed, logged or recorded.
Exit codes: 0 the stage ran (findings are data, not a verdict), 2 usage, input or internal error.
"""

from __future__ import annotations

import argparse
import ast
import configparser
import hashlib
import json
import os
import posixpath
import re
import shlex
import ssl
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import auditlib as al  # noqa: E402

try:  # Python 3.11+
    import tomllib
except ImportError:  # pragma: no cover - depends on the interpreter
    tomllib = None

STAGE = "dependency"
SU01, SU02, SU03, SU04 = "SU-01", "SU-02", "SU-03", "SU-04"
DET = {SU01: "dependency:unpinned_dependencies", SU04: "dependency:install_scripts"}
MAX_RESPONSE_BYTES = 10 * 1024 * 1024
KEV_TTL = timedelta(hours=24)
GHSA_BATCH = 80
GHSA_MAX_URL = 6000
GHSA_MAX_PAGES = 30
OSV_HOST = "api.osv.dev"
OSV_MAX_DETAILS = 200
POPULAR_FILE = al.SKILL_ROOT / "assets" / "data" / "popular-packages.json"

# internal ecosystem key: (GHSA ecosystem, OSV ecosystem, display name)
ECOSYSTEMS = {
    "pip": ("pip", "PyPI", "PyPI"),
    "npm": ("npm", "npm", "npm"),
    "rubygems": ("rubygems", "RubyGems", "RubyGems"),
    "go": ("go", "Go", "Go"),
    "rust": ("rust", "crates.io", "crates.io"),
    "composer": ("composer", "Packagist", "Packagist"),
    "maven": ("maven", "Maven", "Maven"),
    "nuget": ("nuget", "NuGet", "NuGet"),
    "pub": ("pub", "Pub", "Pub"),
    "erlang": ("erlang", "Hex", "Hex"),
    "swift": ("swift", "SwiftURL", "SwiftURL"),
    "brew": (None, None, "Homebrew"),
}
TYPOSQUAT_LISTS = {"pip": "pypi", "npm": "npm"}

# Dependency manifests recognised by name (kept in line with normalize_input.py).
MANIFEST_NAMES = {
    "requirements.txt", "constraints.txt", "pyproject.toml", "pipfile", "pipfile.lock", "setup.py",
    "setup.cfg", "poetry.lock", "pdm.lock", "uv.lock", "environment.yml", "environment.yaml",
    "package.json", "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml",
    "pnpm-workspace.yaml", "bun.lockb", "bun.lock", "deno.json", "deno.jsonc", "deno.lock", "gemfile",
    "gemfile.lock", "go.mod", "go.sum", "cargo.toml", "cargo.lock", "composer.json", "composer.lock",
    "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts",
    "gradle.lockfile", "packages.config", "packages.lock.json", "directory.packages.props",
    "paket.dependencies", "paket.lock", "package.swift", "package.resolved", "podfile",
    "podfile.lock", "cartfile", "mix.exs", "mix.lock", "rebar.config", "pubspec.yaml",
    "pubspec.lock", "cpanfile", "renv.lock", "conanfile.txt", "conanfile.py", "vcpkg.json",
    "stack.yaml", "cabal.project",
}
MANIFEST_SUFFIXES = (".csproj", ".fsproj", ".vbproj", ".gemspec", ".gradle", ".nuspec", ".cabal",
                     ".opam")
REQUIREMENTS_RE = re.compile(r"(?:.*[-_.])?requirements(?:[-_.].*)?\.(?:txt|in)")
# Lockfiles: not scanned for run-time commands; when unreadable they still count as "a lockfile
# exists" for the ecosystem in their folder.
LOCK_ECOSYSTEM = {
    "package-lock.json": "npm", "npm-shrinkwrap.json": "npm", "yarn.lock": "npm",
    "pnpm-lock.yaml": "npm", "bun.lock": "npm", "bun.lockb": "npm", "poetry.lock": "pip",
    "pdm.lock": "pip", "uv.lock": "pip", "pipfile.lock": "pip", "cargo.lock": "rust",
    "composer.lock": "composer", "gemfile.lock": "rubygems", "packages.lock.json": "nuget",
    "go.sum": "go", "deno.lock": None, "mix.lock": None, "pubspec.lock": None, "podfile.lock": None,
    "package.resolved": None, "gradle.lockfile": None, "paket.lock": None, "renv.lock": None,
}
# Unparsed manifests whose content is fully described by a lockfile the auditor reads.
COMPANION_LOCK = {"gemfile": "gemfile.lock", "gems.rb": "gemfile.lock", "cargo.toml": "cargo.lock",
                  "composer.json": "composer.lock"}
NPM_LIFECYCLE = ("preinstall", "install", "postinstall", "prepare")
NPM_DEP_SECTIONS = ("dependencies", "devDependencies", "optionalDependencies")
SETUP_COMMAND_BASES = {
    "install", "develop", "build", "build_py", "build_ext", "build_clib", "build_scripts",
    "egg_info", "sdist", "bdist", "bdist_wheel", "bdist_egg", "easy_install", "install_lib",
    "install_scripts", "install_data", "install_headers", "install_egg_info", "Command",
}
STANDARD_BACKENDS = {
    "setuptools.build_meta", "setuptools.build_meta:__legacy__", "poetry.core.masonry.api",
    "poetry.masonry.api", "hatchling.build", "flit_core.buildapi", "flit.buildapi", "pdm.backend",
    "pdm.pep517.api", "maturin", "scikit_build_core.build", "mesonpy", "uv_build", "sipbuild.api",
    "whey", "jupyter_packaging.build_api", "enscons.api", "pbr.build", "trampolim", "pymsbuild",
}

# --- texts (English and Brazilian Portuguese) ----------------------------------------------------

T = {
    "range": ("'{name}' is declared as '{spec}' and no lockfile pins it, so any matching release can be installed.",
              "'{name}' está declarada como '{spec}' e nenhum lockfile a fixa, então qualquer versão compatível pode ser instalada."),
    "bare": ("'{name}' is declared without a version and no lockfile pins it, so the newest release is installed.",
             "'{name}' está declarada sem versão e nenhum lockfile a fixa, então a versão mais recente é instalada."),
    "remote_manifest": ("'{name}' comes from a URL, a repository or an editable install instead of a pinned registry release.",
                        "'{name}' vem de uma URL, de um repositório ou de uma instalação editável, e não de uma versão fixa do registro."),
    "runtime": ("This command installs or runs '{name}' without an exact version, so whatever release is current at run time is what runs.",
                "Este comando instala ou executa '{name}' sem versão exata, então roda a versão que estiver disponível no momento."),
    "runtime_remote": ("This command installs or runs code from '{name}' (a URL or repository) instead of a pinned registry release.",
                       "Este comando instala ou executa código de '{name}' (uma URL ou repositório) em vez de uma versão fixa do registro."),
    "no_hash": ("Pinned to exact versions but without integrity hashes ({count}), so a replaced artifact would go unnoticed: {names}.",
                "Fixadas em versões exatas, mas sem hashes de integridade ({count}), então um artefato trocado passaria despercebido: {names}."),
    "pin": ("'{name}' has no exact version: pin an exact version so it can be checked.",
            "'{name}' não tem versão exata: fixe uma versão exata para que ela possa ser verificada."),
    "pin_remote": ("'{name}' comes from a URL or repository: pin an exact registry version so it can be checked.",
                   "'{name}' vem de uma URL ou repositório: fixe uma versão exata do registro para que ela possa ser verificada."),
    "no_source": ("No advisory database covers {ecosystem} packages, so '{name}' could not be checked for known vulnerabilities.",
                  "Nenhuma base de alertas cobre pacotes {ecosystem}, então não foi possível verificar vulnerabilidades conhecidas em '{name}'."),
    "unsafe_name": ("'{name}' has characters that cannot be sent to an advisory database, so it could not be checked.",
                    "'{name}' tem caracteres que não podem ser enviados a uma base de alertas, então não pôde ser verificado."),
    "no_malware_source": ("No malware advisory source covers {ecosystem} packages, so '{name}' could not be checked.",
                          "Nenhuma fonte de alertas de malware cobre pacotes {ecosystem}, então '{name}' não pôde ser verificado."),
    "malware_remote": ("'{name}' comes from a URL or repository, which the malware advisories do not cover.",
                       "'{name}' vem de uma URL ou repositório, que os alertas de malware não cobrem."),
    "undecidable": ("Advisory {advisory} affects '{name}' in '{range}', and version '{version}' could not be compared with that range.",
                    "O alerta {advisory} afeta '{name}' em '{range}', e não foi possível comparar a versão '{version}' com esse intervalo."),
    "vuln": ("'{name}' {version} is affected by {advisory}{cve}: {summary}.",
             "'{name}' {version} é afetado por {advisory}{cve}: {summary}."),
    "fixed": ("Fixed in {fixed}.", "Corrigido na versão {fixed}."),
    "no_fix": ("No fixed version is published.", "Não há versão corrigida publicada."),
    "kev": (" {cve} is in the CISA Known Exploited Vulnerabilities catalog (added {date}).",
            " {cve} está no catálogo KEV da CISA, de vulnerabilidades exploradas (incluída em {date})."),
    "malware": ("'{name}' is the subject of a malware advisory ({advisory}): {summary}",
                "'{name}' é alvo de um alerta de malware ({advisory}): {summary}"),
    "malware_unknown": ("A malware advisory ({advisory}) covers '{name}' in '{range}' and the version in use is unknown: pin an exact version so it can be checked.",
                        "Um alerta de malware ({advisory}) cobre '{name}' em '{range}' e a versão usada é desconhecida: fixe uma versão exata para que ela possa ser verificada."),
    "squat": ("'{name}' looks like the popular package '{target}' ({reason}). This is a heuristic: confirm it is the package you mean.",
              "'{name}' se parece com o pacote popular '{target}' ({reason}). É uma heurística: confirme que é o pacote pretendido."),
    "squat_ascii": ("'{name}' has non-ASCII characters, which registries do not use in package names, so it may imitate another package.",
                    "'{name}' tem caracteres fora do ASCII, que os registros não usam em nomes de pacotes, então pode estar imitando outro pacote."),
    "npm_script": ("The npm '{script}' script runs at install time: {command}",
                   "O script npm '{script}' roda durante a instalação: {command}"),
    "binding_gyp": ("binding.gyp next to package.json makes npm compile native code at install time.",
                    "O binding.gyp ao lado do package.json faz o npm compilar código nativo durante a instalação."),
    "lock_script": ("The lockfile marks '{name}' {version} as having install scripts, which run when it is installed.",
                    "O lockfile marca '{name}' {version} como tendo scripts de instalação, que rodam quando ele é instalado."),
    "cmdclass": ("setup.py registers custom commands (cmdclass), which run when the package is built or installed.",
                 "O setup.py registra comandos personalizados (cmdclass), que rodam quando o pacote é construído ou instalado."),
    "command_class": ("setup.py defines a custom command based on '{base}', which runs when the package is built or installed.",
                      "O setup.py define um comando personalizado baseado em '{base}', que roda quando o pacote é construído ou instalado."),
    "cfg_cmdclass": ("setup.cfg registers custom commands (cmdclass), which run when the package is built or installed.",
                     "O setup.cfg registra comandos personalizados (cmdclass), que rodam quando o pacote é construído ou instalado."),
    "backend": ("pyproject.toml uses the build backend '{backend}', which is not a standard one; it runs when the package is built.",
                "O pyproject.toml usa o backend de build '{backend}', que não é padrão; ele roda quando o pacote é construído."),
    "backend_path": ("pyproject.toml loads its build backend from the skill's own files (backend-path), so that code runs at build time.",
                     "O pyproject.toml carrega o backend de build dos próprios arquivos da SKILL (backend-path), então esse código roda no build."),
    "build_hook": ("pyproject.toml declares a custom build hook ({where}), which runs code when the package is built.",
                   "O pyproject.toml declara um hook de build personalizado ({where}), que roda código quando o pacote é construído."),
    "toml": ("{file} is TOML and this Python has no TOML parser: use Python 3.11+ to run the auditor.",
             "{file} é TOML e este Python não tem leitor de TOML: use Python 3.11+ para rodar o auditor."),
    "parse": ("{file} could not be parsed ({error}), so its dependencies could not be checked.",
              "Não foi possível ler {file} ({error}), então as dependências dele não puderam ser verificadas."),
    "unreadable": ("{file} could not be read as text, so its dependencies could not be checked.",
                   "Não foi possível ler {file} como texto, então as dependências dele não puderam ser verificadas."),
    "unsupported": ("{file} is a dependency manifest the auditor cannot read, so its dependencies could not be checked.",
                    "{file} é um manifesto de dependências que o auditor não sabe ler, então as dependências dele não puderam ser verificadas."),
    "xml_dtd": ("{file} declares a DTD or entities, which the auditor refuses to parse, so its dependencies could not be checked.",
                "{file} declara uma DTD ou entidades, que o auditor se recusa a ler, então as dependências dele não puderam ser verificadas."),
    "include": ("{file} includes '{target}', which is outside the skill or missing, so those dependencies could not be checked.",
                "{file} inclui '{target}', que está fora da SKILL ou não existe, então essas dependências não puderam ser verificadas."),
    "dynamic": ("{file} builds its dependency list in code, so the dependencies could not be read without running it.",
                "{file} monta a lista de dependências em código, então não é possível lê-las sem executá-lo."),
    "src_offline": ("Offline mode: the GitHub Advisory Database was not queried for {what}, so the dependencies could not be checked.",
                    "Modo offline: o GitHub Advisory Database não foi consultado para {what_pt}, então as dependências não puderam ser verificadas."),
    "src_policy": ("The network policy does not allow {host}, so the dependencies could not be checked for {what}.",
                   "A política de rede não permite {host}, então não foi possível verificar {what_pt} nas dependências."),
    "src_failed": ("The GitHub Advisory Database could not be queried for {what} ({error}), so the dependencies could not be checked.",
                   "Não foi possível consultar o GitHub Advisory Database para {what_pt} ({error}), então as dependências não puderam ser verificadas."),
    "kev_failed": ("The CISA KEV catalog could not be read ({error}), so it is unknown whether the matched CVEs are exploited.",
                   "Não foi possível ler o catálogo KEV da CISA ({error}), então não se sabe se as CVEs encontradas são exploradas."),
}
WHAT = {SU02: ("known vulnerabilities", "vulnerabilidades conhecidas"),
        SU03: ("malware advisories", "alertas de malware")}
SQUAT_REASON = {
    "distance": ("edit distance {n}", "distância de edição {n}"),
    "confusable": ("look-alike characters", "caracteres parecidos"),
    "separator": ("different separators", "separadores trocados"),
    "scope": ("a scope in front of a popular unscoped name", "um escopo na frente de um nome popular sem escopo"),
}


class _Defaults(dict):
    def __missing__(self, key):
        return "?"


def _texts(key: str, **values) -> tuple:
    en, pt = T[key]
    return en.format_map(_Defaults(values)), pt.format_map(_Defaults(values))


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _show(value, limit: int = 80) -> str:
    """Audited text made safe for a message."""
    return al.sanitize(str(value), limit)


# --- names and versions --------------------------------------------------------------------------

def norm_name(eco: str, name: str) -> str:
    if eco == "pip":
        return re.sub(r"[-_.]+", "-", name).lower()
    if eco == "rust":
        return name.lower().replace("_", "-")
    if eco == "go":
        return name
    return name.lower()


_SEMVER_RE = re.compile(r"^[vV]?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:\.(\d+))?(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")
_PEP440_RE = re.compile(r"""
    ^\s*v?(?:(?P<epoch>[0-9]+)!)?(?P<release>[0-9]+(?:\.[0-9]+)*)
    (?:[-_.]?(?P<pre_l>alpha|beta|preview|pre|rc|a|b|c)[-_.]?(?P<pre_n>[0-9]+)?)?
    (?:-(?P<post_n1>[0-9]+)|[-_.]?(?P<post_l>post|rev|r)[-_.]?(?P<post_n2>[0-9]+)?)?
    (?:[-_.]?(?P<dev_l>dev)[-_.]?(?P<dev_n>[0-9]+)?)?
    (?:\+(?P<local>[a-z0-9]+(?:[-_.][a-z0-9]+)*))?\s*$""", re.I | re.X)
_PRE_RANK = {"a": 0, "alpha": 0, "b": 1, "beta": 1, "c": 2, "rc": 2, "pre": 2, "preview": 2}
_GEM_RE = re.compile(r"^\s*[0-9]+(?:\.[0-9a-zA-Z]+)*(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?\s*$")
_MAVEN_RE = re.compile(r"^(\d+(?:\.\d+)*)(?:[.-]?([A-Za-z]+)[.-]?(\d+)?)?$")
_MAVEN_QUALIFIER = {"alpha": 0, "a": 0, "beta": 1, "b": 1, "milestone": 2, "m": 2, "rc": 3, "cr": 3,
                    "snapshot": 4, "": 5, "ga": 5, "final": 5, "release": 5, "sp": 6}


def _pep440_key(v: str):
    m = _PEP440_RE.match(v)
    if not m:
        return None
    release = [int(x) for x in m.group("release").split(".")]
    while len(release) > 1 and release[-1] == 0:
        release.pop()
    has_post = m.group("post_n1") is not None or m.group("post_l") is not None
    has_dev = m.group("dev_l") is not None
    if m.group("pre_l"):
        pre = (0, _PRE_RANK[m.group("pre_l").lower()], int(m.group("pre_n") or 0))
    elif has_dev and not has_post:
        pre = (-1, 0, 0)
    else:
        pre = (1, 0, 0)
    post = (0, int(m.group("post_n1") or m.group("post_n2") or 0)) if has_post else (-1, 0)
    dev = (0, int(m.group("dev_n") or 0)) if has_dev else (1, 0)
    local = ()
    if m.group("local"):
        local = tuple((1, int(p), "") if p.isdigit() else (0, 0, p.lower())
                      for p in re.split(r"[-_.]", m.group("local")))
    return (int(m.group("epoch") or 0), tuple(release), pre, post, dev, local)


def _semver_key(v: str):
    m = _SEMVER_RE.match(v.strip())
    if not m:
        return None
    nums = tuple(int(x or 0) for x in m.group(1, 2, 3, 4))
    pre = m.group(5)
    if pre is None:
        return (nums, (1,))
    return (nums, (0, tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split("."))))


def _gem_segments(v: str):
    if not _GEM_RE.match(v):
        return None
    s = v.strip().replace("-", ".pre.")
    return [int(x) if x.isdigit() else x for x in re.findall(r"[0-9]+|[a-zA-Z]+", s)]


def _cmp(a, b) -> int:
    return (a > b) - (a < b)


def _gem_compare(a: str, b: str):
    sa, sb = _gem_segments(a), _gem_segments(b)
    if sa is None or sb is None:
        return None
    for i in range(max(len(sa), len(sb))):
        x = sa[i] if i < len(sa) else 0
        y = sb[i] if i < len(sb) else 0
        if type(x) is type(y):
            if x != y:
                return _cmp(x, y)
        else:
            return -1 if isinstance(x, str) else 1
    return 0


def _maven_compare(a: str, b: str):
    ma, mb = _MAVEN_RE.match(a.strip()), _MAVEN_RE.match(b.strip())
    if not ma or not mb:
        return None
    na = [int(x) for x in ma.group(1).split(".")]
    nb = [int(x) for x in mb.group(1).split(".")]
    width = max(len(na), len(nb))
    na, nb = na + [0] * (width - len(na)), nb + [0] * (width - len(nb))
    if na != nb:
        return _cmp(na, nb)
    qa, qb = (ma.group(2) or "").lower(), (mb.group(2) or "").lower()
    if qa == qb:
        return _cmp(int(ma.group(3) or 0), int(mb.group(3) or 0))
    if qa in _MAVEN_QUALIFIER and qb in _MAVEN_QUALIFIER:
        return _cmp((_MAVEN_QUALIFIER[qa], int(ma.group(3) or 0)), (_MAVEN_QUALIFIER[qb], int(mb.group(3) or 0)))
    return None


def compare_versions(eco: str, a: str, b: str):
    """-1, 0 or 1, or None when either version cannot be read for that ecosystem."""
    if eco == "rubygems":
        return _gem_compare(a, b)
    if eco == "maven":
        return _maven_compare(a, b)
    key = _pep440_key if eco == "pip" else _semver_key
    ka, kb = key(a), key(b)
    if ka is None or kb is None:
        return None
    return _cmp(ka, kb)


_CONSTRAINT_RE = re.compile(r"^\s*(>=|<=|==|=|>|<)?\s*([^\s<>=,]+)\s*$")
_OPS = {"=": lambda c: c == 0, "==": lambda c: c == 0, ">": lambda c: c > 0, ">=": lambda c: c >= 0,
        "<": lambda c: c < 0, "<=": lambda c: c <= 0}


def in_range(eco: str, version: str, rng) -> object:
    """True or False when decided; None when the range or the version cannot be compared."""
    if not isinstance(rng, str) or not rng.strip():
        return None
    results = []
    for part in rng.split(","):
        m = _CONSTRAINT_RE.match(part)
        if not m:
            return None
        c = compare_versions(eco, version, m.group(2))
        results.append(None if c is None else _OPS[m.group(1) or "="](c))
    if False in results:
        return False
    return None if None in results else True


_PEP440_EXACT_RE = re.compile(r"^===?\s*([^\s,;*]+)$")
_NPM_EXACT_RE = re.compile(r"^[=v]*\s*(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)$")
_GO_EXACT_RE = re.compile(r"^v\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+incompatible)?$")
_GEM_EXACT_RE = re.compile(r"^=?\s*(\d+(?:\.[0-9A-Za-z]+)*)$")
_CARGO_EXACT_RE = re.compile(r"^=?\s*(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)$")
_POETRY_EXACT_RE = re.compile(r"^(?:==?)?\s*(\d+(?:\.\d+)*(?:[-_.]?[A-Za-z]+[-_.]?\d*)*(?:\+[A-Za-z0-9.]+)?)$")
_NUGET_EXACT_RE = re.compile(r"^\[?\s*(\d+(?:\.\d+){1,3}(?:-[0-9A-Za-z.-]+)?)\s*\]?$")


def pep440_exact(spec: str):
    """The pinned version of a PEP 440 specifier set, or None when it is a range."""
    for clause in (c.strip() for c in spec.split(",")):
        m = _PEP440_EXACT_RE.match(clause)
        if m and _pep440_key(m.group(1)) is not None:
            return m.group(1)
    return None


def _match(rx, text):
    m = rx.match(text.strip()) if isinstance(text, str) else None
    return m.group(1) if m and m.groups() else (text.strip() if m else None)


# --- reading the snapshot ------------------------------------------------------------------------

def _safe_rel(path: str) -> bool:
    return bool(path) and not path.startswith("/") and "\\" not in path and "\0" not in path \
        and ".." not in path.split("/")


def _decode(data: bytes):
    for bom, enc in ((b"\xef\xbb\xbf", "utf-8"), (b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be")):
        if data.startswith(bom):
            try:
                return data[len(bom):].decode(enc)
            except UnicodeDecodeError:
                return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


class Snapshot:
    """Read-only access to the normalised copy, limited to the files listed in the inventory."""

    def __init__(self, inventory: dict, policy: dict):
        self.root = Path(inventory["skill_dir"])
        if not self.root.is_dir():
            raise al.AuditError(f"snapshot folder not found: {self.root}")
        self.entries = {f["path"]: f for f in inventory["files"] if _safe_rel(f["path"])}
        self.names = {}
        for path in self.entries:
            self.names.setdefault(posixpath.dirname(path), set()).add(posixpath.basename(path).lower())
        self.max_bytes = int(policy["limits"]["max_file_bytes"])
        self._text = {}

    @property
    def files(self) -> list:
        return sorted(self.entries)

    def raw(self, path: str):
        entry = self.entries.get(path)
        if entry is None or entry.get("kind") == "symlink" or entry.get("symlink_target"):
            return None
        full = self.root.joinpath(*path.split("/"))
        try:
            if full.is_symlink() or not full.is_file() or full.stat().st_size > self.max_bytes:
                return None
            return full.read_bytes()
        except OSError:
            return None

    def text(self, path: str):
        if path not in self._text:
            data = self.raw(path)
            self._text[path] = None if data is None else _decode(data)
        return self._text[path]

    def lines(self, path: str) -> list:
        return (self.text(path) or "").splitlines()

    def has_upwards(self, folder: str, name: str) -> bool:
        """A file called `name` (lower case) in `folder` or one of its parents inside the skill."""
        while True:
            if name in self.names.get(folder, ()):
                return True
            if not folder:
                return False
            folder = posixpath.dirname(folder)


def _ancestors(folder: str) -> list:
    out = [folder]
    while folder:
        folder = posixpath.dirname(folder)
        out.append(folder)
    return out


def is_manifest(name: str) -> bool:
    return name in MANIFEST_NAMES or name.endswith(MANIFEST_SUFFIXES) or bool(REQUIREMENTS_RE.fullmatch(name))


# --- collected data ------------------------------------------------------------------------------

class Dep:
    """One occurrence of a dependency. kind: registry, remote or local; origin: manifest, lock or
    runtime; scope: run, build (names are checked, versions are not) or runner (npm runner)."""

    __slots__ = ("eco", "name", "spec", "version", "kind", "origin", "hashed", "file", "line",
                 "context", "evidence", "scope")

    def __init__(self, eco, name, *, spec="", version=None, kind="registry", origin="manifest",
                 hashed=False, file="", line=None, context="dependency", evidence="", scope="run"):
        self.eco, self.name, self.spec, self.version = eco, name, spec or "", version
        self.kind, self.origin, self.hashed, self.scope = kind, origin, hashed, scope
        self.file, self.line, self.context, self.evidence = file, line, context, evidence

    @property
    def norm(self) -> str:
        return norm_name(self.eco, self.name)

    @property
    def folder(self) -> str:
        return posixpath.dirname(self.file)

    def sort_key(self) -> tuple:
        return (self.file, self.line or 0, self.eco, self.name, self.version or "", self.spec, self.origin)

    def data(self, **extra) -> dict:
        out = {"package": al.sanitize(self.name, 200), "ecosystem": ECOSYSTEMS[self.eco][2]}
        if self.version or self.spec:
            out["version"] = al.sanitize(self.version or self.spec, 200)
        out.update({k: v for k, v in extra.items() if v is not None})
        return out


def make_finding(check_id, status, detector, *, file=None, line=None, context=None, evidence=None,
                 texts=None, severity=None, data=None) -> dict:
    f = {"check_id": check_id, "status": status, "detector": detector}
    if file:
        f["file"] = file
    if line:
        f["line"] = line
    if context:
        f["context"] = context
    if evidence:
        f["evidence"] = al.sanitize(evidence, 200)
    if texts:
        f["detail_en"], f["detail_pt"] = _clip(texts[0], 600), _clip(texts[1], 660)
    if severity:
        f["severity_override"] = severity
    if data:
        f["data"] = {k: v for k, v in data.items() if v is not None}
    return f


# --- manifests -----------------------------------------------------------------------------------

_PEP508_RE = re.compile(r"^\s*([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)\s*(\[[^\]]*\])?\s*(.*?)\s*$", re.S)
_URL_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*://|git\+|hg\+|svn\+|bzr\+|git@)", re.I)


def _is_url(s: str) -> bool:
    return bool(_URL_RE.match(s))


def _is_placeholder(s: str) -> bool:
    if s.startswith("<") or "${" in s or "{{" in s or s.startswith("$") or s.startswith("%"):
        return True
    return bool(re.fullmatch(r"\.\.\.|[A-Z][A-Z0-9_]+|\[[^\]]*\]", s))


def _is_local(s: str) -> bool:
    return s.startswith((".", "/", "~", "file:")) or bool(re.match(r"^[A-Za-z]:[\\/]", s)) \
        or s.endswith((".whl", ".tar.gz", ".tgz", ".zip", ".tar.bz2", ".gem", ".crate"))


def parse_pep508(text: str):
    """(name, specifier, url) of a PEP 508 requirement, or None. Markers are dropped."""
    m = _PEP508_RE.match(text)
    if not m:
        return None
    rest = m.group(3)
    if ";" in rest:
        rest = rest.split(";", 1)[0].strip()
    if rest.startswith("@"):
        return m.group(1), "", rest[1:].strip() or "?"
    if rest.startswith("(") and rest.endswith(")"):
        rest = rest[1:-1].strip()
    if rest and not re.match(r"^(?:===|~=|==|!=|<=|>=|<|>)", rest):
        return None
    return m.group(1), rest, None


def _egg_name(url: str) -> str:
    m = re.search(r"[#&]egg=([A-Za-z0-9._-]+)", url)
    if m:
        return m.group(1)
    tail = url.split("#", 1)[0].rstrip("/").rsplit("/", 1)[-1]
    return re.sub(r"\.git$", "", tail) or url


class Collector:
    """Reads every manifest and every run-time install or run command of a snapshot."""

    def __init__(self, snap: Snapshot):
        self.snap = snap
        self.deps = []
        self.hooks = []      # (file, line, evidence, texts, data)
        self.problems = []   # (file, line, checks, texts)
        self.parsed = set()
        self.unread_locks = {}   # ecosystem -> folders that hold an unreadable lockfile
        self.npm_declared = set()
        self._lines, self._cursor = {}, {}

    # helpers
    def add(self, dep: Dep) -> None:
        if dep.name and len(dep.name) <= 214:
            if dep.line and not dep.evidence:
                lines = self.snap.lines(dep.file)
                dep.evidence = lines[dep.line - 1] if dep.line <= len(lines) else ""
            self.deps.append(dep)

    def problem(self, file, checks, key, line=None, **values) -> None:
        values.setdefault("file", _show(file, 200))
        self.problems.append((file, line, tuple(checks), _texts(key, **values)))
        lock_eco = LOCK_ECOSYSTEM.get(posixpath.basename(file).lower())
        if lock_eco:
            self.unread_locks.setdefault(lock_eco, set()).add(posixpath.dirname(file))

    def hook(self, file, line, key, evidence="", data=None, **values) -> None:
        if line and not evidence:
            lines = self.snap.lines(file)
            evidence = lines[line - 1] if line <= len(lines) else ""
        self.hooks.append((file, line, evidence, _texts(key, **values), data))

    def line_of(self, path, needle, start=1):
        if not needle:
            return None
        lines = self._lines.get(path)
        if lines is None:
            lines = self._lines[path] = self.snap.lines(path)
        for i in range(max(start, 1) - 1, len(lines)):
            if needle in lines[i]:
                return i + 1
        return None

    def next_line(self, path, needle):
        """line_of for entries that usually appear in file order (lockfiles)."""
        cursor = self._cursor.get(path, 1)
        line = self.line_of(path, needle, cursor) or (self.line_of(path, needle) if cursor > 1 else None)
        if line:
            self._cursor[path] = line
        return line

    def _text_or_problem(self, path, checks=(SU01, SU02, SU03)):
        text = self.snap.text(path)
        if text is None:
            self.problem(path, checks, "unreadable")
        return text

    def _toml(self, path, text, checks=(SU01, SU02, SU03)):
        if tomllib is None:
            self.problem(path, checks, "toml")
            return None
        try:
            data = tomllib.loads(text)
        except (ValueError, TypeError) as e:
            self.problem(path, checks, "parse", error=_show(e, 120))
            return None
        return data

    def _json(self, path, text, checks=(SU01, SU02, SU03)):
        try:
            return json.loads(text, parse_constant=_reject_constant)
        except ValueError as e:
            self.problem(path, checks, "parse", error=_show(e, 120))
            return None

    # dispatch
    def collect(self) -> None:
        for path in self.snap.files:
            if path in self.parsed:
                continue
            name = posixpath.basename(path).lower()
            parser = self._parser_for(name)
            if parser:
                self.parsed.add(path)
                parser(path)
            elif is_manifest(name):
                self._unparsed(path, name)
        for path in self.snap.files:
            entry = self.snap.entries[path]
            name = posixpath.basename(path).lower()
            if entry.get("is_text") and name not in LOCK_ECOSYSTEM:
                self.scan_commands(path, entry)
        self.npm_declared = {d.norm for d in self.deps if d.eco == "npm" and d.origin != "runtime"}

    def _parser_for(self, name: str):
        if name == "manifest.in":
            return None
        if REQUIREMENTS_RE.fullmatch(name) or name == "constraints.txt" or name.endswith(".in"):
            return self.parse_requirements
        table = {
            "pyproject.toml": self.parse_pyproject, "poetry.lock": self.parse_poetry_lock,
            "pdm.lock": self.parse_poetry_lock, "uv.lock": self.parse_uv_lock,
            "pipfile.lock": self.parse_pipfile_lock, "pipfile": self.parse_pipfile,
            "setup.py": self.parse_setup_py, "setup.cfg": self.parse_setup_cfg,
            "package.json": self.parse_package_json, "package-lock.json": self.parse_package_lock,
            "npm-shrinkwrap.json": self.parse_package_lock, "yarn.lock": self.parse_yarn_lock,
            "pnpm-lock.yaml": self.parse_pnpm_lock, "go.mod": self.parse_go_mod,
            "gemfile.lock": self.parse_gemfile_lock, "cargo.lock": self.parse_cargo_lock,
            "composer.lock": self.parse_composer_lock, "pom.xml": self.parse_pom,
            "packages.config": self.parse_packages_config, "packages.lock.json": self.parse_nuget_lock,
        }
        if name in table:
            return table[name]
        if name.endswith((".csproj", ".fsproj", ".vbproj")):
            return self.parse_csproj
        return None

    def _unparsed(self, path: str, name: str) -> None:
        folder = posixpath.dirname(path)
        if name == "go.sum" and "go.mod" in self.snap.names.get(folder, ()):
            return
        lock = COMPANION_LOCK.get(name) or ("gemfile.lock" if name.endswith(".gemspec") else None)
        if lock and self.snap.has_upwards(folder, lock):
            return
        self.problem(path, (SU01, SU02, SU03), "unsupported")

    # Python
    def _pip(self, path, line, text, *, origin="manifest", scope="run", hashed=False, context="dependency"):
        """Add one PEP 508 requirement (or a URL requirement)."""
        s = text.strip()
        if not s or _is_placeholder(s):
            return
        if _is_url(s):
            self.add(Dep("pip", _egg_name(s), spec=s, kind="remote", origin=origin, file=path, line=line,
                         context=context, scope=scope))
            return
        if _is_local(s):
            return
        parsed = parse_pep508(s)
        if parsed is None:
            return
        name, spec, url = parsed
        if url:
            kind = "local" if _is_local(url) else "remote"
            if kind == "remote":
                self.add(Dep("pip", name, spec=url, kind=kind, origin=origin, file=path, line=line,
                             context=context, scope=scope))
            return
        self.add(Dep("pip", name, spec=spec, version=pep440_exact(spec), origin=origin, hashed=hashed,
                     file=path, line=line, context=context, scope=scope))

    def parse_requirements(self, path: str, _depth: int = 0) -> None:
        text = self._text_or_problem(path)
        if text is None:
            return
        folder = posixpath.dirname(path)
        for line_no, line in _requirement_lines(text):
            m = re.match(r"^(-r|--requirement|-c|--constraint)(?:\s*=\s*|\s+|(?=[^-\s]))(\S+)", line)
            if m:
                self._include(path, line_no, folder, m.group(2), _depth)
                continue
            m = re.match(r"^(-e|--editable)(?:\s*=\s*|\s+)(\S+)", line)
            if m:
                target = m.group(2)
                if _is_url(target):
                    self.add(Dep("pip", _egg_name(target), spec=target, kind="remote", file=path, line=line_no))
                continue
            if line.startswith("-"):
                continue
            opt = re.search(r"\s--?[A-Za-z]", line)
            requirement = line[: opt.start()] if opt else line
            hashed = bool(opt) and "--hash" in line[opt.start():]
            self._pip(path, line_no, requirement, hashed=hashed)

    def _include(self, path, line_no, folder, target, depth) -> None:
        if _is_url(target):
            self.add(Dep("pip", target, spec=target, kind="remote", file=path, line=line_no))
            return
        resolved = posixpath.normpath(posixpath.join(folder, target))
        if resolved.startswith("../") or resolved == ".." or target.startswith("/") \
                or resolved not in self.snap.entries:
            self.problem(path, (SU01, SU02, SU03), "include", line=line_no, target=_show(target, 120))
            return
        if resolved not in self.parsed and depth < 10:
            self.parsed.add(resolved)
            self.parse_requirements(resolved, depth + 1)

    def parse_pyproject(self, path: str) -> None:
        checks = (SU01, SU02, SU03, SU04)
        text = self._text_or_problem(path, checks)
        data = self._toml(path, text, checks) if text is not None else None
        if not isinstance(data, dict):
            return
        project = data.get("project") if isinstance(data.get("project"), dict) else {}
        lists = [project.get("dependencies")]
        optional = project.get("optional-dependencies")
        if isinstance(optional, dict):
            lists += [optional[k] for k in sorted(optional)]
        groups = data.get("dependency-groups")
        if isinstance(groups, dict):
            lists += [groups[k] for k in sorted(groups)]
        for items in lists:
            for item in items if isinstance(items, list) else []:
                if isinstance(item, str):
                    self._pip(path, self.line_of(path, item), item)
        build = data.get("build-system") if isinstance(data.get("build-system"), dict) else {}
        for item in build.get("requires") or []:
            if isinstance(item, str):
                self._pip(path, self.line_of(path, item), item, scope="build")
        tool = data.get("tool") if isinstance(data.get("tool"), dict) else {}
        poetry = tool.get("poetry") if isinstance(tool.get("poetry"), dict) else {}
        tables = [poetry.get("dependencies"), poetry.get("dev-dependencies")]
        pgroups = poetry.get("group")
        if isinstance(pgroups, dict):
            tables += [g.get("dependencies") for _, g in sorted(pgroups.items()) if isinstance(g, dict)]
        for table in tables:
            if isinstance(table, dict):
                for name in sorted(table):
                    if name.lower() != "python":
                        self._poetry_dep(path, name, table[name])
        self._python_build_hooks(path, build, tool)

    def _poetry_dep(self, path, name, value) -> None:
        line = self.line_of(path, name)
        if isinstance(value, list):
            value = value[0] if len(value) == 1 else {"version": "<several constraints>"}
        if isinstance(value, dict):
            if value.get("path"):
                return
            if value.get("git") or value.get("url"):
                self.add(Dep("pip", name, spec=str(value.get("git") or value.get("url")), kind="remote",
                             file=path, line=line))
                return
            value = value.get("version", "")
        spec = value if isinstance(value, str) else ""
        version = None if spec.strip() in ("", "*") else _match(_POETRY_EXACT_RE, spec)
        if version is not None and _pep440_key(version) is None:
            version = None
        self.add(Dep("pip", name, spec=spec, version=version, file=path, line=line))

    def _python_build_hooks(self, path, build, tool) -> None:
        backend = build.get("build-backend")
        if build.get("backend-path"):
            self.hook(path, self.line_of(path, "backend-path"), "backend_path")
        elif isinstance(backend, str) and backend.strip() not in STANDARD_BACKENDS:
            self.hook(path, self.line_of(path, "build-backend"), "backend", backend=_show(backend))
        hatch = tool.get("hatch") if isinstance(tool.get("hatch"), dict) else {}
        places = []
        hb = hatch.get("build") if isinstance(hatch.get("build"), dict) else {}
        places.append(("tool.hatch.build.hooks", hb.get("hooks")))
        targets = hb.get("targets") if isinstance(hb.get("targets"), dict) else {}
        for tname in sorted(targets):
            if isinstance(targets[tname], dict):
                places.append((f"tool.hatch.build.targets.{tname}.hooks", targets[tname].get("hooks")))
        hm = hatch.get("metadata") if isinstance(hatch.get("metadata"), dict) else {}
        places.append(("tool.hatch.metadata.hooks", hm.get("hooks")))
        for where, hooks in places:
            if isinstance(hooks, dict):
                for hname in sorted(hooks):
                    conf = hooks[hname]
                    if hname == "custom" or (isinstance(conf, dict) and conf.get("path")):
                        self.hook(path, self.line_of(path, "hooks"), "build_hook", where=f"{where}.{hname}")
        poetry = tool.get("poetry") if isinstance(tool.get("poetry"), dict) else {}
        pbuild = poetry.get("build")
        if isinstance(pbuild, str) or (isinstance(pbuild, dict) and pbuild.get("script")):
            self.hook(path, self.line_of(path, "build"), "build_hook", where="tool.poetry.build")
        setuptools = tool.get("setuptools") if isinstance(tool.get("setuptools"), dict) else {}
        if setuptools.get("cmdclass"):
            self.hook(path, self.line_of(path, "cmdclass"), "build_hook", where="tool.setuptools.cmdclass")
        pdm = tool.get("pdm") if isinstance(tool.get("pdm"), dict) else {}
        pdm_build = pdm.get("build") if isinstance(pdm.get("build"), dict) else {}
        folder = posixpath.dirname(path)
        if pdm_build.get("custom-hook") or (isinstance(backend, str) and backend.startswith("pdm")
                                            and "pdm_build.py" in self.snap.names.get(folder, ())):
            self.hook(path, self.line_of(path, "pdm"), "build_hook", where="pdm build hook")

    def parse_poetry_lock(self, path: str) -> None:
        text = self._text_or_problem(path)
        data = self._toml(path, text) if text is not None else None
        if not isinstance(data, dict):
            return
        meta_files = (data.get("metadata") or {}).get("files") if isinstance(data.get("metadata"), dict) else None
        for pkg in data.get("package") or []:
            if not isinstance(pkg, dict) or not isinstance(pkg.get("name"), str):
                continue
            source = pkg.get("source") if isinstance(pkg.get("source"), dict) else {}
            if source.get("type") in ("directory", "file"):
                continue
            files = pkg.get("files") or (meta_files or {}).get(pkg["name"]) or []
            hashed = any(isinstance(f, dict) and f.get("hash") for f in files) or \
                (source.get("type") == "git" and bool(source.get("resolved_reference")))
            version = pkg.get("version") if isinstance(pkg.get("version"), str) else None
            self.add(Dep("pip", pkg["name"], spec=version or "", version=version, origin="lock", hashed=hashed,
                         file=path, line=self.next_line(path, f'name = "{pkg["name"]}"')))

    def parse_uv_lock(self, path: str) -> None:
        text = self._text_or_problem(path)
        data = self._toml(path, text) if text is not None else None
        if not isinstance(data, dict):
            return
        for pkg in data.get("package") or []:
            if not isinstance(pkg, dict) or not isinstance(pkg.get("name"), str):
                continue
            source = pkg.get("source") if isinstance(pkg.get("source"), dict) else {}
            if any(k in source for k in ("editable", "virtual", "directory", "path")):
                continue
            sdist = pkg.get("sdist") if isinstance(pkg.get("sdist"), dict) else {}
            wheels = pkg.get("wheels") if isinstance(pkg.get("wheels"), list) else []
            hashed = bool(sdist.get("hash")) or any(isinstance(w, dict) and w.get("hash") for w in wheels) \
                or "git" in source
            version = pkg.get("version") if isinstance(pkg.get("version"), str) else None
            self.add(Dep("pip", pkg["name"], spec=version or "", version=version, origin="lock", hashed=hashed,
                         file=path, line=self.next_line(path, f'name = "{pkg["name"]}"')))

    def parse_pipfile_lock(self, path: str) -> None:
        text = self._text_or_problem(path)
        data = self._json(path, text) if text is not None else None
        if not isinstance(data, dict):
            return
        for section in ("default", "develop"):
            table = data.get(section)
            for name in sorted(table) if isinstance(table, dict) else []:
                entry = table[name] if isinstance(table[name], dict) else {}
                line = self.line_of(path, f'"{name}"')
                if entry.get("path") or entry.get("file"):
                    continue
                if entry.get("git"):
                    self.add(Dep("pip", name, spec=str(entry["git"]), kind="remote", origin="lock", hashed=True,
                                 file=path, line=line))
                    continue
                spec = entry.get("version") if isinstance(entry.get("version"), str) else ""
                self.add(Dep("pip", name, spec=spec, version=pep440_exact(spec), origin="lock",
                             hashed=bool(entry.get("hashes")), file=path, line=line))

    def parse_pipfile(self, path: str) -> None:
        text = self._text_or_problem(path)
        data = self._toml(path, text) if text is not None else None
        if not isinstance(data, dict):
            return
        for section in ("packages", "dev-packages"):
            table = data.get(section)
            for name in sorted(table) if isinstance(table, dict) else []:
                value, line = table[name], self.line_of(path, name)
                if isinstance(value, dict):
                    if value.get("path") or value.get("file"):
                        continue
                    if value.get("git"):
                        self.add(Dep("pip", name, spec=str(value["git"]), kind="remote", file=path, line=line))
                        continue
                    value = value.get("version", "")
                spec = value if isinstance(value, str) and value.strip() != "*" else ""
                self.add(Dep("pip", name, spec=spec, version=pep440_exact(spec), file=path, line=line))

    def parse_setup_py(self, path: str) -> None:
        checks = (SU01, SU02, SU03, SU04)
        text = self._text_or_problem(path, checks)
        if text is None:
            return
        try:
            tree = ast.parse(text, filename="setup.py")
        except (SyntaxError, ValueError) as e:
            self.problem(path, checks, "parse", error=_show(e, 120))
            return
        cmdclass_lines = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.keyword) and node.arg == "cmdclass":
                cmdclass_lines.add(node.value.lineno)
            elif isinstance(node, ast.Dict):
                for key in node.keys:
                    if isinstance(key, ast.Constant) and key.value == "cmdclass":
                        cmdclass_lines.add(key.lineno)
            elif isinstance(node, ast.ClassDef):
                for base in node.bases:
                    base_name = _dotted(base).rsplit(".", 1)[-1]
                    if base_name in SETUP_COMMAND_BASES:
                        self.hook(path, node.lineno, "command_class", base=base_name)
            elif isinstance(node, ast.Call) and _dotted(node.func).rsplit(".", 1)[-1] == "setup":
                for kw in node.keywords:
                    if kw.arg in ("install_requires", "extras_require", "setup_requires", "tests_require"):
                        self._setup_requires(path, kw)
        for line in sorted(cmdclass_lines):
            self.hook(path, line, "cmdclass")

    def _setup_requires(self, path, kw) -> None:
        try:
            value = ast.literal_eval(kw.value)
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            self.problem(path, (SU01, SU02, SU03), "dynamic", line=kw.value.lineno)
            return
        items = []
        if isinstance(value, dict):
            for key in sorted(value, key=str):
                items += [value[key]] if isinstance(value[key], str) else list(value[key] or [])
        elif isinstance(value, str):
            items = value.splitlines()
        else:
            items = list(value or [])
        scope = "build" if kw.arg == "setup_requires" else "run"
        for item in items:
            if isinstance(item, str) and item.strip():
                self._pip(path, self.line_of(path, item.strip()) or kw.value.lineno, item, scope=scope)

    def parse_setup_cfg(self, path: str) -> None:
        checks = (SU01, SU02, SU03, SU04)
        text = self._text_or_problem(path, checks)
        if text is None:
            return
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            parser.read_string(text)
        except configparser.Error as e:
            self.problem(path, checks, "parse", error=_show(str(e).splitlines()[0], 120))
            return
        values = []
        if parser.has_section("options"):
            for key, scope in (("install_requires", "run"), ("setup_requires", "build")):
                if parser.has_option("options", key):
                    values.append((parser.get("options", key), scope))
            if parser.has_option("options", "cmdclass"):
                self.hook(path, self.line_of(path, "cmdclass"), "cfg_cmdclass")
        if parser.has_section("options.extras_require"):
            for key in sorted(parser.options("options.extras_require")):
                values.append((parser.get("options.extras_require", key), "run"))
        for value, scope in values:
            for item in value.splitlines():
                item = item.split("#", 1)[0].strip()
                if item:
                    self._pip(path, self.line_of(path, item), item, scope=scope)

    # JavaScript
    def parse_package_json(self, path: str) -> None:
        checks = (SU01, SU02, SU03, SU04)
        text = self._text_or_problem(path, checks)
        data = self._json(path, text, checks) if text is not None else None
        if not isinstance(data, dict):
            return
        for section in NPM_DEP_SECTIONS:
            table = data.get(section)
            start = self.line_of(path, f'"{section}"') or 1
            for name in sorted(table) if isinstance(table, dict) else []:
                spec = table[name] if isinstance(table[name], str) else ""
                self._npm(path, self.line_of(path, f'"{name}"', start), name, spec)
        scripts = data.get("scripts") if isinstance(data.get("scripts"), dict) else {}
        start = self.line_of(path, '"scripts"') or 1
        for script in NPM_LIFECYCLE:
            if isinstance(scripts.get(script), str):
                self.hook(path, self.line_of(path, f'"{script}"', start), "npm_script", script=script,
                          command=_show(scripts[script], 160))
        folder = posixpath.dirname(path)
        if "binding.gyp" in self.snap.names.get(folder, ()) and not (
                isinstance(scripts.get("install"), str) or isinstance(scripts.get("preinstall"), str)):
            self.hook(path, None, "binding_gyp")

    def _npm(self, path, line, name, spec, *, origin="manifest", context="dependency", scope="run") -> None:
        spec = spec.strip()
        if spec.startswith("npm:"):
            alias = _split_npm(spec[4:])
            if alias:
                name, spec = alias
        if spec.startswith(("file:", "link:", "workspace:", "portal:", ".", "/", "~")):
            return
        if _is_url(spec) or spec.startswith(("github:", "gitlab:", "bitbucket:", "gist:")) \
                or re.fullmatch(r"[\w.-]+/[\w.-]+(?:#.*)?", spec):
            self.add(Dep("npm", name, spec=spec, kind="remote", origin=origin, file=path, line=line,
                         context=context, scope=scope))
            return
        self.add(Dep("npm", name, spec=spec, version=_match(_NPM_EXACT_RE, spec), origin=origin,
                     file=path, line=line, context=context, scope=scope))

    def parse_package_lock(self, path: str) -> None:
        text = self._text_or_problem(path, (SU01, SU02, SU03, SU04))
        data = self._json(path, text, (SU01, SU02, SU03, SU04)) if text is not None else None
        if not isinstance(data, dict):
            return
        packages = data.get("packages")
        entries = []
        if isinstance(packages, dict):
            for key in sorted(packages):
                entry = packages[key]
                if not key or "node_modules/" not in key or not isinstance(entry, dict) or entry.get("link"):
                    continue
                name = entry.get("name") if isinstance(entry.get("name"), str) else key.rsplit("node_modules/", 1)[1]
                entries.append((name, entry, f'"{key}"'))
        else:
            def walk(deps):
                for name in sorted(deps) if isinstance(deps, dict) else []:
                    entry = deps[name]
                    if isinstance(entry, dict):
                        entries.append((name, entry, f'"{name}": {{'))
                        walk(entry.get("dependencies"))
            walk(data.get("dependencies"))
        for name, entry, needle in entries:
            line = self.next_line(path, needle)
            version = entry.get("version") if isinstance(entry.get("version"), str) else ""
            if version.startswith(("file:", "link:")):
                continue
            if _is_url(version) or version.startswith(("github:", "git")):
                self.add(Dep("npm", name, spec=version, kind="remote", origin="lock", hashed=True,
                             file=path, line=line))
                continue
            self.add(Dep("npm", name, spec=version, version=_match(_NPM_EXACT_RE, version), origin="lock",
                         hashed=bool(entry.get("integrity")), file=path, line=line))
            if entry.get("hasInstallScript"):
                self.hook(path, line, "lock_script", name=_show(name), version=_show(version, 40),
                          data={"package": name, "version": version or None, "ecosystem": "npm"})

    def parse_yarn_lock(self, path: str) -> None:
        """yarn.lock, classic (v1) and Berry formats, read line by line."""
        text = self._text_or_problem(path)
        if text is None:
            return
        entries = []
        for n, raw in enumerate(text.splitlines(), 1):
            if not raw.strip() or raw.lstrip().startswith("#"):
                continue
            if not raw.startswith(" "):
                header = raw.rstrip()
                if header.endswith(":") and not header.startswith("__metadata"):
                    descriptors = [d.strip().strip('"') for d in header[:-1].split(",") if d.strip()]
                    entries.append({"line": n, "descriptor": descriptors[0] if descriptors else "",
                                    "version": None, "hashed": False})
                else:
                    entries.append(None)
                continue
            if not entries or entries[-1] is None or raw.startswith("    "):
                continue
            key, _, value = raw.strip().partition(" ")
            key, value = key.rstrip(":"), value.strip().strip('"')
            if key == "version":
                entries[-1]["version"] = value
            elif key in ("integrity", "checksum") and value:
                entries[-1]["hashed"] = True
        for entry in entries:
            if not entry or not entry["descriptor"]:
                continue
            split = _split_npm(entry["descriptor"].split("@npm:", 1)[0]) if "@npm:" in entry["descriptor"] else None
            at = entry["descriptor"].find("@", 1)
            name, rng = (entry["descriptor"][:at], entry["descriptor"][at + 1:]) if at > 0 else (entry["descriptor"], "")
            if split:
                name = split[0]
            protocol = rng.split(":", 1)[0] if ":" in rng else ""
            if protocol in ("workspace", "portal", "link", "file", "exec"):
                continue
            version = entry["version"] or ""
            if protocol in ("git", "git+https", "git+ssh", "github", "https", "http") or _is_url(rng):
                self.add(Dep("npm", name, spec=rng, kind="remote", origin="lock", hashed=entry["hashed"],
                             file=path, line=entry["line"]))
                continue
            self.add(Dep("npm", name, spec=version, version=_match(_NPM_EXACT_RE, version), origin="lock",
                         hashed=entry["hashed"], file=path, line=entry["line"]))

    def parse_pnpm_lock(self, path: str) -> None:
        """The 'packages' section of pnpm-lock.yaml (lockfile formats 5 to 9), read line by line."""
        text = self._text_or_problem(path)
        if text is None:
            return
        section, entries = None, []
        for n, raw in enumerate(text.splitlines(), 1):
            if raw and not raw.startswith(" "):
                section = raw.rstrip()
                continue
            if section != "packages:":
                continue
            m = re.match(r"^  (?! )(.+?):\s*$", raw)
            if m:
                entries.append([m.group(1).strip().strip("'\""), n, False])
            elif entries and "integrity:" in raw:
                entries[-1][2] = True
        for key, line, hashed in entries:
            key = key.lstrip("/").split("(", 1)[0]
            old_style = re.match(r"^((?:@[^/@]+/)?[^/@]+)/(\d[^/]*)$", key)  # format 5: name/version_peers
            if old_style:
                name, version = old_style.group(1), old_style.group(2).split("_", 1)[0]
            else:
                at = key.find("@", 1)
                name, version = (key[:at], key[at + 1:]) if at > 0 else key.rpartition("/")[::2]
            if not name:
                continue
            if _is_url(version) or re.match(r"^[\w.-]+\.[a-z]{2,}/", name):
                self.add(Dep("npm", name, spec=version, kind="remote", origin="lock", hashed=hashed,
                             file=path, line=line))
                continue
            if version.startswith(("file:", "link:")):
                continue
            self.add(Dep("npm", name, spec=version, version=_match(_NPM_EXACT_RE, version), origin="lock",
                         hashed=hashed, file=path, line=line))

    # Go, Ruby, Rust, PHP
    def parse_go_mod(self, path: str) -> None:
        text = self._text_or_problem(path)
        if text is None:
            return
        hashed = "go.sum" in self.snap.names.get(posixpath.dirname(path), ())
        block, requires, replaced = None, [], {}
        for n, raw in enumerate(text.splitlines(), 1):
            line = raw.split("//", 1)[0].strip()
            if not line:
                continue
            if block:
                if line == ")":
                    block = None
                    continue
                body = line
            else:
                m = re.match(r"^(require|replace|exclude|retract|tool|godebug|ignore)\s*(\(?)\s*(.*)$", line)
                if not m:
                    continue
                if m.group(2):
                    block = m.group(1)
                    if not m.group(3):
                        continue
                body, block_kind = m.group(3), m.group(1)
                if not block:
                    self._go_line(block_kind, body, n, requires, replaced)
                    continue
            self._go_line(block, body, n, requires, replaced)
        for mod, version, n in requires:
            target = replaced.get(mod)
            if target == "local":
                continue
            if target:
                mod, version = target
            exact = version if _GO_EXACT_RE.match(version) else None
            self.add(Dep("go", mod, spec=version, version=exact, hashed=hashed, file=path, line=n))

    @staticmethod
    def _go_line(kind, body, n, requires, replaced) -> None:
        parts = [p.strip('"') for p in body.split()]
        if kind == "require" and len(parts) >= 2:
            requires.append((parts[0], parts[1], n))
        elif kind == "replace" and "=>" in parts:
            i = parts.index("=>")
            old, new = parts[:i], parts[i + 1:]
            if old and new:
                replaced[old[0]] = "local" if new[0].startswith((".", "/")) or len(new) < 2 else (new[0], new[1])

    def parse_gemfile_lock(self, path: str) -> None:
        text = self._text_or_problem(path)
        if text is None:
            return
        section, in_specs, specs, checksums = None, False, [], set()
        for n, raw in enumerate(text.splitlines(), 1):
            if raw and not raw.startswith(" "):
                section, in_specs = raw.strip(), False
                continue
            if section in ("GEM", "GIT", "PATH") and raw.strip() == "specs:":
                in_specs = True
                continue
            m = re.match(r"^    ([^\s(]+) \(([^)]+)\)\s*$", raw)
            if in_specs and m:
                specs.append((m.group(1), m.group(2), n, section))
            m = re.match(r"^  ([^\s(]+) \(([^)]+)\) sha256=", raw)
            if section == "CHECKSUMS" and m:
                checksums.add((m.group(1), m.group(2)))
        for name, full, n, sect in specs:
            if sect == "PATH":
                continue
            version = full.split("-", 1)[0]
            if sect == "GIT":
                self.add(Dep("rubygems", name, spec=full, kind="remote", origin="lock", hashed=True, file=path, line=n))
                continue
            exact = version if _GEM_EXACT_RE.match(version) else None
            self.add(Dep("rubygems", name, spec=full, version=exact, origin="lock",
                         hashed=(name, full) in checksums, file=path, line=n))

    def parse_cargo_lock(self, path: str) -> None:
        text = self._text_or_problem(path)
        data = self._toml(path, text) if text is not None else None
        if not isinstance(data, dict):
            return
        for pkg in data.get("package") or []:
            if not isinstance(pkg, dict) or not isinstance(pkg.get("name"), str):
                continue
            source = pkg.get("source")
            if not isinstance(source, str):
                continue
            version = pkg.get("version") if isinstance(pkg.get("version"), str) else None
            hashed = bool(pkg.get("checksum")) or source.startswith("git+")
            self.add(Dep("rust", pkg["name"], spec=version or "", version=version, origin="lock", hashed=hashed,
                         file=path, line=self.next_line(path, f'name = "{pkg["name"]}"')))

    def parse_composer_lock(self, path: str) -> None:
        text = self._text_or_problem(path)
        data = self._json(path, text) if text is not None else None
        if not isinstance(data, dict):
            return
        for section in ("packages", "packages-dev"):
            for pkg in data.get(section) or []:
                if not isinstance(pkg, dict) or not isinstance(pkg.get("name"), str):
                    continue
                raw = pkg.get("version") if isinstance(pkg.get("version"), str) else ""
                version = raw[1:] if re.match(r"^v\d", raw) else raw
                if not re.match(r"^\d", version):
                    version = None
                dist = pkg.get("dist") if isinstance(pkg.get("dist"), dict) else {}
                self.add(Dep("composer", pkg["name"], spec=raw, version=version, origin="lock",
                             hashed=bool(dist.get("shasum")), file=path,
                             line=self.next_line(path, f'"name": "{pkg["name"]}"')))

    # Java and .NET
    def _xml(self, path):
        checks = (SU01, SU02, SU03)
        data = self.snap.raw(path)
        text = self.snap.text(path)
        if data is None or text is None:
            self.problem(path, checks, "unreadable")
            return None
        if re.search(r"<!DOCTYPE|<!ENTITY", text, re.I):
            self.problem(path, checks, "xml_dtd")
            return None
        parser = ET.XMLParser()
        try:
            expat = parser.parser
            expat.StartDoctypeDeclHandler = _reject_dtd
            expat.EntityDeclHandler = _reject_dtd
        except AttributeError:  # pragma: no cover - non-CPython parser
            pass
        try:
            parser.feed(data)
            return parser.close()
        except (ET.ParseError, ValueError) as e:
            self.problem(path, checks, "parse", error=_show(e, 120))
            return None

    def parse_pom(self, path: str) -> None:
        root = self._xml(path)
        if root is None:
            return
        props = {}
        for child in _children(root, "properties"):
            for prop in list(child):
                props[_tag(prop)] = (prop.text or "").strip()
        for key in ("version", "groupId"):
            node = _child(root, key)
            if node is not None and node.text:
                props[f"project.{key}"] = node.text.strip()
        parent = _child(root, "parent")
        if parent is not None and _child_text(parent, "version"):
            props["project.parent.version"] = _child_text(parent, "version")
        managed = {}
        for dm in _children(root, "dependencyManagement"):
            for deps in _children(dm, "dependencies"):
                for dep in _children(deps, "dependency"):
                    key = f"{_child_text(dep, 'groupId')}:{_child_text(dep, 'artifactId')}"
                    managed[key] = _child_text(dep, "version")
        for deps in _children(root, "dependencies"):
            for dep in _children(deps, "dependency"):
                group, artifact = _child_text(dep, "groupId"), _child_text(dep, "artifactId")
                if not group or not artifact:
                    continue
                name = f"{_resolve(group, props)}:{_resolve(artifact, props)}"
                raw = _child_text(dep, "version") or managed.get(name) or ""
                spec = _resolve(raw, props)
                version = None
                if spec and "$" not in spec:
                    m = re.fullmatch(r"\[\s*([^,\[\]()\s]+)\s*\]", spec)
                    if m:
                        version = m.group(1)
                    elif not re.search(r"[\[\](),]", spec):
                        version = spec
                self.add(Dep("maven", name, spec=spec, version=version, file=path,
                             line=self.line_of(path, f"<artifactId>{artifact}</artifactId>")))

    def parse_csproj(self, path: str) -> None:
        root = self._xml(path)
        if root is None:
            return
        hashed = "packages.lock.json" in self.snap.names.get(posixpath.dirname(path), ())
        for node in root.iter():
            if _tag(node) != "PackageReference":
                continue
            name = node.get("Include") or node.get("Update")
            if not name:
                continue
            spec = node.get("Version") or node.get("VersionOverride") or _child_text(node, "Version") or ""
            version = _match(_NUGET_EXACT_RE, spec) if spec else None
            self.add(Dep("nuget", name, spec=spec, version=version, hashed=hashed, file=path,
                         line=self.line_of(path, f'"{name}"')))

    def parse_packages_config(self, path: str) -> None:
        root = self._xml(path)
        if root is None:
            return
        for node in root.iter():
            if _tag(node) == "package" and node.get("id"):
                spec = node.get("version") or ""
                self.add(Dep("nuget", node.get("id"), spec=spec, version=_match(_NUGET_EXACT_RE, spec),
                             file=path, line=self.line_of(path, f'"{node.get("id")}"')))

    def parse_nuget_lock(self, path: str) -> None:
        text = self._text_or_problem(path)
        data = self._json(path, text) if text is not None else None
        if not isinstance(data, dict) or not isinstance(data.get("dependencies"), dict):
            return
        seen = set()
        for framework in sorted(data["dependencies"]):
            table = data["dependencies"][framework]
            for name in sorted(table) if isinstance(table, dict) else []:
                entry = table[name] if isinstance(table[name], dict) else {}
                version = entry.get("resolved") if isinstance(entry.get("resolved"), str) else None
                if entry.get("type") == "Project" or (name, version) in seen:
                    continue
                seen.add((name, version))
                self.add(Dep("nuget", name, spec=version or "", version=version, origin="lock",
                             hashed=bool(entry.get("contentHash")), file=path,
                             line=self.line_of(path, f'"{name}"')))

    # run-time commands
    def scan_commands(self, path: str, entry: dict) -> None:
        text = self.snap.text(path)
        if text is None:
            return
        markdown = entry.get("kind") == "markdown" or path.lower().endswith((".md", ".markdown", ".mdx"))
        default = "code" if entry.get("kind") == "code" else "data"
        segments = _markdown_segments(text) if markdown else _plain_segments(text, default)
        # In source code of non-shell languages a command only exists inside a string literal, so
        # bare words on a code line (for example a table of tool names) are not read as commands.
        raw_ok = markdown or default == "data" or (entry.get("language") or "") in _SHELL_LANGUAGES
        seen = set()
        for line_no, segment, context in segments:
            for tool, kind, args in find_commands(segment, raw=raw_ok):
                for dep in runtime_deps(tool, kind, args, prose=context in ("md_prose", "md_comment")):
                    key = (line_no, dep.eco, dep.name, dep.spec, dep.kind)
                    if key in seen:
                        continue
                    seen.add(key)
                    dep.file, dep.line, dep.context, dep.origin = path, line_no, context, "runtime"
                    self.add(dep)
        if entry.get("language") == "python" or path.endswith(".py"):
            self._inline_metadata(path, text)

    def _inline_metadata(self, path: str, text: str) -> None:
        """PEP 723 inline script metadata: dependencies installed when the script is run."""
        for m in re.finditer(r"(?m)^# /// script\s*$\n((?:^#(?:| .*)$\n)+?)^# ///\s*$", text):
            start = text.count("\n", 0, m.start()) + 1
            body = "\n".join(line[2:] if line.startswith("# ") else line[1:]
                             for line in m.group(1).splitlines())
            if tomllib is None:
                self.problem(path, (SU01, SU02, SU03), "toml", line=start)
                continue
            try:
                data = tomllib.loads(body)
            except (ValueError, TypeError) as e:
                self.problem(path, (SU01, SU02, SU03), "parse", line=start, error=_show(e, 120))
                continue
            for item in data.get("dependencies") or []:
                if isinstance(item, str):
                    self._pip(path, self.line_of(path, item, start) or start, item, origin="runtime",
                              context="code")


def _reject_constant(name):
    raise ValueError(f"non-standard JSON constant {name}")


def _reject_dtd(*_args):
    raise ValueError("DTDs and entities are not accepted")


def _tag(node) -> str:
    return node.tag.rsplit("}", 1)[-1] if isinstance(node.tag, str) else ""


def _children(node, name) -> list:
    return [c for c in list(node) if _tag(c) == name]


def _child(node, name):
    found = _children(node, name)
    return found[0] if found else None


def _child_text(node, name) -> str:
    c = _child(node, name)
    return (c.text or "").strip() if c is not None else ""


def _resolve(value: str, props: dict, depth: int = 0) -> str:
    if depth > 5 or "${" not in value:
        return value
    out = re.sub(r"\$\{([^}]+)\}", lambda m: props.get(m.group(1), m.group(0)), value)
    return out if out == value else _resolve(out, props, depth + 1)


def _dotted(node) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return ""


def _split_npm(token: str):
    """(name, version spec) of 'name', 'name@spec' or '@scope/name@spec'."""
    at = token.find("@", 1)
    name, spec = (token, "") if at < 0 else (token[:at], token[at + 1:])
    if not re.fullmatch(r"(?:@[A-Za-z0-9][\w.~-]*/)?[A-Za-z0-9][\w.~-]*", name):
        return None
    return name, spec


def _requirement_lines(text: str) -> list:
    """Logical lines of a requirements file: continuations joined, comments removed."""
    out, buf, start = [], "", None
    for n, raw in enumerate(text.splitlines(), 1):
        if start is None:
            start = n
        stripped = raw.rstrip()
        if stripped.endswith("\\"):
            buf += stripped[:-1] + " "
            continue
        buf += raw
        logical = re.split(r"(?:^|\s)#", buf, maxsplit=1)[0].strip()
        if logical:
            out.append((start, logical))
        buf, start = "", None
    if buf.strip():
        out.append((start, buf.strip()))
    return out


# --- run-time install and run commands -----------------------------------------------------------

# Command grammar as 'tool=verbs:kind|verbs:kind'; verbs are dot-separated words. Tools and verbs
# are kept apart on purpose (see references/architecture.md, self-audit discipline).
_GRAMMAR_SPEC = (
    "pip=install:pip", "uv=pip.install:pip|add:uv_add|tool.install:py_tool|tool.run:py_runner|run:uv_run",
    "uvx=:py_runner", "pipx=run:py_runner|install:pipx", "poetry=add:poetry",
    "npm=install:npm|i:npm|ci:npm|add:npm|exec:npm_runner|x:npm_runner", "npx=:npm_runner", "pnpm=add:npm|dlx:npm_runner",
    "yarn=add:npm|dlx:npm_runner", "bunx=:npm_runner", "bun=add:npm|x:npm_runner", "gem=install:gem",
    "go=install:go|run:go_run", "cargo=install:cargo", "brew=install:brew",
)
_GRAMMAR = {}
for _row in _GRAMMAR_SPEC:
    _tool, _rules = _row.split("=")
    _GRAMMAR[_tool] = [(tuple(v for v in _verbs.split(".") if v), _kind)
                       for _verbs, _kind in (r.split(":") for r in _rules.split("|"))]
_PIP_EXE = re.compile(r"pip(?:3(?:\.\d+)?)?")
# Cheap test run before tokenising a line: some known tool name appears as a word.
_TOOL_WORD = re.compile(r"(?<![\w.-])(?:" + "|".join(sorted(map(re.escape, _GRAMMAR), key=len, reverse=True))
                        + r"|pip3?(?:\.\d+)?|python[\d.]*)(?:\.exe)?(?![\w-])", re.I)
_PY_EXE = re.compile(r"python(?:3(?:\.\d+)?)?|py")
_GLOBAL_VALUE_OPTS = {"--directory", "--project", "--prefix", "--cwd", "-C", "--filter", "-F", "--dir",
                      "--config-file", "--proxy", "--cache-dir", "--log", "--python", "--workspace", "-w",
                      "--registry", "--color", "--config", "-Z", "--manifest-path", "--userconfig"}
_PY_VALUE_OPTS = {
    "-r", "--requirement", "--requirements", "-c", "--constraint", "--constraints", "-e", "--editable",
    "-i", "--index-url", "--extra-index-url", "-f", "--find-links", "-t", "--target", "--prefix", "--root",
    "--platform", "--python-version", "--implementation", "--abi", "--src", "--upgrade-strategy",
    "--progress-bar", "--log", "--proxy", "--retries", "--timeout", "--exists-action", "--trusted-host",
    "--cert", "--client-cert", "--cache-dir", "--global-option", "--config-settings", "--config-setting",
    "-C", "--no-binary", "--only-binary", "--report", "--python", "-p", "--keyring-provider",
    "--use-feature", "--use-deprecated", "--build-option", "--install-option", "--root-user-action",
    "--index", "--default-index", "--index-strategy", "--resolution", "--prerelease", "--exclude-newer",
    "--link-mode", "--override", "--overrides", "--build-constraint", "-b", "--reinstall-package",
    "--upgrade-package", "-P", "--extra", "--group", "--optional", "--config-file", "--from", "--with",
    "--with-editable", "--with-requirements", "--spec", "--pip-args", "--suffix", "--rev", "--tag",
    "--branch", "--package", "--script", "--bounds", "--marker", "-m", "-G", "-E", "--extras", "--source",
    "--markers", "--env-file",
}
_JS_VALUE_OPTS = {"-p", "--package", "-c", "--call", "--registry", "--cache", "--userconfig", "--prefix",
                  "-w", "--workspace", "--tag", "--omit", "--include", "--install-strategy", "--loglevel",
                  "--save-prefix", "--before", "--filter", "-F", "--dir", "-C", "--cwd", "--reporter",
                  "--store-dir", "--network-concurrency"}
_OTHER_VALUE_OPTS = {"-v", "--version", "--vers", "-i", "--install-dir", "-n", "--bindir", "--source", "-s",
                     "--platform", "-P", "--trust-policy", "--document", "--git", "--branch", "--tag",
                     "--rev", "--path", "--root", "--index", "--registry", "--features", "-F", "--target",
                     "--target-dir", "--profile", "--bin", "--example", "-j", "--jobs", "--config", "-Z",
                     "-o", "-mod", "-modfile", "-tags", "-ldflags", "-gcflags", "-asmflags", "-pkgdir",
                     "-toolexec", "-overlay", "-pgo", "-exec", "-C", "-p"}
_STOPWORDS = set("""
to and or the a an in into for with without then first from on as is are be will can could should
would may might must not never always also only just but so if when where while which who what how
why because since until via using by after before inside within globally locally manually again
here there now all any each every some this that these those it its you your we our they their us
me my command commands package packages dependency dependencies module modules library libraries
tool tools requirement requirements version versions latest newest
e ou o os um uma para com sem em no na nos nas do da dos das de depois antes nunca nao seu sua
seus suas isso isto este esta aqui agora tambem apenas
y el la los las con sin en del por nunca aqui ahora tambien solo
""".split()) | {"não", "também", "só", "aquí", "también"}
_PUNCT = set(";&|()<>`")
_QUOTED_RE = re.compile(r'"((?:[^"\\\n]|\\.)*)"|\'([^\'\n]*)\'')
_LIST_RE = re.compile(r'[\[(]\s*((?:(?:"[^"\n]*"|\'[^\'\n]*\')\s*,\s*)+(?:"[^"\n]*"|\'[^\'\n]*\'))\s*,?\s*[\])]')


def _shell_tokens(text: str) -> list:
    lex = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>`")
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        return list(lex)
    except ValueError:
        return [t.strip("\"'") for t in re.findall(r"[;&|()<>`]+|[^\s;&|()<>`]+", text) if t.strip("\"'")]


def _token_segments(text: str) -> list:
    out, seg = [], []
    for tok in _shell_tokens(text):
        if tok and all(c in _PUNCT for c in tok):
            if seg:
                out.append(seg)
            seg = []
        elif tok.startswith("#") and seg:
            out.append(seg)
            seg = []
        else:
            seg.append(tok)
    if seg:
        out.append(seg)
    return out


def _exe(tok: str) -> str:
    t = tok.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return t[:-4] if t.endswith(".exe") else t


def _skip_globals(args: list, i: int) -> int:
    while i < len(args) and args[i].startswith("-") and len(args[i]) > 1:
        i += 2 if args[i] in _GLOBAL_VALUE_OPTS and "=" not in args[i] else 1
    return i


def _match_tool(seg: list, i: int):
    exe = _exe(seg[i])
    rest = seg[i + 1:]
    if _PIP_EXE.fullmatch(exe):
        exe = "pip"
    elif _PY_EXE.fullmatch(exe):
        j = 0
        while j < len(rest) and rest[j].startswith("-") and rest[j] != "-m":
            j += 1
        if j + 1 < len(rest) and rest[j] == "-m" and _PIP_EXE.fullmatch(rest[j + 1].lower()):
            exe, rest = "pip", rest[j + 2:]
        else:
            return None
    rules = _GRAMMAR.get(exe)
    if not rules:
        return None
    j = _skip_globals(rest, 0)
    for verbs, kind in rules:
        if tuple(rest[j:j + len(verbs)]) == verbs:
            # a runner without a verb keeps its leading options: they say which package runs
            # (-p, --from) and whether it may be downloaded at all (--no-install)
            return exe, kind, rest[j + len(verbs):] if verbs else rest
    return None


_SHELL_LANGUAGES = frozenset(("shell", "bash", "sh", "zsh", "fish", "powershell", "batch", "dockerfile", "makefile"))


def find_commands(text: str, raw: bool = True) -> list:
    """(tool, kind, arguments) for each install or run command in one line of text.

    raw=False reads only quoted strings and string lists (source code of non-shell languages)."""
    if not _TOOL_WORD.search(text):
        return []
    views = [_token_segments(text)] if raw else []
    for m in _QUOTED_RE.finditer(text):
        inner = m.group(1) if m.group(1) is not None else m.group(2)
        if " " in inner:
            views.append(_token_segments(inner))
    for m in _LIST_RE.finditer(text):
        items = [a if a is not None else b for a, b in re.findall(r'"([^"\n]*)"|\'([^\'\n]*)\'', m.group(1))]
        tools = sum(1 for item in items if _TOOL_WORD.fullmatch(item.strip()))
        if tools >= 2 and not any(item.strip().startswith("-") for item in items):
            continue  # a table of tool names (two or more tools, no options), not a command line
        views.append([items])
    out = []
    for segments in views:
        for seg in segments:
            for i in range(len(seg)):
                found = _match_tool(seg, i)
                if found:
                    out.append(found)
                    break
    return out


def _prose_args(args: list) -> list:
    out = []
    for tok in args:
        clean = tok.strip("\"'(")
        stop = clean.endswith((".", ",", ";", ":", "!", "?", ")"))
        clean = clean.rstrip(".,;:!?)\"'")
        if not clean or clean.lower() in _STOPWORDS:
            break
        out.append(clean)
        if stop:
            break
    return out


def _split_args(args: list, value_opts: set, first_only: bool = False):
    """(positionals, options as (name, value)); with first_only, stop at the first positional."""
    pos, opts, i = [], [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            pos += args[i + 1:i + 2] if first_only else args[i + 1:]
            break
        if a.startswith("--") and "=" in a:
            name, value = a.split("=", 1)
            opts.append((name, value))
        elif a in value_opts:
            opts.append((a, args[i + 1] if i + 1 < len(args) else ""))
            i += 1
        elif a.startswith("-") and len(a) > 1:
            opts.append((a, None))
        else:
            pos.append(a)
            if first_only:
                break
        i += 1
    return pos, opts


def _opt_values(opts, *names) -> list:
    out = []
    for name, value in opts:
        if name in names and value:
            out += [v for v in value.split(",") if v]
    return out


def _runtime_pip(token: str, scope="run"):
    s = token.strip().strip("\"'")
    if not s or _is_placeholder(s) or _is_local(s) or "/" in s.split("@", 1)[0] and not _is_url(s):
        return None
    if _is_url(s):
        return Dep("pip", _egg_name(s), spec=s, kind="remote", scope=scope)
    m = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?@([^\s@/]+)", s)
    if m:
        version = m.group(3) if m.group(3) != "latest" and _pep440_key(m.group(3)) else None
        return Dep("pip", m.group(1), spec="@" + m.group(3), version=version, scope=scope)
    parsed = parse_pep508(s)
    if parsed is None:
        return None
    name, spec, url = parsed
    if url:
        return Dep("pip", name, spec=url, kind="remote", scope=scope) if not _is_local(url) else None
    return Dep("pip", name, spec=spec, version=pep440_exact(spec), scope=scope)


def _runtime_poetry(token: str):
    s = token.strip().strip("\"'")
    if not s or _is_placeholder(s) or _is_local(s):
        return None
    if _is_url(s):
        return Dep("pip", _egg_name(s), spec=s, kind="remote")
    m = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?(?:@(.+))?", s)
    if m:
        spec = m.group(3) or ""
        version = None if spec in ("", "latest", "*") else _match(_POETRY_EXACT_RE, spec)
        if version and _pep440_key(version) is None:
            version = None
        return Dep("pip", m.group(1), spec=spec, version=version)
    return _runtime_pip(s)


def _runtime_npm(token: str, scope="run"):
    s = token.strip().strip("\"'")
    if not s or _is_placeholder(s) or s.startswith(("file:", "link:", "workspace:", ".", "/", "~")) \
            or s.endswith((".tgz", ".tar.gz")):
        return None
    if _is_url(s) or s.startswith(("github:", "gitlab:", "bitbucket:", "gist:")) \
            or re.fullmatch(r"[\w.-]+/[\w.-]+(?:#.*)?", s):
        return Dep("npm", s, spec=s, kind="remote", scope=scope)
    split = _split_npm(s)
    if not split:
        return None
    name, spec = split
    if spec.startswith("npm:"):
        alias = _split_npm(spec[4:])
        if not alias:
            return None
        name, spec = alias
    return Dep("npm", name, spec=spec, version=_match(_NPM_EXACT_RE, spec), scope=scope)


# Runner options that forbid downloading a package the project does not have. The command-line
# wrapper rewrites --no-install as --yes=false; the exec command itself takes --no (see the npm
# source: bin/npx-cli.js and workspaces/libnpmexec).
_NO_FETCH_FLAGS = {"npx": {"--no-install", "--no", "--no-yes"}, "npm": {"--no", "--no-yes"}}


def _never_fetches(tool: str, opts: list) -> bool:
    flags = _NO_FETCH_FLAGS.get(tool, set())
    return any(name in flags or (name == "--yes" and (value or "").lower() == "false") for name, value in opts)


def runtime_deps(tool: str, kind: str, args: list, prose: bool = False) -> list:
    """Dependencies installed or run by one command (file, line and context are set by the caller)."""
    if prose:
        args = _prose_args(args)
    deps = []
    if kind in ("pip", "uv_add", "pipx", "poetry"):
        pos, opts = _split_args(args, _PY_VALUE_OPTS)
        for value in _opt_values(opts, "-r", "--requirement", "--requirements", "-e", "--editable"):
            if _is_url(value):
                deps.append(Dep("pip", _egg_name(value), spec=value, kind="remote"))
        git = bool(_opt_values(opts, "--rev", "--tag", "--branch"))
        specs = pos + (_opt_values(opts, "--spec") if kind == "pipx" else [])
        for tok in specs:
            dep = _runtime_poetry(tok) if kind == "poetry" else _runtime_pip(tok)
            if dep and git and dep.kind == "registry":
                dep.kind, dep.spec, dep.version = "remote", "git", None
            if dep:
                deps.append(dep)
    elif kind in ("py_runner", "py_tool", "uv_run"):
        first_only = kind == "py_runner"
        pos, opts = _split_args(args, _PY_VALUE_OPTS, first_only=first_only or kind == "uv_run")
        specs = _opt_values(opts, "--from", "--spec")
        if kind in ("py_runner", "py_tool") and not specs and pos:
            specs = pos[:1]
        specs += _opt_values(opts, "--with")
        deps += [d for d in (_runtime_pip(s) for s in specs) if d]
    elif kind in ("npm", "npm_runner"):
        runner = kind == "npm_runner"
        pos, opts = _split_args(args, _JS_VALUE_OPTS, first_only=runner)
        if runner and _never_fetches(tool, opts):
            return []  # runs only what the project already installed; a missing package fails
        specs = _opt_values(opts, "-p", "--package") if runner else []
        if not specs:
            specs = pos[:1] if runner else pos
        deps += [d for d in (_runtime_npm(s, scope="runner" if runner else "run") for s in specs) if d]
    elif kind == "gem":
        pos, opts = _split_args(args, _OTHER_VALUE_OPTS)
        version_opt = (_opt_values(opts, "-v", "--version") or [None])[0]
        for tok in pos:
            name, _, ver = tok.partition(":")
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name) or _is_placeholder(name):
                continue
            spec = ver or version_opt or ""
            deps.append(Dep("rubygems", name, spec=spec, version=_match(_GEM_EXACT_RE, spec) if spec else None))
    elif kind in ("go", "go_run"):
        pos, _ = _split_args(args, _OTHER_VALUE_OPTS, first_only=kind == "go_run")
        for tok in pos:
            path, at, ver = tok.partition("@")
            if not at or not re.fullmatch(r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/[\w.~+-]+)*(?:/\.\.\.)?", path):
                continue
            path = path[:-4] if path.endswith("/...") else path
            exact = ver if _GO_EXACT_RE.match(ver) else None
            deps.append(Dep("go", path, spec=ver, version=exact, hashed=True))
    elif kind == "cargo":
        pos, opts = _split_args(args, _OTHER_VALUE_OPTS)
        if _opt_values(opts, "--path"):
            return []
        git = _opt_values(opts, "--git")
        version_opt = (_opt_values(opts, "--version", "--vers") or [None])[0]
        for tok in pos or ([git[0]] if git else []):
            name, _, ver = tok.partition("@")
            if git:
                deps.append(Dep("rust", name if not _is_url(name) else _egg_name(name), spec=git[0], kind="remote"))
                continue
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", name):
                continue
            spec = ver or version_opt or ""
            deps.append(Dep("rust", name, spec=spec, version=_match(_CARGO_EXACT_RE, spec) if spec else None))
    elif kind == "brew":
        pos, _ = _split_args(args, set())
        for tok in pos:
            if re.fullmatch(r"[A-Za-z0-9][\w@+.-]*(?:/[\w@+.-]+){0,2}", tok) and not _is_placeholder(tok):
                deps.append(Dep("brew", tok, spec=""))
    return deps


def _plain_segments(text: str, context: str) -> list:
    out, buf, start = [], "", None
    for n, line in enumerate(text.splitlines(), 1):
        if start is None:
            start = n
        if line.rstrip().endswith("\\") and len(buf) < 4000:
            buf += line.rstrip()[:-1] + " "
            continue
        out.append((start, buf + line, context))
        buf, start = "", None
    if buf:
        out.append((start, buf, context))
    return out


def _markdown_segments(text: str) -> list:
    """(line, text, context) pieces of Markdown: fenced code, inline code, comments and prose."""
    out, fence, comment, buf, start = [], None, False, "", None
    for n, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        if fence:
            if re.match(rf"^{re.escape(fence[0])}{{{fence[1]},}}\s*$", stripped):
                fence = None
            elif line.rstrip().endswith("\\") and len(buf) < 4000:
                start = start or n
                buf += line.rstrip()[:-1] + " "
            else:
                out.append((start or n, buf + line, "md_code"))
                buf, start = "", None
            continue
        m = re.match(r"^(`{3,}|~{3,})", stripped)
        if m and len(line) - len(stripped) <= 3:
            fence = (m.group(1)[0], len(m.group(1)))
            continue
        rest = line
        while rest:
            if comment:
                end = rest.find("-->")
                out.append((n, rest if end < 0 else rest[:end], "md_comment"))
                if end < 0:
                    rest = ""
                else:
                    comment, rest = False, rest[end + 3:]
                continue
            begin = rest.find("<!--")
            visible = rest if begin < 0 else rest[:begin]
            for span in re.finditer(r"(`+)(.+?)\1", visible):
                out.append((n, span.group(2), "md_code"))
            out.append((n, re.sub(r"(`+)(.+?)\1", " ", visible), "md_prose"))
            if begin < 0:
                rest = ""
            else:
                comment, rest = True, rest[begin + 4:]
    return out


# --- local checks: SU-01 and SU-04 ---------------------------------------------------------------

class Index:
    """Which dependencies are pinned by a lockfile, for range coverage and de-duplication."""

    def __init__(self, col: Collector):
        self.lock = {}
        self.exact = {}
        for d in col.deps:
            if d.kind != "registry" or d.version is None:
                continue
            if d.origin == "lock":
                self.lock.setdefault((d.eco, d.norm), set()).add(d.folder)
            elif d.origin == "manifest":
                self.exact.setdefault((d.eco, d.norm), set()).add((d.folder, d.file))
        self.unread = col.unread_locks
        self.npm_declared = col.npm_declared

    def locked(self, d: Dep) -> bool:
        up = set(_ancestors(d.folder))
        return bool(self.lock.get((d.eco, d.norm), set()) & up) or bool(self.unread.get(d.eco, set()) & up)

    def covered(self, d: Dep) -> bool:
        if self.locked(d):
            return True
        up = set(_ancestors(d.folder))
        return any(folder in up and file != d.file for folder, file in self.exact.get((d.eco, d.norm), ()))

    def skip(self, d: Dep) -> bool:
        """Occurrences the other checks do not need to look at again."""
        if d.kind == "local" or d.scope == "build":
            return True
        if d.scope == "runner" and d.eco == "npm" and d.version is None and d.norm in self.npm_declared:
            return True
        if d.origin == "manifest" and d.kind == "registry":
            return self.covered(d) if d.version is None else self.locked(d)
        return False


def check_su01(col: Collector, idx: Index) -> list:
    findings, no_hash = [], {}
    for d in sorted(col.deps, key=Dep.sort_key):
        if idx.skip(d):
            continue
        name = _show(d.name)
        common = dict(file=d.file, line=d.line, context=d.context, evidence=d.evidence, data=d.data())
        if d.origin == "runtime":
            if d.kind == "remote":
                findings.append(make_finding(SU01, "FAIL", DET[SU01], severity="HIGH",
                                             texts=_texts("runtime_remote", name=name), **common))
            elif d.version is None:
                findings.append(make_finding(SU01, "FAIL", DET[SU01], severity="HIGH",
                                             texts=_texts("runtime", name=name), **common))
            elif not d.hashed:
                no_hash.setdefault(d.file, []).append(d)
        elif d.origin == "lock":
            if d.kind == "registry" and d.version is not None and not d.hashed:
                no_hash.setdefault(d.file, []).append(d)
        elif d.kind == "remote":
            findings.append(make_finding(SU01, "FAIL", DET[SU01], texts=_texts("remote_manifest", name=name), **common))
        elif d.version is None:
            key = "range" if d.spec else "bare"
            findings.append(make_finding(SU01, "FAIL", DET[SU01], texts=_texts(key, name=name, spec=_show(d.spec)),
                                         **common))
        elif not d.hashed:
            no_hash.setdefault(d.file, []).append(d)
    for file in sorted(no_hash):
        deps = no_hash[file]
        names = sorted({d.name for d in deps})
        shown = ", ".join(_show(n, 60) for n in names[:12]) + (", …" if len(names) > 12 else "")
        first = min(deps, key=Dep.sort_key)
        data = {"ecosystem": ECOSYSTEMS[first.eco][2]}
        if len(names) == 1:
            data.update(first.data())
        findings.append(make_finding(SU01, "FAIL", DET[SU01], severity="INFO", file=file, line=first.line,
                                     context=first.context, evidence=first.evidence,
                                     texts=_texts("no_hash", count=len(names), names=shown), data=data))
    return findings


def check_su04(col: Collector) -> list:
    out = []
    for file, line, evidence, texts, data in col.hooks:
        out.append(make_finding(SU04, "FAIL", DET[SU04], file=file, line=line, context="dependency",
                                evidence=evidence, texts=texts, data=data))
    return out


def problem_findings(col: Collector) -> list:
    out = []
    for file, line, checks, texts in col.problems:
        for cid in checks:
            out.append(make_finding(cid, "INCONCLUSIVE", "dependency:manifest", file=file, line=line,
                                    context="dependency", texts=texts))
    return out


# --- network -------------------------------------------------------------------------------------

class FetchError(Exception):
    """A data source did not answer usably. Messages never contain credentials."""

    def __init__(self, en: str, pt: str):
        super().__init__(en)
        self.en, self.pt = en, pt


def request_key(method: str, url: str, body=None) -> str:
    text = f"{method.upper()} {url}"
    if body is not None:
        text += "\n" + hashlib.sha256(body).hexdigest()
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _github_token():
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    return token or None


class _PolicyRedirects(urllib.request.HTTPRedirectHandler):
    """Follow redirects only to allowed HTTPS hosts."""

    def __init__(self, allows):
        super().__init__()
        self._allows = allows

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self._allows(newurl):
            raise urllib.error.URLError("redirect to a location outside the network policy")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _read_capped(fp) -> bytes:
    chunks, total = [], 0
    while True:
        chunk = fp.read(65536)
        if not chunk:
            return b"".join(chunks)
        total += len(chunk)
        if total > MAX_RESPONSE_BYTES:
            raise FetchError("response larger than 10 MB", "resposta maior que 10 MB")
        chunks.append(chunk)


def strict_json(data: bytes):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError(f"duplicate key {key!r}")
            out[key] = value
        return out
    try:
        return json.loads(data.decode("utf-8"), parse_constant=_reject_constant, object_pairs_hook=pairs)
    except (UnicodeDecodeError, ValueError) as e:
        raise FetchError(f"invalid JSON in the response ({_show(e, 80)})",
                         f"JSON inválido na resposta ({_show(e, 80)})") from e


class Http:
    """HTTPS GET/POST limited by the policy, with record and replay. Never stores credentials."""

    def __init__(self, policy: dict, offline=False, record=None, responses=None):
        net = policy.get("network", {})
        self.allowed = {h.lower() for h in net.get("allowed_hosts", [])}
        self.timeout = float(net.get("timeout_seconds", 20))
        self.offline = offline
        self.record = Path(record) if record else None
        self.responses = Path(responses) if responses else None
        self._token = _github_token()
        self.sent = 0
        self._opener = None

    @property
    def live(self) -> bool:
        return not self.offline and self.responses is None

    def host_allowed(self, host: str) -> bool:
        return host.lower() in self.allowed

    def allows(self, url: str) -> bool:
        try:
            parts = urllib.parse.urlsplit(url)
            port = parts.port
        except ValueError:
            return False
        return parts.scheme == "https" and bool(parts.hostname) and self.host_allowed(parts.hostname) \
            and parts.username is None and parts.password is None and port in (None, 443)

    def request(self, method: str, url: str, body=None, github=False) -> tuple:
        """(status, headers with lower-case names, body bytes). Raises FetchError."""
        if not self.allows(url):
            raise FetchError("the URL is outside the network policy", "a URL está fora da política de rede")
        key = request_key(method, url, body)
        if self.responses is not None:
            return self._replay(key)
        if self.offline:
            raise FetchError("offline mode", "modo offline")
        status, headers, data = self._send(method, url, body, github)
        if self.record is not None:
            self._store(key, method, url, status, headers, data)
        return status, headers, data

    def transport(self, req, timeout):
        """Open one request (tests replace this method)."""
        if self._opener is None:
            self._opener = urllib.request.build_opener(
                _PolicyRedirects(self.allows), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        return self._opener.open(req, timeout=timeout)

    def _send(self, method, url, body, github) -> tuple:
        req = urllib.request.Request(url, data=body, method=method)
        req.add_header("User-Agent", f"skill-security-auditor/{al.VERSION}")
        req.add_header("Accept", "application/vnd.github+json" if github else "application/json")
        if github:
            req.add_header("X-GitHub-Api-Version", "2022-11-28")
            if self._token and urllib.parse.urlsplit(url).hostname == "api.github.com":
                req.add_unredirected_header("Authorization", "Bearer " + self._token)
        if body is not None:
            req.add_header("Content-Type", "application/json")
        self.sent += 1
        try:
            resp = self.transport(req, self.timeout)
        except urllib.error.HTTPError as e:
            headers = {k.lower(): v for k, v in (e.headers or {}).items()}
            try:
                data = _read_capped(e)
            except (OSError, FetchError):
                data = b""
            return e.code, headers, data
        except (urllib.error.URLError, OSError, ValueError) as e:
            reason = getattr(e, "reason", e)
            raise FetchError(f"network error: {_show(reason, 80)}", f"erro de rede: {_show(reason, 80)}") from None
        with resp:
            headers = {k.lower(): v for k, v in resp.headers.items()}
            return getattr(resp, "status", 200), headers, _read_capped(resp)

    def _store(self, key, method, url, status, headers, data) -> None:
        keep = {k: headers[k] for k in ("content-type", "link") if k in headers}
        doc = {"method": method.upper(), "url": url, "status": status, "headers": keep,
               "body": data.decode("utf-8", errors="replace")}
        al.write_json(self.record / f"{key}.json", doc)

    def _replay(self, key) -> tuple:
        path = self.responses / f"{key}.json"
        if not path.is_file():
            raise FetchError("no recorded response for this request", "sem resposta gravada para esta requisição")
        try:
            doc = al.load_json(path)
            return int(doc["status"]), {k.lower(): v for k, v in doc.get("headers", {}).items()}, \
                doc["body"].encode("utf-8")
        except (al.AuditError, KeyError, TypeError, ValueError, AttributeError):
            raise FetchError("unreadable recorded response", "resposta gravada ilegível") from None

    def get_json(self, url: str, github=False):
        status, headers, data = self.request("GET", url, github=github)
        _status_ok(status, headers)
        return strict_json(data), headers

    def post_json(self, url: str, payload):
        body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        status, headers, data = self.request("POST", url, body=body)
        _status_ok(status, headers)
        return strict_json(data)


def _status_ok(status: int, headers: dict) -> None:
    if 200 <= status < 300:
        return
    if status in (403, 429) and (headers.get("x-ratelimit-remaining") == "0" or status == 429):
        raise FetchError("GitHub API rate limit reached; set GITHUB_TOKEN or try again later",
                         "limite de requisições da API do GitHub atingido; defina GITHUB_TOKEN ou tente mais tarde")
    raise FetchError(f"HTTP {status}", f"HTTP {status}")


# --- GitHub Advisory Database, OSV and KEV -------------------------------------------------------

_LINK_NEXT_RE = re.compile(r'<([^>]+)>\s*;\s*rel="next"')
_SEVERITY_WORDS = {"critical": "CRITICAL", "high": "HIGH", "moderate": "MEDIUM", "medium": "MEDIUM",
                   "low": "LOW"}
_RESULT_RANK = {False: 0, None: 1, True: 2}


def ghsa_urls(base: str, ghsa_eco: str, items, malware: bool) -> list:
    """Query URLs for one ecosystem, batched so that every URL stays short."""
    def url_for(batch):
        query = [("ecosystem", ghsa_eco), ("affects", ",".join(batch)), ("per_page", "100")]
        if malware:
            query.insert(0, ("type", "malware"))
        return base + "?" + urllib.parse.urlencode(query, safe="@,/:")
    urls, batch = [], []
    for item in sorted(set(items)):
        if batch and (len(batch) >= GHSA_BATCH or len(url_for(batch + [item])) > GHSA_MAX_URL):
            urls.append(url_for(batch))
            batch = []
        batch.append(item)
    if batch:
        urls.append(url_for(batch))
    return urls


def ghsa_fetch(http: Http, url: str) -> list:
    """Every advisory answering one query, following the pagination links."""
    out, pages = [], 0
    while url:
        data, headers = http.get_json(url, github=True)
        if not isinstance(data, list):
            raise FetchError("unexpected response shape", "formato de resposta inesperado")
        out += [a for a in data if isinstance(a, dict)]
        pages += 1
        m = _LINK_NEXT_RE.search(headers.get("link") or "")
        url = m.group(1) if m else None
        if url and pages >= GHSA_MAX_PAGES:
            raise FetchError("too many advisories in one answer", "alertas demais em uma resposta")
    return out


def _affects_items(eco: str, targets: dict) -> list:
    items = set()
    for (t_eco, _norm, version), occurrences in targets.items():
        if t_eco != eco:
            continue
        names = {d.name for d in occurrences}
        if eco == "pip":
            names |= {norm_name("pip", n) for n in names}
        elif eco == "composer":
            names |= {n.lower() for n in names}
        elif eco == "go":
            for d in occurrences:
                parts = d.name.split("/")
                if d.origin == "runtime":
                    names |= {"/".join(parts[:k]) for k in range(2, len(parts))}
        items |= {f"{n}@{version}" if version else n for n in names}
    return sorted(items)


def _number(value):
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _band(score: float):
    if score >= 9.0:
        return "CRITICAL"
    if score >= 7.0:
        return "HIGH"
    if score >= 4.0:
        return "MEDIUM"
    return "LOW" if score > 0 else None


def advisory_severity(adv: dict) -> dict:
    """Severity band and CVSS data: CVSS v4.0 when its vector is set, else v3.x, else the advisory's
    own severity. A null vector with score 0.0 counts as absent."""
    severities = adv.get("cvss_severities") if isinstance(adv.get("cvss_severities"), dict) else {}
    for entry, version in ((severities.get("cvss_v4"), "4.0"), (severities.get("cvss_v3"), None),
                           (adv.get("cvss"), None)):
        if not isinstance(entry, dict):
            continue
        vector, score = entry.get("vector_string"), _number(entry.get("score"))
        if isinstance(vector, str) and vector.strip() and score:
            if version is None:
                m = re.match(r"CVSS:(\d\.\d)/", vector)
                version = m.group(1) if m else "3.1"
            return {"band": _band(score), "cvss_score": score, "cvss_version": version, "cvss_vector": vector}
    return {"band": _SEVERITY_WORDS.get(str(adv.get("severity") or "").lower())}


def advisory_epss(adv: dict) -> dict:
    raw = adv.get("epss")
    if isinstance(raw, list):
        raw = raw[0] if raw else None
    if not isinstance(raw, dict):
        return {}
    out = {}
    for src, dst in (("percentage", "epss"), ("percentile", "epss_percentile")):
        value = _number(raw.get(src))
        if value is not None and value >= 0:
            out[dst] = round(value / 100.0, 6) if value > 1 else value
    return out


def advisory_cves(adv: dict) -> list:
    cves = set()
    if isinstance(adv.get("cve_id"), str) and adv["cve_id"].startswith("CVE-"):
        cves.add(adv["cve_id"])
    for ident in adv.get("identifiers") or []:
        if isinstance(ident, dict) and ident.get("type") == "CVE" and isinstance(ident.get("value"), str):
            cves.add(ident["value"])
    for alias in adv.get("aliases") or []:
        if isinstance(alias, str) and alias.startswith("CVE-"):
            cves.add(alias)
    return sorted(cves)


def _first_patched(vuln: dict):
    fixed = vuln.get("first_patched_version")
    if isinstance(fixed, dict):
        fixed = fixed.get("identifier")
    return fixed.strip() if isinstance(fixed, str) and fixed.strip() else None


def _all_versions(rng) -> bool:
    return rng is None or (isinstance(rng, str) and bool(re.fullmatch(r"\s*(?:>=?\s*0(?:\.0)*)?\s*", rng)))


def ghsa_matches(eco: str, adv: dict, wanted: dict) -> dict:
    """{(norm, version): (result, vulnerability entry)} for the packages we asked about. Entries of
    sibling packages and other ecosystems are ignored; True beats None beats False."""
    ghsa_eco = ECOSYSTEMS[eco][0]
    out = {}
    for vuln in adv.get("vulnerabilities") or []:
        pkg = vuln.get("package") if isinstance(vuln, dict) else None
        if not isinstance(pkg, dict) or pkg.get("ecosystem") != ghsa_eco or not isinstance(pkg.get("name"), str):
            continue
        norm = norm_name(eco, pkg["name"])
        rng = vuln.get("vulnerable_version_range")
        if eco == "go":  # a module contains its packages: match either way along the path
            names = [n for n in wanted if n == norm or n.startswith(norm + "/") or norm.startswith(n + "/")]
        else:
            names = [norm] if norm in wanted else []
        for name in names:
            for version in wanted[name]:
                if version is None:
                    result = True if _all_versions(rng) else None
                else:
                    result = True if _all_versions(rng) else in_range(eco, version, rng)
                previous = out.get((name, version))
                if previous is None or _RESULT_RANK[result] > _RESULT_RANK[previous[0]]:
                    out[(name, version)] = (result, vuln)
    return out


class Lookup:
    """Remote checks (SU-02 and the malware part of SU-03) for the dependencies of one skill."""

    def __init__(self, http: Http, policy: dict, cache_dir=None, now=None):
        self.http, self.policy = http, policy
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.now = now or datetime.now(timezone.utc)
        net = policy["network"]
        self.ghsa_url, self.kev_url = net["ghsa_url"], net["kev_url"]
        self.sources = {"ghsa": "not_needed", "kev": "not_needed", "osv": "not_needed"}
        self.errors = {}          # check id -> (reason_en, reason_pt)
        self.findings = []
        self.pending = []         # vulnerability findings waiting for KEV: (finding, cves)
        self.known_ids = set()    # GHSA ids and CVEs already reported, for OSV merging

    def _gate(self, url: str, check_ids) -> str:
        """'' when the source may be queried, else the sources value to record ('skipped')."""
        host = urllib.parse.urlsplit(url).hostname or url
        if not self.http.offline and self.http.allows(url):
            return ""
        key = "src_offline" if self.http.offline else "src_policy"
        for cid in check_ids:
            self.errors.setdefault(cid, _texts(key, host=host, what=WHAT[cid][0], what_pt=WHAT[cid][1]))
        return "skipped"

    def _fetch(self, targets: dict, malware: bool) -> dict:
        found = {}
        for eco in sorted({k[0] for k in targets}):
            for url in ghsa_urls(self.ghsa_url, ECOSYSTEMS[eco][0], _affects_items(eco, targets), malware):
                for adv in ghsa_fetch(self.http, url):
                    key = adv.get("ghsa_id") if isinstance(adv.get("ghsa_id"), str) else al.canonical_sha256(adv)
                    found.setdefault(eco, {})[key] = adv
        return found

    def _failed(self, cid: str, error: FetchError) -> None:
        en = _texts("src_failed", what=WHAT[cid][0], what_pt=WHAT[cid][1], error=error.en)[0]
        pt = _texts("src_failed", what=WHAT[cid][0], what_pt=WHAT[cid][1], error=error.pt)[1]
        self.errors[cid] = (en, pt)

    def run(self, vuln_targets: dict, name_targets: dict) -> None:
        """Query GHSA for known vulnerabilities (SU-02) and malware advisories (SU-03)."""
        jobs = [(cid, targets, cid == SU03) for cid, targets in ((SU02, vuln_targets), (SU03, name_targets)) if targets]
        if not jobs:
            return
        state = self._gate(self.ghsa_url, [cid for cid, _, _ in jobs])
        if state:
            self.sources["ghsa"] = state
            return
        self.sources["ghsa"] = "ok"
        for n, (cid, targets, malware) in enumerate(jobs):
            try:
                found = self._fetch(targets, malware)
            except FetchError as e:
                self.sources["ghsa"] = "unreachable"
                self._failed(cid, e)
                if e.en.startswith("GitHub API rate limit"):
                    for later, _, _ in jobs[n + 1:]:
                        self._failed(later, e)
                    return
                continue
            self._evaluate(found, targets)

    def _evaluate(self, found: dict, targets: dict) -> None:
        for eco in sorted(found):
            wanted = {}
            for (t_eco, norm, version) in targets:
                if t_eco == eco:
                    wanted.setdefault(norm, set()).add(version)
            wanted = {k: sorted(v, key=lambda x: (x is not None, x or "")) for k, v in wanted.items()}
            for key in sorted(found[eco]):
                adv = found[eco][key]
                if adv.get("withdrawn_at"):
                    continue
                malware = adv.get("type") == "malware"
                if not malware:
                    self.known_ids.add(key)
                    self.known_ids.update(advisory_cves(adv))
                for (norm, version), (result, vuln) in sorted(ghsa_matches(eco, adv, wanted).items(),
                                                              key=lambda kv: (kv[0][0], kv[0][1] or "")):
                    if result is False:
                        continue
                    for dep in targets.get((eco, norm, version), []):
                        if malware:
                            self._malware(dep, key, adv, vuln, result, "dependency:ghsa_malware")
                        else:
                            self._vulnerable(dep, key, adv, vuln, result, "dependency:ghsa")

    def _malware(self, dep, adv_id, adv, vuln, result, detector) -> None:
        summary = _show(adv.get("summary") or adv.get("details") or "", 160)
        common = dict(file=dep.file, line=dep.line, context=dep.context, evidence=dep.evidence,
                      data=dep.data(advisory_id=adv_id))
        if result is True:
            self.findings.append(make_finding(SU03, "FAIL", detector, severity="CRITICAL",
                                              texts=_texts("malware", name=_show(dep.name), advisory=adv_id,
                                                           summary=summary), **common))
        else:
            rng = _show((vuln or {}).get("vulnerable_version_range") or "?", 60)
            self.findings.append(make_finding(SU03, "INCONCLUSIVE", detector,
                                              texts=_texts("malware_unknown", name=_show(dep.name),
                                                           advisory=adv_id, range=rng), **common))

    def _vulnerable(self, dep, adv_id, adv, vuln, result, detector, severity=None) -> None:
        name, version = _show(dep.name), _show(dep.version, 40)
        if result is None:
            rng = _show((vuln or {}).get("vulnerable_version_range") or "?", 60)
            self.findings.append(make_finding(
                SU02, "INCONCLUSIVE", detector, file=dep.file, line=dep.line, context=dep.context,
                evidence=dep.evidence, data=dep.data(advisory_id=adv_id),
                texts=_texts("undecidable", advisory=adv_id, name=name, range=rng, version=version)))
            return
        sev = severity if severity is not None else advisory_severity(adv)
        cves = advisory_cves(adv)
        fixed = _first_patched(vuln or {})
        data = dep.data(advisory_id=adv_id, cve=cves[0] if cves else None, cvss_score=sev.get("cvss_score"),
                        cvss_version=sev.get("cvss_version"), cvss_vector=sev.get("cvss_vector"),
                        fixed_version=fixed, **advisory_epss(adv))
        fix_en, fix_pt = _texts("fixed", fixed=_show(fixed, 40)) if fixed else _texts("no_fix")
        summary = _show(adv.get("summary") or adv.get("details") or "", 160).rstrip(".")
        cve_text = f" ({cves[0]})" if cves else ""
        en, pt = _texts("vuln", name=name, version=version, advisory=adv_id, cve=cve_text, summary=summary)
        finding = make_finding(SU02, "FAIL", detector, file=dep.file, line=dep.line, context=dep.context,
                               evidence=dep.evidence, severity=sev.get("band"), data=data,
                               texts=(f"{en} {fix_en}", f"{pt} {fix_pt}"))
        self.findings.append(finding)
        if cves:
            self.pending.append((finding, cves))

    # OSV (optional second source)
    def run_osv(self, vuln_targets: dict) -> None:
        keys = sorted(k for k in vuln_targets if ECOSYSTEMS[k[0]][1])
        if not keys:
            return
        url = f"https://{OSV_HOST}/v1/querybatch"
        if self.http.offline or not self.http.allows(url):
            self.sources["osv"] = "skipped"
            return
        try:
            records = self._osv_records(url, keys, vuln_targets)
        except FetchError:
            self.sources["osv"] = "unreachable"
            return
        self.sources["osv"] = "ok"
        for key, record in records:
            eco, norm, version = key
            result = osv_affected(record, eco, norm, version)
            if result is False:
                continue
            rid = record["id"]
            for dep in vuln_targets[key]:
                if rid.startswith("MAL-"):
                    self._malware(dep, rid, record, None, result, "dependency:osv_malware")
                else:
                    sev = _osv_severity(record)
                    self._vulnerable(dep, rid, record, None, result, "dependency:osv", severity=sev)

    def _osv_records(self, url: str, keys: list, vuln_targets: dict) -> list:
        ids_by_key = {}
        for start in range(0, len(keys), 500):
            chunk = keys[start:start + 500]
            queries = [{"package": {"name": vuln_targets[k][0].name, "ecosystem": ECOSYSTEMS[k[0]][1]},
                        "version": k[2]} for k in chunk]
            data = self.http.post_json(url, {"queries": queries})
            results = data.get("results") if isinstance(data, dict) else None
            if not isinstance(results, list) or len(results) != len(chunk):
                raise FetchError("unexpected response shape", "formato de resposta inesperado")
            for key, res in zip(chunk, results):
                vulns = res.get("vulns") if isinstance(res, dict) else None
                ids_by_key[key] = sorted({v["id"] for v in vulns or [] if isinstance(v, dict)
                                          and isinstance(v.get("id"), str)})
        details, out = {}, []
        for key in keys:
            for rid in ids_by_key.get(key, []):
                if rid in self.known_ids:
                    continue
                if rid not in details:
                    if len(details) >= OSV_MAX_DETAILS:
                        raise FetchError("too many OSV records", "registros OSV demais")
                    record, _ = self.http.get_json(f"https://{OSV_HOST}/v1/vulns/{urllib.parse.quote(rid, safe='')}")
                    details[rid] = record if isinstance(record, dict) else {}
                record = details[rid]
                aliases = set(record.get("aliases") or []) | {rid}
                if aliases & self.known_ids or record.get("withdrawn"):
                    continue
                out.append((key, {**record, "id": rid}))
        return out

    # KEV
    def apply_kev(self) -> None:
        if not self.pending:
            return
        try:
            if self.http.offline:
                raise FetchError("offline mode", "modo offline")
            catalog, version = self._kev()
        except FetchError as e:
            self.sources["kev"] = "skipped" if self.http.offline or not self.http.allows(self.kev_url) else "unreachable"
            self.errors.setdefault(SU02, (_texts("kev_failed", error=e.en)[0], _texts("kev_failed", error=e.pt)[1]))
            return
        self.sources["kev"] = f"ok (catalogVersion {version})"
        for finding, cves in self.pending:
            hits = [c for c in cves if c in catalog]
            if not hits:
                continue
            cve = hits[0]
            finding["severity_override"] = "CRITICAL"
            finding["data"].update({"kev": True, "kev_date_added": catalog[cve], "cve": cve})
            en, pt = _texts("kev", cve=cve, date=catalog[cve])
            finding["detail_en"] = _clip(finding["detail_en"] + en, 600)
            finding["detail_pt"] = _clip(finding["detail_pt"] + pt, 660)

    def _kev(self) -> tuple:
        cached = self._kev_cached()
        data = cached
        if data is None:
            status, headers, data = self.http.request("GET", self.kev_url)
            _status_ok(status, headers)
        catalog, version = parse_kev(data)
        if cached is None and self.cache_dir is not None and self.http.live:
            self._kev_store(data, version)
        return catalog, version

    def _kev_paths(self):
        folder = self.cache_dir / "kev"
        return folder / "known_exploited_vulnerabilities.json", folder / "meta.json"

    def _kev_cached(self):
        if self.cache_dir is None or not self.http.live or self.http.record is not None:
            return None
        body, meta_path = self._kev_paths()
        try:
            meta = al.load_json(meta_path)
            fetched = _parse_time(meta["fetched_at"])
            data = body.read_bytes()
        except (al.AuditError, OSError, KeyError, TypeError, ValueError):
            return None
        if meta.get("url") != self.kev_url or al.sha256_bytes(data) != meta.get("sha256"):
            return None
        if not (fetched - timedelta(minutes=5) <= self.now < fetched + KEV_TTL):
            return None
        return data

    def _kev_store(self, data: bytes, version: str) -> None:
        body, meta_path = self._kev_paths()
        try:
            body.parent.mkdir(parents=True, exist_ok=True)
            tmp = body.with_suffix(".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, body)
            al.write_json(meta_path, {"url": self.kev_url, "sha256": al.sha256_bytes(data), "catalogVersion": version,
                                      "fetched_at": self.now.strftime("%Y-%m-%dT%H:%M:%SZ")})
        except OSError:
            pass


def parse_kev(data: bytes) -> tuple:
    """({CVE id: dateAdded}, catalogVersion) from the KEV JSON feed."""
    doc = strict_json(data)
    vulns = doc.get("vulnerabilities") if isinstance(doc, dict) else None
    version = doc.get("catalogVersion") if isinstance(doc, dict) else None
    if not isinstance(vulns, list) or not isinstance(version, str):
        raise FetchError("the KEV feed does not have the expected fields", "o catálogo KEV não tem os campos esperados")
    catalog = {}
    for entry in vulns:
        if isinstance(entry, dict) and isinstance(entry.get("cveID"), str):
            added = entry.get("dateAdded") if isinstance(entry.get("dateAdded"), str) else "?"
            catalog[entry["cveID"]] = _show(added, 20)
    return catalog, _show(version, 40)


def _osv_between(eco, version, intro, end, inclusive):
    if intro is None:
        return False
    low = True if intro == "0" else compare_versions(eco, version, intro)
    if low is None:
        return None
    if low is not True and low < 0:
        return False
    if end is None:
        return True
    c = compare_versions(eco, version, end)
    if c is None:
        return None
    return c <= 0 if inclusive else c < 0


def osv_affected(record: dict, eco: str, norm: str, version: str):
    """True, False or None (undecidable) for one OSV record and one package version."""
    osv_eco, verdict = ECOSYSTEMS[eco][1], False
    for aff in record.get("affected") or []:
        pkg = aff.get("package") if isinstance(aff, dict) else None
        if not isinstance(pkg, dict) or str(pkg.get("ecosystem", "")).split(":")[0] != osv_eco \
                or norm_name(eco, str(pkg.get("name", ""))) != norm:
            continue
        if version in (aff.get("versions") or []):
            return True
        for rng in aff.get("ranges") or []:
            if not isinstance(rng, dict) or rng.get("type") not in ("ECOSYSTEM", "SEMVER"):
                continue
            intro = None
            for ev in rng.get("events") or []:
                if not isinstance(ev, dict):
                    continue
                if "introduced" in ev:
                    intro = str(ev["introduced"])
                    continue
                if "fixed" not in ev and "last_affected" not in ev:
                    continue
                end = str(ev.get("fixed", ev.get("last_affected")))
                result = _osv_between(eco, version, intro, end, "last_affected" in ev)
                intro = None
                if result is True:
                    return True
                if result is None:
                    verdict = None
            if intro is not None:
                result = _osv_between(eco, version, intro, None, False)
                if result is True:
                    return True
                if result is None:
                    verdict = None
    return verdict


def _osv_severity(record: dict) -> dict:
    db = record.get("database_specific") if isinstance(record.get("database_specific"), dict) else {}
    out = {"band": _SEVERITY_WORDS.get(str(db.get("severity") or "").lower())}
    for entry in record.get("severity") or []:
        if isinstance(entry, dict) and entry.get("type") in ("CVSS_V4", "CVSS_V3") and isinstance(entry.get("score"), str):
            out["cvss_vector"] = entry["score"]
            out["cvss_version"] = "4.0" if entry["type"] == "CVSS_V4" else (
                re.match(r"CVSS:(\d\.\d)/", entry["score"]).group(1) if re.match(r"CVSS:(\d\.\d)/", entry["score"]) else "3.1")
            break
    return out


def _parse_time(text: str) -> datetime:
    value = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


# --- SU-03: look-alike names ---------------------------------------------------------------------

# Letters from other scripts that look like Latin ones, folded before comparing names.
_LOOKALIKE = str.maketrans({
    "\u0430": "a", "\u0432": "b", "\u0435": "e", "\u0455": "s", "\u0456": "i", "\u0458": "j", "\u043a": "k", "\u043c": "m",
    "\u043d": "h", "\u043e": "o", "\u0440": "p", "\u0441": "c", "\u0442": "t", "\u0443": "y", "\u0445": "x", "\u0501": "d",
    "\u051b": "q", "\u051d": "w", "\u0261": "g", "\u0131": "i", "\u03b1": "a", "\u03b2": "b", "\u03b5": "e", "\u03b9": "i",
    "\u03ba": "k", "\u03bd": "v", "\u03bf": "o", "\u03c1": "p", "\u03c4": "t", "\u03c5": "u", "\u03c7": "x", "\u2113": "l",
})


def skeleton(name: str) -> str:
    text = unicodedata.normalize("NFKD", name)
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).translate(_LOOKALIKE).lower()
    return text.replace("rn", "m").replace("vv", "w").replace("0", "o").replace("1", "l")


def osa_distance(a: str, b: str, limit: int) -> int:
    """Optimal string alignment distance (a swap of neighbours counts 1), capped at limit + 1."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    before, prev = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            value = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                value = min(value, before[j - 2] + 1)
            cur[j] = value
        if min(cur) > limit:
            return limit + 1
        before, prev = prev, cur
    return min(prev[-1], limit + 1)


class Popular:
    """The curated list in assets/data/popular-packages.json, normalised per ecosystem."""

    def __init__(self, doc: dict):
        lists, allow = doc.get("ecosystems"), doc.get("allowlist")
        if not isinstance(lists, dict) or not isinstance(allow, dict):
            raise al.AuditError(f"{POPULAR_FILE.name}: 'ecosystems' and 'allowlist' must be objects")
        self.names, self.allow, self.skeletons = {}, {}, {}
        for eco, key in TYPOSQUAT_LISTS.items():
            names = lists.get(key)
            if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
                raise al.AuditError(f"{POPULAR_FILE.name}: ecosystems.{key} must be a list of names")
            self.names[eco] = sorted({norm_name(eco, n) for n in names})
            self.allow[eco] = {norm_name(eco, n) for n in allow.get(key) or [] if isinstance(n, str)}
            sk = {}
            for n in self.names[eco]:
                sk.setdefault(skeleton(n), n)
            self.skeletons[eco] = sk
        scopes = doc.get("trusted_npm_scopes") or []
        self.trusted_scopes = {s.lower().lstrip("@") for s in scopes if isinstance(s, str)}

    @classmethod
    def load(cls):
        return cls(al.load_json(POPULAR_FILE))

    def suspicion(self, eco: str, name: str):
        """(target or None, reason key, distance) when the name imitates a popular one, else None."""
        if eco not in self.names:
            return None
        norm = norm_name(eco, name)
        names = self.names[eco]
        if norm in names or norm in self.allow[eco]:
            return None
        if not name.isascii():
            target = self.skeletons[eco].get(skeleton(norm))
            return (target, "confusable", 0) if target else (None, "nonascii", 0)
        if eco == "npm" and norm.startswith("@") and "/" in norm:
            scope, base = norm[1:].split("/", 1)
            if base in names and scope not in self.trusted_scopes and len(base) >= 3 and base in scope:
                return base, "scope", 0
        if eco == "npm":
            folded = re.sub(r"[-_.]", "-", norm)
            for p in names:
                if re.sub(r"[-_.]", "-", p) == folded:
                    return p, "separator", 0
        target = self.skeletons[eco].get(skeleton(norm))
        if target and target != norm:
            return target, "confusable", 0
        best = None
        for p in names:
            limit = 2 if len(p) >= 10 else 1 if len(p) >= 5 else 0
            if not limit:
                continue
            d = osa_distance(norm, p, limit)
            if 0 < d <= limit and (best is None or (d, p) < (best[2], best[0])):
                best = (p, "distance", d)
        return best


def check_typosquats(deps: list, popular: Popular) -> list:
    out, cache, seen = [], {}, set()
    for d in sorted(deps, key=Dep.sort_key):
        if d.kind != "registry" or d.eco not in popular.names:
            continue
        key = (d.file, d.line, d.eco, d.norm)
        if key in seen:
            continue
        seen.add(key)
        if (d.eco, d.name) not in cache:
            cache[(d.eco, d.name)] = popular.suspicion(d.eco, d.name)
        hit = cache[(d.eco, d.name)]
        if not hit:
            continue
        target, reason, distance = hit
        if reason == "nonascii":
            texts = _texts("squat_ascii", name=_show(d.name))
        else:
            r_en, r_pt = SQUAT_REASON[reason]
            texts = _texts("squat", name=_show(d.name), target=target, reason=r_en.format(n=distance))
            texts = (texts[0], _texts("squat", name=_show(d.name), target=target, reason=r_pt.format(n=distance))[1])
        out.append(make_finding(SU03, "FAIL", "dependency:typosquat", file=d.file, line=d.line, context=d.context,
                                evidence=d.evidence, severity="HIGH", texts=texts, data=d.data()))
    return out


# --- the stage -----------------------------------------------------------------------------------

_SAFE_NAME_RE = re.compile(r"[A-Za-z0-9@/._:~+-]{1,214}")
_SAFE_VERSION_RE = re.compile(r"[A-Za-z0-9._+~-]{1,80}")


def plan(col: Collector, idx: Index) -> tuple:
    """(vulnerability targets, malware-name targets, local SU-02/SU-03 findings)."""
    vuln, names, local = {}, {}, []
    for d in sorted(col.deps, key=Dep.sort_key):
        if d.kind == "local":
            continue
        common = dict(file=d.file, line=d.line, context=d.context, evidence=d.evidence, data=d.data())
        has_source = ECOSYSTEMS[d.eco][0] is not None
        if d.kind == "registry" and has_source and not (
                _SAFE_NAME_RE.fullmatch(d.name) and (d.version is None or _SAFE_VERSION_RE.fullmatch(d.version))):
            for cid, det in ((SU02, "dependency:vulnerable_dependencies"), (SU03, "dependency:malicious_packages")):
                if cid == SU03 or not idx.skip(d):
                    local.append(make_finding(cid, "INCONCLUSIVE", det, texts=_texts("unsafe_name", name=_show(d.name)),
                                              **common))
            continue
        runner_local = d.scope == "runner" and d.eco == "npm" and d.version is None and d.norm in idx.npm_declared
        if not runner_local:
            if d.kind == "remote":
                local.append(make_finding(SU03, "INCONCLUSIVE", "dependency:malicious_packages",
                                          texts=_texts("malware_remote", name=_show(d.name)), **common))
            elif not has_source:
                local.append(make_finding(SU03, "INCONCLUSIVE", "dependency:malicious_packages",
                                          texts=_texts("no_malware_source", name=_show(d.name),
                                                       ecosystem=ECOSYSTEMS[d.eco][2]), **common))
            else:
                names.setdefault((d.eco, d.norm, d.version), []).append(d)
        if idx.skip(d):
            continue
        if d.kind == "remote":
            local.append(make_finding(SU02, "INCONCLUSIVE", "dependency:vulnerable_dependencies",
                                      texts=_texts("pin_remote", name=_show(d.name)), **common))
        elif d.version is None:
            local.append(make_finding(SU02, "INCONCLUSIVE", "dependency:vulnerable_dependencies",
                                      texts=_texts("pin", name=_show(d.name)), **common))
        elif not has_source:
            local.append(make_finding(SU02, "INCONCLUSIVE", "dependency:vulnerable_dependencies",
                                      texts=_texts("no_source", name=_show(d.name), ecosystem=ECOSYSTEMS[d.eco][2]),
                                      **common))
        else:
            vuln.setdefault((d.eco, d.norm, d.version), []).append(d)
    return vuln, names, local


def _sort_findings(findings: list) -> list:
    unique = {json.dumps(f, sort_keys=True, ensure_ascii=False): f for f in findings}
    return [unique[k] for k in sorted(unique, key=lambda k: (al.finding_key(unique[k]), k))]


def audit(inventory: dict, policy: dict, http: Http, cache_dir=None, now=None, popular=None) -> dict:
    """The findings.dependency.json document for one skill."""
    snap = Snapshot(inventory, policy)
    col = Collector(snap)
    col.collect()
    idx = Index(col)
    popular = popular or Popular.load()
    findings = check_su01(col, idx) + check_su04(col) + problem_findings(col)
    vuln_targets, name_targets, local = plan(col, idx)
    findings += local + check_typosquats(col.deps, popular)
    lookup = Lookup(http, policy, cache_dir=cache_dir, now=now)
    lookup.run(vuln_targets, name_targets)
    if vuln_targets and SU02 not in lookup.errors:
        lookup.run_osv(vuln_targets)
    lookup.apply_kev()
    findings += lookup.findings
    evaluated = [SU01, SU04]
    inconclusive = []
    for cid in (SU02, SU03):
        if cid in lookup.errors:
            en, pt = lookup.errors[cid]
            inconclusive.append({"check_id": cid, "reason_en": _clip(en, 400), "reason_pt": _clip(pt, 440)})
        else:
            evaluated.append(cid)
    return {
        "schema": "stage-findings/1", "stage": STAGE, "auditor_version": al.VERSION,
        "skill": {"name": inventory["skill_name"], "aggregate_sha256": inventory["aggregate_sha256"]},
        "evaluated_checks": sorted(evaluated),
        "inconclusive_checks": sorted(inconclusive, key=lambda x: x["check_id"]),
        "sources": dict(sorted(lookup.sources.items())),
        "findings": _sort_findings(findings),
        "_stats": {"dependencies": len(col.deps), "requests": http.sent},
    }


def parse_now(text):
    if not text:
        return datetime.now(timezone.utc)
    try:
        return _parse_time(text)
    except ValueError:
        raise al.AuditError(f"--now: not an ISO 8601 timestamp: {text!r}") from None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Dependency stage of skill-security-auditor (SU-01 to SU-04).")
    ap.add_argument("--skill", required=True, help="skill folder of a run, holding inventory.json")
    ap.add_argument("--policy", action="append", default=[], help="stricter policy override (repeatable)")
    ap.add_argument("--offline", action="store_true", help="no network: SU-02 and SU-03 become inconclusive")
    replay = ap.add_mutually_exclusive_group()
    replay.add_argument("--record", metavar="DIR", help="store every response, keyed by request")
    replay.add_argument("--responses", metavar="DIR", help="answer requests from recorded responses only")
    ap.add_argument("--cache", metavar="DIR", help="cache folder for the KEV catalog (24 h)")
    ap.add_argument("--now", metavar="ISO", help="timestamp to use, for reproducible output")
    args = ap.parse_args(argv)
    try:
        now = parse_now(args.now)
        policy, _sha, _used = al.load_policy(args.policy)
        skill_dir = Path(args.skill)
        inventory_path = skill_dir / "inventory.json"
        if not inventory_path.is_file():
            raise al.AuditError(f"{inventory_path} not found")
        inventory = al.load_json(inventory_path)
        al.validate_or_raise(inventory, "inventory.schema.json", "inventory.json")
        http = Http(policy, offline=args.offline, record=args.record, responses=args.responses)
        doc = audit(inventory, policy, http, cache_dir=args.cache, now=now)
        stats = doc.pop("_stats")
        al.validate_or_raise(doc, "stage-findings.schema.json", "findings.dependency.json")
        out = skill_dir / "findings.dependency.json"
        al.write_json(out, doc)
    except (al.AuditError, OSError, ValueError) as e:
        print(f"error: {_show(e, 400)}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 - report, never crash without a message
        print(f"error: internal error ({type(e).__name__}: {_show(e, 300)})", file=sys.stderr)
        return 2
    counts = {}
    for f in doc["findings"]:
        counts.setdefault(f["check_id"], {}).setdefault(f["status"], 0)
        counts[f["check_id"]][f["status"]] += 1
    print(json.dumps({"stage": STAGE, "skill": doc["skill"]["name"], "output": str(out),
                      "evaluated_checks": doc["evaluated_checks"],
                      "inconclusive_checks": [c["check_id"] for c in doc["inconclusive_checks"]],
                      "findings": counts, "sources": doc["sources"], **stats}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
