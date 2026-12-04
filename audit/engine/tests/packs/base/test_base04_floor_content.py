# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""BASE-04 Coverage floor configured: only a threshold above zero, in active configuration, is a floor.

Ruleset 2026-12-04.4 reads the value of each threshold. A number other than zero is a floor (`PASS`). Only zeros never
fail, so they are `FAIL`. A value with no number (a variable) is `PARTIAL`. Comment lines are not configuration.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import support  # noqa: E402
from audit.components import detect_components  # noqa: E402
from audit.rules.checks.base import check_base04  # noqa: E402
from audit.rules.registry import REGISTRY_BY_ID  # noqa: E402
from audit.scan import build_inventory  # noqa: E402
from audit.stack import detect_stack  # noqa: E402

REPO = Path(__file__).resolve().parents[5]
PYPROJECT = '[project]\nname = "x"\nversion = "0.1.0"\n'
PACKAGE = '{"name": "x", "scripts": {"test": "vitest run"}}\n'
GRADLE = "plugins {{ id 'jacoco' }}\njacocoTestCoverageVerification {{\n    violationRules {{ rule {{ limit {{\n        {}\n    }} }} }}\n}}\n"
POM = """<project><build><plugins><plugin>
  <artifactId>jacoco-maven-plugin</artifactId>
  <executions><execution><goals><goal>check</goal></goals>
  <configuration><rules><rule><limits><limit>{}</limit></limits></rule></rules></configuration>
  </execution></executions>
</plugin></plugins></build></project>
"""


def vitest(thresholds: str) -> str:
    return (
        "import { defineConfig } from 'vitest/config';\n\nexport default defineConfig({\n  test: {\n"
        "    include: ['src/**/*.test.ts'],\n    coverage: {\n      provider: 'v8',\n"
        f"      {thresholds}\n    }},\n  }},\n}});\n"
    )


class Base04FloorContentTests(unittest.TestCase):
    def base04(self, files: dict[str, str]):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel, text in files.items():
                support.write(root, rel, text)
            return self.base04_at(root)

    def base04_at(self, root: Path):
        inventory = build_inventory(root)
        return check_base04(
            spec=REGISTRY_BY_ID["BASE-04"],
            target=None,
            inventory=inventory,
            stack=detect_stack(inventory),
            components=detect_components(inventory),
            session=None,
        )

    def verdict(self, files: dict[str, str]) -> tuple[str, str]:
        outcome = self.base04(files)
        return outcome.verdict.value, outcome.summary

    # --- Python configs ---------------------------------------------------------------------------------------

    def test_a_fail_under_above_zero_passes(self):
        for value in ("92", "92.5", "1"):
            with self.subTest(value=value):
                files = {"pyproject.toml": PYPROJECT, ".coveragerc": f"[report]\nfail_under = {value}\n"}
                self.assertEqual(self.verdict(files), ("PASS", "coverage threshold configured: .coveragerc"))

    def test_a_zero_fail_under_fails_and_names_the_file(self):
        for value in ("0", "0.0"):
            with self.subTest(value=value):
                outcome = self.base04(
                    {"pyproject.toml": PYPROJECT + f"\n[tool.coverage.report]\nfail_under = {value}\n"}
                )
                self.assertEqual(outcome.verdict.value, "FAIL")
                self.assertEqual(outcome.summary, "coverage threshold set to zero: pyproject.toml")
                self.assertEqual([e.path for e in outcome.findings[0].evidence], ["pyproject.toml"])
                self.assertIn("zero", outcome.findings[0].statement)
                self.assertIn("measured coverage", outcome.findings[0].remediation)

    def test_a_zero_cov_fail_under_fails(self):
        for flag in ("--cov-fail-under=0", "--cov-fail-under 0"):
            with self.subTest(flag=flag):
                files = {"pyproject.toml": PYPROJECT, "pytest.ini": f"[pytest]\naddopts = --cov {flag}\n"}
                self.assertEqual(self.verdict(files), ("FAIL", "coverage threshold set to zero: pytest.ini"))

    def test_a_commented_out_fail_under_is_no_threshold(self):
        for line in ("# fail_under = 80", "; fail_under = 80", "  # addopts = --cov-fail-under=80"):
            with self.subTest(line=line):
                files = {"pyproject.toml": PYPROJECT, "setup.cfg": f"[coverage:report]\n{line}\n"}
                self.assertEqual(self.verdict(files), ("FAIL", "no coverage threshold configured"))

    def test_this_repository_coveragerc_passes(self):
        coveragerc = (REPO / ".coveragerc").read_text(encoding="utf-8")
        files = {"pyproject.toml": PYPROJECT, ".coveragerc": coveragerc}
        self.assertEqual(self.verdict(files), ("PASS", "coverage threshold configured: .coveragerc"))

    # --- JavaScript runner configs ----------------------------------------------------------------------------

    def test_the_scaffold_vitest_config_passes(self):
        config = (REPO / "greenfield" / "templates" / "vitest.config.ts").read_text(encoding="utf-8")
        files = {"package.json": PACKAGE, "vitest.config.ts": config}
        self.assertEqual(self.verdict(files), ("PASS", "coverage threshold configured: vitest.config.ts"))

    def test_vitest_thresholds_all_zero_fail(self):
        files = {"package.json": PACKAGE, "vitest.config.ts": vitest("thresholds: { lines: 0, branches: 0 },")}
        self.assertEqual(self.verdict(files), ("FAIL", "coverage threshold set to zero: vitest.config.ts"))

    def test_one_threshold_above_zero_is_a_floor(self):
        files = {"package.json": PACKAGE, "vitest.config.ts": vitest("thresholds: { lines: 0, branches: 70 },")}
        self.assertEqual(self.verdict(files)[0], "PASS")

    def test_a_number_inside_a_string_or_a_name_is_not_a_threshold(self):
        config = (
            "module.exports = {\n  coverageProvider: 'v8',\n"
            "  coverageThreshold: { './src/v2/': { lines: 0 }, global: { lines: 0 } },\n};\n"
        )
        files = {"package.json": PACKAGE, "jest.config.js": config}
        self.assertEqual(self.verdict(files), ("FAIL", "coverage threshold set to zero: jest.config.js"))

    def test_a_threshold_with_no_number_is_partial(self):
        files = {"package.json": PACKAGE, "vitest.config.ts": vitest("thresholds: floors,")}
        outcome = self.base04(files)
        self.assertEqual(outcome.verdict.value, "PARTIAL")
        self.assertEqual(outcome.summary, "coverage threshold holds no number: vitest.config.ts")
        self.assertEqual([e.path for e in outcome.findings[0].evidence], ["vitest.config.ts"])

    def test_a_threshold_in_a_block_comment_is_no_threshold(self):
        files = {"package.json": PACKAGE, "vitest.config.ts": vitest("/* thresholds: { lines: 80 }, */")}
        self.assertEqual(self.verdict(files), ("FAIL", "no coverage threshold configured"))
        multiline = vitest("/*\n      thresholds: { lines: 80 },\n      */")
        self.assertEqual(self.verdict({"package.json": PACKAGE, "vitest.config.ts": multiline})[0], "FAIL")

    def test_a_glob_inside_a_line_is_not_a_comment(self):
        config = vitest("exclude: ['src/**/*.d.ts'], thresholds: { lines: 80 },")
        self.assertEqual(self.verdict({"package.json": PACKAGE, "vitest.config.ts": config})[0], "PASS")

    def test_the_zero_floor_fixture_fails_on_zero(self):
        outcome = self.base04_at(support.fixture("base-04-zero-floor"))
        self.assertEqual(outcome.verdict.value, "FAIL")
        self.assertEqual(outcome.summary, "coverage threshold set to zero: vitest.config.ts")

    # --- package.json -----------------------------------------------------------------------------------------

    def test_a_jest_threshold_in_package_json_reads_its_values(self):
        cases = (
            ('{"global": {"lines": 80}}', "PASS"),
            ('{"global": {"lines": -10}}', "PASS"),
            ('{"global": {"lines": 0, "branches": 0}}', "FAIL"),
            ("{}", "PARTIAL"),
        )
        for threshold, expected in cases:
            with self.subTest(threshold=threshold):
                manifest = '{"name": "web", "jest": {"coverageThreshold": ' + threshold + "}}\n"
                self.assertEqual(self.verdict({"web/package.json": manifest})[0], expected)

    def test_a_zero_floor_beside_a_real_floor_passes(self):
        files = {
            "web/package.json": '{"name": "web", "jest": {"coverageThreshold": {"global": {"lines": 0}}}}\n',
            "api/package.json": '{"name": "api", "jest": {"coverageThreshold": {"global": {"lines": 75}}}}\n',
        }
        self.assertEqual(self.verdict(files), ("PASS", "coverage threshold configured: api/package.json"))

    # --- JaCoCo -----------------------------------------------------------------------------------------------

    def test_a_zero_jacoco_minimum_fails(self):
        for minimum in ("minimum = 0.0", 'minimum = "0.00".toBigDecimal()', "minimum = 0"):
            with self.subTest(minimum=minimum):
                verdict = self.verdict({"build.gradle": GRADLE.format(minimum)})
                self.assertEqual(verdict, ("FAIL", "coverage threshold set to zero: build.gradle"))
        self.assertEqual(
            self.verdict({"pom.xml": POM.format("<minimum>0.00</minimum>")}),
            ("FAIL", "coverage threshold set to zero: pom.xml"),
        )

    def test_a_jacoco_minimum_from_a_variable_is_partial(self):
        self.assertEqual(self.verdict({"build.gradle": GRADLE.format("minimum = coverageMinimum")})[0], "PARTIAL")
        self.assertEqual(self.verdict({"pom.xml": POM.format("<minimum>${coverage.min}</minimum>")})[0], "PARTIAL")

    def test_a_jacoco_minimum_above_zero_passes(self):
        self.assertEqual(self.verdict({"build.gradle": GRADLE.format('minimum.set(BigDecimal("0.75"))')})[0], "PASS")
        self.assertEqual(self.verdict({"pom.xml": POM.format("<minimum>0.80</minimum>")})[0], "PASS")


if __name__ == "__main__":
    unittest.main()
