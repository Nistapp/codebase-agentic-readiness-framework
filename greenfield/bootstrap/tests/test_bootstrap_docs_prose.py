# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project runs its prose check as a ratchet with a limit, in `npm run check` and in CI.

The implement recipe's `establish-docs-contract` playbook wires its prose check as a ratchet: it counts warnings only
(`--min-severity warning`) against a limit that only goes down, and it keeps the number out of the root runner files.
The scaffold does the same with `scripts/docs-prose.mjs`: `--ratchet` counts warnings against `WARNING_LIMIT`, a
constant in the script. The `docs:prose:ratchet` npm script runs it; `check` and the `docs` job of the CI workflow run
that script, and the merge gate needs the `docs` job. `docs:prose` stays advisory, notices included.

These tests render the templates in-process and read the output as text. Node is not run here, so the rules of the
script are ported to Python below (`warnings`). The port reads its limits, word list and folder lists out of the
script, and a test compares each regex constant of the script with the port's copy, so the two cannot drift. The
scaffold's own Markdown must hold exactly `WARNING_LIMIT` warnings: at most, so the ratchet passes on the first
commit; at least, so a fixed warning lowers the limit in the same change.
"""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from _bootstrap_support import IDENTITY, TEMPLATES, bootstrap, run_main
from test_bootstrap_ci_gate import GATE, jobs, needs
from test_bootstrap_workflow_lint import commands, step_value, steps

SCRIPT = "scripts/docs-prose.mjs"
ADVISORY = "docs:prose"
RATCHET = "docs:prose:ratchet"
JOB = "docs"
SCRIPT_TEXT = (TEMPLATES / "scripts" / "docs-prose.mjs").read_text(encoding="utf-8")


def _number(name: str) -> int:
    found = re.search(rf"^export const {name} = (\d+);$", SCRIPT_TEXT, re.M)
    if found is None:
        raise AssertionError(f"{SCRIPT}: no `export const {name} = <number>;` line")
    return int(found.group(1))


def _strings(name: str) -> tuple[str, ...]:
    found = re.search(rf"^export const {name} = \[(.*?)\];$", SCRIPT_TEXT, re.M | re.S)
    if found is None:
        raise AssertionError(f"{SCRIPT}: no `export const {name} = [...];` list")
    return tuple(re.findall(r"'([^']+)'", found.group(1)))


MAX_WORDS = _number("MAX_WORDS")
MAX_WORDS_STEP = _number("MAX_WORDS_STEP")
MAX_WORDS_WARNING = _number("MAX_WORDS_WARNING")
WARNING_LIMIT = _number("WARNING_LIMIT")
VAGUE = _strings("VAGUE")
DIAGRAM_DIRS = _strings("DIAGRAM_DIRS")
SKIPPED_DIRS = _strings("SKIPPED_DIRS")
SKIPPED_FILES = _strings("SKIPPED_FILES")

_FENCE = re.compile(r"^\s*(```|~~~)")
_MERMAID = re.compile(r"^\s*(```|~~~)\s*mermaid\b")
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|(\d+)[.)])\s+")
_CODE_SPAN = re.compile(r"(`+)(.+?)\1")
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_REF_LINK = re.compile(r"\[([^\]]*)\]\[[^\]]*\]")
_URL_RE = re.compile(r"<?https?:\/\/\S+>?")
_HTML_TAG = re.compile(r"<\/?[a-zA-Z][^>]*>")
_ALERT = re.compile(r"^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*")
_SENTENCE_END = re.compile(r"""(?<=[.!?])["')\]]*\s+(?=[A-Z0-9`(["*_])""")
_WORD = re.compile(r"[A-Za-z0-9]")
_RULE_LINE = re.compile(r"^[-*_=\s]{3,}$")
#: The script builds this one from VAGUE with `\p{L}\p{N}`; Python's `\w` is the same set plus `_`, which the script
#: also names.
_VAGUE_RE = re.compile(r"(?<![\w/-])(" + "|".join(re.escape(word) for word in VAGUE) + r")(?![\w/-])", re.I)
_OFF = "<!-- prose-check off -->"
_ON = "<!-- prose-check on -->"

#: Each regex constant of the script, by its name there, and the port's copy of it.
PORTED_PATTERNS = {
    "FENCE": _FENCE,
    "MERMAID": _MERMAID,
    "LIST_ITEM": _LIST_ITEM,
    "CODE_SPAN": _CODE_SPAN,
    "IMAGE": _IMAGE,
    "LINK": _LINK,
    "REF_LINK": _REF_LINK,
    "URL_RE": _URL_RE,
    "HTML_TAG": _HTML_TAG,
    "ALERT": _ALERT,
    "SENTENCE_END": _SENTENCE_END,
    "WORD": _WORD,
    "RULE_LINE": _RULE_LINE,
}

#: An explicit numeric budget, as "`BASE-02` Current violation counts measured" reads it in a runner manifest. The
#: limit stays out of `package.json`, so the audit does not take the docs limit for the code's lint budget.
_BUDGET_RE = re.compile(
    r"--max-warnings(?:=|\s+)\d+|\bmax[-_]?(?:warnings|issues|problems)\b\s*[:=]?\s*\d+"
    r"|\bviolation[-_]?budget\b\s*[:=]?\s*\d+"
)


@dataclass
class _Block:
    line: int
    text: str
    step: bool


def _clean(text: str) -> str:
    """Prose without markup: a code span or a URL counts as one word, a link as its text."""
    text = _CODE_SPAN.sub(" CODE ", text)
    text = _IMAGE.sub(" ", text)
    text = _LINK.sub(r"\1", text)
    text = _REF_LINK.sub(r"\1", text)
    text = _URL_RE.sub(" URL ", text)
    text = _HTML_TAG.sub(" ", text)
    return text.replace("**", "").replace("__", "")


def _blocks(content: str) -> tuple[list[_Block], bool]:
    """Prose blocks (paragraphs, list items, blockquote paragraphs) and whether a Mermaid block exists."""
    blocks: list[_Block] = []
    has_mermaid = in_fence = in_comment = off = False
    current: _Block | None = None

    def close() -> None:
        nonlocal current
        if current is not None and current.text.strip():
            blocks.append(current)
        current = None

    for number, line in enumerate(re.split(r"\r\n|\r|\n", content), start=1):
        stripped = line.strip()
        if _FENCE.match(line):
            has_mermaid = has_mermaid or (not in_fence and _MERMAID.match(line) is not None)
            in_fence = not in_fence
            close()
            continue
        if in_fence:
            continue
        if stripped == _OFF:
            off = True
            close()
            continue
        if stripped == _ON:
            off = False
            continue
        if off:
            continue
        if in_comment:
            in_comment = "-->" not in line
            continue
        if stripped.startswith("<!--"):
            in_comment = "-->" not in stripped
            close()
            continue
        quote = False
        while stripped.startswith(">"):
            quote = True
            stripped = stripped[1:].strip()
        if quote:
            stripped = _ALERT.sub("", stripped, count=1)
        if not stripped or stripped.startswith(("#", "|")) or _RULE_LINE.match(stripped):
            close()
            continue
        item = _LIST_ITEM.match(stripped)
        if item:
            close()
            current = _Block(number, stripped[item.end() :], step=item.group(1) is not None)
            continue
        if current is None:
            current = _Block(number, stripped, step=False)
        else:
            current.text += f" {stripped}"
    close()
    return blocks, has_mermaid


def needs_diagram(path: str) -> bool:
    """True for an explanation page or a tutorial (not an index `README.md`)."""
    posix = path.replace("\\", "/")
    if PurePosixPath(posix).name == "README.md":
        return False
    return any(f"/{directory}" in f"/{posix}" for directory in DIAGRAM_DIRS)


def issues(path: str, content: str) -> list[tuple[int, str, str]]:
    """`(line, code, severity)` of each issue the script reports in one file's text."""
    found: list[tuple[int, str, str]] = []
    blocks, has_mermaid = _blocks(content)
    for block in blocks:
        prose = _clean(block.text)
        limit = MAX_WORDS_STEP if block.step else MAX_WORDS
        for sentence in (part for part in _SENTENCE_END.split(prose) if part.strip()):
            words = sum(1 for token in re.split(r"\s+", sentence) if _WORD.search(token))
            if words > limit:
                severity = "warning" if block.step or words > MAX_WORDS_WARNING else "notice"
                found.append((block.line, "PL001", severity))
        found.extend((block.line, "PL002", "warning") for _ in _VAGUE_RE.finditer(prose))
    if needs_diagram(path) and not has_mermaid:
        found.append((1, "PL003", "warning"))
    return found


def markdown_files(root: Path) -> list[str]:
    """The files the script reads when given none: every `.md` file, without the skipped folders and root files."""
    found: list[str] = []
    for path in root.rglob("*.md"):
        rel = path.relative_to(root)
        if path.is_file() and not set(rel.parts[:-1]) & set(SKIPPED_DIRS) and rel.as_posix() not in SKIPPED_FILES:
            found.append(rel.as_posix())
    return sorted(found)


def warnings(root: Path) -> list[str]:
    """`path:line: CODE` of each warning the ratchet counts in the Markdown under `root`."""
    found: list[str] = []
    for rel in markdown_files(root):
        content = (root / rel).read_text(encoding="utf-8")
        found.extend(f"{rel}:{line}: {code}" for line, code, severity in issues(rel, content) if severity == "warning")
    return found


class ScaffoldDocsProseTests(unittest.TestCase):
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

    def package_text(self) -> str:
        return (self.target / "package.json").read_text(encoding="utf-8")

    def scripts(self) -> dict[str, str]:
        data: dict[str, Any] = json.loads(self.package_text())
        scripts: dict[str, str] = data["scripts"]
        return scripts

    def ci_jobs(self) -> dict[str, list[str]]:
        return jobs((self.target / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))

    def test_the_script_is_a_mandatory_file(self) -> None:
        self.assertIn(SCRIPT, bootstrap.MANDATORY_FILES)
        self.assertTrue((self.target / SCRIPT).is_file())

    def test_the_ratchet_script_runs_the_check_with_its_limit(self) -> None:
        self.assertEqual(self.scripts().get(RATCHET), f"node {SCRIPT} --ratchet")

    def test_the_advisory_script_stays_advisory(self) -> None:
        self.assertEqual(self.scripts().get(ADVISORY), f"node {SCRIPT}")

    def test_check_runs_the_ratchet(self) -> None:
        self.assertIn(f"npm run {RATCHET}", commands(self.scripts()["check"]))

    def test_the_limit_is_in_the_script_not_in_package_json(self) -> None:
        self.assertIn(f"export const WARNING_LIMIT = {WARNING_LIMIT};", SCRIPT_TEXT)
        self.assertIsNone(_BUDGET_RE.search(self.package_text()))

    def test_ci_runs_the_ratchet_and_it_blocks(self) -> None:
        block = self.ci_jobs()[JOB]
        found = [step for step in steps(block) if step_value(step, "run") == f"npm run {RATCHET}"]
        self.assertEqual(len(found), 1, steps(block))
        self.assertIsNone(step_value(found[0], "continue-on-error"))
        self.assertIsNone(step_value(found[0], "if"))
        self.assertFalse(any(line.startswith("    continue-on-error:") for line in block))

    def test_ci_runs_the_ratchet_on_docs_only_changes(self) -> None:
        # The `verify` job skips a docs-only change, so its `npm run check` cannot be the only run.
        self.assertNotIn("changes", needs(self.ci_jobs()[JOB]))

    def test_the_merge_gate_needs_the_docs_job(self) -> None:
        gate = self.ci_jobs()[GATE]
        self.assertIn(JOB, needs(gate))
        self.assertTrue(any(line.strip() == f"{JOB}: ${{{{ needs.{JOB}.result }}}}" for line in gate), gate)

    def test_the_scaffold_markdown_holds_exactly_the_limit(self) -> None:
        found = warnings(self.target)
        self.assertLessEqual(len(found), WARNING_LIMIT, f"the ratchet fails on the scaffold: {found}")
        self.assertEqual(len(found), WARNING_LIMIT, f"lower WARNING_LIMIT in {SCRIPT} to {len(found)}: {found}")

    def test_the_ratchet_reads_the_scaffold_markdown_but_not_the_changelog(self) -> None:
        files = markdown_files(self.target)
        self.assertIn("README.md", files)
        self.assertIn(".github/PULL_REQUEST_TEMPLATE.md", files)
        self.assertNotIn("CHANGELOG.md", files)
        self.assertTrue((self.target / "CHANGELOG.md").is_file())

    def test_the_ratchet_skips_every_folder_that_git_ignores(self) -> None:
        # CI reads a clean checkout, so Markdown in an ignored folder (scratch notes in `artefacts/`, run logs in
        # `.agentic-tdd/`) must not count locally either, or `npm run check` fails where CI passes.
        ignored = [
            match.group(1)
            for line in (self.target / ".gitignore").read_text(encoding="utf-8").splitlines()
            if (match := re.fullmatch(r"([\w.-]+)/\*?", line.strip()))
        ]
        self.assertIn("artefacts", ignored)
        self.assertIn(".agentic-tdd", ignored)
        self.assertEqual([folder for folder in ignored if folder not in SKIPPED_DIRS], [])
        for folder in ignored:
            (self.target / folder).mkdir(exist_ok=True)
            (self.target / folder / "prose-check-probe.md").write_text("Simply scratch.\n", encoding="utf-8")
        try:
            self.assertFalse([rel for rel in markdown_files(self.target) if rel.endswith("prose-check-probe.md")])
        finally:
            for folder in ignored:
                (self.target / folder / "prose-check-probe.md").unlink()


class PortTests(unittest.TestCase):
    """The port finds what the script finds (the cases of `docs-prose.test.mjs`), so a pass above means something."""

    @staticmethod
    def sentence(count: int) -> str:
        return " ".join(f"word{index}" for index in range(count)) + "."

    def codes(self, text: str, path: str = "a.md") -> list[str]:
        return [f"{code}:{severity}" for _line, code, severity in issues(path, text)]

    def test_the_port_uses_the_regexes_of_the_script(self) -> None:
        script = dict(re.findall(r"^const ([A-Z_]+) = /(.*)/[a-z]*;$", SCRIPT_TEXT, re.M))
        self.assertEqual(script, {name: pattern.pattern for name, pattern in PORTED_PATTERNS.items()})
        self.assertIn(f"const OFF = '{_OFF}';", SCRIPT_TEXT)
        self.assertIn(f"const ON = '{_ON}';", SCRIPT_TEXT)

    def test_the_constants_are_read_from_the_script(self) -> None:
        self.assertEqual((MAX_WORDS, MAX_WORDS_STEP, MAX_WORDS_WARNING), (25, 20, 40))
        self.assertIn("in order to", VAGUE)
        self.assertEqual(SKIPPED_FILES, ("CHANGELOG.md",))
        for folder in (".git", "node_modules", "artefacts", ".agentic-tdd"):
            self.assertIn(folder, SKIPPED_DIRS)
        self.assertGreaterEqual(WARNING_LIMIT, 0)

    def test_sentence_length(self) -> None:
        self.assertEqual(self.codes(self.sentence(25)), [])
        self.assertEqual(self.codes(self.sentence(26)), ["PL001:notice"])
        self.assertEqual(self.codes(self.sentence(40)), ["PL001:notice"])
        self.assertEqual(self.codes(self.sentence(41)), ["PL001:warning"])
        self.assertEqual(self.codes(f"1. {self.sentence(21)}\n"), ["PL001:warning"])
        self.assertEqual(self.codes(f"1. {self.sentence(20)}\n"), [])
        self.assertEqual(self.codes(f"- {self.sentence(21)}\n"), [])

    def test_a_code_span_is_one_word_and_a_link_its_text(self) -> None:
        plain = " ".join(f"word{index}" for index in range(23))
        markup = "`a b c d e f g h` [guide](https://example.com/a b c d e)"
        self.assertEqual(self.codes(f"{plain} {markup}."), [])
        self.assertEqual(self.codes(f"{plain} more {markup}."), ["PL001:notice"])

    def test_vague_words(self) -> None:
        self.assertEqual(self.codes("You can simply run the tests.\n"), ["PL002:warning"])
        self.assertEqual(self.codes("Use it in order to build.\n"), ["PL002:warning"])
        self.assertEqual(self.codes("The justice team met.\n"), [])
        self.assertEqual(self.codes("Run `just build` first.\n"), [])

    def test_skipped_content(self) -> None:
        self.assertEqual(self.codes(f"```\n{self.sentence(50)}\nsimply\n```\n"), [])
        table = f"| simply | {self.sentence(30)} |\n|---|---|\n## Simply {self.sentence(30)}\n<!-- simply -->\n"
        self.assertEqual(self.codes(table), [])
        text = f"Obviously bad.\n\n{_OFF}\n\nSimply bad.\n\n{_ON}\n\nBasically bad.\n"
        self.assertEqual([line for line, _code, _severity in issues("a.md", text)], [1, 9])

    def test_diagram(self) -> None:
        page = "docs/explanation/how-it-works.md"
        self.assertEqual(self.codes("It works.\n", page), ["PL003:warning"])
        self.assertEqual(self.codes("It works.\n\n```mermaid\nflowchart TD\n  A --> B\n```\n", page), [])
        self.assertFalse(needs_diagram("docs/how-to/deploy.md"))
        self.assertFalse(needs_diagram("docs/explanation/README.md"))
        self.assertTrue(needs_diagram("docs\\tutorials\\first.md"))

    def test_the_ratchet_counts_warnings_and_skips_the_root_changelog(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bad.md").write_text(f"You can simply do it.\n\n{self.sentence(30)}\n", encoding="utf-8")
            (root / "CHANGELOG.md").write_text("Basically just a release.\n", encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs" / "CHANGELOG.md").write_text("Obviously read.\n", encoding="utf-8")
            for folder in SKIPPED_DIRS:
                (root / folder).mkdir()
                (root / folder / "a.md").write_text("Simply skipped.\n", encoding="utf-8")
            self.assertEqual(markdown_files(root), ["bad.md", "docs/CHANGELOG.md"])
            self.assertEqual(warnings(root), ["bad.md:1: PL002", "docs/CHANGELOG.md:1: PL002"])

    def test_the_budget_reader_finds_a_limit_in_a_manifest(self) -> None:
        self.assertIsNotNone(_BUDGET_RE.search('"docs": "node x.mjs --max-issues 5"'))
        self.assertIsNotNone(_BUDGET_RE.search('"lint": "eslint --max-warnings=0 ."'))
        self.assertIsNone(_BUDGET_RE.search('"docs:prose:ratchet": "node scripts/docs-prose.mjs --ratchet"'))


if __name__ == "__main__":
    unittest.main()
