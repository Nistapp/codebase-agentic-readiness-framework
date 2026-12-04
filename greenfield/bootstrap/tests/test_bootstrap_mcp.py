# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project commits a project-level `.mcp.json` that registers codebase-memory-mcp.

The template is stored as `greenfield/templates/mcp.json`, without its dot, as `github/` and `husky/` are, so this
repository holds no second `.mcp.json`; the scaffolder renames it. The audit's "`IDX-01` codebase-memory-mcp
registered" check reads `.mcp.json` at the root for that server entry, also under `--no-user-config`. These tests
render the templates in-process and read the output: the file, its one server entry with the same shape as this
repository's root `.mcp.json`, the absence of an un-renamed `mcp.json`, the mandatory-file entry, and the line of
`AGENTS.md` that names the file.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from _bootstrap_support import IDENTITY, REPO, bootstrap, run_main

#: The server the scaffold registers, and the entry it gets.
SERVER = "codebase-memory-mcp"
ENTRY = {"command": "codebase-memory-mcp"}


class ScaffoldMcpConfigTests(unittest.TestCase):
    """One render with default flags; the tests read its `.mcp.json` and `AGENTS.md`."""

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

    def test_the_scaffold_holds_mcp_json_with_the_server(self) -> None:
        config = json.loads((self.target / ".mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(config, {"mcpServers": {SERVER: ENTRY}})

    def test_the_file_ends_with_a_newline(self) -> None:
        self.assertTrue((self.target / ".mcp.json").read_text(encoding="utf-8").endswith("}\n"))

    def test_the_scaffold_holds_no_un_renamed_mcp_json(self) -> None:
        self.assertFalse((self.target / "mcp.json").exists())

    def test_the_entry_has_the_shape_of_this_repositorys_root_config(self) -> None:
        root = json.loads((REPO / ".mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(root["mcpServers"][SERVER], ENTRY)

    def test_the_template_is_renamed_to_the_dot_file(self) -> None:
        self.assertEqual(bootstrap.target_path_for("mcp.json"), ".mcp.json")

    def test_the_config_is_a_mandatory_file(self) -> None:
        self.assertIn(".mcp.json", bootstrap.MANDATORY_FILES)

    def test_agents_md_names_the_config(self) -> None:
        text = (self.target / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("`.mcp.json` registers the code index, `codebase-memory-mcp`.", text)


if __name__ == "__main__":
    unittest.main()
