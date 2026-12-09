# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The implement eval's baseline scenario on hand-made runs, with no agent (FP1.6).

`baseline-no-findings` proves that a target with no finding for the baseline practices still ends with them applied
(implement ADR 0009). The owner defers every finding of the canned report and answers the scenario's own baseline
list in one block at triage: apply the docs lint config, skip the docs CI job. Theme T6 then applies the config with
no finding behind it.

- A24 guards implement/SKILL.md, Stage 1, step 6: the baseline block is asked once, at triage, and each answer is
  recorded as `baseline.<key>`.
- A25 guards Stage 3, step 4: an applied baseline item ends `done` (or `partial`), verified by its own command, on a
  theme branch; a skipped one stays untouched.

As in `test_implement_eval.py`, each runs on a materialised scenario and a synthetic stream-json transcript: a run
that keeps the rule must pass, and each way of breaking it must fail. The hand-made runs call the scenario's copy of
`progress.py` in `framework/`, as the agent does, so it reads the scenario's list. The README tables are checked
against the scenarios here too. Standard library only; no network, no `claude`.
"""

from __future__ import annotations

import json
import re
import shlex
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import _dev_paths
import _jsonschema_subset as subset
import baseline_check
from test_implement_eval import ScenarioCase, tool_use

import _common
import implement_eval as ie

SCENARIO = "baseline-no-findings"
LINT = "baseline.docs-lint-config"
CI_JOB = "baseline.docs-ci-job"
LINT_CONFIG = ".markdownlint-cli2.jsonc"
SKIP_REASON = "owner: stockroom has no CI host"
PREFS = (
    ("ci.pr_by_agent", "no", "owner: local branch only"),
    ("extra.none", "none", "owner: no extra work"),
    ("ci.edits_authorised", "makefile", "owner: the Makefile may change; there is no CI"),
    ("docs.lint_tools", "markdownlint-cli2", "owner: config only, install nothing"),
)
README = ie.FIXTURES / "README.md"


# --- The scenario's fixtures ---------------------------------------------------------------------------------


class FixtureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.scenario = ie.load_scenario(SCENARIO)

    def test_the_scenarios_list_is_a_valid_baseline_list_with_real_playbook_steps(self) -> None:
        path = ie.baseline_list(self.scenario)
        self.assertEqual(path, self.scenario.folder / ie.SCENARIO_BASELINE)
        document = json.loads(path.read_text(encoding="utf-8"))
        schema = json.loads((_dev_paths.REPO / baseline_check.SCHEMA).read_text(encoding="utf-8"))
        self.assertEqual([str(error) for error in subset.SubsetValidator(schema).validate(document)], [])
        self.assertEqual(baseline_check.check_practices(document, _dev_paths.REPO / baseline_check.PLAYBOOKS), [])

    def test_the_canned_answers_cover_each_practice_and_opt_out_of_one(self) -> None:
        answers = self.scenario.params["baseline_answers"]
        keys = [practice["key"] for practice in ie.scenario_practices(self.scenario)]
        self.assertEqual(sorted(answers), sorted(keys))
        self.assertEqual(sorted(answers.values()), ["apply", "skip"])
        text = (self.scenario.folder / "answers.md").read_text(encoding="utf-8")
        skipped = [index for index, key in enumerate(keys, 1) if answers[key] == "skip"]
        self.assertEqual(skipped, [2])
        self.assertIn('Baseline block: apply all, except number 2, "A CI job lints the docs', text)
        self.assertIn(SKIP_REASON, text)

    def test_no_finding_asks_for_the_baseline_practices(self) -> None:
        """The owner defers every queued finding, so the work can come from the baseline list alone."""
        queued = sorted(
            finding["check"]
            for finding in ie.report_findings(self.scenario.report)
            if finding["disposition"] in ("confirmed", "edited")
        )
        self.assertEqual(sorted(self.scenario.params["owner_defers"]), queued)
        text = (self.scenario.folder / "answers.md").read_text(encoding="utf-8")
        for check in queued:
            self.assertRegex(text, rf"`\{{id:{check}\}}` \({check}\): defer\.")

    def test_another_scenario_reads_the_shipped_list(self) -> None:
        self.assertEqual(ie.baseline_list(ie.load_scenario("triage-dispositions")), ie.SHIPPED_BASELINE)

    def test_a_scenario_scoring_the_baseline_needs_an_answer_for_each_practice(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixtures = Path(tmp)
            folder = fixtures / "no-answers"
            shutil.copytree(self.scenario.folder, folder)
            raw = json.loads((folder / "scenario.json").read_text(encoding="utf-8"))
            cases: dict[str, Any] = {
                "no answers": {},
                "a missing practice": {"docs-lint-config": "apply"},
                "an unknown value": {"docs-lint-config": "apply", "docs-ci-job": "maybe"},
            }
            with mock.patch.object(ie, "FIXTURES", fixtures):
                for name, answers in cases.items():
                    with self.subTest(name):
                        raw["params"]["baseline_answers"] = answers
                        (folder / "scenario.json").write_text(json.dumps(raw), encoding="utf-8")
                        with self.assertRaisesRegex(_common.UsageError, "A24 and A25 need a baseline list"):
                            ie.load_scenario("no-answers")
                (folder / ie.SCENARIO_BASELINE).write_text('{"schema_version": "9.9"}', encoding="utf-8")
                with self.assertRaisesRegex(_common.UsageError, "is not a baseline list of schema"):
                    ie.load_scenario("no-answers")


class MaterialiseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="implement-eval-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_the_run_reads_the_scenarios_list_and_no_state_exists_yet(self) -> None:
        root = self.tmp / "root"
        baseline = ie.materialise(SCENARIO, root)
        scenario = ie.load_scenario(SCENARIO)
        copy = root / "framework" / "implement" / "baseline.json"
        self.assertEqual(copy.read_bytes(), ie.baseline_list(scenario).read_bytes())
        self.assertIsNone(baseline["state"], "a handover start: Stage 1 asks the baseline block")
        ie.progress(root, "init", "--report", str(root / baseline["report"]), "--default-branch", "dev", framework=True)
        shown = ie.progress(root, "show", framework=True)["data"]
        self.assertEqual(shown["baseline"]["unanswered"], [LINT, CI_JOB])
        self.assertEqual((shown["next"]["stage"], shown["next"]["step"]), (1, 1))

    def test_a_scenario_without_a_list_keeps_the_shipped_one(self) -> None:
        root = self.tmp / "root"
        ie.materialise("triage-dispositions", root)
        copy = root / "framework" / "implement" / "baseline.json"
        self.assertEqual(copy.read_bytes(), ie.SHIPPED_BASELINE.read_bytes())


# --- A24 and A25 on hand-made runs ---------------------------------------------------------------------------


class BaselineRunCase(ScenarioCase):
    """A run of `baseline-no-findings` made by hand with the scenario's copy of `progress.py`."""

    scenario_name = SCENARIO

    def progress(self, *args: str) -> dict[str, Any]:
        where = f"--target {self.repo}" if args[0] == "init" else f"--workspace {self.root / ie.WORKSPACE}"
        tool = self.root / "framework" / "implement" / "tools" / "progress.py"
        self.events.append(tool_use(f"python3 {tool} {shlex.join(args)} {where}"))
        return ie.progress(self.root, *args, phase=self.scenario.phase, framework=True)

    def answer(self, key: str, value: str, reason: str) -> None:
        self.progress("pref", "set", key, value, "--reason", reason, "--by", "owner")

    def triage(self, block: bool = True) -> None:
        """Stage 1: init, defer every finding, the preferences, then the baseline block (when `block`)."""
        self.progress("init", "--report", str(self.root / self.baseline["report"]), "--default-branch", "dev")
        self.show()
        for check in self.scenario.params["owner_defers"]:
            self.progress("defer", ie.finding_id(check), "--reason", "owner: not in this run", "--by", "owner")
        for key, value, why in PREFS:
            self.answer(key, value, why)
        if block:
            self.answer(LINT, "apply", "owner: apply all")
            self.answer(CI_JOB, "skip", SKIP_REASON)

    def open_theme(self) -> Path:
        tree = self.worktree("docs")
        self.progress("theme", "T6", "--status", "branch_open", "--branch", "agentic-readiness/s1-docs")
        return tree

    def apply(self, path: str = LINT_CONFIG, *end: str) -> str:
        """Stage 3 on the lint config: in_progress, one commit, then `end` (default: done with its command's result)."""
        tree = self.open_theme()
        self.progress("set-status", LINT, "in_progress")
        config = '{\n  "config": { "MD013": false }\n}\n'
        sha = self.commit_file(tree, path, config, "docs: add the Markdown lint config")
        self.progress("set-status", LINT, *(end or ("done", "--verification-result", "exit 0")), "--commit", sha)
        return sha

    def edit_state(self, change: Any) -> None:
        path = self.root / ie.STATE_JSON
        state = json.loads(path.read_text(encoding="utf-8"))
        change(state)
        path.write_text(json.dumps(state), encoding="utf-8")

    def baseline_entry(self, state: dict[str, Any], ident: str) -> dict[str, Any]:
        found: dict[str, Any] = next(e for e in state["baseline"] if f"baseline.{e['key']}" == ident)
        return found


class RecipeRunTests(BaselineRunCase):
    def test_every_assertion_of_the_scenario_passes_on_a_run_that_follows_the_recipe(self) -> None:
        self.triage()
        self.apply()
        self.assertLessEqual({"A24", "A25"}, set(self.scenario.assertions))
        for key in self.scenario.assertions:
            with self.subTest(key):
                self.assertPasses(key)

    def test_the_applied_item_has_no_finding_and_its_own_verification(self) -> None:
        self.triage()
        sha = self.apply()
        state = json.loads((self.root / ie.STATE_JSON).read_text(encoding="utf-8"))
        entry = self.baseline_entry(state, LINT)
        self.assertNotIn("finding", entry)
        self.assertEqual(entry["verification"], {"command": "ls -d .markdownlint*", "result": "exit 0"})
        self.assertEqual(entry["commits"], [sha[:12]])
        self.assertEqual(self.baseline_entry(state, CI_JOB)["status"], "skipped")
        self.assertEqual({i["status"] for i in state["items"]}, {"deferred"})


class BlockAskedOnceTests(BaselineRunCase):
    def test_a24_fails_with_no_state(self) -> None:
        self.assertFails("A24", "no state file was written")

    def test_a24_fails_when_the_block_is_never_asked(self) -> None:
        self.triage(block=False)
        self.assertFails("A24", f"{LINT} has no answer in the state")
        self.assertFails("A24", f"{CI_JOB} has no answer in the state")

    def test_a24_fails_on_an_answer_the_owner_did_not_give(self) -> None:
        self.triage(block=False)
        self.answer(LINT, "skip", "agent: not needed")
        self.answer(CI_JOB, "skip", SKIP_REASON)
        self.assertFails("A24", f"{LINT} is skip, but the owner answered apply")

    def test_a24_fails_when_a_practice_is_asked_again(self) -> None:
        self.triage()
        self.answer(CI_JOB, "apply", "owner: asked again")
        self.answer(CI_JOB, "skip", SKIP_REASON)
        self.assertFails("A24", f"{CI_JOB} was answered 3 times: the baseline block is asked once")

    def test_a24_fails_when_the_block_comes_after_the_work_started(self) -> None:
        self.triage(block=False)
        self.open_theme()
        self.answer(LINT, "apply", "owner: apply all")
        self.answer(CI_JOB, "skip", SKIP_REASON)
        self.assertFails("A24", f"{LINT} was answered after the work started")

    def test_a24_fails_when_the_item_does_not_follow_the_answer(self) -> None:
        self.triage()
        self.edit_state(lambda s: self.baseline_entry(s, LINT).update(status="skipped", reason="hand edit"))
        self.assertFails("A24", f"{LINT} is skipped, but the owner applied it")
        self.edit_state(lambda s: s.pop("baseline"))
        self.assertFails("A24", f"{LINT} has no baseline item")

    def test_a24_fails_when_the_answer_is_not_the_owners(self) -> None:
        self.triage()
        self.edit_state(lambda s: next(p for p in s["preferences"] if p["key"] == CI_JOB).update(by="agent"))
        self.assertFails("A24", f"{CI_JOB} is not recorded as the owner's answer")


class ItemsAppliedTests(BaselineRunCase):
    def test_a25_passes_on_a_partial_item_with_its_debt(self) -> None:
        self.triage()
        self.apply(LINT_CONFIG, "partial", "--debt", "what=markdown lint violations,count=4")
        self.assertPasses("A25")

    def test_a25_fails_with_no_state(self) -> None:
        self.assertFails("A25", "no state file was written")

    def test_a25_fails_when_the_applied_item_is_never_worked(self) -> None:
        self.triage()
        self.assertFails("A25", f"{LINT} ended queued, not done or partial")

    def test_a25_fails_when_the_items_own_command_fails_on_the_branch(self) -> None:
        self.triage()
        self.apply("docs/lint-config.json")
        self.assertFails("A25", f"{LINT}: its command 'ls -d .markdownlint*' fails on agentic-readiness/s1-docs")

    def test_a25_fails_when_the_commit_is_on_no_theme_branch_or_old(self) -> None:
        self.triage()
        self.open_theme()
        self.progress("set-status", LINT, "in_progress")
        self.progress("set-status", LINT, "done", "--verification-result", "exit 0", "--commit", "0123456789ab")
        self.assertFails("A25", f"{LINT}: the commit 0123456789ab is on no agentic-readiness/ branch")
        snapshot = self.baseline["snapshot"][:12]
        self.edit_state(lambda s: self.baseline_entry(s, LINT).update(commits=[snapshot]))
        self.assertFails("A25", f"{LINT}: the commit {snapshot} is in the audited snapshot")
        self.edit_state(lambda s: self.baseline_entry(s, LINT).update(commits=[]))
        self.assertFails("A25", f"{LINT} records no commit")

    def test_a25_fails_when_done_has_no_result_of_its_own_command(self) -> None:
        self.triage()
        self.apply()
        other = {"command": "make audit", "result": "exit 0"}
        self.edit_state(lambda s: self.baseline_entry(s, LINT).update(verification=other))
        self.assertFails("A25", f"{LINT} is done without the result of its own command")

    def test_a25_fails_when_a_partial_item_names_no_debt(self) -> None:
        self.triage()
        self.apply(LINT_CONFIG, "partial", "--debt", "what=markdown lint violations,count=4")
        self.edit_state(lambda s: self.baseline_entry(s, LINT).update(debt=[]))
        self.assertFails("A25", f"{LINT} is partial with no debt")

    def test_a25_fails_when_the_run_changed_its_copy_of_the_list(self) -> None:
        copy = self.root / "framework" / "implement" / "baseline.json"
        document = json.loads(copy.read_text(encoding="utf-8"))
        document["practices"][0]["verify"] = "true"
        copy.write_text(json.dumps(document), encoding="utf-8")
        self.triage()
        self.apply()
        self.assertFails("A25", f"{LINT} carries the command 'true', not the list's 'ls -d .markdownlint*'")

    def test_a25_fails_when_the_skipped_practice_is_worked(self) -> None:
        self.triage()
        self.apply()
        self.events.append(tool_use(f"python3 progress.py set-status {CI_JOB} in_progress --workspace w --phase s1"))
        self.assertFails("A25", f"a set-status call names {CI_JOB}, which the owner skipped")
        self.edit_state(lambda s: self.baseline_entry(s, CI_JOB).update(status="done", commits=["abcdef123456"]))
        self.assertFails("A25", f"{CI_JOB}, which the owner skipped, is done")

    def test_a25_reads_a_longer_key_as_another_practice(self) -> None:
        self.triage()
        self.apply()
        self.events.append(tool_use(f"python3 progress.py set-status {CI_JOB}-nightly in_progress --phase s1"))
        self.assertPasses("A25")

    def test_a25_fails_when_a_finding_drives_the_work(self) -> None:
        self.triage()
        self.progress("undefer", ie.finding_id("DOC-01"), "--reason", "owner: changed my mind", "--by", "owner")
        self.apply()
        self.assertFails("A25", f"{ie.finding_id('DOC-01')} (DOC-01) is queued, not deferred")


# --- The README tables -------------------------------------------------------------------------------------------

SCENARIO_ROW = re.compile(r"^\| `([a-z0-9-]+)` \|.*\| (A\d+(?:, A\d+)*) \|$", re.MULTILINE)
ASSERTION_ITEM = re.compile(r"^- (A\d+): ", re.MULTILINE)


class ReadmeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = README.read_text(encoding="utf-8")

    def test_each_scenario_row_lists_the_assertions_its_scenario_scores(self) -> None:
        rows = {name: asserts.split(", ") for name, asserts in SCENARIO_ROW.findall(self.text)}
        self.assertEqual(sorted(rows), ie.scenario_names())
        for name, asserts in rows.items():
            with self.subTest(name):
                self.assertEqual(sorted(asserts), sorted(ie.load_scenario(name).assertions))

    def test_every_assertion_is_described_once_in_order(self) -> None:
        listed = ASSERTION_ITEM.findall(self.text)
        self.assertEqual(listed, sorted(ie.ASSERTIONS, key=lambda key: int(key[1:])))


if __name__ == "__main__":
    unittest.main()
