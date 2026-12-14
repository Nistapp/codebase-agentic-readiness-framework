# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`dev/release_notes.py` puts the "Which file do I need?" guide on top of a release's notes, once."""

from __future__ import annotations

import io
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _dev_paths  # noqa: F401  (puts dev/ on sys.path)
import build_skills as bs
import release_notes
from _dev_paths import REPO

TAG = "v9.8.7"
CHANGELOG_ENTRY = "## [9.8.7](https://example.org/compare) (2026-12-03)\n\n### Features\n\n* a change\n"


def run(argv: list[str], stdin: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(sys, "stdin", io.StringIO(stdin)), redirect_stdout(out), redirect_stderr(err):
        code = release_notes.main(argv)
    return code, out.getvalue(), err.getvalue()


class GuideTests(unittest.TestCase):
    def test_the_guide_goes_on_top_and_the_notes_follow_unchanged(self) -> None:
        notes = release_notes.with_guide(CHANGELOG_ENTRY, TAG)
        self.assertTrue(notes.startswith(release_notes.MARKER + "\n## Which file do I need?\n"))
        self.assertTrue(notes.endswith("\n---\n\n" + CHANGELOG_ENTRY))

    def test_a_second_run_changes_nothing(self) -> None:
        once = release_notes.with_guide(CHANGELOG_ENTRY, TAG)
        self.assertEqual(release_notes.with_guide(once, TAG), once)
        self.assertEqual(once.count(release_notes.MARKER), 1)

    def test_the_guide_names_every_release_file_of_the_tag(self) -> None:
        text = release_notes.guide(TAG)
        for name in (
            bs.archive_name(TAG),
            bs.skill_archive_name(bs.BUNDLE_NAME, TAG),
            bs.skill_archive_name(bs.IMPLEMENT_BUNDLE_NAME, TAG),
            "audit.pyz",
            "SHA256SUMS",
            f"{TAG}.sigstore.json",
        ):
            with self.subTest(name=name):
                self.assertIn(f"`{name}`", text)

    def test_the_release_workflow_attaches_exactly_the_files_the_guide_names(self) -> None:
        workflow = (REPO / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn(
            'sha256sum audit.pyz "agentic-readiness-skills-$TAG.zip" '
            '"agentic-readiness-audit-$TAG.zip" "agentic-readiness-implement-$TAG.zip" > SHA256SUMS',
            workflow,
        )
        self.assertIn('"$RELEASE_DIR/$TAG.sigstore.json"', workflow)

    def test_the_install_command_and_link_come_from_the_metadata(self) -> None:
        dist = bs.DISTRIBUTION
        text = release_notes.guide(TAG)
        self.assertIn(f"claude plugin install {dist['plugin_name']} --marketplace {dist['repository']}", text)
        self.assertIn(
            f"https://github.com/{dist['source_repository']}/blob/{TAG}/docs/how-to/install-the-skills.md", text
        )
        self.assertTrue((REPO / "docs" / "how-to" / "install-the-skills.md").is_file())

    def test_empty_notes_get_the_guide_alone(self) -> None:
        self.assertEqual(release_notes.with_guide("", TAG), release_notes.guide(TAG))


class CliTests(unittest.TestCase):
    def test_main_reads_stdin_and_writes_stdout(self) -> None:
        code, out, err = run(["--tag", TAG], CHANGELOG_ENTRY)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, release_notes.with_guide(CHANGELOG_ENTRY, TAG))

    def test_a_tag_that_is_not_a_version_is_refused(self) -> None:
        for tag in ("9.8.7", "v9.8", "v9.8.7-rc1", "latest"):
            with self.subTest(tag=tag):
                code, out, err = run(["--tag", tag], CHANGELOG_ENTRY)
                self.assertEqual((code, out), (1, ""))
                self.assertIn("is not vX.Y.Z", err)

    def test_the_script_runs_as_the_workflow_calls_it(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(REPO / "dev" / "release_notes.py"), "--tag", TAG],
            input=CHANGELOG_ENTRY,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, release_notes.with_guide(CHANGELOG_ENTRY, TAG))


if __name__ == "__main__":
    unittest.main()
