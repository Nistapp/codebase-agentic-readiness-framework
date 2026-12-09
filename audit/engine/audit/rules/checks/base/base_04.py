# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""BASE-04: Coverage floor configured.

A real floor is a threshold key in active configuration whose value holds a number other than zero. Comment lines
are dropped first (``#`` and ``;`` in INI and TOML files, ``//`` lines and ``/* */`` blocks that start a line in
JavaScript and Gradle files, ``<!-- -->`` in a ``pom.xml``), so a commented-out threshold is not configuration. A
threshold whose every number is zero never fails, so it is ``FAIL``. A threshold with no number in its value (a
variable, an environment read) cannot be shown to be other than zero, so it is ``PARTIAL``.
"""

from __future__ import annotations

import json
import re

from audit.evaluate import CheckOutcome
from audit.findings import Evidence, Severity, Verdict
from audit.rules.spec import declare
from audit.rules.checks._common import README, entry_documents
from audit.scan import Inventory
from audit.rules.checks.base._shared import _DOCS, _finding, _outcome, _recognised, _unknown

SPEC = declare("BASE-04", "Coverage floor configured", "A", Severity.DEGRADER)

#: What a threshold holds: a number other than zero, no number at all, or only zeros. The order is the rank:
#: a file with a real floor and a zero threshold has a real floor.
_FLOOR = "floor"
_UNREAD = "unread"
_ZERO = "zero"
_RANK = (_FLOOR, _UNREAD, _ZERO)

#: A number literal on its own (``80``, ``0.80``, ``-10`` for Jest's "at most 10 uncovered"), not part of a name
#: such as ``v8``.
_NUMBER_RE = re.compile(r"(?<![\w.$])-?\d+(?:\.\d+)?(?!\w)")

#: Configs that carry a coverage floor, and a runner config that enables it through a key.
_FLOOR_FILES: tuple[str, ...] = (
    ".coveragerc",
    ".coveragerc.toml",
    "setup.cfg",
    "tox.ini",
    "pytest.ini",
    "pyproject.toml",
)
_FLOOR_FILE_RE = re.compile(
    r"(?i)fail_under\s*[:=]\s*[\"']?(-?\d+(?:\.\d+)?)|--cov-fail-under(?:=|\s+)[\"']?(-?\d+(?:\.\d+)?)"
)
_INI_COMMENT_RE = re.compile(r"^\s*[#;]")

_COVERAGE_CONFIG_GLOBS: tuple[str, ...] = (
    "vitest.config.*",
    "jest.config.*",
    "vite.config.*",
    "karma.conf.*",
)
#: A threshold key in a runner config; its value is read after the key.
_COVERAGE_CONFIG_RE = re.compile(r"\b(?:coverageThreshold|thresholds)\b[\"']?\s*[:=]")
_JS_STRING_RE = re.compile(r"'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\"|`[^`]*`")
_BLOCK_COMMENT_RE = re.compile(r"(?m)^[ \t]*/\*.*?\*/", re.DOTALL)

#: A ``coverageThreshold`` (Jest) or ``--cov-fail-under`` in a ``package.json`` at any depth, so an app's own manifest
#: counts in a repository with an app per folder.
_PACKAGE_FLOOR_RE = re.compile(r"coverageThreshold|--cov-fail-under")

#: A JaCoCo floor in a Gradle build: the ``jacocoTestCoverageVerification`` task with a ``minimum`` in a limit
#: (``minimum = 0.80``, ``minimum = "0.80".toBigDecimal()``, ``minimum.set(...)``).
_GRADLE_BUILDS: tuple[str, ...] = ("build.gradle", "build.gradle.kts")
_GRADLE_JACOCO_RE = re.compile(r"\bjacocoTestCoverageVerification\b")
_GRADLE_MINIMUM_RE = re.compile(r"\bminimum\s*(?:=|\.set\s*\()")

#: A JaCoCo floor in a Maven build: ``jacoco-maven-plugin`` running its ``check`` goal with a ``<minimum>``.
_MAVEN_JACOCO_RE = re.compile(r"<artifactId>\s*jacoco-maven-plugin\s*</artifactId>")
_MAVEN_CHECK_RE = re.compile(r"<goal>\s*check\s*</goal>")
_MAVEN_MINIMUM_RE = re.compile(r"<minimum>([^<]*)</minimum>")
_XML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)

_COVERAGE_PROSE_RE = re.compile(
    r"(?i)(?:coverage|covered)[^\n]{0,40}(?:threshold|minimum|fail|floor|at least|>=?)"
    r"|(?:threshold|minimum|at least)[^\n]{0,40}coverage"
    r"|\b\d{1,3}\s?%[^\n]{0,20}coverage|coverage[^\n]{0,20}\b\d{1,3}\s?%"
)


def _kind(values: list[float]) -> str:
    """A real floor when one number is not zero; only zeros is a zero floor; no number cannot be read."""
    if any(value != 0 for value in values):
        return _FLOOR
    return _ZERO if values else _UNREAD


def _best(kinds: list[str]) -> str | None:
    """The strongest of the thresholds one file holds, or ``None`` when it holds none."""
    for kind in _RANK:
        if kind in kinds:
            return kind
    return None


def _numbers(text: str) -> list[float]:
    return [float(match) for match in _NUMBER_RE.findall(text)]


def _fail_under_kinds(text: str) -> list[str]:
    """``fail_under = N`` and ``--cov-fail-under N``: a floor when N is not zero."""
    return [_kind([float(a or b)]) for a, b in _FLOOR_FILE_RE.findall(text)]


def _value_text(code: str, end: int) -> str:
    """The value written after a key: a whole ``{...}`` block, or the text up to the next ``,``, ``;``, ``}`` or line end."""
    i = end
    while i < len(code) and code[i] in " \t\r\n":
        i += 1
    if code[i : i + 1] == "{":
        depth = 0
        for j in range(i, len(code)):
            if code[j] == "{":
                depth += 1
            elif code[j] == "}":
                depth -= 1
                if depth == 0:
                    return code[i : j + 1]
        return code[i:]
    stops = [k for k in (code.find(ch, i) for ch in ",;}\n") if k != -1]
    return code[i : min(stops)] if stops else code[i:]


def _keyed_kinds(code: str, key_re: re.Pattern[str], *, drop_strings: bool) -> list[str]:
    """One kind per threshold key; a string in a JavaScript value is a path or a name, not a number."""
    kinds = []
    for match in key_re.finditer(code):
        value = _value_text(code, match.end())
        if drop_strings:
            value = _JS_STRING_RE.sub("", value)
        kinds.append(_kind(_numbers(value)))
    return kinds


def _strip_ini_comments(text: str) -> str:
    """Drop whole-line ``#`` and ``;`` comments so a commented-out ``fail_under`` is not read as configuration."""
    return "\n".join(line for line in text.splitlines() if not _INI_COMMENT_RE.match(line))


def _strip_js_comments(text: str) -> str:
    """Drop whole-line ``//`` comments and ``/* */`` blocks that start a line, so a commented-out threshold is not
    read as configuration. A ``/*`` inside a line (a glob such as ``src/**/*.ts``) is left alone."""
    text = _BLOCK_COMMENT_RE.sub("", text)
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("//"))


def _json_thresholds(node) -> list[list[float]]:
    """The numbers under each ``coverageThreshold`` key of a parsed ``package.json``, at any depth."""
    found: list[list[float]] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "coverageThreshold":
                found.append(_json_numbers(value))
            else:
                found.extend(_json_thresholds(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(_json_thresholds(item))
    return found


def _json_numbers(node) -> list[float]:
    if isinstance(node, bool):
        return []
    if isinstance(node, (int, float)):
        return [float(node)]
    if isinstance(node, dict):
        return [n for value in node.values() for n in _json_numbers(value)]
    if isinstance(node, list):
        return [n for item in node for n in _json_numbers(item)]
    return []


def _package_kinds(text: str) -> list[str]:
    kinds = _fail_under_kinds(text)
    try:
        data = json.loads(text)
    except ValueError:
        return kinds + _keyed_kinds(text, _COVERAGE_CONFIG_RE, drop_strings=True)
    return kinds + [_kind(numbers) for numbers in _json_thresholds(data)]


def _gradle_kinds(code: str) -> list[str]:
    """Each ``minimum`` of a JaCoCo verification task; the number may sit in a string (``"0.80".toBigDecimal()``)."""
    if not _GRADLE_JACOCO_RE.search(code):
        return []
    return _keyed_kinds(code, _GRADLE_MINIMUM_RE, drop_strings=False)


def _maven_kinds(xml: str) -> list[str]:
    if not (_MAVEN_JACOCO_RE.search(xml) and _MAVEN_CHECK_RE.search(xml)):
        return []
    return [_kind(_numbers(value)) for value in _MAVEN_MINIMUM_RE.findall(xml)]


def _coverage_thresholds(inventory: Inventory) -> dict[str, str]:
    """Each file that holds a coverage threshold, with the strongest kind it holds."""
    kinds: dict[str, list[str]] = {}

    def add(rel: str, found: list[str]) -> None:
        if found:
            kinds.setdefault(rel, []).extend(found)

    for rel in _FLOOR_FILES:
        text = inventory.read(rel)
        if text:
            add(rel, _fail_under_kinds(_strip_ini_comments(text)))
    for rel in inventory.match("package.json"):
        text = inventory.read(rel)
        if text and _PACKAGE_FLOOR_RE.search(text):
            add(rel, _package_kinds(text))
    for pattern in _COVERAGE_CONFIG_GLOBS:
        for rel in inventory.match(pattern):
            text = inventory.read(rel)
            if text:
                code = _strip_js_comments(text)
                add(rel, _keyed_kinds(code, _COVERAGE_CONFIG_RE, drop_strings=True) + _fail_under_kinds(code))
    for rel in inventory.match(*_GRADLE_BUILDS):
        text = inventory.read(rel)
        if text:
            add(rel, _gradle_kinds(_strip_js_comments(text)))
    for rel in inventory.match("pom.xml"):
        text = inventory.read(rel)
        if text:
            add(rel, _maven_kinds(_XML_COMMENT_RE.sub("", text)))
    return {rel: best for rel, found in sorted(kinds.items()) if (best := _best(found))}


def _coverage_floor_config(inventory: Inventory, stack) -> list[str]:
    """The files that hold a real coverage floor: a threshold other than zero in active configuration."""
    return [rel for rel, kind in _coverage_thresholds(inventory).items() if kind == _FLOOR]


def _coverage_prose(inventory: Inventory) -> list[str]:
    found: list[str] = []
    for rel in entry_documents(inventory, _DOCS + (README, "CONTRIBUTING.md")):
        text = inventory.read(rel)
        if not text:
            continue
        for line in text.splitlines():
            if _COVERAGE_PROSE_RE.search(line):
                found.append(f"{rel}:{line.strip()[:80]}")
    return sorted(found)


# ===========================================================================
# BASE-04 — coverage floor configured
# ===========================================================================

_CANNOT = "know when coverage drops below an agreed floor"


def check_base04(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    thresholds = _coverage_thresholds(inventory)
    configured = [rel for rel, kind in thresholds.items() if kind == _FLOOR]
    if configured:
        return _outcome(spec, Verdict.PASS, f"coverage threshold configured: {', '.join(configured)}")

    unread = [rel for rel, kind in thresholds.items() if kind == _UNREAD]
    if unread:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"coverage threshold holds no number: {', '.join(unread)}",
            [
                _finding(
                    spec,
                    _CANNOT,
                    "a coverage threshold is configured, but its value holds no number, so the audit cannot "
                    "tell that it is not zero",
                    Verdict.PARTIAL,
                    [Evidence(rel) for rel in unread],
                    "Write each floor as a number in the test runner's configuration: the measured coverage, "
                    "rounded down to a whole percent.",
                )
            ],
        )

    zero = [rel for rel, kind in thresholds.items() if kind == _ZERO]
    if zero:
        return _outcome(
            spec,
            Verdict.FAIL,
            f"coverage threshold set to zero: {', '.join(zero)}",
            [
                _finding(
                    spec,
                    _CANNOT,
                    "every coverage threshold in the test runner's configuration is zero, so no drop in coverage "
                    "fails the gate",
                    Verdict.FAIL,
                    [Evidence(rel) for rel in zero],
                    "Set the floor to the measured coverage, rounded down to a whole percent, so a drop fails "
                    "the gate.",
                )
            ],
        )

    prose = _coverage_prose(inventory)
    if prose:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"coverage threshold stated in prose only: {'; '.join(prose[:4])}",
            [
                _finding(
                    spec,
                    _CANNOT,
                    "a coverage threshold is described in prose but not configured in the test runner",
                    Verdict.PARTIAL,
                    [Evidence(entry.split(":", 1)[0]) for entry in prose[:4]],
                    "Move the threshold into test-runner configuration (`coverage.fail_under`, "
                    "`--cov-fail-under`, `coverageThreshold`, or a vitest/jest `thresholds` block).",
                )
            ],
        )

    if _recognised(inventory, stack):
        return _outcome(
            spec,
            Verdict.FAIL,
            "no coverage threshold configured",
            [
                _finding(
                    spec,
                    _CANNOT,
                    "no coverage threshold is configured in the test runner",
                    Verdict.FAIL,
                    [Evidence("<repository>")],
                    "Configure a coverage floor for the test runner so a drop fails the gate.",
                )
            ],
        )

    return _unknown(
        spec, "no recognised ecosystem or test-runner configuration, so a coverage floor cannot be ruled out"
    )


def reads():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(
                ROOT,
                ".coveragerc",
                ".coveragerc.toml",
                "setup.cfg",
                "tox.ini",
                "pytest.ini",
                "pyproject.toml",
                "package.json",
                "AGENTS.md",
                "CLAUDE.md",
                "README.md",
                "CONTRIBUTING.md",
            ),
            *_at(GLOB, "README*"),
            *_at(
                ANY_DEPTH,
                "vitest.config.*",
                "jest.config.*",
                "vite.config.*",
                "karma.conf.*",
                "package.json",
                "pyproject.toml",
                "setup.py",
                "requirements*.txt",
                "Pipfile",
                "pom.xml",
                "build.gradle",
                "build.gradle.kts",
                "go.mod",
                "Cargo.toml",
                "Gemfile",
                "composer.json",
            ),
        ),
        what=What("phrase"),
        binding="line",
        note=(
            "Config: fail_under = N or --cov-fail-under N in six root files, coverageThreshold or "
            "--cov-fail-under in a package.json at any depth, a threshold key in a runner config at any depth, "
            "a jacocoTestCoverageVerification task with a minimum in a Gradle build at any depth, or a "
            "jacoco-maven-plugin check goal with a <minimum> in a pom.xml at any depth. Comment lines are dropped "
            "first. A threshold passes only when its value holds a number other than zero; only zeros is FAIL, "
            "no number at all is PARTIAL. "
            "Prose (PARTIAL): coverage within 40 characters of threshold, minimum, fail, floor or at least, "
            "or within 20 of a percentage, on one line of the four root documents. With no detected ecosystem, "
            "a project manifest at any depth still makes the check apply."
        ),
    )
