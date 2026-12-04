# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`progress.py` and the baseline pass (implement ADR 0009): `baseline.<key>` answers and baseline items.

The owner answers each practice of the baseline list once with `pref set baseline.<key> apply|skip`. The answer
makes a baseline item with no finding ID, which `set-status baseline.<key>` moves and the Markdown view shows, marked
as a baseline practice. A resumed run keeps the answers and the items and asks only what is still unanswered. Each
test points the tools at a small baseline list of its own, since the shipped list may be empty. Standard library only.
"""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any, Callable
from unittest import mock

import _implement_paths
import _common
import _progress_state
import _progress_transitions
import progress
from test_progress import call, reversed_keys
from test_progress_transitions import TransitionCase

PRACTICES = [
    {
        "key": "ci-workflow",
        "title": "A CI workflow runs the gate",
        "playbook": "add-ci-parity",
        "step": "2",
        "verify": "test -f .github/workflows/ci.yml",
        "not_applicable_when": "The repository has no CI host.",
    },
    {
        "key": "comm-rules",
        "title": "Communication rules stated",
        "playbook": "adapt-agents-md",
        "step": "4",
        "verify": "grep -q 'How to write for people' AGENTS.md",
        "not_applicable_when": "Never.",
    },
]
CI = "baseline.ci-workflow"
COMM = "baseline.comm-rules"


class BaselineCase(TransitionCase):
    """A state `init` made, and the tools reading a baseline list of two practices."""

    def setUp(self) -> None:
        super().setUp()
        folder = Path(tempfile.mkdtemp(prefix="baseline-list-", dir=self.tmp))
        baseline_file = folder / "baseline.json"
        baseline_file.write_text(json.dumps({"schema_version": "0.1", "practices": PRACTICES}), encoding="utf-8")
        patch = mock.patch.object(_progress_transitions, "BASELINE_FILE", baseline_file)
        patch.start()
        self.addCleanup(patch.stop)

    def answer(self, key: str, value: str, reason: str = "the owner's answer") -> dict[str, Any]:
        return self.ok("pref", "set", key, value, "--reason", reason, by="owner")

    def baseline_item(self, key: str) -> dict[str, Any]:
        found: dict[str, Any] = next(
            item for item in self.state()["baseline"] if _progress_state.item_name(item) == key
        )
        return found

    def show(self) -> dict[str, Any]:
        code, envelope, err = call(["show", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 0, (envelope, err))
        data: dict[str, Any] = envelope["data"]
        return data


class AnswerTests(BaselineCase):
    def test_apply_queues_a_baseline_item_with_no_finding(self) -> None:
        before = copy.deepcopy(self.state()["items"])
        self.answer(CI, "apply")
        state = self.state()
        self.assertEqual(
            state["baseline"],
            [
                {
                    "key": "ci-workflow",
                    "title": "A CI workflow runs the gate",
                    "playbook": "add-ci-parity",
                    "step": "2",
                    "verify": "test -f .github/workflows/ci.yml",
                    "theme": "T4",
                    "status": "queued",
                    "by": "owner",
                    "date": "2026-11-01",
                    "reason": None,
                    "commits": [],
                    "verification": None,
                    "debt": [],
                    "notes": "",
                }
            ],
        )
        self.assertNotIn("finding", state["baseline"][0])
        self.assertEqual(state["items"], before, "the finding-driven items do not change")
        self.assertEqual(state["preferences"][-1]["key"], CI)
        self.assertEqual(
            state["log"][-1]["event"],
            "preference baseline.ci-workflow set to apply: the owner's answer; baseline item baseline.ci-workflow queued",
        )

    def test_skip_records_a_skipped_item_with_the_owners_reason(self) -> None:
        self.answer(COMM, "skip", "we keep our own rules")
        item = self.baseline_item(COMM)
        self.assertEqual(
            (item["status"], item["by"], item["reason"], item["theme"]),
            ("skipped", "owner", "we keep our own rules", "T7"),
        )
        self.assertEqual(self.show()["baseline"]["skipped"], [COMM])

    def test_an_unknown_key_or_value_is_refused_and_changes_nothing(self) -> None:
        self.refused(
            "pref", "set", "baseline.no-such", "apply", "--reason", "r", by="owner", text="not on the baseline list"
        )
        self.refused("pref", "set", CI, "yes", "--reason", "r", by="owner", text="takes apply or skip, not 'yes'")
        self.refused("pref", "set", CI, "apply", "--reason", "r", text="owner decision")
        self.assertNotIn("baseline", self.state())

    def test_an_empty_list_refuses_every_key(self) -> None:
        empty = self.tmp / "empty-baseline.json"
        empty.write_text(json.dumps({"schema_version": "0.1", "practices": []}), encoding="utf-8")
        with mock.patch.object(_progress_transitions, "BASELINE_FILE", empty):
            self.refused("pref", "set", CI, "apply", "--reason", "r", by="owner", text="not on the baseline list")
            self.assertEqual(self.show()["baseline"]["unanswered"], [])

    def test_the_playbook_keys_under_baseline_stay_ordinary_preferences(self) -> None:
        self.ok("pref", "set", "baseline.form", "counts-file-plus-native", "--reason", "owner", by="owner")
        self.ok("pref", "set", "baseline.exception.ruff", "10->12 2026-11-01 vendored", "--reason", "o", by="owner")
        self.assertNotIn("baseline", self.state())

    def test_skip_then_apply_brings_the_item_back_and_unset_drops_it(self) -> None:
        self.answer(CI, "apply")
        self.answer(CI, "skip", "no CI host yet")
        self.assertEqual(self.baseline_item(CI)["status"], "skipped")
        self.answer(CI, "apply", "CI host arrived")
        self.assertEqual((self.baseline_item(CI)["status"], self.baseline_item(CI)["reason"]), ("queued", None))
        self.ok("pref", "unset", CI, "--reason", "ask again", by="owner")
        self.assertNotIn("baseline", self.state())
        self.assertEqual(self.show()["baseline"]["unanswered"], [CI, COMM])

    def test_an_item_whose_work_started_keeps_its_answer(self) -> None:
        self.answer(CI, "apply")
        self.ok("set-status", CI, "in_progress")
        self.refused("pref", "set", CI, "skip", "--reason", "r", by="owner", text="its work has started")
        self.refused("pref", "unset", CI, "--reason", "r", by="owner", text="its work has started")


class BaselineStatusTests(BaselineCase):
    def setUp(self) -> None:
        super().setUp()
        self.answer(CI, "apply")

    def test_done_is_proven_by_the_items_own_verification_command(self) -> None:
        self.ok("set-status", CI, "in_progress")
        self.refused("set-status", CI, "done", text="cannot be done without a verification")
        self.refused(
            "set-status",
            CI,
            "done",
            "--verification-command",
            "make audit",
            "--verification-result",
            "exit 0",
            text="verified by its own command",
        )
        self.ok("set-status", CI, "done", "--verification-result", "exit 0", "--commit", "abcdef1234567")
        item = self.baseline_item(CI)
        self.assertEqual(item["status"], "done")
        self.assertEqual(item["verification"], {"command": "test -f .github/workflows/ci.yml", "result": "exit 0"})
        self.assertEqual(item["commits"], ["abcdef123456"])
        self.assertEqual(self.state()["log"][-1]["event"], "baseline.ci-workflow in_progress to done by agent")

    def test_the_owner_moves_go_through_the_preference(self) -> None:
        self.refused("set-status", CI, "skipped", "--reason", "r", text="skips a baseline item with its preference")
        self.refused("set-status", CI, "deferred", "--reason", "r", text="never deferred")
        self.refused("skip", CI, "--reason", "r", by="owner", text="takes a finding")
        self.refused("defer", CI, "--reason", "r", by="owner", text="takes a finding")
        self.answer(CI, "skip", "not now")
        self.refused("set-status", CI, "in_progress", text="only the owner can bring it back")

    def test_an_unanswered_practice_has_no_item(self) -> None:
        self.refused("set-status", COMM, "in_progress", text="no baseline item for baseline.comm-rules")

    def test_a_partial_item_keeps_its_debt(self) -> None:
        self.ok("set-status", CI, "in_progress")
        self.ok("set-status", CI, "partial", "--debt", "what=jobs not wired,count=2")
        debt = [{"what": "jobs not wired", "count": 2, "baseline_file": None}]
        self.assertEqual(self.baseline_item(CI)["debt"], debt)


class RenderTests(BaselineCase):
    def test_a_baseline_item_is_shown_in_its_themes_table_marked_as_a_baseline_practice(self) -> None:
        self.answer(CI, "apply")
        self.answer(COMM, "skip", "we keep our own rules")
        code, envelope, err = call(["render", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 0, (envelope, err))
        text = self.md_path.read_text(encoding="utf-8")
        t4 = text.split("### T4 ", 1)[1].split("\n### ", 1)[0]
        self.assertIn(
            "| baseline.ci-workflow | baseline practice | - | queued | owner | 2026-11-01 | A CI workflow runs the gate |",
            t4,
        )
        self.assertIn(
            "- **baseline.ci-workflow**: baseline practice: playbook `add-ci-parity`, step 2; verified by "
            "`test -f .github/workflows/ci.yml`",
            " ".join(t4.split()),
        )
        skipped = text.split("## Skipped", 1)[1].split("\n## ", 1)[0]
        self.assertIn(
            "| baseline.comm-rules | baseline practice: Communication rules stated | T7 AGENTS.md and governance | "
            "we keep our own rules | owner | 2026-11-01 |",
            skipped,
        )
        self.assertIn("| baseline practices (no finding; see each theme) | 2 |", text)

    def test_the_view_is_the_same_in_any_key_order(self) -> None:
        self.answer(CI, "apply")
        state = self.state()
        self.assertEqual(progress.render(reversed_keys(state)), progress.render(state))

    def test_an_empty_baseline_list_renders_as_a_state_without_one(self) -> None:
        state = self.state()
        self.assertEqual(progress.render({**state, "baseline": []}), progress.render(state))


class ResumeTests(BaselineCase):
    def triage(self) -> None:
        self.ok("pref", "set", "ci.pr_by_agent", "no", "--reason", "local branch only", by="owner")

    def test_a_triaged_state_with_unanswered_practices_asks_the_baseline_block(self) -> None:
        self.triage()
        shown = self.show()
        self.assertEqual((shown["next"]["stage"], shown["next"]["step"]), (1, 1))
        self.assertIn("triage the baseline block", shown["next"]["text"])
        self.assertIn("baseline.ci-workflow, baseline.comm-rules", shown["next"]["text"])
        self.assertEqual(shown["baseline"]["unanswered"], [CI, COMM])

    def test_a_resumed_run_keeps_the_answers_and_items_and_does_not_ask_again(self) -> None:
        self.triage()
        self.answer(CI, "apply")
        self.answer(COMM, "skip", "we keep our own rules")
        kept = self.state()
        # A later session: a new process reads the state from the workspace.
        shown = self.show()
        self.assertEqual(
            shown["baseline"],
            {"items": 2, "statuses": {"queued": 1, "skipped": 1}, "skipped": [COMM], "unanswered": []},
        )
        self.assertNotIn("baseline block", shown["next"]["text"])
        self.assertEqual((shown["next"]["stage"], shown["next"]["step"]), (2, 2))
        self.refused("pref", "set", CI, "apply", "--reason", "again", by="owner", text="already has that value")
        self.assertEqual(self.state()["baseline"], kept["baseline"])
        self.assertEqual(
            [pref["key"] for pref in self.state()["preferences"] if pref["key"].startswith("baseline.")], [CI, COMM]
        )

    def test_a_baseline_item_in_progress_is_resumed(self) -> None:
        self.triage()
        self.answer(CI, "apply")
        self.answer(COMM, "apply")
        self.ok("set-status", CI, "in_progress")
        shown = self.show()["next"]
        self.assertEqual((shown["stage"], shown["step"], shown["theme"]), (3, 4, "T4"))
        self.assertTrue(shown["text"].startswith("Stage 3, step 4: resume baseline.ci-workflow (T4)"), shown)

    def test_a_theme_with_only_a_queued_baseline_item_is_planned(self) -> None:
        self.triage()
        self.answer(CI, "apply")
        self.answer(COMM, "skip", "no")
        state = self.state()
        for item in state["items"]:
            if item["status"] in ("queued", "in_progress"):
                item.update(status="blocked", reason="waits for the owner")
        self.json_path.write_text(json.dumps(state), encoding="utf-8")
        shown = self.show()["next"]
        self.assertEqual((shown["stage"], shown["step"], shown["theme"]), (2, 2, "T4"))


class StateRuleTests(BaselineCase):
    def answered(self) -> dict[str, Any]:
        self.answer(CI, "apply")
        return self.state()

    def test_the_rules_hold_the_items_and_the_answers_together(self) -> None:
        state = self.answered()
        self.assertEqual(progress.state_errors(state), [])
        cases: list[tuple[str, Callable[[dict[str, Any]], Any], str]] = [
            ("no answer", lambda d: d["preferences"].pop(), "needs the preference baseline.ci-workflow=apply"),
            ("no item", lambda d: d.pop("baseline"), "the baseline preference has no item"),
            ("wrong answer", lambda d: d["preferences"][-1].update(value="skip"), "needs the preference"),
            ("bad value", lambda d: d["preferences"][-1].update(value="maybe"), "apply or skip, not 'maybe'"),
            (
                "done by another command",
                lambda d: d["baseline"][0].update(
                    status="done", verification={"command": "make audit", "result": "exit 0"}
                ),
                "verified by its own command",
            ),
            ("repeated", lambda d: d["baseline"].append(copy.deepcopy(d["baseline"][0])), "already at /baseline/0"),
            ("skip without reason", lambda d: d["baseline"][0].update(status="skipped"), "needs a reason"),
        ]
        for name, change, expected in cases:
            with self.subTest(name):
                broken = copy.deepcopy(state)
                change(broken)
                errors = progress.state_errors(broken)
                self.assertTrue(any(expected in error for error in errors), errors)

    def test_the_schema_refuses_a_deferred_baseline_item_and_a_finding_on_it(self) -> None:
        state = self.answered()
        for name, change, expected in (
            ("deferred", {"status": "deferred"}, "/baseline/0/status: expected one of"),
            ("finding", {"finding": "F-001"}, "/baseline/0: unexpected property: 'finding'"),
        ):
            with self.subTest(name):
                broken = copy.deepcopy(state)
                broken["baseline"][0].update(change)
                self.assertTrue(any(expected in error for error in progress.state_errors(broken)))

    def test_the_status_list_matches_the_schema(self) -> None:
        schema = json.loads(progress.STATE_SCHEMA.read_text(encoding="utf-8"))
        statuses = tuple(schema["$defs"]["baselineItem"]["properties"]["status"]["enum"])
        self.assertEqual(statuses, progress.BASELINE_STATUSES)

    def test_init_writes_no_baseline_list(self) -> None:
        self.assertNotIn("baseline", self.state())


class ShippedListTests(unittest.TestCase):
    def test_the_tools_read_the_baseline_list_beside_them(self) -> None:
        self.assertEqual(progress.BASELINE_FILE, _implement_paths.REPO / "implement" / "baseline.json")
        self.assertIsInstance(_progress_transitions.load_practices(), dict)

    def test_a_list_of_another_schema_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            other = Path(tmp) / "baseline.json"
            other.write_text(json.dumps({"schema_version": "9.9", "practices": []}), encoding="utf-8")
            with mock.patch.object(_progress_transitions, "BASELINE_FILE", other):
                with self.assertRaises(_common.ValidationFailed):
                    _progress_transitions.load_practices()


if __name__ == "__main__":
    unittest.main()
