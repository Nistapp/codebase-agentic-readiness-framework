# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`BASE` pack — quality baselines and the no-new-violations ratchet.

Anchor: `docs/framework/phased-approach.md` § Activities ("Establish quality baselines for
existing technical debt", "Enforce a **no new violations** policy") and § Key Deliverables
("Quality baselines | Config files | CI").

Implemented here: `BASE-01` … `BASE-04`.

The pack verifies that a repository has a **quality baseline** it can be measured against, that it
*measures* violations, that it refuses to let the count grow, and that it holds a coverage floor.
The audit never runs the target's tools (that would be Tier C); it reads the committed configuration
and artifacts, and records the method it used.

What each check reads and what makes it `UNKNOWN` rather than `FAIL`:

* **BASE-01** — a committed baseline or suppression artifact (`.eslint-baseline*`,
  `.ruff-baseline*`, `.mypy-baseline*`, `baseline.json`, `coverage-baseline.*`, `.snyk`,
  `.gitleaksignore`, …), or an equivalent mechanism documented in `AGENTS.md`/`CLAUDE.md`. Tooling
  that could *produce* a baseline without one being committed is `PARTIAL`, not `PASS`.
* **BASE-02** — whether a violation **count** is committed. The only count this static scan can
  point at exactly is an explicit numeric budget (`--max-warnings N`, `max-issues`, a
  `violation budget`); a committed baseline artifact or a configured lint/type/security tool is a
  mechanism but not a count, so it is `PARTIAL`. The check **never** returns `FAIL`: the audit
  cannot run the target's tools, so it cannot prove no count exists. The `detail` always states the
  method used.
* **BASE-03** — a committed ratchet: a numeric violation budget, a baseline artifact that a CI
  workflow references (a comparison step), or a comparison step documented in the entry docs.
  A repository that has committed a baseline but does nothing that compares against it is `FAIL` —
  the debt is measured but not guarded. A repository with no measurement surface at all is
  `PARTIAL`: there is nothing yet for a ratchet to compare, so absence is not proof of the policy.
* **BASE-04** — a coverage threshold in test-runner configuration (`coverage.fail_under`,
  `--cov-fail-under`, `coverageThreshold`, vitest/jest `thresholds`), or a JaCoCo floor in a build file: a Gradle
  `jacocoTestCoverageVerification` task with a `minimum`, or a Maven `jacoco-maven-plugin` `check` goal with a
  `<minimum>`. Runner configs, every `package.json` and the Gradle and Maven build files count at any depth, so
  an app's own build counts in a repository with an app per folder. Comment lines are dropped first. Only a
  threshold whose value holds a number other than zero is a floor (`PASS`); a threshold whose every number is zero
  never fails, so it is `FAIL`, and one whose value holds no number (a variable) is `PARTIAL`. A threshold stated
  only in prose is `PARTIAL`. No threshold and no prose, in a recognised repository, is `FAIL`.

No recognised ecosystem and no configuration at all ⇒ every check returns `UNKNOWN`, never `PASS`.

Deliberate limits, recorded rather than hidden. **Artifacts are matched by name, not parsed** — a
`baseline.json` is evidence it exists, not proof it is current or adequate (`baseline-adequacy` is
on the unattested list). **A baseline does not count for BASE-02**, which asks specifically for a
number the audit can see without running a tool. The audit never executes a formatter, linter or
scanner; every verdict above is derived from committed text.

The ``AuditResult.regressions()`` ratchet this pack reports on lives in ``audit/evaluate.py``; it
compares stable finding ids (`check id + path`) against a previously emitted JSON report.
"""

from __future__ import annotations

from audit.rules.spec import CheckSpec
import re
from audit.evaluate import CheckOutcome
from audit.findings import Evidence, Finding, Verdict, statement
from audit.rules.checks._common import resolve_verbs
from audit.scan import Inventory
from audit.rules.payloads import Payload
from audit.findings import Severity
from audit.rules.spec import declare
from audit.rules.checks._common import README, entry_documents
from audit.stack import CI_PROVIDERS
import json

# --- shared helpers ---

#: Baseline / suppression artifacts, matched by name at any depth. A `*baseline*` name is treated as
#: a baseline wherever it sits; this is a documented name set, not a content assertion.
_BASELINE_GLOBS: tuple[str, ...] = (
    ".eslint-baseline*",
    ".ruff-baseline*",
    ".mypy-baseline*",
    "baseline.json",
    "*baseline*.json",
    "*baseline*.xml",
    "coverage-baseline.*",
    "*.baseline",
    ".secrets.baseline",
    ".snyk",
    ".gitleaksignore",
)

#: Entry documents whose contents can satisfy the "documented equivalent mechanism" clause.
_DOCS: tuple[str, ...] = ("AGENTS.md", "CLAUDE.md")

#: Files whose mere presence implies a violation-counting tool is configured.
_COUNTING_CONFIG_GLOBS: tuple[str, ...] = (
    ".eslintrc*",
    "eslint.config.*",
    "biome.json",
    "biome.jsonc",
    ".ruff.toml",
    "ruff.toml",
    ".flake8",
    "pylintrc",
    ".pylintrc",
    "mypy.ini",
    ".mypy.ini",
    ".golangci.yml",
    ".golangci.yaml",
    "clippy.toml",
    ".gitleaks.toml",
    ".snyk",
    "sonar-project.properties",
    ".semgrep.yml",
    ".semgrep.yaml",
)
_PYPROJECT_TOOL_RE = re.compile(r"(?m)^\[tool\.(?:ruff|mypy|pylint|bandit|pyright)\b")
_SETUP_CFG_TOOL_RE = re.compile(r"(?m)^\[(?:mypy|flake8|pylint|isort|bandit)\b")

#: An explicit numeric violation budget — the only count a static scan can point at exactly.
_BUDGET_RE = re.compile(
    r"--max-warnings(?:=|\s+)\d+"
    r"|\bmax[-_]?(?:warnings|issues|problems)\b\s*[:=]?\s*\d+"
    r"|\bviolation[-_]?budget\b\s*[:=]?\s*\d+"
)

#: Runner manifests read for a numeric budget in addition to the counting configs.
_RUNNER_MANIFESTS: tuple[str, ...] = (
    "package.json",
    "pyproject.toml",
    "Makefile",
    "Taskfile.yml",
    "Taskfile.yaml",
)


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


def _finding(spec, cannot: str, because: str, verdict: Verdict, evidence: list[Evidence], remediation: str) -> Finding:
    return Finding(
        check=spec.id,
        severity=spec.severity,
        phase=spec.phase,
        verdict=verdict,
        statement=statement(cannot, because),
        evidence=evidence,
        remediation=remediation,
    )


# ---------------------------------------------------------------------------
# readers
# ---------------------------------------------------------------------------


def _baseline_artifacts(inventory: Inventory) -> list[str]:
    found: set[str] = set()
    for pattern in _BASELINE_GLOBS:
        found.update(inventory.match(pattern))
    return sorted(found)


def _text_matches(inventory: Inventory, rel: str, pattern: re.Pattern[str]) -> bool:
    text = inventory.read(rel)
    return bool(text and pattern.search(text))


def _counting_tools(inventory: Inventory, stack) -> list[str]:
    """Configured lint / type-check / security tooling that could count violations."""
    found: set[str] = set()
    for pattern in _COUNTING_CONFIG_GLOBS:
        found.update(inventory.match(pattern))
    if _text_matches(inventory, "pyproject.toml", _PYPROJECT_TOOL_RE):
        found.add("pyproject.toml")
    for rel in ("setup.cfg", "tox.ini"):
        if _text_matches(inventory, rel, _SETUP_CFG_TOOL_RE):
            found.add(rel)
    verbs = resolve_verbs(inventory, stack)
    for verb in ("lint", "typecheck", "security"):
        binding = verbs.get(verb)
        if binding is not None:
            found.add(f"{binding.runner}:{binding.verb}")
    return sorted(found)


def _budget_evidence(inventory: Inventory, stack) -> list[str]:
    found: set[str] = set()
    for rel in _RUNNER_MANIFESTS:
        text = inventory.read(rel)
        if text and _BUDGET_RE.search(text):
            found.add(rel)
    for pattern in _COUNTING_CONFIG_GLOBS:
        for rel in inventory.match(pattern):
            text = inventory.read(rel)
            if text and _BUDGET_RE.search(text):
                found.add(rel)
    for binding in resolve_verbs(inventory, stack).values():
        if _BUDGET_RE.search(binding.command):
            found.add(f"{binding.runner}:{binding.verb}")
    return sorted(found)


def _recognised(inventory: Inventory, stack) -> bool:
    """Whether a recognised ecosystem or a project configuration exists at all."""
    if stack.ecosystems:
        return True
    for pattern in (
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
    ):
        if inventory.match(pattern):
            return True
    return False


# --- base_01 ---

_SPEC_BASE_01 = declare("BASE-01", "Baseline artifact exists", "A", Severity.DEGRADER)


#: A documented baseline/suppression *mechanism* (BASE-01), distinct from a comparison step (BASE-03).
_DOC_BASELINE_RE = re.compile(
    r"(?i)(?:quality\s+baseline|baseline\s+(?:file|report|artifact|artefact|count|json)"
    r"|no[- ]new[- ]violations?|violation\s+budget"
    r"|suppress(?:ion|ed)?\s+(?:file|list|count))"
)


def _documented_baseline(inventory: Inventory) -> str | None:
    for rel in _DOCS:
        text = inventory.read(rel)
        if text and _DOC_BASELINE_RE.search(text):
            return rel
    return None


# ===========================================================================
# BASE-01 — baseline artifact exists
# ===========================================================================


def check_base01(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    artifacts = _baseline_artifacts(inventory)
    documented = _documented_baseline(inventory)
    if artifacts or documented:
        evidence = artifacts or [documented or "<repository>"]
        return _outcome(
            spec,
            Verdict.PASS,
            f"baseline/suppression mechanism present: "
            f"{', '.join(evidence)}" + ("" if artifacts else f" (documented in {documented})"),
        )

    tools = _counting_tools(inventory, stack)
    if tools:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"quality tooling is configured but no baseline artifact is committed: {', '.join(tools[:6])}",
            [
                _finding(
                    spec,
                    "diff today's findings against an accepted baseline",
                    "quality tooling is configured but no baseline or suppression artifact is committed",
                    Verdict.PARTIAL,
                    [Evidence(rel) for rel in tools[:6]],
                    "Commit a baseline or suppression artifact (for example `baseline.json`, an "
                    "eslint/ruff baseline, or `.gitleaksignore`), or document the equivalent mechanism in "
                    "`AGENTS.md`.",
                )
            ],
        )

    if _recognised(inventory, stack):
        return _outcome(
            spec,
            Verdict.FAIL,
            "no baseline or suppression artifact",
            [
                _finding(
                    spec,
                    "distinguish pre-existing debt from new debt",
                    "no baseline or suppression artifact is committed",
                    Verdict.FAIL,
                    [Evidence("<repository>")],
                    "Commit a baseline/suppression artifact, or document the equivalent mechanism in `AGENTS.md`.",
                )
            ],
        )

    return _unknown(spec, "no recognised ecosystem or configuration, so a baseline cannot be ruled out")


def _reads_base_01():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, ROOT, Reads, What, _at, _runners

    return Reads(
        where=(
            *_at(
                ANY_DEPTH,
                ".eslint-baseline*",
                ".ruff-baseline*",
                ".mypy-baseline*",
                "baseline.json",
                "*baseline*.json",
                "*baseline*.xml",
                "coverage-baseline.*",
                "*.baseline",
                ".secrets.baseline",
                ".snyk",
                ".gitleaksignore",
            ),
            *_at(ROOT, "AGENTS.md", "CLAUDE.md", "setup.cfg", "tox.ini"),
            *_at(
                ANY_DEPTH,
                ".eslintrc*",
                "eslint.config.*",
                "biome.json",
                "biome.jsonc",
                ".ruff.toml",
                "ruff.toml",
                ".flake8",
                "pylintrc",
                ".pylintrc",
                "mypy.ini",
                ".mypy.ini",
                ".golangci.yml",
                ".golangci.yaml",
                "clippy.toml",
                ".gitleaks.toml",
                "sonar-project.properties",
                ".semgrep.yml",
                ".semgrep.yaml",
            ),
            *_runners(),
            *_at(
                ANY_DEPTH,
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
        what=What(
            "phrase",
            (
                "quality baseline",
                "baseline file",
                "baseline report",
                "baseline artifact",
                "baseline count",
                "baseline json",
                "no new violations",
                "violation budget",
                "suppression file",
                "suppression list",
                "suppression count",
            ),
        ),
        binding="file",
        note=(
            "A baseline name at any depth, or a mechanism phrase in the root AGENTS.md or CLAUDE.md, passes; "
            "the phrase words are joined by \\s+ so they may span lines. The counting-tool configs, root "
            "pyproject.toml, setup.cfg and tox.ini and the lint, typecheck and security verbs only give "
            "PARTIAL. With no detected ecosystem, a project manifest at any depth still makes the check apply."
        ),
    )


# --- base_02 ---

_SPEC_BASE_02 = declare("BASE-02", "Current violation counts measured", "B", Severity.DEGRADER)


# ===========================================================================
# BASE-02 — current violation counts measured
# ===========================================================================

_METHOD = "static configuration scan; the target's own tools are never run"


def check_base02(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    budgets = _budget_evidence(inventory, stack)
    if budgets:
        return _outcome(spec, Verdict.PASS, f"violation count configured: {', '.join(budgets)}; method: {_METHOD}")

    surface = sorted(set(_counting_tools(inventory, stack)) | set(_baseline_artifacts(inventory)))
    if surface:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"counting surface present but no committed count/budget: {', '.join(surface[:6])}; method: {_METHOD}",
            [
                _finding(
                    spec,
                    "state how many violations exist today",
                    "a counting surface exists but no numeric violation budget or count is committed",
                    Verdict.PARTIAL,
                    [Evidence(rel) for rel in surface[:6]],
                    "Commit the count or configure a budget (`--max-warnings N`, `max-issues`, or a "
                    "`violation budget`) so a regression has a baseline number to compare against.",
                )
            ],
        )

    if _recognised(inventory, stack):
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"no violation-count mechanism found; method: {_METHOD}",
            [
                _finding(
                    spec,
                    "state how many violations exist today",
                    "no violation-counting tooling, budget or artifact is configured",
                    Verdict.PARTIAL,
                    [Evidence("<repository>")],
                    "Add linters/type-checkers/security scanners and commit the count they produce, so "
                    "debt is measured rather than guessed.",
                )
            ],
        )

    return _unknown(spec, "no recognised ecosystem or counting configuration, so a count cannot be ruled out")


def _reads_base_02():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, ROOT, Reads, What, _at, _runners

    return Reads(
        where=(
            *_at(
                ROOT,
                "setup.cfg",
                "tox.ini",
            ),
            *_at(
                ANY_DEPTH,
                ".eslintrc*",
                "eslint.config.*",
                "biome.json",
                "biome.jsonc",
                ".ruff.toml",
                "ruff.toml",
                ".flake8",
                "pylintrc",
                ".pylintrc",
                "mypy.ini",
                ".mypy.ini",
                ".golangci.yml",
                ".golangci.yaml",
                "clippy.toml",
                ".gitleaks.toml",
                ".snyk",
                "sonar-project.properties",
                ".semgrep.yml",
                ".semgrep.yaml",
                ".eslint-baseline*",
                ".ruff-baseline*",
                ".mypy-baseline*",
                "baseline.json",
                "*baseline*.json",
                "*baseline*.xml",
                "coverage-baseline.*",
                "*.baseline",
                ".secrets.baseline",
                ".gitleaksignore",
            ),
            *_runners(),
            *_at(
                ANY_DEPTH,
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
            "A numeric budget (--max-warnings N, max-warnings|max-issues|max-problems N, violation-budget N) "
            "on one line of the five root runner manifests, a counting config at any depth, or a resolved "
            "verb command. Counting tools or baseline artifacts only give PARTIAL; the check never fails. With "
            "no detected ecosystem, a project manifest at any depth still makes the check apply."
        ),
    )


# --- base_03 ---

_SPEC_BASE_03 = declare("BASE-03", "No-new-violations mechanism", "B", Severity.DEGRADER)


#: A documented *comparison step* (BASE-03): the repo compares a scan against a baseline.
_DOC_RATCHET_RE = re.compile(
    r"(?i)(?:ratchet|no[- ]new[- ]violations?|violation\s+budget"
    r"|(?:compare|comparison|regression)[^\n]{0,48}baseline"
    r"|baseline[^\n]{0,48}(?:compare|comparison|regression))"
)


def _ci_references_baseline(inventory: Inventory, names: set[str]) -> list[str]:
    found: set[str] = set()
    for _provider, globs in CI_PROVIDERS.items():
        for rel in inventory.match(*globs):
            text = inventory.read(rel)
            if text and any(name in text for name in names):
                found.add(rel)
    return sorted(found)


def _ratchet(inventory: Inventory, stack, budgets: list[str]) -> list[str]:
    """Every committed no-new-violations mechanism found, in a deterministic order."""
    if budgets:
        return [f"violation budget ({source})" for source in budgets]

    artifacts = _baseline_artifacts(inventory)
    if artifacts:
        names = {rel.rsplit("/", 1)[-1] for rel in artifacts}
        referenced = _ci_references_baseline(inventory, names)
        if referenced:
            return [f"baseline compared in CI ({rel})" for rel in referenced]

    documented = []
    for rel in entry_documents(inventory, _DOCS + (README, "CONTRIBUTING.md")):
        text = inventory.read(rel)
        if text and _DOC_RATCHET_RE.search(text):
            documented.append(rel)
    return [f"comparison step documented in {rel}" for rel in sorted(set(documented))]


# ===========================================================================
# BASE-03 — no-new-violations mechanism
# ===========================================================================


def check_base03(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    ratchet = _ratchet(inventory, stack, _budget_evidence(inventory, stack))
    if ratchet:
        return _outcome(spec, Verdict.PASS, f"ratchet present: {', '.join(ratchet)}")

    artifacts = _baseline_artifacts(inventory)
    if artifacts:
        return _outcome(
            spec,
            Verdict.FAIL,
            f"baseline present but never compared against: {', '.join(artifacts)}",
            [
                _finding(
                    spec,
                    "stop the violation count from growing",
                    f"a baseline is committed ({', '.join(artifacts)}) but nothing compares against it",
                    Verdict.FAIL,
                    [Evidence(rel) for rel in artifacts],
                    "Add a comparison step — a CI job that runs `--baseline <report>`, a violation budget "
                    "in config, or a documented no-new-violations procedure — so the baseline is enforced.",
                )
            ],
        )

    if _recognised(inventory, stack):
        return _outcome(
            spec,
            Verdict.PARTIAL,
            "no ratchet and no baseline yet, so there is nothing to compare against",
            [
                _finding(
                    spec,
                    "stop the violation count from growing",
                    "no baseline, budget or comparison step exists, so the count is not guarded",
                    Verdict.PARTIAL,
                    [Evidence("<repository>")],
                    "Once a baseline exists, wire a comparison step (the audit's own `--baseline REPORT.JSON` "
                    "is the reference pattern) so new findings fail the build.",
                )
            ],
        )

    return _unknown(spec, "no recognised ecosystem or configuration, so a ratchet cannot be ruled out")


def _reads_base_03():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, ROOT, Reads, What, _at, _runners

    return Reads(
        where=(
            *_at(
                ROOT,
                "AGENTS.md",
                "CLAUDE.md",
                "README.md",
                "CONTRIBUTING.md",
            ),
            *_at(GLOB, "README*"),
            *_at(
                ANY_DEPTH,
                ".eslintrc*",
                "eslint.config.*",
                "biome.json",
                "biome.jsonc",
                ".ruff.toml",
                "ruff.toml",
                ".flake8",
                "pylintrc",
                ".pylintrc",
                "mypy.ini",
                ".mypy.ini",
                ".golangci.yml",
                ".golangci.yaml",
                "clippy.toml",
                ".gitleaks.toml",
                ".snyk",
                "sonar-project.properties",
                ".semgrep.yml",
                ".semgrep.yaml",
                ".eslint-baseline*",
                ".ruff-baseline*",
                ".mypy-baseline*",
                "baseline.json",
                "*baseline*.json",
                "*baseline*.xml",
                "coverage-baseline.*",
                "*.baseline",
                ".secrets.baseline",
                ".gitleaksignore",
            ),
            *_at(GLOB, ".github/workflows/*.yml", ".github/workflows/*.yaml"),
            *_at(ANY_DEPTH, ".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml"),
            *_at(ROOT, ".circleci/config.yml"),
            *_at(GLOB, ".buildkite/**/*.yml"),
            *_runners(),
            *_at(
                ANY_DEPTH,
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
        what=What(
            "phrase",
            (
                "ratchet",
                "no new violations",
                "violation budget",
                "compare",
                "comparison",
                "regression",
                "baseline",
            ),
        ),
        binding="line",
        note=(
            "First a BASE-02 budget, then a baseline artifact whose base name appears in any CI file, then a "
            "ratchet phrase in the four root documents; compare, comparison or regression must be within 48 "
            "characters of baseline on one line. With no detected ecosystem, a project manifest at any depth "
            "still makes the check apply."
        ),
    )


# --- base_04 ---

_SPEC_BASE_04 = declare("BASE-04", "Coverage floor configured", "A", Severity.DEGRADER)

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


def _reads_base_04():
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


#: Pack checks, in catalogue order. The registry assembles every family's SPECS into the catalogue.
SPECS: tuple[CheckSpec, ...] = (
    _SPEC_BASE_01,
    _SPEC_BASE_02,
    _SPEC_BASE_03,
    _SPEC_BASE_04,
)

IMPLEMENTATIONS = {
    "BASE-01": check_base01,
    "BASE-02": check_base02,
    "BASE-03": check_base03,
    "BASE-04": check_base04,
}

READS = {
    "BASE-01": _reads_base_01,
    "BASE-02": _reads_base_02,
    "BASE-03": _reads_base_03,
    "BASE-04": _reads_base_04,
}
