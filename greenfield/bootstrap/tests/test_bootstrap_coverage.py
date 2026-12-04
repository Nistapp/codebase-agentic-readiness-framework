# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project has coverage thresholds and a CI coverage step from its first commit, with a seed test.

The template `vitest.config.ts` sets the thresholds (statements, branches, functions, lines), and no
`passWithNoTests`: a gate that passes zero tests is worse than one that fails. The seed code in `src/core/index.ts`
(the template `core-index.ts`) has a seed test, `src/core/index.test.ts` (the template `core/index.test.ts`), that
runs both of its branches, so `npm run test:coverage` passes on the first commit. The `verify` job of the CI
workflow runs that script as a blocking step. These tests read the files as text: the scaffolder is standard
library only, with no TypeScript or YAML parser.
"""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from _bootstrap_support import IDENTITY, bootstrap, run_main
from test_bootstrap_ci_gate import GATE, jobs, needs
from test_bootstrap_workflow_lint import step_value, steps

SEED_CODE = "src/core/index.ts"
SEED_TEST = "src/core/index.test.ts"
#: The four thresholds of Vitest's coverage; the template sets each one.
THRESHOLDS = ("statements", "branches", "functions", "lines")
#: A whole-line `//` comment of a TypeScript file.
_COMMENT = re.compile(r"^\s*//.*$", re.M)
#: An exported function of the seed code.
_EXPORTED_FUNCTION = re.compile(r"^export function (\w+)\(", re.M)


def code(text: str) -> str:
    """The text of a TypeScript file without its whole-line `//` comments, so a commented-out key is not read."""
    return _COMMENT.sub("", text)


def block(text: str, key: str) -> str | None:
    """The body of the first `key: { ... }` object in `text`, or None. The body holds no nested object."""
    found = re.search(rf"\b{re.escape(key)}\s*:\s*\{{([^{{}}]*)\}}", text)
    return found.group(1) if found else None


def thresholds(text: str) -> dict[str, int]:
    """The coverage thresholds a Vitest config sets, each with its percentage; empty when it sets none."""
    body = block(code(text), "thresholds")
    if body is None:
        return {}
    return {name: int(value) for name, value in re.findall(r"\b(\w+)\s*:\s*(\d+)", body)}


def string_list(text: str, key: str) -> list[str]:
    """The quoted items of the first `key: [...]` list in `text`; empty when there is none."""
    found = re.search(rf"\b{re.escape(key)}\s*:\s*\[([^\]]*)\]", code(text))
    return re.findall(r"'([^']*)'", found.group(1)) if found else []


def glob_matches(pattern: str, path: str) -> bool:
    """Whether a coverage glob (`**` any folders, `*` one name part) matches a POSIX path."""
    regex = ""
    index = 0
    while index < len(pattern):
        if pattern.startswith("**/", index):
            regex += "(?:.*/)?"
            index += 3
        elif pattern.startswith("**", index):
            regex += ".*"
            index += 2
        elif pattern[index] == "*":
            regex += "[^/]*"
            index += 1
        else:
            regex += re.escape(pattern[index])
            index += 1
    return re.fullmatch(regex, path) is not None


def measured(text: str, path: str) -> bool:
    """Whether a Vitest config's coverage reads `path`: an `include` glob matches it and no `exclude` glob does."""
    coverage = code(text)
    start = coverage.find("coverage:")
    section = coverage[start:] if start != -1 else ""
    included = any(glob_matches(pattern, path) for pattern in string_list(section, "include"))
    excluded = any(glob_matches(pattern, path) for pattern in string_list(section, "exclude"))
    return included and not excluded


class ScaffoldCoverageTests(unittest.TestCase):
    """One render with `--cli`; the tests read its Vitest config, seed files, `package.json` and CI workflow."""

    tmp: tempfile.TemporaryDirectory[str]
    target: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.target = Path(cls.tmp.name) / "my-lib"
        code_, _out, err = run_main([str(cls.target), "--no-git", "--cli", *IDENTITY])
        if code_ != 0:
            raise AssertionError(f"scaffold failed ({code_}):\n{err}")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def read(self, rel: str) -> str:
        return (self.target / rel).read_text(encoding="utf-8")

    def coverage_steps(self) -> list[list[str]]:
        verify = jobs(self.read(".github/workflows/ci.yml"))["verify"]
        return [step for step in steps(verify) if step_value(step, "run") == "npm run test:coverage"]

    def test_the_thresholds_are_on(self) -> None:
        found = thresholds(self.read("vitest.config.ts"))
        self.assertEqual(sorted(found), sorted(THRESHOLDS))
        self.assertGreaterEqual(found["lines"], 80)
        self.assertGreaterEqual(found["branches"], 75)

    def test_a_run_with_no_tests_fails(self) -> None:
        self.assertNotIn("passWithNoTests", code(self.read("vitest.config.ts")))

    def test_the_seed_test_is_written_and_checked(self) -> None:
        self.assertIn(SEED_TEST, bootstrap.MANDATORY_FILES)
        self.assertIn(SEED_CODE, bootstrap.MANDATORY_FILES)
        self.assertTrue((self.target / SEED_TEST).is_file())

    def test_the_seed_test_is_a_test_the_runner_picks_up(self) -> None:
        patterns = string_list(self.read("vitest.config.ts"), "include")
        self.assertTrue(any(glob_matches(pattern, SEED_TEST) for pattern in patterns), patterns)

    def test_the_seed_code_is_measured(self) -> None:
        self.assertTrue(measured(self.read("vitest.config.ts"), SEED_CODE))

    def test_the_seed_test_is_not_measured_and_not_built(self) -> None:
        self.assertFalse(measured(self.read("vitest.config.ts"), SEED_TEST))
        tsconfig = json.loads(self.read("tsconfig.json"))
        self.assertIn("src/**/*.test.ts", tsconfig["exclude"])

    def test_the_seed_test_calls_every_function_of_the_seed_code(self) -> None:
        functions = _EXPORTED_FUNCTION.findall(self.read(SEED_CODE))
        self.assertTrue(functions)
        test = self.read(SEED_TEST)
        self.assertIn("from './index.js'", test)
        for name in functions:
            with self.subTest(function=name):
                self.assertIn(f"{name}(", test)

    def test_the_seed_test_runs_both_branches_of_the_seed_code(self) -> None:
        test = self.read(SEED_TEST)
        self.assertIn("errorMessage(new Error(", test)
        self.assertRegex(test, r"errorMessage\((?!new Error)")

    def test_the_coverage_script_runs_vitest_with_coverage(self) -> None:
        scripts = json.loads(self.read("package.json"))["scripts"]
        self.assertEqual(scripts["test:coverage"], "vitest run --coverage")

    def test_ci_runs_the_coverage_step_and_it_blocks(self) -> None:
        found = self.coverage_steps()
        self.assertEqual(len(found), 1)
        self.assertIsNone(step_value(found[0], "continue-on-error"))
        self.assertIsNone(step_value(found[0], "if"))

    def test_the_gate_needs_the_job_that_runs_coverage(self) -> None:
        self.assertIn("verify", needs(jobs(self.read(".github/workflows/ci.yml"))[GATE]))


class ReaderTests(unittest.TestCase):
    """The readers above match what they claim to, so a pass of the tests above means something."""

    CONFIG = "\n".join(
        [
            "coverage: {",
            "  include: ['src/**/*.ts'],",
            "  exclude: ['src/**/*.test.ts', 'src/cli/index.ts'],",
            "  thresholds: {",
            "    statements: 80,",
            "    branches: 75,",
            "  },",
            "},",
        ]
    )

    def test_a_commented_out_threshold_is_not_read(self) -> None:
        commented = "\n".join(f"// {line}" for line in self.CONFIG.splitlines())
        self.assertEqual(thresholds(commented), {})
        self.assertEqual(thresholds(self.CONFIG), {"statements": 80, "branches": 75})

    def test_the_globs_match_as_vitest_does(self) -> None:
        self.assertTrue(glob_matches("src/**/*.ts", "src/core/index.ts"))
        self.assertTrue(glob_matches("src/**/*.ts", "src/index.ts"))
        self.assertTrue(glob_matches("src/agents/**", "src/agents/a/b.ts"))
        self.assertFalse(glob_matches("src/*.ts", "src/core/index.ts"))
        self.assertFalse(glob_matches("src/**/*.test.ts", "src/core/index.ts"))

    def test_an_excluded_file_is_not_measured(self) -> None:
        self.assertTrue(measured(self.CONFIG, "src/core/index.ts"))
        self.assertFalse(measured(self.CONFIG, "src/cli/index.ts"))
        self.assertFalse(measured(self.CONFIG, "src/core/index.test.ts"))
        self.assertFalse(measured(self.CONFIG, "test/index.ts"))

    def test_a_config_without_coverage_measures_nothing(self) -> None:
        self.assertFalse(measured("test: { include: ['src/**/*.ts'] }", "src/core/index.ts"))
        self.assertEqual(string_list("nothing here", "include"), [])


if __name__ == "__main__":
    unittest.main()
