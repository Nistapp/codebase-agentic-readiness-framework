# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The four places that state the prose limits and the vague-word list agree.

The places are: rules 2 and 6 of ``docs/COMMUNICATION_RULES.md`` (the source of truth), ``dev/prose_check.py``, the
engine's ``DOC-05`` port (``audit/engine/audit/rules/checks/_prose.py``) and the greenfield script
``docs-prose.mjs``. This test reads the engine file and the script as text, so no dev check imports engine code. The
Python pairs are also compared by value in ``test_prose_engine_parity.py`` and ``test_prose_template_parity.py``; this
test adds the Markdown rule and the ``.mjs`` script, and it fails with the place and the words that differ.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

import _dev_paths
import prose_check as pc

REPO = _dev_paths.REPO
RULES = REPO / "docs" / "COMMUNICATION_RULES.md"
ENGINE_PROSE = REPO / "audit" / "engine" / "audit" / "rules" / "checks" / "_prose.py"
MJS = REPO / "greenfield" / "templates" / "scripts" / "docs-prose.mjs"

# KNOWN GAP, pinned on purpose: the three code lists also flag the British spelling "utilise"; rule 6 names only
# "utilize". The owner decides whether the rule gains the word or the lists lose it. Changing the rule or the engine
# list changes documented behaviour or audit results, so this test only holds the gap: it fails if the gap grows or
# closes, and then this constant is removed or updated.
CODE_ONLY_WORDS = frozenset({"utilise"})

Place = tuple[tuple[int, int], frozenset[str]]


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _one(pattern: str, text: str, place: str, flags: int = 0) -> re.Match[str]:
    found = list(re.finditer(pattern, text, flags))
    if len(found) != 1:
        raise AssertionError(
            f"{place}: expected exactly one match of /{pattern}/, found {len(found)}; the shape changed"
        )
    return found[0]


def _normalise(words: list[str]) -> frozenset[str]:
    # Rule 6 writes "etc." with its full stop; the code lists write "etc" (the matcher adds the boundary). Case is
    # folded because every matcher is case-insensitive.
    return frozenset(w.strip().lower().removesuffix(".") for w in words)


def _rules() -> Place:
    text = _text(RULES)
    place = "docs/COMMUNICATION_RULES.md"
    two = _one(r"^2\. \*\*Short sentences\.?\*\*[^\n]*\n[^\n]*$", text, place + " rule 2", re.M).group(0)
    step = _one(r"At most (\d+) words in a step", two, place + " rule 2").group(1)
    other = _one(r"At most (\d+) words in other text", two, place + " rule 2").group(1)
    six = _one(
        r"^6\. \*\*No vague or padded words\.?\*\*.*?(?=\n\n|\n\d+\. )", text, place + " rule 6", re.M | re.S
    ).group(0)
    words = re.findall(r"`([^`]+)`", six)
    if len(words) < 5:
        raise AssertionError(f"{place} rule 6: found only {words!r}; the shape changed")
    return (int(other), int(step)), _normalise(words)


def _py_constants(path: Path) -> Place:
    text = _text(path)
    place = str(path.relative_to(REPO))
    other = int(_one(r"^MAX_WORDS = (\d+)$", text, place, re.M).group(1))
    step = int(_one(r"^MAX_WORDS_STEP = (\d+)$", text, place, re.M).group(1))
    block = _one(r"^VAGUE\b[^=]*= \((.*?)\n\)", text, place, re.M | re.S).group(1)
    return (other, step), _normalise(re.findall(r'"([^"]+)"', block))


def _mjs_constants() -> Place:
    text = _text(MJS)
    place = "greenfield/templates/scripts/docs-prose.mjs"
    other = int(_one(r"^export const MAX_WORDS = (\d+);$", text, place, re.M).group(1))
    step = int(_one(r"^export const MAX_WORDS_STEP = (\d+);$", text, place, re.M).group(1))
    block = _one(r"^export const VAGUE = \[(.*?)\];", text, place, re.M | re.S).group(1)
    return (other, step), _normalise(re.findall(r"'([^']+)'", block))


def _places() -> dict[str, Place]:
    return {
        "dev/prose_check.py": _py_constants(REPO / "dev" / "prose_check.py"),
        "audit/engine/audit/rules/checks/_prose.py": _py_constants(ENGINE_PROSE),
        "greenfield/templates/scripts/docs-prose.mjs": _mjs_constants(),
    }


class ProseRulesAgree(unittest.TestCase):
    def test_the_text_parser_reads_what_an_import_reads(self) -> None:
        # Guards the parser itself: it must find what an import finds.
        (other, step), words = _py_constants(REPO / "dev" / "prose_check.py")
        self.assertEqual((other, step), (pc.MAX_WORDS, pc.MAX_WORDS_STEP))
        self.assertEqual(words, _normalise(list(pc.VAGUE)))

    def test_every_place_holds_the_limits_of_rule_2(self) -> None:
        source, _ = _rules()
        for place, (limits, _words) in _places().items():
            with self.subTest(place=place):
                self.assertEqual(
                    limits,
                    source,
                    f"{place}: (sentence, step) limits {limits} differ from COMMUNICATION_RULES.md {source}",
                )

    def test_every_place_holds_the_vague_words_of_rule_6(self) -> None:
        _, source = _rules()
        for place, (_limits, words) in _places().items():
            with self.subTest(place=place):
                extra = words - source
                missing = source - words
                self.assertEqual(
                    extra,
                    CODE_ONLY_WORDS,
                    f"{place}: words beyond rule 6 are {sorted(extra)}, the pinned gap is {sorted(CODE_ONLY_WORDS)}",
                )
                self.assertEqual(missing, frozenset(), f"{place}: words of rule 6 it lacks: {sorted(missing)}")


if __name__ == "__main__":
    unittest.main()
