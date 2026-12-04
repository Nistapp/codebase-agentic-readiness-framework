# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project scans for secrets in its pre-commit hook and in CI, with secretlint.

The scaffold is a Node project, so its secret scanner is a Node tool pinned beside its other dev tools: secretlint
with its recommended rule preset, both in `devDependencies`, where the npm entry of Dependabot keeps them current.
These tests render the templates in-process and read the output as text: the two dev dependencies, the
`.secretlintrc.json` config with the recommended preset, the lint-staged entry that scans every staged file, the
`secrets` script that scans the tree, and the blocking step in the CI workflow's `verify` job that runs it.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from _bootstrap_support import IDENTITY, bootstrap, run_main
from test_bootstrap_ci_gate import jobs
from test_bootstrap_workflow_lint import steps, step_value

#: The secretlint packages the scaffold pins, each with its version range.
PACKAGES = {
    "secretlint": "^13.1.0",
    "@secretlint/secretlint-rule-preset-recommend": "^13.1.0",
}

#: The rule preset `.secretlintrc.json` turns on.
PRESET = "@secretlint/secretlint-rule-preset-recommend"


class ScaffoldSecretScanTests(unittest.TestCase):
    """One render with default flags; the tests read its `package.json`, `.secretlintrc.json` and CI workflow."""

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

    def package(self) -> dict[str, Any]:
        data: dict[str, Any] = json.loads((self.target / "package.json").read_text(encoding="utf-8"))
        return data

    def verify_steps(self) -> list[list[str]]:
        text = (self.target / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        return steps(jobs(text)["verify"])

    def test_secretlint_and_its_preset_are_pinned_dev_dependencies(self) -> None:
        dev = self.package()["devDependencies"]
        for name, version in PACKAGES.items():
            with self.subTest(package=name):
                self.assertEqual(dev.get(name), version)
                self.assertNotIn(name, self.package().get("dependencies", {}))

    def test_the_config_turns_on_the_recommended_preset(self) -> None:
        config = json.loads((self.target / ".secretlintrc.json").read_text(encoding="utf-8"))
        self.assertEqual([rule["id"] for rule in config["rules"]], [PRESET])

    def test_the_config_is_a_mandatory_file(self) -> None:
        self.assertIn(".secretlintrc.json", bootstrap.MANDATORY_FILES)

    def test_lint_staged_scans_every_staged_file(self) -> None:
        entry = self.package()["lint-staged"].get("*")
        commands = [entry] if isinstance(entry, str) else list(entry or [])
        self.assertIn("secretlint", commands)

    def test_the_secrets_script_scans_the_tree(self) -> None:
        script = self.package()["scripts"].get("secrets", "")
        self.assertTrue(script.startswith("secretlint "), script)
        self.assertIn('"**/*"', script)
        self.assertIn("--secretlintignore .gitignore", script)

    def test_ci_runs_the_secrets_script_and_blocks(self) -> None:
        scans = [step for step in self.verify_steps() if step_value(step, "run") == "npm run secrets"]
        self.assertEqual(len(scans), 1, self.verify_steps())
        self.assertIsNone(step_value(scans[0], "continue-on-error"))
        self.assertIsNone(step_value(scans[0], "if"))

    def test_the_hook_still_runs_lint_staged(self) -> None:
        text = (self.target / ".husky" / "pre-commit").read_text(encoding="utf-8")
        commands = [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
        self.assertIn("npx lint-staged", commands)


if __name__ == "__main__":
    unittest.main()
