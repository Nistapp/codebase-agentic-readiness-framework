# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`SEC-04` Secret scanner wired in a hook or CI, run in process.

Each test builds a small repository in a temporary folder, writes the hook, CI and runner files it needs, and runs
the check function on the scanned inventory. The fixture twins `sec-04-no-scanner` and `sec-04-ok-ci-script` differ
only in the scanner, and a test proves that every other implemented check gives both the same verdict.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import support  # noqa: E402
from audit.components import detect_components  # noqa: E402
from audit.probes import ProbeSession  # noqa: E402
from audit.rules.checks.sec import check_sec04  # noqa: E402
from audit.rules.checks.sec.sec_04 import _scanner_in  # noqa: E402
from audit.rules.registry import REGISTRY_BY_ID, applicable_checks  # noqa: E402
from audit.scan import build_inventory  # noqa: E402
from audit.stack import detect_stack  # noqa: E402
from audit.target import resolve_target  # noqa: E402

#: A workflow head every CI file below shares.
_WORKFLOW = "name: CI\non:\n  pull_request:\njobs:\n  check:\n    runs-on: ubuntu-latest\n    steps:\n"


def _package(scripts: dict[str, str] | None = None, **extra: object) -> str:
    return json.dumps({"name": "x", "private": True, "scripts": scripts or {}, **extra}, indent=2)


def _run(files: dict[str, str]) -> tuple[str, str, list[list[dict]]]:
    """The verdict, the summary and each finding's evidence of SEC-04 on a repository built from ``files``."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for rel, text in files.items():
            support.write(root, rel, text)
        inventory = build_inventory(root)
        outcome = check_sec04(
            spec=REGISTRY_BY_ID["SEC-04"],
            target=None,
            inventory=inventory,
            stack=detect_stack(inventory),
            components=None,
            session=None,
        )
    return outcome.verdict.value, outcome.summary, [finding.to_dict()["evidence"] for finding in outcome.findings]


def _all_verdicts(path: Path) -> dict[str, str]:
    """Every applicable implemented check's verdict on one folder, in process."""
    target = resolve_target(path)
    inventory = build_inventory(target.path)
    stack = detect_stack(inventory)
    components = detect_components(inventory)
    session = ProbeSession(cwd=target.path, user_config=False)
    return {
        spec.id: spec.run(
            target=target, inventory=inventory, stack=stack, components=components, session=session
        ).verdict.value
        for spec in applicable_checks(stack)
        if spec.impl is not None
    }


class HookTests(unittest.TestCase):
    def test_a_husky_hook_that_runs_lint_staged_with_secretlint_passes(self):
        # The greenfield scaffold's shape: the pre-commit hook runs lint-staged, whose block runs secretlint.
        verdict, summary, _ = _run(
            {
                ".husky/pre-commit": "# lint-staged runs secretlint on every staged file.\nnpx lint-staged\n",
                "package.json": _package({"prepare": "husky"}, **{"lint-staged": {"*": "secretlint"}}),
            }
        )
        self.assertEqual(verdict, "PASS")
        self.assertIn("secretlint through lint-staged (package.json lint-staged)", summary)

    def test_a_lint_staged_config_file_counts_too(self):
        verdict, summary, _ = _run(
            {
                ".husky/pre-commit": "npx lint-staged\n",
                ".lintstagedrc.json": json.dumps({"*": ["gitleaks protect --staged"]}),
            }
        )
        self.assertEqual(verdict, "PASS")
        self.assertIn("gitleaks through lint-staged (.lintstagedrc.json)", summary)

    def test_lint_staged_with_no_scanner_does_not_count(self):
        verdict, _, _ = _run(
            {
                ".husky/pre-commit": "npx lint-staged\n",
                "package.json": _package(**{"lint-staged": {"*.ts": "biome check"}}),
            }
        )
        self.assertEqual(verdict, "FAIL")

    def test_a_commented_out_scanner_in_a_javascript_config_does_not_count(self):
        config = (
            "/* The scanner is off for now.\n"
            " * '*': 'gitleaks protect --staged',\n"
            " */\n"
            "module.exports = {\n"
            "  // '*': 'secretlint',\n"
            "  '*.ts': 'biome check', // was: secretlint\n"
            "};\n"
        )
        for rel in (".lintstagedrc.js", "lint-staged.config.mjs"):
            with self.subTest(rel=rel):
                verdict, _, _ = _run({".husky/pre-commit": "npx lint-staged\n", rel: config})
                self.assertEqual(verdict, "FAIL")

    def test_a_javascript_config_that_runs_a_scanner_counts(self):
        config = "module.exports = {\n  '*': ['secretlint', 'prettier --write'], // every staged file\n};\n"
        verdict, summary, _ = _run({".husky/pre-commit": "npx lint-staged\n", "lint-staged.config.js": config})
        self.assertEqual(verdict, "PASS")
        self.assertIn("secretlint through lint-staged (lint-staged.config.js)", summary)

    def test_a_double_slash_inside_a_string_is_not_a_comment(self):
        config = "export default {\n  '*': 'secretlint --format https://example.org/x',\n};\n"
        verdict, _, _ = _run({".husky/pre-commit": "npx lint-staged\n", ".lintstagedrc.mjs": config})
        self.assertEqual(verdict, "PASS")

    def test_installing_lint_staged_is_not_running_it(self):
        # The lint-staged config runs a scanner, but the CI line only installs lint-staged.
        verdict, _, _ = _run(
            {
                ".github/workflows/ci.yml": _WORKFLOW + "      - run: npm install -D lint-staged\n",
                "package.json": _package(**{"lint-staged": {"*": "secretlint"}}),
            }
        )
        self.assertEqual(verdict, "FAIL")

    def test_install_then_run_lint_staged_on_one_line_counts(self):
        verdict, _, _ = _run(
            {
                ".github/workflows/ci.yml": _WORKFLOW + "      - run: npm install -D lint-staged && npx lint-staged\n",
                "package.json": _package(**{"lint-staged": {"*": "secretlint"}}),
            }
        )
        self.assertEqual(verdict, "PASS")

    def test_lefthook_running_detect_secrets_passes(self):
        # This repository's shape: lefthook runs detect-secrets-hook on the staged files.
        hook = "pre-commit:\n  commands:\n    secrets:\n      run: uvx detect-secrets-hook --baseline .secrets.baseline {staged_files}\n"
        verdict, summary, _ = _run({"lefthook.yml": hook})
        self.assertEqual(verdict, "PASS")
        self.assertIn("detect-secrets (lefthook.yml)", summary)

    def test_a_pre_commit_framework_hook_passes(self):
        config = "repos:\n  - repo: https://github.com/gitleaks/gitleaks\n    rev: v8.24.0\n    hooks:\n      - id: gitleaks\n"
        verdict, _, _ = _run({".pre-commit-config.yaml": config})
        self.assertEqual(verdict, "PASS")

    def test_a_scanner_named_only_in_a_comment_does_not_count(self):
        verdict, _, _ = _run({".githooks/pre-commit": "#!/bin/sh\n# TODO: run gitleaks here\nexit 0\n"})
        self.assertEqual(verdict, "FAIL")


class CiTests(unittest.TestCase):
    def test_a_ci_step_that_calls_an_npm_script_running_secretlint_passes(self):
        verdict, summary, _ = _run(
            {
                ".github/workflows/ci.yml": _WORKFLOW + "      - run: npm run secrets\n",
                "package.json": _package({"secrets": 'secretlint "**/*"'}),
            }
        )
        self.assertEqual(verdict, "PASS")
        self.assertIn("secretlint through secrets (.github/workflows/ci.yml)", summary)

    def test_a_make_target_is_followed_through_its_variables(self):
        # This repository's CI shape: `make security-secrets`, whose recipe runs detect-secrets through a variable.
        makefile = (
            "DETECT := uvx --from detect-secrets==1.5.0 detect-secrets-hook\n\n"
            "security: security-secrets\n\nsecurity-secrets:\n\tgit ls-files -z | xargs -0 $(DETECT)\n"
        )
        verdict, summary, _ = _run(
            {".github/workflows/ci.yml": _WORKFLOW + "      - run: make security\n", "Makefile": makefile}
        )
        self.assertEqual(verdict, "PASS")
        self.assertIn("detect-secrets through make security-secrets", summary)

    def test_a_scanner_action_passes(self):
        verdict, _, _ = _run({".github/workflows/ci.yml": _WORKFLOW + "      - uses: gitleaks/gitleaks-action@v2\n"})
        self.assertEqual(verdict, "PASS")

    def test_gitlab_secret_detection_template_passes(self):
        verdict, _, _ = _run({".gitlab-ci.yml": "include:\n  - template: Jobs/Secret-Detection.gitlab-ci.yml\n"})
        self.assertEqual(verdict, "PASS")

    def test_a_step_name_that_names_a_scanner_is_not_a_run(self):
        steps = "      - name: Scan with gitleaks\n        run: npm test\n"
        verdict, _, _ = _run({".github/workflows/ci.yml": _WORKFLOW + steps})
        self.assertEqual(verdict, "FAIL")

    def test_installing_a_scanner_is_not_running_it(self):
        verdict, _, _ = _run({".github/workflows/ci.yml": _WORKFLOW + "      - run: pip install detect-secrets\n"})
        self.assertEqual(verdict, "FAIL")

    def test_install_then_run_on_one_line_counts(self):
        line = "      - run: pip install detect-secrets && detect-secrets scan\n"
        verdict, _, _ = _run({".github/workflows/ci.yml": _WORKFLOW + line})
        self.assertEqual(verdict, "PASS")


class PartialUnknownFailTests(unittest.TestCase):
    def test_a_scanner_config_that_nothing_runs_is_partial(self):
        verdict, _, evidence = _run({".gitleaks.toml": "title = 'rules'\n", "README.md": "# x\n"})
        self.assertEqual(verdict, "PARTIAL")
        self.assertEqual(evidence[0][0]["path"], ".gitleaks.toml")

    def test_a_nested_scanner_config_is_cited_where_it_sits(self):
        verdict, _, evidence = _run({"services/api/.secrets.baseline": "{}\n", "README.md": "# x\n"})
        self.assertEqual(verdict, "PARTIAL")
        self.assertEqual(
            evidence, [[{"path": "services/api/.secrets.baseline", "line": None, "note": "scanner config"}]]
        )

    def test_a_script_that_no_hook_or_ci_calls_is_partial(self):
        verdict, _, evidence = _run({"package.json": _package({"secrets": 'secretlint "**/*"'})})
        self.assertEqual(verdict, "PARTIAL")
        self.assertEqual(evidence[0], [{"path": "package.json", "line": None, "note": "secrets runs secretlint"}])

    def test_a_remote_reusable_workflow_is_unknown(self):
        line = "    uses: example-org/shared/.github/workflows/checks.yml@v1\n"
        workflow = "name: CI\non:\n  pull_request:\njobs:\n  shared:\n" + line
        verdict, summary, _ = _run({".github/workflows/ci.yml": workflow})
        self.assertEqual(verdict, "UNKNOWN")
        self.assertIn("reusable workflow", summary)

    def test_a_local_reusable_workflow_is_read_not_guessed(self):
        workflow = "name: CI\non:\n  pull_request:\njobs:\n  shared:\n    uses: ./.github/workflows/scan.yml\n"
        scan = "name: scan\non:\n  workflow_call:\njobs:\n  s:\n    runs-on: x\n    steps:\n      - run: trufflehog git file://.\n"
        verdict, _, _ = _run({".github/workflows/ci.yml": workflow, ".github/workflows/scan.yml": scan})
        self.assertEqual(verdict, "PASS")

    def test_nothing_wired_fails_and_cites_the_files_read(self):
        verdict, summary, evidence = _run({".github/workflows/ci.yml": _WORKFLOW + "      - run: npm test\n"})
        self.assertEqual(verdict, "FAIL")
        self.assertIn("no secret scanner runs in a hook or in CI", summary)
        self.assertEqual(
            evidence, [[{"path": ".github/workflows/ci.yml", "line": None, "note": "runs no secret scanner"}]]
        )

    def test_an_empty_repository_fails_and_cites_the_repository(self):
        verdict, _, evidence = _run({"README.md": "# x\n"})
        self.assertEqual(verdict, "FAIL")
        self.assertEqual(evidence, [[{"path": "<repository>", "line": None, "note": "no hook and no CI workflow"}]])


class ScannerNameTests(unittest.TestCase):
    def test_config_files_and_scoped_packages_are_not_runs(self):
        for text in (
            "cat .secretlintrc.json",
            "npm ls @secretlint/secretlint-rule-preset-recommend",
            "secretlint-rule-preset",
            "cp .gitleaks.toml /tmp",
            "ls .secrets.baseline",
        ):
            with self.subTest(text=text):
                self.assertIsNone(_scanner_in(text))

    def test_each_known_scanner_is_named(self):
        for text, name in (
            ("gitleaks git --staged", "gitleaks"),
            ("trufflehog filesystem .", "trufflehog"),
            ("detect-secrets-hook --baseline .secrets.baseline", "detect-secrets"),
            ("npx secretlint '**/*'", "secretlint"),
            ("ggshield secret scan pre-commit", "ggshield"),
            ("git secrets --scan", "git-secrets"),
            ("talisman --githook pre-commit", "talisman"),
            ("ripsecrets --strict-ignore", "ripsecrets"),
            ("noseyparker scan .", "noseyparker"),
        ):
            with self.subTest(text=text):
                self.assertEqual(_scanner_in(text), name)


class FixtureTwinTests(unittest.TestCase):
    def test_the_twins_differ_in_sec_04_only(self):
        failing = _all_verdicts(support.fixture("sec-04-no-scanner"))
        passing = _all_verdicts(support.fixture("sec-04-ok-ci-script"))
        self.assertEqual((failing["SEC-04"], passing["SEC-04"]), ("FAIL", "PASS"))
        moved = sorted(check for check in failing if failing[check] != passing.get(check))
        self.assertEqual(moved, ["SEC-04"])


if __name__ == "__main__":
    unittest.main()
