# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project gets weekly, grouped dependency updates with a cooldown and an open-PR limit.

Each Dependabot ecosystem runs weekly, waits at least seven days after a release (the cooldown), opens at most a
few pull requests at once, and groups its minor and patch version updates into one pull request. No entry sets
`target-branch`: Dependabot drops an entry's `groups` for security updates when it does, and the check
"`HYG-09` Dependency update automation configured" marks that down. The tests render the scaffold in-process and
read `.github/dependabot.yml` as text.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from _bootstrap_support import IDENTITY, run_main
from test_bootstrap_workflow_hardening import MIN_COOLDOWN_DAYS, cooldown_days, ecosystems, entry_value

#: Each ecosystem the scaffold's Dependabot file covers.
ECOSYSTEMS = ("npm", "github-actions", "pip")

#: The update types one grouped pull request holds; a major update keeps its own pull request.
GROUPED_UPDATE_TYPES = ["minor", "patch"]


def schedule_interval(block: list[str]) -> str | None:
    """The `interval` of an entry's `schedule`, unquoted, or None when it has none."""
    inside = False
    for line in block:
        if line.startswith("    ") and not line.startswith("     "):
            inside = line.strip() == "schedule:"
            continue
        if inside and line.strip().startswith("interval:"):
            return line.split(":", 1)[1].strip().strip('"')
    return None


def update_types(group: dict[str, object]) -> list[str]:
    """A group's `update-types` list, or an empty list when it has none."""
    value = group.get("update-types")
    return [str(item) for item in value] if isinstance(value, list) else []


def groups(block: list[str]) -> dict[str, dict[str, object]]:
    """Each group of an entry's `groups`: its scalar keys as text and its list keys as lists of unquoted items."""
    found: dict[str, dict[str, object]] = {}
    inside = False
    group: dict[str, object] | None = None
    key: str | None = None
    for line in block:
        stripped = line.strip()
        indent = len(line) - len(line.lstrip(" "))
        if indent == 4:
            inside = stripped == "groups:"
            group = None
            continue
        if not inside or not stripped or stripped.startswith("#"):
            continue
        if indent == 6 and stripped.endswith(":"):
            group = found.setdefault(stripped[:-1], {})
            key = None
        elif group is not None and indent == 8:
            name, value = (part.strip() for part in stripped.split(":", 1))
            key = name
            group[name] = value.strip('"') if value else []
        elif group is not None and key is not None and indent >= 10 and stripped.startswith("- "):
            items = group[key]
            if isinstance(items, list):
                items.append(stripped[2:].strip().strip('"'))
    return found


class ScaffoldDependabotTests(unittest.TestCase):
    """One render with default flags; the tests read its `.github/dependabot.yml`."""

    tmp: tempfile.TemporaryDirectory[str]
    found: dict[str, list[str]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        target = Path(cls.tmp.name) / "my-lib"
        code, _out, err = run_main([str(target), "--no-git", *IDENTITY])
        if code != 0:
            raise AssertionError(f"scaffold failed ({code}):\n{err}")
        cls.found = ecosystems((target / ".github" / "dependabot.yml").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_each_ecosystem_is_covered(self) -> None:
        self.assertEqual(sorted(self.found), sorted(ECOSYSTEMS))

    def test_each_ecosystem_updates_weekly(self) -> None:
        for name, block in self.found.items():
            with self.subTest(ecosystem=name):
                self.assertEqual(schedule_interval(block), "weekly")

    def test_each_ecosystem_has_a_cooldown(self) -> None:
        for name, block in self.found.items():
            with self.subTest(ecosystem=name):
                self.assertGreaterEqual(cooldown_days(block) or 0, MIN_COOLDOWN_DAYS)

    def test_each_ecosystem_limits_its_open_pull_requests(self) -> None:
        # Version updates stay on: a limit of 0 would turn them off.
        for name, block in self.found.items():
            with self.subTest(ecosystem=name):
                limit = entry_value(block, "open-pull-requests-limit")
                self.assertIsNotNone(limit)
                self.assertGreater(int(limit or "0"), 0)

    def test_each_ecosystem_groups_its_minor_and_patch_version_updates(self) -> None:
        for name, block in self.found.items():
            with self.subTest(ecosystem=name):
                grouped = [
                    group
                    for group in groups(block).values()
                    if group.get("applies-to") == "version-updates"
                    and sorted(update_types(group)) == GROUPED_UPDATE_TYPES
                ]
                self.assertEqual(len(grouped), 1, groups(block))

    def test_no_major_update_is_grouped(self) -> None:
        for name, block in self.found.items():
            for group_name, group in groups(block).items():
                with self.subTest(ecosystem=name, group=group_name):
                    self.assertNotIn("major", update_types(group))

    def test_no_entry_sets_a_target_branch(self) -> None:
        # HYG-09 marks down `target-branch` beside `groups`: Dependabot drops the groups for security updates.
        for name, block in self.found.items():
            with self.subTest(ecosystem=name):
                self.assertIsNone(entry_value(block, "target-branch"))


class DependabotReaderTests(unittest.TestCase):
    """The readers above find what they look for, so a pass of the scaffold tests means something."""

    BLOCK = [
        '  - package-ecosystem: "npm"',
        "    schedule:",
        '      interval: "weekly"',
        "    groups:",
        "      # one pull request for the small updates",
        "      minor-and-patch:",
        "        applies-to: version-updates",
        "        update-types:",
        '          - "minor"',
        '          - "patch"',
        "      security-fixes:",
        "        applies-to: security-updates",
        '        patterns: ["*"]',
        "    labels:",
        '      - "dependencies"',
    ]

    def test_the_schedule_interval_is_read(self) -> None:
        self.assertEqual(schedule_interval(self.BLOCK), "weekly")
        self.assertIsNone(schedule_interval(['  - package-ecosystem: "npm"', '    interval: "daily"']))

    def test_groups_are_read_with_their_keys(self) -> None:
        self.assertEqual(
            groups(self.BLOCK),
            {
                "minor-and-patch": {"applies-to": "version-updates", "update-types": ["minor", "patch"]},
                "security-fixes": {"applies-to": "security-updates", "patterns": '["*"]'},
            },
        )

    def test_an_entry_without_groups_has_none(self) -> None:
        self.assertEqual(groups(['  - package-ecosystem: "pip"', "    labels:", '      - "ci"']), {})


if __name__ == "__main__":
    unittest.main()
