# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""HYG checks against their fixtures, and how their verdicts enter the score.

The `HYG` pack is scored since ruleset 2026-12-04.6, every check at severity COSMETIC: a `HYG` verdict enters
`summary.phase1_score` with weight 1, and none can add a blocker. `HYG-07` is the only time-sensitive rule; it dates
the changelog from the repository's own git history and returns `UNKNOWN` when git cannot answer, so these fixtures
never need git.

`ScoreTests` proves both halves. In-process over the `AuditResult.score` property: an informational outcome
(`NAV-04`) still never moves the score, and a `HYG` outcome does. End to end: flipping a single `HYG` verdict, while
every other check sees exactly the same repository truth, raises the score and leaves the blocker count alone.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import support  # noqa: E402

from audit.evaluate import AuditResult, CheckOutcome  # noqa: E402
from audit.findings import Severity, Verdict  # noqa: E402
from audit.rules.checks.hyg.hyg_10 import _licence_pending_line  # noqa: E402
from audit.rules.registry import REGISTRY_BY_ID  # noqa: E402

#: Every engine HYG check; HYG-12 is reserved for a planned release-provenance check.
HYG_IDS = tuple(f"HYG-{n:02d}" for n in range(1, 14) if n != 12)

#: fixture directory -> {check id: expected verdict}
FIXTURES: dict[str, dict[str, str]] = {
    "hyg-01-placeholder-readme": {"HYG-01": "FAIL", "HYG-10": "FAIL"},
    "hyg-06-placeholder-security": {"HYG-06": "FAIL"},
    "hyg-08-release-notes-only": {"HYG-08": "FAIL"},
    "hyg-09-uncovered-ecosystem": {"HYG-09": "PARTIAL"},
    "hyg-09-target-branch-trap": {"HYG-09": "PARTIAL"},
    "hyg-10-no-license": {"HYG-01": "PASS", "HYG-10": "FAIL"},
    "hyg-10-licence-pending": {"HYG-01": "PASS", "HYG-10": "UNKNOWN"},
    "hyg-11-no-source-branch-check": {"HYG-11": "PARTIAL"},
    "hyg-13-thin-contributing": {"HYG-05": "PASS", "HYG-13": "FAIL"},
    "hyg-minimal": {
        "HYG-01": "FAIL",
        "HYG-02": "FAIL",
        "HYG-03": "FAIL",
        "HYG-04": "FAIL",
        "HYG-05": "FAIL",
        "HYG-06": "FAIL",
        "HYG-07": "FAIL",
        "HYG-08": "FAIL",
        "HYG-09": "FAIL",
        "HYG-10": "FAIL",
        "HYG-11": "UNKNOWN",
        "HYG-13": "UNKNOWN",
    },
}


class HygFixtureTests(unittest.TestCase):
    def test_each_fixture_reports_its_documented_verdict(self):
        for name, expected in FIXTURES.items():
            with self.subTest(fixture=name):
                report = support.run_audit(support.fixture(name))
                verdicts = support.verdicts(report)
                for check, verdict in expected.items():
                    self.assertEqual(verdicts[check], verdict, f"{name}: {check}")

    def test_placeholder_readme_is_rejected_as_a_stub(self):
        report = support.run_audit(support.fixture("hyg-01-placeholder-readme"))
        check = next(c for c in report["checks"] if c["id"] == "HYG-01")
        self.assertEqual(check["verdict"], "FAIL")
        self.assertIn("placeholder", check["summary"])

    def test_missing_license_names_the_root(self):
        report = support.run_audit(support.fixture("hyg-10-no-license"))
        check = next(c for c in report["checks"] if c["id"] == "HYG-10")
        self.assertEqual(check["verdict"], "FAIL")
        self.assertIn("license", check["summary"].lower())

    def test_a_licence_left_to_the_owner_is_unknown_with_no_finding(self):
        report = support.run_audit(support.fixture("hyg-10-licence-pending"))
        check = next(c for c in report["checks"] if c["id"] == "HYG-10")
        self.assertEqual(check["verdict"], "UNKNOWN")
        self.assertIn("README.md:14 leaves the licence to the owner", check["summary"])
        self.assertNotIn("HYG-10", support.finding_checks(report))

    def test_branch_protection_is_unknown_without_a_recognised_provider(self):
        report = support.run_audit(support.fixture("hyg-minimal"))
        self.assertEqual(support.verdicts(report)["HYG-11"], "UNKNOWN")


class LicencePendingLineTests(unittest.TestCase):
    """``HYG-10``'s reading of a README line that leaves the licence to the owner, in-process."""

    def test_the_scaffold_step_counts(self):
        text = "# App\n\n1. Choose a license and add a `LICENSE` file, then set the `license` field.\n"
        self.assertEqual(_licence_pending_line(text), 3)

    def test_each_verb_and_spelling_counts_in_any_case(self):
        for line in ("PICK A LICENCE first.", "Select the license for the code.", "choose your licence"):
            with self.subTest(line=line):
                self.assertEqual(_licence_pending_line(f"intro\n{line}\n"), 2)

    def test_a_line_in_fenced_code_does_not_count(self):
        self.assertIsNone(_licence_pending_line("intro\n```\nchoose a license\n```\n"))

    def test_other_licence_prose_does_not_count(self):
        for line in ("Licensed under the MIT License.", "The license field is set.", "We chose a license."):
            with self.subTest(line=line):
                self.assertIsNone(_licence_pending_line(f"{line}\n"))

    def test_prose_that_only_mentions_the_choice_does_not_count(self):
        for line in (
            "This guide explains how to choose a license.",
            "Read the notes before you pick a licence.",
            "- See how teams select the license for a library.",
        ):
            with self.subTest(line=line):
                self.assertIsNone(_licence_pending_line(f"intro\n{line}\n"))

    def test_an_instruction_after_a_marker_or_emphasis_counts(self):
        for line in ("- Choose a license.", "* [ ] pick a licence", "2) Select the license", "**Choose your license**"):
            with self.subTest(line=line):
                self.assertEqual(_licence_pending_line(f"intro\n{line}\n"), 2)


class HygCatalogueTests(unittest.TestCase):
    def test_all_twelve_are_implemented_scored_and_cosmetic(self):
        for check in HYG_IDS:
            with self.subTest(check=check):
                spec = REGISTRY_BY_ID[check]
                self.assertTrue(spec.scored, f"{check} is scored since ruleset 2026-12-04.6")
                self.assertEqual(spec.severity, Severity.COSMETIC, f"{check} severity")
                self.assertEqual(spec.status, "implemented", f"{check} status")

    def test_report_lists_hyg_checks_and_counts_them_as_scoreable(self):
        report = support.run_audit(support.fixture("hyg-minimal"))
        reported = {c["id"] for c in report["checks"]}
        for check in HYG_IDS:
            self.assertIn(check, reported)
        # 77 catalogued, 3 informational or emitter-only (NAV-04, NAV-05, CON-04) ⇒ 74 scoreable. CON-01 is scored since
        # ruleset 2026-10-11.1, SEC-04 since 2026-12-03.1 and the twelve HYG checks since 2026-12-04.6.
        self.assertEqual(report["summary"]["checks_scoreable"], 74)


class ScoreTests(unittest.TestCase):
    def test_informational_outcomes_do_not_enter_auditresult_score(self):
        scored = CheckOutcome("DOC-01", "docs", "A", Severity.DEGRADER, 1, Verdict.PASS, "implemented")

        def score_with(nav_verdict: Verdict) -> float:
            info = CheckOutcome("NAV-04", "architecture", "A", Severity.COSMETIC, 1, nav_verdict, "implemented")
            return AuditResult(None, None, None, None, [scored, info]).score

        baseline = AuditResult(None, None, None, None, [scored]).score
        self.assertEqual(score_with(Verdict.PASS), baseline)
        self.assertEqual(score_with(Verdict.FAIL), baseline)
        self.assertEqual(score_with(Verdict.UNKNOWN), baseline)

    def test_hyg_outcomes_enter_auditresult_score_with_cosmetic_weight(self):
        scored = CheckOutcome("DOC-01", "docs", "A", Severity.DEGRADER, 1, Verdict.PASS, "implemented")

        def score_with(hyg_verdict: Verdict) -> float:
            hyg = CheckOutcome("HYG-01", "readme", "A", Severity.COSMETIC, 1, hyg_verdict, "implemented")
            return AuditResult(None, None, None, None, [scored, hyg]).score

        # DOC-01 weighs 2 (DEGRADER) and HYG-01 weighs 1 (COSMETIC): 3 possible.
        self.assertEqual(score_with(Verdict.PASS), 1.0)
        self.assertEqual(score_with(Verdict.PARTIAL), round(2.5 / 3, 4))
        self.assertEqual(score_with(Verdict.FAIL), round(2 / 3, 4))
        self.assertEqual(score_with(Verdict.UNKNOWN), round(2 / 3, 4))

    def test_flipping_a_hyg_verdict_end_to_end_raises_the_score_and_no_blocker_moves(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            support.write(root, "src/app.py", "print('hi')\n")
            support.write(root, "README.md", "# Stub\n\nTODO: write this README.\n")
            before = support.run_audit(root)
            self.assertEqual(support.verdicts(before)["HYG-01"], "FAIL")

            # Rewrite only the README with prose (no fenced commands, so no other scoreable check sees a
            # difference) until the HYG-01 verdict flips.
            support.write(
                root,
                "README.md",
                "# Widget Service\n\nWidget Service exposes a small HTTP API for managing widgets. "
                "It is written for teams that need a dependable, boring service they can extend "
                "without reading the whole repository first.\n\n## Running it\n\nInstall Python "
                "3.11 or newer, then start the service from a checkout. Configuration lives in "
                "environment variables documented in the example environment file.\n",
            )
            after = support.run_audit(root)
            self.assertEqual(support.verdicts(after)["HYG-01"], "PASS")

        self.assertGreater(after["summary"]["phase1_score"], before["summary"]["phase1_score"])
        self.assertEqual(before["summary"]["blockers"], after["summary"]["blockers"])
        changed = sorted(
            check for check, verdict in support.verdicts(after).items() if support.verdicts(before)[check] != verdict
        )
        self.assertEqual(changed, ["HYG-01"], "only the HYG-01 verdict may move")


if __name__ == "__main__":
    unittest.main()
