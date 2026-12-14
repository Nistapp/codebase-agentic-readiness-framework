# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`TOOL` pack — tooling.

Anchor: `docs/framework/phased-approach.md` § Key Deliverables.

Implemented here: `TOOL-01` … `TOOL-07`.

The pack verifies that the tools an agent leans on are configured **and reachable through the command
surface**, not merely installed. Verb evidence comes from `audit.rules.checks._common.resolve_verbs`;
config evidence is a small, documented set of filenames per concern. A config file with no way to
invoke the tool is `PARTIAL`, never `PASS` — a formatter an agent cannot run is not a formatter.

What each check reads and what makes it `UNKNOWN` rather than `FAIL`:

* **TOOL-01** — a formatter config file (prettier/black/ruff/dprint/config-in-package.json or
  pyproject) **and** a resolvable `format` write verb. Only one of the two ⇒ `PARTIAL`.
* **TOOL-02** — a linter config file (eslint/ruff/flake8/pylint/golangci/rubocop/biome) **and** a
  resolvable `lint` read-only verb. Only one of the two ⇒ `PARTIAL`.
* **TOOL-03** — language-appropriate strict configuration: `tsconfig.json`/`jsconfig.json`,
  `mypy`/`pyright` strict, or `.NET` `<Nullable>enable</Nullable>`. Configured but non-strict ⇒
  `PARTIAL`. An ecosystem with no strict-config concept in this table (go, rust, jvm, ruby, php) ⇒
  `UNKNOWN`. It never invents a type checker for an ecosystem that has none.
* **TOOL-04** — a resolved verb whose command runs a known dependency-audit tool (`npm audit`,
  `pip-audit`, `osv-scanner`, `cargo audit`, `govulncheck`, `snyk`, …). The verb is the evidence;
  it is **not** run (that would be Tier C). A `security` verb that runs something else ⇒ `PARTIAL`. On the root
  `Makefile` the verb is followed the way Make runs it: simple variables are expanded (`$(OSV)`, `${OSV}`), and each
  prerequisite target and each `make <target>` or `$(MAKE) <target>` line is read in turn (cycles and
  `make -C`/`-f` calls into another Makefile are not followed). CI is read too, as `TOOL-06` reads it: a workflow
  line that runs a scanner, a runner target whose command runs one (``make security-deps``, ``npm run security``),
  a scanner action (``google/osv-scanner-action``, ``actions/dependency-review-action``, ...), or GitLab's
  Dependency-Scanning template. Dependabot and Renovate do not count (``HYG-09``). Local and CI ⇒ `PASS`; one of
  the two ⇒ `PARTIAL`; neither ⇒ `FAIL`. Whether the CI job runs on pull requests is not read.
* **TOOL-05** — a wired hook chain: `.pre-commit-config.yaml`, `lefthook.yml`, a declared
  `core.hooksPath`, or `.husky/` referenced by a `prepare`/install script, **and** a hook in it that runs a
  check (`tool_05` reads the pre-commit hooks, the lefthook `run`, `script` and `scripts:` entries of a git hook
  stage, and the hook files straight in the `core.hooksPath` folder or the referenced `.husky/`). A wired chain
  whose hooks run no check (empty, or only print, exit, test or read the branch) ⇒ `FAIL`. A wired chain with no
  readable check where a lefthook `extends`/`remotes` or a `core.hooksPath` set from a variable cannot be read ⇒
  `UNKNOWN`. Present but unwired ⇒ `PARTIAL`.
* **TOOL-06** — a commit-message rule in two places. Locally: a commitlint config, a `commit-msg` hook, or an
  equivalent pre-commit/lefthook stage. In CI: a workflow line that runs a commit-message linter (commitlint,
  commitizen's `cz check`, gitlint, the pre-commit or lefthook `commit-msg` stage), a pull-request title check, a
  script the local `commit-msg` stage also runs, or a runner target whose command does one of those. Both ⇒
  `PASS`; one of the two ⇒ `PARTIAL`; neither ⇒ `FAIL` (`COSMETIC`). Whether the CI job runs on pull requests is
  not read.
* **TOOL-07** — a local guard that refuses a commit on a protected branch: pre-commit's `no-commit-to-branch` hook
  (its `--branch`/`--pattern` arguments; `main` and `master` without `--branch`), or a lefthook command, a Husky hook or a
  `pre-commit`/`commit-msg` hook script that reads the current branch (`git symbolic-ref ... HEAD`,
  `git branch --show-current`, `git rev-parse --abbrev-ref HEAD`). The branches it must name are the literal ones
  the declared rules protect (:func:`audit.rules.checks._common.declared_branch_rules`); with none declared, any
  guard counts. A guard that reads the branch must also exit non-zero (``exit 1``, ``process.exit(1)``, a bare
  ``false``) in its command block or hook script; ``no-commit-to-branch`` always does. A stopping guard in a wired
  chain that names them all ⇒ `PASS`; a guard in a chain that is not wired, a guard with no non-zero exit, or one
  that misses a protected branch ⇒ `PARTIAL`; hooks but no guard ⇒ `FAIL`; no hook at all ⇒ `UNKNOWN`, which is
  `TOOL-05`'s finding. The exit is read anywhere in a hook script, not tied to the branch test; a guard in a script
  the hook calls is not read.

Deliberate limits, recorded rather than hidden. **Config detection is filename-based** against the
documented set below; a config that lives somewhere unexpected is not seen. **Verb resolution is
v1's**: only the runner manifests `_common` understands contribute verbs. When there is no
recognised ecosystem, no runner manifest, and no relevant config, the verdict is `UNKNOWN` — an
unrecognised repository is not proof of absence.
"""

from __future__ import annotations

from audit.rules.checks._common import _expand_make as _expand_make
from audit.rules.checks._common import _makefile_variables as _makefile_variables
from audit.rules.spec import CheckSpec
import re
from audit.evaluate import CheckOutcome
from audit.findings import Evidence, Finding, Verdict, statement
from audit.rules.checks._common import runner_commands
from audit.scan import Kind
from audit.stack import extract_npm_scripts
from audit.rules.payloads import Payload
from audit.findings import Severity
from audit.rules.spec import declare
from audit.rules.checks._common import resolve_verbs
import json
from audit.rules.checks._common import follow_makefile, runner_target
from audit.stack import CI_PROVIDERS
from dataclasses import dataclass, field
from audit.rules.checks._common import declared_branch_rules

# --- shared helpers ---

#: Hook managers whose mere presence is a wired chain.
_WIRED_HOOK_FILES: tuple[str, ...] = (".pre-commit-config.yaml", "lefthook.yml", "lefthook.yaml")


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


def _recognised(stack, inventory) -> bool:
    """Whether there is any basis to judge: a detected ecosystem or a recognised verb runner."""
    return bool(stack.ecosystems) or bool(runner_commands(inventory))


def _present(inventory, names: tuple[str, ...]) -> list[str]:
    return [name for name in names if inventory.has(name)]


def _read_matches(inventory, rel: str, pattern: str) -> bool:
    text = inventory.read(rel)
    return bool(text and re.search(pattern, text))


def _finding(
    spec,
    cannot: str,
    because: str,
    verdict: Verdict,
    evidence: list[Evidence],
    remediation: str,
    path: str | None = None,
) -> Finding:
    return Finding(
        check=spec.id,
        severity=spec.severity,
        phase=spec.phase,
        verdict=verdict,
        statement=statement(cannot, because),
        evidence=evidence,
        remediation=remediation,
        path=path,
    )


def _manifest_evidence(inventory) -> list[Evidence]:
    """Real runner manifests as evidence, so an absence finding still cites concrete paths."""
    evidence = [Evidence(runner) for runner, _cmds in runner_commands(inventory)]
    return evidence or [Evidence("<repository>", note="detected ecosystem")]


def _hook_wiring(inventory) -> tuple[list[str], list[str]]:
    """Return ``(wired, configured)`` hook-chain evidence."""
    wired = _present(inventory, _WIRED_HOOK_FILES)
    configured: list[str] = []

    hooks_path = inventory.grep(
        r"core\.hooksPath",
        kinds=(Kind.MANIFEST, Kind.CONFIG, Kind.SCRIPT, Kind.CI, Kind.BUILD),
    )
    if hooks_path:
        wired.append(f"{hooks_path[0][0]} core.hooksPath")

    githooks = inventory.match(".githooks/*")
    if githooks and not hooks_path:
        configured.append(".githooks/")

    husky = inventory.match(".husky/*")
    if husky:
        if _husky_referenced(inventory):
            wired.append(".husky/ (referenced)")
        else:
            configured.append(".husky/ (not referenced)")

    return wired, configured


def _husky_referenced(inventory) -> bool:
    scripts = extract_npm_scripts(inventory)
    return any("husky" in command for command in scripts.values())


# --- tool_01 ---

_SPEC_TOOL_01 = declare("TOOL-01", "Formatter configured", "B", Severity.DEGRADER)


#: Formatter configuration filenames, across the ecosystems the catalogue names.
_FORMATTER_CONFIG_NAMES: tuple[str, ...] = (
    ".prettierrc",
    ".prettierrc.json",
    ".prettierrc.json5",
    ".prettierrc.yml",
    ".prettierrc.yaml",
    ".prettierrc.toml",
    ".prettierrc.js",
    ".prettierrc.cjs",
    ".prettierrc.mjs",
    "prettier.config.js",
    "prettier.config.cjs",
    "prettier.config.mjs",
    "biome.json",
    "biome.jsonc",
    ".dprint.json",
    "dprint.json",
    "ruff.toml",
    ".ruff.toml",
    "black.toml",
    ".black.toml",
    "rustfmt.toml",
    ".rustfmt.toml",
    ".clang-format",
    "pint.json",
    ".php-cs-fixer.php",
    ".php-cs-fixer.dist.php",
)


# ===========================================================================
# config readers
# ===========================================================================


def _formatter_config(inventory) -> list[str]:
    found = _present(inventory, _FORMATTER_CONFIG_NAMES)
    if _read_matches(inventory, "pyproject.toml", r"(?m)^\[tool\.(?:black|ruff|autopep8|yapf)\]"):
        found.append("pyproject.toml [tool.*]")
    if _read_matches(inventory, "package.json", r'"prettier"\s*:'):
        found.append("package.json prettier")
    return found


# ===========================================================================
# TOOL-01 — formatter configured
# ===========================================================================


def check_tool01(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    configs = _formatter_config(inventory)
    binding = resolve_verbs(inventory, stack).get("format")

    if configs and binding:
        return _outcome(spec, Verdict.PASS, f"formatter {', '.join(configs)} + {binding.runner} format verb")

    if configs:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"formatter config present ({', '.join(configs)}) but no resolvable format write verb",
            [
                _finding(
                    spec,
                    "format a change set the same way every time",
                    "a formatter is configured but no runner exposes a format verb",
                    Verdict.PARTIAL,
                    [Evidence(configs[0])],
                    "Add a format verb (for example `prettier --write .`) to the runner so the configured "
                    "formatter is reachable by name.",
                )
            ],
        )

    if binding:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"format verb on {binding.runner} but no formatter config file",
            [
                _finding(
                    spec,
                    "format a change set the same way every time",
                    "a format verb exists but no formatter configuration file is present",
                    Verdict.PARTIAL,
                    [Evidence(binding.runner, note=binding.command)],
                    "Commit a formatter config (for example `.prettierrc.json`) so the tool's behaviour "
                    "does not depend on defaults.",
                )
            ],
        )

    if _recognised(stack, inventory):
        return _outcome(
            spec,
            Verdict.FAIL,
            "no formatter config and no format verb",
            [
                _finding(
                    spec,
                    "format a change set the same way every time",
                    "no formatter is configured and no format verb is defined",
                    Verdict.FAIL,
                    [Evidence(runner) for runner, _cmds in runner_commands(inventory)],
                    "Add a formatter config and a format write verb (prettier, black, ruff format, …).",
                )
            ],
        )

    return _unknown(
        spec, "no recognised ecosystem, runner manifest or formatter config, so a formatter cannot be ruled out"
    )


def _reads_tool_01():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, Reads, What, _at, _runners

    return Reads(
        where=(
            *_at(
                ANY_DEPTH,
                ".prettierrc",
                ".prettierrc.json",
                ".prettierrc.json5",
                ".prettierrc.yml",
                ".prettierrc.yaml",
                ".prettierrc.toml",
                ".prettierrc.js",
                ".prettierrc.cjs",
                ".prettierrc.mjs",
                "prettier.config.js",
                "prettier.config.cjs",
                "prettier.config.mjs",
                "biome.json",
                "biome.jsonc",
                ".dprint.json",
                "dprint.json",
                "ruff.toml",
                ".ruff.toml",
                "black.toml",
                ".black.toml",
                "rustfmt.toml",
                ".rustfmt.toml",
                ".clang-format",
                "pint.json",
                ".php-cs-fixer.php",
                ".php-cs-fixer.dist.php",
            ),
            *_runners(),
        ),
        what=What("key"),
        binding="file",
        note=(
            "Formatter config names count on presence at any depth; the root pyproject.toml is read for "
            "[tool.black|ruff|autopep8|yapf] and the root package.json for a prettier key. The format verb is"
            " resolved from the runner manifests."
        ),
    )


# --- tool_02 ---

_SPEC_TOOL_02 = declare("TOOL-02", "Linter configured", "B", Severity.DEGRADER)


#: Linter configuration filenames.
_LINTER_CONFIG_NAMES: tuple[str, ...] = (
    ".eslintrc",
    ".eslintrc.json",
    ".eslintrc.js",
    ".eslintrc.cjs",
    ".eslintrc.mjs",
    ".eslintrc.yml",
    ".eslintrc.yaml",
    "eslint.config.js",
    "eslint.config.cjs",
    "eslint.config.mjs",
    "eslint.config.ts",
    "biome.json",
    "biome.jsonc",
    "ruff.toml",
    ".ruff.toml",
    ".flake8",
    ".pylintrc",
    "pylintrc",
    ".golangci.yml",
    ".golangci.yaml",
    ".golangci.toml",
    "clippy.toml",
    ".clippy.toml",
    ".rubocop.yml",
    "checkstyle.xml",
    ".stylelintrc",
    ".stylelintrc.json",
    "phpcs.xml",
    ".phpcs.xml",
)


def _linter_config(inventory) -> list[str]:
    found = _present(inventory, _LINTER_CONFIG_NAMES)
    if _read_matches(inventory, "pyproject.toml", r"(?m)^\[tool\.(?:ruff|pylint|flake8)\]"):
        found.append("pyproject.toml [tool.*]")
    if _read_matches(inventory, "package.json", r'"eslintConfig"\s*:'):
        found.append("package.json eslintConfig")
    return found


# ===========================================================================
# TOOL-02 — linter configured
# ===========================================================================


def check_tool02(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    configs = _linter_config(inventory)
    binding = resolve_verbs(inventory, stack).get("lint")

    if configs and binding:
        return _outcome(spec, Verdict.PASS, f"linter {', '.join(configs)} + {binding.runner} lint verb")

    if configs:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"linter config present ({', '.join(configs)}) but no resolvable lint verb",
            [
                _finding(
                    spec,
                    "catch lint regressions before they land",
                    "a linter is configured but no runner exposes a lint verb",
                    Verdict.PARTIAL,
                    [Evidence(configs[0])],
                    "Add a lint verb (for example `eslint .` or `ruff check`) to the runner so the "
                    "configured linter is reachable by name.",
                )
            ],
        )

    if binding:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"lint verb on {binding.runner} but no linter config file",
            [
                _finding(
                    spec,
                    "catch lint regressions before they land",
                    "a lint verb exists but no linter configuration file is present",
                    Verdict.PARTIAL,
                    [Evidence(binding.runner, note=binding.command)],
                    "Commit a linter config (for example `.eslintrc.json` or `[tool.ruff]`) so the rule set "
                    "does not depend on defaults.",
                )
            ],
        )

    if _recognised(stack, inventory):
        return _outcome(
            spec,
            Verdict.FAIL,
            "no linter config and no lint verb",
            [
                _finding(
                    spec,
                    "catch lint regressions before they land",
                    "no linter is configured and no lint verb is defined",
                    Verdict.FAIL,
                    [Evidence(runner) for runner, _cmds in runner_commands(inventory)],
                    "Add a linter config and a lint read-only verb (eslint, ruff, flake8, golangci-lint, …).",
                )
            ],
        )

    return _unknown(spec, "no recognised ecosystem, runner manifest or linter config, so a linter cannot be ruled out")


def _reads_tool_02():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, Reads, What, _at, _runners

    return Reads(
        where=(
            *_at(
                ANY_DEPTH,
                ".eslintrc",
                ".eslintrc.json",
                ".eslintrc.js",
                ".eslintrc.cjs",
                ".eslintrc.mjs",
                ".eslintrc.yml",
                ".eslintrc.yaml",
                "eslint.config.js",
                "eslint.config.cjs",
                "eslint.config.mjs",
                "eslint.config.ts",
                "biome.json",
                "biome.jsonc",
                "ruff.toml",
                ".ruff.toml",
                ".flake8",
                ".pylintrc",
                "pylintrc",
                ".golangci.yml",
                ".golangci.yaml",
                ".golangci.toml",
                "clippy.toml",
                ".clippy.toml",
                ".rubocop.yml",
                "checkstyle.xml",
                ".stylelintrc",
                ".stylelintrc.json",
                "phpcs.xml",
                ".phpcs.xml",
            ),
            *_runners(),
        ),
        what=What("key"),
        binding="file",
        note=(
            "Linter config names count on presence at any depth; the root pyproject.toml is read for "
            "[tool.ruff|pylint|flake8] and the root package.json for an eslintConfig key. The lint verb is "
            "resolved from the runner manifests."
        ),
    )


# --- tool_03 ---

_SPEC_TOOL_03 = declare("TOOL-03", "Type checker configured", "A", Severity.DEGRADER)


#: Ecosystems for which this pack knows a strict type-check configuration.
_TYPECHECK_ECOSYSTEMS: frozenset[str] = frozenset({"node", "python", "dotnet"})


def _strip_jsonc_comments(text: str) -> str:
    """Strip ``//`` and ``/* */`` comments outside string literals, as `tsconfig.json`/`jsconfig.json`
    readers (and TypeScript's own parser) do; ``json.loads`` alone rejects them as invalid JSON."""
    out: list[str] = []
    in_string = False
    escape = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i = min(i + 2, n)
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _strip_trailing_commas(text: str) -> str:
    """Drop a ``,`` that precedes a closing ``}``/``]`` (ignoring whitespace), outside string literals —
    TypeScript's own `tsconfig.json`/`jsconfig.json` reader accepts a trailing comma the stdlib does not."""
    out: list[str] = []
    in_string = False
    escape = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
            continue
        if ch == ",":
            j = i + 1
            while j < n and text[j] in " \t\r\n":
                j += 1
            if j < n and text[j] in "}]":
                i += 1
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _json_true(text: str, key: str) -> bool:
    try:
        data = json.loads(_strip_trailing_commas(_strip_jsonc_comments(text)))
    except (json.JSONDecodeError, ValueError):
        return False
    if not isinstance(data, dict):
        return False
    options = data.get("compilerOptions")
    if isinstance(options, dict) and options.get(key) is True:
        return True
    return data.get(key) is True


def _typecheck_signals(inventory, stack) -> tuple[list[str], list[str]]:
    """Return ``(strict, nonstrict)`` config evidence for the strict type-checker check."""
    strict: list[str] = []
    nonstrict: list[str] = []

    for rel, key in (("tsconfig.json", "strict"), ("jsconfig.json", "checkJs")):
        text = inventory.read(rel)
        if text is None:
            continue
        (strict if _json_true(text, key) else nonstrict).append(f"{rel}:{key}")

    for rel in ("mypy.ini", ".mypy.ini"):
        if not inventory.has(rel):
            continue
        (strict if _read_matches(inventory, rel, r"(?im)^\s*strict\s*=\s*true") else nonstrict).append(rel)

    for rel, strict_re, present_re in (
        (
            "pyproject.toml",
            r"(?ms)^\[tool\.(?:mypy|pyright)\][^\[]*?"
            r"(?:strict\s*=\s*true|typeCheckingMode\s*=\s*\"strict\")",
            r"(?m)^\[tool\.(?:mypy|pyright)\]",
        ),
        ("setup.cfg", r"(?ms)^\[mypy\][^\[]*?strict\s*=\s*true", r"(?m)^\[mypy\]"),
    ):
        if not inventory.has(rel):
            continue
        if _read_matches(inventory, rel, strict_re):
            strict.append(f"{rel} [mypy/pyright]")
        elif _read_matches(inventory, rel, present_re):
            nonstrict.append(f"{rel} [mypy/pyright]")

    pyright = inventory.read("pyrightconfig.json")
    if pyright is not None:
        if re.search(r'"typeCheckingMode"\s*:\s*"strict"', pyright) or re.search(r'"strict"\s*:', pyright):
            strict.append("pyrightconfig.json")
        else:
            nonstrict.append("pyrightconfig.json")

    for rel in inventory.match("*.csproj") + inventory.match("Directory.Build.props", "Directory.Build.targets"):
        text = inventory.read(rel)
        if not text:
            continue
        if re.search(r"<Nullable>\s*enable\s*</Nullable>", text, re.IGNORECASE):
            strict.append(f"{rel}:Nullable")
        elif "<Nullable>" in text:
            nonstrict.append(rel)
    if inventory.has("global.json"):
        nonstrict.append("global.json")

    binding = resolve_verbs(inventory, stack).get("typecheck")
    if binding and re.search(r"--strict\b", binding.command):
        strict.append(f"{binding.runner}:typecheck --strict")

    return strict, nonstrict


# ===========================================================================
# TOOL-03 — type checker configured
# ===========================================================================


def check_tool03(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    strict, nonstrict = _typecheck_signals(inventory, stack)

    if strict:
        return _outcome(spec, Verdict.PASS, f"strict config: {', '.join(sorted(set(strict)))}")

    if nonstrict:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"type checker configured but not strict: {', '.join(sorted(set(nonstrict)))}",
            [
                _finding(
                    spec,
                    "trust the type checker to catch a whole class of defects",
                    f"a type-check configuration exists but is not strict ({', '.join(sorted(set(nonstrict)))})",
                    Verdict.PARTIAL,
                    [Evidence(rel) for rel in sorted(set(nonstrict))],
                    "Turn on strict mode (tsconfig `strict: true`, mypy `strict = true`, pyright "
                    '`typeCheckingMode: "strict"`) so the checker\'s findings are trustworthy.',
                )
            ],
        )

    if set(stack.ecosystems) & _TYPECHECK_ECOSYSTEMS:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no strict type-check configuration",
            [
                _finding(
                    spec,
                    "trust the type checker to catch a whole class of defects",
                    "no strict type-check configuration is present for the detected ecosystem "
                    f"({', '.join(sorted(set(stack.ecosystems)))})",
                    Verdict.FAIL,
                    _manifest_evidence(inventory),
                    "Add a strict type-check configuration (tsconfig.json strict, mypy/pyright strict, or "
                    ".NET `<Nullable>enable</Nullable>`).",
                )
            ],
        )

    return _unknown(
        spec,
        "no recognised strict type-check configuration and no ecosystem this "
        "pack knows one for, so type-checking cannot be judged",
    )


def _reads_tool_03():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, ROOT, Reads, What, _at, _runners

    return Reads(
        where=(
            *_at(ROOT, "tsconfig.json", "jsconfig.json"),
            *_at(ANY_DEPTH, "mypy.ini", ".mypy.ini"),
            *_at(ANY_DEPTH, "pyproject.toml", "setup.cfg"),
            *_at(ROOT, "pyrightconfig.json"),
            *_at(ANY_DEPTH, "*.csproj", "Directory.Build.props", "Directory.Build.targets", "global.json"),
            *_runners(),
        ),
        what=What("key"),
        binding="file",
        note=(
            "mypy.ini, .mypy.ini, pyproject.toml and setup.cfg are kept when found at any depth but read at "
            "the root, so a nested-only copy counts as present but not strict; global.json counts on presence"
            " only. The typecheck verb is resolved from the runner manifests and must carry --strict."
        ),
    )


# --- tool_04 ---

_SPEC_TOOL_04 = declare("TOOL-04", "Dependency / security scan verb", "A", Severity.DEGRADER)


#: Dependency-audit invocations. The verb is evidence; it is never executed.
_AUDIT_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p)
    for p in (
        r"\b(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?audit\b",
        r"\bpip-audit\b",
        r"\bpip\s+audit\b",
        r"\bsafety\s+check\b",
        r"\bosv-scanner\b",
        r"\bcargo\s+audit\b",
        r"\bgovulncheck\b",
        r"\bsnyk\b",
        r"\btrivy\b",
        r"\bgrype\b",
        r"\bbundler-audit\b",
        r"\bbundle\s+audit\b",
        r"\bcomposer\s+audit\b",
        r"\baudit-ci\b",
        r"\bdotnet\s+list\s+package\b[^&|;]*--vulnerable\b",
    )
)


# ===========================================================================
# TOOL-04 — dependency / security scan verb
# ===========================================================================


def _is_audit_command(command: str) -> bool:
    return any(pattern.search(command) for pattern in _AUDIT_PATTERNS)


def _makefile_audit(inventory, command: str) -> tuple[str, str] | None:
    """The first line a root-Makefile verb's ``command`` runs that is a dependency audit (``follow_makefile``)."""
    return follow_makefile(inventory, command, _is_audit_command)


#: CI actions and templates that run a dependency audit. Matched on the ``uses:`` (or GitLab ``template:``) value.
_CI_AUDIT_ACTIONS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p)
    for p in (
        r"\buses:\s*['\"]?google/osv-scanner-action\b",
        r"\buses:\s*['\"]?actions/dependency-review-action\b",
        r"\buses:\s*['\"]?aquasecurity/trivy-action\b",
        r"\buses:\s*['\"]?snyk/actions\b",
        r"\buses:\s*['\"]?anchore/scan-action\b",
        r"\buses:\s*['\"]?pypa/gh-action-pip-audit\b",
        r"\btemplate:\s*['\"]?(?:Jobs/|Security/)?Dependency-Scanning\b",
    )
)


def _audit_in(command: str, inventory) -> bool:
    """True when ``command`` runs a dependency audit, directly or through the root Makefile."""
    return _is_audit_command(command) or _makefile_audit(inventory, command) is not None


def _ci_audit_steps(inventory) -> list[tuple[str, int, str]]:
    """``(workflow, line, what)`` for each CI line that runs a dependency audit: a scanner command, a scanner action
    or template, or a runner target whose command runs one."""
    targets: dict[str, str] = {}
    for _runner, commands in reversed(runner_commands(inventory)):
        targets.update(commands)
    hits: list[tuple[str, int, str]] = []
    for globs in CI_PROVIDERS.values():
        for rel in sorted(inventory.match(*globs)):
            for number, line in enumerate((inventory.read(rel) or "").splitlines(), start=1):
                if line.lstrip().startswith("#"):
                    continue
                if _is_audit_command(line) or any(pattern.search(line) for pattern in _CI_AUDIT_ACTIONS):
                    hits.append((rel, number, line.strip()[:120]))
                    continue
                target = runner_target(line)
                if target in targets and _audit_in(targets[target], inventory):
                    hits.append((rel, number, f"{target} ({targets[target][:80]})"))
    return hits


def _local_audit(inventory, stack) -> tuple[list[str], object]:
    """The local verbs that run a dependency audit, as summary lines, and the ``security`` binding (or ``None``)."""
    bindings = resolve_verbs(inventory, stack)
    found = [f"{verb} -> {b.command}" for verb, b in sorted(bindings.items()) if _is_audit_command(b.command)]
    if not found:
        for verb, binding in sorted(bindings.items()):
            if binding.runner != "Makefile":
                continue
            hit = _makefile_audit(inventory, binding.command)
            if hit:
                where, line = hit
                through = f" (target {where})" if where else ""
                found.append(f"{verb} -> {binding.command}; runs `{line}`{through}")
    return found, bindings.get("security")


def check_tool04(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    local, security = _local_audit(inventory, stack)
    ci_steps = _ci_audit_steps(inventory)
    ci_seen = "; ".join(f"{rel}:{line} {what}" for rel, line, what in ci_steps[:3])

    if local and ci_steps:
        return _outcome(spec, Verdict.PASS, f"{'; '.join(local)}; CI: {ci_seen}")
    if local:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"{'; '.join(local)}; CI runs no dependency audit",
            [
                _finding(
                    spec,
                    "rely on every change being checked for a known vulnerability",
                    "the dependency audit runs only when someone runs the verb; no CI step runs it",
                    Verdict.PARTIAL,
                    [
                        Evidence(rel)
                        for rel in sorted({r for globs in CI_PROVIDERS.values() for r in inventory.match(*globs)})
                    ]
                    or [Evidence(runner) for runner, _cmds in runner_commands(inventory)],
                    "Run the same verb in CI as its own job, beside the check job (it may need the network).",
                )
            ],
        )
    if ci_steps:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"CI runs a dependency audit ({ci_seen}) but no local verb does",
            [
                _finding(
                    spec,
                    "learn about a vulnerable dependency before it pushes",
                    "only CI runs a dependency audit; no local verb runs it",
                    Verdict.PARTIAL,
                    [Evidence(rel, line=line, note=what) for rel, line, what in ci_steps],
                    "Add a security verb that runs the same scanner, and have CI run that verb.",
                )
            ],
        )

    if security is not None:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"security verb on {security.runner} runs no dependency audit ({security.command})",
            [
                _finding(
                    spec,
                    "know whether a dependency carries a known vulnerability",
                    "a security verb exists but it does not run a dependency-audit check",
                    Verdict.PARTIAL,
                    [Evidence(security.runner, note=security.command)],
                    "Make the security verb run a dependency audit (npm audit, pip-audit, osv-scanner, "
                    "cargo audit, govulncheck, snyk), and run that verb in CI.",
                )
            ],
        )

    if _recognised(stack, inventory):
        return _outcome(
            spec,
            Verdict.FAIL,
            "no verb runs a dependency audit",
            [
                _finding(
                    spec,
                    "know whether a dependency carries a known vulnerability",
                    "no resolvable verb runs a dependency-audit check",
                    Verdict.FAIL,
                    [Evidence(runner) for runner, _cmds in runner_commands(inventory)],
                    "Add a dependency-audit verb (npm audit, pip-audit, osv-scanner, cargo audit, govulncheck, "
                    "snyk) and run it in CI.",
                )
            ],
        )

    return _unknown(
        spec,
        "no recognised ecosystem, runner manifest or dependency-audit verb, so a dependency scan cannot be ruled out",
    )


def _reads_tool_04():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, ROOT, Reads, What, _at, _runners

    return Reads(
        where=(
            *_runners(),
            *_at(GLOB, ".github/workflows/*.yml", ".github/workflows/*.yaml"),
            *_at(ANY_DEPTH, ".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml"),
            *_at(ROOT, ".circleci/config.yml"),
            *_at(GLOB, ".buildkite/**/*.yml"),
        ),
        what=What("phrase"),
        binding="line",
        note=(
            "A resolved verb, a root-Makefile recipe line it reaches, or one workflow line must run a "
            "dependency-audit command (npm audit, pip-audit, osv-scanner and others) or a scanner action or "
            "template. Commented workflow lines are skipped; Dependabot and Renovate do not count."
        ),
    )


# --- tool_05 ---

_SPEC_TOOL_05 = declare("TOOL-05", "Local hook chain active", "B", Severity.DEGRADER)


# ===========================================================================
# TOOL-05 — local hook chain active
# ===========================================================================

#: Git's client-side hook names. Git runs only a file of one of these names, straight in the hooks folder.
_GIT_HOOK_NAMES = frozenset(
    {
        "applypatch-msg",
        "pre-applypatch",
        "post-applypatch",
        "pre-commit",
        "pre-merge-commit",
        "prepare-commit-msg",
        "commit-msg",
        "post-commit",
        "pre-rebase",
        "post-checkout",
        "post-merge",
        "pre-push",
        "pre-auto-gc",
        "post-rewrite",
    }
)

#: A first word that runs no check: output, shell control, a test of a condition, a variable or an exit.
_NOOP_WORDS = frozenset(
    {
        "echo",
        "printf",
        "cat",
        "true",
        "false",
        ":",
        "exit",
        "return",
        "set",
        "export",
        "unset",
        "readonly",
        "local",
        "declare",
        "cd",
        "pushd",
        "popd",
        "shift",
        "wait",
        "sleep",
        "trap",
        "case",
        "esac",
        "fi",
        "done",
        "for",
        "in",
        "test",
        "[",
        "[[",
        "}",
        ")",
    }
)

#: Words that only lead a command; the next word is the command.
_PREFIX_WORDS = frozenset(
    {"if", "elif", "while", "until", "then", "else", "do", "!", "{", "(", "exec", "command", "time"}
)

#: Runners that start the tool named by the next word.
_LAUNCHERS = frozenset({"npx", "bunx", "pnpx"})

#: pre-commit hooks that check nothing in the change: the branch guard (``TOOL-07``) and pre-commit's meta hooks.
_NOOP_PRE_COMMIT_IDS = frozenset({"no-commit-to-branch", "identity", "check-hooks-apply", "check-useless-excludes"})

#: A command that reads the branch being committed to: the branch guard, which ``TOOL-07`` owns.
_TOOL05_BRANCH_READ_RE = re.compile(
    r"\bgit\s+(?:symbolic-ref\b|branch\s+--show-current\b|rev-parse\s+--abbrev-ref\s+HEAD\b)"
)

#: A shell variable assignment, with a quoted, substituted or plain value.
_ASSIGNMENT_RE = re.compile(r"""[A-Za-z_]\w*=(?:"(?:[^"\\]|\\.)*"|'[^']*'|\$\((?:[^()]|\([^()]*\))*\)|[^\s;&|])*\s*""")

#: A ``case`` pattern before its command, such as ``main|dev)``: at the start of a line, after ``in`` or after ``;;``.
#: It goes before the text is split, so its ``|`` is not read as a pipe.
_CASE_PATTERN_RE = re.compile(
    r"""(^\s*|\bin\s+|;;\s*)\(?\s*[\w.*?/"'$\-]+(?:\s*\|\s*[\w.*?/"'$\-]+)*\s*\)""", re.MULTILINE
)

#: The head of a ``case`` statement, ``case <word> in``; on one line the command of the first branch follows it.
_CASE_HEAD_RE = re.compile(r"""case\s+(?:"(?:[^"\\]|\\.)*"|'[^']*'|\S+)\s+in(?:\s+|$)""")

#: A here-document operator and its delimiter word, plain or quoted: ``<<EOF``, ``<<-'EOF'``, ``<< "END"``.
_HEREDOC_RE = re.compile(r"""<<(-?)[ \t]*(?:"([^"\n]+)"|'([^'\n]+)'|\\?([A-Za-z_][\w.-]*))""")

#: The folder that a ``core.hooksPath`` setting names.
_HOOKS_PATH_RE = re.compile(r"""core\.hooksPath(?:\s*=\s*|\s+)["']?([^\s"'`;&|)]+)""")

#: lint-staged configuration files other than a ``package.json`` key; read as present, not parsed.
_LINT_STAGED_FILES = (
    ".lintstagedrc",
    ".lintstagedrc.json",
    ".lintstagedrc.yaml",
    ".lintstagedrc.yml",
    ".lintstagedrc.mjs",
    ".lintstagedrc.cjs",
    ".lintstagedrc.js",
    "lint-staged.config.js",
    "lint-staged.config.mjs",
    "lint-staged.config.cjs",
    "lint-staged.config.ts",
)


@dataclass
class _Chain:
    """What the wired hooks hold: each check command, each file read, and each source that could not be read."""

    checks: list[tuple[str, int, str]] = field(default_factory=list)
    read: list[str] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)


def _drop_case_pattern(match: re.Match[str]) -> str:
    """Remove a ``case`` pattern but keep its newlines, so line numbers stay true."""
    return match.group(1) + "\n" * match.group(0).count("\n", len(match.group(1)))


def _numbered_segments(text: str) -> list[tuple[int, str]]:
    """Split shell text into simple commands at ``;``, ``&&``, ``||``, ``|``, ``&`` and newlines, each with the
    number of the line it starts on.

    Quotes and ``$( )`` keep their content whole, also across lines; a backslash escapes the next character and a
    backslash before a newline joins the lines; a ``#`` that starts a word starts a comment; ``>&2`` or ``&>`` is a
    redirection, not a separator; and the body of a here-document (``<<EOF`` up to the ``EOF`` line) is data, so it
    is skipped. A here-document inside ``$( )`` is not recognised.
    """
    text = _CASE_PATTERN_RE.sub(_drop_case_pattern, text)
    out: list[tuple[int, str]] = []
    buf: list[str] = []
    start = line = 1
    quote = ""
    depth = 0
    heredocs: list[str] = []

    def push(chunk: str) -> None:
        nonlocal start
        if not buf:
            start = line
        buf.append(chunk)

    def flush() -> None:
        segment = "".join(buf).strip()
        if segment:
            out.append((start, segment))
        buf.clear()

    i = 0
    while i < len(text):
        char = text[i]
        if quote:
            push(char)
            if char == "\\" and quote == '"' and i + 1 < len(text):
                push(text[i + 1])
                line += text[i + 1] == "\n"
                i += 2
                continue
            line += char == "\n"
            if char == quote:
                quote = ""
        elif char == "\\" and i + 1 < len(text):
            if text[i + 1] == "\n":
                push(" ")
                line += 1
            else:
                push(text[i : i + 2])
            i += 2
            continue
        elif char in "'\"":
            quote = char
            push(char)
        elif char == "#" and (not buf or buf[-1][-1:].isspace()):
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("$(", i):
            depth += 1
            push("$(")
            i += 2
            continue
        elif char == ")" and depth:
            depth -= 1
            push(char)
        elif depth == 0 and text.startswith("<<<", i):
            push("<<<")
            i += 3
            continue
        elif depth == 0 and (heredoc := _HEREDOC_RE.match(text, i)):
            heredocs.append(next(word for word in heredoc.groups()[1:] if word))
            push(heredoc.group(0))
            i = heredoc.end()
            continue
        elif depth == 0 and char in ";|&\n":
            redirect = char == "&" and ((buf and buf[-1][-1:] in ("<", ">")) or text.startswith("&>", i))
            if redirect:
                push(char)
            else:
                flush()
                if char == "\n":
                    line += 1
                    i += 1
                    while heredocs and i < len(text):
                        end = text.find("\n", i)
                        end = len(text) if end == -1 else end
                        if text[i:end].strip() == heredocs[0]:
                            heredocs.pop(0)
                        i = end + 1
                        line += 1
                    continue
        else:
            push(char)
            line += char == "\n"
        i += 1
    flush()
    return out


def _segments(text: str) -> list[str]:
    """The simple commands of shell text, as :func:`_numbered_segments` splits them."""
    return [segment for _, segment in _numbered_segments(text)]


def _command(segment: str) -> str:
    """The command a simple command runs, or ``""`` when it runs no check."""
    if _TOOL05_BRANCH_READ_RE.search(segment):
        return ""
    rest = segment.strip()
    while rest:
        assignment = _ASSIGNMENT_RE.match(rest)
        if assignment:
            rest = rest[assignment.end() :]
            continue
        case_head = _CASE_HEAD_RE.match(rest)
        if case_head:
            rest = rest[case_head.end() :]
            continue
        word, _, tail = rest.partition(" ")
        if word in _PREFIX_WORDS:
            rest = tail.strip()
            continue
        break
    if not rest:
        return ""
    word = rest.split()[0]
    if word in _NOOP_WORDS or re.fullmatch(r"\d*[<>]&?\d*", word):
        return ""
    if word in (".", "source") and "husky.sh" in rest:
        return ""
    return rest


def _shell_checks(text: str) -> list[tuple[int, str]]:
    """Each command of shell text that runs a check, with the number of the line it starts on."""
    return [(number, command) for number, segment in _numbered_segments(text) if (command := _command(segment))]


def _text_checks(text: str) -> list[str]:
    """Each check command in one shell text that may span lines, such as a hook-manager ``run`` value."""
    return [command for segment in _segments(text) if (command := _command(segment))]


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _scalar(lines: list[str], index: int, value: str, column: int) -> str:
    """A YAML scalar value: plain or quoted on its line, or a block (``|``, ``>``) or a plain value that continues on
    the more indented lines after it."""
    value = value.strip()
    folded = value.startswith(">")
    block = value.startswith(("|", ">"))
    if block:
        value = ""
    elif value[:1] in "'\"" and value.endswith(value[:1]) and len(value) > 1:
        return value[1:-1]
    more: list[str] = []
    for line in lines[index + 1 :]:
        if line.strip() and _indent(line) <= column:
            break
        if not block and re.match(r"^\s*[\w-]+:\s", line + " "):
            break
        more.append(line.strip())
    joiner = "\n" if block and not folded else " "
    return joiner.join(part for part in [value, *more] if part)


def _tool05_stage(lines: list[str], index: int) -> str:
    """The top-level key above line ``index``: a lefthook stage name."""
    for line in reversed(lines[: index + 1]):
        if line.strip() and not line[0].isspace() and not line.startswith("#"):
            return line.split(":", 1)[0].strip()
    return ""


def _map_keys(lines: list[str], index: int) -> list[tuple[int, str]]:
    """The keys of the YAML block map under the key on line ``index``, each with its line number.

    lefthook's ``scripts:`` map names each script file it runs (``"check.sh":``); the keys under each name
    (``runner:``) are deeper and are not keys of this map.
    """
    column = _indent(lines[index])
    child = -1
    keys: list[tuple[int, str]] = []
    for offset, other in enumerate(lines[index + 1 :], start=index + 1):
        if not other.strip() or other.lstrip().startswith("#"):
            continue
        if _indent(other) <= column:
            break
        if child < 0:
            child = _indent(other)
        key = re.match(r"""^\s*(?:"([^"]+)"|'([^']+)'|([^\s"'#:-][^:#]*?))\s*:(?:\s|$)""", other)
        if _indent(other) == child and key:
            keys.append((offset + 1, next(word for word in key.groups() if word)))
    return keys


def _lefthook_checks(text: str, rel: str, chain: _Chain, lint_staged: bool) -> None:
    lines = text.splitlines()
    before = len(chain.checks)
    for index, line in enumerate(lines):
        if re.match(r"^\s+scripts:\s*(?:#.*)?$", line) and _tool05_stage(lines, index) in _GIT_HOOK_NAMES:
            for number, name in _map_keys(lines, index):
                chain.checks.append((rel, number, f"script {name}"))
            continue
        match = re.match(r"^(\s*)(?:-\s+)?(run|script):\s*(.*)$", line)
        if not match or _tool05_stage(lines, index) not in _GIT_HOOK_NAMES:
            continue
        if match.group(2) == "script":
            chain.checks.append((rel, index + 1, f"script {match.group(3).strip()}"))
            continue
        value = _scalar(lines, index, match.group(3), _indent(line))
        for command in _text_checks(value):
            if lint_staged or not _runs_lint_staged(command):
                chain.checks.append((rel, index + 1, command))
                break
    if len(chain.checks) == before and re.search(r"^(?:extends|remotes):", text, re.MULTILINE):
        chain.unread.append(f"{rel} (extends or remotes)")


def _items(lines: list[str]) -> list[dict[str, tuple[str, int, int]]]:
    """The items of a YAML block list: for each ``- key: value`` line, its keys -> (value, line index, column)."""
    items: list[dict[str, tuple[str, int, int]]] = []
    for index, line in enumerate(lines):
        match = re.match(r"^(\s*)-\s+([\w-]+):\s*(.*)$", line)
        if not match:
            continue
        column = match.start(2)
        keys = {match.group(2): (match.group(3), index, column)}
        for offset, other in enumerate(lines[index + 1 :], start=index + 1):
            if not other.strip() or other.lstrip().startswith("#"):
                continue
            if _indent(other) < column:
                break
            key = re.match(r"^\s*([\w-]+):\s*(.*)$", other)
            if _indent(other) == column and key:
                keys.setdefault(key.group(1), (key.group(2), offset, column))
        items.append(keys)
    return items


def _pre_commit_checks(text: str, rel: str, chain: _Chain, lint_staged: bool) -> None:
    lines = [line if not line.lstrip().startswith("#") else "" for line in text.splitlines()]
    for keys in _items(lines):
        if "id" not in keys:
            continue
        hook_id, index, column = keys["id"]
        hook_id = hook_id.strip().strip("'\"")
        stages = keys.get("stages", ("", 0, 0))[0]
        if hook_id in _NOOP_PRE_COMMIT_IDS or re.fullmatch(r"\[\s*['\"]?manual['\"]?\s*\]", stages.strip()):
            continue
        if "entry" in keys:
            value, line_index, _ = keys["entry"]
            commands = [
                command
                for command in _text_checks(_scalar(lines, line_index, value, column))
                if lint_staged or not _runs_lint_staged(command)
            ]
            if not commands:
                continue
        chain.checks.append((rel, index + 1, hook_id))
        return


def _runs_lint_staged(command: str) -> bool:
    words = command.split()
    while words and (words[0] in _LAUNCHERS or words[0].startswith("-") or words[0] in ("npm", "pnpm", "yarn", "exec")):
        words = words[1:]
    return bool(words) and words[0] == "lint-staged"


def _lint_staged_runs_a_check(inventory) -> bool:
    """Whether a lint-staged configuration runs a command that counts as a check.

    A ``"lint-staged"`` key in any ``package.json`` is read; a dedicated configuration file counts on presence,
    because its form (YAML or JavaScript) is not parsed.
    """
    if inventory.match(*_LINT_STAGED_FILES):
        return True
    for rel in inventory.match("package.json"):
        try:
            data = json.loads(inventory.read(rel) or "")
        except ValueError:
            continue
        config = data.get("lint-staged") if isinstance(data, dict) else None
        if not isinstance(config, dict):
            continue
        for commands in config.values():
            for command in commands if isinstance(commands, list) else [commands]:
                if isinstance(command, str) and _text_checks(command):
                    return True
    return False


def _hook_file_checks(inventory, rel: str, chain: _Chain, lint_staged: bool) -> None:
    text = inventory.read(rel)
    if text is None:
        chain.unread.append(rel)
        return
    chain.read.append(rel)
    for number, command in _shell_checks(text):
        if lint_staged or not _runs_lint_staged(command):
            chain.checks.append((rel, number, command))
            return


def _hook_files(inventory, folder: str) -> list[str]:
    folder = folder.strip("/")
    return sorted(
        entry.rel
        for entry in inventory.files
        if entry.rel.rsplit("/", 1)[0] == folder and entry.rel.rsplit("/", 1)[-1] in _GIT_HOOK_NAMES
    )


def _wired_chain(inventory) -> _Chain:
    """Read every wired source of the hook chain for the commands it runs."""
    chain = _Chain()
    lint_staged = _lint_staged_runs_a_check(inventory)
    for entry in inventory.files:
        name = entry.rel.rsplit("/", 1)[-1]
        if name not in _WIRED_HOOK_FILES:
            continue
        text = inventory.read(entry.rel)
        if text is None:
            chain.unread.append(entry.rel)
            continue
        chain.read.append(entry.rel)
        if name == ".pre-commit-config.yaml":
            _pre_commit_checks(text, entry.rel, chain, lint_staged)
        else:
            _lefthook_checks(text, entry.rel, chain, lint_staged)

    hits = inventory.grep(r"core\.hooksPath", kinds=(Kind.MANIFEST, Kind.CONFIG, Kind.SCRIPT, Kind.CI, Kind.BUILD))
    for rel, line, text in hits:
        match = _HOOKS_PATH_RE.search(text)
        folder = match.group(1).removeprefix("./") if match else ""
        if not folder or "$" in folder or folder.startswith("-"):
            chain.unread.append(f"{rel}:{line} core.hooksPath")
            continue
        for hook in _hook_files(inventory, folder):
            _hook_file_checks(inventory, hook, chain, lint_staged)

    if _husky_referenced(inventory):
        for hook in _hook_files(inventory, ".husky"):
            _hook_file_checks(inventory, hook, chain, lint_staged)
    return chain


def check_tool05(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    wired, configured = _hook_wiring(inventory)

    if wired:
        sources = ", ".join(sorted(set(wired)))
        chain = _wired_chain(inventory)
        if chain.checks:
            return _outcome(spec, Verdict.PASS, f"wired: {sources}")
        if chain.unread:
            return _unknown(
                spec,
                f"wired: {sources}, but what it runs cannot be read ({', '.join(sorted(set(chain.unread)))})",
            )
        read = sorted(set(chain.read))
        return _outcome(
            spec,
            Verdict.FAIL,
            f"wired: {sources}, but no hook runs a check",
            [
                _finding(
                    spec,
                    "rely on local hooks to check a change before it is committed",
                    f"the wired hook chain ({sources}) runs no check: its hooks are empty, or only print, exit or "
                    "read the branch",
                    Verdict.FAIL,
                    [Evidence(rel) for rel in read] or [Evidence(rel.split(" ")[0]) for rel in sorted(set(wired))],
                    "Make the hooks run real checks: a format or lint step on the staged files, a secret scan, and "
                    "a commit-message check in `commit-msg` (for example lint-staged running the linter and "
                    "secretlint, and commitlint).",
                )
            ],
        )

    if configured:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"hooks present but not wired: {', '.join(sorted(set(configured)))}",
            [
                _finding(
                    spec,
                    "rely on local hooks to run before a commit",
                    f"a hook manager is present but not wired ({', '.join(sorted(set(configured)))})",
                    Verdict.PARTIAL,
                    [Evidence(rel.split(" ")[0]) for rel in sorted(set(configured))],
                    "Wire the hooks: set `core.hooksPath`, add a `prepare`/install script, or commit a "
                    "`.pre-commit-config.yaml`.",
                )
            ],
        )

    if stack.ecosystems:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no hook chain configured",
            [
                _finding(
                    spec,
                    "rely on local hooks to run before a commit",
                    "no hook manager is configured",
                    Verdict.FAIL,
                    _manifest_evidence(inventory),
                    "Adopt a hook manager (pre-commit, lefthook, husky) and wire it so checks run before a "
                    "commit rather than only in CI.",
                )
            ],
        )

    return _unknown(spec, "no recognised ecosystem and no hook configuration, so a hook chain cannot be ruled out")


def _reads_tool_05():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, Reads, What, _at, _runners

    return Reads(
        where=(
            *_at(ANY_DEPTH, ".pre-commit-config.yaml", "lefthook.yml", "lefthook.yaml"),
            *_at(GLOB, ".githooks/*", ".husky/*", "**"),
            *_at(ANY_DEPTH, "package.json", *_LINT_STAGED_FILES),
            *_runners(),
        ),
        what=What("exists"),
        binding="file",
        note=(
            "A hook-manager file at any depth, or core.hooksPath in any manifest, config, script, CI or build"
            " file (glob **), is wired; .husky/ is wired only when a root package.json script names husky. "
            "A wired chain passes only when a hook runs a check: a pre-commit hook other than"
            " no-commit-to-branch and the meta hooks, a lefthook run or script or a name under scripts in a git"
            " hook stage, or a command of a hook file straight in the core.hooksPath folder or .husky/."
            " Printing (a here-document body included), a variable, an exit, a test, husky's helper and a branch"
            " read are no check; lint-staged counts only when a"
            " lint-staged file exists or a package.json lint-staged command counts. "
            "With no hook chain, the FAIL cites the runner manifests that the runner resolver finds."
        ),
    )


# --- tool_06 ---

_SPEC_TOOL_06 = declare("TOOL-06", "Commit convention enforced", "A", Severity.COSMETIC)


#: Commit-message convention configuration filenames.
_COMMITLINT_CONFIG_NAMES: tuple[str, ...] = (
    "commitlint.config.js",
    "commitlint.config.cjs",
    "commitlint.config.mjs",
    "commitlint.config.ts",
    ".commitlintrc",
    ".commitlintrc.json",
    ".commitlintrc.js",
    ".commitlintrc.cjs",
    ".commitlintrc.yml",
    ".commitlintrc.yaml",
    ".commitlintrc.toml",
)

#: TOOL-06: a CI line that checks commit messages or the pull-request title, by tool. ``@commitlint/cli`` (an
#: install) is not a run; ``wagoid/commitlint-github-action`` is.
_CI_COMMIT_TOOLS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(pattern))
    for name, pattern in (
        ("commitlint", r"(?<!@)\bcommitlint\b(?!/)"),
        ("commitizen", r"\b(?:cz|commitizen)\s+check\b"),
        ("gitlint", r"\bgitlint\b"),
        ("pre-commit commit-msg stage", r"\bpre-commit\s+run\b.*--hook-stage[=\s]+commit-msg\b"),
        ("lefthook commit-msg", r"\blefthook\s+run\s+commit-msg\b"),
        ("pull-request title check", r"\baction-semantic-pull-request\b"),
    )
)

#: TOOL-06: a token in a `commit-msg` stage that may name a repository script.
_PATH_TOKEN_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_./-]*")
_SCRIPT_SUFFIXES: tuple[str, ...] = (".py", ".sh", ".bash", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl", ".ps1")


def _commit_rule(inventory) -> list[str]:
    found = _present(inventory, _COMMITLINT_CONFIG_NAMES)
    if _read_matches(inventory, "package.json", r'"commitlint"\s*:'):
        found.append("package.json commitlint")
    for rel in (".husky/commit-msg", ".githooks/commit-msg"):
        if inventory.has(rel):
            found.append(rel)
    for rel in (".pre-commit-config.yaml", "lefthook.yml", "lefthook.yaml"):
        if _read_matches(inventory, rel, r"(?i)commit-msg|commitlint|conventional"):
            found.append(f"{rel}:commit-msg")
    return found


# ===========================================================================
# TOOL-06 — commit convention enforced
# ===========================================================================


def _commit_msg_text(inventory) -> list[str]:
    """The lines of every local `commit-msg` stage: the hook files, lefthook's `commit-msg:` block, and each
    pre-commit hook item whose text names the `commit-msg` stage."""
    lines: list[str] = []
    for rel in (".husky/commit-msg", ".githooks/commit-msg"):
        lines.extend((inventory.read(rel) or "").splitlines())
    for rel in ("lefthook.yml", "lefthook.yaml"):
        inside = False
        for line in (inventory.read(rel) or "").splitlines():
            if line and not line[0].isspace() and not line.startswith("#"):
                inside = line.split(":", 1)[0].strip().strip("'\"") == "commit-msg"
                continue
            if inside:
                lines.append(line)
    item: list[str] = []
    for line in [*(inventory.read(".pre-commit-config.yaml") or "").splitlines(), "- id: <end>"]:
        if re.match(r"^\s*-\s+(?:id|repo)\s*:", line):
            if any("commit-msg" in text for text in item):
                lines.extend(item)
            item = []
        item.append(line)
    return lines


def _commit_msg_scripts(inventory) -> list[str]:
    """Repository scripts a local `commit-msg` stage runs, by path, so CI can be seen to run the same rule."""
    paths = set(inventory.paths())
    scripts: set[str] = set()
    for line in _commit_msg_text(inventory):
        for token in _PATH_TOKEN_RE.findall(line):
            rel = token.removeprefix("./")
            if rel in paths and rel.endswith(_SCRIPT_SUFFIXES):
                scripts.add(rel)
    return sorted(scripts)


def _commit_rule_in(text: str, scripts: list[str]) -> str | None:
    """What in ``text`` checks commit messages: a known tool, or a script the local stage runs."""
    for name, pattern in _CI_COMMIT_TOOLS:
        if pattern.search(text):
            return name
    for rel in scripts:
        if re.search(r"(?<![\w/.-])(?:\./)?" + re.escape(rel) + r"(?![\w/-])", text):
            return rel
    return None


def _ci_commit_steps(inventory, scripts: list[str]) -> list[tuple[str, int, str]]:
    """``(workflow, line, what)`` for each workflow line that checks commit messages or the pull-request title,
    directly or through a runner target (``make commit-lint``, ``npm run commitlint``)."""
    targets: dict[str, str] = {}
    for _runner, commands in reversed(runner_commands(inventory)):
        targets.update(commands)
    hits: list[tuple[str, int, str]] = []
    for globs in CI_PROVIDERS.values():
        for rel in sorted(inventory.match(*globs)):
            for number, line in enumerate((inventory.read(rel) or "").splitlines(), start=1):
                if line.lstrip().startswith("#"):
                    continue
                what = _commit_rule_in(line, scripts)
                target = runner_target(line)
                if what is None and target in targets:
                    via = _commit_rule_in(targets[target], scripts)
                    what = f"{target} ({via})" if via else None
                if what:
                    hits.append((rel, number, what))
    return hits


def check_tool06(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    rules = sorted(set(_commit_rule(inventory)))
    ci_steps = _ci_commit_steps(inventory, _commit_msg_scripts(inventory))
    ci_seen = ", ".join(sorted({f"{what} ({rel})" for rel, _line, what in ci_steps}))
    detail = f"local: {', '.join(rules) or 'none'}; CI: {ci_seen or 'none'}"

    if rules and ci_steps:
        return _outcome(spec, Verdict.PASS, detail)
    if rules:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            detail,
            [
                _finding(
                    spec,
                    "rely on every commit following the convention",
                    "the commit-message rule runs only in a local hook, which `--no-verify` or a missing install "
                    "skips, and no CI step checks it",
                    Verdict.PARTIAL,
                    [Evidence(rel.split(" ")[0].split(":")[0]) for rel in rules],
                    "Run the same commit-message rule in CI over the commits a pull request adds (or check the "
                    "pull-request title when the repository squash-merges).",
                )
            ],
        )
    if ci_steps:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            detail,
            [
                _finding(
                    spec,
                    "learn that a commit message breaks the convention before it pushes",
                    "the commit-message rule runs only in CI; no local `commit-msg` stage runs it",
                    Verdict.PARTIAL,
                    [Evidence(rel, line=line, note=what) for rel, line, what in ci_steps],
                    "Run the same rule in a local `commit-msg` hook, with the type list CI uses.",
                )
            ],
        )

    wired, configured = _hook_wiring(inventory)
    if stack.ecosystems or wired or configured:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no commit-message rule",
            [
                _finding(
                    spec,
                    "rely on a consistent commit-message convention",
                    "no commitlint config, commit-msg hook, equivalent stage or CI step exists",
                    Verdict.FAIL,
                    _manifest_evidence(inventory),
                    "Add a commit-message rule to a commit-msg hook and run the same rule in CI.",
                )
            ],
        )

    return _unknown(spec, "no recognised ecosystem and no hook configuration, so a commit convention cannot be judged")


def _reads_tool_06():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, ROOT, Reads, What, _at, _runners

    return Reads(
        where=(
            *_at(
                ANY_DEPTH,
                "commitlint.config.js",
                "commitlint.config.cjs",
                "commitlint.config.mjs",
                "commitlint.config.ts",
                ".commitlintrc",
                ".commitlintrc.json",
                ".commitlintrc.js",
                ".commitlintrc.cjs",
                ".commitlintrc.yml",
                ".commitlintrc.yaml",
                ".commitlintrc.toml",
            ),
            *_at(
                ANY_DEPTH,
                ".husky/commit-msg",
                ".githooks/commit-msg",
                ".pre-commit-config.yaml",
                "lefthook.yml",
                "lefthook.yaml",
            ),
            *_at(GLOB, ".github/workflows/*.yml", ".github/workflows/*.yaml"),
            *_at(ANY_DEPTH, ".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml"),
            *_at(ROOT, ".circleci/config.yml"),
            *_at(GLOB, ".buildkite/**/*.yml"),
            *_runners(),
            *_at(GLOB, ".githooks/*", ".husky/*", "**"),
        ),
        what=What("phrase"),
        binding="line",
        note=(
            "Local: commitlint config names at any depth, a commitlint key in the root package.json, a "
            "commit-msg hook file (presence matched at any depth), or commit-msg/commitlint/conventional in "
            "the root hook-manager files. CI: one workflow line runs a commit-message tool, a pull-request "
            "title action, a script the local commit-msg stage names, or a runner target that does. The FAIL "
            "path reads the hook wiring as TOOL-05 does: hook-manager files, .githooks/, .husky/, core.hooksPath."
        ),
    )


# --- tool_07 ---

_SPEC_TOOL_07 = declare("TOOL-07", "Local guard against commits to a protected branch", "B", Severity.COSMETIC)


# ===========================================================================
# TOOL-07 — local guard against commits to a protected branch
# ===========================================================================

#: A hook command that reads the branch being committed to.
_BRANCH_READ_RE = re.compile(
    r"git\s+(?:symbolic-ref\b[^\n]*\bHEAD\b|branch\s+--show-current\b|rev-parse\s+--abbrev-ref\s+HEAD\b)"
)

#: Hook scripts by name: ``.husky/``, ``.githooks/`` or any ``core.hooksPath`` directory. A commit-msg hook also
#: stops the commit, so either stage counts; ``pre-push`` does not.
_GUARD_HOOK_NAMES = frozenset({"pre-commit", "commit-msg"})

#: pre-commit-hooks' ``no-commit-to-branch`` protects these when it is given no ``--branch`` argument, with or
#: without ``--pattern`` (``args.branch or ('master', 'main')`` in its source, checked at v6.0.0).
_NO_COMMIT_DEFAULTS = ("main", "master")

#: A command that ends the hook with a non-zero status, so the commit stops: ``exit 1`` (any 1 to 255),
#: ``process.exit(1)`` or ``sys.exit(1)`` in a script hook, or a bare ``false`` as a command.
_NONZERO_EXIT_RE = re.compile(
    r"\bexit\s+[1-9]|\bexit\s*\(\s*[1-9]|(?:^|[;&|{(]|\bthen|\belse|\bdo)\s*false\s*(?:$|[;&|})])", re.MULTILINE
)

_ARG_SEP = r"[\s,='\"\-]+"
_BRANCH_ARG_RE = re.compile(r"(?:--branch|\B-b)" + _ARG_SEP + r"([A-Za-z0-9_][\w./-]*)")
_PATTERN_ARG_RE = re.compile(r"(?:--pattern|\B-p)" + _ARG_SEP + r"([^\s,'\"\]]+)")


class _Guard:
    """One guard: where it is, whether its hook chain is wired, and which branches it names."""

    def __init__(
        self, rel: str, line: int, wired: bool, text: str, patterns: tuple[str, ...] = (), *, exits: bool = True
    ) -> None:
        self.rel = rel
        self.line = line
        self.wired = wired
        self.text = text
        self.patterns = patterns
        self.exits = exits

    def covers(self, branch: str) -> bool:
        for pattern in self.patterns:
            try:
                if re.match(pattern, branch):
                    return True
            except re.error:
                continue
        return re.search(rf"(?<![\w/.-]){re.escape(branch)}(?![\w/.-])", self.text) is not None


def _block(lines: list[str], start: int) -> str:
    """Line ``start`` and the lines after it indented at least as deep: the command a branch read belongs to."""
    depth = len(lines[start]) - len(lines[start].lstrip())
    out = [lines[start]]
    for line in lines[start + 1 :]:
        if line.strip() and len(line) - len(line.lstrip()) < depth:
            break
        out.append(line)
    return "\n".join(out)


def _pre_commit_guards(text: str, rel: str) -> list[_Guard]:
    guards: list[_Guard] = []
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if re.match(r"^\s*-?\s*id:\s*['\"]?no-commit-to-branch\b", line):
            block = _block(lines, index)
            branches = _BRANCH_ARG_RE.findall(block)
            patterns = tuple(_PATTERN_ARG_RE.findall(block))
            if not branches:
                branches = list(_NO_COMMIT_DEFAULTS)
            guards.append(_Guard(rel, index + 1, True, " ".join(branches), patterns))
    return guards


def _stage(lines: list[str], index: int) -> str:
    """The top-level key above line ``index``: a lefthook stage name."""
    for line in reversed(lines[: index + 1]):
        if line.strip() and not line[0].isspace() and not line.startswith("#"):
            return line.split(":", 1)[0].strip()
    return ""


def _branch_read_guards(text: str, rel: str, wired: bool, *, whole_file: bool, staged: bool = False) -> list[_Guard]:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.lstrip().startswith("#") or not _BRANCH_READ_RE.search(line):
            continue
        if staged and _stage(lines, index) not in _GUARD_HOOK_NAMES:
            continue
        guard_text = text if whole_file else _block(lines, index)
        uncommented = "\n".join(line for line in guard_text.splitlines() if not line.lstrip().startswith("#"))
        return [_Guard(rel, index + 1, wired, guard_text, exits=bool(_NONZERO_EXIT_RE.search(uncommented)))]
    return []


def _local_guards(inventory) -> list[_Guard]:
    hooks_path = bool(
        inventory.grep(r"core\.hooksPath", kinds=(Kind.MANIFEST, Kind.CONFIG, Kind.SCRIPT, Kind.CI, Kind.BUILD))
    )
    guards: list[_Guard] = []
    for rel in _present(inventory, _WIRED_HOOK_FILES):
        text = inventory.read(rel) or ""
        if rel == ".pre-commit-config.yaml":
            guards.extend(_pre_commit_guards(text, rel))
        guards.extend(_branch_read_guards(text, rel, True, whole_file=False, staged=rel.startswith("lefthook")))
    for entry in inventory.files:
        name = entry.rel.rsplit("/", 1)[-1]
        if name not in _GUARD_HOOK_NAMES or entry.rel.startswith(".git/"):
            continue
        wired = _husky_referenced(inventory) if entry.rel.startswith(".husky/") else hooks_path
        guards.extend(_branch_read_guards(inventory.read(entry.rel) or "", entry.rel, wired, whole_file=True))
    return sorted(guards, key=lambda guard: (guard.rel, guard.line))


def check_tool07(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    guards = _local_guards(inventory)
    protected = declared_branch_rules(inventory).literal_branches
    if not guards:
        wired, configured = _hook_wiring(inventory)
        if not wired and not configured:
            return _unknown(spec, "no hook chain to hold a branch guard; TOOL-05 owns that finding")
        hooks = ", ".join(sorted(set(wired + configured)))
        return _outcome(
            spec,
            Verdict.FAIL,
            f"hooks present ({hooks}) but none refuses a commit on a protected branch",
            [
                _finding(
                    spec,
                    "learn it is on a protected branch before it commits",
                    "no local hook reads the current branch or runs no-commit-to-branch",
                    Verdict.FAIL,
                    [Evidence(rel.split(" ")[0]) for rel in sorted(set(wired + configured))],
                    "Add a pre-commit guard that refuses a commit on the protected branches: pre-commit's "
                    "no-commit-to-branch, or a hook command that reads `git branch --show-current` and exits 1.",
                )
            ],
        )

    wired_guards = [guard for guard in guards if guard.wired]
    where = ", ".join(f"{guard.rel}:{guard.line}" for guard in (wired_guards or guards))
    if not wired_guards:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"branch guard at {where}, but its hook chain is not wired",
            [
                _finding(
                    spec,
                    "rely on the branch guard to run before a commit",
                    f"the guard at {where} is in a hook directory nothing installs",
                    Verdict.PARTIAL,
                    [Evidence(guard.rel, line=guard.line) for guard in guards],
                    "Wire the hook chain (TOOL-05) so the guard runs.",
                )
            ],
        )

    stopping = [guard for guard in wired_guards if guard.exits]
    if not stopping:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"branch guard at {where} reads the branch but never exits non-zero",
            [
                _finding(
                    spec,
                    "rely on the branch guard to stop a commit on a protected branch",
                    f"the guard at {where} reads the branch but has no non-zero exit, so the commit goes ahead",
                    Verdict.PARTIAL,
                    [Evidence(guard.rel, line=guard.line) for guard in wired_guards],
                    "End the guard with `exit 1` when the branch is protected, so the hook stops the commit.",
                )
            ],
        )
    where = ", ".join(f"{guard.rel}:{guard.line}" for guard in stopping)
    missing = [branch for branch in protected if not any(guard.covers(branch) for guard in stopping)]
    if missing:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"branch guard at {where} does not name {', '.join(missing)}, which the declared rules protect",
            [
                _finding(
                    spec,
                    f"learn before a commit that {', '.join(missing)} is protected",
                    f"the guard at {where} does not name {', '.join(missing)}",
                    Verdict.PARTIAL,
                    [Evidence(guard.rel, line=guard.line) for guard in stopping],
                    f"Add {', '.join(missing)} to the guard's branch list.",
                )
            ],
        )
    named = f"; names {', '.join(protected)}" if protected else ""
    return _outcome(spec, Verdict.PASS, f"branch guard at {where}{named}")


def _reads_tool_07():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(ROOT, ".pre-commit-config.yaml", "lefthook.yml", "lefthook.yaml"),
            *_at(ANY_DEPTH, "pre-commit", "commit-msg"),
            *_at(GLOB, ".githooks/*", ".husky/*", "**"),
            *_at(ROOT, "package.json"),
            *_at(GLOB, ".github/rulesets/**/*.json"),
            *_at(ROOT, ".github/settings.yml"),
            *_at(ANY_DEPTH, "*.tf"),
        ),
        what=What("phrase"),
        binding="line",
        note=(
            "The branch read (git symbolic-ref HEAD, git branch --show-current, git rev-parse --abbrev-ref "
            "HEAD) is one line, and its non-zero exit must be in the same indented block of a hook-manager "
            "file or anywhere in a pre-commit or commit-msg script outside .git/. The hook-manager files are "
            "found at any depth but read at the root; core.hooksPath is grepped in every manifest, config, "
            "script, CI and build file (glob **)."
        ),
    )


#: Pack checks, in catalogue order. The registry assembles every family's SPECS into the catalogue.
SPECS: tuple[CheckSpec, ...] = (
    _SPEC_TOOL_01,
    _SPEC_TOOL_02,
    _SPEC_TOOL_03,
    _SPEC_TOOL_04,
    _SPEC_TOOL_05,
    _SPEC_TOOL_06,
    _SPEC_TOOL_07,
)

IMPLEMENTATIONS = {
    "TOOL-01": check_tool01,
    "TOOL-02": check_tool02,
    "TOOL-03": check_tool03,
    "TOOL-04": check_tool04,
    "TOOL-05": check_tool05,
    "TOOL-06": check_tool06,
    "TOOL-07": check_tool07,
}

READS = {
    "TOOL-01": _reads_tool_01,
    "TOOL-02": _reads_tool_02,
    "TOOL-03": _reads_tool_03,
    "TOOL-04": _reads_tool_04,
    "TOOL-05": _reads_tool_05,
    "TOOL-06": _reads_tool_06,
    "TOOL-07": _reads_tool_07,
}
