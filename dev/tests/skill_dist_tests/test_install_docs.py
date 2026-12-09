# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The install commands in `README.md` and `docs/how-to/install-the-skills.md` name the distribution repository.

Every install command in the two pages (a line of a code block or an inline code span that starts with an
installer) names the repository, the plugin and the marketplace that `distribution` in `dev/skill-bundles.json`
holds. No install command names the source repository or another repository of the same owner. Both pages point at the
live distribution repository without pre-launch caveats, and the install page tells the reader not to install from the
source repository.

The test reads the commands, not the prose around them, so a reworded sentence does not break it.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BUNDLES = REPO / "dev" / "skill-bundles.json"
PAGES = (REPO / "README.md", REPO / "docs" / "how-to" / "install-the-skills.md")
INSTALL_PAGE = PAGES[1]

#: The first words of a command that installs, updates or removes the skills.
INSTALLERS = (
    "claude plugin ",
    "/plugin ",
    "gh skill ",
    "npx skills ",
    "copilot plugin ",
    "codex plugin ",
    "gemini skills ",
    "gemini extensions ",
)

#: The commands each page must show, so the test cannot pass on a page with no command at all.
REQUIRED = ("claude plugin install ", "gh skill install ", "npx skills add ")

_FENCE = re.compile(r"^\s*(```|~~~)")
_SPAN = re.compile(r"`([^`\n]+)`")


def _distribution() -> dict[str, str]:
    """The `distribution` object of `dev/skill-bundles.json`, its text values only."""
    data = json.loads(BUNDLES.read_text(encoding="utf-8"))["distribution"]
    return {key: value for key, value in data.items() if isinstance(value, str)}


def _commands(text: str) -> list[str]:
    """Each line of a fenced code block and each inline code span outside one, that starts with an installer."""
    found: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        candidates = [line.strip()] if in_fence else _SPAN.findall(line)
        for candidate in candidates:
            command = candidate.removeprefix("$ ").strip()
            if command.startswith(INSTALLERS):
                found.append(command)
    return found


def _flat(text: str) -> str:
    """The text with every run of white space, line ends included, made one space."""
    return " ".join(text.split())


class InstallCommandsTest(unittest.TestCase):
    """Each install command in the two pages names the distribution repository and its plugin names."""

    def setUp(self) -> None:
        self.dist = _distribution()
        self.owner, self.name = self.dist["repository"].split("/")
        self.plugin_ref = f"{self.dist['plugin_name']}@{self.dist['marketplace_name']}"

    def _check(self, page: Path, command: str) -> None:
        names = re.findall(rf"{re.escape(self.owner)}/([A-Za-z0-9._-]+)", command)
        for name in names:
            self.assertEqual(name.removesuffix(".git"), self.name, f"{page.name}: {command}")
        self.assertNotIn(self.dist["source_repository"], command, f"{page.name}: {command}")
        for ref in re.findall(r"(?<![/\w.-])([\w.-]+@[\w.-]+)", command):
            self.assertEqual(ref, self.plugin_ref, f"{page.name}: {command}")
        words = command.split()
        if "--marketplace" in words:
            self.assertEqual(words[words.index("--marketplace") - 1], self.dist["plugin_name"], command)
        if words[-2:-1] == ["remove"] and "marketplace" in words:
            self.assertEqual(words[-1], self.dist["marketplace_name"], command)

    def test_every_install_command_names_the_distribution_repository(self) -> None:
        repository = self.dist["repository"]
        for page in PAGES:
            commands = _commands(page.read_text(encoding="utf-8"))
            for required in REQUIRED:
                with self.subTest(page=page.name, required=required):
                    shown = any(c.startswith(required) and repository in c for c in commands)
                    self.assertTrue(shown, f"{page.name}: no {required}for {repository}")
            for command in commands:
                with self.subTest(page=page.name, command=command):
                    self._check(page, command)

    def test_a_command_with_another_repository_fails(self) -> None:
        source = self.dist["source_repository"]
        bad = (
            f"gh skill install {source} --all --agent claude-code --scope user",
            f"npx skills add {source}@v1.0.0 --skill '*' -g -a claude-code -y",
            f"gemini skills install https://github.com/{source}.git --path skills",
            f"claude plugin install {self.dist['plugin_name']}@other",
        )
        for command in bad:
            with self.subTest(command=command), self.assertRaises(AssertionError):
                self._check(PAGES[0], command)

    def test_the_commands_are_found_in_blocks_and_spans(self) -> None:
        text = "```bash\n$ gh skill install a/b\n```\n\nRun `npx skills add a/b` and `ls`.\n"
        self.assertEqual(_commands(text), ["gh skill install a/b", "npx skills add a/b"])


class InstallPagesTest(unittest.TestCase):
    """Both pages name the live distribution repository; the install page warns against the source repository."""

    def test_both_pages_point_at_the_live_distribution_repository(self) -> None:
        repo = _distribution()["repository"]
        stale = f"work from the first release that publishes `{repo}`"
        for page in PAGES:
            flat = _flat(page.read_text(encoding="utf-8"))
            with self.subTest(page=page.name):
                self.assertIn(repo, flat)
                self.assertNotIn(stale, flat)

    def test_the_install_page_warns_against_the_source_repository(self) -> None:
        headings = [line for line in INSTALL_PAGE.read_text(encoding="utf-8").splitlines() if line.startswith("#")]
        self.assertTrue(any("Do not install from the source repository" in line for line in headings))


if __name__ == "__main__":
    unittest.main()
