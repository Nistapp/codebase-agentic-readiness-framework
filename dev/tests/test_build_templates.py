# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""Unit tests for ``build_templates.py``: the markers, the map, the stale check and this repository's own jobs."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

import _dev_paths  # noqa: F401  (puts dev/ on sys.path)
import build_templates
from _dev_paths import REPO

S = build_templates.START
E = build_templates.END

SOURCE = f"""{S}

# Rules

Run `make check` first.

{E}

## Local only

Read the ladder.

{S}

## Shared

Notes go in `artefacts/`.

{E}
"""

EXPECTED = """# Rules

Run `<check_command>` first.

## Shared

Notes go in `<scratch_folder>`.
"""


def job_data(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "source": "docs/RULES.md",
        "target": "templates/RULES.md",
        "write": "whole",
        "slots": [
            {"local": "make check", "slot": "<check_command>"},
            {"local": "artefacts/", "slot": "<scratch_folder>"},
        ],
        "drops": [],
    }
    data.update(changes)
    return data


class Workspace:
    """A temporary root with one job file, its source page and, when given, a target."""

    def __init__(self, root: Path, source: str = SOURCE, target: str | None = None, **changes: Any) -> None:
        self.root = root
        (root / "dev/portable").mkdir(parents=True)
        (root / "dev/portable/rules.json").write_text(json.dumps(job_data(**changes)), encoding="utf-8")
        (root / "docs").mkdir()
        (root / "docs/RULES.md").write_text(source, encoding="utf-8")
        if target is not None:
            (root / "templates").mkdir()
            (root / "templates/RULES.md").write_text(target, encoding="utf-8")

    def run(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = build_templates.main(list(argv), root=self.root)
        return code, out.getvalue(), err.getvalue()


class ExtractPortable(unittest.TestCase):
    def test_regions_are_joined_by_one_blank_line(self) -> None:
        got = build_templates.extract_portable(SOURCE, "x.md")
        self.assertEqual(got, "# Rules\n\nRun `make check` first.\n\n## Shared\n\nNotes go in `artefacts/`.\n")

    def test_missing_marker_fails(self) -> None:
        with self.assertRaisesRegex(build_templates.SourceError, "no <!-- portable:start --> marker"):
            build_templates.extract_portable("# Rules\n\nNo markers here.\n", "x.md")

    def test_unclosed_region_fails(self) -> None:
        with self.assertRaisesRegex(build_templates.SourceError, r"x\.md:1: .* is never closed"):
            build_templates.extract_portable(f"{S}\n\ntext\n", "x.md")

    def test_end_without_start_fails(self) -> None:
        with self.assertRaisesRegex(build_templates.SourceError, r"x\.md:3: .* with no open region"):
            build_templates.extract_portable(f"text\n\n{E}\n", "x.md")

    def test_nested_start_fails(self) -> None:
        with self.assertRaisesRegex(build_templates.SourceError, r"x\.md:3: .* inside the region opened on line 1"):
            build_templates.extract_portable(f"{S}\ntext\n{S}\nmore\n{E}\n", "x.md")

    def test_marker_inside_a_line_fails(self) -> None:
        with self.assertRaisesRegex(build_templates.SourceError, "must stand alone on its line"):
            build_templates.extract_portable(f"{S}\ntext {E}\n", "x.md")

    def test_empty_region_fails(self) -> None:
        with self.assertRaisesRegex(build_templates.SourceError, "the portable region is empty"):
            build_templates.extract_portable(f"{S}\n\n{E}\n", "x.md")


class ApplyMap(unittest.TestCase):
    def test_every_occurrence_is_replaced_and_a_drop_removes_text(self) -> None:
        entries = [
            build_templates.Replacement("make check", "<check_command>"),
            build_templates.Replacement("| local row |\n", ""),
        ]
        got = build_templates.apply_map("`make check` and `make check`\n| local row |\n| kept |\n", entries, "x.md")
        self.assertEqual(got, "`<check_command>` and `<check_command>`\n| kept |\n")

    def test_absent_mapped_string_fails(self) -> None:
        entries = [build_templates.Replacement("make gate", "<check_command>")]
        with self.assertRaisesRegex(build_templates.SourceError, "'make gate' is not in the portable text"):
            build_templates.apply_map("Run `make check`.\n", entries, "x.md")


class ParseJob(unittest.TestCase):
    def test_slot_token_needs_an_underscore(self) -> None:
        data = job_data(slots=[{"local": "make check", "slot": "<check-command>"}])
        with self.assertRaisesRegex(build_templates.SourceError, "must look like <word_word>"):
            build_templates.parse_job("rules.json", data)

    def test_unknown_key_fails(self) -> None:
        with self.assertRaisesRegex(build_templates.SourceError, "unknown key 'slot'"):
            build_templates.parse_job("rules.json", job_data(slot=[]))

    def test_unknown_write_mode_fails(self) -> None:
        with self.assertRaisesRegex(build_templates.SourceError, "`write` is 'regions'"):
            build_templates.parse_job("rules.json", job_data(write="regions"))

    def test_drop_needs_a_reason(self) -> None:
        with self.assertRaisesRegex(build_templates.SourceError, r"drops\[0\]: `reason` must be"):
            build_templates.parse_job("rules.json", job_data(drops=[{"local": "x"}]))

    def test_append_is_optional(self) -> None:
        self.assertEqual(build_templates.parse_job("rules.json", job_data()).append, ())

    def test_append_keeps_its_lines_in_order(self) -> None:
        job = build_templates.parse_job(
            "rules.json", job_data(append=["<!-- v <framework_version> -->", "", "## Local"])
        )
        self.assertEqual(job.append, ("<!-- v <framework_version> -->", "", "## Local"))

    def test_append_must_be_a_list_of_one_line_strings(self) -> None:
        for value, message in (
            ("## Local", "`append` must be a list"),
            ([3], r"append\[0\] must be a string of one line"),
            (["a\nb"], r"append\[0\] must be a string of one line"),
            (["", " "], "`append` holds only blank lines"),
        ):
            with self.subTest(value=value), self.assertRaisesRegex(build_templates.SourceError, message):
                build_templates.parse_job("rules.json", job_data(append=value))

    def test_append_refuses_a_token_that_is_not_a_slot(self) -> None:
        with self.assertRaisesRegex(build_templates.SourceError, r"append\[0\]: <framework-version> must look like"):
            build_templates.parse_job("rules.json", job_data(append=["version <framework-version>"]))


class Main(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_write_then_check_is_clean(self) -> None:
        space = Workspace(self.root)
        code, out, _ = space.run("--write")
        self.assertEqual(code, 0)
        self.assertIn("wrote templates/RULES.md", out)
        self.assertEqual((self.root / "templates/RULES.md").read_text(encoding="utf-8"), EXPECTED)
        self.assertEqual(space.run("--check"), (0, "", ""))

    def test_append_closes_the_template_after_one_blank_line(self) -> None:
        space = Workspace(self.root, append=["<!-- Source: version <framework_version>. -->", "", "## Local rules"])
        self.assertEqual(space.run("--write")[0], 0)
        expected = EXPECTED + "\n<!-- Source: version <framework_version>. -->\n\n## Local rules\n"
        self.assertEqual((self.root / "templates/RULES.md").read_text(encoding="utf-8"), expected)

    def test_stale_template_fails_the_check(self) -> None:
        space = Workspace(self.root, target=EXPECTED.replace("Shared", "Old"))
        code, _, err = space.run("--check")
        self.assertEqual(code, 1)
        self.assertIn("templates/RULES.md is stale; run `make update-templates`", err)

    def test_missing_template_fails_the_check(self) -> None:
        code, _, err = Workspace(self.root).run("--check")
        self.assertEqual(code, 1)
        self.assertIn("is stale", err)

    def test_missing_marker_exits_2(self) -> None:
        space = Workspace(self.root, source="# Rules\n\nRun `make check`.\n", target=EXPECTED)
        code, _, err = space.run("--check")
        self.assertEqual(code, 2)
        self.assertIn("docs/RULES.md: no <!-- portable:start --> marker", err)

    def test_absent_mapped_string_exits_2(self) -> None:
        space = Workspace(self.root, source=SOURCE.replace("make check", "make gate"), target=EXPECTED)
        code, _, err = space.run("--write")
        self.assertEqual(code, 2)
        self.assertIn("'make check' is not in the portable text", err)
        self.assertEqual((self.root / "templates/RULES.md").read_text(encoding="utf-8"), EXPECTED)

    def test_slot_token_already_in_the_source_exits_2(self) -> None:
        space = Workspace(self.root, source=SOURCE.replace("first.", "<check_command> first."))
        code, _, err = space.run("--check")
        self.assertEqual(code, 2)
        self.assertIn("already holds the slot token <check_command>", err)

    def test_two_jobs_for_one_target_exit_2(self) -> None:
        space = Workspace(self.root)
        (self.root / "dev/portable/twin.json").write_text(json.dumps(job_data()), encoding="utf-8")
        code, _, err = space.run("--check")
        self.assertEqual(code, 2)
        self.assertIn("another job already writes templates/RULES.md", err)

    def test_empty_job_folder_exits_2(self) -> None:
        (self.root / "dev/portable").mkdir(parents=True)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = build_templates.main(["--check"], root=self.root)
        self.assertEqual(code, 2)
        self.assertIn("holds no job file", err.getvalue())


class RepositoryJobs(unittest.TestCase):
    """This repository's own jobs: every map entry still matches its source, and every slot reaches the template."""

    def test_every_job_renders_with_each_slot(self) -> None:
        jobs = build_templates.load_jobs(REPO)
        self.assertTrue(jobs)
        for job in jobs:
            with self.subTest(job=job.name):
                text = build_templates.render(job, REPO)
                self.assertNotIn("portable:", text)
                for entry in job.replacements:
                    if entry.replace_with:
                        self.assertIn(entry.replace_with, text)
                if job.append:
                    self.assertTrue(text.endswith("\n".join(job.append) + "\n"))

    def test_the_communication_rules_end_with_the_stamp_and_the_local_rules(self) -> None:
        job = next(job for job in build_templates.load_jobs(REPO) if job.name == "communication-rules.json")
        text = build_templates.render(job, REPO)
        self.assertIn("\n<!-- Source: the communication rules of the Codebase Agentic Readiness Framework, ", text)
        self.assertIn(" version <framework_version>. -->\n\n## Local rules\n\n", text)
        last_heading = [line for line in text.splitlines() if line.startswith("## ")][-1]
        self.assertEqual(last_heading, "## Local rules")


if __name__ == "__main__":
    unittest.main()
