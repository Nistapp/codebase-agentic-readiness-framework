# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project carries every portable rule of ``docs/COMMUNICATION_RULES.md``.

The greenfield scaffolder runs in-process into a temporary folder. Its ``docs/COMMUNICATION_RULES.md`` must equal
what ``build_templates.py`` renders from the source page, with the scaffolder's own slot values filled in. So the
comparison is with the generator, never with a hand-kept copy. The test lives here, not in the scaffolder's suite,
because nothing outside ``dev/`` may import a ``dev/`` module (``test_import_boundaries.py``).
"""

from __future__ import annotations

import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path

import _dev_paths  # noqa: F401  (puts dev/ on sys.path)
import build_templates
from _dev_paths import REPO

BOOTSTRAP = REPO / "greenfield" / "bootstrap"
if str(BOOTSTRAP) not in sys.path:
    sys.path.insert(0, str(BOOTSTRAP))

import bootstrap  # noqa: E402

IDENTITY = ["--author", "Ada Lovelace", "--email", "ada@example.com", "--github-owner", "ada"]
SLOT = re.compile(r"<[a-z][a-z0-9]*(?:_[a-z0-9]+)+>")


class ScaffoldedCommunicationRulesTests(unittest.TestCase):
    tmp: tempfile.TemporaryDirectory[str]
    rules: str
    expected: str

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        target = Path(cls.tmp.name) / "my-lib"
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = bootstrap.main([str(target), "--no-git", *IDENTITY])
        if code != 0:
            raise AssertionError(f"scaffold failed ({code}):\n{err.getvalue()}")
        cls.rules = (target / "docs" / "COMMUNICATION_RULES.md").read_text(encoding="utf-8")
        job = next(job for job in build_templates.load_jobs(REPO) if job.name == "communication-rules.json")
        generated = build_templates.render(job, REPO)
        cls.expected = bootstrap.apply_substitutions(generated, dict(bootstrap.COMMUNICATION_SLOTS), False)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_the_file_is_the_generator_text_with_the_scaffold_values(self) -> None:
        self.assertEqual(self.rules, self.expected)

    def test_every_rule_of_the_source_arrives(self) -> None:
        # One subtest per heading and numbered rule, so a failure names the rule that went missing.
        lines = [line for line in self.expected.splitlines() if re.match(r"^(#{2,3} |\s*\d+\. \*\*|- \*\*)", line)]
        self.assertGreater(len(lines), 20)
        for line in lines:
            with self.subTest(rule=line):
                self.assertIn(line, self.rules)

    def test_no_slot_is_left_and_the_stamp_names_the_release(self) -> None:
        self.assertEqual(SLOT.findall(self.rules), [])
        self.assertIn(f"Framework, version {bootstrap.framework_version()}. -->\n\n## Local rules\n", self.rules)


if __name__ == "__main__":
    unittest.main()
