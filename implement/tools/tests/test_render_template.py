# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""Unit tests for ``render_template.py``: the slots, the stamp, the two layouts and the refusal to write in a target.

Every run is in-process, through ``_common.run_tool``, so coverage.py measures the tool.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any, Sequence
from unittest import mock

import _implement_paths  # noqa: F401  (puts the tools folders on sys.path)
import _common
import progress
import render_template

REPO = _implement_paths.REPO
TEMPLATE = REPO / "greenfield" / "templates" / "docs" / "COMMUNICATION_RULES.md"

#: A value for every slot the owner fills.
VALUES = {
    "reader_persona": "a new engineer who knows Go, but not this repository or its terms",
    "check_command": "make check",
    "glossary_links": "[`docs/glossary.md`](glossary.md)",
    "example_codes": "`OPS-12` or `RFC-3`",
    "example_code_names": '"OPS-12 slow login" and "RFC-3 queue design"',
    "mermaid_check": "render it with the Mermaid CLI, or a Mermaid validator",
    "scratch_folder": "notes/",
}


def sets(values: dict[str, str]) -> list[str]:
    return [arg for name, value in values.items() for arg in ("--set", f"{name}={value}")]


def run(argv: Sequence[str]) -> tuple[int, dict[str, Any], str]:
    out, err = io.StringIO(), io.StringIO()
    code = _common.run_tool(render_template.INFO, render_template.handler, list(argv), stdout=out, stderr=err)
    return code, json.loads(out.getvalue()), err.getvalue()


class RenderTests(unittest.TestCase):
    def test_every_slot_is_filled_and_the_rest_is_the_template(self) -> None:
        code, envelope, err = run(["communication-rules", *sets(VALUES)])
        self.assertEqual(code, 0, envelope)
        text = envelope["data"]["text"]
        self.assertEqual(render_template.slots_of(text), [])
        expected = TEMPLATE.read_text(encoding="utf-8")
        for name, value in {**VALUES, "framework_version": progress.FRAMEWORK_RELEASE}.items():
            expected = expected.replace(f"<{name}>", value)
        self.assertEqual(text, expected)
        self.assertEqual(envelope["data"]["filled"], sorted(VALUES))
        self.assertIn("rendered communication-rules into data.text", err)

    def test_the_stamp_carries_the_framework_release_and_local_rules_close_the_file(self) -> None:
        text = run(["communication-rules", *sets(VALUES)])[1]["data"]["text"]
        stamp = (
            "<!-- Source: the communication rules of the Codebase Agentic Readiness Framework, "
            f"version {progress.FRAMEWORK_RELEASE}. -->"
        )
        self.assertIn(f"\n{stamp}\n\n## Local rules\n\n", text)
        self.assertEqual([line for line in text.splitlines() if line.startswith("## ")][-1], "## Local rules")

    def test_a_value_is_written_as_given_and_never_read_again(self) -> None:
        values = {**VALUES, "check_command": "just check <args>"}
        text = run(["communication-rules", *sets(values)])[1]["data"]["text"]
        self.assertIn("Run `just check <args>`", text)

    def test_the_template_has_the_slots_the_tool_knows(self) -> None:
        slots = render_template.slots_of(TEMPLATE.read_text(encoding="utf-8"))
        self.assertEqual(set(slots), {*VALUES, *render_template.TOOL_SLOTS})


class LeftoverTests(unittest.TestCase):
    def test_a_missing_slot_exits_2_and_names_each(self) -> None:
        values = {k: v for k, v in VALUES.items() if k not in ("check_command", "scratch_folder")}
        code, envelope, err = run(["communication-rules", *sets(values)])
        self.assertEqual(code, 2)
        self.assertFalse(envelope["ok"])
        self.assertEqual(
            envelope["data"]["errors"],
            [
                "<check_command>: missing --set check_command=VALUE",
                "<scratch_folder>: missing --set scratch_folder=VALUE",
            ],
        )
        self.assertIn("2 slots of communication-rules are not filled", err)

    def test_nothing_is_written_when_a_slot_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "repo"
            target.mkdir()
            out = Path(tmp) / "rules.md"
            code, _, _ = run(["communication-rules", "--out", str(out), "--target", str(target)])
            self.assertEqual(code, 2)
            self.assertFalse(out.exists())


class UsageTests(unittest.TestCase):
    def assert_usage(self, argv: Sequence[str], message: str) -> None:
        code, envelope, _ = run(argv)
        self.assertEqual(code, 1, envelope)
        self.assertIn(message, envelope["data"]["error"])

    def test_an_unknown_template(self) -> None:
        self.assert_usage(["style-guide"], "no template 'style-guide'; the templates are communication-rules")

    def test_a_malformed_set(self) -> None:
        for pair in ("check_command", "check-command=x", "=x", "Check_Command=x"):
            with self.subTest(pair=pair):
                self.assert_usage(["communication-rules", "--set", pair], "is not NAME=VALUE")

    def test_an_unknown_slot_name_lists_the_known_ones(self) -> None:
        self.assert_usage(["communication-rules", "--set", "test_command=x"], "has no slot <test_command>; its slots")

    def test_the_framework_version_is_not_the_owner_s(self) -> None:
        self.assert_usage(["communication-rules", "--set", "framework_version=9.9.9"], "fills <framework_version>")

    def test_a_repeated_slot(self) -> None:
        argv = ["communication-rules", "--set", "check_command=a", "--set", "check_command=b"]
        self.assert_usage(argv, "--set check_command is given twice")

    def test_an_empty_value(self) -> None:
        self.assert_usage(["communication-rules", "--set", "check_command= "], "the value is empty")

    def test_a_value_that_holds_a_slot_token(self) -> None:
        self.assert_usage(
            ["communication-rules", "--set", "check_command=<scratch_folder>"], "slot token <scratch_folder>"
        )

    def test_an_unknown_flag(self) -> None:
        code, _, _ = run(["communication-rules", "--overwrite"])
        self.assertEqual(code, 1)


class OutTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.target = self.root / "repo"
        (self.target / "docs").mkdir(parents=True)
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()

    def render_to(self, out: Path, *extra: str) -> tuple[int, dict[str, Any], str]:
        return run(["communication-rules", *sets(VALUES), "--out", str(out), "--target", str(self.target), *extra])

    def test_writes_a_new_file_in_the_workspace(self) -> None:
        out = self.workspace / "repo-COMMUNICATION_RULES.md"
        code, envelope, err = self.render_to(out)
        self.assertEqual(code, 0, envelope)
        self.assertEqual(envelope["data"]["out"], str(out.resolve()))
        self.assertNotIn("text", envelope["data"])
        text = run(["communication-rules", *sets(VALUES)])[1]["data"]["text"]
        self.assertEqual(out.read_text(encoding="utf-8"), text)
        self.assertIn("wrote communication-rules to", err)

    def test_refuses_a_path_inside_the_target(self) -> None:
        out = self.target / "docs" / "COMMUNICATION_RULES.md"
        code, envelope, _ = self.render_to(out)
        self.assertEqual(code, 1)
        self.assertIn("refusing to write inside the target", envelope["data"]["error"])
        self.assertFalse(out.exists())

    def test_refuses_a_path_that_reaches_the_target_through_a_symlink(self) -> None:
        link = self.workspace / "into-target"
        os.symlink(self.target, link)
        code, envelope, _ = self.render_to(link / "rules.md")
        self.assertEqual(code, 1)
        self.assertIn("refusing to write inside the target", envelope["data"]["error"])
        self.assertEqual(list((self.target / "docs").iterdir()), [])

    def test_never_replaces_a_file(self) -> None:
        out = self.workspace / "rules.md"
        out.write_text("kept\n", encoding="utf-8")
        code, envelope, _ = self.render_to(out)
        self.assertEqual(code, 1)
        self.assertIn("already exists", envelope["data"]["error"])
        self.assertEqual(out.read_text(encoding="utf-8"), "kept\n")

    def test_out_needs_target(self) -> None:
        code, envelope, _ = run(["communication-rules", *sets(VALUES), "--out", str(self.workspace / "rules.md")])
        self.assertEqual(code, 1)
        self.assertIn("--out needs --target", envelope["data"]["error"])

    def test_out_needs_an_existing_folder(self) -> None:
        code, envelope, _ = self.render_to(self.workspace / "missing" / "rules.md")
        self.assertEqual(code, 1)
        self.assertIn("the folder of --out does not exist", envelope["data"]["error"])

    def test_a_missing_target(self) -> None:
        code, envelope, _ = run(
            ["communication-rules", *sets(VALUES), "--out", str(self.workspace / "r.md"), "--target", "/nonexistent/x"]
        )
        self.assertEqual(code, 1)
        self.assertIn("target not found", envelope["data"]["error"])


class LayoutTests(unittest.TestCase):
    def test_a_checkout_reads_greenfield_templates(self) -> None:
        self.assertEqual(render_template.template_path("communication-rules"), TEMPLATE)

    def test_a_bundle_reads_its_own_copy_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundled = Path(tmp) / "docs" / "COMMUNICATION_RULES.md.tmpl"
            bundled.parent.mkdir()
            shutil.copy2(TEMPLATE, bundled)
            with mock.patch.object(render_template, "BUNDLE_TEMPLATES", Path(tmp)):
                self.assertEqual(render_template.template_path("communication-rules"), bundled)
                code, envelope, _ = run(["communication-rules", *sets(VALUES)])
            self.assertEqual(code, 0, envelope)
            self.assertEqual(envelope["data"]["source"], bundled.as_posix())

    def test_a_missing_template_is_a_usage_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp)
            with (
                mock.patch.object(render_template, "BUNDLE_TEMPLATES", empty),
                mock.patch.object(render_template, "CHECKOUT_TEMPLATES", empty),
            ):
                code, envelope, _ = run(["communication-rules", *sets(VALUES)])
        self.assertEqual(code, 1)
        self.assertIn("the template 'communication-rules' is missing", envelope["data"]["error"])

    def test_the_version_is_the_release_these_tools_belong_to(self) -> None:
        self.assertEqual(render_template.TOOL_SLOTS["framework_version"], progress.FRAMEWORK_RELEASE)
        manifest = json.loads((REPO / ".release-please-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(progress.FRAMEWORK_RELEASE, manifest["."])

    def test_describe(self) -> None:
        code, envelope, _ = run(["--describe"])
        self.assertEqual(code, 0)
        self.assertEqual(envelope["data"]["name"], "render_template")
        self.assertFalse(envelope["data"]["writes_inside_target"])


if __name__ == "__main__":
    unittest.main()
