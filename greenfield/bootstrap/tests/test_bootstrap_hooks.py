# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project's pre-commit hook runs the linter on staged files beside the formatter, and no tests.

The implement recipe's `add-hooks-and-commit-rules` playbook makes the lint hook the default
(`hooks.lint=staged`): the `pre-commit` stage runs the formatter check and the linter on the staged files only.
Tests stay out of every hook; they run in the gate and in CI. These tests render the templates in-process and read
the output as text: `.husky/pre-commit` runs lint-staged, each lint-staged command gets only the staged files, one
of them is `biome check` (Biome's linter and formatter together), and `biome.json` keeps the linter on.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from _bootstrap_support import IDENTITY, run_main

#: Words that start a test run; none may appear in a hook or a lint-staged command.
TEST_RUNNERS = ("vitest", "npm test", "npm run test", "npx test", "jest")


class ScaffoldPreCommitHookTests(unittest.TestCase):
    """One render with default flags; the tests read its hook, `package.json` and `biome.json`."""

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

    def hook_commands(self) -> list[str]:
        """The non-comment, non-blank lines of `.husky/pre-commit`."""
        text = (self.target / ".husky" / "pre-commit").read_text(encoding="utf-8")
        return [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]

    def lint_staged(self) -> dict[str, list[str]]:
        """The lint-staged config of `package.json`: each glob with its list of commands."""
        data = json.loads((self.target / "package.json").read_text(encoding="utf-8"))
        config = data["lint-staged"]
        return {glob: [commands] if isinstance(commands, str) else list(commands) for glob, commands in config.items()}

    def test_the_hook_runs_lint_staged(self) -> None:
        self.assertIn("npx lint-staged", self.hook_commands())

    def test_lint_staged_lints_the_staged_typescript(self) -> None:
        commands = self.lint_staged().get("*.ts", [])
        linters = [command for command in commands if command.startswith(("biome check", "biome lint"))]
        self.assertTrue(linters, commands)
        for command in linters:
            with self.subTest(command=command):
                self.assertNotIn("--linter-enabled=false", command)
                # lint-staged appends the staged files; a path argument would lint the whole tree.
                self.assertNotIn(" .", f"{command} ")

    def test_biome_keeps_its_linter_on(self) -> None:
        config = json.loads((self.target / "biome.json").read_text(encoding="utf-8"))
        self.assertIs(config["linter"]["enabled"], True)

    def test_no_hook_and_no_lint_staged_command_runs_tests(self) -> None:
        commands = self.hook_commands() + [c for cs in self.lint_staged().values() for c in cs]
        for command in commands:
            for runner in TEST_RUNNERS:
                with self.subTest(command=command, runner=runner):
                    self.assertNotIn(runner, command)


if __name__ == "__main__":
    unittest.main()
