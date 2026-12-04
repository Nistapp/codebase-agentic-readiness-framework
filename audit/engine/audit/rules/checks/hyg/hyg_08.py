# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""HYG-08: Release process documented."""

from __future__ import annotations

import re

from audit.evaluate import CheckOutcome
from audit.findings import Evidence, Severity, Verdict
from audit.rules.spec import declare
from audit.scan import Inventory
from audit.rules.checks.hyg._shared import _DOC_SUFFIXES, _basename, _finding, _outcome, _repository_level

SPEC = declare("HYG-08", "Release process documented", "A", Severity.COSMETIC, scored=False)


def _documents_containing(inventory: Inventory, needle: str) -> list[str]:
    return sorted(
        f.rel
        for f in inventory.files
        if _repository_level(f.rel)
        and needle in _basename(f.rel).lower()
        and _basename(f.rel).lower().endswith(_DOC_SUFFIXES)
    )


# ===========================================================================
# HYG-08 — release process documented
# ===========================================================================


#: A line that opens or closes a fenced code block. Text inside a fence is never read as prose.
_FENCE_RE = re.compile(r"^\s*(?:```|~~~)")

#: (a) One step of a numbered list: `1. Merge the release pull request.`, `2) Tag the commit.`
_STEP_RE = re.compile(r"^\s*(?:[-*+>]\s+)?\d{1,3}[.)]\s+\S")

#: (a) The fewest numbered steps that make a written procedure.
MIN_RELEASE_STEPS = 2

#: (b) A named versioning scheme.
_SCHEME_RE = re.compile(r"(?i)\b(?:semver|semantic versioning|calver|calendar versioning)\b")

#: (b) A line that ties the version to a rule: the word version beside major, minor, patch, bump or
#: Conventional Commits.
_VERSION_WORD_RE = re.compile(r"(?i)\bversion(?:s|ed|ing)?\b")
_VERSION_RULE_RE = re.compile(r"(?i)\b(?:major|minor|patch|bump(?:s|ed)?|conventional commits?)\b")

#: (c) A person or role that releases: a maintainer, a release manager, or a sentence that says who releases.
_RELEASER_RE = re.compile(
    r"(?i)\b(?:maintainers?|release (?:managers?|captains?|owners?|engineers?)|releasers?"
    r"|who (?:releases|cuts|publishes|approves|can release))\b"
)

#: The three items of a release-process page, in order, as the check names them.
_RELEASE_ITEMS = (
    "the steps that cut a release",
    "how the version is chosen",
    "who releases",
)


def _prose_lines(text: str) -> list[tuple[int, str]]:
    """Each line of ``text`` outside a fenced code block, with its 1-based number."""
    out: list[tuple[int, str]] = []
    in_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append((number, line))
    return out


def _versioning_line(line: str) -> bool:
    return bool(_SCHEME_RE.search(line) or (_VERSION_WORD_RE.search(line) and _VERSION_RULE_RE.search(line)))


def _release_items(rel: str, text: str) -> dict[int, list[Evidence]]:
    """For each item of a release-process page (0, 1, 2) that ``text`` shows, the evidence lines that show it."""
    found: dict[int, list[Evidence]] = {}
    lines = _prose_lines(text)
    steps = [number for number, line in lines if _STEP_RE.match(line)]
    if len(steps) >= MIN_RELEASE_STEPS:
        found[0] = [Evidence(rel, line=steps[0], note=f"{len(steps)} numbered steps")]
    versioning = next((number for number, line in lines if _versioning_line(line)), None)
    if versioning is not None:
        found[1] = [Evidence(rel, line=versioning, note="versioning")]
    releaser = next((number for number, line in lines if _RELEASER_RE.search(line)), None)
    if releaser is not None:
        found[2] = [Evidence(rel, line=releaser, note="who releases")]
    return found


def check_hyg08(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = _documents_containing(inventory, "release")
    if not found:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no release document",
            [
                _finding(
                    spec,
                    Verdict.FAIL,
                    "know how a release is cut",
                    "no text or markdown document describing the release process exists",
                    remediation="Add RELEASE_PROCESS.md (or docs/release-process.md): number the steps that cut a "
                    "release, say how the version is chosen and name who releases.",
                ),
            ],
        )

    texts = [(rel, text) for rel in found if (text := inventory.read(rel)) is not None]
    if not texts:
        return _outcome(
            spec, Verdict.UNKNOWN, f"{', '.join(found)} present but not readable as text (binary or oversized)"
        )

    shown: dict[int, list[Evidence]] = {}
    for rel, text in texts:
        for item, evidence in _release_items(rel, text).items():
            shown.setdefault(item, evidence)
    where = ", ".join(rel for rel, _ in texts)
    held = [_RELEASE_ITEMS[i] for i in sorted(shown)]
    missing = [label for i, label in enumerate(_RELEASE_ITEMS) if i not in shown]
    if not missing:
        lines = "; ".join(f"{e.note} at {e.path}:{e.line}" for i in sorted(shown) for e in shown[i])
        return _outcome(spec, Verdict.PASS, f"{where} holds {', '.join(held)} ({lines})")

    verdict = Verdict.PARTIAL if shown else Verdict.FAIL
    evidence = [e for i in sorted(shown) for e in shown[i]]
    evidence += [Evidence(rel, line=1, note="release document") for rel, _ in texts]
    return _outcome(
        spec,
        verdict,
        f"{where} holds {len(shown)} of 3 release-process items; missing: {'; '.join(missing)}",
        [
            _finding(
                spec,
                verdict,
                "know how a release is cut",
                f"{where} does not hold {'; '.join(missing)}",
                evidence=evidence,
                path=texts[0][0],
                remediation="Complete the release-process page: number the steps that cut a release, say how the "
                "version is chosen (for example Semantic Versioning from Conventional Commits), and name who "
                "releases (the greenfield RELEASE_PROCESS.md is a model).",
            ),
        ],
    )


def reads():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import FOLD, REPOSITORY_LEVEL, Reads, What, _at

    return Reads(
        where=(*_at(REPOSITORY_LEVEL, "*release*", case=FOLD),),
        what=What("phrase"),
        binding="line",
        note=(
            "The lower-case base name holds release and ends with a doc suffix, so a release.yml workflow never counts."
            " Every such file is read, outside fenced code: (a) two or more numbered steps; (b) a line that names "
            "semver, Semantic Versioning or CalVer, or holds version beside major, minor, patch, bump or Conventional "
            "Commits; (c) a line that names a maintainer, a release manager or says who releases."
        ),
    )
