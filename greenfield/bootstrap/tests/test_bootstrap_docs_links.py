# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project checks its relative Markdown links in CI, and that check blocks.

The implement recipe's `establish-docs-contract` playbook makes a blocking check of relative links the default
(`docs.link_check=relative`): offline, relative links and anchors only, external links left out. The scaffold carries
the same check as `scripts/docs-links.mjs`, a Node script with no dependency, run by the `docs:links` npm script and
by the `docs` job of the CI workflow, which the merge gate needs.

These tests render the templates in-process and read the output as text. Node is not run here, so the rules of the
script are ported to Python below (`broken_links`), and the scaffold's own Markdown must pass them. The port reads
links and anchors as the script does: inline links and reference definitions (not footnotes) outside fenced code,
code spans and HTML comments; GitHub's anchors of ATX and setext headings, with a `-1` suffix for a repeated heading.
A test reads each regex constant out of the script and compares it with the port's copy, so the two cannot drift.
"""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from _bootstrap_support import IDENTITY, TEMPLATES, bootstrap, run_main
from test_bootstrap_ci_gate import GATE, jobs, needs
from test_bootstrap_workflow_lint import step_value, steps

SCRIPT = "scripts/docs-links.mjs"
NPM_SCRIPT = "docs:links"
JOB = "docs"

#: The folders the script does not walk; `SKIPPED_DIRS` in the script holds the same names.
SKIPPED_DIRS = ("node_modules", "dist", "coverage", ".git", "artefacts")

_FENCE = re.compile(r"^\s*(```|~~~)")
_CODE_SPAN = re.compile(r"(`+)[\s\S]*?\1")
_COMMENT = re.compile(r"<!--[\s\S]*?-->")
_INLINE_LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^\s)>]*)>?[^)]*\)")
_REFERENCE = re.compile(r"^\s{0,3}\[(?!\^)[^\]]+\]:\s*<?([^\s>]+)>?")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
_SETEXT = re.compile(r"^\s{0,3}(?:=+|-+)\s*$")
_HTML_ANCHOR = re.compile(r"""<[a-zA-Z][^>]*\s(?:id|name)\s*=\s*["']([^"']+)["']""")

#: Each regex constant of the script, by its name there, and the port's copy of it.
PORTED_PATTERNS = {
    "FENCE": _FENCE,
    "CODE_SPAN": _CODE_SPAN,
    "COMMENT": _COMMENT,
    "INLINE_LINK": _INLINE_LINK,
    "REFERENCE": _REFERENCE,
    "SCHEME": _SCHEME,
    "HEADING": _HEADING,
    "SETEXT": _SETEXT,
    "HTML_ANCHOR": _HTML_ANCHOR,
}


def slug(text: str) -> str:
    """GitHub's anchor for a heading text: lower case, markup and punctuation removed, each space a hyphen."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text).replace("`", "").lower()
    kept = "".join(char for char in text if char.isalnum() or char in "_ -")
    return kept.replace(" ", "-")


def prose_lines(content: str) -> list[str]:
    """The lines of a Markdown text, with fenced code and HTML comments blanked, so line numbers stay."""
    content = _COMMENT.sub(lambda match: re.sub(r"[^\n]", " ", match.group(0)), content)
    lines: list[str] = []
    in_fence = False
    for line in content.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
            lines.append("")
        else:
            lines.append("" if in_fence else line)
    return lines


def anchors(content: str) -> set[str]:
    """Every anchor a Markdown page offers: heading anchors, `-1` for a repeated heading, `id` and `name`.

    A heading is an ATX line (`# Title`) or a setext one: a paragraph underlined with only `=` or only `-`.
    """
    found: set[str] = set()
    seen: dict[str, int] = {}

    def add(text: str) -> None:
        base = slug(text)
        count = seen.get(base, 0)
        seen[base] = count + 1
        found.add(base if count == 0 else f"{base}-{count}")

    paragraph: list[str] = []
    for line in prose_lines(content):
        heading = _HEADING.match(line)
        if heading:
            add(heading.group(1))
            paragraph = []
        elif _SETEXT.match(line):
            if paragraph:
                add(" ".join(paragraph))
            paragraph = []
        elif not line.strip():
            paragraph = []
        else:
            paragraph.append(line.strip())
        found.update(_HTML_ANCHOR.findall(line))
    return found


def links(content: str) -> list[tuple[int, str]]:
    """Each link target with its line, outside fenced code, code spans and comments."""
    found: list[tuple[int, str]] = []
    for number, raw in enumerate(prose_lines(content), start=1):
        line = _CODE_SPAN.sub(lambda match: " " * len(match.group(0)), raw)
        reference = _REFERENCE.match(line)
        if reference:
            found.append((number, reference.group(1)))
        found.extend((number, match.group(1)) for match in _INLINE_LINK.finditer(line))
    return found


def broken_links(root: Path) -> list[str]:
    """`path:line: target` for each broken relative link in the Markdown under `root`."""
    broken: list[str] = []
    files = sorted(
        path
        for path in root.rglob("*.md")
        if path.is_file() and not set(path.relative_to(root).parts[:-1]) & set(SKIPPED_DIRS)
    )
    for page in files:
        content = page.read_text(encoding="utf-8")
        for number, target in links(content):
            if not target or _SCHEME.match(target) or target.startswith("//"):
                continue
            path_part, _, anchor = target.partition("#")
            path_part = unquote(path_part.split("?")[0])
            resolved = page
            if path_part:
                resolved = root / path_part.lstrip("/") if path_part.startswith("/") else page.parent / path_part
                if not resolved.exists():
                    broken.append(f"{page.relative_to(root)}:{number}: {target}")
                    continue
            if not anchor or resolved.is_dir() or resolved.suffix.lower() != ".md":
                continue
            offered = anchors(resolved.read_text(encoding="utf-8"))
            anchor = unquote(anchor)
            if anchor not in offered and anchor.lower() not in offered:
                broken.append(f"{page.relative_to(root)}:{number}: {target}")
    return broken


class ScaffoldDocsLinksTests(unittest.TestCase):
    """One render with default flags; the tests read its Markdown, `package.json` and CI workflow."""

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

    def ci_jobs(self) -> dict[str, list[str]]:
        return jobs((self.target / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))

    def test_the_script_is_a_mandatory_file(self) -> None:
        self.assertIn(SCRIPT, bootstrap.MANDATORY_FILES)
        self.assertTrue((self.target / SCRIPT).is_file())

    def test_the_npm_script_runs_the_check(self) -> None:
        self.assertEqual(self.package()["scripts"].get(NPM_SCRIPT), f"node {SCRIPT}")

    def test_the_check_needs_no_dependency(self) -> None:
        text = (self.target / SCRIPT).read_text(encoding="utf-8")
        imports = re.findall(r"^import .* from '([^']+)';$", text, re.M)
        self.assertTrue(imports)
        self.assertTrue(all(name.startswith("node:") for name in imports), imports)

    def test_ci_runs_the_check_and_blocks(self) -> None:
        block = self.ci_jobs()[JOB]
        checks = [step for step in steps(block) if step_value(step, "run") == f"npm run {NPM_SCRIPT}"]
        self.assertEqual(len(checks), 1, steps(block))
        self.assertIsNone(step_value(checks[0], "continue-on-error"))
        self.assertFalse(any(line.startswith("    continue-on-error:") for line in block))

    def test_the_merge_gate_needs_the_docs_job(self) -> None:
        gate = self.ci_jobs()[GATE]
        self.assertIn(JOB, needs(gate))
        self.assertTrue(any(line.strip() == f"{JOB}: ${{{{ needs.{JOB}.result }}}}" for line in gate), gate)

    def test_the_scaffold_markdown_has_no_broken_relative_link(self) -> None:
        self.assertGreater(len(links((self.target / "CONTRIBUTING.md").read_text(encoding="utf-8"))), 0)
        self.assertEqual(broken_links(self.target), [])

    def test_the_port_skips_the_folders_the_script_skips(self) -> None:
        text = (TEMPLATES / "scripts" / "docs-links.mjs").read_text(encoding="utf-8")
        found = re.search(r"^export const SKIPPED_DIRS = \[(.*)\];$", text, re.M)
        assert found is not None
        self.assertEqual(tuple(re.findall(r"'([^']+)'", found.group(1))), SKIPPED_DIRS)

    def test_the_port_uses_the_regexes_of_the_script(self) -> None:
        text = (TEMPLATES / "scripts" / "docs-links.mjs").read_text(encoding="utf-8")
        script = dict(re.findall(r"^const ([A-Z_]+) = /(.*)/[a-z]*;$", text, re.M))
        self.assertEqual(script, {name: pattern.pattern for name, pattern in PORTED_PATTERNS.items()})


class PortTests(unittest.TestCase):
    """The port finds what the script finds, so a pass of the scaffold test means something."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "docs").mkdir()
        (self.root / "docs" / "guide.md").write_text(
            "# Guide\n\n## Branch Hygiene & Automated Cleanup\n\n## `npm run check`\n\n## Notes\n\n## Notes\n",
            encoding="utf-8",
        )

    def write(self, text: str) -> list[str]:
        (self.root / "README.md").write_text(text, encoding="utf-8")
        return broken_links(self.root)

    def test_github_anchors(self) -> None:
        offered = anchors((self.root / "docs" / "guide.md").read_text(encoding="utf-8"))
        self.assertEqual(offered, {"guide", "branch-hygiene--automated-cleanup", "npm-run-check", "notes", "notes-1"})
        self.assertIn("top", anchors('<a id="top"></a>\n'))

    def test_setext_headings_offer_anchors(self) -> None:
        offered = anchors("Main Title\n==========\n\nSub part\n---\n\n---\n\ntext\n")
        self.assertEqual(offered, {"main-title", "sub-part"})
        (self.root / "docs" / "setext.md").write_text("Part One\n--------\n", encoding="utf-8")
        self.assertEqual(self.write("[a](docs/setext.md#part-one)\n"), [])

    def test_a_footnote_definition_is_not_a_link(self) -> None:
        self.assertEqual(links("A note.[^1]\n\n[^1]: See the note.\n"), [])
        self.assertEqual(self.write("A note.[^1]\n\n[^1]: See the note.\n"), [])

    def test_a_good_link_and_anchor_pass(self) -> None:
        text = "[a](docs/guide.md#branch-hygiene--automated-cleanup) [b](docs/) [c](#readme)\n\n# Readme\n"
        self.assertEqual(self.write(text), [])

    def test_a_missing_file_fails(self) -> None:
        self.assertEqual(self.write("x\n[a](docs/missing.md)\n"), ["README.md:2: docs/missing.md"])

    def test_a_missing_anchor_fails(self) -> None:
        self.assertEqual(self.write("[a](docs/guide.md#nope)\n"), ["README.md:1: docs/guide.md#nope"])
        self.assertEqual(self.write("[a](#nope)\n"), ["README.md:1: #nope"])

    def test_a_reference_definition_is_read(self) -> None:
        self.assertEqual(self.write("[a][g]\n\n[g]: docs/gone.md\n"), ["README.md:3: docs/gone.md"])

    def test_external_links_code_and_comments_are_skipped(self) -> None:
        text = (
            "[a](https://example.com/gone) [m](mailto:a@example.com) `[c](gone.md)`\n"
            "<!-- [d](gone.md) -->\n```md\n[e](gone.md)\n```\n"
        )
        self.assertEqual(self.write(text), [])

    def test_skipped_folders_are_not_read(self) -> None:
        for folder in SKIPPED_DIRS:
            (self.root / folder).mkdir(exist_ok=True)
            (self.root / folder / "a.md").write_text("[a](gone.md)\n", encoding="utf-8")
        self.assertEqual(broken_links(self.root), [])


if __name__ == "__main__":
    unittest.main()
