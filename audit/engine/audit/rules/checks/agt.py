# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`AGT` pack — agent governance.

Implemented here: `AGT-01` (canonical instruction file), `AGT-02` (component coverage),
`AGT-03` (documentation contract), `AGT-04` (definition of done), `AGT-05` (seven verbs named),
`AGT-06` (architectural boundaries), `AGT-07` (prohibitions), `AGT-08` (competing files + reach
matrix), `AGT-09` (branch and release boundary), `AGT-10` (indirection), `AGT-12` (communication rules) and
`AGT-13` (coding conventions). `AGT-11` is judged by an agent and has no engine rule.

`AGT-13` does not read the entry instruction file alone: it finds a conventions file by name at the root or under
`docs/` or `.github/`, and a conventions section in `AGENTS.md` or `CONTRIBUTING.md`. With neither it is `FAIL`,
not `UNKNOWN`: no other check owns that absence.

`AGT-09` also compares the instruction file with the branch rules declared as code
(`_common.declared_branch_rules`, the list `HYG-11` and `TOOL-07` read): a branch a rule protects by its literal
name and that the file does not name is `PARTIAL`. `~DEFAULT_BRANCH`, `~ALL` and glob patterns name no branch, so
they are skipped.

`AGT-05` resolves its verbs through `CMD-01`'s resolver (`_common.resolve_verbs`) so the two checks
can never disagree: it is a `PASS` only when the entry instruction file names every framework verb
**and** those verbs resolve on a runner. Names without resolution is `PARTIAL`; neither is `FAIL`.
With no runner and no named verbs it degrades to `UNKNOWN`, deferring to `AGT-01` and `CMD-01`.

The content-contract checks (`03`, `04`, `06`, `07`, `09`, `12`) read the entry instruction file — the
canonical `AGENTS.md`, falling back to `CLAUDE.md` when the canonical file is absent. When no
instruction file exists they report `UNKNOWN`, not `FAIL`: the absence is already `AGT-01`'s finding
and piling on adds noise without adding information.

Anchor: Phased-Approach.md § Phase 1: Agentic Bootstrap.
"""

from __future__ import annotations

from audit.rules.spec import CheckSpec
import re
from audit.evaluate import CheckOutcome
from audit.findings import Verdict
from audit import globs
from audit.scan import Inventory
from audit.rules import variants as V
from audit.findings import Evidence, Finding, Severity, statement
from audit.rules.spec import declare
from audit.rules.payloads import Ratio
from audit.rules.checks._common import entry_instruction_file
from audit.rules.checks._common import resolve_verbs, runner_commands
from audit.stack import FORMAT_CHECK_ALIASES, VERBS
from audit.rules.payloads import VerbEntry, VerbSurface
from audit.rules.checks._common import PROHIBITION_LINE_RE, prohibitions_section
from audit.rules.payloads import HarnessMatrix
from audit.rules.checks._common import declared_branch_rules
import json
import fnmatch

# --- shared helpers ---


#: All basenames that could be an instruction file in any folder, derived from the variant table: the canonical file,
#: the aliases, the overrides and each harness path with no folder and no wildcard.
def _instruction_basenames() -> set[str]:
    names: set[str] = set(V.CANONICAL_PATHS) | set(V.NON_CANONICAL_ALIASES) | set(V.OVERRIDE_PATHS)
    for harness in V.HARNESSES:
        for pattern in harness.paths:
            if "*" not in pattern and "/" not in pattern:
                names.add(pattern)
    return names


INSTRUCTION_BASENAMES = _instruction_basenames()


#: Harness paths with a folder and no wildcard (`.github/copilot-instructions.md`). The table's paths are relative to
#: the repository root, so each one is matched as the whole path from the root; a base name holds no folder.
def _instruction_fixed_paths() -> set[str]:
    return {pattern for harness in V.HARNESSES for pattern in harness.paths if "*" not in pattern and "/" in pattern}


INSTRUCTION_FIXED_PATHS = _instruction_fixed_paths()


#: Basenames and fixed paths that only config-gated harnesses claim, with the config files that would load them.
#: Without one of those configs the file is an ordinary document: a `CONVENTIONS.md` with no `.aider.conf.yml` is a
#: style guide.
def _config_gated_names() -> dict[str, tuple[str, ...]]:
    gated: dict[str, tuple[str, ...]] = {}
    for name in INSTRUCTION_BASENAMES | INSTRUCTION_FIXED_PATHS:
        owners = [h for h in V.HARNESSES if name in h.paths]
        claimed_elsewhere = name in V.CANONICAL_PATHS or name in V.NON_CANONICAL_ALIASES or name in V.OVERRIDE_PATHS
        if owners and not claimed_elsewhere and all(h.paths_need_config for h in owners):
            gated[name] = tuple(sorted({c for h in owners for c in h.config}))
    return gated


CONFIG_GATED_NAMES = _config_gated_names()


def is_non_instruction(rel: str) -> bool:
    return any(globs.glob_match(glob, rel, fold_case=True) for glob, _why in V.NON_INSTRUCTION_GLOBS)


def instruction_paths(inv: Inventory) -> set[str]:
    """Every path in the target that is plausibly an agent-instruction file.

    Excludes skill definitions, run state and harness config, which is what keeps this check from
    failing on every repository that happens to contain a `.opencode/` directory.
    """
    found: set[str] = set()
    for rel in inv.paths():
        if is_non_instruction(rel):
            continue
        base = rel.rsplit("/", 1)[-1]
        name = rel if rel in INSTRUCTION_FIXED_PATHS else base if base in INSTRUCTION_BASENAMES else None
        if name is not None:
            configs = CONFIG_GATED_NAMES.get(name)
            if configs is None or any(inv.has(config) for config in configs):
                found.add(rel)
            continue
        # A glob from the root, folder by folder: `**/` also matches no folder, so a file straight in a rules
        # folder (`.cursor/rules/a.mdc`) counts, as in `variants._matches`.
        for harness in V.HARNESSES:
            for pattern in harness.paths:
                if "*" in pattern and globs.glob_match(pattern, rel, fold_case=True):
                    found.add(rel)
    return found


def _rule_line_count(text: str) -> int:
    """Count lines that look like rules rather than headings, blanks or prose-only links."""
    count = 0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith(">"):
            continue
        if stripped.startswith("|") and set(stripped) <= set("|-: "):
            continue
        count += 1
    return count


# ---------------------------------------------------------------------------
# Shared readers for the content-contract checks (AGT-03, 04, 06, 07, 09)
# ---------------------------------------------------------------------------


def _unknown(spec, reason: str) -> CheckOutcome:
    return CheckOutcome(
        spec.id, spec.title, spec.tier, spec.severity, spec.phase, Verdict.UNKNOWN, spec.status, summary=reason
    )


def _first_line(text: str, pattern: re.Pattern) -> int | None:
    for no, line in enumerate(text.splitlines(), start=1):
        if pattern.search(line):
            return no
    return None


_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
_MD_FENCE_RE = re.compile(r"^\s*(?:```|~~~)")

# --- agt_01 ---

_SPEC_AGT_01 = declare("AGT-01", "Instruction file present, canonical, and non-trivial", "A", Severity.BLOCKER)


#: An instruction file below this size, or matching a stub marker, is present but not governance.
MIN_INSTRUCTION_CHARS = 400
#: Phrases that mark an unfilled template wherever they stand.
STUB_PHRASES = ("lorem ipsum", "<describe", "coming soon", "fill this in")

#: A word stands as a marker when it opens a line (after the punctuation that a list, a heading, a quote or a comment
#: puts there, a list number included) and ends it or is followed by a colon, a dash or a closing bracket, or when it
#: sits in brackets. In a sentence it is an ordinary word: "never commit placeholder values", "leave no TODO in a commit".
_STUB_WORD_RES = (
    re.compile(
        r"^[\s>*#\-\u2022\[(<!/\d.)]*(todo|tbd|placeholder)\b\s*(?:[:\-\u2013\u2014\])>]|$)",
        re.IGNORECASE | re.MULTILINE,
    ),
    re.compile(r"[\[(<]\s*(todo|tbd|placeholder)\s*[\])>]", re.IGNORECASE),
)


def _trivial_reason(text: str) -> str | None:
    if len(text.strip()) < MIN_INSTRUCTION_CHARS:
        return f"only {len(text.strip())} characters (minimum {MIN_INSTRUCTION_CHARS})"
    lowered = text.lower()
    for phrase in STUB_PHRASES:
        if phrase in lowered:
            return f"contains the placeholder marker {phrase!r}"
    for pattern in _STUB_WORD_RES:
        found = pattern.search(text)
        if found:
            return f"contains the placeholder marker {found.group(1).lower()!r}"
    return None


# ---------------------------------------------------------------------------
# AGT-01 — instruction file present, canonical, non-trivial
# ---------------------------------------------------------------------------


def check_agt01(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    present = instruction_paths(inventory)
    classified = V.classify_present(present)
    findings: list[Finding] = []

    canonical_root = "AGENTS.md" in present
    canonical_nested = sorted(p for p in present if p.endswith("/AGENTS.md"))
    mis_cased = V.mis_cased_canonical_candidates(present)
    aliases = classified["aliases"]
    overrides = classified["overrides"]
    vendor_only = classified["vendor_only"]

    if not present:
        findings.append(
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.FAIL,
                statement=statement(
                    "learn the project's conventions", "no agent-instruction file exists anywhere in the repository"
                ),
                remediation="Create AGENTS.md at the repository root with the adapt-agents-md playbook: the "
                "headings of the framework's greenfield template, each section filled with this repository's facts.",
            )
        )
    else:
        if canonical_root:
            text = inventory.read("AGENTS.md") or ""
            reason = _trivial_reason(text)
            if reason:
                findings.append(
                    Finding(
                        check=spec.id,
                        severity=spec.severity,
                        phase=spec.phase,
                        verdict=Verdict.FAIL,
                        statement=statement(
                            "work to this project's conventions", f"AGENTS.md exists but is a stub — {reason}"
                        ),
                        evidence=[Evidence("AGENTS.md", note=f"{_rule_line_count(text)} rule lines")],
                        remediation="Fill AGENTS.md with this repository's facts, using the adapt-agents-md "
                        "playbook: verbs, boundaries, definition of done, prohibitions.",
                        path="AGENTS.md",
                    )
                )
        if mis_cased:
            findings.append(
                Finding(
                    check=spec.id,
                    severity=Severity.DEGRADER,
                    phase=spec.phase,
                    verdict=Verdict.PARTIAL,
                    statement=statement(
                        "rely on the instruction file being found",
                        f"{', '.join(mis_cased)} differs from AGENTS.md only by case, and "
                        f"case-sensitive filesystems will not find it",
                    ),
                    evidence=[Evidence(p) for p in mis_cased],
                    remediation="Rename to AGENTS.md exactly (Warp also requires ALL CAPS).",
                    path=mis_cased[0],
                )
            )
        if not canonical_root and (aliases or vendor_only):
            owner = (
                ", ".join(sorted(set(tool for name in aliases for tool in V.NON_CANONICAL_ALIASES.get(name, ()))))
                or "one harness"
            )
            findings.append(
                Finding(
                    check=spec.id,
                    severity=Severity.DEGRADER,
                    phase=spec.phase,
                    verdict=Verdict.PARTIAL,
                    statement=statement(
                        "share one set of project rules across harnesses",
                        f"instruction content lives only in vendor-specific files "
                        f"({', '.join(sorted(aliases + vendor_only))}) that {owner} reads",
                    ),
                    remediation="Add AGENTS.md as the canonical file and reduce vendor files to a "
                    "one-line pointer, or a symlink where the harness supports it.",
                    path="vendor-only",
                )
            )
        if not canonical_root and canonical_nested:
            findings.append(
                Finding(
                    check=spec.id,
                    severity=Severity.DEGRADER,
                    phase=spec.phase,
                    verdict=Verdict.PARTIAL,
                    statement=statement(
                        "find the project rules at the repository root",
                        f"AGENTS.md exists only below the root ({', '.join(canonical_nested[:6])}"
                        f"{'…' if len(canonical_nested) > 6 else ''}), so a harness that reads the root file "
                        f"finds no instruction file",
                    ),
                    evidence=[Evidence(p) for p in canonical_nested[:12]],
                    remediation="Add AGENTS.md at the repository root with the adapt-agents-md playbook, and keep "
                    "each nested AGENTS.md for what is local to its folder.",
                    path="nested-only",
                )
            )
        if overrides:
            for override in overrides:
                tool = V.OVERRIDE_PATHS.get(override, "some harness")
                findings.append(
                    Finding(
                        check=spec.id,
                        severity=Severity.DEGRADER,
                        phase=spec.phase,
                        verdict=Verdict.PARTIAL,
                        statement=statement(
                            "rely on AGENTS.md in every directory",
                            f"{override} is present for {tool} and makes the AGENTS.md beside it inert",
                        ),
                        evidence=[Evidence(override)],
                        remediation="Delete the override, or make it a deliberate, documented superset.",
                        path=override,
                    )
                )

    if not findings:
        verdict = Verdict.PASS
    else:
        verdict = Verdict.FAIL if any(f.verdict is Verdict.FAIL for f in findings) else Verdict.PARTIAL

    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        verdict,
        spec.status,
        summary=_agt01_summary(present, canonical_nested),
        findings=findings,
    )


def _agt01_summary(present: list[str], canonical_nested: list[str]) -> str:
    """One sentence that names the instruction files the verdict rests on; never empty (issue #21)."""
    if not present:
        return "no agent-instruction file in the repository"
    if canonical_nested:
        return f"{len(canonical_nested)} nested instruction file(s)"
    shown = sorted(present)
    more = f" and {len(shown) - 6} more" if len(shown) > 6 else ""
    return f"instruction file(s): {', '.join(shown[:6])}{more}"


def _reads_agt_01():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, ROOT, Reads, What, _FOLDER_INSTRUCTION_PATHS, _at

    return Reads(
        where=(
            *_at(
                ANY_DEPTH,
                ".augment-guidelines",
                ".clinerules",
                ".cursorrules",
                ".goosehints",
                ".roorules",
                ".rules",
                ".voidrules",
                ".windsurfrules",
                "AGENT.md",
                "AGENTS.local.md",
                "AGENTS.md",
                "AGENTS.override.md",
                "AmazonQ.md",
                "CLAUDE.local.md",
                "CLAUDE.md",
                "CONVENTIONS.md",
                "CRUSH.md",
                "GEMINI.md",
                "QWEN.md",
                "WARP.md",
                "agents.md",
                "replit.md",
            ),
            *_at(ROOT, *_FOLDER_INSTRUCTION_PATHS),
            *_at(
                GLOB,
                ".claude/rules/**/*.md",
                ".github/instructions/**/*.instructions.md",
                ".cursor/rules/**/*.mdc",
                ".devin/rules/**/*.md",
                ".windsurf/rules/**/*.md",
                ".continue/rules/**/*.md",
                ".clinerules/**",
                ".cline/rules/**",
                ".roo/rules/**",
                ".roo/rules-*/**",
                ".roorules-*",
                ".junie/rules/**/*.md",
                ".amazonq/rules/**/*.md",
                ".kiro/steering/**/*.md",
                ".trae/rules/**/*.md",
                ".augment/rules/**/*.md",
            ),
            *_at(ANY_DEPTH, ".aider.conf.yml"),
        ),
        what=What("exists"),
        binding="file",
        threshold="AGENTS.md at the root, at least 400 characters, no stub marker",
        note=(
            "The root AGENTS.md text is read for its length, four stub phrases and the words todo, tbd and "
            "placeholder at a line start or in brackets; a root agents.md is the only mis-cased name found. A"
            " fixed harness path with a folder (.github/copilot-instructions.md) counts only from the root."
        ),
    )


# --- agt_02 ---

_SPEC_AGT_02 = declare("AGT-02", "Component coverage by instruction files", "A", Severity.DEGRADER)


# ---------------------------------------------------------------------------
# AGT-02 — component coverage
# ---------------------------------------------------------------------------


def check_agt02(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    members = [c for c in components.declared if not c.is_root]
    if not members:
        return CheckOutcome(
            spec.id,
            spec.title,
            spec.tier,
            spec.severity,
            spec.phase,
            Verdict.PASS,
            spec.status,
            summary=(
                f"no declared components; {len(components.candidates)} candidate component(s) are not scored "
                f"(ADR-0003): {', '.join(components.candidates[:6])}"
                if components.candidates
                else "single-root repository: no component-level instruction files required"
            ),
        )

    covered: list[str] = []
    uncovered: list[str] = []
    for component in members:
        candidate = f"{component.path}/AGENTS.md"
        if inventory.has(candidate) or any(
            p.endswith(f"{component.path}/AGENTS.md") for p in instruction_paths(inventory)
        ):
            covered.append(component.path)
        else:
            uncovered.append(component.path)

    ratio = len(covered) / len(members)
    findings: list[Finding] = []
    if uncovered:
        findings.append(
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.PARTIAL,
                statement=statement(
                    "get component-scoped rules when it enters a component",
                    f"{len(uncovered)} of {len(members)} declared components have no AGENTS.md "
                    f"({', '.join(uncovered[:6])}{'…' if len(uncovered) > 6 else ''}), so the root file "
                    f"is the only guidance available",
                ),
                remediation="Add a short AGENTS.md per component stating what is local to it — "
                "ownership, entry points, test verb overrides.",
            )
        )
    verdict = Verdict.PASS if ratio == 1.0 else (Verdict.FAIL if ratio == 0 else Verdict.PARTIAL)
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        verdict,
        spec.status,
        summary=f"coverage {len(covered)}/{len(members)}",
        data=Ratio(
            numerator=len(covered),
            denominator=len(members),
            unit="components",
            method="declared AGENTS.md per component",
        ),
        findings=findings,
    )


def _reads_agt_02():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import COMPONENTS, GLOB, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(GLOB, "*/**/AGENTS.md"),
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
        ),
        what=What("exists"),
        binding="file",
        threshold="every declared component has an AGENTS.md",
        note=(
            "The root manifests declare the components (components.py); for each one <component>/AGENTS.md "
            "must exist, matched as a path suffix at any depth. The root component is left out, so the root "
            "AGENTS.md never counts. The suffix test runs over agt.instruction_paths, which scans every "
            "instruction file name, but only a path ending in <component>/AGENTS.md counts, so the other names "
            "are never read for this check."
        ),
    )


# --- agt_03 ---

_SPEC_AGT_03 = declare("AGT-03", "Documentation contract named", "B", Severity.DEGRADER)


# ---------------------------------------------------------------------------
# AGT-03 — documentation contract named
# ---------------------------------------------------------------------------

_DOCS_NAME_RE = re.compile(r"(?<![\w/])docs/|\bdocs\b")
_STYLE_GUIDE_RE = re.compile(r"STYLE_GUIDE\.md")
_SCRATCH_DIR_RE = re.compile(r"\bartefacts?/|\bartifacts?/")


def check_agt03(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    name, text = entry_instruction_file(inventory)
    if not text:
        return _unknown(spec, "no instruction file to read; AGT-01 owns that finding")

    wanted = {
        "docs/": _first_line(text, _DOCS_NAME_RE),
        "docs/STYLE_GUIDE.md": _first_line(text, _STYLE_GUIDE_RE),
        "artefacts/": _first_line(text, _SCRATCH_DIR_RE),
    }
    missing = [label for label, line in wanted.items() if line is None]
    if not missing:
        return CheckOutcome(
            spec.id,
            spec.title,
            spec.tier,
            spec.severity,
            spec.phase,
            Verdict.PASS,
            spec.status,
            summary="docs/, the style guide and the scratch contract are named",
        )

    covered = {label: line for label, line in wanted.items() if line is not None}
    verdict = Verdict.PARTIAL if covered else Verdict.FAIL
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        verdict,
        spec.status,
        summary=f"does not name {', '.join(missing)}",
        findings=[
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=verdict,
                statement=statement(
                    "know where permanent and scratch documentation live", f"{name} does not name {', '.join(missing)}"
                ),
                evidence=[Evidence(name, line=line, note=label) for label, line in covered.items()],
                remediation="Name docs/ as the canonical home for permanent knowledge, "
                "docs/STYLE_GUIDE.md as the authoring rules, and artefacts/ as off-limits "
                "scratch.",
            ),
        ],
    )


def _reads_agt_03():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ROOT, Reads, What, _at

    return Reads(
        where=(*_at(ROOT, "AGENTS.md", "CLAUDE.md"),),
        what=What(
            "word-list",
            (
                "docs/",
                "docs",
                "STYLE_GUIDE.md",
                "artefact/",
                "artefacts/",
                "artifact/",
                "artifacts/",
            ),
        ),
        binding="file",
        threshold="all three named",
        note=(
            "Three items, each on any line: docs, the style guide name and the scratch folder. CLAUDE.md is "
            "read only when the root AGENTS.md is missing or empty."
        ),
    )


# --- agt_04 ---

_SPEC_AGT_04 = declare("AGT-04", "Definition of done stated", "B", Severity.DEGRADER)


# ---------------------------------------------------------------------------
# AGT-04 — definition of done stated
# ---------------------------------------------------------------------------

_CHANGE_SET_RE = re.compile(r"(?i)\bsame changeset\b|\bsame change set\b")
_DOD_TRIGGER_RE = re.compile(
    r"(?i)\b(public interface|observable behaviou?r|architecture|\badr\b|documentation|docs)\b"
)


def check_agt04(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    name, text = entry_instruction_file(inventory)
    if not text:
        return _unknown(spec, "no instruction file to read; AGT-01 owns that finding")

    lines = text.splitlines()
    change_line: int | None = None
    tied_line: int | None = None
    for no, line in enumerate(lines, start=1):
        if not _CHANGE_SET_RE.search(line):
            continue
        change_line = change_line or no
        window = "\n".join(lines[max(0, no - 3) : no + 2])
        if _DOD_TRIGGER_RE.search(window):
            tied_line = no
            break

    if tied_line:
        return CheckOutcome(
            spec.id,
            spec.title,
            spec.tier,
            spec.severity,
            spec.phase,
            Verdict.PASS,
            spec.status,
            summary="definition of done ties a doc trigger to the same change set",
        )

    if change_line:
        why = (
            "the same-change-set rule is stated but names no documentation trigger (public "
            "interface, observable behaviour, architecture or an ADR)"
        )
    else:
        why = "no definition-of-done sentence ties a documentation trigger to the same change set"
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        Verdict.FAIL,
        spec.status,
        summary=why,
        findings=[
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.FAIL,
                statement=statement("keep code and its documentation in step", why),
                evidence=[Evidence(name, line=change_line)] if change_line else [],
                remediation="State that a change altering a public interface, observable behaviour, "
                "architecture, a check's semantics or an ADR updates the affected docs and "
                "the ADR index in the same change set.",
            ),
        ],
    )


def _reads_agt_04():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ROOT, Reads, What, _at

    return Reads(
        where=(*_at(ROOT, "AGENTS.md", "CLAUDE.md"),),
        what=What(
            "phrase",
            (
                "same changeset",
                "same change set",
            ),
        ),
        binding="window",
        window=5,
        note=(
            "A trigger word (public interface, observable behaviour, architecture, ADR, documentation, docs) "
            "must stand within the two lines before or after the phrase: a five-line window."
        ),
    )


# --- agt_05 ---

_SPEC_AGT_05 = declare("AGT-05", "Seven verbs named", "B", Severity.DEGRADER)


# ---------------------------------------------------------------------------
# AGT-05 — seven verbs named, and they resolve
# ---------------------------------------------------------------------------


#: Each verb's spellings the spec accepts (``spec/command-surface.md`` § Spelling per runner): its own name, and for
#: ``format:check`` also ``format-check`` and ``formatCheck``. A runner script under any other name is not a verb.
_VERB_SPELLINGS: dict[str, tuple[str, ...]] = {
    verb: (verb, *sorted({alias for aliases in FORMAT_CHECK_ALIASES.values() for alias in aliases}))
    if verb == "format:check"
    else (verb,)
    for verb in VERBS
}


def _mentioned_verbs(text: str) -> set[str]:
    """Which framework verbs the instruction file names, as whole tokens, in a spelling the spec accepts.

    The lookarounds keep ``format`` from being found inside ``format:check`` and ``test`` from being
    found inside ``tests``: a verb is named only when it stands as itself.
    """
    found: set[str] = set()
    for verb, spellings in _VERB_SPELLINGS.items():
        for spelling in spellings:
            pattern = re.compile(r"(?<![\w:-])" + re.escape(spelling) + r"(?![\w:-])")
            if pattern.search(text):
                found.add(verb)
                break
    return found


def _verb_binding_surface(resolved: dict) -> VerbSurface:
    return VerbSurface(
        verbs=tuple(
            VerbEntry(
                verb=v,
                resolved=v in resolved,
                runner=resolved[v].runner if v in resolved else None,
                command=resolved[v].command if v in resolved else None,
            )
            for v in VERBS
        ),
        resolved_count=len(resolved),
        missing=tuple(v for v in VERBS if v not in resolved),
    )


def check_agt05(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    name, text = entry_instruction_file(inventory)
    named = _mentioned_verbs(text)
    missing_names = [v for v in VERBS if v not in named]
    names_complete = not missing_names

    # Resolution half. With no runner manifest the resolution evidence is *unavailable*, not
    # negative: CMD-01 reports UNKNOWN in that case too, so this check degrades rather than piling
    # a second failure onto an unrecognised ecosystem.
    if not runner_commands(inventory):
        if names_complete:
            return CheckOutcome(
                spec.id,
                spec.title,
                spec.tier,
                spec.severity,
                spec.phase,
                Verdict.PARTIAL,
                spec.status,
                summary=f"all {len(VERBS)} verbs named, but no runner defines them",
                data=_verb_binding_surface({}),
                findings=[
                    Finding(
                        check=spec.id,
                        severity=Severity.DEGRADER,
                        phase=spec.phase,
                        verdict=Verdict.PARTIAL,
                        statement=statement(
                            "run the named verbs",
                            f"{name or 'the instruction file'} names every verb but no runner manifest defines them",
                        ),
                        evidence=[Evidence(name)] if name else [],
                        remediation="Add the verbs to a runner (package.json scripts, "
                        "a Makefile, a Taskfile) so the names execute.",
                    )
                ],
            )
        return _unknown(
            spec, "no verb runner and no complete verb list to resolve; CMD-01 owns the missing-runner finding"
        )

    resolved = resolve_verbs(inventory, stack)
    missing_resolution = [v for v in VERBS if v not in resolved]
    resolves_complete = not missing_resolution

    if names_complete and resolves_complete:
        return CheckOutcome(
            spec.id,
            spec.title,
            spec.tier,
            spec.severity,
            spec.phase,
            Verdict.PASS,
            spec.status,
            summary=f"all {len(VERBS)} verbs named in {name or 'the entry file'} and resolved on a runner",
            data=_verb_binding_surface(resolved),
        )

    verdict = Verdict.PARTIAL if (names_complete or resolves_complete) else Verdict.FAIL
    because = []
    if missing_names:
        because.append(f"not named: {', '.join(missing_names)}")
    if missing_resolution:
        because.append(f"not resolved: {', '.join(missing_resolution)}")
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        verdict,
        spec.status,
        summary="; ".join(because),
        data=_verb_binding_surface(resolved),
        findings=[
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=verdict,
                statement=statement("use the project's own commands instead of inventing them", "; ".join(because)),
                remediation="List all seven verbs in AGENTS.md and define each on one "
                "runner so the instruction and the manifest agree.",
            )
        ],
    )


def _reads_agt_05():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ROOT, Reads, What, _at, _runners

    return Reads(
        where=(
            *_at(ROOT, "AGENTS.md", "CLAUDE.md"),
            *_runners(),
        ),
        what=What(
            "word-list",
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
        threshold="all seven named and resolved",
        note=(
            "Each verb must stand as a whole token (format inside format:check does not count). format:check "
            "also counts as format-check or formatCheck, the spellings spec/command-surface.md accepts; no "
            "other script name counts. The resolution half reads the runner manifests as CMD-01 does."
        ),
    )


# --- agt_06 ---

_SPEC_AGT_06 = declare("AGT-06", "Architectural boundaries declared", "B", Severity.DEGRADER)


# ---------------------------------------------------------------------------
# AGT-06 — architectural boundaries declared
# ---------------------------------------------------------------------------

_BOUNDARY_CONTEXT_RE = re.compile(
    r"(?i)\b(must|never|only|prohibit|forbidden|boundar|module|owns?|responsible|responsibility|"
    r"import|depend|layer|allow|deny|exclude|separate|isolat)\b"
)
_PATH_TOKEN_RE = re.compile(
    r"`([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]*)+)`"
    r"|(?<![\w/`])([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]*)+)"
)


def _path_is_real(inventory: Inventory, token: str) -> bool:
    """True when a mentioned path resolves to a file or a directory prefix in the target."""
    token = token.strip("`").lstrip("./").rstrip("/")
    if not token:
        return False
    if inventory.has(token):
        return True
    return any(f.rel == token or f.rel.startswith(token + "/") for f in inventory.files)


def check_agt06(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    name, text = entry_instruction_file(inventory)
    if not text:
        return _unknown(spec, "no instruction file to read; AGT-01 owns that finding")

    referenced: dict[str, int] = {}
    for no, line in enumerate(text.splitlines(), start=1):
        if not _BOUNDARY_CONTEXT_RE.search(line):
            continue
        for match in _PATH_TOKEN_RE.finditer(line):
            token = match.group(1) or match.group(2)
            if _path_is_real(inventory, token):
                referenced.setdefault(token.strip("`").rstrip("/"), no)

    count = len(referenced)
    if count >= 2:
        return CheckOutcome(
            spec.id,
            spec.title,
            spec.tier,
            spec.severity,
            spec.phase,
            Verdict.PASS,
            spec.status,
            summary=f"{count} boundary rules reference real paths",
        )

    verdict = Verdict.PARTIAL if count == 1 else Verdict.FAIL
    why = (
        f"only {count} boundary rule references a path that exists in this repository"
        if count
        else "no boundary rule references a path that exists in this repository"
    )
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        verdict,
        spec.status,
        summary=why,
        findings=[
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=verdict,
                statement=statement("learn where code may live and what may cross a boundary", why),
                evidence=[Evidence(name, line=line, note=token) for token, line in referenced.items()],
                remediation="State at least two boundaries as rules naming real paths — for example "
                "where application code lives and where tests live.",
            ),
        ],
    )


def _reads_agt_06():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ROOT, Reads, What, _at

    return Reads(
        where=(*_at(ROOT, "AGENTS.md", "CLAUDE.md"),),
        what=What("word-list"),
        binding="line",
        threshold="two or more boundary rules naming real paths",
        note=(
            "A line with one of 18 rule words (must, never, only, module, owns, import, layer and others) "
            "and, on the same line, a path token with a slash that names a scanned file or a folder above "
            "one."
        ),
        named_by_text="each path token of a boundary line is looked up with Inventory.has",
    )


# --- agt_07 ---

_SPEC_AGT_07 = declare("AGT-07", "Do-not-do / deny rules present", "B", Severity.DEGRADER)


# ---------------------------------------------------------------------------
# AGT-07 — prohibitions / do-not-do rules
# ---------------------------------------------------------------------------

#: The four concerns the framework names for the prohibitions list. Generated build output and
#: transient scratch are treated together: both are machine-produced and must not be hand-edited.
_AGT07_CONCERNS: tuple[tuple[str, re.Pattern], ...] = (
    ("tests", re.compile(r"(?i)\b(tests?|skip|xfail)\b")),
    (
        "generated files",
        re.compile(
            r"(?i)(generated|build output|vendored|artefacts?/|artifacts?/|dist/|__pycache__|"
            r"committed artifact)"
        ),
    ),
    (
        "the default branch",
        re.compile(r"(?i)(default branch|force-?push|rewrite history|protected branch|\bpush\b|\bmain\b)"),
    ),
    ("secrets", re.compile(r"(?i)(secret|credential|api[ -]?key|\.env|redaction|token)")),
)


def check_agt07(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    name, text = entry_instruction_file(inventory)
    if not text:
        return _unknown(spec, "no instruction file to read; AGT-01 owns that finding")

    if prohibitions_section(text) is None:
        return CheckOutcome(
            spec.id,
            spec.title,
            spec.tier,
            spec.severity,
            spec.phase,
            Verdict.FAIL,
            spec.status,
            summary="no prohibitions section",
            findings=[
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.FAIL,
                    statement=statement("rely on an explicit do-not list", f"{name} has no prohibitions section"),
                    evidence=[Evidence(name)],
                    remediation="Add an explicit prohibitions section covering tests, generated files, "
                    "the default branch and secrets.",
                )
            ],
        )

    covered: dict[str, int] = {}
    for no, line in enumerate(text.splitlines(), start=1):
        if not PROHIBITION_LINE_RE.search(line):
            continue
        for label, pattern in _AGT07_CONCERNS:
            if label not in covered and pattern.search(line):
                covered[label] = no

    missing = [label for label, _ in _AGT07_CONCERNS if label not in covered]
    if not missing:
        return CheckOutcome(
            spec.id,
            spec.title,
            spec.tier,
            spec.severity,
            spec.phase,
            Verdict.PASS,
            spec.status,
            summary="prohibitions cover tests, generated files, the default branch and secrets",
        )

    verdict = Verdict.PARTIAL if covered else Verdict.FAIL
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        verdict,
        spec.status,
        summary=f"not covered: {', '.join(missing)}",
        findings=[
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=verdict,
                statement=statement(
                    "rely on an explicit do-not list", f"{name} does not prohibit edits to {', '.join(missing)}"
                ),
                evidence=[Evidence(name, line=line, note=label) for label, line in covered.items()],
                remediation="Add an explicit prohibition for each of: tests, generated files, the "
                "default branch and secrets.",
            ),
        ],
    )


def _reads_agt_07():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ROOT, Reads, What, _at

    return Reads(
        where=(*_at(ROOT, "AGENTS.md", "CLAUDE.md"),),
        what=What("word-list"),
        binding="line",
        threshold="all four concerns covered",
        note=(
            "A prohibitions section must exist (a heading word, or three prohibition lines under a heading). "
            "Then any line of the whole file with a prohibition word and a concern word on that line: tests, "
            "generated files, the default branch, secrets."
        ),
    )


# --- agt_08 ---

_SPEC_AGT_08 = declare(
    "AGT-08", "No competing instruction files, and the reach matrix is stated", "B", Severity.DEGRADER
)


# ---------------------------------------------------------------------------
# AGT-08 — competing instruction files + reach matrix
# ---------------------------------------------------------------------------


#: The scopes of `AGT-08`'s findings, which have no one path, so that each finding has an id of its own: the id is
#: the check and a path, and the baseline ratchet compares ids. A shadowed pair is named by the pair.
_AGT08_COMPETITORS = "vendor-files"
_AGT08_REACH = "harness-reach"


#: The accepted statement of supported harnesses: a line of the root `AGENTS.md` that says "read by" or "supported
#: harnesses" and names at least one harness of the variant table. A statement is the owner's, so the engine takes it
#: as the answer to the reach gap and says so; it does not verify that each named harness really loads the file.
_AGT08_STATEMENT_RE = re.compile(r"(?i)\b(?:read\s+by|supported\s+harnesses?)\b")


def _harness_aliases(tool: str) -> tuple[str, ...]:
    """Short lower-case names for one table entry: ``Anthropic Claude Code`` -> ``claude code``."""
    out = []
    for part in re.split(r"\s*[/(]\s*", tool.replace(")", "")):
        name = re.sub(r"^(?:openai|anthropic|google|github)\s+", "", part.strip().lower())
        name = re.sub(r"\s+cli$", "", name)
        if name:
            out.append(name)
    return tuple(out)


def stated_harnesses(text: str) -> tuple[int, list[str]]:
    """The first statement line of supported harnesses in ``text``: its 1-based line number and the names it holds."""
    aliases = {a: h.tool for h in V.HARNESSES for a in _harness_aliases(h.tool)}
    aliases["opencode"] = "opencode"
    for number, line in enumerate(text.splitlines(), 1):
        if not _AGT08_STATEMENT_RE.search(line):
            continue
        low = line.lower()
        named = sorted({tool for alias, tool in aliases.items() if re.search(rf"\b{re.escape(alias)}\b", low)})
        if named:
            return number, named
    return 0, []


#: Claude Code's import syntax for the canonical file: `@AGENTS.md`, `@./AGENTS.md` or `@../AGENTS.md`, alone on a line
#: or inside a sentence. A file that imports `AGENTS.md` loads it, so it never shadows it.
_AGENTS_IMPORT_RE = re.compile(r"(?<![\w`])@(?:\.{1,2}/)*AGENTS\.md\b")

#: The most content lines a pointer file may hold. A pointer says where the rules are; it does not hold them.
_POINTER_MAX_LINES = 5


def _content_lines(text: str) -> list[str]:
    """The lines of ``text`` that say something: not blank, not a heading, not inside an HTML comment."""
    text = re.sub(r"(?s)<!--.*?-->", "", text)
    return [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]


def imports_agents_md(text: str) -> bool:
    """True when ``text`` imports the canonical file with Claude Code's ``@AGENTS.md`` syntax."""
    return bool(_AGENTS_IMPORT_RE.search(text))


def is_agents_md_pointer(text: str) -> bool:
    """True when every content line of ``text`` names ``AGENTS.md`` (``@AGENTS.md``, "See AGENTS.md") and there are few.

    Such a vendor file holds no rules of its own: it sends its harness to the canonical file, so it neither competes
    with nor shadows it (issue #26).
    """
    lines = _content_lines(text)
    return 0 < len(lines) <= _POINTER_MAX_LINES and all("AGENTS.md" in line for line in lines)


def _pointer_files(inventory: Inventory, vendor: list[str]) -> tuple[set[str], set[str]]:
    """The vendor files that only point at ``AGENTS.md``, and those that import it beside rules of their own."""
    pointers: set[str] = set()
    importers: set[str] = set()
    for rel in vendor:
        text = inventory.read(rel)
        if text is None:
            continue
        if is_agents_md_pointer(text):
            pointers.add(rel)
        elif imports_agents_md(text):
            importers.add(rel)
    return pointers, importers


def check_agt08(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    present = instruction_paths(inventory)
    classified = V.classify_present(present)
    # A vendor file that only points at the root AGENTS.md is a pointer, not a competitor; one that imports it loads
    # it, so it shadows nothing. Both still give their harness its reach. With no root AGENTS.md a pointer points at
    # nothing, and AGT-01 and AGT-10 own that gap.
    pointers, importers = (
        _pointer_files(inventory, list(classified["vendor_only"])) if "AGENTS.md" in present else (set(), set())
    )
    competitors = [p for p in classified["vendor_only"] if p not in pointers]
    shadowed = (
        V.classify_present(present - pointers - importers)["shadowed"]
        if pointers or importers
        else classified["shadowed"]
    )
    reached = classified["harnesses_reached"]
    missed = classified["harnesses_missed"]
    findings: list[Finding] = []

    if competitors:
        beside = "alongside the canonical one" if "AGENTS.md" in present else "with no canonical AGENTS.md at the root"
        findings.append(
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.FAIL,
                statement=statement(
                    "know which instruction file is authoritative",
                    f"{len(competitors)} vendor-specific instruction files exist {beside} "
                    f"({', '.join(competitors[:8])}{'…' if len(competitors) > 8 else ''})",
                ),
                evidence=[Evidence(p) for p in competitors[:12]],
                remediation="Keep AGENTS.md canonical; reduce each vendor file to a pointer at it, or "
                "delete it if the harness reads AGENTS.md natively.",
                path=_AGT08_COMPETITORS,
            )
        )
    for winner, loser in shadowed:
        findings.append(
            Finding(
                check=spec.id,
                severity=Severity.DEGRADER,
                phase=spec.phase,
                verdict=Verdict.PARTIAL,
                statement=statement(
                    "be sure that both files are read",
                    f"{winner} shadows {loser} for the harness that defines the pair, so only one of "
                    f"the two is ever loaded",
                ),
                evidence=[Evidence(winner), Evidence(loser)],
                remediation="Reconcile the two files, or delete the shadowed one — a file nobody "
                "reads still gets edited.",
                path=f"{winner}>{loser}",
            )
        )
    stated_at, stated = stated_harnesses(inventory.read("AGENTS.md") or "") if "AGENTS.md" in present else (0, [])
    if missed and ("AGENTS.md" in present or competitors) and not stated:
        findings.append(
            Finding(
                check=spec.id,
                severity=Severity.COSMETIC,
                phase=spec.phase,
                verdict=Verdict.PARTIAL,
                statement=statement(
                    "assume every harness on the team sees the project rules",
                    f"{len(reached)} of {len(reached) + len(missed)} known harnesses reach an "
                    f"instruction file; {', '.join(missed[:8])}{'…' if len(missed) > 8 else ''} reach "
                    f"nothing",
                ),
                remediation="Either state the supported harnesses in AGENTS.md, or add the vendor "
                "pointer files for the harnesses in use.",
                path=_AGT08_REACH,
            )
        )

    verdict = (
        Verdict.FAIL
        if any(f.verdict is Verdict.FAIL for f in findings)
        else (Verdict.PARTIAL if findings else Verdict.PASS)
    )
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        verdict,
        spec.status,
        summary=f"{len(reached)}/{len(reached) + len(missed)} harnesses reached"
        + (f"; AGENTS.md:{stated_at} states the supported harnesses ({', '.join(stated)})" if stated else "")
        + (f"; pointer files at AGENTS.md, not competitors: {', '.join(sorted(pointers))}" if pointers else "")
        + (f"; files that import @AGENTS.md, so shadow nothing: {', '.join(sorted(importers))}" if importers else ""),
        data=HarnessMatrix(
            reached=len(reached),
            total=len(reached) + len(missed),
            reached_tools=tuple(sorted(reached)),
            unreached_tools=tuple(sorted(missed)),
        ),
        findings=findings,
    )


def _reads_agt_08():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, ROOT, Reads, What, _FOLDER_INSTRUCTION_PATHS, _at

    return Reads(
        where=(
            *_at(
                ANY_DEPTH,
                ".augment-guidelines",
                ".clinerules",
                ".cursorrules",
                ".goosehints",
                ".roorules",
                ".rules",
                ".voidrules",
                ".windsurfrules",
                "AGENT.md",
                "AGENTS.local.md",
                "AGENTS.md",
                "AGENTS.override.md",
                "AmazonQ.md",
                "CLAUDE.local.md",
                "CLAUDE.md",
                "CONVENTIONS.md",
                "CRUSH.md",
                "GEMINI.md",
                "QWEN.md",
                "WARP.md",
                "agents.md",
                "replit.md",
            ),
            *_at(ROOT, *_FOLDER_INSTRUCTION_PATHS),
            *_at(
                GLOB,
                ".claude/rules/**/*.md",
                ".github/instructions/**/*.instructions.md",
                ".cursor/rules/**/*.mdc",
                ".devin/rules/**/*.md",
                ".windsurf/rules/**/*.md",
                ".continue/rules/**/*.md",
                ".clinerules/**",
                ".cline/rules/**",
                ".roo/rules/**",
                ".roo/rules-*/**",
                ".roorules-*",
                ".junie/rules/**/*.md",
                ".amazonq/rules/**/*.md",
                ".kiro/steering/**/*.md",
                ".trae/rules/**/*.md",
                ".augment/rules/**/*.md",
            ),
            *_at(ANY_DEPTH, ".aider.conf.yml"),
        ),
        what=What(
            "phrase",
            (
                "read by",
                "supported harness",
                "supported harnesses",
                "AGENTS.md",
                "@AGENTS.md",
            ),
        ),
        binding="line",
        note=(
            "The instruction-file set of AGT-01 gives the competitors and the reach. The statement is read in"
            " the root AGENTS.md only, never CLAUDE.md, and needs a known harness name on the same line. With a root"
            " AGENTS.md, each vendor file is read too: one whose few content lines all name AGENTS.md is a pointer,"
            " not a competitor, and one that imports @AGENTS.md shadows nothing."
        ),
    )


# --- agt_09 ---

_SPEC_AGT_09 = declare("AGT-09", "Branch and release boundary declared", "B", Severity.DEGRADER)


# ---------------------------------------------------------------------------
# AGT-09 — branch and release boundary
# ---------------------------------------------------------------------------

_BRANCH_RE = re.compile(r"(?i)\b(branch(?:es|ing)?|main|dev|trunk)\b")
#: "release" is read broadly: an explicit restriction on pushing, tagging or publishing bounds what
#: an agent may release, so any of these counts as the release half of the boundary.
_RELEASE_RE = re.compile(r"(?i)\b(tag|release|publish|deploy|push)\b")


def _names_branch(text: str, branch: str) -> bool:
    """True when ``text`` names ``branch`` as a whole name: ``dev`` is not named by ``devops`` or ``dev/x``."""
    return re.search(rf"(?<![\w./-]){re.escape(branch)}(?![\w/-])", text) is not None


def check_agt09(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    name, text = entry_instruction_file(inventory)
    if not text:
        return _unknown(spec, "no instruction file to read; AGT-01 owns that finding")

    branch_line = _first_line(text, _BRANCH_RE)
    release_line = _first_line(text, _RELEASE_RE)
    rules = declared_branch_rules(inventory)
    unnamed = [branch for branch in rules.literal_branches if not _names_branch(text, branch)]
    unnamed_why = (
        f"{', '.join(unnamed)} {'is' if len(unnamed) == 1 else 'are'} protected by the declared rules "
        f"({', '.join(rules.sources)}) but not named"
        if unnamed
        else ""
    )

    if branch_line and release_line and not unnamed:
        return CheckOutcome(
            spec.id,
            spec.title,
            spec.tier,
            spec.severity,
            spec.phase,
            Verdict.PASS,
            spec.status,
            summary="the branch model and the release boundary are stated",
        )
    if branch_line and release_line:
        verdict = Verdict.PARTIAL
        why = unnamed_why
    elif branch_line:
        verdict = Verdict.PARTIAL
        why = "the branch model is stated but nothing says whether an agent may tag or release"
    elif release_line:
        verdict = Verdict.PARTIAL
        why = "a release boundary is stated but the branches that exist are not"
    else:
        verdict = Verdict.FAIL
        why = "neither the branch model nor the release boundary is stated"
    if unnamed and why != unnamed_why:
        why = f"{why}; {unnamed_why}"

    evidence = [Evidence(name, line=line) for line in (branch_line, release_line) if line]
    if unnamed:
        evidence.extend(Evidence(source, note="declares a protected branch") for source in rules.sources)
    remediation = (
        "State the branches that exist (for example main and dev) and whether an agent may tag or publish a release."
    )
    if unnamed:
        remediation += f" Name {', '.join(unnamed)}, which the declared branch rules protect."
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        verdict,
        spec.status,
        summary=why,
        findings=[
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=verdict,
                statement=statement("know which branch to work on and whether it may cut a release", why),
                evidence=evidence,
                remediation=remediation,
            ),
        ],
    )


def _reads_agt_09():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(ROOT, "AGENTS.md", "CLAUDE.md"),
            *_at(GLOB, ".github/rulesets/**/*.json"),
            *_at(ANY_DEPTH, ".github/settings.yml"),
            *_at(GLOB, "**/*.tf"),
        ),
        what=What(
            "word-list",
            (
                "branch",
                "branches",
                "branching",
                "main",
                "dev",
                "trunk",
                "tag",
                "release",
                "publish",
                "deploy",
                "push",
            ),
        ),
        binding="file",
        threshold="a branch word, a release word and every protected branch named",
        note=(
            "Each literal branch the declared rules protect (ruleset JSON, the Settings app's branches:, "
            "Terraform protection resources) must stand as a whole word anywhere in the entry file. "
            ".github/settings.yml passes Inventory.has at any depth but is read at the root only."
        ),
    )


# --- agt_10 ---

_SPEC_AGT_10 = declare("AGT-10", "Instruction indirection resolved", "B", Severity.DEGRADER)


# ---------------------------------------------------------------------------
# AGT-10 — indirection resolved
# ---------------------------------------------------------------------------

_REFERENCE_RE = re.compile(r"[`\"']?([A-Za-z0-9_./-]+\.(?:md|markdown|txt|yml|yaml|json|toml))[`\"']?")

#: The deferral pattern is deliberately narrow: "read this before you act", not any citation of
#: another file. A wider pattern flags legitimate prose — "refer to package.json for versions",
#: "every doc must follow docs/STYLE_GUIDE.md" — as indirection, and a check that fires on well
#: written instruction files is worse than no check. Calibrated against two real repositories
#: (agentic-tdd: no finding, correct; Digital-Assistant-Server: one finding, correct).
_DEFER_RE = re.compile(
    r"(?i)(first\s+(read|check|review|understand|study)|"
    r"read\s+[^.\n]{0,80}\s+first|"
    r"before\s+(you\s+|starting|beginning|making|editing|changing|any)[^.\n]{0,60}read|"
    r"start\s+by\s+reading|"
    r"refer\s+to\s+[^.\n]{0,60}\s+first)"
)


#: Config keys that name an instruction file elsewhere, and how to read them.
def _configured_targets(inventory: Inventory) -> dict[str, list[str]]:
    """Instruction files named by harness configuration, per config file.

    Only the formats this project can parse without a third-party parser are read. Anything else
    is reported as unparsed rather than assumed absent.
    """
    configured: dict[str, list[str]] = {}

    aider = inventory.read(".aider.conf.yml")
    if aider:
        targets: list[str] = []
        inline = re.search(r"^\s*read:\s*\[(.*?)\]", aider, re.MULTILINE | re.DOTALL)
        block = re.search(r"^\s*read:\s*\n((?:\s*-\s*.*\n?)+)", aider, re.MULTILINE)
        if inline:
            targets += [m.strip() for m in re.findall(r"['\"]([^'\"]+)['\"]", inline.group(1))]
        if block:
            targets += re.findall(r"-\s*['\"]?([^'\"\n]+)['\"]?", block.group(1))
        configured[".aider.conf.yml"] = [t.strip() for t in targets if t.strip()]

    codex = inventory.read(".codex/config.toml")
    if codex:
        targets = []
        for key in ("project_doc_fallback_filenames", "model_instructions_file", "experimental_instructions_file"):
            match = re.search(rf"{key}\s*=\s*(.+)", codex)
            if match:
                targets += re.findall(r"['\"]([^'\"]+)['\"]", match.group(1))
        configured[".codex/config.toml"] = targets

    gemini = inventory.read(".gemini/settings.json")
    if gemini:
        targets = []
        try:
            data = json.loads(gemini)
            names = data.get("context", {}).get("fileName") or data.get("contextFileName")
            targets = [names] if isinstance(names, str) else list(names or [])
        except (json.JSONDecodeError, AttributeError):
            targets = []
        configured[".gemini/settings.json"] = targets

    opencode = inventory.read("opencode.json")
    if opencode:
        targets = []
        try:
            instructions = json.loads(opencode).get("instructions", [])
            targets = [i for i in instructions if isinstance(i, str) and not i.startswith("http")]
        except (json.JSONDecodeError, AttributeError):
            targets = []
        configured["opencode.json"] = targets

    return configured


def _from_root(name: str) -> str:
    """A configured target as a path from the root: each leading ``./`` goes, and a dot folder keeps its dot."""
    rel = name.strip()
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def check_agt10(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    findings: list[Finding] = []
    configured = _configured_targets(inventory)
    detail: list[str] = []

    # 1. a configured pointer that names a file which does not exist
    for config_file, targets in configured.items():
        for name in targets:
            rel = _from_root(name)
            exists = inventory.match(rel) if "*" in rel else inventory.has(rel)
            if not exists:
                findings.append(_broken_pointer(spec, config_file, name))
    broken = len(findings)
    if configured:
        detail.append(f"{len(configured)} config file(s) name instruction targets")

    # 2. deferral inside the entry file: rules live in another file, unnamed by any config
    entry = inventory.read("AGENTS.md") or inventory.read("CLAUDE.md") or ""
    if entry:
        named_elsewhere = {_from_root(t) for targets in configured.values() for t in targets}
        deferred: list[str] = []
        for line in entry.splitlines():
            if not _DEFER_RE.search(line):
                continue
            for reference in _REFERENCE_RE.findall(line):
                candidate = _from_root(reference)
                if candidate in {"AGENTS.md", "CLAUDE.md"}:
                    continue
                if inventory.has(candidate) and candidate not in named_elsewhere:
                    deferred.append(candidate)
        if deferred:
            findings.append(
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.FAIL,
                    statement=statement(
                        "trust that the referenced rules are actually loaded",
                        f"the instruction file defers its content to {', '.join(sorted(set(deferred)))} "
                        f"and no harness configuration names that file, so loading depends on the agent "
                        f"choosing to follow the pointer",
                    ),
                    evidence=[Evidence("AGENTS.md", note="deferral found: " + ", ".join(sorted(set(deferred))))],
                    remediation="Inline the rules that must always apply, or name the referenced file "
                    "in each harness's config (aider read:, opencode.json instructions, "
                    "Codex model_instructions_file).",
                )
            )
        if not _rule_line_count(entry) > 0:
            detail.append("instruction file has no rule lines")
        if deferred:
            detail.append(f"defers to {', '.join(sorted(set(deferred)))}, which no harness config names")
        else:
            detail.append("defers to no file that a harness config leaves unloaded")
    else:
        detail.append("no AGENTS.md or CLAUDE.md to read for a deferral")
    if not configured:
        detail.insert(0, "no harness config names an instruction target")
    if broken:
        detail.insert(0, f"{broken} configured pointer(s) name a missing file")

    verdict = Verdict.FAIL if findings else Verdict.PASS
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        verdict,
        spec.status,
        summary="; ".join(detail),
        findings=findings,
    )


def _broken_pointer(spec, config_file: str, name: str) -> Finding:
    return Finding(
        check=spec.id,
        severity=spec.severity,
        phase=spec.phase,
        verdict=Verdict.FAIL,
        statement=statement(
            "receive project instructions from the configured file",
            f"{config_file} points at {name!r}, which does not exist in the repository",
        ),
        evidence=[Evidence(config_file, note=f"missing target: {name}")],
        remediation=f"Create {name}, or remove the stale entry from {config_file}.",
    )


def _reads_agt_10():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(
                ROOT,
                ".aider.conf.yml",
                ".codex/config.toml",
                ".gemini/settings.json",
                "opencode.json",
                "AGENTS.md",
                "CLAUDE.md",
            ),
        ),
        what=What("phrase"),
        binding="line",
        note=(
            "Each file a config names (aider read:, three Codex keys, Gemini context.fileName, opencode "
            "instructions) must exist. A deferral phrase (first read, read ... first, before you ... read, "
            "start by reading, refer to ... first) with an existing .md, .txt, .yml, .yaml, .json or .toml "
            "reference on the same line, unnamed by any config, fails."
        ),
        named_by_text="each file a harness config names must exist",
    )


# --- agt_12 ---

_SPEC_AGT_12 = declare("AGT-12", "Communication rules stated", "B", Severity.COSMETIC)


# ---------------------------------------------------------------------------
# AGT-12 — communication rules stated
# ---------------------------------------------------------------------------

#: A heading that opens the rules for writing to people: "How to write for people", "Communication",
#: "Reporting", "Talking to the user". A heading inside a fenced block is not a heading.
_COMMUNICATION_HEADING_RE = re.compile(
    r"(?i)\b(communicat\w*|writ(?:e|ing) for (?:people|humans|readers|the reader)|how to write|reporting"
    r"|talking to (?:people|humans|users?|the (?:user|owner|team))|messages to (?:people|users?|the user))\b"
)
#: A Markdown file the instruction file names, in a link target or a code span, whose name says "communication".
_COMMUNICATION_FILE_RE = re.compile(r"(?i)(?:\]\(|`)\s*(?:\./)?([\w./-]*communicat[\w.-]*\.md)(?:#[^)`]*)?\s*[)`]")
#: Emphasis or code marks that may wrap a label word: ``*checked*``, ``**Default:**``, ```assumed```.
_MARK = r"[*_`]*"
#: The six things the rules must cover, in order (decision D4 of the communication-rules track). Each is a plain-words
#: label, a hint for the remediation, and a pattern anchored on a phrase: a bare word such as "default", "checked" or
#: "report" stands in too many sentences that are not a rule for writing to people.
_COMMUNICATION_ELEMENTS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "who the reader is",
        "name the reader, for example 'a new engineer who knows the stack but not this repository'",
        re.compile(
            r"(?i)(?<!screen )\b(?:readers?|audience|persona|write for|writing for|new (?:engineer|contributor)s?"
            r"|newcomers?)\b"
        ),
    ),
    (
        "the layout of a status or done report",
        "give the layout of a status report (done, not done, blocked, next) or a done report (what changed, how "
        "it was checked)",
        re.compile(
            r"(?i)\b(?:status|done|progress|completion|final|hand-?off) (?:reports?|updates?)\b|\bwhat changed\b"
            r"|\breport (?:what (?:changed|you did)|your (?:work|results?|progress))\b"
        ),
    ),
    (
        "what was not done",
        "say that a report names what was not done: skipped steps, known gaps and failures, said plainly",
        re.compile(
            rf"(?i)\bwhat (?:is|was|you have|you) not (?:done|finished|checked)\b|\bnot done{_MARK}\s*:"
            r"|(?:,|\band|\bor)\s+not done\b"
            r"|\bskipped (?:steps?|checks?|tests?|work)\b|\bknown (?:gaps?|issues|limitations)\b"
            r"|\b(?:report|state|say|list|name) (?:each |every |any |all )?(?:failures?|gaps?|skips?)\b"
            r"|\bwhat (?:failed|was skipped|is left|remains)\b"
        ),
    ),
    (
        "how to mark a claim as checked, inferred or assumed",
        "ask that each claim be marked by how it was verified: checked, inferred or assumed",
        re.compile(
            r"(?i)\bevidence labels?\b|\b(?:mark|label|tag)s? (?:each|every|any|all|the|your|a) (?:claims?|statements?"
            rf"|facts?)\b|\b(?:checked|verified|confirmed){_MARK}\s*(?:,|/|\bor\b|\band\b)\s*{_MARK}"
            r"(?:\w+\s*(?:,|/|\bor\b|\band\b)\s*)?" + _MARK + r"(?:inferred|assumed|unverified)\b"
        ),
    ),
    (
        "how to ask for a decision",
        "say how to ask for a decision: the options with their pros and cons, and a recommendation",
        re.compile(
            r"(?i)\brecommendations?\b|\bdecision requests?\b|\bask (?:\w+ ){0,3}for a decision\b"
            r"|\boptions?\b[^.\n]{0,60}\b(?:pros and cons|trade-?offs?)\b"
        ),
    ),
    (
        "the default if no answer comes",
        "name the default: what the writer does if no answer comes",
        re.compile(
            r"(?i)\bif no (?:answer|reply|response|decision)\b|\bdefault (?:option|choice|action|answer)\b"
            r"|\bif (?:the (?:owner|reader|user|person)|nobody|no one) (?:does not|doesn't) (?:answer|reply|respond)\b"
            r"|\b(?:recommendation|options?),? (?:and|plus) (?:a|the|your) default\b"
            rf"|\*\*default{_MARK}:"
        ),
    ),
)


#: The six elements in plain words, for a finding that names them all. A label holds commas, so semicolons part them.
_ALL_ELEMENTS = "; ".join(label for label, _, _ in _COMMUNICATION_ELEMENTS[:-1]) + (
    f"; and {_COMMUNICATION_ELEMENTS[-1][0]}"
)


def _remediation(hints: list[str], missing_files: list[str]) -> str:
    """The fix for a PARTIAL: one hint for each missing element, then the missing files the instruction file names."""
    steps = [f"{hint[0].upper()}{hint[1:]}." for hint in hints]
    if missing_files:
        steps.append(
            f"Write {', '.join(missing_files)}, or point the link at the rules file that exists; the rules cover "
            f"{_ALL_ELEMENTS}."
        )
    return "Complete the communication rules. " + " ".join(steps)


def _communication_sections(text: str) -> list[tuple[int, str, str]]:
    """Each communication section of ``text``: its heading line, its heading and its body (subsections included)."""
    lines = text.splitlines()
    headings: list[tuple[int, int, str]] = []
    in_fence = False
    for number, line in enumerate(lines, start=1):
        if _MD_FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        match = None if in_fence else _MD_HEADING_RE.match(line)
        if match:
            headings.append((number, len(match.group(1)), match.group(2)))
    sections: list[tuple[int, str, str]] = []
    for index, (number, level, title) in enumerate(headings):
        if not _COMMUNICATION_HEADING_RE.search(title):
            continue
        end = next((n for n, lvl, _ in headings[index + 1 :] if lvl <= level), len(lines) + 1)
        sections.append((number, title, "\n".join(lines[number : end - 1])))
    return sections


def _linked_rules_files(text: str, inventory: Inventory) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    """The communication files the instruction file names: those in the inventory and those missing, with lines."""
    present: list[tuple[str, int]] = []
    missing: list[tuple[str, int]] = []
    seen: set[str] = set()
    for number, line in enumerate(text.splitlines(), start=1):
        for match in _COMMUNICATION_FILE_RE.finditer(line):
            rel = match.group(1).lstrip("/")
            if rel in seen:
                continue
            seen.add(rel)
            (present if inventory.read(rel) else missing).append((rel, number))
    return present, missing


def check_agt12(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    name, text = entry_instruction_file(inventory)
    if not text:
        return _unknown(spec, "no instruction file to read; AGT-01 owns that finding")

    sections = _communication_sections(text)
    present, missing_files = _linked_rules_files(text, inventory)
    evidence = [Evidence(name, line=number, note=f"section: {title}") for number, title, _ in sections]
    evidence += [Evidence(rel, note=f"rules file named at {name}:{number}") for rel, number in present]

    if not sections and not present and not missing_files:
        why = f"{name} has no section on writing for people and names no communication rules file"
        return CheckOutcome(
            spec.id,
            spec.title,
            spec.tier,
            spec.severity,
            spec.phase,
            Verdict.FAIL,
            spec.status,
            summary=why,
            findings=[
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.FAIL,
                    statement=statement("report to people or ask them for a decision in a form they expect", why),
                    remediation="Add a short section to the instruction file, for example 'How to write for "
                    f"people', that covers {_ALL_ELEMENTS}. Link a longer rules file if the repository has one.",
                ),
            ],
        )

    rules = "\n".join([body for _, _, body in sections] + [inventory.read(rel) or "" for rel, _ in present])
    uncovered = [(label, hint) for label, hint, pattern in _COMMUNICATION_ELEMENTS if not pattern.search(rules)]
    where = [f"{name} § {title}" for _, title, _ in sections] + [rel for rel, _ in present]

    if not uncovered and not missing_files:
        return CheckOutcome(
            spec.id,
            spec.title,
            spec.tier,
            spec.severity,
            spec.phase,
            Verdict.PASS,
            spec.status,
            summary=f"communication rules ({'; '.join(where)}) cover all six elements",
        )

    gaps: list[str] = []
    if missing_files:
        gaps.append(f"{name} names {', '.join(rel for rel, _ in missing_files)}, which does not exist")
    if uncovered:
        source = "; ".join(where) if where else "the named rules file"
        gaps.append(f"the rules ({source}) do not say {'; '.join(label for label, _ in uncovered)}")
    why = "; ".join(gaps)
    evidence += [Evidence(name, line=number, note=f"names missing {rel}") for rel, number in missing_files]
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        Verdict.PARTIAL,
        spec.status,
        summary=why,
        findings=[
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.PARTIAL,
                statement=statement("report to people or ask them for a decision in a form they expect", why),
                evidence=evidence,
                remediation=_remediation([hint for _, hint in uncovered], [rel for rel, _ in missing_files]),
            ),
        ],
    )


def _reads_agt_12():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import FOLD, GLOB, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(ROOT, "AGENTS.md", "CLAUDE.md"),
            *_at(GLOB, "**/*communicat*.md", case=FOLD),
        ),
        what=What("word-list"),
        binding="section",
        threshold=(
            "the reader, a status or done report, what was not done, evidence labels, the decision request and "
            "the default"
        ),
        note=(
            "A heading outside a fence that matches communicat*, write for people, how to write, reporting "
            "and others opens a section with its subsections; a Markdown file whose name holds communicat, "
            "named in a link or code span, is read whole. Six element phrase groups must appear in those "
            "bodies and files together: a bare 'default', 'checked' or 'report' does not count."
        ),
    )


# --- agt_13 ---

_SPEC_AGT_13 = declare(
    "AGT-13",
    "Coding conventions written",
    "B",
    Severity.COSMETIC,
    rule="A conventions file (root, docs/ or .github/) or a conventions section of AGENTS.md or CONTRIBUTING.md "
    "covers naming, layering, error handling and logging, and testing, links the formatter or linter config, "
    "and holds no stub word; docs/STYLE_GUIDE.md never counts.",
)


# ---------------------------------------------------------------------------
# AGT-13 — coding conventions written
# ---------------------------------------------------------------------------

#: The basenames of a conventions file, matched case-insensitively (PLAN.md 5.6.1 a).
_CONVENTIONS_FILE_GLOBS = ("conventions*", "*convention*", "code_style*", "coding_standards*", "*coding-guidelines*")
#: The extensions a conventions file may carry: prose, or none at all.
_CONVENTIONS_FILE_SUFFIXES = (".md", ".markdown", ".mdx", ".txt", ".rst", ".adoc")
#: The docs style guide sets the rules for documentation, not for code, so it never counts (PLAN.md 5.6.1 c).
_DOCS_STYLE_GUIDE = "docs/style_guide.md"
#: The files read for a conventions section (PLAN.md 5.6.1 b), in this order.
_CONVENTIONS_SECTION_FILES = ("AGENTS.md", "CONTRIBUTING.md", ".github/CONTRIBUTING.md", "docs/CONTRIBUTING.md")
#: A heading of level 2 to 6 that opens a conventions section.
_CONVENTIONS_HEADING_RE = re.compile(r"(?i)\b(conventions?|code style|coding standards?|naming)\b")
#: A heading about Git or documentation is not about code, even when it says "conventions": "Git conventions".
_NOT_CODE_HEADING_RE = re.compile(
    r"(?i)\b(git|commits?|branch\w*|pull requests?|releases?|docs|documentation|writing|prose)\b"
)
#: A stub word, upper case and as a whole word, outside code spans and fenced blocks (PLAN.md 5.6.1 e).
_CONVENTIONS_STUB_RE = re.compile(r"\b(TBD|TODO)\b")
_CODE_SPAN_RE = re.compile(r"`[^`]*`")
#: The five best-practice items (P9.2.3), in order, each with the words that show it. The words cover the Java,
#: Node and Python stack profiles in `audit/stacks/`. An item is covered when any of its patterns matches; error
#: handling and logging needs a word for each.
_CONVENTIONS_ITEMS: tuple[tuple[str, tuple[re.Pattern[str], ...]], ...] = (
    (
        "naming",
        (re.compile(r"(?i)\bnaming\b|camel[ -]?case|pascal[ -]?case|snake[_ -]case|kebab[- ]case|\bpep ?8\b"),),
    ),
    (
        "layering",
        (
            re.compile(
                r"(?i)\blayer(?:s|ed|ing)?\b|\barchitecture\b|\bboundar(?:y|ies)\b|\bwhat goes where\b"
                r"|\b(?:package|project|folder|directory|module|source) (?:structure|layout)\b"
                r"|\bmay (?:import|call|depend on)\b|\bcontrollers?\b|\bhexagonal\b|\bports and adapters\b"
            ),
        ),
    ),
    (
        "error handling and logging",
        (
            re.compile(r"(?i)\berrors?\b|\bexceptions?\b|\bthrows?\b|\braises?\b"),
            re.compile(r"(?i)\blog(?:s|ging|ged|gers?)?\b|\bslf4j\b|\blog4j2?\b|\blogback\b|\bwinston\b|\bpino\b"),
        ),
    ),
    (
        "testing",
        (re.compile(r"(?i)\btest(?:s|ing|ed)?\b|\bjunit\b|\bpytest\b|\bunittest\b|\bjest\b|\bvitest\b|\bmocha\b"),),
    ),
    (
        "a link to the formatter or linter config",
        (
            re.compile(
                r"(?i)\.editorconfig\b|\.prettierrc|\bprettier\.config\.|\bbiome\.jsonc?\b|\beslint\.config\."
                r"|\.eslintrc|\bpyproject\.toml\b|\bruff\.toml\b|\bsetup\.cfg\b|\.flake8\b|\.?pylintrc\b"
                r"|\bcheckstyle[\w-]*\.xml\b|\bpmd[\w-]*\.xml\b|\bspotless\b"
            ),
        ),
    ),
)


def _conventions_files(inventory: Inventory) -> list[str]:
    """The conventions files at the root or under `docs/` or `.github/`, sorted; never the docs style guide."""
    found: list[str] = []
    for rel in sorted(inventory.paths()):
        lowered = rel.lower()
        folder, _, base = lowered.rpartition("/")
        if folder and not (folder in ("docs", ".github") or folder.startswith(("docs/", ".github/"))):
            continue
        if lowered == _DOCS_STYLE_GUIDE or not any(fnmatch.fnmatchcase(base, g) for g in _CONVENTIONS_FILE_GLOBS):
            continue
        if "." in base.lstrip(".") and not base.endswith(_CONVENTIONS_FILE_SUFFIXES):
            continue
        found.append(rel)
    return found


def _conventions_sections(text: str) -> list[tuple[int, str, str]]:
    """Each conventions section of ``text``: its heading line, its heading and its text, heading and subsections in.

    A section opens at a heading of level 2 to 6, outside a fenced block, and ends at the next heading of its level
    or a higher one, or at the end of the file.
    """
    lines = text.splitlines()
    headings: list[tuple[int, int, str]] = []
    in_fence = False
    for number, line in enumerate(lines, start=1):
        if _MD_FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        match = None if in_fence else _MD_HEADING_RE.match(line)
        if match:
            headings.append((number, len(match.group(1)), match.group(2)))
    sections: list[tuple[int, str, str]] = []
    for index, (number, level, title) in enumerate(headings):
        if level < 2 or not _CONVENTIONS_HEADING_RE.search(title) or _NOT_CODE_HEADING_RE.search(title):
            continue
        end = next((n for n, lvl, _ in headings[index + 1 :] if lvl <= level), len(lines) + 1)
        sections.append((number, title, "\n".join(lines[number - 1 : end - 1])))
    return sections


def _stub_word(text: str, first_line: int) -> tuple[int, str] | None:
    """The first stub word in ``text`` and its line, counting from ``first_line``; code spans and fences skipped."""
    in_fence = False
    for offset, line in enumerate(text.splitlines()):
        if _MD_FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        match = None if in_fence else _CONVENTIONS_STUB_RE.search(_CODE_SPAN_RE.sub(" ", line))
        if match:
            return first_line + offset, match.group(1)
    return None


def check_agt13(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    # (path, first line, label, evidence note, text) for each source: files first, then sections in file order.
    sources: list[tuple[str, int, str, str, str]] = []
    for rel in _conventions_files(inventory):
        text = inventory.read(rel)
        if text:
            sources.append((rel, 1, rel, "conventions file", text))
    read_for_sections: list[str] = []
    for name in _CONVENTIONS_SECTION_FILES:
        text = inventory.read(name)
        if not text:
            continue
        read_for_sections.append(name)
        for number, title, body in _conventions_sections(text):
            sources.append((name, number, f"{name}:{number} § {title}", f"section: {title}", body))

    if not sources:
        where = " or ".join(read_for_sections)
        why = (
            f"there is no conventions file and {where} has no conventions section"
            if where
            else "there is no conventions file, and no AGENTS.md or CONTRIBUTING.md to hold a conventions section"
        )
        return CheckOutcome(
            spec.id,
            spec.title,
            spec.tier,
            spec.severity,
            spec.phase,
            Verdict.FAIL,
            spec.status,
            summary=why,
            findings=[
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.FAIL,
                    statement=statement("follow the code rules of this repository", why),
                    evidence=[Evidence(name, line=1, note="no conventions section") for name in read_for_sections],
                    remediation="Write CONVENTIONS.md (the greenfield template is a start): naming, layering, "
                    "error handling and logging, and testing, from the code as it is, and a link to the formatter "
                    "and linter configs. A conventions section in AGENTS.md or CONTRIBUTING.md also counts.",
                ),
            ],
        )

    combined = "\n".join(text for *_, text in sources)
    uncovered = [label for label, patterns in _CONVENTIONS_ITEMS if not all(p.search(combined) for p in patterns)]
    stubs = [(path, *found) for path, first, *_, text in sources if (found := _stub_word(text, first))]
    where = "; ".join(label for _, _, label, _, _ in sources)

    if not uncovered and not stubs:
        return CheckOutcome(
            spec.id,
            spec.title,
            spec.tier,
            spec.severity,
            spec.phase,
            Verdict.PASS,
            spec.status,
            summary=f"conventions ({where}) cover naming, layering, error handling and logging, and testing, "
            "and link the formatter or linter config",
        )

    gaps: list[str] = []
    if uncovered:
        gaps.append(f"do not cover {', '.join(uncovered)}")
    if stubs:
        held = ", ".join(f"{word} at {path}:{line}" for path, line, word in stubs)
        gaps.append(f"{'they ' if uncovered else ''}hold the stub word {held}")
    why = f"the conventions ({where}) " + "; ".join(gaps)
    evidence = [Evidence(path, line=first, note=note) for path, first, _, note, _ in sources]
    evidence += [Evidence(path, line=line, note=f"stub word {word}") for path, line, word in stubs]
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        Verdict.PARTIAL,
        spec.status,
        summary=why,
        findings=[
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.PARTIAL,
                statement=statement("follow the code rules of this repository in full", why),
                evidence=evidence,
                remediation="Complete the conventions from the code as it is: add each missing item, link the "
                "formatter and linter configs rather than copy their settings, and replace each stub word with "
                "the rule the team follows.",
            ),
        ],
    )


def _reads_agt_13():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import FOLD, GLOB, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(
                GLOB,
                "*convention*",
                "code_style*",
                "coding_standards*",
                "*coding-guidelines*",
                "docs/**/*convention*",
                "docs/**/code_style*",
                "docs/**/coding_standards*",
                "docs/**/*coding-guidelines*",
                ".github/**/*convention*",
                ".github/**/code_style*",
                ".github/**/coding_standards*",
                ".github/**/*coding-guidelines*",
                case=FOLD,
            ),
            *_at(ROOT, "AGENTS.md", "CONTRIBUTING.md", ".github/CONTRIBUTING.md", "docs/CONTRIBUTING.md"),
        ),
        what=What("word-list"),
        binding="file",
        threshold="all five items and no stub word",
        note=(
            "Conventions files match the globs by lower-case base name at the root or anywhere under docs/ or"
            " .github/, with a prose extension or none, never docs/STYLE_GUIDE.md; the four root files give "
            "level 2-6 conventions sections that are not about git or docs. Five items over all sources "
            "together (naming, layering, error handling and logging, testing, a formatter or linter config "
            "name), plus TBD or TODO outside code."
        ),
    )


#: Pack checks, in catalogue order. The registry assembles every family's SPECS into the catalogue.
SPECS: tuple[CheckSpec, ...] = (
    _SPEC_AGT_01,
    _SPEC_AGT_02,
    _SPEC_AGT_03,
    _SPEC_AGT_04,
    _SPEC_AGT_05,
    _SPEC_AGT_06,
    _SPEC_AGT_07,
    _SPEC_AGT_08,
    _SPEC_AGT_09,
    _SPEC_AGT_10,
    _SPEC_AGT_12,
    _SPEC_AGT_13,
)

IMPLEMENTATIONS = {
    "AGT-01": check_agt01,
    "AGT-02": check_agt02,
    "AGT-03": check_agt03,
    "AGT-04": check_agt04,
    "AGT-05": check_agt05,
    "AGT-06": check_agt06,
    "AGT-07": check_agt07,
    "AGT-08": check_agt08,
    "AGT-09": check_agt09,
    "AGT-10": check_agt10,
    "AGT-12": check_agt12,
    "AGT-13": check_agt13,
}

READS = {
    "AGT-01": _reads_agt_01,
    "AGT-02": _reads_agt_02,
    "AGT-03": _reads_agt_03,
    "AGT-04": _reads_agt_04,
    "AGT-05": _reads_agt_05,
    "AGT-06": _reads_agt_06,
    "AGT-07": _reads_agt_07,
    "AGT-08": _reads_agt_08,
    "AGT-09": _reads_agt_09,
    "AGT-10": _reads_agt_10,
    "AGT-12": _reads_agt_12,
    "AGT-13": _reads_agt_13,
}
