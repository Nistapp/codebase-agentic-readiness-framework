# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`HYG-06` reads the security policy it finds, and fails one that still holds placeholder text (ruleset 2026-12-04.2).

A placeholder is a whole word `todo`, `tbd` or `fixme` in any case (the implement recipe's `TODO(owner)` counts), the
phrase `placeholder`, `lorem ipsum` or `fill this in`, a template slot such as `<your-email>`, or an address at a
domain reserved for examples. The first security document in path order is read. The check is scored at severity
COSMETIC since ruleset 2026-12-04.6.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import support  # noqa: E402

from audit.rules.checks.hyg import check_hyg06  # noqa: E402
from audit.rules.registry import REGISTRY_BY_ID  # noqa: E402
from audit.scan import build_inventory  # noqa: E402
from audit.stack import detect_stack  # noqa: E402

CHECK_ID = "HYG-06"

#: The greenfield scaffold's security policy template, before the scaffolder fills `<your-email>`.
TEMPLATE = Path(__file__).resolve().parents[5] / "greenfield" / "templates" / "SECURITY.md"

FILLED = (
    "# Security policy\n\n## Report a vulnerability\n\n"
    "Do not open a public issue. Report it privately: on this repository's **Security** tab, choose\n"
    "**Report a vulnerability**, or email security@acme.dev.\n\n"
    "You will get a first answer within 3 working days.\n"
)


class Hyg06SecurityTests(unittest.TestCase):
    def run_check(self, files: dict[str, str | bytes]):
        """Run the check in-process (so coverage traces it) on a repository built from ``files``."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            support.write(root, "src/app.py", "print('hi')\n")
            for rel, content in files.items():
                if isinstance(content, bytes):
                    (root / rel).parent.mkdir(parents=True, exist_ok=True)
                    (root / rel).write_bytes(content)
                else:
                    support.write(root, rel, content)
            inventory = build_inventory(root)
            return check_hyg06(
                spec=REGISTRY_BY_ID[CHECK_ID],
                target=None,
                inventory=inventory,
                stack=detect_stack(inventory),
                components=None,
                session=None,
            )

    def test_a_filled_policy_passes(self):
        outcome = self.run_check({"SECURITY.md": FILLED})
        self.assertEqual(outcome.verdict.value, "PASS")
        self.assertEqual(outcome.summary, "SECURITY present at SECURITY.md")
        self.assertEqual(outcome.findings, [])

    def test_the_implement_recipes_todo_owner_fails_with_the_line(self):
        text = FILLED.replace("security@acme.dev", "TODO(owner)")
        outcome = self.run_check({"SECURITY.md": text})
        self.assertEqual(outcome.verdict.value, "FAIL")
        self.assertIn("line 6 still holds the placeholder 'TODO'", outcome.summary)
        self.assertIn("or email TODO(owner).", outcome.summary)
        finding = outcome.findings[0]
        self.assertEqual(finding.path, "SECURITY.md")
        self.assertEqual([(e.path, e.line, e.note) for e in finding.evidence], [("SECURITY.md", 6, "placeholder")])
        self.assertIn("report a vulnerability responsibly", finding.statement)

    def test_each_kind_of_placeholder_fails(self):
        cases = {
            "Response time: TBD.": "TBD",
            "fixme: name the mailbox": "fixme",
            "Mail TODO-owner.": "TODO",
            "This is placeholder text.": "placeholder",
            "Lorem ipsum dolor sit amet.": "Lorem ipsum",
            "Fill this in before release.": "Fill this in",
            "Email **`<your-email>`**.": "<your-email>",
            "Email <your security contact>.": "<your security contact>",
            "Email [your email].": "[your email]",
            "Email <insert_contact>.": "<insert_contact>",
            "Email security@example.org.": "@example.org",
        }
        for line, marker in cases.items():
            with self.subTest(line=line):
                outcome = self.run_check({"SECURITY.md": "# Security\n\n" + line + "\n"})
                self.assertEqual(outcome.verdict.value, "FAIL")
                self.assertIn(f"line 3 still holds the placeholder {marker!r}", outcome.summary)

    def test_words_that_only_look_like_placeholders_pass(self):
        for line in (
            "Send [your report](https://example.net/report) privately.",
            "We keep todos out of this file.",
            "Mail security@example.community.",
            "Versions < Latest are not supported.",
        ):
            with self.subTest(line=line):
                self.assertEqual(self.run_check({"SECURITY.md": FILLED + "\n" + line + "\n"}).verdict.value, "PASS")

    def test_a_long_line_is_shortened_in_the_summary(self):
        line = "Email TODO(owner) " + "and more words " * 10
        outcome = self.run_check({"SECURITY.md": line + "\n"})
        self.assertEqual(outcome.verdict.value, "FAIL")
        self.assertTrue(outcome.summary.endswith("..."), outcome.summary)

    def test_the_first_document_in_path_order_is_read(self):
        outcome = self.run_check({".github/SECURITY.md": "Email TODO(owner).\n", "SECURITY.md": FILLED})
        self.assertEqual(outcome.verdict.value, "FAIL")
        self.assertEqual(outcome.findings[0].path, ".github/SECURITY.md")

    def test_an_unreadable_document_is_unknown(self):
        outcome = self.run_check({"SECURITY.md": b"\x00\x01\x02binary"})
        self.assertEqual(outcome.verdict.value, "UNKNOWN")
        self.assertIn("not readable as text", outcome.summary)

    def test_no_document_still_fails(self):
        outcome = self.run_check({})
        self.assertEqual(outcome.verdict.value, "FAIL")
        self.assertEqual(outcome.summary, "no SECURITY document")

    def test_the_greenfield_template_passes_once_the_scaffolder_fills_or_drops_the_email(self):
        """The scaffolder puts the owner's email in, or drops the email line when it knows none."""
        template = TEMPLATE.read_text(encoding="utf-8")
        self.assertEqual(self.run_check({"SECURITY.md": template}).verdict.value, "FAIL", "the raw slot counts")
        filled = template.replace("<your-email>", "ada@acme.dev")
        dropped = "".join(line for line in template.splitlines(keepends=True) if "<your-email>" not in line)
        for name, text in (("filled", filled), ("dropped", dropped)):
            with self.subTest(email=name):
                outcome = self.run_check({"SECURITY.md": text})
                self.assertEqual(outcome.verdict.value, "PASS", outcome.summary)
                self.assertIn("Report a vulnerability", text)

    def test_the_check_is_scored_cosmetic_and_implemented(self):
        spec = REGISTRY_BY_ID[CHECK_ID]
        self.assertEqual((spec.scored, spec.severity.value, spec.status), (True, "COSMETIC", "implemented"))

    def test_the_result_is_the_same_on_two_runs(self):
        files: dict[str, str | bytes] = {"SECURITY.md": "Email TODO(owner).\nAnswer within TBD days.\n"}
        first, second = self.run_check(files), self.run_check(files)
        self.assertEqual((first.verdict, first.summary), (second.verdict, second.summary))


if __name__ == "__main__":
    unittest.main()
