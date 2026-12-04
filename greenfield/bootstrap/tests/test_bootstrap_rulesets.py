# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project declares its branch protection as code, in `.github/rulesets/`.

The scaffold writes one GitHub ruleset file for `main` and one for `dev`, so the audit's "`HYG-11` Branch protection
declared as code" check finds them. The files are written, never applied: the owner reviews them and sends each one
with `gh api`, as `RELEASE_PROCESS.md` says. They are modelled on this repository's own `.github/rulesets/`, and hold
no repository or app id, so they fit any repository. These tests render the templates in-process and read the output:
each file is valid JSON and a mandatory file, protects the right branch with no bypass, requires the status checks
the scaffold's workflows emit, and is named by `RELEASE_PROCESS.md`.
"""

from __future__ import annotations

import inspect
import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import Any

from _bootstrap_support import IDENTITY, REPO, bootstrap, run_main

#: Each ruleset file, the branch it protects and the status checks it requires.
RULESETS: dict[str, tuple[str, tuple[str, ...]]] = {
    ".github/rulesets/main-protection.json": ("main", ("CI Gate", "Check source branch")),
    ".github/rulesets/dev-protection.json": ("dev", ("CI Gate",)),
}

#: Keys that would tie a file to one repository, one organisation or one GitHub App installation.
REPOSITORY_ID_KEYS = frozenset({"id", "source", "source_type", "node_id", "integration_id", "actor_id", "_links"})

#: A workflow job's display name: `name: CI Gate`.
JOB_NAME_RE = re.compile(r"^\s+name:\s*(.+?)\s*$", re.M)


def _keys(value: Any) -> set[str]:
    """Every object key anywhere in a parsed JSON value."""
    if isinstance(value, dict):
        return set(value) | {key for item in value.values() for key in _keys(item)}
    if isinstance(value, list):
        return {key for item in value for key in _keys(item)}
    return set()


def _rule(ruleset: dict[str, Any], kind: str) -> dict[str, Any]:
    matches = [rule for rule in ruleset["rules"] if rule["type"] == kind]
    if len(matches) != 1:
        raise AssertionError(f"expected one {kind} rule, found {len(matches)}")
    match: dict[str, Any] = matches[0]
    return match


class ScaffoldRulesetTests(unittest.TestCase):
    """One render with default flags; the tests read its ruleset files, workflows and `RELEASE_PROCESS.md`."""

    tmp: tempfile.TemporaryDirectory[str]
    target: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.target = Path(cls.tmp.name) / "my-lib"
        code, _out, err = run_main([str(cls.target), "--no-git", *IDENTITY])
        if code != 0:
            raise AssertionError(f"scaffold failed ({code}):\n{err}")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def _load(self, rel: str) -> dict[str, Any]:
        data = json.loads((self.target / rel).read_text(encoding="utf-8"))
        self.assertIsInstance(data, dict)
        loaded: dict[str, Any] = data
        return loaded

    def test_each_ruleset_is_written_as_valid_json(self) -> None:
        for rel in RULESETS:
            with self.subTest(rel=rel):
                self.assertTrue((self.target / rel).is_file())
                self.assertIsInstance(self._load(rel)["rules"], list)

    def test_each_file_ends_with_a_newline(self) -> None:
        for rel in RULESETS:
            with self.subTest(rel=rel):
                self.assertTrue((self.target / rel).read_text(encoding="utf-8").endswith("}\n"))

    def test_the_scaffold_holds_no_other_ruleset(self) -> None:
        written = sorted(p.relative_to(self.target).as_posix() for p in (self.target / ".github/rulesets").iterdir())
        self.assertEqual(written, sorted(RULESETS))

    def test_each_ruleset_is_a_mandatory_file(self) -> None:
        for rel in RULESETS:
            with self.subTest(rel=rel):
                self.assertIn(rel, bootstrap.MANDATORY_FILES)

    def test_each_ruleset_protects_its_branch_with_no_bypass(self) -> None:
        for rel, (branch, _checks) in RULESETS.items():
            with self.subTest(rel=rel):
                data = self._load(rel)
                self.assertEqual(data["target"], "branch")
                self.assertEqual(data["enforcement"], "active")
                self.assertEqual(data["conditions"]["ref_name"]["include"], [f"refs/heads/{branch}"])
                self.assertEqual(data["bypass_actors"], [])

    def test_each_ruleset_blocks_deletion_force_push_and_direct_push(self) -> None:
        for rel in RULESETS:
            with self.subTest(rel=rel):
                data = self._load(rel)
                for kind in ("deletion", "non_fast_forward", "pull_request", "required_status_checks"):
                    _rule(data, kind)

    def test_a_sole_maintainer_can_merge(self) -> None:
        for rel in RULESETS:
            with self.subTest(rel=rel):
                params = _rule(self._load(rel), "pull_request")["parameters"]
                self.assertEqual(params["required_approving_review_count"], 0)
                self.assertFalse(params["require_code_owner_review"])
                self.assertIn("merge", params["allowed_merge_methods"])

    def test_each_ruleset_requires_the_checks_the_workflows_emit(self) -> None:
        workflows = self.target / ".github/workflows"
        emitted = {name for path in workflows.glob("*.yml") for name in JOB_NAME_RE.findall(path.read_text("utf-8"))}
        for rel, (_branch, checks) in RULESETS.items():
            with self.subTest(rel=rel):
                params = _rule(self._load(rel), "required_status_checks")["parameters"]
                required = tuple(sorted(item["context"] for item in params["required_status_checks"]))
                self.assertEqual(required, tuple(sorted(checks)))
                self.assertLessEqual(set(required), emitted)

    def test_no_ruleset_holds_a_repository_id(self) -> None:
        for rel in RULESETS:
            with self.subTest(rel=rel):
                self.assertEqual(_keys(self._load(rel)) & REPOSITORY_ID_KEYS, set())

    def test_each_rule_type_is_one_this_repository_uses(self) -> None:
        own: set[str] = set()
        for path in (REPO / ".github/rulesets").glob("*.json"):
            own |= {rule["type"] for rule in json.loads(path.read_text(encoding="utf-8"))["rules"]}
        self.assertTrue(own)
        for rel in RULESETS:
            with self.subTest(rel=rel):
                self.assertLessEqual({rule["type"] for rule in self._load(rel)["rules"]}, own)

    def test_release_process_names_each_file(self) -> None:
        text = (self.target / "RELEASE_PROCESS.md").read_text(encoding="utf-8")
        for rel in RULESETS:
            with self.subTest(rel=rel):
                self.assertIn(f"--input {rel}", text)
                self.assertIn(f"`{rel}`", text)

    def test_the_scaffolder_never_applies_a_ruleset(self) -> None:
        # The one GitHub API path that creates or changes a ruleset: repos/<owner>/<repo>/rulesets.
        self.assertIsNone(re.search(r"repos/\S*/rulesets", inspect.getsource(bootstrap)))


if __name__ == "__main__":
    unittest.main()
