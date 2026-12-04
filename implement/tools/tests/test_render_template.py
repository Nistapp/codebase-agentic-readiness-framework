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


RELEASE = REPO / "greenfield" / "templates" / "RELEASE_PROCESS.md"
PULL_REQUEST = REPO / "greenfield" / "templates" / "github" / "PULL_REQUEST_TEMPLATE.md"

#: A value for every slot of each hygiene template.
HYGIENE_VALUES = {
    "release-process": {"github_owner": "acme", "repository_name": "widgets", "package_name": "@acme/widgets"},
    "pull-request-template": {
        "check_command": "make check",
        "security_command": "make security",
        "style_guide_path": "docs/style.md",
        "adr_policy_path": "docs/adr-policy.md",
        "adr_index_path": "docs/adr/README.md",
    },
}


class HygieneTemplateTests(unittest.TestCase):
    def test_each_hygiene_template_renders_with_no_unfilled_slot(self) -> None:
        for name, values in HYGIENE_VALUES.items():
            with self.subTest(template=name):
                code, envelope, err = run([name, *sets(values)])
                self.assertEqual(code, 0, envelope)
                text = envelope["data"]["text"]
                self.assertEqual(render_template.slots_of(text), [])
                literals = render_template.LITERAL_SLOTS[name]
                self.assertEqual(render_template.literal_slots_of(text, literals), [])
                self.assertEqual(envelope["data"]["filled"], sorted(values))
                self.assertIn(f"rendered {name} into data.text", err)

    def test_the_rest_of_each_hygiene_template_is_its_text(self) -> None:
        for name, path in (("release-process", RELEASE), ("pull-request-template", PULL_REQUEST)):
            with self.subTest(template=name):
                text = run([name, *sets(HYGIENE_VALUES[name])])[1]["data"]["text"]
                expected = path.read_text(encoding="utf-8")
                for slot, value in HYGIENE_VALUES[name].items():
                    literal = render_template.LITERAL_SLOTS[name][slot]
                    expected = expected.replace(literal.found, literal.written(value))
                self.assertEqual(text, expected)

    def test_the_pull_request_template_fills_each_command_in_its_code_span(self) -> None:
        text = run(["pull-request-template", *sets(HYGIENE_VALUES["pull-request-template"])])[1]["data"]["text"]
        self.assertIn('for example "`make check`: passed"', text)
        self.assertIn("- [ ] `make check` passes (format:check → typecheck → test → docs:prose:ratchet)", text)
        self.assertIn("- [ ] `make security` passes", text)
        self.assertIn("the index in `docs/adr/README.md` updated", text)
        self.assertNotIn("npm run", text)

    def test_the_release_page_fills_owner_project_and_package(self) -> None:
        text = run(["release-process", *sets(HYGIENE_VALUES["release-process"])])[1]["data"]["text"]
        self.assertIn("gh api -X PATCH repos/acme/widgets \\", text)
        self.assertIn("`npm stage list @acme/widgets`", text)
        self.assertNotIn("<org>", text)
        self.assertIn("<stage-id>", text)

    def test_each_literal_slot_is_in_its_template(self) -> None:
        for name, path in (("release-process", RELEASE), ("pull-request-template", PULL_REQUEST)):
            text = path.read_text(encoding="utf-8")
            for slot, literal in render_template.LITERAL_SLOTS[name].items():
                with self.subTest(template=name, slot=slot):
                    self.assertTrue(render_template.SLOT_NAME.fullmatch(slot))
                    self.assertIn(literal.found, text)

    def test_an_unfilled_slot_exits_2_and_names_each(self) -> None:
        values = {k: v for k, v in HYGIENE_VALUES["pull-request-template"].items() if k != "security_command"}
        code, envelope, err = run(["pull-request-template", *sets(values)])
        self.assertEqual(code, 2)
        self.assertEqual(envelope["data"]["errors"], ["<security_command>: missing --set security_command=VALUE"])
        self.assertIn("1 slots of pull-request-template are not filled", err)
        code, envelope, _ = run(["release-process", "--set", "github_owner=acme"])
        self.assertEqual(code, 2)
        self.assertEqual(
            envelope["data"]["errors"],
            [
                "<repository_name>: missing --set repository_name=VALUE",
                "<package_name>: missing --set package_name=VALUE",
            ],
        )

    def test_nothing_is_written_when_a_hygiene_slot_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "repo"
            target.mkdir()
            out = Path(tmp) / "RELEASE_PROCESS.md"
            code, _, _ = run(["release-process", "--out", str(out), "--target", str(target)])
            self.assertEqual(code, 2)
            self.assertFalse(out.exists())

    def test_a_hygiene_template_is_written_outside_the_target_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "repo"
            (target / ".github").mkdir(parents=True)
            values = sets(HYGIENE_VALUES["pull-request-template"])
            inside = target / ".github" / "pull_request_template.md"
            code, envelope, _ = run(["pull-request-template", *values, "--out", str(inside), "--target", str(target)])
            self.assertEqual(code, 1)
            self.assertIn("refusing to write inside the target", envelope["data"]["error"])
            self.assertFalse(inside.exists())
            outside = Path(tmp) / "pull_request_template.md"
            code, envelope, _ = run(["pull-request-template", *values, "--out", str(outside), "--target", str(target)])
            self.assertEqual(code, 0, envelope)
            self.assertTrue(outside.read_text(encoding="utf-8").startswith("## What changed\n"))

    def test_a_value_that_holds_a_placeholder_or_a_backtick(self) -> None:
        code, envelope, _ = run(["release-process", "--set", "repository_name=<org>"])
        self.assertEqual(code, 1)
        self.assertIn("holds the slot token <org>", envelope["data"]["error"])
        code, envelope, _ = run(["pull-request-template", "--set", "check_command=`make` check"])
        self.assertEqual(code, 1)
        self.assertIn("holds a backtick", envelope["data"]["error"])


class DropTests(unittest.TestCase):
    RELEASE_SETS = sets({"github_owner": "acme", "repository_name": "widgets"})

    def test_a_dropped_section_goes_whole_with_its_subsections(self) -> None:
        argv = ["release-process", *self.RELEASE_SETS, "--drop-section", "npm Publishing"]
        argv += ["--drop-section", "Branch Hygiene & Automated Cleanup", "--drop-section", "Future Plans"]
        code, envelope, _ = run(argv)
        self.assertEqual(code, 0, envelope)
        text = envelope["data"]["text"]
        self.assertNotIn("## npm Publishing", text)
        self.assertNotIn("Trusted Publishing** (GitHub OIDC, no stored token): on npmjs.com", text)
        self.assertNotIn("### Source-Branch Enforcement", text)
        self.assertNotIn("## Future Plans", text)
        self.assertIn("## Branch Protection (Repository Rulesets)", text)
        self.assertIn("\n## Security\n", text)
        self.assertEqual(
            envelope["data"]["dropped_sections"],
            ["npm Publishing", "Branch Hygiene & Automated Cleanup", "Future Plans"],
        )

    def test_a_dropped_section_takes_its_slots_with_it(self) -> None:
        code, envelope, _ = run(["release-process", *self.RELEASE_SETS, "--drop-section", "npm Publishing"])
        self.assertEqual(code, 0, envelope)
        self.assertNotIn("<package-name>", envelope["data"]["text"])

    def test_the_text_that_stays_is_the_template_s_lines_in_order(self) -> None:
        argv = ["release-process", *self.RELEASE_SETS, "--set", "package_name=widgets"]
        argv += ["--drop-section", "Future Plans", "--drop-section", "Gate Status"]
        text = run(argv)[1]["data"]["text"]
        full = run(["release-process", *self.RELEASE_SETS, "--set", "package_name=widgets"])[1]["data"]["text"]
        lines, kept = iter(full.splitlines()), text.splitlines()
        self.assertTrue(all(line in lines for line in kept))
        self.assertTrue(text.endswith("document only covers release mechanics.\n"))

    def test_the_last_section_leaves_one_newline(self) -> None:
        argv = ["release-process", *self.RELEASE_SETS, "--drop-section", "Security", "--drop-section", "npm Publishing"]
        text = run(argv)[1]["data"]["text"]
        self.assertTrue(text.endswith("removes the back-merge risk described above.\n"), text[-200:])

    def test_a_heading_inside_a_code_block_is_not_a_section(self) -> None:
        argv = ["release-process", *self.RELEASE_SETS, "--drop-section", "Use 'main' as the default branch."]
        code, envelope, _ = run(argv)
        self.assertEqual(code, 1)
        self.assertIn("the template has no such heading", envelope["data"]["error"])

    def test_a_dropped_item_goes_with_its_continuation_lines(self) -> None:
        values = sets(HYGIENE_VALUES["pull-request-template"])
        argv = ["pull-request-template", *values, "--drop-item", "No `any`", "--drop-item", "ADR added"]
        code, envelope, _ = run(argv)
        self.assertEqual(code, 0, envelope)
        text = envelope["data"]["text"]
        self.assertNotIn("@ts-ignore", text)
        self.assertNotIn("ADR_POLICY", text)
        self.assertIn("- [ ] Conventional Commit message format used\n", text)
        self.assertEqual(envelope["data"]["dropped_items"], ["No `any`", "ADR added"])
        argv = ["release-process", *self.RELEASE_SETS, "--drop-section", "npm Publishing"]
        code, envelope, _ = run([*argv, "--drop-item", "CI (`ci.yml`) guards"])
        self.assertEqual(code, 0, envelope)
        self.assertNotIn("format, lint, tests, and build are all blocking", envelope["data"]["text"])
        self.assertIn("- Release automation (`release-and-sync.yml`)", envelope["data"]["text"])

    def test_a_dropped_item_takes_its_slots_with_it(self) -> None:
        values = {k: v for k, v in HYGIENE_VALUES["pull-request-template"].items() if k != "adr_policy_path"}
        values.pop("adr_index_path")
        code, envelope, _ = run(["pull-request-template", *sets(values), "--drop-item", "ADR added"])
        self.assertEqual(code, 0, envelope)

    def test_a_drop_that_matches_nothing_or_too_much(self) -> None:
        cases = (
            (["--drop-section", "Nothing here"], "the template has no such heading"),
            (["--drop-item", "Nothing here"], "no list item of the template starts with this text"),
            (["--drop-item", "`"], "list items start with this text; give more of it"),
            (["--drop-section", "Checklist", "--drop-section", "Checklist"], "is given twice"),
            (["--drop-item", " "], "--drop-item: the text is empty"),
        )
        for extra, message in cases:
            with self.subTest(extra=extra):
                code, envelope, _ = run(["pull-request-template", *extra])
                self.assertEqual(code, 1, envelope)
                self.assertIn(message, envelope["data"]["error"])

    def test_two_headings_with_one_text(self) -> None:
        with self.assertRaises(_common.UsageError) as caught:
            render_template.drop_sections("## A\n\nx\n\n## A\n\ny\n", ["A"])
        self.assertIn("2 headings have this text", str(caught.exception))

    def test_the_communication_rules_are_rendered_whole(self) -> None:
        for extra in (["--drop-section", "Local rules"], ["--drop-item", "Use"]):
            with self.subTest(extra=extra):
                code, envelope, _ = run(["communication-rules", *sets(VALUES), *extra])
                self.assertEqual(code, 1)
                self.assertIn("communication-rules is rendered whole", envelope["data"]["error"])

    def test_no_drop_keeps_the_text_as_it_is(self) -> None:
        text = "# T\n\n- a\n  b\n\n"
        self.assertEqual(render_template.drop_items(render_template.drop_sections(text, []), []), text)


if __name__ == "__main__":
    unittest.main()
