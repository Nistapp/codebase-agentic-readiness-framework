# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""``make validate-skills`` validates the distribution tree that users install, not only the loose bundles.

The target builds the tree with ``dev/build_skills.py --dist``, runs ``skills-ref validate`` on both skills inside
it, and runs ``claude plugin validate --strict`` on the tree only when the ``claude`` command exists (SD1.2.3). CI
and ``release.yml`` have no ``claude``, so that step must skip and pass there. These tests read the ``Makefile``
text, like ``test_gate_parity.py``.
"""

from __future__ import annotations

import re
import unittest

import _dev_paths  # noqa: F401  (puts dev/ on sys.path)
from _dev_paths import REPO
from test_ci_parity import MAKEFILE, make_recipe

SKILLS = ("agentic-readiness-audit", "agentic-readiness-implement")
TREE = "dev/dist/skill-dist"


def expand(text: str, recipe: str) -> str:
    """The recipe with ``$(SKILL_DIST)``, the tree's folder, replaced by its value from the ``Makefile``."""

    def value(match: re.Match[str]) -> str:
        found = re.search(rf"^{re.escape(match['name'])}\s*:=[ \t]*(?P<value>[^\n]*)$", text, re.MULTILINE)
        return match[0] if found is None else found["value"].strip()

    return re.sub(r"\$\((?P<name>SKILL_DIST)\)", value, recipe)


class ValidateSkillsTarget(unittest.TestCase):
    def setUp(self) -> None:
        self.makefile = MAKEFILE.read_text(encoding="utf-8")
        self.recipe = expand(self.makefile, make_recipe(self.makefile, "validate-skills"))
        self.lines = [line.strip() for line in self.recipe.splitlines()]

    def test_the_target_builds_the_distribution_tree(self) -> None:
        self.assertIn(f"$(PYTHON) dev/build_skills.py --dist {TREE}", self.lines)

    def test_the_tree_is_git_ignored(self) -> None:
        ignored = (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertTrue(
            any(TREE.startswith(entry.strip("/") + "/") for entry in ignored if entry.startswith("/dev/")),
            f"{TREE} is not under an ignored /dev/ folder",
        )

    def test_both_skills_are_validated_inside_the_tree(self) -> None:
        for skill in SKILLS:
            with self.subTest(skill=skill):
                self.assertIn(f"$(SKILLS_REF) validate {TREE}/skills/{skill}", self.lines)

    def test_the_loose_bundles_are_not_validated_twice(self) -> None:
        self.assertNotIn("dev/dist/skills/", self.recipe)

    def test_the_build_comes_before_each_validation(self) -> None:
        build = self.recipe.index("build_skills.py")
        for later in ("$(SKILLS_REF) validate", "claude plugin validate"):
            with self.subTest(step=later):
                self.assertLess(build, self.recipe.index(later))

    def test_the_claude_call_is_guarded_by_command_v(self) -> None:
        guard = re.search(r"if command -v claude\b[^;]*; then(?P<then>.*?)else(?P<else>.*?)fi", self.recipe, re.DOTALL)
        self.assertIsNotNone(guard, "the claude call is not inside `if command -v claude ...; then ... else ... fi`")
        assert guard is not None
        self.assertIn(f"claude plugin validate --strict {TREE};", guard["then"])
        self.assertNotIn("|| true", guard["then"], "a failed plugin validation must fail the target")
        self.assertNotIn("claude plugin validate --strict", guard["else"], "the else branch must not call claude")
        self.assertRegex(guard["else"], r"echo \"[^\"]*skipped[^\"]*claude[^\"]*not installed\"")
        self.assertEqual(self.recipe.count("claude plugin validate --strict"), 2, "one echo and one call, both guarded")
        self.assertLess(guard.start(), self.recipe.index("claude plugin validate"))

    def test_the_target_stays_out_of_check_and_gate(self) -> None:
        for gate in ("check", "gate"):
            with self.subTest(gate=gate):
                rule = re.search(rf"^{gate}:(?!=)[^\n]*$", self.makefile, re.MULTILINE)
                self.assertIsNotNone(rule)
                assert rule is not None
                self.assertNotIn("validate-skills", rule[0])
        for variable in ("GATE_FIRST", "GATE_THEN"):
            with self.subTest(variable=variable):
                self.assertNotIn("validate-skills", re.findall(rf"^{variable}\s*:=[^\n]*$", self.makefile, re.M)[0])

    def test_no_tool_version_is_written_in_the_recipe(self) -> None:
        # ADR 0003: SKILLS_REF holds the pin; the recipe names no version.
        self.assertNotRegex(self.recipe, r"==\d")


if __name__ == "__main__":
    unittest.main()
