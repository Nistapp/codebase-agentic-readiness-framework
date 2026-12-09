# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`HYG-08` reads the release documents it finds for the three items of a release-process page (ruleset 2026-12-04.3).

The items are the steps that cut a release (two or more numbered steps), how the version is chosen (a named scheme, or
the word version beside major, minor, patch, bump or Conventional Commits) and who releases (a maintainer, a release
manager, or "who releases"). Text in a fenced code block never counts. All three is `PASS`, one or two `PARTIAL`, none
`FAIL`. The check is scored at severity COSMETIC since ruleset 2026-12-04.6.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import support  # noqa: E402

from audit.rules.checks.hyg import check_hyg08  # noqa: E402
from audit.rules.registry import REGISTRY_BY_ID  # noqa: E402
from audit.scan import build_inventory  # noqa: E402
from audit.stack import detect_stack  # noqa: E402

CHECK_ID = "HYG-08"

REPOSITORY = Path(__file__).resolve().parents[5]

#: The greenfield scaffold's release-process page and this repository's own.
TEMPLATE = REPOSITORY / "greenfield" / "templates" / "RELEASE_PROCESS.md"
OWN_PAGE = REPOSITORY / "RELEASE_PROCESS.md"

STEPS = "## Release steps\n\n1. Merge the release pull request.\n2. Check the tag and the GitHub release.\n"
VERSIONING = "## Versioning\n\nThe version follows Semantic Versioning.\n"
RELEASER = "## Who releases\n\nThe maintainer cuts each release.\n"
FULL = "# Release process\n\n" + STEPS + "\n" + VERSIONING + "\n" + RELEASER

RELEASE_NOTES = "# Release notes\n\n## 1.1.0\n\n- Added the export command.\n\n## 1.0.0\n\n- First public release.\n"


class Hyg08ReleaseTests(unittest.TestCase):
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
            return check_hyg08(
                spec=REGISTRY_BY_ID[CHECK_ID],
                target=None,
                inventory=inventory,
                stack=detect_stack(inventory),
                components=None,
                session=None,
            )

    def test_a_page_with_the_three_items_passes_and_names_their_lines(self):
        outcome = self.run_check({"RELEASE_PROCESS.md": FULL})
        self.assertEqual(outcome.verdict.value, "PASS")
        self.assertEqual(
            outcome.summary,
            "RELEASE_PROCESS.md holds the steps that cut a release, how the version is chosen, who releases "
            "(2 numbered steps at RELEASE_PROCESS.md:5; versioning at RELEASE_PROCESS.md:10; "
            "who releases at RELEASE_PROCESS.md:12)",
        )
        self.assertEqual(outcome.findings, [])

    def test_release_notes_alone_fail(self):
        outcome = self.run_check({"RELEASE_NOTES.md": RELEASE_NOTES})
        self.assertEqual(outcome.verdict.value, "FAIL")
        self.assertEqual(
            outcome.summary,
            "RELEASE_NOTES.md holds 0 of 3 release-process items; missing: the steps that cut a release; "
            "how the version is chosen; who releases",
        )
        finding = outcome.findings[0]
        self.assertEqual(finding.path, "RELEASE_NOTES.md")
        self.assertEqual([(e.path, e.line) for e in finding.evidence], [("RELEASE_NOTES.md", 1)])
        self.assertIn("know how a release is cut", finding.statement)

    def test_a_page_with_some_items_is_partial_and_names_the_missing_ones(self):
        cases = {
            "steps only": (STEPS, ["how the version is chosen", "who releases"]),
            "versioning only": (VERSIONING, ["the steps that cut a release", "who releases"]),
            "releaser only": (RELEASER, ["the steps that cut a release", "how the version is chosen"]),
            "steps and releaser": (STEPS + "\n" + RELEASER, ["how the version is chosen"]),
        }
        for name, (text, missing) in cases.items():
            with self.subTest(case=name):
                outcome = self.run_check({"docs/release-process.md": "# Release process\n\n" + text})
                self.assertEqual(outcome.verdict.value, "PARTIAL")
                self.assertTrue(outcome.summary.endswith("missing: " + "; ".join(missing)), outcome.summary)
                self.assertEqual(outcome.findings[0].verdict.value, "PARTIAL")

    def test_one_numbered_step_is_not_a_procedure(self):
        text = "# Release\n\n1. Tag the commit.\n\n" + VERSIONING + RELEASER
        outcome = self.run_check({"RELEASE.md": text})
        self.assertEqual(outcome.verdict.value, "PARTIAL")
        self.assertIn("missing: the steps that cut a release", outcome.summary)

    def test_each_form_of_a_versioning_rule_counts(self):
        for line in (
            "We use semver.",
            "Versions follow CalVer.",
            "A feat: commit gives a MINOR version.",
            "Release Please picks the next version from Conventional Commits.",
            "The version bump lands on main.",
        ):
            with self.subTest(line=line):
                outcome = self.run_check({"RELEASE.md": STEPS + RELEASER + line + "\n"})
                self.assertEqual(outcome.verdict.value, "PASS", outcome.summary)

    def test_a_version_number_alone_is_not_a_versioning_rule(self):
        outcome = self.run_check({"RELEASE.md": STEPS + RELEASER + "This page applies from version 2.0.\n"})
        self.assertEqual(outcome.verdict.value, "PARTIAL")

    def test_each_form_of_a_releaser_counts(self):
        for line in ("Maintainers tag the release.", "The release manager signs off.", "Who releases: Ada."):
            with self.subTest(line=line):
                outcome = self.run_check({"RELEASE.md": STEPS + VERSIONING + line + "\n"})
                self.assertEqual(outcome.verdict.value, "PASS", outcome.summary)

    def test_text_in_a_fenced_block_never_counts(self):
        fenced = "# Release\n\n```text\n1. tag\n2. push\nThe maintainer uses semver.\n```\n"
        outcome = self.run_check({"RELEASE.md": fenced})
        self.assertEqual(outcome.verdict.value, "FAIL")

    def test_items_count_across_every_release_document(self):
        files: dict[str, str | bytes] = {
            "RELEASE_NOTES.md": RELEASE_NOTES + VERSIONING,
            "docs/release-steps.md": STEPS + RELEASER,
        }
        outcome = self.run_check(files)
        self.assertEqual(outcome.verdict.value, "PASS", outcome.summary)
        self.assertIn("RELEASE_NOTES.md, docs/release-steps.md holds", outcome.summary)

    def test_a_release_workflow_is_not_a_document(self):
        outcome = self.run_check({".github/workflows/release.yml": "name: release\n"})
        self.assertEqual(outcome.verdict.value, "FAIL")
        self.assertEqual(outcome.summary, "no release document")

    def test_the_remediation_names_a_file_the_check_reads(self):
        remediation = self.run_check({}).findings[0].remediation
        self.assertIn("RELEASE_PROCESS.md", remediation)
        for name in ("RELEASE_PROCESS.md", "docs/release-process.md"):
            with self.subTest(name=name):
                self.assertEqual(self.run_check({name: FULL}).verdict.value, "PASS")

    def test_an_unreadable_document_is_unknown(self):
        outcome = self.run_check({"RELEASE.md": b"\x00\x01\x02binary"})
        self.assertEqual(outcome.verdict.value, "UNKNOWN")
        self.assertIn("not readable as text", outcome.summary)

    def test_an_unreadable_document_beside_a_readable_one_is_skipped(self):
        outcome = self.run_check({"RELEASE.md": FULL, "RELEASE.txt": b"\x00\x01\x02binary"})
        self.assertEqual(outcome.verdict.value, "PASS")
        self.assertTrue(outcome.summary.startswith("RELEASE.md holds"), outcome.summary)

    def test_the_greenfield_template_and_this_repositorys_page_pass(self):
        for path in (TEMPLATE, OWN_PAGE):
            with self.subTest(page=str(path.relative_to(REPOSITORY))):
                outcome = self.run_check({"RELEASE_PROCESS.md": path.read_text(encoding="utf-8")})
                self.assertEqual(outcome.verdict.value, "PASS", outcome.summary)

    def test_the_check_is_scored_cosmetic_and_implemented(self):
        spec = REGISTRY_BY_ID[CHECK_ID]
        self.assertEqual((spec.scored, spec.severity.value, spec.status), (True, "COSMETIC", "implemented"))

    def test_the_result_is_the_same_on_two_runs(self):
        files: dict[str, str | bytes] = {"RELEASE.md": STEPS, "docs/RELEASE_NOTES.md": RELEASE_NOTES}
        first, second = self.run_check(files), self.run_check(files)
        self.assertEqual((first.verdict, first.summary), (second.verdict, second.summary))


if __name__ == "__main__":
    unittest.main()
