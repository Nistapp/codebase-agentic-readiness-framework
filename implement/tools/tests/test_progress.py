# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`progress.py init`, `show` and `render`: the state they write, what they refuse, and how they fail.

`init` runs on the framework's own synthetic example report, which holds confirmed, edited, rejected and deferred
findings, copied into a temporary target. Its output must equal the checked-in example state and its Markdown byte for
byte. `render` must give the same bytes for the same state in any key order, and an interrupted write must leave the
old file whole. Standard library only.
"""

from __future__ import annotations

import copy
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any, Sequence
from unittest import mock

import _implement_paths
import _git
import _common
import progress

RECIPES = _implement_paths.AUDIT
EXAMPLES = RECIPES / "schema" / "examples"
REPORT = EXAMPLES / "example-service.audit-report.20261010T094207Z.json"
DRAFT = EXAMPLES / "realistic" / "digital-assistant-server.audit-draft.20261010T065739Z.json"
EXAMPLE_STATE = EXAMPLES / "readiness-state.example-service.json"
EXAMPLE_MD = EXAMPLES / "readiness-state.example-service.md"
LATER_STATE = EXAMPLES / "readiness-state.example-service.in-progress.json"
LATER_MD = EXAMPLES / "readiness-state.example-service.in-progress.md"
JSON_NAME = "example-service-agentic-readiness-state.json"
MD_NAME = "example-service-agentic-readiness-STATE.md"
# The values the checked-in example was made with.
EXAMPLE_ARGS = ("--date", "2026-10-29", "--framework-rev", "cafecafecafecafecafecafecafecafecafecafe")
# The framework it was made with. release-please bumps `progress.FRAMEWORK_RELEASE` each release, and the commit
# and the install depend on where the tests run; the checked-in example keeps the framework that made it, the same
# way it keeps its date. `TargetCase` puts this in place of the live facts.
EXAMPLE_FRAMEWORK = {"release": "0.3.2", "revision": "cafecafecafe", "install": "checkout"}


def call(argv: Sequence[str]) -> tuple[int, dict[str, Any], str]:
    """Run the tool in process. Returns the exit code, the parsed envelope and stderr."""
    out, err = io.StringIO(), io.StringIO()
    code = _common.run_tool(progress.INFO, progress.handler, list(argv), stdout=out, stderr=err)
    envelope: dict[str, Any] = json.loads(out.getvalue())
    return code, envelope, err.getvalue()


def reversed_keys(value: Any) -> Any:
    """`value` with every object's keys in reverse order."""
    if isinstance(value, dict):
        return {key: reversed_keys(value[key]) for key in reversed(list(value))}
    if isinstance(value, list):
        return [reversed_keys(entry) for entry in value]
    return value


def tree_bytes(root: Path) -> dict[str, bytes]:
    """Every file under `root` and its bytes, to show a command left a tree as it was."""
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


class TargetCase(unittest.TestCase):
    """A temporary target, and a workspace outside it that holds the example report where an audit leaves it."""

    def setUp(self) -> None:
        facts = mock.patch.object(progress, "framework_facts", side_effect=lambda: dict(EXAMPLE_FRAMEWORK))
        facts.start()
        self.addCleanup(facts.stop)
        self.tmp = Path(tempfile.mkdtemp(prefix="progress-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.target = self.tmp / "example-service"
        self.target.mkdir()
        (self.target / "README.md").write_text("# example-service\n", encoding="utf-8")
        # The workspace: the audit run's output folder, outside the target, where the report stays.
        self.state_dir = self.tmp / "audit-run"
        self.state_dir.mkdir()
        self.report = self.state_dir / REPORT.name
        shutil.copyfile(REPORT, self.report)
        self.json_path = self.state_dir / JSON_NAME
        self.md_path = self.state_dir / MD_NAME

    def init(self, *extra: str, report: Path | None = None) -> tuple[int, dict[str, Any], str]:
        return call(["init", "--report", str(report or self.report), "--target", str(self.target), *extra])

    def init_ok(self) -> dict[str, Any]:
        code, envelope, err = self.init(*EXAMPLE_ARGS)
        self.assertEqual(code, 0, (envelope, err))
        return envelope

    def place_state(self, source: Path) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, self.json_path)

    def no_state(self) -> bool:
        return not self.json_path.exists() and not self.md_path.exists()

    def temporaries(self) -> list[str]:
        return sorted(path.name for path in self.state_dir.iterdir() if path.name.endswith(".tmp"))


class ThemeMapTests(unittest.TestCase):
    def test_every_catalogue_check_has_exactly_one_theme(self) -> None:
        catalogue = json.loads((RECIPES / "catalogue.json").read_text(encoding="utf-8"))
        checks = sorted(check["id"] for check in catalogue["checks"])
        mapped = [check for _, _, owned in progress.THEMES for check in owned]
        self.assertEqual(len(mapped), len(set(mapped)), "a check is in two themes")
        self.assertEqual(sorted(mapped), checks)

    def test_the_themes_are_t1_to_t8_in_order(self) -> None:
        self.assertEqual(progress.THEME_IDS, tuple(f"T{number}" for number in range(1, 9)))

    def test_a_check_with_a_playbook_has_the_theme_of_one_of_its_playbooks(self) -> None:
        # The playbook-to-theme source is the Themes table of implement/SKILL.md. EXEC-03, EXEC-06 and TST-01 are the
        # cross-theme checks that file's text names: no playbook of their own theme closes them.
        skill = (_implement_paths.REPO / "implement" / "SKILL.md").read_text(encoding="utf-8")
        playbook_theme: dict[str, str] = {}
        for row in re.finditer(r"^\| (T\d) \| `[^`]+` \| (.+) \|$", skill, re.MULTILINE):
            for playbook in re.findall(r"`([^`]+)`", row.group(2)):
                playbook_theme[playbook] = row.group(1)
        catalogue = json.loads((RECIPES / "catalogue.json").read_text(encoding="utf-8"))
        odd: list[str] = []
        for check in catalogue["checks"]:
            playbooks = check.get("playbooks", [])
            self.assertTrue(all(name in playbook_theme for name in playbooks), (check["id"], playbooks))
            homes = {playbook_theme[name] for name in playbooks}
            if playbooks and progress.CHECK_THEME[check["id"]] not in homes:
                odd.append(check["id"])
        self.assertEqual(sorted(odd), ["EXEC-03", "EXEC-06", "TST-01"])


class ContractTests(unittest.TestCase):
    def test_describe_says_it_never_writes_inside_the_target(self) -> None:
        code, envelope, _ = call(["--describe"])
        self.assertEqual(code, 0)
        manifest = envelope["data"]
        self.assertEqual(manifest, progress.INFO.manifest())
        self.assertEqual(manifest["name"], "progress")
        self.assertIs(manifest["writes_inside_target"], False)
        self.assertIs(manifest["network"], False)
        self.assertIn("Only in the workspace", manifest["writes"])
        self.assertIn("<label>-agentic-readiness-state.json", manifest["writes"])

    def test_no_subcommand_is_a_usage_error(self) -> None:
        code, envelope, _ = call([])
        self.assertEqual((code, envelope["ok"]), (1, False))


class FrameworkFactsTests(unittest.TestCase):
    def test_a_bundle_inside_another_repository_has_no_framework_revision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp).resolve() / "project"
            _git.make_repo(project)
            bundle = project / ".claude" / "skills" / "agentic-readiness-implement"
            bundle.mkdir(parents=True)
            (bundle / "SKILL.md").write_text("---\nname: agentic-readiness-implement\n---\n", encoding="utf-8")
            with mock.patch.object(progress, "FRAMEWORK_ROOT", bundle):
                self.assertEqual(
                    progress.framework_facts(),
                    {"release": progress.FRAMEWORK_RELEASE, "revision": None, "install": "bundle"},
                )
            with mock.patch.object(progress, "FRAMEWORK_ROOT", project):
                self.assertEqual(
                    progress.framework_facts(),
                    {
                        "release": progress.FRAMEWORK_RELEASE,
                        "revision": _git.run_git(project, "rev-parse", "HEAD")[:12],
                        "install": "checkout",
                    },
                )


class InitTests(TargetCase):
    def with_release(self, release: str) -> None:
        report = json.loads(self.report.read_text(encoding="utf-8"))
        report["provenance"]["framework"]["release"] = release
        self.report.write_text(json.dumps(report), encoding="utf-8")

    def test_init_refuses_a_report_from_a_newer_release_and_writes_nothing(self) -> None:
        self.with_release("99.0.0")
        code, envelope, _ = self.init(*EXAMPLE_ARGS)
        self.assertEqual(code, 2)
        self.assertIn("Update the framework to v99.0.0 or later", envelope["data"]["error"])
        self.assertTrue(self.no_state())

    def test_init_warns_about_a_report_from_an_older_release(self) -> None:
        self.with_release("0.0.1")
        envelope = self.init_ok()
        self.assertEqual(envelope["data"]["versions"]["relation"], "older")
        self.assertTrue(any("made by framework v0.0.1" in warning for warning in envelope["warnings"]))

    def test_init_stamps_the_framework_twice_and_the_reports_framework(self) -> None:
        self.init_ok()
        state = json.loads(self.json_path.read_text(encoding="utf-8"))
        self.assertEqual(state["framework"], EXAMPLE_FRAMEWORK)
        self.assertEqual(state["last_framework"], {"release": "0.3.2", "revision": "cafecafecafe"})
        report = json.loads(self.report.read_text(encoding="utf-8"))["provenance"]["framework"]
        source = state["source_reports"][0]
        self.assertEqual((source["release"], source["revision"]), (report["release"], report["revision"]))
        markdown = self.md_path.read_text(encoding="utf-8")
        self.assertIn("| Created by | `v0.3.2` at `cafecafecafe` (checkout) |", markdown)
        self.assertIn("| Last written by | `v0.3.2` at `cafecafecafe` |", markdown)

    def test_init_writes_the_example_state_and_its_markdown(self) -> None:
        envelope = self.init_ok()
        self.assertEqual(self.json_path.read_bytes(), EXAMPLE_STATE.read_bytes())
        self.assertEqual(self.md_path.read_bytes(), EXAMPLE_MD.read_bytes())
        data = envelope["data"]
        self.assertEqual((data["label"], data["items"], data["not_queued"]), ("example-service", 8, 2))
        self.assertEqual(data["statuses"]["queued"], 7)
        self.assertEqual(data["statuses"]["deferred"], 1)
        self.assertEqual(self.temporaries(), [])

    def test_init_records_the_sha256_of_the_report_file(self) -> None:
        self.init_ok()
        state = json.loads(self.json_path.read_text(encoding="utf-8"))
        self.assertEqual(state["schema_version"], "0.3")
        self.assertEqual(state["source_reports"][0]["sha256"], hashlib.sha256(self.report.read_bytes()).hexdigest())

    def test_init_maps_each_disposition(self) -> None:
        self.init_ok()
        state = json.loads(self.json_path.read_text(encoding="utf-8"))
        items = {item["finding"]: item for item in state["items"]}
        self.assertEqual(sorted(items), ["F-001", "F-002", "F-003", "F-004", "F-006", "F-007", "F-008", "F-010"])
        self.assertEqual([entry["finding"] for entry in state["not_queued"]], ["F-005", "F-009"])
        self.assertEqual(state["not_queued"][0]["note"], "Placeholder values in a unit test, not credentials.")
        edited = items["F-003"]
        self.assertEqual((edited["status"], edited["theme"]), ("queued", "T2"))
        self.assertTrue(edited["notes"].startswith("Edited during the audit: The owner pins Node 22"))
        deferred = items["F-010"]
        self.assertEqual((deferred["status"], deferred["by"], deferred["theme"]), ("deferred", "owner", "T7"))
        self.assertTrue(deferred["reason"].startswith("The team uses two of the harnesses"))
        self.assertEqual(items["F-004"]["theme"], "T3")
        self.assertEqual(state["source_reports"][0]["path"], REPORT.name)
        self.assertEqual(state["source_reports"][0]["git_sha"], "deadbeefdead")
        self.assertEqual(state["repo"], {"label": "example-service", "default_branch": "main"})

    def test_init_takes_the_default_branch_and_phase_given(self) -> None:
        code, _, _ = self.init(*EXAMPLE_ARGS, "--default-branch", "dev", "--phase", "IR03.1")
        self.assertEqual(code, 0)
        state = json.loads(self.json_path.read_text(encoding="utf-8"))
        self.assertEqual(state["repo"]["default_branch"], "dev")
        self.assertEqual(state["log"][0]["phase"], "IR03.1")

    def test_init_records_this_checkout_by_default(self) -> None:
        live = {"release": progress.FRAMEWORK_RELEASE, "revision": "ab" * 6, "install": "checkout"}
        with mock.patch.object(progress, "framework_facts", return_value=live):
            code, _, _ = self.init("--date", "2026-10-29")
        self.assertEqual(code, 0)
        state = json.loads(self.json_path.read_text(encoding="utf-8"))
        self.assertEqual(state["framework"], live)

    def test_framework_rev_is_cut_to_12_digits(self) -> None:
        code, _, _ = self.init("--date", "2026-10-29", "--framework-rev", "cd" * 20)
        self.assertEqual(code, 0)
        state = json.loads(self.json_path.read_text(encoding="utf-8"))
        self.assertEqual(state["framework"]["revision"], "cd" * 6)

    def test_init_refuses_an_existing_state(self) -> None:
        self.init_ok()
        before = self.json_path.read_bytes()
        code, envelope, _ = self.init(*EXAMPLE_ARGS)
        self.assertEqual(code, 1)
        self.assertIn("a state already exists", envelope["data"]["error"])
        self.assertEqual(self.json_path.read_bytes(), before)

    def test_init_refuses_a_draft(self) -> None:
        draft = self.state_dir / DRAFT.name
        shutil.copyfile(DRAFT, draft)
        code, envelope, _ = self.init(*EXAMPLE_ARGS, report=draft)
        self.assertEqual(code, 2)
        self.assertEqual(envelope["data"]["error"], "the report is a draft, not final")
        self.assertTrue(self.no_state())

    def test_init_refuses_an_invalid_report(self) -> None:
        report = json.loads(self.report.read_text(encoding="utf-8"))
        report["findings"][0]["severity"] = "CRITICAL"
        self.report.write_text(json.dumps(report), encoding="utf-8")
        code, envelope, _ = self.init(*EXAMPLE_ARGS)
        self.assertEqual(code, 2)
        self.assertIn("the report is not valid", envelope["data"]["error"])
        self.assertTrue(self.no_state())

    def test_init_writes_beside_the_report_and_nothing_in_the_target(self) -> None:
        before = tree_bytes(self.target)
        envelope = self.init_ok()
        self.assertEqual(tree_bytes(self.target), before)
        self.assertEqual(Path(envelope["data"]["state"]), self.json_path)
        self.assertEqual(Path(envelope["data"]["markdown"]), self.md_path)
        self.assertEqual(
            sorted(path.name for path in self.state_dir.iterdir()), sorted([REPORT.name, JSON_NAME, MD_NAME])
        )

    def test_init_refuses_a_report_inside_the_target(self) -> None:
        inside = self.target / "docs" / "agentic-readiness-report" / REPORT.name
        inside.parent.mkdir(parents=True)
        shutil.copyfile(REPORT, inside)
        before = tree_bytes(self.target)
        code, envelope, err = self.init(*EXAMPLE_ARGS, report=inside)
        self.assertEqual(code, 1)
        self.assertIn("the report's folder is inside the target", envelope["data"]["error"])
        self.assertIn("keep the report in the audit's output folder, outside the target", err)
        self.assertEqual(tree_bytes(self.target), before)

    def test_init_refuses_a_missing_report(self) -> None:
        code, envelope, _ = self.init(report=self.target / "nothing.json")
        self.assertEqual(code, 1)
        self.assertIn("report not found", envelope["data"]["error"])

    def test_init_refuses_a_workspace_that_links_into_the_target(self) -> None:
        inside = self.target / "reports"
        inside.mkdir()
        shutil.copyfile(REPORT, inside / REPORT.name)
        link = self.tmp / "linked-run"
        link.symlink_to(inside, target_is_directory=True)
        code, envelope, _ = self.init(*EXAMPLE_ARGS, report=link / REPORT.name)
        self.assertEqual(code, 1)
        self.assertIn("the report's folder is inside the target", envelope["data"]["error"])
        self.assertEqual(sorted(path.name for path in inside.iterdir()), [REPORT.name])

    def test_init_refuses_a_state_file_that_is_a_symlink(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        decoy = self.tmp / "decoy.md"
        decoy.write_text("keep\n", encoding="utf-8")
        self.md_path.symlink_to(decoy)
        code, envelope, _ = self.init(*EXAMPLE_ARGS)
        self.assertEqual(code, 1)
        self.assertIn("is a symlink", envelope["data"]["error"])
        self.assertEqual(decoy.read_text(encoding="utf-8"), "keep\n")
        self.assertFalse(self.json_path.exists())

    def test_init_refuses_a_check_with_no_theme(self) -> None:
        reduced = {check: theme for check, theme in progress.CHECK_THEME.items() if check != "CMD-01"}
        with mock.patch.object(progress, "CHECK_THEME", reduced):
            code, envelope, _ = self.init(*EXAMPLE_ARGS)
        self.assertEqual(code, 2)
        self.assertIn("checks with no theme: CMD-01", envelope["data"]["error"])
        self.assertFalse(self.json_path.exists())

    def test_init_refuses_a_bad_date_and_sha(self) -> None:
        for extra, message in ((("--date", "29-10-2026"), "--date must be"), (("--framework-rev", "XYZ"), "7 to 40")):
            with self.subTest(extra):
                code, envelope, _ = self.init(*extra)
                self.assertEqual(code, 1)
                self.assertIn(message, envelope["data"]["error"])

    def test_a_killed_init_leaves_no_state_and_no_temporary_file(self) -> None:
        with mock.patch("os.replace", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                progress.handler(["init", "--report", str(self.report), "--target", str(self.target), *EXAMPLE_ARGS])
        self.assertFalse(self.json_path.exists())
        self.assertEqual(self.temporaries(), [])


class ShowTests(TargetCase):
    def test_show_summarises_the_state(self) -> None:
        self.place_state(LATER_STATE)
        code, envelope, err = call(["show", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 0)
        data = envelope["data"]
        self.assertEqual(data["label"], "example-service")
        self.assertEqual(data["statuses"]["partial"], 1)
        self.assertEqual(data["skipped"], ["F-004"])
        self.assertEqual((data["debt"], data["preferences"], data["not_queued"]), (1, 2, 2))
        self.assertEqual(data["themes"][0], {"id": "T1", "status": "merged", "items": 2, "open": 1})
        self.assertIn("8 items (3 queued, 1 in_progress, 1 done, 1 partial, 1 deferred, 1 skipped)", err)

    def test_show_json_prints_the_state(self) -> None:
        self.place_state(LATER_STATE)
        code, envelope, _ = call(["show", "--workspace", str(self.state_dir), "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(envelope["data"]["state"], json.loads(LATER_STATE.read_text(encoding="utf-8")))
        self.assertIs(envelope["truncated"], False)

    def test_show_json_bounds_a_long_log_and_keeps_the_newest(self) -> None:
        state = json.loads(LATER_STATE.read_text(encoding="utf-8"))
        state["log"] = [
            {"date": "2026-11-01", "phase": "IR04.2", "event": f"event {n} " + "x" * 400} for n in range(60)
        ]
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.json_path.write_text(json.dumps(state), encoding="utf-8")
        code, envelope, _ = call(["show", "--workspace", str(self.state_dir), "--json"])
        self.assertEqual(code, 0)
        self.assertIs(envelope["truncated"], True)
        shown = envelope["data"]["state"]["log"]
        self.assertTrue(shown[-1]["event"].startswith("event 59 "))
        self.assertEqual(len(shown) + envelope["data"]["omitted"]["log"], 60)

    def test_show_needs_a_state(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        code, envelope, err = call(["show", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 1)
        self.assertIn("no state in", envelope["data"]["error"])
        self.assertIn("progress.py init", err)

    def test_two_states_need_a_label(self) -> None:
        self.place_state(LATER_STATE)
        other = json.loads(LATER_STATE.read_text(encoding="utf-8"))
        other["repo"]["label"] = "other"
        (self.state_dir / "other-agentic-readiness-state.json").write_text(json.dumps(other), encoding="utf-8")
        code, envelope, _ = call(["show", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 1)
        self.assertIn("pick one with --label: example-service, other", envelope["data"]["error"])
        code, envelope, _ = call(["show", "--workspace", str(self.state_dir), "--label", "other"])
        self.assertEqual((code, envelope["data"]["label"]), (0, "other"))

    def test_show_refuses_an_invalid_state(self) -> None:
        state = json.loads(LATER_STATE.read_text(encoding="utf-8"))
        state["items"][0]["status"] = "skipped"
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.json_path.write_text(json.dumps(state), encoding="utf-8")
        code, envelope, _ = call(["show", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 2)
        self.assertTrue(any("needs a reason" in error for error in envelope["data"]["errors"]))

    def test_show_refuses_a_repeated_key(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.json_path.write_text('{"schema_version": "0.1", "schema_version": "0.1"}', encoding="utf-8")
        code, envelope, _ = call(["show", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 2)
        self.assertIn("repeats the key", envelope["data"]["error"])


class NextStepTests(TargetCase):
    """`show` says the stage and step of implement/SKILL.md a session goes on with: one rule per test."""

    def setUp(self) -> None:
        import _progress_transitions

        super().setUp()
        # These tests are about theme order, and the shipped baseline list changes with every FP3 leaf: read none.
        empty = self.tmp / "empty-baseline.json"
        empty.write_text(json.dumps({"schema_version": "0.1", "practices": []}), encoding="utf-8")
        patch = mock.patch.object(_progress_transitions, "BASELINE_FILE", empty)
        patch.start()
        self.addCleanup(patch.stop)

    def next_of(self, change: Any = None, *, source: Path = LATER_STATE, mode: Sequence[str] = ()) -> dict[str, Any]:
        state = json.loads(source.read_text(encoding="utf-8"))
        if change is not None:
            change(state)
        self.json_path.write_text(json.dumps(state), encoding="utf-8")
        code, envelope, err = call(["show", "--workspace", str(self.state_dir), *mode])
        self.assertEqual(code, 0, (envelope, err))
        shown: dict[str, Any] = envelope["data"]["next"]
        return shown

    @staticmethod
    def set_item(state: dict[str, Any], finding: str, status: str) -> None:
        item = next(entry for entry in state["items"] if entry["finding"] == finding)
        item["status"] = status

    @staticmethod
    def set_theme(state: dict[str, Any], theme: str, status: str) -> None:
        entry = next(entry for entry in state["themes"] if entry["id"] == theme)
        entry["status"] = status

    def test_an_item_in_progress_is_resumed(self) -> None:
        shown = self.next_of()
        self.assertEqual((shown["stage"], shown["step"]), (3, 4))
        self.assertTrue(shown["text"].startswith("Stage 3, step 4: resume F-003 (T2)"), shown)

    def test_show_json_says_the_same(self) -> None:
        self.assertEqual(self.next_of(mode=["--json"]), self.next_of())

    def test_a_new_state_is_triaged_first(self) -> None:
        shown = self.next_of(source=EXAMPLE_STATE)
        self.assertEqual((shown["stage"], shown["step"]), (1, 1))
        self.assertIn("ci.pr_by_agent", shown["text"])

    def test_a_recorded_pr_preference_ends_triage(self) -> None:
        def triaged(state: dict[str, Any]) -> None:
            state["preferences"].append(
                {
                    "key": "ci.pr_by_agent",
                    "value": "no",
                    "reason": "owner",
                    "by": "owner",
                    "date": "2026-10-29",
                    "phase": "s1",
                }
            )

        shown = self.next_of(triaged, source=EXAMPLE_STATE)
        self.assertEqual((shown["stage"], shown["step"]), (2, 2))

    def test_an_open_theme_is_checked_for_its_merge(self) -> None:
        shown = self.next_of(lambda state: self.set_item(state, "F-003", "done"))
        self.assertEqual((shown["stage"], shown["step"]), (2, 1))
        self.assertEqual(
            shown["text"],
            "Stage 2, step 1: check whether T2 (pr_open) merged, and record each merge; "
            "no other theme can start until they merge.",
        )
        self.assertEqual((shown["theme"], shown["check_first"]), (None, ["T2"]))

    # --- S3.2: the next theme -----------------------------------------------------------------------------

    def picked(self, statuses: dict[str, str], queued: Sequence[tuple[str, str]], **themes: str) -> dict[str, Any]:
        """`next` for a triaged state whose items have `statuses` by check, plus `queued` (finding, check) items."""

        def build(state: dict[str, Any]) -> None:
            state["preferences"].append(
                {
                    "key": "ci.pr_by_agent",
                    "value": "no",
                    "reason": "owner",
                    "by": "owner",
                    "date": "2026-10-29",
                    "phase": "s1",
                }
            )
            template = state["items"][0]
            state["items"] = []
            for number, (check, status) in enumerate(statuses.items(), start=1):
                state["items"].append(self.item(template, f"F-{number:03d}", check, status))
            for finding, check in queued:
                state["items"].append(self.item(template, finding, check, "queued"))
            for theme, status in themes.items():
                entry = next(entry for entry in state["themes"] if entry["id"] == theme)
                entry.update(self.theme_fields(status))

        return self.next_of(build, source=EXAMPLE_STATE)

    @staticmethod
    def item(template: dict[str, Any], finding: str, check: str, status: str) -> dict[str, Any]:
        entry: dict[str, Any] = copy.deepcopy(template)
        entry.update(finding=finding, check=check, theme=progress.CHECK_THEME[check], status=status)
        if status in progress.NEEDS_REASON:
            entry.update(reason="the owner said so", by="owner")
        return entry

    @staticmethod
    def theme_fields(status: str) -> dict[str, Any]:
        fields: dict[str, Any] = {"status": status, "phase": "s1", "branch": "agentic-readiness/s1-x"}
        if status in ("pr_open", "merged"):
            fields["pr"] = 7
        if status == "merged":
            fields["merged_sha"] = "aaaabbbbcccc"
        return fields

    def test_the_first_theme_with_queued_items_is_next(self) -> None:
        shown = self.picked({}, [("F-101", "SEC-01"), ("F-102", "CMD-01")])
        self.assertEqual((shown["stage"], shown["step"], shown["theme"]), (2, 2, "T1"))
        self.assertEqual(shown["text"], "Stage 2, step 2: plan T1, the next theme.")

    def test_a_theme_waits_for_an_unmerged_predecessor_with_work_left(self) -> None:
        shown = self.picked({}, [("F-101", "CI-01"), ("F-102", "SEC-01")], T1="pr_open")
        self.assertEqual((shown["stage"], shown["step"], shown["theme"]), (2, 1, "T3"))
        self.assertEqual(shown["check_first"], ["T1"])
        self.assertTrue(shown["text"].endswith("then T3 is next."), shown)

    def test_a_merged_predecessor_lets_the_theme_start(self) -> None:
        shown = self.picked({"CMD-01": "done"}, [("F-101", "CI-01")], T1="merged")
        self.assertEqual(shown["theme"], "T4")

    def test_a_predecessor_with_nothing_left_counts_as_satisfied(self) -> None:
        shown = self.picked({"EXEC-01": "skipped", "EXEC-02": "deferred"}, [("F-101", "CI-01")])
        self.assertEqual(shown["theme"], "T4")

    def test_an_indirect_predecessor_with_work_left_holds_a_theme_back(self) -> None:
        # T7 waits for T5, which waits for T4, which waits for T2. T4 and T5 have nothing left; T2 is open.
        shown = self.picked({"EXEC-01": "done"}, [("F-101", "AGT-01")], T2="branch_open")
        self.assertEqual((shown["stage"], shown["step"], shown["theme"]), (2, 1, None))

    def test_a_cross_theme_item_neither_holds_its_theme_back_nor_starts_it(self) -> None:
        # EXEC-03 belongs to T2 by family and is worked by T1's define-command-surface.
        shown = self.picked({"CMD-01": "done"}, [("F-101", "EXEC-03"), ("F-102", "CI-01")], T1="merged")
        self.assertEqual(shown["theme"], "T4")
        alone = self.picked({}, [("F-101", "EXEC-03")], T1="merged")
        self.assertEqual((alone["stage"], alone["theme"]), (5, None))
        self.assertIn("no theme works the queued F-101", alone["text"])

    def test_a_cross_theme_item_in_progress_is_resumed_in_the_playbook_theme(self) -> None:
        shown = self.picked({"EXEC-03": "in_progress"}, [], T1="branch_open")
        self.assertEqual((shown["stage"], shown["theme"]), (3, "T1"))
        self.assertIn("F-001 (T1)", shown["text"])

    def test_an_open_branch_with_queued_items_goes_on(self) -> None:
        shown = self.picked({"CMD-01": "done"}, [("F-101", "CMD-02")], T1="branch_open")
        self.assertEqual((shown["stage"], shown["step"], shown["theme"]), (3, 4, "T1"))
        self.assertEqual(shown["check_first"], ["T1"])

    def test_the_cross_theme_checks_come_from_the_catalogue_and_themes(self) -> None:
        self.assertEqual(progress.cross_theme_checks(), {"EXEC-03": "T1", "TST-01": "T1", "EXEC-06": "T7"})

    def test_the_predecessors_are_the_diagram_in_skill_md_and_themes_is_an_order_it_allows(self) -> None:
        skill = (_implement_paths.REPO / "implement" / "SKILL.md").read_text(encoding="utf-8")
        block = skill.split("flowchart LR", 1)[1].split("```", 1)[0]
        edges: dict[str, set[str]] = {theme: set() for theme in progress.THEME_IDS}
        for line in block.splitlines():
            if "-->" in line:
                before, after = line.split("-->")
                edges[after.split()[0].split("[")[0]].add(before.split()[0].split("[")[0])
        self.assertEqual({theme: set(earlier) for theme, earlier in progress.THEME_PREDECESSORS.items()}, edges)
        for theme, earlier_themes in progress.THEME_PREDECESSORS.items():
            for earlier in earlier_themes:
                self.assertLess(progress.THEME_IDS.index(earlier), progress.THEME_IDS.index(theme))

    def test_nothing_queued_and_no_open_theme_closes_out(self) -> None:
        def finished(state: dict[str, Any]) -> None:
            for item in state["items"]:
                if item["status"] in ("queued", "in_progress"):
                    item.update(status="blocked", reason="waits for the owner")
            self.set_theme(state, "T2", "merged")

        shown = self.next_of(finished)
        self.assertEqual((shown["stage"], shown["step"]), (5, 1))


class WorkspaceTests(TargetCase):
    """Every command but init finds the state in the folder --workspace names."""

    def test_a_missing_workspace_is_refused(self) -> None:
        code, envelope, _ = call(["show", "--workspace", str(self.tmp / "nowhere")])
        self.assertEqual(code, 1)
        self.assertIn("workspace not found", envelope["data"]["error"])

    def test_a_workspace_that_is_a_file_is_refused(self) -> None:
        plain = self.tmp / "plain.txt"
        plain.write_text("x\n", encoding="utf-8")
        code, envelope, _ = call(["render", "--workspace", str(plain)])
        self.assertEqual(code, 1)
        self.assertIn("workspace is not a directory", envelope["data"]["error"])

    def test_no_command_but_init_takes_target(self) -> None:
        self.place_state(LATER_STATE)
        for argv in (
            ["show"],
            ["render"],
            ["set-status", "F-001", "in_progress", "--phase", "p"],
            ["skip", "F-001", "--reason", "r", "--by", "owner", "--phase", "p"],
            ["pref", "set", "k", "v", "--reason", "r", "--by", "owner", "--phase", "p"],
            ["theme", "T1", "--status", "branch_open", "--branch", "b", "--phase", "p"],
        ):
            with self.subTest(command=argv[0]):
                code, envelope, _ = call([*argv, "--target", str(self.target)])
                self.assertEqual(code, 1, envelope)
                self.assertIn("--workspace", envelope["data"]["error"])

    def test_a_workspace_reached_through_a_symlink_is_followed(self) -> None:
        self.place_state(LATER_STATE)
        link = self.tmp / "workspace-link"
        link.symlink_to(self.state_dir, target_is_directory=True)
        code, envelope, _ = call(["show", "--workspace", str(link)])
        self.assertEqual((code, envelope["data"]["label"]), (0, "example-service"))

    def test_a_state_file_that_is_a_symlink_is_refused(self) -> None:
        elsewhere = self.tmp / "elsewhere"
        elsewhere.mkdir()
        shutil.copyfile(LATER_STATE, elsewhere / JSON_NAME)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.json_path.symlink_to(elsewhere / JSON_NAME)
        code, envelope, _ = call(["render", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 1)
        self.assertIn("is a symlink", envelope["data"]["error"])
        self.assertFalse(self.md_path.exists())


OLD_STATE_DIR = "docs/agentic-readiness"
OLD_REPORT_DIR = "docs/agentic-readiness-report"


class AdoptTests(TargetCase):
    """`adopt` moves a state the older tools kept in the target into a workspace, and writes nothing in the target."""

    def setUp(self) -> None:
        super().setUp()
        self.old = self.target / OLD_STATE_DIR
        self.old.mkdir(parents=True)
        reports = self.target / OLD_REPORT_DIR
        reports.mkdir(parents=True)
        shutil.copyfile(REPORT, reports / REPORT.name)
        shutil.copyfile(REPORT.with_suffix(".md"), reports / REPORT.with_suffix(".md").name)
        state = json.loads(EXAMPLE_STATE.read_text(encoding="utf-8"))
        state["source_reports"][0]["path"] = f"{OLD_REPORT_DIR}/{REPORT.name}"
        self.write_old(state)
        (self.target / "AGENTS.md").write_text(
            f"# AGENTS.md\n\nRead {OLD_STATE_DIR}/example-service-agentic-readiness-STATE.md first.\n", encoding="utf-8"
        )
        self.workspace = self.tmp / "workspace"
        self.json_path = self.workspace / JSON_NAME
        self.md_path = self.workspace / MD_NAME

    def write_old(self, state: dict[str, Any], name: str = JSON_NAME) -> None:
        (self.old / name).write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")

    def adopt(self, *extra: str, workspace: Path | None = None) -> tuple[int, dict[str, Any], str]:
        where = str(workspace or self.workspace)
        return call(["adopt", "--target", str(self.target), "--workspace", where, "--phase", "IW", *extra])

    def adopt_ok(self, *extra: str) -> dict[str, Any]:
        code, envelope, err = self.adopt("--date", "2026-11-12", *extra)
        self.assertEqual(code, 0, (envelope, err))
        return envelope

    def test_adopt_moves_the_state_and_both_report_files_into_the_workspace(self) -> None:
        before = json.loads((self.old / JSON_NAME).read_text(encoding="utf-8"))
        envelope = self.adopt_ok()
        md_report = REPORT.with_suffix(".md").name
        self.assertEqual(
            sorted(path.name for path in self.workspace.iterdir()), sorted([JSON_NAME, MD_NAME, REPORT.name, md_report])
        )
        self.assertEqual((self.workspace / REPORT.name).read_bytes(), REPORT.read_bytes())
        state = json.loads(self.json_path.read_text(encoding="utf-8"))
        self.assertEqual(state["source_reports"][0]["path"], REPORT.name)
        self.assertEqual(state["log"][:-1], before["log"])
        self.assertEqual(
            state["log"][-1],
            {"date": "2026-11-12", "phase": "IW", "event": f"State adopted from {OLD_STATE_DIR}/{JSON_NAME}."},
        )
        self.assertEqual(self.md_path.read_text(encoding="utf-8"), progress.render(state))
        self.assertEqual(envelope["data"]["copied"], [REPORT.name, md_report])
        self.assertEqual(envelope["data"]["adopted_from"], f"{OLD_STATE_DIR}/{JSON_NAME}")
        code, shown, _ = call(["show", "--workspace", str(self.workspace)])
        self.assertEqual((code, shown["data"]["label"]), (0, "example-service"))

    def test_adopt_leaves_the_target_byte_for_byte(self) -> None:
        before = tree_bytes(self.target)
        self.adopt_ok()
        self.assertEqual(tree_bytes(self.target), before)

    def test_adopt_records_the_ref_tips_of_a_git_target(self) -> None:
        _git.make_repo(self.target, files=())
        envelope = self.adopt_ok()
        ref_path = self.workspace / progress.ref_tips_name("example-service")
        self.assertEqual(Path(envelope["data"]["ref_tips"]), ref_path)
        document = json.loads(ref_path.read_text(encoding="utf-8"))
        self.assertEqual([entry["ref"] for entry in document["refs"]], ["refs/heads/main"])
        code, verified, err = call(["verify-refs", "--target", str(self.target), "--workspace", str(self.workspace)])
        self.assertEqual(code, 0, (verified, err))

    def test_adopt_of_a_target_without_git_warns_and_records_nothing(self) -> None:
        envelope = self.adopt_ok()
        self.assertIsNone(envelope["data"]["ref_tips"])
        self.assertTrue(any("verify-refs cannot guard the history" in w for w in envelope["warnings"]))

    def test_adopt_refuses_a_ref_record_the_workspace_already_holds(self) -> None:
        self.workspace.mkdir()
        (self.workspace / progress.ref_tips_name("example-service")).write_text("{}", encoding="utf-8")
        code, envelope, _ = self.adopt()
        self.assertEqual(code, 1, envelope)
        self.assertIn("a ref record already exists", envelope["data"]["error"])
        self.assertFalse(self.json_path.exists())

    def test_the_envelope_lists_what_the_owner_may_remove(self) -> None:
        code, envelope, err = self.adopt()
        self.assertEqual(code, 0, envelope)
        self.assertEqual(
            envelope["data"]["may_remove"],
            [f"{OLD_STATE_DIR}/", f"{OLD_REPORT_DIR}/", f"the line in AGENTS.md that points at {OLD_STATE_DIR}/"],
        )
        self.assertIn("the target is unchanged", err)
        self.assertIn(f"remove from the target: {OLD_STATE_DIR}/", err)

    def test_the_agents_line_is_listed_only_when_it_is_there(self) -> None:
        (self.target / "AGENTS.md").write_text("# AGENTS.md\n", encoding="utf-8")
        self.assertEqual(self.adopt_ok()["data"]["may_remove"], [f"{OLD_STATE_DIR}/", f"{OLD_REPORT_DIR}/"])

    def test_a_report_that_was_edited_stops_it(self) -> None:
        report = self.target / OLD_REPORT_DIR / REPORT.name
        report.write_text(
            report.read_text(encoding="utf-8").replace("package.json", "package.JSON", 1), encoding="utf-8"
        )
        code, envelope, err = self.adopt()
        self.assertEqual(code, 2, envelope)
        self.assertIn("the report was edited after init", envelope["data"]["error"])
        self.assertIn("restore the report", err)
        self.assertFalse(self.workspace.exists())

    def test_a_workspace_that_holds_the_label_stops_it(self) -> None:
        self.adopt_ok()
        before = self.json_path.read_bytes()
        code, envelope, _ = self.adopt()
        self.assertEqual(code, 1, envelope)
        self.assertIn("already holds a state for example-service", envelope["data"]["error"])
        self.assertEqual(self.json_path.read_bytes(), before)

    def test_two_states_need_a_label(self) -> None:
        other = json.loads((self.old / JSON_NAME).read_text(encoding="utf-8"))
        other["repo"]["label"] = "other"
        self.write_old(other, "other-agentic-readiness-state.json")
        code, envelope, _ = self.adopt()
        self.assertEqual(code, 1, envelope)
        self.assertIn("pick one with --label: example-service, other", envelope["data"]["error"])
        self.assertFalse(self.workspace.exists())
        self.adopt_ok("--label", "example-service")
        self.assertTrue(self.json_path.is_file())

    def test_a_state_file_that_is_a_symlink_stops_it(self) -> None:
        elsewhere = self.tmp / "elsewhere.json"
        (self.old / JSON_NAME).rename(elsewhere)
        (self.old / JSON_NAME).symlink_to(elsewhere)
        code, envelope, _ = self.adopt("--label", "example-service")
        self.assertEqual(code, 1, envelope)
        self.assertIn("is a symlink", envelope["data"]["error"])
        self.assertFalse(self.workspace.exists())

    def test_a_missing_report_stops_it(self) -> None:
        (self.target / OLD_REPORT_DIR / REPORT.name).unlink()
        code, envelope, _ = self.adopt()
        self.assertEqual(code, 1, envelope)
        self.assertIn("a report that is not in the target", envelope["data"]["error"])
        self.assertFalse(self.workspace.exists())

    def test_another_schema_version_stops_it_with_the_plain_message(self) -> None:
        state = json.loads((self.old / JSON_NAME).read_text(encoding="utf-8"))
        state["schema_version"] = "0.2"
        self.write_old(state)
        code, envelope, _ = self.adopt()
        self.assertEqual(code, 2, envelope)
        error = envelope["data"]["error"]
        self.assertIn("the state has schema '0.2'", error)
        self.assertIn("these tools read schema '0.3'", error)
        self.assertIn("run init again from a final report", error)
        self.assertFalse(self.workspace.exists())

    def test_a_workspace_inside_the_target_stops_it(self) -> None:
        code, envelope, _ = self.adopt(workspace=self.target / "state")
        self.assertEqual(code, 1, envelope)
        self.assertIn("the workspace is inside the target", envelope["data"]["error"])
        self.assertFalse((self.target / "state").exists())

    def test_a_different_report_file_in_the_workspace_stops_it(self) -> None:
        self.workspace.mkdir()
        (self.workspace / REPORT.name).write_text("{}\n", encoding="utf-8")
        code, envelope, _ = self.adopt()
        self.assertEqual(code, 1, envelope)
        self.assertIn(f"already holds a different {REPORT.name}", envelope["data"]["error"])
        self.assertEqual((self.workspace / REPORT.name).read_text(encoding="utf-8"), "{}\n")
        self.assertFalse(self.json_path.exists())

    def test_the_same_report_already_in_the_workspace_is_kept(self) -> None:
        self.workspace.mkdir()
        shutil.copyfile(REPORT, self.workspace / REPORT.name)
        envelope = self.adopt_ok()
        self.assertEqual(envelope["data"]["copied"], [REPORT.with_suffix(".md").name])


class RenderTests(TargetCase):
    def test_render_writes_the_golden_markdown(self) -> None:
        self.place_state(LATER_STATE)
        code, envelope, _ = call(["render", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 0)
        self.assertEqual(self.md_path.read_bytes(), LATER_MD.read_bytes())
        self.assertEqual(envelope["data"]["bytes"], len(LATER_MD.read_bytes()))

    def test_render_is_byte_stable_across_runs_key_order_and_list_order(self) -> None:
        state = json.loads(LATER_STATE.read_text(encoding="utf-8"))
        expected = progress.render(state)
        self.assertEqual(progress.render(copy.deepcopy(state)), expected)
        self.assertEqual(progress.render(reversed_keys(state)), expected)
        shuffled = copy.deepcopy(state)
        for key in ("items", "not_queued", "preferences", "themes", "source_reports"):
            shuffled[key].reverse()
        self.assertEqual(progress.render(shuffled), expected)
        self.assertTrue(expected.endswith("|\n") and not expected.endswith("\n\n"))

    def test_render_names_each_theme_and_check_beside_its_id(self) -> None:
        text = progress.render(json.loads(LATER_STATE.read_text(encoding="utf-8")))
        skipped = text.split("## Skipped", 1)[1].split("\n## ", 1)[0]
        self.assertIn(
            "| F-004 | `SEC-02` No key-shaped strings in tracked files | T3 Secrets and environment variables |",
            skipped,
        )
        self.assertIn("| F-001 | `CMD-01` Seven verbs resolvable on one runner | BLOCKER |", text)

    def test_render_gives_a_check_the_catalogue_lacks_by_its_id_alone(self) -> None:
        state = json.loads(LATER_STATE.read_text(encoding="utf-8"))
        with mock.patch.object(progress, "check_titles", return_value={}):
            text = progress.render(state)
        self.assertIn("| F-001 | `CMD-01` | BLOCKER |", text)

    def test_render_escapes_table_cells(self) -> None:
        state = json.loads(LATER_STATE.read_text(encoding="utf-8"))
        state["log"].append({"date": "2026-11-01", "phase": "IR04.2", "event": "a | b\nc"})
        self.assertIn("| 2026-11-01 | IR04.2 | a \\| b c |", progress.render(state))

    def test_render_starts_with_the_heading_and_the_generated_note(self) -> None:
        lines = EXAMPLE_MD.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "# Agentic readiness state: example-service")
        self.assertEqual(lines[2], f"> Generated by `progress.py render` from `{JSON_NAME}`.")
        self.assertIn("Do not edit this file", lines[3])

    def test_a_killed_render_leaves_the_old_file_whole(self) -> None:
        self.place_state(LATER_STATE)
        self.md_path.write_text("old view\n", encoding="utf-8")
        with mock.patch("os.replace", side_effect=OSError("killed")):
            code, envelope, _ = call(["render", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 3)
        self.assertIn("killed", envelope["data"]["error"])
        self.assertEqual(self.md_path.read_text(encoding="utf-8"), "old view\n")
        self.assertEqual(self.temporaries(), [])

    def test_render_sweeps_a_temporary_file_a_killed_write_left(self) -> None:
        self.place_state(LATER_STATE)
        stale = self.state_dir / f".{MD_NAME}.abc123.tmp"
        stale.write_text("half", encoding="utf-8")
        unrelated = self.state_dir / ".other.tmp"
        unrelated.write_text("keep", encoding="utf-8")
        code, envelope, _ = call(["render", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 0)
        self.assertFalse(stale.exists())
        self.assertTrue(unrelated.exists())
        self.assertEqual(len(envelope["warnings"]), 1)

    def test_render_refuses_a_state_whose_label_differs_from_its_name(self) -> None:
        state = json.loads(LATER_STATE.read_text(encoding="utf-8"))
        state["repo"]["label"] = "other"
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.json_path.write_text(json.dumps(state), encoding="utf-8")
        code, envelope, _ = call(["render", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 2)
        self.assertIn("is for 'other'", envelope["data"]["error"])
        self.assertFalse(self.md_path.exists())

    def test_render_refuses_a_markdown_file_that_is_a_symlink(self) -> None:
        self.place_state(LATER_STATE)
        decoy = self.tmp / "decoy.md"
        decoy.write_text("keep\n", encoding="utf-8")
        self.md_path.symlink_to(decoy)
        code, _, _ = call(["render", "--workspace", str(self.state_dir)])
        self.assertEqual(code, 1)
        self.assertEqual(decoy.read_text(encoding="utf-8"), "keep\n")
        self.assertTrue(os.path.islink(self.md_path))


if __name__ == "__main__":
    unittest.main()
