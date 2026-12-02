# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The recipes' short copy of the communication rules agrees with the source on the facts a reader acts on.

``audit/prompts/talking-to-the-user.md`` is loaded into context on every audit and implement run, so it stays
short and hand-kept: it rewords the rules for a recipe run. This test pins what must not drift from
``docs/COMMUNICATION_RULES.md``: the sentence limits (rule 2), the vague-word list (rule 6), the status-report and
done-report headings (sections 4.1 and 4.2) and the decision-request elements (section 5). The "`DOC-05` Docs are
readable" entry of ``audit/checks/03-documentation-contract.md`` states the limits and the words too, so it is
compared as well. Each failure names the place and what differs.
"""

from __future__ import annotations

import re
import unittest

import _dev_paths
import test_prose_rules_agree as prose_rules

REPO = _dev_paths.REPO
PAGE = REPO / "audit" / "prompts" / "talking-to-the-user.md"
PAGE_NAME = "audit/prompts/talking-to-the-user.md"
CHECK_PAGE = REPO / "audit" / "checks" / "03-documentation-contract.md"
CHECK_NAME = "audit/checks/03-documentation-contract.md, DOC-05"


def _section(text: str, heading: str, next_heading: str, place: str) -> str:
    """The text from the line ``heading`` to the line ``next_heading``; each must occur once, in that order."""
    start = prose_rules._one(rf"^{re.escape(heading)}$", text, f"{place}: heading {heading!r}", re.M).end()
    end = prose_rules._one(rf"^{re.escape(next_heading)}$", text, f"{place}: heading {next_heading!r}", re.M).start()
    if end <= start:
        raise AssertionError(f"{place}: {next_heading!r} comes before {heading!r}; the shape changed")
    return text[start:end]


def _bold_labels(text: str, pattern: str, place: str) -> list[str]:
    labels = re.findall(pattern, text, re.M)
    if len(labels) < 3:
        raise AssertionError(f"{place}: found only {labels!r}; the shape changed")
    return labels


def _source() -> str:
    return prose_rules._text(prose_rules.RULES)


def _page() -> str:
    return prose_rules._text(PAGE)


def _page_limits_and_words() -> prose_rules.Place:
    text = _page()
    two = prose_rules._one(r"^2\. \*\*Short sentences\.\*\*[^\n]*$", text, PAGE_NAME + " rule 2", re.M).group(0)
    step = prose_rules._one(r"At most (\d+) words in a step", two, PAGE_NAME + " rule 2").group(1)
    other = prose_rules._one(r"At most (\d+) words in other text", two, PAGE_NAME + " rule 2").group(1)
    six = prose_rules._one(
        r"^6\. \*\*No vague or padded words:\*\*.*?(?=\n\d+\. )", text, PAGE_NAME + " rule 6", re.M | re.S
    ).group(0)
    words = re.findall(r"`([^`]+)`", six)
    if len(words) < 5:
        raise AssertionError(f"{PAGE_NAME} rule 6: found only {words!r}; the shape changed")
    return (int(other), int(step)), prose_rules._normalise(words)


def _check_limits_and_words() -> prose_rules.Place:
    page = prose_rules._text(CHECK_PAGE)
    start = prose_rules._one(r"^## DOC-05 — Docs are readable$", page, CHECK_NAME, re.M).end()
    following = re.search(r"^## ", page[start:], re.M)
    text = page[start : start + following.start()] if following else page[start:]
    limits = prose_rules._one(
        r"A sentence over (\d+) words is long \(over (\d+) in a\s+numbered step\)", text, CHECK_NAME
    )
    block = prose_rules._one(r"These words are vague: (.*?)\. An\b", text, CHECK_NAME, re.S).group(1)
    words = re.findall(r"`([^`]+)`", block)
    if len(words) < 5:
        raise AssertionError(f"{CHECK_NAME}: found only {words!r}; the shape changed")
    return (int(limits.group(1)), int(limits.group(2))), prose_rules._normalise(words)


class RecipeRulesAgree(unittest.TestCase):
    def test_the_limits_and_the_vague_words_agree_with_rules_2_and_6(self) -> None:
        source_limits, source_words = prose_rules._rules()
        places = {PAGE_NAME: _page_limits_and_words(), CHECK_NAME: _check_limits_and_words()}
        for place, (limits, words) in places.items():
            with self.subTest(place=place):
                self.assertEqual(limits, source_limits, f"{place}: (sentence, step) limits differ from rule 2")
                self.assertEqual(sorted(words - source_words), [], f"{place}: words that rule 6 does not name")
                self.assertEqual(sorted(source_words - words), [], f"{place}: words of rule 6 it lacks")

    def test_the_status_report_has_the_headings_of_section_4_1(self) -> None:
        label = r"^- \*\*([^*]+):\*\*"
        source = _section(_source(), "### 4.1 Status report", "### 4.2 Done report", "COMMUNICATION_RULES.md")
        page = _section(_page(), "## Status report", "## Done report and pull request description", PAGE_NAME)
        self.assertEqual(
            _bold_labels(page, label, PAGE_NAME),
            _bold_labels(source, label, "COMMUNICATION_RULES.md 4.1"),
            f"{PAGE_NAME}: the status-report headings differ from COMMUNICATION_RULES.md 4.1",
        )

    def test_the_done_report_has_the_headings_of_section_4_2(self) -> None:
        source = _section(_source(), "### 4.2 Done report", "### 4.3 Evidence labels", "COMMUNICATION_RULES.md")
        page = _section(_page(), "## Done report and pull request description", "## Decision requests", PAGE_NAME)
        self.assertEqual(
            _bold_labels(page, r"^## (.+)$", PAGE_NAME),
            _bold_labels(source, r"^- \*\*([^*]+):\*\*", "COMMUNICATION_RULES.md 4.2"),
            f"{PAGE_NAME}: the done-report headings differ from COMMUNICATION_RULES.md 4.2",
        )

    def test_the_decision_request_has_the_elements_of_section_5(self) -> None:
        label = r"^\d\. \*\*([^*]+):\*\*"
        source = _section(
            _source(), "## 5. Decision requests", "## 6. Where these rules apply", "COMMUNICATION_RULES.md"
        )
        page = _section(_page(), "## Decision requests", "## Intake questions (audit Stage 0)", PAGE_NAME)
        self.assertEqual(
            _bold_labels(page, label, PAGE_NAME),
            _bold_labels(source, label, "COMMUNICATION_RULES.md 5"),
            f"{PAGE_NAME}: the decision-request elements differ from COMMUNICATION_RULES.md 5",
        )

    def test_the_page_parser_reads_the_whole_list(self) -> None:
        # Guards the parser: it must read the full list on the page, not pass on a shape it cannot read.
        (limits, words), (_source_limits, source_words) = _page_limits_and_words(), prose_rules._rules()
        self.assertIn("utilise", words)
        self.assertEqual(words, source_words)
        self.assertEqual(limits, (25, 20))


if __name__ == "__main__":
    unittest.main()
