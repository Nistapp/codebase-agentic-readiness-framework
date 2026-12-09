# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""HYG-10: License present."""

from __future__ import annotations

import re

from audit.evaluate import CheckOutcome
from audit.findings import Severity, Verdict
from audit.rules.spec import declare
from audit.rules.checks._common import root_readme
from audit.rules.checks.hyg._shared import _finding, _named_documents, _outcome

SPEC = declare("HYG-10", "License present", "A", Severity.COSMETIC)

#: A line of the root README that leaves the licence to the owner as a step still to take: "Choose a license",
#: "pick a licence", "select the license", in any case. The greenfield scaffold's README says "Choose a license and add
#: a `LICENSE` file", because no tool picks a licence for the owner (a protective default). The line counts only when
#: it is an instruction: it opens with the verb, after an optional list marker (``-``, ``*``, ``+``, ``1.``, ``1)``),
#: task box (``[ ]``) or emphasis (``**``, ``_``). Prose that only mentions the choice ("This guide explains how to
#: choose a license") does not count, so a README without a licence step keeps its FAIL and its finding.
_LICENCE_PENDING_RE = re.compile(
    r"\s*(?:(?:[-*+]|\d+[.)])\s+)?(?:\[[ xX]\]\s+)?(?:\*\*|__|\*|_)?"
    r"(?:choose|pick|select)\s+(?:a|the|your)\s+licen[cs]e\b",
    re.IGNORECASE,
)

_FENCE_RE = re.compile(r"^\s*(?:```|~~~)")


# ===========================================================================
# HYG-10 — license
# ===========================================================================


def _licence_pending_line(text: str) -> int | None:
    """The number of the first instruction line outside fenced code that leaves the licence to the owner, or None."""
    fenced = False
    for number, line in enumerate(text.splitlines(), start=1):
        if _FENCE_RE.match(line):
            fenced = not fenced
            continue
        if not fenced and _LICENCE_PENDING_RE.match(line):
            return number
    return None


def check_hyg10(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = _named_documents(inventory, ("license", "licence", "copying", "copyright", "unlicense"), root_only=True)
    if found:
        return _outcome(spec, Verdict.PASS, f"license present at {found[0]}")

    # No licence file. When the README records the licence as the owner's step still to take, the terms are an open
    # decision that no tool may make, so the verdict is UNKNOWN: it earns no credit, as a FAIL earns none, but it does
    # not report the owner's pending choice as a defect.
    readme = root_readme(inventory)
    text = inventory.read(readme) if readme else None
    pending = _licence_pending_line(text) if text else None
    if readme and pending is not None:
        return _outcome(
            spec,
            Verdict.UNKNOWN,
            f"no license file at the repository root; {readme}:{pending} leaves the licence to the owner, so the "
            "terms are not settled yet",
        )

    return _outcome(
        spec,
        Verdict.FAIL,
        "no license file at the repository root",
        [
            _finding(
                spec,
                Verdict.FAIL,
                "know the terms under which the code may be used",
                "no LICENSE (or COPYING) file exists at the repository root",
                remediation="Add a LICENSE file; choose one deliberately rather than defaulting "
                "to all rights reserved.",
            ),
        ],
    )


def reads():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import GLOB, Reads, What, _at

    return Reads(
        where=(*_at(GLOB, "LICENSE*", "LICENCE*", "COPYING*", "COPYRIGHT*", "UNLICENSE*", "README*"),),
        what=What("exists"),
        binding="file",
        note=(
            "Root files only, any case, with a doc suffix or none. With no licence file, the root README is read for an "
            "instruction line outside fenced code that leaves the licence to the owner (the line, after an optional "
            "list marker, task box or emphasis, opens with choose, pick or select, then a, the or your, then license "
            "or licence, any case): that is UNKNOWN, not FAIL."
        ),
    )
