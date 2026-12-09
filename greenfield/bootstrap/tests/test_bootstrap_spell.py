# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project checks its spelling with typos, locally and in a blocking CI job.

The implement recipe's `configure-quality-tools` playbook offers a spelling check with default yes
(`spell.check=typos`, Steps 8). The scaffold gets the same check: `_typos.toml` at the root, the `spell` script
(read-only) and the `spell:fix` script (writes), and a `spell` job in the CI workflow. That job runs the
`crate-ci/typos` action, pinned by commit SHA with its exact version as a comment, on every push and pull request,
docs-only ones too, and the CI Gate needs it.

A new project starts with no misspelling, so the check blocks from the start. These tests prove that with no typos
binary: this repository's own spell check (`make spell`, part of `make check`) reads the template text with the
typos version the scaffold pins. Each template file it skips, the scaffold's config skips too, and each word it
accepts that the scaffold's word list does not is absent from the template text. So the repository's check passes
only when the scaffold's would.
"""

from __future__ import annotations

import fnmatch
import json
import re
import tempfile
import tomllib
import unittest
from pathlib import Path, PurePosixPath
from typing import Any

from _bootstrap_support import IDENTITY, REPO, TEMPLATES, bootstrap, run_main
from test_bootstrap_ci_gate import GATE, jobs, needs
from test_bootstrap_workflow_lint import steps, step_value

CONFIG = "_typos.toml"
#: The action the CI step uses, pinned by its full commit SHA with the exact version as a trailing comment.
_TYPOS_ACTION = re.compile(r"^crate-ci/typos@[0-9a-f]{40} # v(\d+\.\d+\.\d+)$")
#: The typos pin of this repository's dev tools, as the Makefile reads it.
_REPO_PIN = re.compile(r'^\s*"typos==([^"]+)"', re.M)


def repository_pin() -> str:
    """The typos version that this repository's `make spell` runs."""
    found = _REPO_PIN.search((REPO / "dev" / "tools" / "pyproject.toml").read_text(encoding="utf-8"))
    if found is None:
        raise AssertionError("dev/tools/pyproject.toml pins no typos version")
    return found.group(1)


def excluded(path: str, patterns: list[str]) -> bool:
    """Whether a `[files] extend-exclude` pattern (gitignore form) matches a POSIX path relative to the config.

    A pattern with no inner slash matches the file name at any depth; any other pattern matches the whole path, and a
    leading `**/` matches no folder or any. This is the subset of the gitignore form the two configs use.
    """
    name = PurePosixPath(path).name
    for pattern in patterns:
        bare = pattern.rstrip("/")
        if "/" not in bare:
            if fnmatch.fnmatchcase(name, bare):
                return True
            continue
        anchored = bare.lstrip("/")
        if anchored.startswith("**/"):
            rest = anchored[3:]
            if fnmatch.fnmatchcase(path, rest) or fnmatch.fnmatchcase(path, f"*/{rest}"):
                return True
        elif fnmatch.fnmatchcase(path, anchored):
            return True
    return False


def holds_word(text: str, word: str) -> bool:
    """Whether `text` holds `word` as a typos token would: not inside a longer word, in any case."""
    return re.search(rf"(?i)(?<![a-z]){re.escape(word)}(?![a-z])", text) is not None


def words(config: dict[str, Any]) -> set[str]:
    """The words a typos config accepts, from `[default.extend-words]`."""
    return set(config.get("default", {}).get("extend-words", {}))


def exclusions(config: dict[str, Any]) -> list[str]:
    """The `[files] extend-exclude` patterns of a typos config."""
    return [str(pattern) for pattern in config.get("files", {}).get("extend-exclude", [])]


class ScaffoldSpellTests(unittest.TestCase):
    """One render with default flags; the tests read its config, `package.json` and CI workflow."""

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

    def config(self) -> dict[str, Any]:
        return tomllib.loads((self.target / CONFIG).read_text(encoding="utf-8"))

    def ci_jobs(self) -> dict[str, list[str]]:
        return jobs((self.target / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))

    def spell_steps(self) -> list[list[str]]:
        return [step for step in steps(self.ci_jobs()["spell"]) if _TYPOS_ACTION.match(step_value(step, "uses") or "")]

    def test_the_config_is_written_at_the_root_and_checked(self) -> None:
        self.assertIn(CONFIG, bootstrap.MANDATORY_FILES)
        self.assertTrue((self.target / CONFIG).is_file())

    def test_the_config_skips_the_generated_files_only(self) -> None:
        self.assertEqual(sorted(exclusions(self.config())), ["CHANGELOG.md", "package-lock.json"])

    def test_the_word_list_starts_empty(self) -> None:
        self.assertEqual(words(self.config()), set())

    def test_the_spell_script_only_reads(self) -> None:
        scripts = json.loads((self.target / "package.json").read_text(encoding="utf-8"))["scripts"]
        self.assertEqual(scripts["spell"], "typos")
        self.assertEqual(scripts["spell:fix"], "typos --write-changes")

    def test_ci_runs_typos_at_an_exact_version(self) -> None:
        self.assertEqual(len(self.spell_steps()), 1)

    def test_the_ci_pin_is_the_version_this_repository_checks_the_templates_with(self) -> None:
        found = _TYPOS_ACTION.match(step_value(self.spell_steps()[0], "uses") or "")
        self.assertIsNotNone(found)
        self.assertEqual(found.group(1) if found else None, repository_pin())

    def test_the_spell_step_blocks(self) -> None:
        self.assertIsNone(step_value(self.spell_steps()[0], "continue-on-error"))

    def test_the_gate_needs_the_spell_job_and_checks_its_result(self) -> None:
        gate = self.ci_jobs()[GATE]
        self.assertIn("spell", needs(gate))
        self.assertTrue(any("needs.spell.result" in line for line in gate), gate)
        self.assertTrue(any('"$spell" != "success"' in line for line in gate), gate)

    def test_the_spell_job_runs_on_docs_only_changes(self) -> None:
        block = self.ci_jobs()["spell"]
        self.assertEqual(needs(block), [])
        self.assertFalse(any("docs-only" in line for line in block), block)


class FrameworkSpellCheckCoversTheScaffoldTests(unittest.TestCase):
    """This repository's `make spell` reads every template file the scaffold's check reads, as strictly."""

    def setUp(self) -> None:
        self.repo = tomllib.loads((REPO / "_typos.toml").read_text(encoding="utf-8"))
        self.scaffold = tomllib.loads((TEMPLATES / CONFIG).read_text(encoding="utf-8"))
        self.checked = [
            path
            for path in sorted(TEMPLATES.rglob("*"))
            if path.is_file() and not excluded(path.relative_to(TEMPLATES).as_posix(), exclusions(self.scaffold))
        ]

    def test_the_scaffold_checks_some_files(self) -> None:
        self.assertGreater(len(self.checked), 10)

    def test_each_file_the_scaffold_checks_the_repository_checks_too(self) -> None:
        skipped = [
            path.relative_to(REPO).as_posix()
            for path in self.checked
            if excluded(path.relative_to(REPO).as_posix(), exclusions(self.repo))
        ]
        self.assertEqual(skipped, [])

    def test_no_word_only_the_repository_accepts_is_in_the_scaffold(self) -> None:
        extra = words(self.repo) - words(self.scaffold)
        found = sorted(
            f"{path.relative_to(TEMPLATES).as_posix()}: {word}"
            for path in self.checked
            for word in extra
            if holds_word(path.read_text(encoding="utf-8", errors="replace"), word)
        )
        self.assertEqual(found, [])


class ReaderTests(unittest.TestCase):
    """The helpers above match what they claim to, so a pass of the tests above means something."""

    def test_a_bare_pattern_matches_the_name_at_any_depth(self) -> None:
        self.assertTrue(excluded("CHANGELOG.md", ["CHANGELOG.md"]))
        self.assertTrue(excluded("greenfield/templates/CHANGELOG.md", ["CHANGELOG.md"]))
        self.assertTrue(excluded("dev/tools/uv.lock", ["*.lock"]))
        self.assertFalse(excluded("docs/CHANGELOG.md.txt", ["CHANGELOG.md"]))

    def test_a_pattern_with_a_slash_matches_the_whole_path(self) -> None:
        self.assertTrue(excluded("audit/schema/examples/a.json", ["audit/schema/examples/**"]))
        self.assertFalse(excluded("greenfield/audit/schema/examples/a.json", ["audit/schema/examples/**"]))
        self.assertTrue(excluded("a/fixtures/b.md", ["**/fixtures/**"]))
        self.assertTrue(excluded("fixtures/b.md", ["**/fixtures/**"]))
        self.assertFalse(excluded("a/fixture/b.md", ["**/fixtures/**"]))

    def test_a_word_counts_only_on_its_own(self) -> None:
        self.assertTrue(holds_word("the Jod release", "Jod"))
        self.assertTrue(holds_word("mis_cased", "mis"))
        self.assertFalse(holds_word("a mission", "mis"))
        self.assertFalse(holds_word("dismiss", "mis"))

    def test_the_word_list_and_the_exclusions_are_read(self) -> None:
        config: dict[str, Any] = {"files": {"extend-exclude": ["a.md"]}, "default": {"extend-words": {"Jod": "Jod"}}}
        self.assertEqual(exclusions(config), ["a.md"])
        self.assertEqual(words(config), {"Jod"})
        self.assertEqual(exclusions({}), [])
        self.assertEqual(words({}), set())


if __name__ == "__main__":
    unittest.main()
