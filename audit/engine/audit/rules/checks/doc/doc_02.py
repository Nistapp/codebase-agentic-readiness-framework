# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""DOC-02: docs/STYLE_GUIDE.md exists."""

from __future__ import annotations

import re
from dataclasses import dataclass

from audit.evaluate import CheckOutcome
from audit.findings import Evidence, Finding, Severity, Verdict, statement
from audit.rules.spec import declare
from audit.scan import Inventory
from audit.rules.checks.doc._shared import _has_exact, _outcome

SPEC = declare("DOC-02", "docs/STYLE_GUIDE.md exists", "A", Severity.DEGRADER)


STYLE_GUIDE = "docs/STYLE_GUIDE.md"


@dataclass(frozen=True)
class Section:
    """One section the style guide must hold, by a heading or by a link to the section that holds the rules.

    ``phrase`` is matched as whole words in a heading's text, and in a link target's ``#`` fragment, after both are
    folded to lower case with each run of other characters read as one space. So "## 8. Plain Language",
    "### 3.1 Form follows content" and ``COMMUNICATION_RULES.md#2-plain-language-rules`` all count.
    """

    label: str
    phrase: str
    heading: str


#: The sections the style guide must hold (ruleset 2026-12-04.1), in the order a finding names them.
SECTIONS: tuple[Section, ...] = (
    Section("plain-language", "plain language", "Plain language"),
    Section("form", "form follows content", "Form follows content"),
)

_FENCE = re.compile(r"^\s*(```|~~~)")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
_CODE_SPAN = re.compile(r"(`+).+?\1")
#: An inline link's target, up to a space (a title follows) or the closing parenthesis.
_INLINE_TARGET = re.compile(r"\]\(\s*<?([^)\s>]*)")
#: A reference definition: ``[label]: target``.
_REF_TARGET = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s|$)")
_NOT_WORD = re.compile(r"[^a-z0-9]+")


def _instruction_text(inventory: Inventory) -> tuple[str, str]:
    """The entry instruction file and its text: canonical first, then the CLAUDE.md fallback."""
    for name in ("AGENTS.md", "CLAUDE.md"):
        text = inventory.read(name)
        if text:
            return name, text
    return "", ""


def _words(text: str) -> str:
    """``text`` in lower case, each run of other characters one space, padded so a phrase matches whole words."""
    return f" {_NOT_WORD.sub(' ', text.lower()).strip()} "


def _headings_and_fragments(text: str) -> tuple[list[str], list[str]]:
    """The heading texts and the link fragments of a Markdown page, outside fenced blocks and code spans."""
    headings: list[str] = []
    fragments: list[str] = []
    fenced = False
    for line in text.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        heading = _HEADING.match(line)
        if heading:
            headings.append(_words(heading.group(1)))
        prose = _CODE_SPAN.sub("", line)
        targets = _INLINE_TARGET.findall(prose)
        ref = _REF_TARGET.match(prose)
        if ref:
            targets.append(ref.group(1))
        fragments += [_words(target.split("#", 1)[1]) for target in targets if "#" in target]
    return headings, fragments


def missing_sections(text: str) -> list[Section]:
    """The sections of :data:`SECTIONS` that ``text`` holds neither as a heading nor as a link fragment."""
    headings, fragments = _headings_and_fragments(text)
    return [
        section for section in SECTIONS if not any(f" {section.phrase} " in place for place in (*headings, *fragments))
    ]


def _sections_gap(missing: list[Section]) -> str:
    return f"it has no {' or '.join(section.label for section in missing)} section"


def _sections_remediation(missing: list[Section]) -> str:
    headings = " and ".join(f'"{section.heading}"' for section in missing)
    plural = "sections" if len(missing) > 1 else "section"
    return (
        f"Add the {headings} {plural} to {STYLE_GUIDE}: the rules under a heading of that name, or the heading "
        "with a link to the section that holds the rules (for example COMMUNICATION_RULES.md#2-plain-language-rules)."
    )


# ===========================================================================
# DOC-02 — docs/STYLE_GUIDE.md exists, is named, and holds the plain-language and form sections
# ===========================================================================


def check_doc02(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    if not _has_exact(inventory, STYLE_GUIDE):
        return _outcome(
            spec,
            Verdict.FAIL,
            f"{STYLE_GUIDE} is not present",
            [
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.FAIL,
                    statement=statement(
                        "find the canonical authoring rules for documentation", f"{STYLE_GUIDE} does not exist"
                    ),
                    remediation="Create docs/STYLE_GUIDE.md and name it from the instruction file so "
                    "writers have one set of authoring rules.",
                ),
            ],
        )

    name, text = _instruction_text(inventory)
    named = bool(name and re.search(r"STYLE_GUIDE\.md", text))
    guide = inventory.read(STYLE_GUIDE)
    missing = missing_sections(guide) if guide is not None else []

    if named and guide is None:
        return _outcome(
            spec,
            Verdict.UNKNOWN,
            f"{STYLE_GUIDE} present and named in {name}, but it cannot be read (binary, too large or unreadable), "
            "so its plain-language and form sections are unknown",
        )
    if named and not missing:
        return _outcome(spec, Verdict.PASS, f"{STYLE_GUIDE} present and named in {name}")

    gaps: list[str] = []
    remediations: list[str] = []
    if not named:
        gaps.append(f"{name} does not name it" if name else "no instruction file names it")
        remediations.append(f"Name {STYLE_GUIDE} as canonical from the instruction file (see AGT-03).")
    if missing:
        gaps.append(_sections_gap(missing))
        remediations.append(_sections_remediation(missing))
    why = f"{STYLE_GUIDE} exists but {', and '.join(gaps)}"
    need = "know which authoring rules govern documentation" if not named else "find the plain-language and form rules"
    return _outcome(
        spec,
        Verdict.PARTIAL,
        why,
        [
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.PARTIAL,
                statement=statement(need, why),
                evidence=[Evidence(STYLE_GUIDE)],
                remediation=" ".join(remediations),
            ),
        ],
    )


def reads():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ROOT, Reads, What, _at

    return Reads(
        where=(*_at(ROOT, "docs/STYLE_GUIDE.md", "AGENTS.md", "CLAUDE.md"),),
        what=What("phrase", tuple(section.phrase for section in SECTIONS)),
        binding="file",
        threshold="present, named, and holding both sections",
        note=(
            "The exact path docs/STYLE_GUIDE.md, never a suffix match. The entry file (the DOC-02 module's own reader) "
            "must hold STYLE_GUIDE.md on any line, else PARTIAL. The guide must hold each phrase as whole words, in "
            "any case, in a heading or in the # fragment of a link target, outside fenced blocks and code spans, else "
            "PARTIAL; a guide named but unreadable is UNKNOWN."
        ),
    )
