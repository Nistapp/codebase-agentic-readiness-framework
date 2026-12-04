# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project's setup makes `dev` the default branch, and no template says it is `main`.

Every pull request opens against the default branch, Dependabot's too: the scaffold's `.github/dependabot.yml` sets
no `target-branch`. The source-branch check refuses a pull request into `main` whose head is not `dev`, so the default
branch must be `dev`. Release Please pins `main` itself with `target-branch`. The setup command in
`RELEASE_PROCESS.md` ("Repository Setup") is one the owner runs; the scaffold applies nothing. The tests render the
scaffold in-process and read its files as text.
"""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from _bootstrap_support import IDENTITY, run_main
from test_bootstrap_ci_gate import jobs
from test_bootstrap_workflow_lint import step_value, steps

#: The flag of the `gh api` setup command that sets the default branch.
_DEFAULT_BRANCH_FLAG = re.compile(r"\bdefault_branch=(?P<branch>[\w./-]+)")
#: A line that names `main` and the default branch together.
_MAIN_AS_DEFAULT = re.compile(r"\bmain\b.*\bdefault[ _]branch\b|\bdefault[ _]branch\b.*\bmain\b", re.I)


def default_branch_flags(text: str) -> list[str]:
    """Each branch a `default_branch=<branch>` flag of the text names."""
    return [match["branch"] for match in _DEFAULT_BRANCH_FLAG.finditer(text)]


def lines_naming_main_as_default(text: str) -> list[str]:
    """Each line that names `main` and the default branch together."""
    return [line for line in text.splitlines() if _MAIN_AS_DEFAULT.search(line)]


class ScaffoldDefaultBranchTests(unittest.TestCase):
    """One render with every optional part; the tests read all of its text files."""

    tmp: tempfile.TemporaryDirectory[str]
    target: Path
    texts: dict[str, str]

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.target = Path(cls.tmp.name) / "my-lib"
        code, _out, err = run_main([str(cls.target), "--no-git", "--cli", "--with-infra", *IDENTITY])
        if code != 0:
            raise AssertionError(f"scaffold failed ({code}):\n{err}")
        cls.texts = {}
        for path in sorted(cls.target.rglob("*")):
            if not path.is_file():
                continue
            try:
                cls.texts[path.relative_to(cls.target).as_posix()] = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_the_setup_command_sets_dev_as_the_default_branch(self) -> None:
        text = self.texts["RELEASE_PROCESS.md"]
        self.assertEqual(default_branch_flags(text), ["dev"])
        self.assertIn("  -f default_branch=dev", text.splitlines())

    def test_no_file_sets_another_default_branch(self) -> None:
        for name, text in self.texts.items():
            with self.subTest(file=name):
                self.assertEqual([branch for branch in default_branch_flags(text) if branch != "dev"], [])

    def test_no_file_says_main_is_the_default_branch(self) -> None:
        for name, text in self.texts.items():
            with self.subTest(file=name):
                self.assertEqual(lines_naming_main_as_default(text), [])

    def test_release_please_pins_main_itself(self) -> None:
        # With `dev` as the default branch, Release Please must name `main`, or it opens its pull request into `dev`.
        workflow = self.texts[".github/workflows/release-and-sync.yml"]
        found = [
            step_value(step, "target-branch")
            for step in steps(jobs(workflow)["release-please"])
            if (step_value(step, "uses") or "").startswith("googleapis/release-please-action@")
        ]
        self.assertEqual(found, ["main"])

    def test_dependabot_follows_the_default_branch(self) -> None:
        lines = self.texts[".github/dependabot.yml"].splitlines()
        keys = [line.strip() for line in lines if not line.lstrip().startswith("#")]
        self.assertGreater(len(keys), 0)
        self.assertFalse(any(key.startswith("target-branch:") for key in keys), keys)


class DefaultBranchReaderTests(unittest.TestCase):
    """The readers above find what they look for, so a pass of the scaffold tests means something."""

    def test_the_default_branch_flags_are_read(self) -> None:
        text = "gh api -X PATCH repos/o/p \\\n  -f default_branch=main\n  -f default_branch=dev\n"
        self.assertEqual(default_branch_flags(text), ["main", "dev"])
        self.assertEqual(default_branch_flags("-f delete_branch_on_merge=true\n"), [])

    def test_a_line_naming_main_as_the_default_is_found(self) -> None:
        text = "\n".join(
            [
                "# Use 'main' as the default branch.",
                "The default branch is `main`.",
                "# Use 'dev' as the default branch.",
                "Release Please pins `main`.",
                "the maintained branch is the mainline",
            ]
        )
        self.assertEqual(
            lines_naming_main_as_default(text),
            ["# Use 'main' as the default branch.", "The default branch is `main`."],
        )


if __name__ == "__main__":
    unittest.main()
