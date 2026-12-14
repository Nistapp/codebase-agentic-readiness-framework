# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`CMD` pack — command surface.

Anchor: `docs/framework/phased-approach.md` § Activities.

Implemented here: `CMD-01` … `CMD-04`.

The framework's standardized command surface is seven verbs on one runner. Each check reads the
runner manifests once through `audit.rules.checks._common`; this pack never reparses a manifest.

What each check reads and what makes it `UNKNOWN` rather than `FAIL`:

* **CMD-01** — every framework verb (`audit.stack.VERBS`) resolves, and resolves on **one** runner.
  `_common.resolve_all_verbs` is read in full, so a verb declared on two runners is visible as a
  stray second definition. Missing verbs ⇒ `FAIL`; verbs split across (or duplicated on) more than
  one runner ⇒ `PARTIAL` — the stray definition is `CMD-03`'s territory. With **no runner manifest
  at all** the verdict is `UNKNOWN`: an unrecognised ecosystem is not proof of absence. A verb is
  read under the spelling its runner accepts (`audit.stack.FORMAT_CHECK_ALIASES`; the spec's table).
  A `package.json`, a `Makefile`, a Taskfile, a `pyproject.toml`, a Gradle or a Maven build is a runner only at
  the root, where its runner reads it; a nested one is neither read nor cited.
  A `Makefile` that GNU Make refuses to parse is not a runner and is a finding of its own,
  `CMD-01:Makefile`: `FAIL` when no other runner is left, otherwise at least `PARTIAL`.
* **CMD-02** — the `check` verb's body invokes a format-check, a typecheck and a test command.
  Indirection through another verb (`npm run format:check`) and documented tool equivalents
  (``prettier --check``, ``tsc --noEmit``, ``pytest``, …) both count. In a `Makefile` the prerequisites
  of `check` are its body, and a prerequisite that is not a verb is followed into its own recipe, once. In a
  `package.json` a script that is not a verb is followed into its command the same way, so
  `npm run test:coverage` composes the test concern through `jest --coverage`.
  A Gradle `check` is read from the build file: a JVM plugin wires the compile (the typecheck) and
  `test`, Spotless or ktlint wires the format check, and `check.dependsOn` or a `check { dependsOn ... }`
  block adds the verbs and known tasks it names. A plugin, script, subproject or task the engine does not
  know may add more, so with one of those present a check that is still missing a concern is `UNKNOWN`.
  Some concerns present ⇒ `PARTIAL`; none ⇒ `FAIL`; no runner ⇒ `UNKNOWN` (so is a `Makefile` that
  does not parse, which `CMD-01` already reported, and so is a `check` that is a Maven lifecycle phase,
  whose plugin bindings are set by the build and not read here).
* **CMD-03** — a second runner may define `check` only as a delegation to the first; a second runner
  that composes the gate itself is a finding. Detection is textual and deterministic: a delegating
  `check` invokes ``check`` through another runner. No runner ⇒ `UNKNOWN`.
* **CMD-04** — no read-only verb (`VERBS` minus `audit.probes.MUTATING_VERBS`) invokes a write verb.
  Both runner indirection (``npm run format``) and direct writer invocations (``prettier --write``,
  ``tsc`` without ``--noEmit``, ``rm -rf``) are detected, so a formatter's explicit-run write form is
  caught while its check form (``format:check``) is not. No runner ⇒ `UNKNOWN`.

Two deliberate limits, recorded rather than hidden. **Command parsing is textual**: shell operators
are split on, not interpreted, so a verb hidden inside a quoted string is not seen. **Runner
resolution is v1's**: only the manifests `_common` understands can contribute verbs, so an ecosystem
outside that set reports `UNKNOWN`, never a false `PASS`.
"""

from __future__ import annotations

from audit.rules.spec import CheckSpec
import re
from audit.evaluate import CheckOutcome
from audit.findings import Finding, Verdict
from audit.rules.checks._common import makefile_errors, runner_rank
from audit.rules.payloads import Payload
from audit.findings import Evidence, Severity, statement
from audit.rules.spec import declare
from audit.rules.checks._common import resolve_all_verbs, runner_commands
from audit.stack import VERBS
from audit.rules.payloads import VerbEntry, VerbSurface
from audit.rules.checks._common import (
    GRADLE_LIFECYCLE_PLUGINS,
    VerbBinding,
    gradle_plugins,
    resolve_verbs,
    runner_kind,
)
from audit.stack import canonical_verb
from audit.probes import MUTATING_VERBS

# --- shared helpers ---

_SEGMENT_SPLIT = re.compile(r"\s*(?:&&|\|\||;|\|)\s*")

_NPM_RE = re.compile(r"\b(?:npm|pnpm|bun)\s+(?:run\s+)?([A-Za-z0-9:_-]+)")
_YARN_RE = re.compile(r"\byarn\s+(?:run\s+)?([A-Za-z0-9:_-]+)")
# A shell passes `format\:check` and `'format:check'` to make as `format:check`, so both name that target.
_TASK_RE = re.compile(r"\b(?:make|task|just|mise)\s+(?:-\S+\s+)*['\"]?([A-Za-z0-9:_\\-]+)")
_RUNNER_INVOCATIONS = (_NPM_RE, _YARN_RE, _TASK_RE)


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


def _no_runner(spec, inventory, cannot: str) -> CheckOutcome:
    """``UNKNOWN`` for a repository with no runner to read. A Makefile that does not parse is no runner, and
    ``CMD-01`` owns that defect, so it is named here and not reported again."""
    if makefile_errors(inventory):
        return _unknown(spec, f"the Makefile does not parse (see CMD-01), so {cannot}")
    return _unknown(spec, f"no recognised verb runner, so {cannot}")


def _segments(command: str) -> list[str]:
    return [s for s in _SEGMENT_SPLIT.split(command) if s.strip()]


def _runner_target(segment: str) -> str | None:
    """The verb/script a segment invokes through a package manager, Make, or a task runner."""
    for pattern in _RUNNER_INVOCATIONS:
        match = pattern.search(segment)
        if match:
            return match.group(1).replace("\\:", ":")
    return None


def _ordered_runners(runners: set[str]) -> list[str]:
    return sorted(runners, key=runner_rank)


# --- cmd_01 ---

_SPEC_CMD_01 = declare("CMD-01", "Seven verbs resolvable on one runner", "B", Severity.BLOCKER)


# ===========================================================================
# CMD-01 — seven verbs resolvable on one runner
# ===========================================================================


def _makefile_parse_finding(spec, errors, severity: Severity) -> Finding:
    first = errors[0]
    return Finding(
        check=spec.id,
        severity=severity,
        phase=spec.phase,
        verdict=Verdict.FAIL,
        statement=statement(
            "run any verb through make",
            f"GNU Make refuses the Makefile at line {first.line} ({first.message}), so no target in it can run",
        ),
        evidence=[Evidence("Makefile", line=error.line, note=error.text) for error in errors],
        remediation="Escape the colon of a verb's name, `format\\:check:`, and define `format-check` as the alias, "
        "so that `make format:check` and `make format-check` both run. An unescaped `format:check:` is a "
        "static pattern rule, which needs a `%`.",
        path="Makefile",
    )


def check_cmd01(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    declared = runner_commands(inventory)
    parse_errors = makefile_errors(inventory)
    if not declared and not parse_errors:
        return _unknown(
            spec,
            "no recognised verb runner (package.json, Makefile, Taskfile, "
            "pyproject, gradle, maven), so no verb can be resolved",
        )
    if not declared:
        first = parse_errors[0]
        return _outcome(
            spec,
            Verdict.FAIL,
            f"the Makefile does not parse (line {first.line}: {first.message}), so no verb on it can run",
            [_makefile_parse_finding(spec, parse_errors, spec.severity)],
            data=VerbSurface(
                verbs=tuple(VerbEntry(verb=verb, resolved=False, runner=None, command=None) for verb in VERBS),
                resolved_count=0,
                missing=tuple(VERBS),
            ),
        )

    bindings = resolve_all_verbs(inventory, stack)
    resolved = {verb: entries[0] for verb, entries in bindings.items()}
    missing = [verb for verb in VERBS if verb not in resolved]
    runners_used = _ordered_runners({binding.runner for entries in bindings.values() for binding in entries})

    detail = "; ".join(
        f"{verb} -> {resolved[verb].runner}" if verb in resolved else f"{verb} -> missing" for verb in VERBS
    )

    surface = VerbSurface(
        verbs=tuple(
            VerbEntry(
                verb=verb,
                resolved=verb in resolved,
                runner=resolved[verb].runner if verb in resolved else None,
                command=resolved[verb].command if verb in resolved else None,
            )
            for verb in VERBS
        ),
        resolved_count=len(resolved),
        missing=tuple(missing),
    )

    verdict = Verdict.PASS
    findings: list[Finding] = []
    if missing:
        verdict = Verdict.FAIL
        findings.append(
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.FAIL,
                statement=statement(
                    "run the standardized command surface literally",
                    f"{len(missing)} of {len(VERBS)} framework verbs are not defined on any runner "
                    f"({', '.join(missing)})",
                ),
                evidence=[Evidence(runner) for runner, _cmds in declared],
                remediation="Define every verb (format, format:check, lint, typecheck, test, check, "
                "security) as a script/target so an agent never has to invent a command.",
            )
        )
    elif len(runners_used) > 1:
        verdict = Verdict.PARTIAL
        findings.append(
            Finding(
                check=spec.id,
                severity=Severity.DEGRADER,
                phase=spec.phase,
                verdict=Verdict.PARTIAL,
                statement=statement(
                    "find every verb on one runner",
                    f"verbs resolve across {len(runners_used)} runners "
                    f"({', '.join(runners_used)}), so no single runner is the contract",
                ),
                evidence=[Evidence(resolved[verb].runner, note=verb) for verb in VERBS],
                remediation="Keep one runner as the authority for all verbs; reduce any second runner "
                "to a delegation (see CMD-03).",
            )
        )
    if parse_errors:
        # Another runner carries the verbs, but a Makefile that cannot run is still a defect, so the
        # check is never a PASS beside one.
        verdict = Verdict.PARTIAL if verdict is Verdict.PASS else verdict
        findings.append(_makefile_parse_finding(spec, parse_errors, Severity.DEGRADER))
    return _outcome(spec, verdict, detail, findings, data=surface)


def _reads_cmd_01():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import Reads, What, _runners

    return Reads(
        where=(*_runners(),),
        what=What(
            "key",
            (
                "format",
                "format:check",
                "lint",
                "typecheck",
                "test",
                "check",
                "security",
            ),
        ),
        binding="file",
        threshold="all seven verbs on one runner",
        note=(
            "Every runner (package.json, the Makefile, the Taskfile, pyproject.toml, the Gradle and the Maven "
            "build) counts only at the root, where it is read. A root gradlew or mvnw only chooses the launcher. "
            "format:check is also read under the spelling its runner accepts."
        ),
    )


# --- cmd_02 ---

_SPEC_CMD_02 = declare("CMD-02", "check composes the read-only verbs", "B", Severity.BLOCKER)


#: The three read-only concerns a `check` gate must compose, in catalogue order.
CONCERNS = ("format-check", "typecheck", "test")

#: Which resolved verb satisfies which concern. `lint` composes into `format:check` in the framework's
#: reference surface, so it is not a concern of its own here.
_CONCERN_OF_VERB = {"format:check": "format-check", "typecheck": "typecheck", "test": "test"}

#: Runners whose `check` is a lifecycle task: what it runs is set by the build's task graph, not by a command.
_LIFECYCLE_RUNNERS = ("build.gradle", "build.gradle.kts", "pom.xml")

#: Runners whose `check` is followed into the runner's own targets, and how a segment calls that runner. In a
#: `Makefile` a prerequisite is a target too, so every invocation form counts there.
_FOLLOWED_RUNNERS: dict[str, tuple[re.Pattern, ...]] = {
    "Makefile": _RUNNER_INVOCATIONS,
    "package.json": (_NPM_RE, _YARN_RE),
}

#: Documented tool equivalents, used only when `check` calls a tool directly rather than a verb.
_DIRECT_CONCERN_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "format-check",
        (
            r"\bbiome\s+(?:ci|check)\b",
            r"\bprettier\b[^&|;]*--check\b",
            r"\bruff\s+format\b[^&|;]*--(?:check|diff)\b",
            r"\bruff\s+check\b",
            r"\bblack\b[^&|;]*--check\b",
            r"\bdprint\s+check\b",
            r"\bcargo\s+fmt\b[^&|;]*--check\b",
            r"\bgofmt\b[^&|;]*\s-l\b",
            r"\bdotnet\s+format\b[^&|;]*--verify-no-changes\b",
        ),
    ),
    (
        "typecheck",
        (
            r"\btsc\b",
            r"\bmypy\b",
            r"\bpyright\b",
            r"\bbasedpyright\b",
            r"\bcargo\s+check\b",
            r"\bgo\s+vet\b",
        ),
    ),
    (
        "test",
        (
            r"\bvitest\b",
            r"\bjest\b",
            r"\bmocha\b",
            r"\bpytest\b",
            r"python3?\s+-m\s+(?:unittest|pytest)",
            r"\bgo\s+test\b",
            r"\bcargo\s+test\b",
            r"\bdotnet\s+test\b",
            r"\brspec\b",
            r"\bphpunit\b",
            r"\btox\b",
        ),
    ),
)


# ===========================================================================
# CMD-02 — check composes the read-only verbs
# ===========================================================================


def _composition_concerns(
    command: str,
    resolved: dict[str, VerbBinding],
    targets: dict[str, str] | None = None,
    followed: frozenset[str] = frozenset(),
    invocations: tuple[re.Pattern, ...] = (),
) -> set[str]:
    """The concerns ``command`` covers: a verb it invokes by name, or a documented tool.

    ``targets`` is the runner's own ``{name: command}`` map (:data:`_FOLLOWED_RUNNERS`). An invoked name that
    is not a concern of its own is followed into its command, once, so ``check: lint types test`` is read
    through ``types`` and ``npm run test:coverage`` through ``jest --coverage``. Only a segment that calls the
    runner itself (``invocations``) is followed, so ``make x`` in a package script is not read as script ``x``.
    The alias of a verb names that verb: ``format-check`` is ``format:check``.
    """
    concerns: set[str] = set()
    for segment in _segments(command):
        target = _runner_target(segment)
        verb = canonical_verb(target) if target else None
        concern = _CONCERN_OF_VERB.get(verb) if verb in resolved else None
        if concern:
            concerns.add(concern)
        elif (
            targets
            and target in targets
            and target not in followed
            and any(pattern.search(segment) for pattern in invocations)
        ):
            concerns |= _composition_concerns(targets[target], resolved, targets, followed | {target}, invocations)
        for concern, patterns in _DIRECT_CONCERN_PATTERNS:
            if concern not in concerns and any(re.search(p, segment) for p in patterns):
                concerns.add(concern)
    return concerns


#: What a plugin wires into Gradle's `check`, by concern. A JVM plugin's `check` runs `test`, which compiles the main
#: and test sources first; that compile is the typecheck, as Maven's `typecheck` verb is `compile test-compile`.
_GRADLE_PLUGIN_CONCERNS: dict[str, frozenset[str]] = {
    **{plugin: frozenset({"typecheck", "test"}) for plugin in GRADLE_LIFECYCLE_PLUGINS},
    "com.diffplug.spotless": frozenset({"format-check"}),
    "org.jlleitschuh.gradle.ktlint": frozenset({"format-check"}),
}

#: Plugins known to wire no format-check, typecheck or test into `check`. A linter's own task (Checkstyle, PMD,
#: SpotBugs) is not one of the three concerns. Any other plugin may wire one, so the engine does not guess.
_GRADLE_INERT_PLUGINS = frozenset(
    {
        "base",
        "checkstyle",
        "codenarc",
        "com.github.ben-manes.versions",
        "com.github.johnrengelman.shadow",
        "com.github.spotbugs",
        "com.google.cloud.tools.jib",
        "com.gradleup.shadow",
        "distribution",
        "eclipse",
        "idea",
        "io.freefair.lombok",
        "io.spring.dependency-management",
        "jacoco",
        "java-platform",
        "java-test-fixtures",
        "maven-publish",
        "org.cyclonedx.bom",
        "org.graalvm.buildtools.native",
        "org.owasp.dependencycheck",
        "org.sonarqube",
        "org.springframework.boot",
        "pmd",
        "signing",
        "version-catalog",
    }
)

#: Tasks a known plugin registers, by the concern they cover, for a `dependsOn` that names one.
_GRADLE_TASK_CONCERNS = {
    "spotlessCheck": "format-check",
    "ktlintCheck": "format-check",
    "compileJava": "typecheck",
    "compileTestJava": "typecheck",
    "compileKotlin": "typecheck",
    "compileTestKotlin": "typecheck",
}

_GRADLE_COMMENT_RE = re.compile(r"/\*.*?\*/|//[^\n]*", re.DOTALL)
_GRADLE_CHECK_DEPENDS_RE = re.compile(r"(?<![\w.])(?:tasks\s*\.\s*)?check\s*\.\s*dependsOn\b([^\n]*)")
_GRADLE_CHECK_BLOCK_RE = re.compile(
    r"""(?:\btasks\s*\.\s*(?:named|getByName)\s*(?:<[^>\n]*>)?\s*\(\s*['"]check['"]\s*\)"""
    r"""|(?<![\w.])(?:tasks\s*\.\s*)?check)\s*\{"""
)
_GRADLE_DEPENDS_RE = re.compile(r"\bdependsOn\b([^\n]*)")
_GRADLE_OPAQUE_RE = re.compile(r"\bsetDependsOn\b|\benabled\b|\bonlyIf\b|\.clear\s*\(")
_GRADLE_CHECK_MENTION_RE = re.compile(r"""(?<![\w.:-])check(?![\w-])|['"]check['"]""")
_GRADLE_QUOTED_RE = re.compile(r"""['"]([^'"\n]*)['"]""")
_GRADLE_IDENT_RE = re.compile(r"[A-Za-z_]\w*")
_GRADLE_ACCESSORS = frozenset({"tasks", "named", "getByName", "project", "provider", "map", "get", "dependsOn"})
_GRADLE_SPOTLESS_OFF_RE = re.compile(r"\b(?:is)?[eE]nforceCheck\s*(?:=\s*)?false\b")
_GRADLE_ALIAS_RE = re.compile(r"\balias\s*\(")
_GRADLE_APPLY_FROM_RE = re.compile(r"\bapply\s*\(?\s*from\b")
_GRADLE_INCLUDE_RE = re.compile(r"^\s*include(?:Build)?\b", re.MULTILINE)

#: The settings files that make a Gradle build multi-project, read at the root.
_GRADLE_SETTINGS = ("settings.gradle", "settings.gradle.kts")


def _block_at(text: str, open_brace: int) -> str:
    """The text inside the brace block that opens at ``open_brace``, up to its matching close or the end."""
    depth = 0
    for index in range(open_brace, len(text)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace + 1 : index]
    return text[open_brace + 1 :]


def _depends_names(argument: str) -> list[str]:
    """The task names a ``dependsOn`` argument gives: quoted names, then bare task references."""
    names = [name for name in _GRADLE_QUOTED_RE.findall(argument)]
    bare = _GRADLE_QUOTED_RE.sub(" ", argument)
    names += [name for name in _GRADLE_IDENT_RE.findall(bare) if name not in _GRADLE_ACCESSORS]
    return names


def _gradle_check(text: str, settings: str, resolved: dict[str, VerbBinding]) -> tuple[set[str], list[str]]:
    """The concerns a Gradle build's `check` runs, and what else may add to it that the engine does not read.

    The concerns come from the plugins the build applies and from the tasks its own `check` wiring depends on
    (``check.dependsOn``, ``tasks.named('check') { dependsOn ... }``). A plugin, a script, a subproject or a task the
    engine does not know may add a concern, so each is named rather than read as adding nothing.
    """
    code = _GRADLE_COMMENT_RE.sub("", text)
    concerns: set[str] = set()
    unread: list[str] = []
    for plugin in sorted(gradle_plugins(code)):
        if plugin == "com.diffplug.spotless" and _GRADLE_SPOTLESS_OFF_RE.search(code):
            continue
        if plugin in _GRADLE_PLUGIN_CONCERNS:
            concerns |= _GRADLE_PLUGIN_CONCERNS[plugin]
        elif plugin not in _GRADLE_INERT_PLUGINS:
            unread.append(f"the plugin {plugin}")
    if _GRADLE_ALIAS_RE.search(code):
        unread.append("a plugin applied through a version-catalog alias")
    if _GRADLE_APPLY_FROM_RE.search(code):
        unread.append("a script applied with apply from")
    if _GRADLE_INCLUDE_RE.search(settings):
        unread.append("the subprojects the settings file includes")

    names: list[str] = []
    read_spans: list[tuple[int, int]] = []
    for match in _GRADLE_CHECK_DEPENDS_RE.finditer(code):
        names += _depends_names(match.group(1))
        read_spans.append(match.span())
    for match in _GRADLE_CHECK_BLOCK_RE.finditer(code):
        block = _block_at(code, match.end() - 1)
        read_spans.append((match.start(), match.end() + len(block) + 1))
        if _GRADLE_OPAQUE_RE.search(block):
            unread.append("a check configuration the engine does not read")
        for depends in _GRADLE_DEPENDS_RE.finditer(block):
            names += _depends_names(depends.group(1))
    if any(
        not any(start <= mention.start() < end for start, end in read_spans)
        for mention in _GRADLE_CHECK_MENTION_RE.finditer(code)
    ):
        unread.append("a check configuration the engine does not read")

    for name in names:
        verb = canonical_verb(name)
        concern = _CONCERN_OF_VERB.get(verb) if verb in resolved else _GRADLE_TASK_CONCERNS.get(name)
        if concern:
            concerns.add(concern)
        else:
            unread.append(f"the task {name}")
    return concerns, list(dict.fromkeys(unread))


def check_cmd02(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    declared = runner_commands(inventory)
    if not declared:
        return _no_runner(spec, inventory, "no check verb can be read")

    resolved = resolve_verbs(inventory, stack)
    check = resolved.get("check")
    if check is None:
        return _outcome(
            spec,
            Verdict.FAIL,
            "the check verb is not defined on any runner",
            [
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.FAIL,
                    statement=statement(
                        "run one gate that composes the read-only verbs", "no runner defines a check verb"
                    ),
                    remediation="Define check as format-check, then typecheck, then test.",
                )
            ],
        )

    gradle = runner_kind(check.runner) in ("build.gradle", "build.gradle.kts")
    if runner_kind(check.runner) in _LIFECYCLE_RUNNERS and not gradle:
        return _unknown(
            spec,
            f"the {check.runner} check is a build lifecycle task, and what it composes is set by the build's task "
            "graph, which the engine does not read",
        )

    unread: list[str] = []
    if gradle:
        settings = next((text for name in _GRADLE_SETTINGS if (text := inventory.read(name))), "")
        concerns, unread = _gradle_check(inventory.read(check.runner) or "", settings, resolved)
    else:
        invocations = _FOLLOWED_RUNNERS.get(runner_kind(check.runner), ())
        own_targets = dict(declared).get(check.runner, {}) if invocations else None
        concerns = _composition_concerns(check.command, resolved, own_targets, invocations=invocations)
    present = [c for c in CONCERNS if c in concerns]
    missing = [c for c in CONCERNS if c not in concerns]
    detail = f"check ({check.runner}) composes: " + (", ".join(present) if present else "nothing")
    if missing and unread:
        return _unknown(
            spec,
            f"{detail} — {', '.join(unread)} may add {', '.join(missing)}, and the engine does not read what they "
            "wire into check",
        )

    if not missing:
        return _outcome(spec, Verdict.PASS, detail)

    verdict = Verdict.PARTIAL if present else Verdict.FAIL
    return _outcome(
        spec,
        verdict,
        detail + f" — missing {', '.join(missing)}",
        [
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=verdict,
                statement=statement(
                    "trust one gate to verify the change set",
                    f"the {check.runner} check verb does not invoke {', '.join(missing)}",
                ),
                evidence=[Evidence(check.runner, note=check.command)],
                remediation=(
                    f"Wire check to depend on {', '.join(missing)} (for example "
                    "`tasks.named('check') { dependsOn 'formatCheck' }`), so one command is the gate."
                    if gradle
                    else "Make check invoke a format-check, a typecheck and the test suite, in that order, so one "
                    "command is the gate."
                ),
            )
        ],
    )


def _reads_cmd_02():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ROOT, Reads, What, _at, _runners

    return Reads(
        where=(*_runners(), *_at(ROOT, "settings.gradle", "settings.gradle.kts")),
        what=What("key", ("check",)),
        binding="section",
        threshold="check composes format-check, typecheck and test",
        note=(
            "The command of the resolved check verb, split at shell operators; in a Makefile a prerequisite "
            "that is no verb is followed once, and so is a package script that is no verb. A Gradle check is read "
            "from the build file's plugins and check dependsOn wiring; a settings file that includes subprojects, "
            "or an unknown plugin or task, makes a check still missing a concern UNKNOWN. A Maven lifecycle check "
            "is UNKNOWN."
        ),
    )


# --- cmd_03 ---

_SPEC_CMD_03 = declare("CMD-03", "No divergent second definition", "B", Severity.DEGRADER)


# ===========================================================================
# CMD-03 — no divergent second definition
# ===========================================================================

#: How a delegating `check` invokes the primary runner, per known primary.
_DELEGATION_PATTERNS: dict[str, re.Pattern] = {
    "package.json": re.compile(r"\b(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?check\b"),
    "Makefile": re.compile(r"(?:\bmake\b|\$\(MAKE\))\s+check\b"),
    "Taskfile.yml": re.compile(r"\btask\s+check\b"),
    "Taskfile.yaml": re.compile(r"\btask\s+check\b"),
    "pyproject.toml": re.compile(r"\b(?:poe|task|taskipy|invoke)\s+check\b"),
    "build.gradle": re.compile(r"\b(?:\./gradlew|gradle)\s+check\b"),
    "build.gradle.kts": re.compile(r"\b(?:\./gradlew|gradle)\s+check\b"),
    "pom.xml": re.compile(r"\b(?:\./mvnw|mvn)\b[^&|;]*\bcheck\b"),
}


def _delegates_to(command: str, primary: str, secondary: str) -> bool:
    pattern = _DELEGATION_PATTERNS.get(runner_kind(primary))
    if pattern and pattern.search(command):
        return True
    for segment in _segments(command):
        target = _runner_target(segment)
        if target == "check":
            invoked = _invoked_runner(segment)
            if invoked != runner_kind(secondary):
                return True
    return False


def _invoked_runner(segment: str) -> str | None:
    if _NPM_RE.search(segment):
        return "package.json"
    if _YARN_RE.search(segment):
        return "package.json"
    if _TASK_RE.search(segment):
        return "Makefile"
    return None


def check_cmd03(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    declared = runner_commands(inventory)
    if not declared:
        return _no_runner(spec, inventory, "no second definition can be read")

    check_defs = [(runner, commands["check"]) for runner, commands in declared if "check" in commands]
    if len(check_defs) <= 1:
        detail = (
            "one runner defines the gate" if check_defs else "no runner defines check, so there is nothing to diverge"
        )
        return _outcome(spec, Verdict.PASS, detail)

    primary = _ordered_runners({runner for runner, _cmd in check_defs})[0]
    divergent = [
        (runner, command)
        for runner, command in check_defs
        if runner != primary and not _delegates_to(command, primary, runner)
    ]

    if not divergent:
        return _outcome(spec, Verdict.PASS, f"{len(check_defs)} runners define check; all but {primary} delegate to it")

    detail = "; ".join(f"{runner} defines its own check" for runner, _cmd in divergent)
    return _outcome(
        spec,
        Verdict.FAIL,
        detail,
        [
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.FAIL,
                statement=statement(
                    "know which check definition is authoritative",
                    f"{', '.join(runner for runner, _cmd in divergent)} compose the gate independently of "
                    f"the primary runner {primary}",
                ),
                evidence=[Evidence(runner, note=command) for runner, command in divergent],
                remediation=f"Make the second runner delegate to the {primary} check (for example "
                f"`npm run check`), or delete its duplicate gate.",
            )
        ],
    )


def _reads_cmd_03():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import Reads, What, _runners

    return Reads(
        where=(*_runners(),),
        what=What("key", ("check",)),
        binding="section",
        threshold="every second check delegates to the first",
        note=(
            "Every runner that declares check (lifecycle tasks left out); each after the first must call the "
            "first by a per-runner pattern or a check call through another runner."
        ),
    )


# --- cmd_04 ---

_SPEC_CMD_04 = declare("CMD-04", "Write verbs separated from read-only verbs", "B", Severity.DEGRADER)


#: The read-only verbs `check` and CI may compose: every framework verb except a write verb.
READ_ONLY_VERBS: tuple[str, ...] = tuple(v for v in VERBS if v not in MUTATING_VERBS)

#: Direct writer invocations, keyed by the write verb they represent. Only the check form is read, so
#: `format:check` is never mistaken for `format`.
_WRITER_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "format",
        (
            r"\bprettier\b[^&|;]*\s(?:--write|-w)\b",
            r"\bbiome\s+format\b",
            r"\bbiome\s+(?:check|format)\b[^&|;]*--write\b",
            r"\bruff\s+format\b(?![^&|;]*--(?:check|diff))",
            r"\bblack\b(?![^&|;]*--check)",
            r"\bgofmt\b[^&|;]*\s-w\b",
            r"\beslint\b[^&|;]*--fix\b",
            r"\bclippy\b[^&|;]*--fix\b",
            r"\bcargo\s+fmt\b(?![^&|;]*--check)",
        ),
    ),
    (
        "install",
        (
            r"\b(?:npm|pnpm|yarn|bun)\s+(?:ci|install)\b",
            r"\bpip3?\s+install\b",
            r"\buv\s+(?:sync|pip)\b",
            r"\bcargo\s+(?:fetch|install)\b",
        ),
    ),
    (
        "build",
        (
            r"\bcargo\s+build\b",
            r"\btsc\b(?!\s+--noEmit)",
            r"\bdotnet\s+build\b",
        ),
    ),
    (
        "clean",
        (
            r"\brm\s+-rf?\b",
            r"\bshx\s+rm\b",
        ),
    ),
)


# ===========================================================================
# CMD-04 — write verbs separated from read-only verbs
# ===========================================================================


def _write_invocations(command: str) -> list[str]:
    found: set[str] = set()
    for segment in _segments(command):
        target = _runner_target(segment)
        if target in MUTATING_VERBS:
            found.add(target)
        for write_verb, patterns in _WRITER_PATTERNS:
            if any(re.search(p, segment, re.IGNORECASE) for p in patterns):
                found.add(write_verb)
    return sorted(found)


def check_cmd04(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    declared = runner_commands(inventory)
    if not declared:
        return _no_runner(spec, inventory, "read-only verbs cannot be read")

    resolved = resolve_verbs(inventory, stack)
    offenders: list[tuple[str, VerbBinding, list[str]]] = []
    for verb in READ_ONLY_VERBS:
        binding = resolved.get(verb)
        if binding is None:
            continue
        writes = _write_invocations(binding.command)
        if writes:
            offenders.append((verb, binding, writes))

    if not offenders:
        return _outcome(spec, Verdict.PASS, "no read-only verb invokes a write verb")

    detail = "; ".join(f"{verb} -> {', '.join(writes)}" for verb, _binding, writes in offenders)
    return _outcome(
        spec,
        Verdict.FAIL,
        detail,
        [
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.FAIL,
                statement=statement(
                    "verify a change set without mutating the working tree",
                    f"{len(offenders)} read-only verb(s) invoke a write verb: {detail}",
                ),
                evidence=[
                    Evidence(binding.runner, note=command)
                    for _verb, binding, _writes in offenders
                    for command in (binding.command,)
                ],
                remediation="Keep write verbs (format, install, clean, build) out of verification verbs; "
                "a gate composes the read-only form (format:check), never the writing one.",
            )
        ],
    )


def _reads_cmd_04():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import Reads, What, _runners

    return Reads(
        where=(*_runners(),),
        what=What(
            "key",
            (
                "format:check",
                "lint",
                "typecheck",
                "test",
                "check",
                "security",
            ),
        ),
        binding="section",
        threshold="no read-only verb invokes a write verb",
        note=(
            "The command of each resolved read-only verb, segment by segment: a write verb through a runner "
            "or a writing tool form (prettier --write, ruff format, eslint --fix, npm install and others) "
            "fails."
        ),
    )


#: Pack checks, in catalogue order. The registry assembles every family's SPECS into the catalogue.
SPECS: tuple[CheckSpec, ...] = (
    _SPEC_CMD_01,
    _SPEC_CMD_02,
    _SPEC_CMD_03,
    _SPEC_CMD_04,
)

IMPLEMENTATIONS = {
    "CMD-01": check_cmd01,
    "CMD-02": check_cmd02,
    "CMD-03": check_cmd03,
    "CMD-04": check_cmd04,
}

READS = {
    "CMD-01": _reads_cmd_01,
    "CMD-02": _reads_cmd_02,
    "CMD-03": _reads_cmd_03,
    "CMD-04": _reads_cmd_04,
}
