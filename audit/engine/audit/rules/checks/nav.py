# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`NAV` pack — navigation.

Anchor: `docs/framework/phased-approach.md` § Key Deliverables.

Implemented here: `NAV-01` … `NAV-05`. The first three are scored; `NAV-04` and `NAV-05` are
informational (`scored=False` in the registry) and are reported but earn no credit.

* **NAV-01** — at least one non-root component declared by a build manifest is `PASS`. A single-root
  repository that still declares a manifest is `PASS` (the boundary exists, it is just the root).
  Candidate components (undeclared multi-app layouts) are `PARTIAL`, because the layout exists but
  nothing declares it. Nothing at all is ``UNKNOWN``, not `FAIL`: an unrecognised ecosystem is not
  proof that boundaries are absent.
* **NAV-02** — a language-appropriate entry point (npm `main`/`bin`/`exports`, a `__main__.py`, a
  conventional `main.py`/`app.py`/`manage.py` or a Python manifest script entry, JVM `main`, a `@SpringBootApplication`/`@QuarkusMain` annotation or a
  build dependency on `io.quarkus` (Quarkus apps conventionally have no literal `main` — the
  Quarkus runtime itself is the entry point), Go/Rust `func main`, a `bin/` script) is `PASS`. A
  recognised ecosystem with none is `FAIL`; no recognised ecosystem is ``UNKNOWN``. An
  `if __name__ == "__main__"` guard alone does not count: helper scripts and dev tools carry one too.
* **NAV-03** — a census, never a verdict on heuristics: oversized files, catch-all directories,
  checked-in binaries and minified assets. All-zero is `PASS`; any count is `PARTIAL`, with the
  counts and the documented thresholds in `detail`. It never `FAIL`s. A lockfile, matched by exact
  base name (`audit.stack.LOCKFILE_NAMES`), is left out of the size count, and `detail` names it.
* **NAV-04** — informational: `docs/architecture/`, an ADR directory, or a diagram exists.
* **NAV-05** — informational docstring census over public symbols. The method is stated in `detail`;
  when "public" cannot be defined for the files present the check is ``UNKNOWN``.

Deliberate limits, recorded rather than hidden. NAV-02 reads a fixed, documented set of entry-point
signals per ecosystem rather than resolving one semantically. NAV-05 is a best-effort static
approximation of "public"; it never executes or reflects. Python is parsed with the stdlib `ast`:
module-level functions and classes plus the methods of public classes (nested public classes too, never a
function inside a function), names not starting with an underscore (so no dunder method), and documented
means `ast.get_docstring` finds one. A test file (a `tests` or `test` directory in its path, or a
`test_*.py` or `*_test.py` name) is left out. A file `ast` cannot parse falls back to column-0
`def`/`class` lines with a docstring on the next code line. TypeScript/JavaScript counts exported
declarations only, preceded by a `/** */` block; class members are not counted.
"""

from __future__ import annotations

from audit.rules.spec import CheckSpec
from audit.evaluate import CheckOutcome
from audit.findings import Finding, Verdict
from audit.rules.payloads import Payload
from audit.findings import Evidence, Severity, statement
from audit.rules.spec import declare
import json
import re
from audit.scan import Inventory, Kind
from audit.stack import LOCKFILE_NAMES
import ast
import warnings
from audit.rules.payloads import Ratio

# --- shared helpers ---


def _outcome(
    spec, verdict: Verdict, summary: str = "", findings: list[Finding] | None = None, data: Payload | None = None
) -> CheckOutcome:
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        verdict,
        spec.status,
        summary=summary,
        data=data,
        findings=findings or [],
    )


def _unknown(spec, reason: str) -> CheckOutcome:
    return _outcome(spec, Verdict.UNKNOWN, reason)


# --- nav_01 ---

_SPEC_NAV_01 = declare("NAV-01", "Declared component boundaries", "A", Severity.DEGRADER)


# ===========================================================================
# NAV-01 — declared component boundaries
# ===========================================================================


def check_nav01(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    members = [c for c in components.declared if not c.is_root]
    if members:
        detail = ", ".join(f"{c.path} (by {c.declared_by})" for c in members[:6])
        return _outcome(spec, Verdict.PASS, f"{len(members)} declared component(s): {detail}")

    if components.candidates:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"{len(components.candidates)} candidate component(s), none declared",
            [
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.PARTIAL,
                    statement=statement(
                        "scope work to a bounded component",
                        f"{', '.join(components.candidates[:6])} look like components but no build "
                        f"manifest declares them",
                    ),
                    evidence=[Evidence(path) for path in components.candidates[:12]],
                    remediation="Declare the components in a workspace manifest (npm workspaces, "
                    "pnpm-workspace.yaml, Maven modules, Gradle includes) so blast radius "
                    "is scoped.",
                ),
            ],
        )

    root = next((c for c in components.declared if c.is_root), None)
    if root is not None and root.manifest:
        return _outcome(spec, Verdict.PASS, f"single-root repository declares {root.manifest}")

    if stack.ecosystems:
        return _unknown(
            spec,
            "no build manifest the component detector reads declares a component; ecosystems: "
            + ", ".join(sorted(stack.ecosystems)),
        )
    return _unknown(spec, "no build manifest declares a component; stack not recognised")


def _reads_nav_01():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import COMPONENTS, GLOB, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(
                ROOT,
                "package.json",
                "pnpm-workspace.yaml",
                "pom.xml",
                "settings.gradle",
                "settings.gradle.kts",
                "go.work",
                "Cargo.toml",
                via=COMPONENTS,
            ),
            *_at(
                ROOT,
                "pyproject.toml",
                "build.gradle",
                "build.gradle.kts",
                "go.mod",
                "Gemfile",
                "composer.json",
                via=COMPONENTS,
            ),
            *_at(ROOT, "*.sln", "*.slnx", "*.csproj", "*.fsproj", "*.vbproj", via=COMPONENTS),
            *_at(
                GLOB,
                "apps/*",
                "services/*",
                "packages/*",
                "components/*",
                "modules/*",
                "libs/*",
                "workers/*",
                via=COMPONENTS,
            ),
        ),
        what=What("key"),
        binding="file",
        note=(
            "Workspace members are read from the root manifests (components.py); a member or candidate counts"
            " when a build manifest is found under it. When the root folder itself holds no build manifest, a"
            " top-level folder with one in it is a candidate too. The root counts as declared when any of the nine "
            "manifest names is found at any depth, or a .NET solution or project file is in the root folder"
            " itself (in a member's or candidate's own folder for that member or candidate)."
        ),
    )


# --- nav_02 ---

_SPEC_NAV_02 = declare("NAV-02", "Obvious entry points", "B", Severity.DEGRADER)


def _has_exact(inventory: Inventory, rel: str) -> bool:
    """Exact path membership: unlike ``Inventory.has``, never a suffix match at any depth."""
    return any(f.rel == rel for f in inventory.files)


# ===========================================================================
# NAV-02 — obvious entry points
# ===========================================================================

_NODE_INDEX_FILES = (
    "index.js",
    "index.ts",
    "index.mjs",
    "index.cjs",
    "src/index.js",
    "src/index.ts",
    "src/index.mjs",
    "server.js",
    "server.ts",
    "src/server.js",
    "src/server.ts",
    "main.js",
    "main.ts",
    "main.mjs",
    "main.cjs",
    "src/main.js",
    "src/main.ts",
    "app.js",
    "app.ts",
    "src/app.js",
    "src/app.ts",
)

_ENTRY_NAMES: dict[str, tuple[str, ...]] = {
    "dotnet": ("Program.cs", "program.cs", "src/Program.cs"),
    "ruby": ("config.ru", "app.rb", "main.rb", "bin/rails", "bin/setup"),
    "php": ("index.php", "public/index.php", "bin/console"),
}


def _node_entry(inventory: Inventory) -> list[str]:
    found: list[str] = []
    text = inventory.read("package.json")
    if text:
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = {}
        if isinstance(data, dict):
            if data.get("main"):
                found.append(f"package.json:main={data['main']}")
            if data.get("bin"):
                found.append("package.json:bin")
            if data.get("exports"):
                found.append("package.json:exports")
    for rel in _NODE_INDEX_FILES:
        if _has_exact(inventory, rel):
            found.append(rel)
    return found


def _python_entry(inventory: Inventory) -> list[str]:
    """A `__main__.py`, a conventional main/app/manage file, or a manifest script entry.

    An `if __name__ == "__main__"` guard alone is not an entry point: every helper script and dev tool
    carries one (the playbooks' own check templates do), so it gave a library or a tooling folder false
    credit. A guarded file that is the real entry point is named by one of the signals above.
    """
    found: list[str] = []
    for entry in inventory.files:
        if entry.rel.endswith("__main__.py"):
            found.append(entry.rel)
    for rel in ("main.py", "app.py", "src/main.py", "src/app.py", "manage.py"):
        if _has_exact(inventory, rel):
            found.append(rel)
    for manifest in ("pyproject.toml", "setup.py", "setup.cfg"):
        text = inventory.read(manifest)
        if text and re.search(r"(?i)console_scripts|\[project\.scripts\]|entry_points", text):
            found.append(f"{manifest}:entry point")
    return found


def _grep_sources(inventory: Inventory, pattern: str, limit: int = 10) -> list[str]:
    return [rel for rel, _line, _text in inventory.grep(pattern, kinds=(Kind.SOURCE,), limit=limit)]


def _jvm_entry(inventory: Inventory) -> list[str]:
    found = _grep_sources(
        inventory,
        r"public\s+static\s+void\s+main\s*\(|fun\s+main\s*\(|"
        r"@SpringBootApplication|@QuarkusMain",
    )
    # Quarkus apps conventionally have no literal main method at all: the Quarkus runtime itself
    # is the entry point, launched by its own build plugin/dependency. A build dependency on
    # `io.quarkus` is that framework's own bootstrap convention, the same way `@SpringBootApplication`
    # is Spring Boot's — so it is read from the build manifest, not guessed from source shape.
    found += [rel for rel, _line, _text in inventory.grep(r"io\.quarkus", kinds=(Kind.BUILD,), limit=5)]
    return found


def _go_entry(inventory: Inventory) -> list[str]:
    return _grep_sources(inventory, r"^func\s+main\s*\(")


def _rust_entry(inventory: Inventory) -> list[str]:
    found: list[str] = []
    for rel in ("src/main.rs", "src/bin/main.rs", "main.rs"):
        if _has_exact(inventory, rel):
            found.append(rel)
    cargo = inventory.read("Cargo.toml")
    if cargo and re.search(r"\[\[\s*bin\s*\]\]", cargo):
        found.append("Cargo.toml:[[bin]]")
    return found


_DETECTORS = {
    "node": _node_entry,
    "python": _python_entry,
    "jvm": _jvm_entry,
    "go": _go_entry,
    "rust": _rust_entry,
}


def _entry_points(inventory: Inventory, ecosystems: set[str]) -> list[str]:
    found: list[str] = []
    for eco in sorted(ecosystems):
        detector = _DETECTORS.get(eco)
        if detector:
            found += detector(inventory)
        for rel in _ENTRY_NAMES.get(eco, ()):
            if _has_exact(inventory, rel):
                found.append(rel)
    seen: set[str] = set()
    unique: list[str] = []
    for item in found:
        if item not in seen:
            seen.add(item)
            unique.append(item)
    return unique


def check_nav02(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    if not stack.ecosystems:
        return _unknown(spec, "no recognised ecosystem, so an entry point cannot be located")

    found = _entry_points(inventory, stack.ecosystems)
    ecosystems = ", ".join(sorted(stack.ecosystems))
    if found:
        return _outcome(spec, Verdict.PASS, f"entry point(s): {', '.join(found[:6])}")

    return _outcome(
        spec,
        Verdict.FAIL,
        f"no entry point found for {ecosystems}",
        [
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.FAIL,
                statement=statement(
                    "find where execution begins",
                    f"the {ecosystems} project declares no entry point (main, bin, __main__, Application or func main)",
                ),
                remediation="Declare the entry point in the manifest (package.json main/bin, "
                "pyproject scripts, a Gradle main class) or name the executable file so "
                "an agent can tell live code from dead code.",
            ),
        ],
    )


def _reads_nav_02():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(
                ROOT,
                "package.json",
                "index.js",
                "index.ts",
                "index.mjs",
                "index.cjs",
                "src/index.js",
                "src/index.ts",
                "src/index.mjs",
                "server.js",
                "server.ts",
                "src/server.js",
                "src/server.ts",
                "main.js",
                "main.ts",
                "main.mjs",
                "main.cjs",
                "src/main.js",
                "src/main.ts",
                "app.js",
                "app.ts",
                "src/app.js",
                "src/app.ts",
                "main.py",
                "app.py",
                "src/main.py",
                "src/app.py",
                "manage.py",
                "pyproject.toml",
                "setup.py",
                "setup.cfg",
                "src/main.rs",
                "src/bin/main.rs",
                "main.rs",
                "Cargo.toml",
                "Program.cs",
                "program.cs",
                "src/Program.cs",
                "config.ru",
                "app.rb",
                "main.rb",
                "bin/rails",
                "bin/setup",
                "index.php",
                "public/index.php",
                "bin/console",
            ),
            *_at(ANY_DEPTH, "__main__.py"),
            *_at(GLOB, "**"),
        ),
        what=What("exists"),
        binding="line",
        note=(
            "Fixed names are matched by exact path per detected ecosystem; source files (glob **) are grepped"
            " for a line that starts with func main(, a JVM main method or a Spring Boot or Quarkus marker,"
            " and build files for io.quarkus. A Python __main__ guard alone is not read."
        ),
    )


# --- nav_03 ---

_SPEC_NAV_03 = declare("NAV-03", "Structural red flags", "B", Severity.COSMETIC)


#: Files larger than this are counted as oversized (NAV-03). Documented, not tuned.
LARGE_FILE_BYTES = 512 * 1024

#: A directory holding more than this many immediate files is a catch-all (NAV-03). Documented.
CATCH_ALL_FILES = 50


# ===========================================================================
# NAV-03 — structural red flags (informational counts, never FAIL)
# ===========================================================================


def check_nav03(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    large = sorted(f.rel for f in inventory.files if f.size > LARGE_FILE_BYTES)
    lockfiles = [rel for rel in large if rel.rsplit("/", 1)[-1] in LOCKFILE_NAMES]
    oversized = [rel for rel in large if rel.rsplit("/", 1)[-1] not in LOCKFILE_NAMES]
    binaries = sorted(f.rel for f in inventory.files if f.kind is Kind.BINARY)
    minified = sorted(f.rel for f in inventory.files if f.kind is Kind.GENERATED and ".min." in f.rel.lower())

    per_dir: dict[str, int] = {}
    for entry in inventory.files:
        parent = entry.rel.rsplit("/", 1)[0] if "/" in entry.rel else "."
        per_dir[parent] = per_dir.get(parent, 0) + 1
    catch_all = sorted(directory for directory, count in per_dir.items() if count > CATCH_ALL_FILES)

    detail = (
        f"oversized(>{LARGE_FILE_BYTES} B): {len(oversized)}; "
        f"catch-all dirs(>{CATCH_ALL_FILES} files): {len(catch_all)}; "
        f"binaries: {len(binaries)}; minified: {len(minified)}"
    )
    if lockfiles:
        detail += f"; lockfiles over the size, not counted: {len(lockfiles)} ({', '.join(lockfiles[:6])})"
    flags = oversized + catch_all + binaries + minified
    if not flags:
        return _outcome(spec, Verdict.PASS, detail)

    return _outcome(
        spec,
        Verdict.PARTIAL,
        detail,
        [
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.PARTIAL,
                statement=statement(
                    "work in a codebase without obvious structural traps",
                    f"{len(oversized)} oversized file(s), {len(catch_all)} catch-all director(y/ies), "
                    f"{len(binaries)} checked-in binary file(s) and {len(minified)} minified asset(s)",
                ),
                evidence=[Evidence(rel) for rel in (oversized + catch_all + binaries + minified)[:12]],
                remediation="Split oversized files, break up catch-all directories, and keep binaries "
                "and minified assets out of the tree (generate them in the build).",
            ),
        ],
    )


def _reads_nav_03():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import GLOB, Reads, What, _at

    return Reads(
        where=(*_at(GLOB, "**"),),
        what=What("exists"),
        binding="file",
        note=(
            "Every scanned file: over 512 KiB, a folder with more than 50 files of its own, a binary, or a "
            "generated file with .min. in its path. A file whose exact base name is a lockfile name "
            "(stack.LOCKFILE_NAMES) is left out of the size count."
        ),
    )


# --- nav_04 ---

_SPEC_NAV_04 = declare("NAV-04", "Architecture orientation artifact", "A", Severity.COSMETIC, scored=False)


# ===========================================================================
# NAV-04 — architecture orientation artifact (informational)
# ===========================================================================

_DIAGRAM_SUFFIXES = (".mmd", ".puml", ".drawio", ".excalidraw", ".svg", ".png")


def check_nav04(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    has_arch = any(f.rel.startswith("docs/architecture/") for f in inventory.files)
    has_adr = any(f.rel.startswith(("docs/architecture/adrs/", "docs/adr/")) for f in inventory.files)
    diagrams = sorted(f.rel for f in inventory.files if f.rel.lower().endswith(_DIAGRAM_SUFFIXES))

    if has_arch or has_adr or diagrams:
        parts = []
        if has_arch:
            parts.append("docs/architecture/")
        if has_adr:
            parts.append("an ADR directory")
        if diagrams:
            parts.append(f"{len(diagrams)} diagram(s)")
        return _outcome(spec, Verdict.PASS, "; ".join(parts))

    return _outcome(
        spec,
        Verdict.FAIL,
        "no architecture orientation artifact",
        [
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.FAIL,
                statement=statement(
                    "orient itself from a map instead of exploring blindly",
                    "no docs/architecture/, ADR directory or diagram exists",
                ),
                remediation="Add a short architecture page (with a diagram) so an agent can orient before it explores.",
            ),
        ],
    )


def _reads_nav_04():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, Reads, What, _at

    return Reads(
        where=(
            *_at(GLOB, "docs/architecture/**", "docs/adr/**"),
            *_at(ANY_DEPTH, "*.mmd", "*.puml", "*.drawio", "*.excalidraw", "*.svg", "*.png"),
        ),
        what=What("exists"),
        binding="file",
        note=(
            "Any file under docs/architecture/ or docs/adr/, or any file whose lower-case name ends with a "
            "diagram suffix; a Mermaid block inside a page does not count."
        ),
    )


# --- nav_05 ---

_SPEC_NAV_05 = declare("NAV-05", "Public-symbol documentation coverage", "B", Severity.COSMETIC, scored=False)


# ===========================================================================
# NAV-05 — public-symbol documentation coverage (informational)
# ===========================================================================

_PY_PUBLIC_RE = re.compile(r"^(?:async\s+)?def\s+([A-Za-z_]\w*)|^class\s+([A-Za-z_]\w*)")
_TS_EXPORT_RE = re.compile(
    r"^export\s+(?:default\s+)?(?:async\s+)?"
    r"(?:function|class|const|let|var|interface|type|enum)\s+([A-Za-z_$][\w$]*)"
)
_TS_SUFFIXES = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")

#: A `.py` file under a directory with one of these names is a test file, left out of the census (NAV-05).
_PY_TEST_DIRS = frozenset({"tests", "test"})


def _language(inventory: Inventory, stack) -> str | None:
    counts = {"python": 0, "typescript": 0}
    for entry in inventory.files:
        if entry.rel.endswith(".py"):
            counts["python"] += 1
        elif entry.rel.endswith(_TS_SUFFIXES):
            counts["typescript"] += 1
    if "python" in stack.ecosystems and counts["python"]:
        return "python"
    if "node" in stack.ecosystems and counts["typescript"]:
        return "typescript"
    if counts["python"] >= counts["typescript"] and counts["python"]:
        return "python"
    if counts["typescript"]:
        return "typescript"
    return None


def _next_code_line(lines: list[str], start: int) -> str | None:
    index = start
    while index < len(lines) and not lines[index].strip():
        index += 1
    return lines[index] if index < len(lines) else None


def _python_test_file(rel: str) -> bool:
    parts = rel.split("/")
    name = parts[-1]
    return any(part in _PY_TEST_DIRS for part in parts[:-1]) or name.startswith("test_") or name.endswith("_test.py")


def _python_line_census(text: str) -> tuple[int, int]:
    """The fallback for a file `ast` cannot parse: column-0 `def`/`class`, docstring on the next code line."""
    total = documented = 0
    lines = text.splitlines()
    for index, line in enumerate(lines):
        match = _PY_PUBLIC_RE.match(line)
        if not match:
            continue
        name = match.group(1) or match.group(2)
        if name.startswith("_"):
            continue
        total += 1
        following = _next_code_line(lines, index + 1)
        if following is not None and following.lstrip().startswith(('"""', "'''")):
            documented += 1
    return total, documented


def _python_ast_census(body: list[ast.stmt]) -> tuple[int, int]:
    total = documented = 0
    for node in body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) or node.name.startswith("_"):
            continue
        total += 1
        if ast.get_docstring(node) is not None:
            documented += 1
        if isinstance(node, ast.ClassDef):
            inner_total, inner_documented = _python_ast_census(node.body)
            total += inner_total
            documented += inner_documented
    return total, documented


def _python_census(inventory: Inventory) -> tuple[int, int, int]:
    """Count (public symbols, documented ones, files read by the line fallback) over non-test `.py` files."""
    total = documented = fallback = 0
    for entry in inventory.files:
        if not entry.rel.endswith(".py") or not entry.has_text or _python_test_file(entry.rel):
            continue
        text = inventory.read(entry.rel) or ""
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                tree = ast.parse(text, filename=entry.rel)
        except (SyntaxError, ValueError):
            fallback += 1
            file_total, file_documented = _python_line_census(text)
        else:
            file_total, file_documented = _python_ast_census(tree.body)
        total += file_total
        documented += file_documented
    return total, documented, fallback


def _ts_census(inventory: Inventory) -> tuple[int, int]:
    total = documented = 0
    for entry in inventory.files:
        if not entry.rel.endswith(_TS_SUFFIXES) or not entry.has_text:
            continue
        lines = (inventory.read(entry.rel) or "").splitlines()
        for index, line in enumerate(lines):
            if not _TS_EXPORT_RE.match(line):
                continue
            total += 1
            cursor = index - 1
            while cursor >= 0 and not lines[cursor].strip():
                cursor -= 1
            if cursor >= 0 and lines[cursor].strip().endswith("*/"):
                while cursor >= 0 and "/**" not in lines[cursor]:
                    cursor -= 1
                if cursor >= 0:
                    documented += 1
    return total, documented


def check_nav05(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    language = _language(inventory, stack)
    if language is None:
        return _unknown(spec, "no recognised source language, so 'public' cannot be defined")

    fallback = 0
    if language == "python":
        total, documented, fallback = _python_census(inventory)
        method = (
            "python: module-level def/class and the methods of public classes, names not starting with '_', "
            "test files left out (ast; a file that does not parse falls back to column-0 def/class)"
        )
    else:
        total, documented = _ts_census(inventory)
        method = "typescript: exported declarations (class members not counted)"
    if total == 0:
        return _unknown(spec, f"{language}: no public symbols detected ({method})")

    ratio = documented / total
    detail = f"{documented}/{total} public symbols documented ({ratio:.0%}); method: {method}"
    if fallback:
        detail += f"; {fallback} file(s) did not parse and were read by the column-0 rule"
    verdict = Verdict.PASS if documented == total else Verdict.PARTIAL
    return _outcome(
        spec, verdict, detail, data=Ratio(numerator=documented, denominator=total, unit="public symbols", method=method)
    )


def _reads_nav_05():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, Reads, What, _at

    return Reads(
        where=(*_at(ANY_DEPTH, "*.py", "*.ts", "*.tsx", "*.js", "*.jsx", "*.mjs", "*.cjs"),),
        what=What("phrase"),
        binding="file",
        note=(
            "Python, parsed with ast: a module-level def, async def or class and a method of a public class, "
            "each with a public name, is documented when ast finds its docstring; a test file (a tests or test "
            "folder, a test_*.py or *_test.py name) is not read, and a file that does not parse falls back to "
            "column-0 lines with the docstring on the next non-blank line. TypeScript or JavaScript: an export "
            "declaration is documented when the line before (blank lines skipped) ends a /** */ block. Only the "
            "main language is read."
        ),
    )


#: Pack checks, in catalogue order. The registry assembles every family's SPECS into the catalogue.
SPECS: tuple[CheckSpec, ...] = (
    _SPEC_NAV_01,
    _SPEC_NAV_02,
    _SPEC_NAV_03,
    _SPEC_NAV_04,
    _SPEC_NAV_05,
)

IMPLEMENTATIONS = {
    "NAV-01": check_nav01,
    "NAV-02": check_nav02,
    "NAV-03": check_nav03,
    "NAV-04": check_nav04,
    "NAV-05": check_nav05,
}

READS = {
    "NAV-01": _reads_nav_01,
    "NAV-02": _reads_nav_02,
    "NAV-03": _reads_nav_03,
    "NAV-04": _reads_nav_04,
    "NAV-05": _reads_nav_05,
}
