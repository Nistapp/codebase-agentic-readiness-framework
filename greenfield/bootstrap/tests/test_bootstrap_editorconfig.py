# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The greenfield `.editorconfig` template agrees with the formatter template, `biome.json`.

An editor reads `.editorconfig`; Biome formats the code. When the two disagree, an editor writes what the formatter
then rewrites. The `[*]` section must carry the formatter's indent style, indent size, line length and line ending,
plus UTF-8 and a final newline, which Biome always writes. The implement recipe derives a target's `.editorconfig`
the same way (`implement/playbooks/configure-quality-tools.md`, step 7). Standard library only.
"""

from __future__ import annotations

import json
import unittest
from typing import Any

from _bootstrap_support import TEMPLATES

#: Biome's formatter defaults, used when `biome.json` does not set the key (biomejs.dev/reference/configuration).
BIOME_DEFAULTS: dict[str, Any] = {"indentStyle": "tab", "indentWidth": 2, "lineWidth": 80, "lineEnding": "lf"}


def editorconfig_sections(text: str) -> dict[str, dict[str, str]]:
    """The `.editorconfig` text as `{section glob: {key: value}}`; keys before the first section go under `""`."""
    sections: dict[str, dict[str, str]] = {"": {}}
    current = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            sections.setdefault(current, {})
            continue
        key, sep, value = line.partition("=")
        if sep:
            sections[current][key.strip().lower()] = value.strip().lower()
    return sections


class EditorconfigFollowsBiomeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sections = editorconfig_sections((TEMPLATES / ".editorconfig").read_text(encoding="utf-8"))
        biome = json.loads((TEMPLATES / "biome.json").read_text(encoding="utf-8"))
        self.formatter: dict[str, Any] = {**BIOME_DEFAULTS, **biome.get("formatter", {})}
        self.all_files = self.sections.get("*", {})

    def test_it_is_the_root_file(self) -> None:
        self.assertEqual(self.sections[""].get("root"), "true")

    def test_the_indent_follows_the_formatter(self) -> None:
        self.assertEqual(self.all_files.get("indent_style"), self.formatter["indentStyle"])
        self.assertEqual(self.all_files.get("indent_size"), str(self.formatter["indentWidth"]))

    def test_the_line_length_follows_the_formatter(self) -> None:
        self.assertEqual(self.all_files.get("max_line_length"), str(self.formatter["lineWidth"]))

    def test_the_line_ending_follows_the_formatter(self) -> None:
        self.assertEqual(self.all_files.get("end_of_line"), self.formatter["lineEnding"])

    def test_files_are_utf8_and_end_with_a_newline(self) -> None:
        self.assertEqual(self.all_files.get("charset"), "utf-8")
        self.assertEqual(self.all_files.get("insert_final_newline"), "true")

    def test_no_section_for_a_formatted_file_overrides_the_formatter(self) -> None:
        # Biome skips Markdown, JSON and YAML (files.includes); a Makefile needs tabs. Any other section is code.
        unformatted = {"*.md", "*.json", "*.yaml", "*.yml", "Makefile"}
        for glob, keys in self.sections.items():
            if glob in {"", "*"} or glob in unformatted:
                continue
            for key in ("indent_style", "indent_size", "max_line_length", "end_of_line"):
                self.assertNotIn(key, keys, f"[{glob}] overrides {key}, which biome.json sets")


if __name__ == "__main__":
    unittest.main()
