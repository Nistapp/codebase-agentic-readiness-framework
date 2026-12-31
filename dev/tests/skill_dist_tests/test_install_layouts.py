# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The skills run from every folder layout an installer creates, and nothing in a skill is tied to one harness.

The test builds the distribution tree once (`skill_dist.write_dist`), copies it into each install layout under a
fresh temporary folder outside the clone, and runs each skill's tools there with the skill's folder as the working
directory: no harness, no network and no `PYTHONPATH`. The layouts:

- `<project>/.claude/skills/<name>/` and `<project>/.agents/skills/<name>/`, both skills;
- the Claude Code plugin cache, `<home>/.claude/plugins/cache/<marketplace>/<plugin>/<version>/`, the whole tree;
- each skill alone in an otherwise empty skills folder;
- a path with a space in a folder name.

It also proves the portability rules of the tree: the two engine copies are equal file for file, no `SKILL.md`
holds `${CLAUDE_`, each `SKILL.md` frontmatter holds only the Agent Skills keys, and no Markdown file points out of
its skill folder.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import _dev_paths  # noqa: F401
import build_skills as bs
import skill_dist

#: The example report that `test_build_skills.py` validates with the implement bundle alone.
EXAMPLE_REPORT = bs.AUDIT_SCHEMA / "examples" / "example-service.audit-report.20261010T094207Z.json"
#: The frontmatter keys the Agent Skills spec allows; any other key ties a skill to one harness.
ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
#: A link or command path that leaves one skill folder for the other.
SIBLING = "../agentic-readiness-"
LINK = re.compile(r"(?<!!)\[[^\]\n]*\]\(([^)\s]+)\)")
FENCE = re.compile(r"^\s*(```+|~~~+)")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def tree_bytes(root: Path) -> dict[str, bytes]:
    """Every file under `root`, by its POSIX path relative to `root`, with its bytes."""
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def clean_env(home: Path) -> dict[str, str]:
    """The environment of a tool run: no `PYTHON*` variable of the host, `HOME` in the layout, no bytecode files."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTHON")}
    env["HOME"] = str(home)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def run_skill_tool(skill: Path, home: Path, tool: str, *args: str) -> subprocess.CompletedProcess[str]:
    """Run `python3 scripts/tools/<tool> <args>` with the skill's folder as the working directory."""
    return subprocess.run(
        [sys.executable, f"scripts/tools/{tool}", *args],
        cwd=skill,
        capture_output=True,
        text=True,
        check=False,
        env=clean_env(home),
        timeout=120,
    )


def frontmatter(text: str) -> dict[str, Any]:
    """The frontmatter of a `SKILL.md`: top-level `key: value` lines, and one nested block of `  key: value` lines.

    A nested block becomes a dict of its keys. This reads the simple form `build_skills.stamp_frontmatter` writes;
    a line it cannot read fails the test that calls it.
    """
    if not text.startswith("---\n") or "\n---\n" not in text[3:]:
        raise ValueError("no frontmatter block between two '---' lines")
    body = text[4 : text.index("\n---\n", 3)]
    result: dict[str, Any] = {}
    current: str | None = None
    for line in body.splitlines():
        if line.startswith("  ") and current is not None and isinstance(result[current], dict):
            key, sep, value = line.strip().partition(":")
            if not sep:
                raise ValueError(f"not a key line: {line!r}")
            result[current][key] = value.strip().strip('"')
            continue
        key, sep, value = line.partition(":")
        if not sep or not key or key != key.strip():
            raise ValueError(f"not a key line: {line!r}")
        if key in result:
            raise ValueError(f"key {key!r} twice")
        result[key] = value.strip() if value.strip() else {}
        current = key
    return result


def links_outside_fences(text: str) -> list[str]:
    """Every Markdown link target in `text` outside a fenced code block."""
    targets: list[str] = []
    fenced = False
    for line in text.splitlines():
        if FENCE.match(line):
            fenced = not fenced
            continue
        if not fenced:
            targets.extend(match.group(1) for match in LINK.finditer(line))
    return targets


class _Built:
    """The one distribution tree of this module, built in `setUpModule` and removed in `tearDownModule`."""

    tmp_dir: tempfile.TemporaryDirectory[str] | None = None


def setUpModule() -> None:
    _Built.tmp_dir = tempfile.TemporaryDirectory()
    tmp = Path(_Built.tmp_dir.name).resolve()
    bundles = [bs.build_bundle(tmp / "bundles"), bs.build_implement_bundle(tmp / "bundles")]
    skill_dist.write_dist(
        tmp / "dist",
        bundles,
        bs.release_version(),
        metadata=bs.DISTRIBUTION,
        license_file=bs.LICENSE_CODE,
        icon_file=bs.REPO / bs.DISTRIBUTION["icon"],
        pages_dir=bs.PUBLISHED_PAGES,
    )
    shutil.copy(EXAMPLE_REPORT, tmp / EXAMPLE_REPORT.name)


def tearDownModule() -> None:
    if _Built.tmp_dir is not None:
        _Built.tmp_dir.cleanup()
        _Built.tmp_dir = None


def built_root() -> Path:
    """The temporary folder that holds the tree (`dist/`), its bundles and a copy of the example report."""
    assert _Built.tmp_dir is not None, "setUpModule did not run"
    return Path(_Built.tmp_dir.name).resolve()


class InstallLayoutTests(unittest.TestCase):
    tmp: Path
    dist: Path
    names: tuple[str, str]

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = built_root()
        cls.dist = cls.tmp / "dist"
        cls.names = (bs.BUNDLE_NAME, bs.IMPLEMENT_BUNDLE_NAME)

    def _skills_folder(self, root: Path, names: tuple[str, ...]) -> Path:
        """Copy the named skills from the tree into `root`, a new skills folder, and return `root`."""
        for name in names:
            shutil.copytree(self.dist / "skills" / name, root / name)
        return root

    def _plugin_cache(self, home: Path) -> Path:
        """Copy the whole tree to the plugin cache path, named from the tree's own manifests, and return it."""
        market = json.loads((self.dist / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        plugin = json.loads((self.dist / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(market["name"], bs.DISTRIBUTION["marketplace_name"])
        self.assertEqual(plugin["name"], bs.DISTRIBUTION["plugin_name"])
        cache: Path = home / ".claude" / "plugins" / "cache" / market["name"] / plugin["name"] / plugin["version"]
        shutil.copytree(self.dist, cache)
        return cache / "skills"

    def _assert_skill_runs(self, skill: Path, home: Path) -> None:
        """The skill's engine describes itself; the implement skill's progress and report tools run too."""
        self.assertFalse(skill.resolve().is_relative_to(bs.REPO), f"{skill} sits inside the clone")
        done = run_skill_tool(skill, home, "engine.py", "--describe")
        self.assertEqual(done.returncode, 0, f"{skill} engine.py: {done.stderr}")
        self.assertTrue(json.loads(done.stdout)["ok"], f"{skill} engine.py: {done.stdout}")
        if skill.name != bs.IMPLEMENT_BUNDLE_NAME:
            return
        done = run_skill_tool(skill, home, "progress.py", "--describe")
        self.assertEqual(done.returncode, 0, f"{skill} progress.py: {done.stderr}")
        self.assertTrue(json.loads(done.stdout)["ok"], f"{skill} progress.py: {done.stdout}")
        done = run_skill_tool(skill, home, "validate_report.py", str(self.tmp / EXAMPLE_REPORT.name))
        self.assertEqual(done.returncode, 0, f"{skill} validate_report.py: {done.stderr}")
        envelope = json.loads(done.stdout)
        self.assertTrue(envelope["ok"], f"{skill} validate_report.py: {done.stdout}")
        self.assertTrue(envelope["data"]["valid"], f"{skill} validate_report.py: {done.stdout}")

    def _assert_layout_runs(self, label: str, skills_folder: Path, home: Path, names: tuple[str, ...]) -> None:
        self.assertEqual(sorted(p.name for p in skills_folder.iterdir()), sorted(names), label)
        for name in names:
            with self.subTest(layout=label, skill=name):
                self._assert_skill_runs(skills_folder / name, home)

    def test_the_tree_is_built_outside_the_clone(self) -> None:
        self.assertFalse(self.tmp.is_relative_to(bs.REPO), "the temporary folder sits inside the clone")
        self.assertEqual(sorted(p.name for p in (self.dist / "skills").iterdir()), sorted(self.names))

    def test_both_skills_run_from_a_claude_skills_folder(self) -> None:
        project = self.tmp / "claude-project"
        folder = self._skills_folder(project / ".claude" / "skills", self.names)
        self._assert_layout_runs(".claude/skills", folder, project, self.names)

    def test_both_skills_run_from_an_agents_skills_folder(self) -> None:
        project = self.tmp / "agents-project"
        folder = self._skills_folder(project / ".agents" / "skills", self.names)
        self._assert_layout_runs(".agents/skills", folder, project, self.names)

    def test_both_skills_run_from_the_plugin_cache(self) -> None:
        home = self.tmp / "plugin-home"
        folder = self._plugin_cache(home)
        self._assert_layout_runs("plugin cache", folder, home, self.names)

    def test_each_skill_runs_alone_in_an_empty_skills_folder(self) -> None:
        for name in (bs.IMPLEMENT_BUNDLE_NAME, bs.BUNDLE_NAME):
            project = self.tmp / f"alone-{name}"
            folder = self._skills_folder(project / ".agents" / "skills", (name,))
            self._assert_layout_runs(f"{name} alone", folder, project, (name,))

    def test_both_skills_run_from_a_path_with_a_space(self) -> None:
        project = self.tmp / "my project" / "with space"
        folder = self._skills_folder(project / ".claude" / "skills", self.names)
        self._assert_layout_runs("path with a space", folder, project, self.names)

    def test_the_two_engine_copies_are_equal_file_for_file(self) -> None:
        audit, implement = (self.dist / "skills" / name for name in self.names)
        engine = tree_bytes(audit / "scripts" / "engine" / "audit")
        self.assertIn("__main__.py", engine)
        self.assertEqual(engine, tree_bytes(implement / "scripts" / "engine" / "audit"))
        self.assertEqual(
            (audit / "scripts" / "tools" / "engine.py").read_bytes(),
            (implement / "scripts" / "tools" / "engine.py").read_bytes(),
        )


class PortabilityTests(unittest.TestCase):
    dist: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls.dist = built_root() / "dist"

    def skill_mds(self) -> list[Path]:
        found = sorted(self.dist.rglob("SKILL.md"))
        self.assertEqual(
            [p.parent.name for p in found], sorted((bs.BUNDLE_NAME, bs.IMPLEMENT_BUNDLE_NAME)), "one SKILL.md a skill"
        )
        return found

    def test_no_skill_md_names_a_claude_variable(self) -> None:
        for skill_md in self.skill_mds():
            self.assertNotIn("${CLAUDE_", skill_md.read_text(encoding="utf-8"), skill_md.relative_to(self.dist))

    def test_each_frontmatter_holds_only_agent_skills_keys(self) -> None:
        for skill_md in self.skill_mds():
            where = skill_md.relative_to(self.dist).as_posix()
            with self.subTest(skill=where):
                keys = frontmatter(skill_md.read_text(encoding="utf-8"))
                self.assertLessEqual(set(keys), ALLOWED_KEYS, where)
                self.assertEqual(keys["name"], skill_md.parent.name, where)
                metadata = keys.get("metadata", {})
                self.assertIsInstance(metadata, dict, where)
                self.assertEqual([k for k in metadata if k.startswith("github-")], [], where)

    def test_the_frontmatter_reader_reads_what_stamp_frontmatter_writes(self) -> None:
        text = bs.stamp_frontmatter(
            "---\nname: demo\ndescription: A demo: with a colon.\n---\n\n# Demo\n",
            "demo/SKILL.md",
            "name: demo\n",
            "name: bundle\n",
            "9.8.7",
        )
        expected = {"name": "bundle", "description": "A demo: with a colon.", "metadata": {"version": "9.8.7"}}
        self.assertEqual(frontmatter(text), expected)
        for bad in ("no frontmatter\n", "---\nname\n---\n", "---\nname: a\nname: b\n---\n"):
            with self.assertRaises(ValueError, msg=bad):
                frontmatter(bad)

    def test_no_markdown_file_leaves_its_skill_folder(self) -> None:
        for file in sorted(self.dist.rglob("*.md")):
            where = file.relative_to(self.dist).as_posix()
            text = file.read_text(encoding="utf-8")
            self.assertNotIn(SIBLING, text, where)
            parts = file.relative_to(self.dist).parts
            root = (self.dist / parts[0] / parts[1]) if parts[0] == "skills" else self.dist
            root = root.resolve()
            for target in links_outside_fences(text):
                if SCHEME.match(target) or target.startswith("#"):
                    continue
                resolved = (file.parent / target.partition("#")[0]).resolve()
                self.assertTrue(resolved.is_relative_to(root), f"leaves its folder: {where} -> {target}")


if __name__ == "__main__":
    unittest.main()
