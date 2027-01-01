# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The skill bundler: each bundle has its three parts (`SKILL.md`, `references/`, `scripts/`) and a `LICENSE`,
the frontmatter name is rewritten for the bundle, and two builds from the same source tree agree file for file.
Neither bundle keeps a framework tool path or a link that leaves it, and the implement bundle's tools, engine
included, run from that bundle alone.

Builds for real, into a temporary directory — there is no fixture to fake this against, since the whole
point is copying this repository's own files; a build that can run only against a double would not prove the
real one works. So this test is slower than most in this suite, but still seconds, not minutes.
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from typing import Any, Sequence

import _dev_paths  # noqa: F401
import _common
import build_skills as bs
import recipe_lint

EXAMPLE_REPORT = bs.AUDIT_SCHEMA / "examples" / "example-service.audit-report.20261010T094207Z.json"
#: Where a tool command in a source page starts; none of them may be left in a bundle.
SOURCE_TOOL_PREFIXES = ("python3 audit/tools/", "python3 implement/tools/", "python3 audit/tools/")
#: A link's text may wrap over lines, but not over a blank line.
LINK = re.compile(r"(?<!!)\[(?:[^\]\n]|\n(?![ \t]*\n))*\]\(([^)\s]+)\)")
FENCE = re.compile(r"^\s*(```+|~~~+)")


def manifest_version() -> str:
    version = json.loads((bs.REPO / ".release-please-manifest.json").read_text(encoding="utf-8"))["."]
    assert isinstance(version, str)
    return version


def frontmatter_version(text: str) -> str | None:
    """The `metadata.version` value inside a `SKILL.md`'s frontmatter, or None."""
    frontmatter = text[: text.index("\n---\n", 3)]
    match = re.search(r'^metadata:\n  version: "([^"]+)"$', frontmatter, re.MULTILINE)
    return match[1] if match else None


def call(argv: Sequence[str]) -> tuple[int, dict[str, Any], str]:
    out, err = io.StringIO(), io.StringIO()
    code = _common.run_tool(bs.INFO, bs.handler, list(argv), stdout=out, stderr=err)
    return code, json.loads(out.getvalue()), err.getvalue()


class BuildSkillsTests(unittest.TestCase):
    def test_describe(self) -> None:
        code, envelope, _ = call(["--describe"])
        self.assertEqual(code, 0)
        self.assertEqual(envelope["data"]["name"], "build_skills")

    def test_bundle_has_its_three_parts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_dir = bs.build_bundle(Path(tmp))
            self.assertEqual(bundle_dir.name, bs.BUNDLE_NAME)
            self.assertTrue((bundle_dir / "SKILL.md").is_file())

            checks = {p.name for p in (bundle_dir / "references" / "checks").glob("*.md")}
            self.assertIn("README.md", checks)
            self.assertIn("01-discovery-and-index.md", checks)

            stacks = {p.name for p in (bundle_dir / "references" / "stacks").glob("*.md")}
            self.assertEqual(stacks, {"README.md", "java.md", "python.md", "typescript-node.md"})

            prompts = {p.name for p in (bundle_dir / "references" / "prompts").iterdir()}
            self.assertEqual(prompts, set(bs.AUDIT_PROMPT_FILES))

            ref_schema = {p.name for p in (bundle_dir / "references" / "schema").iterdir()}
            self.assertEqual(ref_schema, set(bs.SCHEMA_DOC_FILES))

            for name in bs.TOOL_FILES:
                self.assertTrue((bundle_dir / "scripts" / "tools" / name).is_file(), name)
            script_schema = {p.name for p in (bundle_dir / "scripts" / "schema").iterdir()}
            self.assertEqual(script_schema, set(bs.SCHEMA_FILES))
            self.assertTrue((bundle_dir / "scripts" / "catalogue.json").is_file())
            self.assertTrue((bundle_dir / "scripts" / "engine" / "audit" / "__main__.py").is_file())
            self.assertFalse((bundle_dir / "scripts" / "deterministic-audit").exists())
            # The release attaches audit.pyz on its own; the bundle carries the engine tree only.
            self.assertEqual(list(bundle_dir.rglob("*.pyz")), [])

    def test_skill_md_links_the_shared_prompt_inside_the_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_dir = bs.build_bundle(Path(tmp))
            text = (bundle_dir / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("](references/prompts/talking-to-the-user.md)", text)
            self.assertIn("](references/prompts/talking-to-the-user.md#status-report)", text)
            self.assertNotIn("](prompts/talking-to-the-user.md", text)
            self.assertEqual(
                (bundle_dir / "references" / "prompts" / "talking-to-the-user.md").read_bytes(),
                (bs.AUDIT / "prompts" / "talking-to-the-user.md").read_bytes(),
            )

    def test_bundle_carries_the_code_licence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_dir = bs.build_bundle(Path(tmp))
            self.assertEqual((bundle_dir / "LICENSE").read_bytes(), bs.LICENSE_CODE.read_bytes())

    def test_bundled_engine_launcher_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_dir = bs.build_bundle(Path(tmp))
            done = run_bundle_tool(bundle_dir / "scripts" / "tools" / "engine.py", "--describe")
            self.assertEqual(done.returncode, 0, done.stderr)

    def test_skill_md_frontmatter_is_rewritten_for_the_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_dir = bs.build_bundle(Path(tmp))
            text = (bundle_dir / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn(f"\nname: {bs.BUNDLE_NAME}\n", text)
            self.assertNotIn("\nname: audit\n", text)
            self.assertEqual(frontmatter_version(text), manifest_version())

    def test_stamp_frontmatter_puts_the_version_inside_the_frontmatter(self) -> None:
        text = "---\nname: demo\ndescription: A demo.\n---\n\n# Demo\n"
        stamped = bs.stamp_frontmatter(text, "demo/SKILL.md", "name: demo\n", "name: bundle\n", "9.8.7")
        self.assertEqual(
            stamped, '---\nname: bundle\ndescription: A demo.\nmetadata:\n  version: "9.8.7"\n---\n\n# Demo\n'
        )

    def test_stamp_frontmatter_refuses_a_metadata_key_it_would_duplicate(self) -> None:
        text = "---\nname: demo\nmetadata:\n  owner: x\n---\n# Demo\n"
        with self.assertRaisesRegex(_common.ToolError, "already has a metadata key"):
            bs.stamp_frontmatter(text, "demo/SKILL.md", "name: demo\n", "name: bundle\n", "9.8.7")

    def test_stamp_frontmatter_refuses_a_missing_name_line(self) -> None:
        with self.assertRaisesRegex(_common.ToolError, "does not contain 'name: demo"):
            bs.stamp_frontmatter("---\nname: other\n---\n", "demo/SKILL.md", "name: demo\n", "name: b\n", "1.0.0")

    def test_handler_reports_the_bundle_path_and_file_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, envelope, err = call(["--out-dir", tmp])
            self.assertEqual(code, 0)
            self.assertTrue(envelope["ok"])
            bundle = Path(envelope["data"]["bundle"])
            self.assertEqual(bundle, Path(tmp).resolve() / bs.BUNDLE_NAME)
            on_disk = sum(1 for p in bundle.rglob("*") if p.is_file())
            self.assertEqual(envelope["data"]["files"], on_disk)
            self.assertIn("build_skills: wrote", err)

    def test_two_builds_from_the_same_source_agree_file_for_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            first = bs.build_bundle(Path(tmp) / "first")
            second = bs.build_bundle(Path(tmp) / "second")
            first_files = sorted(p.relative_to(first).as_posix() for p in first.rglob("*") if p.is_file())
            second_files = sorted(p.relative_to(second).as_posix() for p in second.rglob("*") if p.is_file())
            self.assertEqual(first_files, second_files)
            for relative in first_files:
                self.assertEqual(
                    (first / relative).read_bytes(),
                    (second / relative).read_bytes(),
                    relative,
                )

    def test_rebuilding_into_the_same_out_dir_replaces_the_bundle_whole(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            bundle_dir = bs.build_bundle(out_dir)
            stray = bundle_dir / "scripts" / "tools" / "leftover-from-a-prior-build.py"
            stray.write_text("# stale\n", encoding="utf-8")
            bs.build_bundle(out_dir)
            self.assertFalse(stray.exists())


def assert_links_resolve_inside(test: unittest.TestCase, bundle: Path) -> None:
    """Every relative link in every Markdown file of `bundle` names an existing file inside it, and a heading there."""
    root = bundle.resolve()
    for file in sorted(bundle.rglob("*.md")):
        text = file.read_text(encoding="utf-8")
        for target in links_outside_fences(text):
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                continue
            where = f"{file.relative_to(bundle)} -> {target}"
            path_part, _, fragment = target.partition("#")
            resolved = (file.parent / path_part).resolve() if path_part else file.resolve()
            test.assertTrue(resolved == root or root in resolved.parents, f"leaves the bundle: {where}")
            test.assertTrue(resolved.exists(), f"does not resolve: {where}")
            if fragment and resolved.suffix == ".md":
                lines = resolved.read_text(encoding="utf-8").splitlines()
                test.assertIn(fragment, recipe_lint.heading_slugs(resolved, lines), f"no such heading: {where}")


def assert_skill_md_within_budget(test: unittest.TestCase, bundle: Path) -> None:
    """The built `SKILL.md`, with the lines the build adds, keeps the source's budget. A marketplace linter counts the
    empty string after the last newline as a line, so this count does too."""
    count = len((bundle / "SKILL.md").read_text(encoding="utf-8").split("\n"))
    test.assertLessEqual(count, recipe_lint.LINE_BUDGET, f"{bundle.name}/SKILL.md")


class AuditBundleLinkTests(unittest.TestCase):
    _tmp: "tempfile.TemporaryDirectory[str]"
    bundle: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.bundle = bs.build_bundle(Path(cls._tmp.name))

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_every_link_resolves_inside_the_bundle(self) -> None:
        assert_links_resolve_inside(self, self.bundle)

    def test_skill_md_keeps_the_line_budget(self) -> None:
        assert_skill_md_within_budget(self, self.bundle)

    def test_a_link_to_a_file_the_bundle_lacks_becomes_plain_text(self) -> None:
        text = (self.bundle / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("(framework: `spec/command-surface.md", text)
        self.assertNotIn("](../", text)

    def test_skill_md_links_the_carried_tools_cli_sections(self) -> None:
        text = (self.bundle / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("](references/tools-cli.md#enginepy)", text)
        reference = (self.bundle / "references" / "tools-cli.md").read_text(encoding="utf-8")
        headings = [line[3:] for line in reference.splitlines() if line.startswith("## ")]
        self.assertEqual(headings, list(bs.AUDIT_TOOLS_CLI_SECTIONS))
        self.assertNotIn("engine's own section", reference)

    def test_no_framework_tool_command_is_left(self) -> None:
        for file in sorted(self.bundle.rglob("*.md")):
            text = file.read_text(encoding="utf-8")
            for prefix in SOURCE_TOOL_PREFIXES:
                self.assertNotIn(prefix, text, file.relative_to(self.bundle))

    def test_the_one_schema_doc_copy_links_the_schema_files_the_tools_read(self) -> None:
        references = (self.bundle / "references" / "schema" / "SCHEMA.md").read_text(encoding="utf-8")
        self.assertIn("](../../scripts/tools/facts.py)", references)
        self.assertIn("](../../scripts/schema/audit-report.schema.json)", references)
        self.assertIn("](../../scripts/schema/catalogue.schema.json)", references)
        self.assertFalse((self.bundle / "scripts" / "schema" / "SCHEMA.md").exists())
        skill = (self.bundle / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("](scripts/schema/audit-intake.schema.json)", skill)

    def test_no_schema_file_is_carried_twice_or_unread(self) -> None:
        names = [p.name for p in self.bundle.rglob("*.schema.json")]
        self.assertEqual(sorted(names), sorted(bs.SCHEMA_FILES))
        self.assertNotIn("eval-expected.schema.json", names)


def links_outside_fences(text: str) -> list[str]:
    prose: list[str] = []
    fenced = False
    for line in text.splitlines():
        if FENCE.match(line):
            fenced = not fenced
            prose.append("")  # a fence ends the paragraph, so no link spans it
        elif not fenced:
            prose.append(line)
    return LINK.findall("\n".join(prose))


class WrappedLinkTests(unittest.TestCase):
    """A link whose text wraps over lines is rewritten like any other; one in a fence or over a blank line is not."""

    SOURCE = bs.IMPLEMENT / "SKILL.md"

    def rewrite(self, text: str) -> str:
        carried = {(bs.IMPLEMENT / "state.md").resolve(): "references/state.md"}
        return bs.rewrite_text(text, self.SOURCE, "SKILL.md", carried, {"references/state.md": {"item-statuses"}})

    def test_a_wrapped_link_to_a_carried_file_is_rewritten(self) -> None:
        text = "as the [state\n   contract](state.md#item-statuses) says\n"
        self.assertEqual(self.rewrite(text), "as the [state\n   contract](references/state.md#item-statuses) says\n")

    def test_a_wrapped_link_to_a_file_not_carried_becomes_plain_text(self) -> None:
        text = "see [the\nrules](AGENTS.md).\n"
        self.assertEqual(self.rewrite(text), "see the\nrules (framework: `implement/AGENTS.md`).\n")

    def test_a_fence_and_a_blank_line_end_the_link_text(self) -> None:
        for text in ("```text\n[a\nb](state.md)\n```\n", "[a\n\nb](state.md)\n", "[a\n```\nx\n```\nb](state.md)\n"):
            with self.subTest(text=text):
                self.assertEqual(self.rewrite(text), text)

    def test_the_link_check_sees_a_wrapped_link(self) -> None:
        self.assertEqual(links_outside_fences("[a\nb](x.md)\n```\n[c](y.md)\n```\n[d](z.md)\n"), ["x.md", "z.md"])


class ImplementBundleTests(unittest.TestCase):
    _tmp: "tempfile.TemporaryDirectory[str]"
    out_dir: Path
    bundle: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out_dir = Path(cls._tmp.name)
        cls.bundle = bs.build_implement_bundle(cls.out_dir)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def markdown_files(self) -> list[Path]:
        return sorted(self.bundle.rglob("*.md"))

    def test_bundle_has_its_three_parts(self) -> None:
        self.assertEqual(self.bundle.name, bs.IMPLEMENT_BUNDLE_NAME)
        for relative in (
            "SKILL.md",
            "references/state.md",
            "references/tool-choice.md",
            "references/prompts/kickoff.md",
            "references/prompts/talking-to-the-user.md",
            "references/playbooks/README.md",
            "references/playbooks/define-command-surface.md",
            "references/checks/04-command-surface.md",
            "references/stacks/java.md",
            "references/adrs/0003-push-and-pr-policy.md",
            "references/adr-policy/ADR_POLICY.md",
            "references/adr-policy/adr-template.md",
            "references/spec/command-surface.md",
            "references/spec/decisions/0002-lint-in-the-gate.md",
            "references/schema/SCHEMA.md",
            "scripts/schema/readiness-state.schema.json",
            "references/tools-cli.md",
            "scripts/catalogue.json",
            "scripts/tools/engine.py",
            "scripts/tools/_audit_tools_path.py",
            "LICENSE",
        ):
            self.assertTrue((self.bundle / relative).is_file(), relative)
        for name in bs.IMPLEMENT_TOOL_FILES:
            self.assertTrue((self.bundle / "scripts" / "tools" / name).is_file(), name)
        script_schema = {p.name for p in (self.bundle / "scripts" / "schema").iterdir()}
        self.assertEqual(script_schema, set(bs.IMPLEMENT_SCHEMA_FILES))
        data_schemas = [name for name in bs.IMPLEMENT_DATA_FILES if name.endswith(".schema.json")]
        self.assertEqual(
            sorted(p.name for p in self.bundle.rglob("*.schema.json")),
            sorted(bs.IMPLEMENT_SCHEMA_FILES + tuple(data_schemas)),
        )
        source_playbooks = {p.name for p in (bs.IMPLEMENT / "playbooks").glob("*.md")}
        bundle_playbooks = {p.name for p in (self.bundle / "references" / "playbooks").glob("*.md")}
        self.assertEqual(bundle_playbooks, source_playbooks)

    def test_bundle_carries_every_playbook_template(self) -> None:
        source = {p.name for p in bs.IMPLEMENT_TEMPLATES.iterdir() if p.suffix == ".py"}
        self.assertEqual(set(bs.IMPLEMENT_TEMPLATE_FILES), source)
        for name in bs.IMPLEMENT_TEMPLATE_FILES:
            copied = self.bundle / "references" / "playbooks" / "templates" / name
            self.assertEqual(copied.read_bytes(), (bs.IMPLEMENT_TEMPLATES / name).read_bytes(), name)

    def test_bundle_carries_the_greenfield_templates_the_render_tool_fills(self) -> None:
        self.assertIn("docs/COMMUNICATION_RULES.md", bs.IMPLEMENT_GREENFIELD_FILES)
        self.assertIn("RELEASE_PROCESS.md", bs.IMPLEMENT_GREENFIELD_FILES)
        self.assertIn("github/PULL_REQUEST_TEMPLATE.md", bs.IMPLEMENT_GREENFIELD_FILES)
        for name in bs.IMPLEMENT_GREENFIELD_FILES:
            copied = self.bundle / "scripts" / "templates" / f"{name}{bs.TEMPLATE_SUFFIX}"
            # Byte for byte: the template's links are for the target's copy, so the bundle never rewrites them.
            self.assertEqual(copied.read_bytes(), (bs.GREENFIELD_TEMPLATES / name).read_bytes(), name)
        files = {p.relative_to(self.bundle).as_posix() for p in self.bundle.rglob("*") if p.is_file()}
        templates = {f for f in files if f.startswith("scripts/templates/")}
        expected = {f"scripts/templates/{name}{bs.TEMPLATE_SUFFIX}" for name in bs.IMPLEMENT_GREENFIELD_FILES}
        self.assertEqual(templates, expected)

    def test_bundle_carries_the_code_licence(self) -> None:
        self.assertEqual((self.bundle / "LICENSE").read_bytes(), bs.LICENSE_CODE.read_bytes())

    def test_bundle_carries_the_baseline_list_and_its_schema_above_the_tools(self) -> None:
        self.assertEqual(bs.IMPLEMENT_DATA_FILES, ("baseline.json", "baseline.schema.json"))
        for name in bs.IMPLEMENT_DATA_FILES:
            copied = self.bundle / "scripts" / name
            self.assertEqual(copied.read_bytes(), (bs.IMPLEMENT / name).read_bytes(), name)

    def test_the_bundle_carries_the_same_engine_copy_as_the_audit_bundle(self) -> None:
        engine = tree_bytes(self.bundle / "scripts" / "engine" / "audit")
        self.assertIn("__main__.py", engine)
        with tempfile.TemporaryDirectory() as tmp:
            audit = bs.build_bundle(Path(tmp))
            self.assertEqual(engine, tree_bytes(audit / "scripts" / "engine" / "audit"))
        self.assertEqual(
            (self.bundle / "scripts" / "tools" / "engine.py").read_bytes(), (bs.AUDIT_TOOLS / "engine.py").read_bytes()
        )
        self.assertFalse((self.bundle / "scripts" / "deterministic-audit").exists())
        self.assertEqual(list(self.bundle.rglob("*.pyz")), [])

    def test_skill_md_frontmatter_is_rewritten_for_the_bundle(self) -> None:
        text = (self.bundle / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"\nname: {bs.IMPLEMENT_BUNDLE_NAME}\n", text)
        self.assertNotIn("\nname: implement\n", text)
        self.assertEqual(frontmatter_version(text), manifest_version())

    def test_skill_md_links_the_shared_prompt(self) -> None:
        text = (self.bundle / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("](references/prompts/talking-to-the-user.md)", text)

    def test_docs_contract_playbook_links_the_carried_adr_policy(self) -> None:
        playbook = self.bundle / "references" / "playbooks" / "establish-docs-contract.md"
        text = playbook.read_text(encoding="utf-8")
        self.assertIn("](../adr-policy/ADR_POLICY.md)", text)
        self.assertIn("](../adr-policy/adr-template.md)", text)

    def test_no_framework_tool_command_is_left(self) -> None:
        for file in self.markdown_files():
            text = file.read_text(encoding="utf-8")
            for prefix in SOURCE_TOOL_PREFIXES:
                self.assertNotIn(prefix, text, file.relative_to(self.bundle))
        skill = (self.bundle / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("python3 scripts/tools/progress.py", skill)
        self.assertIn("python3 scripts/tools/engine.py", skill)

    def test_every_link_resolves_inside_the_bundle(self) -> None:
        assert_links_resolve_inside(self, self.bundle)

    def test_skill_md_keeps_the_line_budget(self) -> None:
        assert_skill_md_within_budget(self, self.bundle)

    def test_tools_cli_reference_keeps_only_the_carried_tools(self) -> None:
        text = (self.bundle / "references" / "tools-cli.md").read_text(encoding="utf-8")
        headings = [line[3:] for line in text.splitlines() if line.startswith("## ")]
        self.assertEqual(headings, list(bs.TOOLS_CLI_SECTIONS))
        self.assertIn("engine.py", bs.TOOLS_CLI_SECTIONS)
        self.assertNotIn("engine's own section", text)

    def test_extract_sections_refuses_a_missing_section(self) -> None:
        with self.assertRaises(_common.ToolError):
            bs.extract_sections("# T\n\n## a\n\ntext\n", ("a", "b"))

    def test_two_builds_agree_file_for_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            second = bs.build_implement_bundle(Path(tmp))
            first_files = sorted(p.relative_to(self.bundle).as_posix() for p in self.bundle.rglob("*") if p.is_file())
            second_files = sorted(p.relative_to(second).as_posix() for p in second.rglob("*") if p.is_file())
            self.assertEqual(first_files, second_files)
            for relative in first_files:
                self.assertEqual((self.bundle / relative).read_bytes(), (second / relative).read_bytes(), relative)

    def test_rebuilding_replaces_the_bundle_whole(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_dir = bs.build_implement_bundle(Path(tmp))
            stray = bundle_dir / "references" / "leftover-from-a-prior-build.md"
            stray.write_text("stale\n", encoding="utf-8")
            bs.build_implement_bundle(Path(tmp))
            self.assertFalse(stray.exists())


def run_bundle_tool(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    return subprocess.run(
        [sys.executable, str(script), *args], capture_output=True, text=True, check=False, env=env, timeout=120
    )


class ImplementBundleRunsTests(unittest.TestCase):
    """The implement bundle's tools run on their own, built alone into an empty folder: no audit bundle beside it."""

    def test_validate_report_validates_the_example_report_with_the_implement_bundle_alone(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            implement = bs.build_implement_bundle(Path(tmp))
            self.assertEqual([p.name for p in Path(tmp).iterdir()], [bs.IMPLEMENT_BUNDLE_NAME])
            done = run_bundle_tool(implement / "scripts" / "tools" / "validate_report.py", str(EXAMPLE_REPORT))
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertTrue(json.loads(done.stdout)["data"]["valid"])

    def test_engine_and_progress_describe_with_the_implement_bundle_alone(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            implement = bs.build_implement_bundle(Path(tmp))
            self.assertEqual([p.name for p in Path(tmp).iterdir()], [bs.IMPLEMENT_BUNDLE_NAME])
            for tool in ("engine.py", "progress.py"):
                done = run_bundle_tool(implement / "scripts" / "tools" / tool, "--describe")
                self.assertEqual(done.returncode, 0, f"{tool}: {done.stderr}")

    def test_handler_builds_both_bundles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code, envelope, _ = call(["--out-dir", tmp])
            self.assertEqual(code, 0)
            names = [bundle["name"] for bundle in envelope["data"]["bundles"]]
            self.assertEqual(names, [bs.BUNDLE_NAME, bs.IMPLEMENT_BUNDLE_NAME])
            for bundle in envelope["data"]["bundles"]:
                on_disk = sum(1 for p in Path(bundle["bundle"]).rglob("*") if p.is_file())
                self.assertEqual(bundle["files"], on_disk)


def tree_bytes(root: Path) -> dict[str, bytes]:
    """Every file under `root`, by its POSIX path relative to `root`, with its bytes."""
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class ArchiveTests(unittest.TestCase):
    """`--archive DIR --tag TAG`: one release zip holds both bundles, byte-reproducibly, and unpacks to their folders."""

    TAG = "v9.8.7"
    NAMES = (bs.BUNDLE_NAME, bs.IMPLEMENT_BUNDLE_NAME)
    _tmp: tempfile.TemporaryDirectory[str]
    tmp: Path
    envelope: dict[str, Any]
    zip_bytes: bytes

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._tmp.name)
        code, envelope, err = call(
            ["--out-dir", str(cls.tmp / "skills"), "--archive", str(cls.tmp / "first"), "--tag", cls.TAG]
        )
        assert code == 0, err
        cls.envelope = envelope
        cls.zip_bytes = (cls.tmp / "first" / bs.archive_name(cls.TAG)).read_bytes()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_handler_reports_the_combined_and_per_skill_archives(self) -> None:
        self.assertEqual(Path(self.envelope["data"]["archive"]).name, f"agentic-readiness-skills-{self.TAG}.zip")
        expected = sorted(
            [
                f"agentic-readiness-skills-{self.TAG}.zip",
                *(bs.skill_archive_name(name, self.TAG) for name in self.NAMES),
            ]
        )
        self.assertEqual(sorted(p.name for p in (self.tmp / "first").iterdir()), expected)
        skill_archives = self.envelope["data"]["skill_archives"]
        self.assertEqual(
            {name: Path(path).name for name, path in skill_archives.items()},
            {name: bs.skill_archive_name(name, self.TAG) for name in self.NAMES},
        )
        self.assertTrue(all("archive" not in bundle for bundle in self.envelope["data"]["bundles"]))

    def test_each_per_skill_zip_unpacks_one_bundle_and_fits_claudes_200_entry_cap(self) -> None:
        for name in self.NAMES:
            zip_path = self.tmp / "first" / bs.skill_archive_name(name, self.TAG)
            with zipfile.ZipFile(zip_path) as zf:
                infos = zf.infolist()
                self.assertEqual({i.filename.split("/")[0] for i in infos}, {name}, name)
                self.assertLessEqual(len(infos), 200, f"{name}: {len(infos)} zip entries exceed 200")
                out = self.tmp / f"unpacked-{name}"
                zf.extractall(out)
            self.assertEqual([p.name for p in out.iterdir()], [name])
            self.assertEqual(tree_bytes(out / name), tree_bytes(self.tmp / "skills" / name), name)

    def test_the_archive_is_named_after_the_distribution_repository(self) -> None:
        self.assertEqual(bs.ARCHIVE_STEM, bs.DISTRIBUTION["repository"].split("/")[1])

    def test_a_second_build_gives_the_same_bytes(self) -> None:
        argv = ["--out-dir", str(self.tmp / "skills2"), "--archive", str(self.tmp / "second"), "--tag", self.TAG]
        code, _, err = call(argv)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.zip_bytes, (self.tmp / "second" / bs.archive_name(self.TAG)).read_bytes())

    def test_touching_every_mtime_and_mode_in_a_bundle_changes_no_byte(self) -> None:
        # A copy of each bundle with every mtime moved and every file's mode narrowed, as another host or umask would
        # leave it: the zip of the copies is still the first build's, byte for byte.
        later = 2_000_000_000
        copies = []
        for name in reversed(self.NAMES):  # another order of the arguments too
            bundle = self.tmp / "touched" / name
            shutil.copytree(self.tmp / "skills" / name, bundle)
            for path in [*bundle.rglob("*"), bundle]:
                if path.is_file():
                    path.chmod(0o600)
                os.utime(path, (later, later))
            copies.append(bundle)
        again = bs.write_archive(copies, self.tmp / "touched" / bs.archive_name(self.TAG)).read_bytes()
        self.assertEqual(self.zip_bytes, again)

    def test_entries_are_sorted_with_fixed_timestamp_and_permissions(self) -> None:
        with zipfile.ZipFile(io.BytesIO(self.zip_bytes)) as zf:
            infos = zf.infolist()
        names = [i.filename for i in infos]
        self.assertEqual({n.split("/")[0] for n in names}, set(self.NAMES))
        self.assertEqual(names[0], f"{self.NAMES[0]}/")
        self.assertEqual(names, sorted(names, key=lambda n: n.rstrip("/").split("/")))
        for info in infos:
            self.assertEqual(info.date_time, bs.ARCHIVE_DATE_TIME, info.filename)
            self.assertEqual(info.create_system, 3, info.filename)
            self.assertEqual(info.extra, b"", info.filename)
            mode = info.external_attr >> 16
            if info.is_dir():
                self.assertEqual(mode, stat.S_IFDIR | 0o755, info.filename)
                self.assertEqual(info.compress_type, zipfile.ZIP_STORED, info.filename)
            else:
                self.assertEqual(mode, stat.S_IFREG | 0o644, info.filename)
                self.assertEqual(info.compress_type, zipfile.ZIP_DEFLATED, info.filename)

    def test_the_zip_unpacks_to_both_bundle_folders(self) -> None:
        out = self.tmp / "unpacked"
        with zipfile.ZipFile(io.BytesIO(self.zip_bytes)) as zf:
            zf.extractall(out)
        self.assertEqual(sorted(p.name for p in out.iterdir()), sorted(self.NAMES))
        for name in self.NAMES:
            self.assertEqual(tree_bytes(out / name), tree_bytes(self.tmp / "skills" / name), name)

    def test_two_bundles_with_one_folder_name_are_refused(self) -> None:
        with self.assertRaises(_common.ToolError):
            bs.write_archive([self.tmp / "a" / "same", self.tmp / "b" / "same"], self.tmp / "dup.zip")

    def test_archive_ignores_creation_order_mtimes_and_permissions_but_keeps_the_exec_bit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            built = []
            variants = (
                ("a", ("b.txt", "a.txt"), 1_000_000_000, 0o600),
                ("b", ("a.txt", "b.txt"), 1_700_000_000, 0o664),
            )
            for label, order, when, file_mode in variants:
                bundle = Path(tmp) / label / "bundle"
                (bundle / "sub").mkdir(parents=True)
                for file in order:
                    (bundle / file).write_text(file, encoding="utf-8")
                    (bundle / file).chmod(file_mode)
                tool = bundle / "sub" / "run.sh"
                tool.write_text("#!/bin/sh\n", encoding="utf-8")
                tool.chmod(0o700)
                for path in [*bundle.rglob("*"), bundle]:
                    os.utime(path, (when, when))
                built.append(bs.write_archive([bundle], Path(tmp) / label / "bundle.zip").read_bytes())
            self.assertEqual(built[0], built[1])
            with zipfile.ZipFile(io.BytesIO(built[0])) as zf:
                self.assertEqual(
                    [i.filename for i in zf.infolist()],
                    ["bundle/", "bundle/a.txt", "bundle/b.txt", "bundle/sub/", "bundle/sub/run.sh"],
                )
                self.assertEqual(zf.getinfo("bundle/sub/run.sh").external_attr >> 16, stat.S_IFREG | 0o755)
                self.assertEqual(zf.getinfo("bundle/a.txt").external_attr >> 16, stat.S_IFREG | 0o644)

    def test_archive_and_tag_go_together(self) -> None:
        for argv in (["--archive", str(self.tmp / "x")], ["--tag", self.TAG]):
            code, envelope, _ = call(argv)
            self.assertEqual(code, 1, argv)
            self.assertFalse(envelope["ok"])

    def test_a_tag_that_is_not_one_file_name_part_is_refused(self) -> None:
        for tag in ("../v1", "v1/x", ".hidden", ""):
            code, _, _ = call(["--archive", str(self.tmp / "x"), "--tag", tag])
            self.assertEqual(code, 1, tag)
        self.assertFalse((self.tmp / "x").exists())


class ManifestTests(unittest.TestCase):
    """`dev/skill-bundles.json` is the one list of shipped files; the loader refuses a malformed one."""

    def _load(self, data: str) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "skill-bundles.json"
            path.write_text(data, encoding="utf-8")
            return bs.load_manifest(path)

    def test_the_manifest_is_stable_sorted_json(self) -> None:
        text = bs.BUNDLES_FILE.read_text(encoding="utf-8")
        self.assertEqual(text, json.dumps(json.loads(text), indent=2, sort_keys=True, ensure_ascii=False) + "\n")

    def test_the_constants_come_from_the_manifest(self) -> None:
        manifest = bs.load_manifest()
        self.assertEqual(bs.BUNDLE_NAME, manifest["audit"]["name"])
        self.assertEqual(list(bs.TOOL_FILES), manifest["audit"]["tool_files"])
        self.assertEqual(
            list(bs.IMPLEMENT_REFERENCES),
            [(e["source"], e["place"]) for e in manifest["implement"]["references"]],
        )

    def _shipped_sources(self) -> set[str]:
        """Every repository-relative source the manifest names, apart from whole-folder references."""
        manifest = bs.load_manifest()
        audit, implement = manifest["audit"], manifest["implement"]
        shipped = {f"audit/tools/{n}" for n in audit["tool_files"] + implement["shared_tool_files"]}
        shipped |= {f"implement/tools/{n}" for n in implement["own_tool_files"]}
        shipped |= {f"audit/schema/{n}" for n in audit["schema_files"] + implement["schema_files"]}
        shipped |= {f"implement/playbooks/templates/{n}" for n in implement["template_files"]}
        shipped |= {f"greenfield/templates/{n}" for n in implement["greenfield_template_files"]}
        shipped |= {f"implement/{n}" for n in implement["data_files"]}
        for bundle in (audit, implement):
            shipped |= {e["source"] for e in bundle["references"]}
        return shipped

    def test_every_path_the_manifest_names_exists(self) -> None:
        manifest = bs.load_manifest()
        paths = self._shipped_sources() | set(manifest["excluded"]) | set(manifest["checked_folders"])
        paths |= {"audit/catalogue.json", "audit/engine/audit"}
        missing = sorted(p for p in paths if not (bs.REPO / p).exists())
        self.assertEqual(missing, [])

    def test_no_checked_folder_holds_a_file_the_manifest_leaves_out(self) -> None:
        manifest = bs.load_manifest()
        known = self._shipped_sources() | set(manifest["excluded"])
        unlisted = []
        for folder in manifest["checked_folders"]:
            for file in sorted((bs.REPO / folder).iterdir()):
                relative = file.relative_to(bs.REPO).as_posix()
                if file.is_file() and relative not in known:
                    unlisted.append(relative)
        self.assertEqual(unlisted, [], "name each file in skill-bundles.json: ship it, or list it under excluded")

    def test_an_excluded_file_is_not_also_shipped(self) -> None:
        manifest = bs.load_manifest()
        self.assertEqual(sorted(set(manifest["excluded"]) & self._shipped_sources()), [])

    def test_unreadable_json_is_a_tool_error(self) -> None:
        with self.assertRaises(_common.ToolError):
            self._load("{not json")

    def test_a_bundle_without_a_name_is_refused(self) -> None:
        with self.assertRaises(_common.ToolError):
            self._load('{"audit": {}, "implement": {"name": "x"}}')

    def test_a_reference_with_an_unknown_kind_is_refused(self) -> None:
        bundle = {"name": "x", "references": [{"source": "a.md", "place": "a.md", "kind": "zip"}]}
        with self.assertRaises(_common.ToolError):
            bs._reference_entries(bundle, "audit")

    def test_nothing_in_the_implement_bundle_points_at_the_audit_bundle(self) -> None:
        sibling = f"../{bs.BUNDLE_NAME}"
        for old, new in bs.COMMAND_REWRITES:
            self.assertNotIn(sibling, new, old)
        self.assertEqual(bs.AUDIT_COMMAND_REWRITES, (("python3 audit/tools/", "python3 scripts/tools/"),))
        with tempfile.TemporaryDirectory() as tmp:
            bundle = bs.build_implement_bundle(Path(tmp))
            for file in sorted(bundle.rglob("*.md")):
                self.assertNotIn(sibling, file.read_text(encoding="utf-8"), file.relative_to(bundle))

    def test_command_rewrites_must_be_from_to_pairs(self) -> None:
        with self.assertRaises(_common.ToolError):
            bs._rewrites({"command_rewrites": [{"from": "a"}]}, "audit")

    def test_a_list_of_names_must_hold_strings(self) -> None:
        with self.assertRaises(_common.ToolError):
            bs._string_list(["a", 1], "audit.tool_files")

    def _with_distribution(self, change: dict[str, Any] | None = None, drop: str | None = None) -> str:
        """The real manifest as text, its `distribution` key changed by `change` and without the key `drop`."""
        data = json.loads(bs.BUNDLES_FILE.read_text(encoding="utf-8"))
        data["distribution"].update(change or {})
        if drop is not None:
            data["distribution"].pop(drop)
        return json.dumps(data)

    def test_the_manifest_holds_the_plugin_metadata_once(self) -> None:
        distribution = bs.load_manifest()["distribution"]
        self.assertEqual(sorted(distribution), sorted((*bs.DISTRIBUTION_TEXT_KEYS, "keywords")))
        self.assertEqual(distribution["plugin_name"], "agentic-readiness")
        self.assertEqual(distribution["marketplace_name"], "nistapp")
        self.assertEqual(distribution["repository"], "Nistapp/agentic-readiness-skills")
        self.assertEqual(distribution["license"], "AGPL-3.0-or-later")
        self.assertEqual(distribution["homepage"], f"https://github.com/{distribution['source_repository']}")
        self.assertLessEqual(len(distribution["description"]), bs.DESCRIPTION_MAX)

    def test_the_source_repository_is_the_one_the_install_page_names(self) -> None:
        page = (bs.REPO / "docs" / "how-to" / "install-the-skills.md").read_text(encoding="utf-8")
        source = bs.load_manifest()["distribution"]["source_repository"]
        self.assertIn(f"--repo {source}", page)

    def test_the_real_metadata_loads(self) -> None:
        self.assertIn("distribution", self._load(self._with_distribution()))

    def test_a_manifest_without_distribution_is_refused(self) -> None:
        data = json.loads(bs.BUNDLES_FILE.read_text(encoding="utf-8"))
        data.pop("distribution")
        with self.assertRaises(_common.ToolError):
            self._load(json.dumps(data))

    def test_a_missing_distribution_value_is_refused(self) -> None:
        for key in (*bs.DISTRIBUTION_TEXT_KEYS, "keywords"):
            with self.subTest(key=key), self.assertRaises(_common.ToolError):
                self._load(self._with_distribution(drop=key))

    def test_a_wrongly_typed_distribution_value_is_refused(self) -> None:
        bad: list[dict[str, Any]] = [{key: 1} for key in bs.DISTRIBUTION_TEXT_KEYS]
        bad += [{key: ""} for key in bs.DISTRIBUTION_TEXT_KEYS]
        bad += [{"keywords": "audit"}, {"keywords": []}, {"keywords": ["audit", 2]}, {"keywords": [""]}]
        bad += [{"description": "x" * (bs.DESCRIPTION_MAX + 1)}]
        bad += [{"repository": "agentic-readiness"}, {"source_repository": "a/b/c"}, {"homepage": "github.com/x"}]
        for change in bad:
            with self.subTest(change=change), self.assertRaises(_common.ToolError):
                self._load(self._with_distribution(change))

    def test_an_icon_path_outside_the_repository_or_not_a_png_is_refused(self) -> None:
        for icon in ("/abs/icon.png", "../icon.png", "dev/../../icon.png", "dev/distribution/icon.svg"):
            with self.subTest(icon=icon), self.assertRaisesRegex(_common.ToolError, "distribution.icon"):
                self._load(self._with_distribution({"icon": icon}))

    def test_the_icon_names_a_file_of_this_repository(self) -> None:
        self.assertTrue((bs.REPO / bs.DISTRIBUTION["icon"]).is_file())

    def test_a_distribution_that_is_not_an_object_is_refused(self) -> None:
        data = json.loads(bs.BUNDLES_FILE.read_text(encoding="utf-8"))
        data["distribution"] = ["agentic-readiness"]
        with self.assertRaises(_common.ToolError):
            self._load(json.dumps(data))


if __name__ == "__main__":
    unittest.main()
