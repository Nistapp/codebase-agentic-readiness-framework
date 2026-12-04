# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`DOC-02` needs the plain-language and form sections of the style guide (ruleset 2026-12-04.1).

The check runs in-process on built repositories, so coverage traces it. Each section counts by a heading or by a
link whose ``#`` fragment names it; text in a fenced block or a code span never counts.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import support  # noqa: E402
from audit.rules.checks.doc import SECTIONS, check_doc02, missing_sections  # noqa: E402
from audit.rules.registry import REGISTRY_BY_ID  # noqa: E402
from audit.scan import build_inventory  # noqa: E402
from audit.stack import detect_stack  # noqa: E402

NAMES = "# AGENTS.md\n\nAuthoring rules live in `docs/STYLE_GUIDE.md`.\n"
BOTH = "# Style guide\n\n## 8. Plain Language\n\nShort.\n\n### 3.1 Form follows content\n\nLists.\n"


def labels(text: str) -> list[str]:
    return [section.label for section in missing_sections(text)]


class MissingSectionsTests(unittest.TestCase):
    def test_the_two_sections_in_finding_order(self):
        self.assertEqual([section.label for section in SECTIONS], ["plain-language", "form"])

    def test_numbered_headings_in_any_case_count(self):
        self.assertEqual(labels(BOTH), [])
        self.assertEqual(labels("## PLAIN-LANGUAGE rules\n\n# Form Follows Content #\n"), [])

    def test_a_page_with_neither_misses_both(self):
        self.assertEqual(labels("# Style guide\n\n## Sentences\n\nShort.\n"), ["plain-language", "form"])

    def test_link_fragments_count(self):
        text = (
            '## Writing\n\nSee [the rules](COMMUNICATION_RULES.md#2-plain-language-rules "title").\n\n'
            "[form]: STYLE.md#31-form-follows-content\n"
        )
        self.assertEqual(labels(text), [])

    def test_a_link_without_a_fragment_or_only_link_text_does_not_count(self):
        text = "[Plain language](COMMUNICATION_RULES.md) and [form follows content](RULES.md)\n"
        self.assertEqual(labels(text), ["plain-language", "form"])

    def test_body_text_is_not_a_heading(self):
        self.assertEqual(labels("Plain language matters. Form follows content.\n"), ["plain-language", "form"])

    def test_whole_words_only(self):
        self.assertEqual(labels("## Plain languages\n\n## Platform follows contents\n"), ["plain-language", "form"])

    def test_fenced_blocks_and_code_spans_do_not_count(self):
        text = (
            "```markdown\n## Plain language\n```\n\n"
            "~~~\n## Form follows content\n~~~\n\n"
            "Write `[x](a.md#plain-language)` like this.\n"
        )
        self.assertEqual(labels(text), ["plain-language", "form"])


class Doc02VerdictTests(unittest.TestCase):
    def check(self, files: dict[str, str]):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel, text in files.items():
                support.write(root, rel, text)
            inventory = build_inventory(root)
            return check_doc02(
                spec=REGISTRY_BY_ID["DOC-02"],
                target=None,
                inventory=inventory,
                stack=detect_stack(inventory),
                components=None,
                session=None,
            )

    def test_named_with_both_sections_passes(self):
        outcome = self.check({"AGENTS.md": NAMES, "docs/STYLE_GUIDE.md": BOTH})
        self.assertEqual(outcome.verdict.value, "PASS")
        self.assertEqual(outcome.summary, "docs/STYLE_GUIDE.md present and named in AGENTS.md")
        self.assertEqual(outcome.findings, [])

    def test_named_with_one_section_is_partial_and_names_the_missing_one(self):
        outcome = self.check({"AGENTS.md": NAMES, "docs/STYLE_GUIDE.md": "## Plain language\n\nShort.\n"})
        self.assertEqual(outcome.verdict.value, "PARTIAL")
        self.assertEqual(outcome.summary, "docs/STYLE_GUIDE.md exists but it has no form section")
        (finding,) = outcome.findings
        self.assertEqual(finding.verdict.value, "PARTIAL")
        self.assertEqual([item.path for item in finding.evidence], ["docs/STYLE_GUIDE.md"])
        self.assertIn('the "Form follows content" section to docs/STYLE_GUIDE.md', finding.remediation)
        self.assertIn("find the plain-language and form rules", finding.statement)

    def test_unnamed_with_both_sections_keeps_its_partial(self):
        outcome = self.check({"AGENTS.md": "# AGENTS.md\n\nNo guide.\n", "docs/STYLE_GUIDE.md": BOTH})
        self.assertEqual(outcome.verdict.value, "PARTIAL")
        self.assertEqual(outcome.summary, "docs/STYLE_GUIDE.md exists but AGENTS.md does not name it")
        (finding,) = outcome.findings
        self.assertEqual(
            finding.remediation, "Name docs/STYLE_GUIDE.md as canonical from the instruction file (see AGT-03)."
        )

    def test_unnamed_and_missing_both_names_every_gap(self):
        outcome = self.check({"docs/STYLE_GUIDE.md": "# Style guide\n"})
        self.assertEqual(outcome.verdict.value, "PARTIAL")
        self.assertEqual(
            outcome.summary,
            "docs/STYLE_GUIDE.md exists but no instruction file names it, and it has no plain-language or form section",
        )
        (finding,) = outcome.findings
        self.assertIn("(see AGT-03).", finding.remediation)
        self.assertIn('"Plain language" and "Form follows content" sections', finding.remediation)

    def test_named_but_unreadable_is_unknown(self):
        outcome = self.check({"AGENTS.md": NAMES, "docs/STYLE_GUIDE.md": "\x00binary\x00"})
        self.assertEqual(outcome.verdict.value, "UNKNOWN")
        self.assertIn("cannot be read", outcome.summary)

    def test_unnamed_and_unreadable_is_partial_for_the_name(self):
        outcome = self.check({"AGENTS.md": "# AGENTS.md\n", "docs/STYLE_GUIDE.md": "\x00binary\x00"})
        self.assertEqual(outcome.verdict.value, "PARTIAL")
        self.assertEqual(outcome.summary, "docs/STYLE_GUIDE.md exists but AGENTS.md does not name it")

    def test_absent_still_fails(self):
        outcome = self.check({"AGENTS.md": NAMES, "docs/README.md": "# Docs\n"})
        self.assertEqual(outcome.verdict.value, "FAIL")


if __name__ == "__main__":
    unittest.main()
