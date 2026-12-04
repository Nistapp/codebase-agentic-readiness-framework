# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""SEC-04: Secret scanner wired in a hook or CI."""

from __future__ import annotations

import json
import re

from audit.evaluate import CheckOutcome
from audit.findings import Evidence, Finding, Severity, Verdict, statement
from audit.rules.spec import declare
from audit.rules.checks._common import follow_makefile, runner_commands, runner_target, strip_shell_comment
from audit.rules.checks.sec._shared import _outcome
from audit.stack import CI_PROVIDERS

SPEC = declare(
    "SEC-04",
    "Secret scanner wired in a hook or CI",
    "B",
    Severity.DEGRADER,
    rule="A known secret scanner runs from a local hook (a hook-manager file, .husky/ or .githooks/) or from a CI "
    "workflow, directly, through lint-staged or through a runner target the hook or the workflow calls.",
)


#: The secret scanners SEC-04 knows, as (name, pattern on one command). A pattern never matches the scanner's own
#: config file (``.gitleaks.toml``, ``.secretlintrc.json``) or a scoped package (``@secretlint/...``): naming a
#: config is not running the tool.
_SCANNERS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(pattern))
    for name, pattern in (
        ("gitleaks", r"(?<![\w.-])gitleaks(?!\w)"),
        ("trufflehog", r"(?<![\w.-])trufflehog(?!\w)"),
        ("detect-secrets", r"(?<![\w.-])detect-secrets(?!\w)"),
        ("secretlint", r"(?<![\w.@/-])secretlint(?![\w/-])"),
        ("ggshield", r"(?<![\w.-])ggshield(?!\w)"),
        ("git-secrets", r"(?<![\w.-])git-secrets(?!\w)|\bgit\s+secrets\s+--(?:scan|pre_commit_hook)\b"),
        ("talisman", r"(?<![\w.-])talisman(?!\w)"),
        ("ripsecrets", r"(?<![\w.-])ripsecrets(?!\w)"),
        ("noseyparker", r"(?<![\w.-])nosey-?parker(?!\w)"),
        ("GitLab secret detection", r"\bSecret-Detection\.gitlab-ci\.yml\b"),
    )
)

#: One command of a line: a shell line runs each part between these separators.
_COMMAND_SPLIT = re.compile(r"&&|\|\||;|\|")

#: A command that installs a tool rather than runs it (``pip install detect-secrets``).
_INSTALL_RE = re.compile(
    r"\b(?:pip3?|pipx|uv\s+(?:pip|tool)|npm|pnpm|yarn|bun|brew|apt(?:-get)?|go|cargo|gem)\s+(?:install|add|i)\b"
)

#: A command that runs lint-staged, whose config then names the commands each staged file gets.
_LINT_STAGED_RE = re.compile(r"(?<![\w@/.-])lint-staged(?![\w-])")

#: A line that runs ``make`` (or ``$(MAKE)``), which :func:`follow_makefile` follows through the root Makefile.
_MAKE_RE = re.compile(r"(?:^|[\s;&|(])(?:make|\$[({]MAKE[)}])\s")

#: A GitHub Actions job that calls a reusable workflow of another repository, which the audit cannot read.
_REMOTE_WORKFLOW_RE = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?[\w.-]+/[\w.-]+/\.github/workflows/[^@\s'\"]+@")

#: How many runner targets deep a hook or CI line is followed (``npm run check`` -> ``npm run secrets`` -> ...).
_MAX_DEPTH = 4

#: The hook-manager files at the root, read line by line.
_HOOK_MANAGER_FILES: tuple[str, ...] = (".pre-commit-config.yaml", "lefthook.yml", "lefthook.yaml")

#: The hook folders whose files are the hooks themselves.
_HOOK_FOLDERS: tuple[str, ...] = (".husky/*", ".githooks/*")

#: lint-staged's config files at the root; the ``lint-staged`` key of the root ``package.json`` is read too.
_LINT_STAGED_FILES: tuple[str, ...] = (
    ".lintstagedrc",
    ".lintstagedrc.json",
    ".lintstagedrc.yaml",
    ".lintstagedrc.yml",
    ".lintstagedrc.js",
    ".lintstagedrc.cjs",
    ".lintstagedrc.mjs",
    "lint-staged.config.js",
    "lint-staged.config.cjs",
    "lint-staged.config.mjs",
)

#: A scanner's own config or baseline file: evidence that a scanner is set up, not that anything runs it.
_SCANNER_CONFIGS: tuple[str, ...] = (
    ".gitleaks.toml",
    ".gitleaksignore",
    ".secrets.baseline",
    ".secretlintrc",
    ".secretlintrc.json",
    ".secretlintrc.yaml",
    ".secretlintrc.yml",
    ".secretlintrc.js",
    ".secretlintrc.cjs",
    ".talismanrc",
    ".gitguardian.yaml",
    ".gitguardian.yml",
)


def _scanner_in(text: str) -> str | None:
    """The scanner one command line runs, or ``None``. A part of the line that installs a tool runs nothing."""
    for part in _COMMAND_SPLIT.split(text):
        if _INSTALL_RE.search(part):
            continue
        for name, pattern in _SCANNERS:
            if pattern.search(part):
                return name
    return None


#: A YAML ``name:`` line labels a job, a step or a hook; it runs nothing (``name: Scan with gitleaks``).
_NAME_LINE_RE = re.compile(r"^\s*(?:-\s+)?name\s*:")


def _code(line: str) -> str:
    """A line less its comment: a whole-line ``#`` comment or a ``name:`` label is no code, and a trailing comment is
    cut off."""
    if line.lstrip().startswith("#") or _NAME_LINE_RE.match(line):
        return ""
    return strip_shell_comment(line)


#: The lint-staged config files that are JavaScript, whose comments start with ``//`` or ``/*``.
_JS_SUFFIXES: tuple[str, ...] = (".js", ".cjs", ".mjs")


def _js_code(line: str) -> str:
    """A line of a JavaScript config less its comment: a line that opens or goes on with a block comment (``/*``,
    ``*``) is no code, and a ``//`` comment is cut off unless it sits inside a quoted string."""
    stripped = line.lstrip()
    if stripped.startswith(("/*", "*")):
        return ""
    quote = ""
    index = 0
    while index < len(line):
        char = line[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = ""
        elif char in "'\"`":
            quote = char
        elif line.startswith("//", index):
            return line[:index]
        index += 1
    return line


def _runs_lint_staged(text: str) -> bool:
    """Whether one command line runs lint-staged. A part of the line that installs it runs nothing."""
    return any(_LINT_STAGED_RE.search(part) and not _INSTALL_RE.search(part) for part in _COMMAND_SPLIT.split(text))


def _strings(value: object) -> list[str]:
    """Every string a JSON value holds, in order."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [text for item in value for text in _strings(item)]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings(item)]
    return []


def _lint_staged(inventory) -> tuple[str, str] | None:
    """``(config, scanner)`` when a lint-staged config runs a scanner on staged files, else ``None``.

    Every config place is read, so the answer does not hang on which one a fixture holds.
    """
    found: list[tuple[str, str]] = []
    try:
        manifest = json.loads(inventory.read("package.json") or "{}")
    except json.JSONDecodeError:
        manifest = {}
    block = manifest.get("lint-staged") if isinstance(manifest, dict) else None
    for command in _strings(block):
        name = _scanner_in(command)
        if name:
            found.append(("package.json lint-staged", name))
            break
    for rel in _LINT_STAGED_FILES:
        code = _js_code if rel.endswith(_JS_SUFFIXES) else _code
        for line in (inventory.read(rel) or "").splitlines():
            name = _scanner_in(code(line))
            if name:
                found.append((rel, name))
                break
    return found[0] if found else None


class _Runs:
    """What a hook or CI line runs: a scanner by name, through lint-staged, or through a runner target."""

    def __init__(self, inventory) -> None:
        runners = runner_commands(inventory)
        self.runners = runners
        self.targets: dict[str, str] = {}
        for _runner, commands in reversed(runners):
            self.targets.update(commands)
        self.makefile = any(runner == "Makefile" for runner, _commands in runners)
        self.inventory = inventory
        self.lint_staged = _lint_staged(inventory)

    def scanner(self, text: str, depth: int = 0) -> str | None:
        name = _scanner_in(text)
        if name:
            return name
        if self.lint_staged and _runs_lint_staged(text):
            config, name = self.lint_staged
            return f"{name} through lint-staged ({config})"
        if depth >= _MAX_DEPTH:
            return None
        if self.makefile and _MAKE_RE.search(" " + text):
            hit = follow_makefile(self.inventory, text, lambda line: _scanner_in(line) is not None)
            if hit:
                where, line = hit
                name = _scanner_in(line) or ""
                return f"{name} through make {where}" if where else name
        for part in _COMMAND_SPLIT.split(text):
            target = runner_target(part)
            if target and target in self.targets:
                via = self.scanner(self.targets[target], depth + 1)
                if via:
                    return via if " through " in via else f"{via} through {target}"
        return None


def _hits(inventory, runs: _Runs, files: list[str]) -> list[tuple[str, int, str]]:
    """``(file, line, what)`` for each line of ``files`` that runs a secret scanner."""
    hits: list[tuple[str, int, str]] = []
    for rel in files:
        for number, line in enumerate((inventory.read(rel) or "").splitlines(), start=1):
            code = _code(line)
            what = runs.scanner(code) if code.strip() else None
            if what:
                hits.append((rel, number, what))
    return hits


def _ci_files(inventory) -> list[str]:
    return [rel for globs in CI_PROVIDERS.values() for rel in sorted(inventory.match(*globs))]


def _remote_workflows(inventory, ci_files: list[str]) -> list[tuple[str, int]]:
    """``(workflow, line)`` for each job that calls a reusable workflow of another repository."""
    return [
        (rel, number)
        for rel in ci_files
        if rel.startswith(".github/workflows/")
        for number, line in enumerate((inventory.read(rel) or "").splitlines(), start=1)
        if _REMOTE_WORKFLOW_RE.match(line)
    ]


def _configured(inventory, runs: _Runs) -> list[Evidence]:
    """A scanner that is set up but that no hook or CI line runs: each config file at the path where it sits, or a
    runner target that runs it."""
    evidence = [Evidence(rel, note="scanner config") for rel in sorted(inventory.match(*_SCANNER_CONFIGS))]
    for runner, commands in runs.runners:
        for target, command in sorted(commands.items()):
            name = _scanner_in(command)
            if name:
                evidence.append(Evidence(runner, note=f"{target} runs {name}"))
    return evidence


def _finding(spec, verdict: Verdict, because: str, evidence: list[Evidence], remediation: str) -> Finding:
    return Finding(
        check=spec.id,
        severity=spec.severity,
        phase=spec.phase,
        verdict=verdict,
        statement=statement("trust that a committed secret is caught before it reaches the remote", because),
        evidence=evidence,
        remediation=remediation,
    )


_REMEDIATION = (
    "Run a pinned secret scanner (gitleaks, detect-secrets, secretlint or trufflehog) on the staged files in the "
    "pre-commit hook and on the whole tree in a blocking CI step, with a committed baseline for the known hits."
)


# ===========================================================================
# SEC-04 — secret scanner wired in a hook or CI
# ===========================================================================


def check_sec04(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    runs = _Runs(inventory)
    hook_files = [*_HOOK_MANAGER_FILES, *sorted(inventory.match(*_HOOK_FOLDERS))]
    hook = _hits(inventory, runs, hook_files)
    ci_files = _ci_files(inventory)
    ci = _hits(inventory, runs, ci_files)
    seen_hook = ", ".join(sorted({f"{what} ({rel})" for rel, _line, what in hook}))
    seen_ci = ", ".join(sorted({f"{what} ({rel})" for rel, _line, what in ci}))
    detail = f"hook: {seen_hook or 'none'}; CI: {seen_ci or 'none'}"
    if hook or ci:
        return _outcome(spec, Verdict.PASS, detail)

    remote = _remote_workflows(inventory, ci_files)
    if remote:
        return _outcome(
            spec,
            Verdict.UNKNOWN,
            f"{detail}; a workflow calls a reusable workflow of another repository, which may run a scanner the "
            "audit cannot read",
        )

    configured = _configured(inventory, runs)
    if configured:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"{detail}; a scanner is set up, but no hook or CI step runs it",
            [
                _finding(
                    spec,
                    Verdict.PARTIAL,
                    "a secret scanner is set up, but no hook and no CI step runs it",
                    configured,
                    "Call the scanner from the pre-commit hook on the staged files and from a blocking CI step on "
                    "the whole tree.",
                )
            ],
        )

    searched = [
        Evidence(rel, note="runs no secret scanner")
        for rel in [*hook_files, *ci_files]
        if inventory.read(rel) is not None
    ]
    return _outcome(
        spec,
        Verdict.FAIL,
        f"{detail}; no secret scanner runs in a hook or in CI",
        [
            _finding(
                spec,
                Verdict.FAIL,
                "no hook and no CI step runs a secret scanner",
                searched or [Evidence("<repository>", note="no hook and no CI workflow")],
                _REMEDIATION,
            )
        ],
    )


def reads():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, ROOT, Reads, What, _at, _runners

    return Reads(
        where=(
            *_at(ROOT, *_HOOK_MANAGER_FILES),
            *_at(GLOB, *_HOOK_FOLDERS),
            *_at(GLOB, ".github/workflows/*.yml", ".github/workflows/*.yaml"),
            *_at(ANY_DEPTH, ".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml"),
            *_at(ROOT, ".circleci/config.yml"),
            *_at(GLOB, ".buildkite/**/*.yml"),
            *_runners(),
            *_at(ROOT, *_LINT_STAGED_FILES),
            *_at(ANY_DEPTH, *_SCANNER_CONFIGS),
        ),
        what=What("phrase"),
        binding="line",
        note=(
            "One line of a hook-manager file, a .husky/ or .githooks/ hook, or a CI file runs a known secret scanner "
            "(gitleaks, trufflehog, detect-secrets, secretlint, ggshield, git-secrets, talisman, ripsecrets, nosey "
            "parker, GitLab's Secret-Detection template): by name, through lint-staged whose config (the root "
            "package.json lint-staged key or a lint-staged config file) runs one, or through a runner target "
            "(npm script, make target followed through the Makefile, and the other root runners). A scanner config "
            "file at any depth, or a runner target that runs a scanner no hook or CI line calls, is PARTIAL; a "
            "reusable workflow of another repository with no scanner seen is UNKNOWN."
        ),
    )
