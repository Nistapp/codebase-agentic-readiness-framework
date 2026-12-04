# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project lints its Markdown and renders its Mermaid diagrams, in `npm run check` and in CI.

The implement recipe's `establish-docs-contract` playbook installs both tools (`docs.lint_tools`): markdownlint-cli2
with a config tuned to how the repository is written, and the Mermaid CLI (`mmdc`). Each is pinned to an exact version
in a manifest and run by name, in a CI job that the merge gate needs. The scaffold carries the same:
`.markdownlint-cli2.yaml`, `scripts/docs-mermaid.mjs`, the `docs:lint` and `docs:mermaid` npm scripts that
`npm run check` runs, and the `markdown` job of the CI workflow.

These tests render the templates in-process and read the output as text. Node is not run here, so a subset of the
markdownlint rules is ported to Python below (`lint`). The config ignores only `CHANGELOG.md`, and every other Markdown
page of the scaffold must pass the port. The render script's fence regex is compared with the port's copy.
"""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import Any

from _bootstrap_support import IDENTITY, TEMPLATES, bootstrap, run_main
from test_bootstrap_ci_gate import GATE, jobs, needs
from test_bootstrap_workflow_lint import commands, step_value, steps

CONFIG = ".markdownlint-cli2.yaml"
SCRIPT = "scripts/docs-mermaid.mjs"
LINT = "docs:lint"
MERMAID = "docs:mermaid"
JOB = "markdown"
#: The environment variable the render script reads to start the browser without its sandbox.
NO_SANDBOX_ENV = "DOCS_MERMAID_NO_SANDBOX"
#: The ignored file that is not debt: release-please writes it from the commit subjects.
CHANGELOG = "CHANGELOG.md"
#: The tools, each pinned to an exact version in `devDependencies`.
TOOLS = ("markdownlint-cli2", "@mermaid-js/mermaid-cli")
#: The first word of each Mermaid diagram type the scaffold may use.
DIAGRAM_TYPES = (
    "flowchart",
    "graph",
    "sequenceDiagram",
    "stateDiagram",
    "stateDiagram-v2",
    "classDiagram",
    "erDiagram",
    "gitGraph",
    "gantt",
    "pie",
    "journey",
    "mindmap",
    "timeline",
)

_OPEN_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})\s*mermaid\s*$")
_FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})\s*([^`\s]*)")
_ATX = re.compile(r"^\s{0,3}(#{1,6})(\s+|$)(.*)$")
_NO_SPACE_ATX = re.compile(r"^\s{0,3}#{1,6}[^#\s]")
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")
_TOP_LIST_ITEM = re.compile(r"^(?:[-*+]|\d+[.)])\s")
_COMMENT = re.compile(r"<!--[\s\S]*?-->")
_CODE_SPAN = re.compile(r"(`+)[\s\S]*?\1")
_HTML_TAG = re.compile(r"</?([A-Za-z][A-Za-z0-9-]*)(?:\s[^<>]*)?/?>")
_AUTOLINK = re.compile(r"<[^<>\s]+(?::|@)[^<>\s]*>")
_LINK_DESTINATION = re.compile(r"\]\([^)]*\)")
_REFERENCE_DEFINITION = re.compile(r"^\s{0,3}\[[^\]]+\]:\s")
_BARE_URL = re.compile(r"https?://[^\s)>\]]+")
_BARE_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
#: The inline HTML elements the config allows (MD033 `allowed_elements`).
ALLOWED_ELEMENTS = ("br",)


#: The character that stands in for each character of an HTML comment: not blank, as the comment is not.
_HIDDEN = "\x01"


def _blank_comments(text: str) -> str:
    """The text with each character of each HTML comment hidden, so line numbers stay and no rule reads inside it."""
    return _COMMENT.sub(lambda match: re.sub(r"[^\n]", _HIDDEN, match.group(0)), text)


def _front_matter_end(lines: list[str]) -> int:
    """The index of the first line after a YAML front matter block, or 0 when there is none."""
    if not lines or lines[0].strip() != "---":
        return 0
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return index + 1
    return 0


def _inline(line: str) -> str:
    """A prose line without its code spans, autolinks and link destinations."""
    line = _CODE_SPAN.sub(" ", line)
    line = _AUTOLINK.sub(" ", line)
    return _LINK_DESTINATION.sub("] ", line)


def lint(text: str) -> list[str]:
    """`line: CODE` for each break of the ported markdownlint rules, with the scaffold's config.

    Ported: MD001 heading increment, MD010 hard tab, MD012 two blank lines, MD018 no space after `#`, MD022 blank
    lines around a heading, MD025 one top-level heading, MD031 blank lines around a fence, MD032 blank line before a
    list, MD033 inline HTML (except `br`), MD034 bare URL or email, MD040 fence language, MD041 first line a top-level
    heading, MD047 final newline. Fenced code is skipped, except for MD010.
    """
    found: list[str] = []
    lines = _blank_comments(text).split("\n")
    start = _front_matter_end(lines)
    titled = any(line.startswith("title:") for line in lines[:start])
    fence: str | None = None
    previous = ""
    blank_run = 0
    last_level = 0
    seen_content = titled
    top_level = 1 if titled else 0
    for index in range(start, len(lines)):
        number = index + 1
        line = lines[index]
        following = lines[index + 1] if index + 1 < len(lines) else ""
        if "\t" in line:
            found.append(f"{number}: MD010")
        opened = _FENCE.match(line)
        if fence is not None:
            if opened and opened.group(1)[0] == fence[0] and len(opened.group(1)) >= len(fence):
                if line.strip() == opened.group(1):
                    fence = None
                    if following.strip():
                        found.append(f"{number}: MD031")
            previous = line
            continue
        if not line.strip():
            blank_run += 1
            if blank_run == 2:
                found.append(f"{number}: MD012")
            previous = line
            continue
        blank_run = 0
        if not seen_content:
            seen_content = True
            heading = _ATX.match(line)
            if heading is None or len(heading.group(1)) != 1:
                found.append(f"{number}: MD041")
        if opened:
            fence = opened.group(1)
            if not opened.group(2):
                found.append(f"{number}: MD040")
            if previous.strip():
                found.append(f"{number}: MD031")
            previous = line
            continue
        heading = _ATX.match(line)
        if heading:
            level = len(heading.group(1))
            if last_level and level > last_level + 1:
                found.append(f"{number}: MD001")
            last_level = level
            if level == 1:
                top_level += 1
                if top_level > 1:
                    found.append(f"{number}: MD025")
            if previous.strip() or following.strip():
                found.append(f"{number}: MD022")
        elif _NO_SPACE_ATX.match(line) and not line.lstrip().startswith("#!"):
            found.append(f"{number}: MD018")
        if _TOP_LIST_ITEM.match(line) and previous.strip() and not _LIST_ITEM.match(previous):
            if not previous.startswith((" ", "\t")):
                found.append(f"{number}: MD032")
        prose = _inline(line)
        tags = [name for name in _HTML_TAG.findall(prose) if name.lower() not in ALLOWED_ELEMENTS]
        if tags:
            found.append(f"{number}: MD033")
        if not _REFERENCE_DEFINITION.match(line) and (_BARE_URL.search(prose) or _BARE_EMAIL.search(prose)):
            found.append(f"{number}: MD034")
        previous = line
    if not text.endswith("\n"):
        found.append(f"{len(lines)}: MD047")
    return found


def yaml_list(text: str, key: str) -> list[str]:
    """The quoted items of a top-level YAML block list, such as `ignores`."""
    items: list[str] = []
    inside = False
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            inside = line.rstrip() == f"{key}:"
            continue
        item = re.match(r'^  - "([^"]+)"\s*$', line)
        if inside and item:
            items.append(item.group(1))
    return items


def mermaid_blocks(text: str) -> list[tuple[int, list[str]]]:
    """Each Mermaid block of a Markdown text: the line of its opening fence and its lines, as the script reads them."""
    blocks: list[tuple[int, list[str]]] = []
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        opened = _OPEN_FENCE.match(lines[index])
        index += 1
        if not opened:
            continue
        start = index
        body: list[str] = []
        fence = opened.group(1)
        while index < len(lines):
            stripped = lines[index].strip()
            if len(stripped) >= len(fence) and set(stripped) == {fence[0]}:
                break
            body.append(lines[index])
            index += 1
        blocks.append((start, body))
        index += 1
    return blocks


class ScaffoldDocsLintTests(unittest.TestCase):
    """One render with default flags; the tests read its Markdown, config, `package.json` and CI workflow."""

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

    def package(self) -> dict[str, Any]:
        data: dict[str, Any] = json.loads((self.target / "package.json").read_text(encoding="utf-8"))
        return data

    def config(self) -> str:
        return (self.target / CONFIG).read_text(encoding="utf-8")

    def ignored(self) -> list[str]:
        return yaml_list(self.config(), "ignores")

    def markdown(self) -> list[str]:
        """Every Markdown file of the scaffold, as POSIX paths relative to it."""
        return sorted(path.relative_to(self.target).as_posix() for path in self.target.rglob("*.md"))

    def ci_jobs(self) -> dict[str, list[str]]:
        return jobs((self.target / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))

    def test_the_config_and_the_script_are_mandatory_files(self) -> None:
        for rel in (CONFIG, SCRIPT):
            with self.subTest(file=rel):
                self.assertIn(rel, bootstrap.MANDATORY_FILES)
                self.assertTrue((self.target / rel).is_file())

    def test_the_config_keeps_the_default_rules_and_skips_what_git_ignores(self) -> None:
        lines = self.config().splitlines()
        self.assertIn("  default: true", lines)
        self.assertIn("gitignore: true", lines)

    def test_the_line_length_rule_follows_the_editorconfig(self) -> None:
        # .editorconfig sets no line length for Markdown, so MD013 is off; the two files must agree.
        editorconfig = (self.target / ".editorconfig").read_text(encoding="utf-8")
        markdown_section = editorconfig.split("[*.md]", 1)[1].split("\n[", 1)[0]
        self.assertIn("max_line_length = off", markdown_section)
        self.assertIn("  MD013: false", self.config().splitlines())

    def test_every_ignored_file_exists(self) -> None:
        # A stale entry would hide a future page of that name from the lint.
        ignored = self.ignored()
        self.assertIn(CHANGELOG, ignored)
        for rel in ignored:
            with self.subTest(file=rel):
                self.assertTrue((self.target / rel).is_file())

    def test_the_markdown_outside_the_ignores_passes_the_ported_rules(self) -> None:
        linted = [rel for rel in self.markdown() if rel not in self.ignored()]
        self.assertIn("AGENTS.md", linted)
        self.assertIn("README.md", linted)
        for rel in linted:
            with self.subTest(file=rel):
                self.assertEqual(lint((self.target / rel).read_text(encoding="utf-8")), [])

    def test_the_ignores_hold_only_the_changelog(self) -> None:
        # Every page the scaffold writes is linted: no lint debt is carried into a new project.
        self.assertEqual(self.ignored(), [CHANGELOG])

    def test_the_tools_are_pinned_exactly(self) -> None:
        dev = self.package()["devDependencies"]
        for tool in TOOLS:
            with self.subTest(tool=tool):
                self.assertRegex(dev.get(tool, ""), r"^\d+\.\d+\.\d+$")

    def test_the_scripts_run_each_tool_by_name(self) -> None:
        scripts = self.package()["scripts"]
        self.assertEqual(scripts.get(LINT), 'markdownlint-cli2 "**/*.md"')
        self.assertEqual(scripts.get(MERMAID), f"node {SCRIPT}")
        for name, script in scripts.items():
            with self.subTest(script=name):
                self.assertNotRegex(script, r"(?:markdownlint-cli2|mermaid-cli)@")
        self.assertNotIn("--fix", scripts[LINT])

    def test_check_runs_the_lint_and_the_render_check(self) -> None:
        gate = commands(self.package()["scripts"]["check"])
        self.assertIn(f"npm run {LINT}", gate)
        self.assertIn(f"npm run {MERMAID}", gate)

    def test_the_verify_job_starts_the_browser_without_its_sandbox(self) -> None:
        check = [step for step in steps(self.ci_jobs()["verify"]) if step_value(step, "run") == "npm run check"]
        self.assertEqual(len(check), 1)
        self.assertIn(f'{NO_SANDBOX_ENV}: "true"', check[0])
        script = (self.target / SCRIPT).read_text(encoding="utf-8")
        self.assertIn(f"export const NO_SANDBOX_ENV = '{NO_SANDBOX_ENV}';", script)

    def test_the_markdown_job_runs_both_checks_and_blocks(self) -> None:
        block = self.ci_jobs()[JOB]
        runs = [step_value(step, "run") for step in steps(block)]
        self.assertIn("npm ci", runs)
        self.assertIn(f"npm run {LINT}", runs)
        self.assertIn(f"npm run {MERMAID} -- --no-sandbox", runs)
        self.assertFalse(any("continue-on-error" in line for line in block), block)

    def test_the_markdown_job_runs_on_a_markdown_change(self) -> None:
        ci = self.ci_jobs()
        self.assertEqual(needs(ci[JOB]), ["changes"])
        self.assertIn(
            "    if: ${{ github.event_name != 'schedule' && needs.changes.outputs.markdown == 'true' }}", ci[JOB]
        )
        changes = ci["changes"]
        self.assertIn("      markdown: ${{ steps.filter.outputs.markdown }}", changes)
        start = changes.index("            markdown:")
        paths = [line.strip() for line in changes[start + 1 :] if line.startswith("              - ")]
        for path in ("- '**/*.md'", f"- '{CONFIG}'", f"- '{SCRIPT}'", "- 'package.json'"):
            self.assertIn(path, paths)

    def test_the_merge_gate_needs_the_markdown_job(self) -> None:
        gate = self.ci_jobs()[GATE]
        self.assertIn(JOB, needs(gate))
        self.assertTrue(any(line.strip() == f"{JOB}: ${{{{ needs.{JOB}.result }}}}" for line in gate), gate)
        self.assertTrue(any(f'"${JOB}" != "success"' in line for line in gate), gate)

    def test_the_render_script_needs_no_other_dependency(self) -> None:
        text = (self.target / SCRIPT).read_text(encoding="utf-8")
        imports = re.findall(r"^import .* from '([^']+)';$", text, re.M)
        self.assertTrue(imports)
        self.assertTrue(all(name.startswith("node:") or name == "./docs-prose.mjs" for name in imports), imports)

    def test_the_port_uses_the_fence_regex_of_the_script(self) -> None:
        text = (TEMPLATES / "scripts" / "docs-mermaid.mjs").read_text(encoding="utf-8")
        found = re.search(r"^const OPEN_FENCE = /(.*)/;$", text, re.M)
        assert found is not None
        self.assertEqual(found.group(1), _OPEN_FENCE.pattern)

    def test_each_mermaid_block_of_the_scaffold_names_a_diagram_type(self) -> None:
        blocks = [
            (rel, line, body)
            for rel in self.markdown()
            for line, body in mermaid_blocks((self.target / rel).read_text(encoding="utf-8"))
        ]
        self.assertGreater(len(blocks), 0)
        for rel, line, body in blocks:
            with self.subTest(block=f"{rel}:{line}"):
                first = next((text.strip() for text in body if text.strip() and not text.startswith("%%")), "")
                self.assertIn(first.split()[0] if first else "", DIAGRAM_TYPES)


class PortTests(unittest.TestCase):
    """The port finds what markdownlint finds for each ported rule, so a pass above means something."""

    def assertFinds(self, text: str, code: str) -> None:
        self.assertIn(code, [finding.split(": ")[1] for finding in lint(text)], text)

    def test_a_clean_page_passes(self) -> None:
        text = (
            "# Title\n\nText with `<code>` and <https://example.com> and [a](https://example.com).\n\n"
            "- one\n- two\n\n```bash\nnpm test\n```\n\n## Part\n\nA line<br/>break.\n"
        )
        self.assertEqual(lint(text), [])

    def test_front_matter_with_a_title_counts_as_the_top_heading(self) -> None:
        self.assertEqual(lint("---\ntitle: Bug\n---\n\n## Steps\n\nText.\n"), [])

    def test_each_rule_is_found(self) -> None:
        cases = {
            "MD001": "# A\n\n### C\n",
            "MD010": "# A\n\nTab\there.\n",
            "MD012": "# A\n\n\nText.\n",
            "MD018": "# A\n\n#B\n",
            "MD022": "# A\nText.\n",
            "MD025": "# A\n\n# B\n",
            "MD031": "# A\n\nText.\n```bash\nx\n```\n",
            "MD032": "# A\n\nRules:\n- one\n",
            "MD033": "# A\n\n| T | <define> |\n",
            "MD034": "# A\n\nMail ada@example.com or see https://example.com today.\n",
            "MD040": "# A\n\n```\nx\n```\n",
            "MD041": "## A\n\nText.\n",
            "MD047": "# A\n\nText.",
        }
        for code, text in cases.items():
            with self.subTest(rule=code):
                self.assertFinds(text, code)

    def test_fenced_code_and_comments_are_skipped(self) -> None:
        text = "# A\n\n<!-- <define> https://x.y -->\n\n```text\n<define>\n\n\n#B\n```\n"
        self.assertEqual(lint(text), [])

    def test_the_ignores_list_is_read(self) -> None:
        text = 'config:\n  default: true\nignores:\n  # why\n  - "CHANGELOG.md"\n  - "a.md"\nother:\n  - "b.md"\n'
        self.assertEqual(yaml_list(text, "ignores"), ["CHANGELOG.md", "a.md"])

    def test_mermaid_blocks_are_read_as_the_script_reads_them(self) -> None:
        text = "# A\n\n```mermaid\nflowchart LR\n  A --> B\n```\n\n~~~~ mermaid\ngitGraph\n~~~~\n```js\nx\n```\n"
        self.assertEqual(mermaid_blocks(text), [(3, ["flowchart LR", "  A --> B"]), (8, ["gitGraph"])])


if __name__ == "__main__":
    unittest.main()
