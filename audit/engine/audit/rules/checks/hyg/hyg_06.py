# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""HYG-06: SECURITY present."""

from __future__ import annotations

import re

from audit.evaluate import CheckOutcome
from audit.findings import Evidence, Severity, Verdict
from audit.rules.spec import declare
from audit.rules.checks.hyg._shared import _finding, _named_documents, _outcome

SPEC = declare("HYG-06", "SECURITY present", "A", Severity.COSMETIC, scored=False)


#: Words that stand for a value the owner has not supplied yet. Each counts as a whole word in any case, so the
#: implement recipe's ``TODO(owner)`` and the scaffolder's ``TODO-owner`` count, and a word such as ``todos`` does not.
PLACEHOLDER_WORDS = ("todo", "tbd", "fixme")

#: Filler phrases that count anywhere in a line, in any case.
PLACEHOLDER_PHRASES = ("placeholder", "lorem ipsum", "fill this in")

#: A template slot: ``<your-email>``, ``<your email>``, ``[your email]`` or ``<insert contact>``, in any case. A
#: Markdown link such as ``[your report](url)`` is link text, not a slot.
_SLOT_RE = re.compile(r"[<\[](?:your|insert)[\s_-][^<>\[\]\n]*(?:>|\](?!\())", re.IGNORECASE)

#: An address at a domain reserved for examples (RFC 2606): nobody reads that mailbox.
_EXAMPLE_ADDRESS_RE = re.compile(r"@example\.(?:com|org|net)\b", re.IGNORECASE)

_WORD_RE = re.compile(r"\b(?:" + "|".join(PLACEHOLDER_WORDS) + r")\b", re.IGNORECASE)
_PHRASE_RE = re.compile("|".join(re.escape(phrase) for phrase in PLACEHOLDER_PHRASES), re.IGNORECASE)

#: The placeholder patterns in the order a line is tried; the first that matches names the placeholder.
_PLACEHOLDER_PATTERNS = (_WORD_RE, _PHRASE_RE, _SLOT_RE, _EXAMPLE_ADDRESS_RE)


# ===========================================================================
# HYG-06 — SECURITY
# ===========================================================================


def _placeholder_line(text: str) -> tuple[int, str, str] | None:
    """The first line that holds a placeholder, as ``(line number, placeholder, line)``, or ``None``."""
    for number, line in enumerate(text.splitlines(), start=1):
        for pattern in _PLACEHOLDER_PATTERNS:
            match = pattern.search(line)
            if match is not None:
                return number, match.group(0), line.strip()
    return None


def check_hyg06(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = _named_documents(inventory, ("security",))
    if not found:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no SECURITY document",
            [
                _finding(
                    spec,
                    Verdict.FAIL,
                    "report a vulnerability responsibly",
                    "no SECURITY document exists at the root, under .github/, .gitlab/ or docs/",
                    remediation="Add SECURITY.md with a private disclosure channel and a response expectation.",
                ),
            ],
        )

    primary = found[0]
    text = inventory.read(primary)
    if text is None:
        return _outcome(spec, Verdict.UNKNOWN, f"{primary} present but not readable as text (binary or oversized)")

    placeholder = _placeholder_line(text)
    if placeholder is None:
        return _outcome(spec, Verdict.PASS, f"SECURITY present at {primary}")

    number, marker, line = placeholder
    shown = line if len(line) <= 80 else line[:77] + "..."
    reason = f"line {number} still holds the placeholder {marker!r}: {shown}"
    return _outcome(
        spec,
        Verdict.FAIL,
        f"{primary} holds placeholder text — {reason}",
        [
            _finding(
                spec,
                Verdict.FAIL,
                "report a vulnerability responsibly",
                f"{primary} exists but still holds placeholder text — {reason}",
                evidence=[Evidence(primary, number, "placeholder")],
                path=primary,
                remediation="Replace each placeholder with the owner's value: the private reporting channel "
                "and the response expectation.",
            ),
        ],
    )


def reads():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import REPOSITORY_LEVEL, Reads, What, _at

    return Reads(
        where=(*_at(REPOSITORY_LEVEL, "SECURITY*"),),
        what=What("word-list", (*PLACEHOLDER_WORDS, *PLACEHOLDER_PHRASES, "<your ...>", "@example.com")),
        binding="line",
        note=(
            "The base name starts with security, any case, and has a doc suffix or none. The first such file in path "
            "order is read. It fails on a placeholder in any line: the whole word todo, tbd or fixme in any case (so "
            "TODO(owner) counts), placeholder, lorem ipsum, fill this in, a slot such as <your-email>, [your email] or "
            "<insert contact>, or an address at example.com, example.org or example.net."
        ),
    )
