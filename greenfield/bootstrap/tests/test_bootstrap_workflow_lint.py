# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project lints its workflow files with actionlint and zizmor together, locally and in CI.

The implement recipe's `add-ci-parity` playbook makes both linters the default for GitHub Actions
(`ci.workflow_linter=actionlint+zizmor`): actionlint finds workflow mistakes, zizmor finds security faults. These
tests render the templates in-process and read the output as text: the `lint:workflows` script runs both, and the
CI workflow's `verify` job runs both, zizmor with the same `--offline .github` arguments. actionlint blocks. The
zizmor step is report-only until roadmap step FP7.6 fixes the findings in `.github`, pins the actions and makes the
step block. The CI workflow already passes the zizmor audits it can pass without a pin: no permission at the
workflow level, each job names least permissions, each checkout drops its credentials, and no script expands an
expression.
"""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from _bootstrap_support import IDENTITY, run_main
from test_bootstrap_ci_gate import jobs

#: The arguments zizmor gets locally and in CI: no token, no network, the whole `.github` folder.
ZIZMOR = "zizmor --offline .github"

_STEP = re.compile(r"^      - ")


def commands(script: str) -> list[str]:
    """The commands of an npm script, split at `&&`."""
    return [part.strip() for part in script.split("&&") if part.strip()]


def steps(block: list[str]) -> list[list[str]]:
    """The steps of a job block, each as its lines with the step's own indentation removed."""
    found: list[list[str]] = []
    inside = False
    for line in block:
        if line.startswith("    ") and not line.startswith("     "):
            inside = line.strip() == "steps:"
            continue
        if not inside:
            continue
        if _STEP.match(line):
            found.append([line[8:].strip()])
        elif found:
            found[-1].append(line.strip())
    return found


def step_value(step: list[str], key: str) -> str | None:
    """The value of one top-level key of a step, or None."""
    for line in step:
        if line.startswith(f"{key}:"):
            return line[len(key) + 1 :].strip()
    return None


def permissions(block: list[str]) -> dict[str, str] | None:
    """A job's `permissions`: each scope with its access, `{"*": value}` for one value, or None when it has none.

    The block comes from `jobs`, which drops blank and comment lines.
    """
    for index, line in enumerate(block):
        if not line.startswith("    permissions:"):
            continue
        value = line.split(":", 1)[1].strip()
        if value:
            return {"*": value}
        scopes: dict[str, str] = {}
        for item in block[index + 1 :]:
            if not item.startswith("      "):
                break
            scope, _, access = item.strip().partition(":")
            scopes[scope] = access.strip()
        return scopes
    return None


class ScaffoldWorkflowLintTests(unittest.TestCase):
    """One render with default flags; the tests read its `package.json` and CI workflow."""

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

    def verify_steps(self) -> list[list[str]]:
        text = (self.target / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        return steps(jobs(text)["verify"])

    def test_the_local_script_runs_actionlint_and_zizmor(self) -> None:
        data = json.loads((self.target / "package.json").read_text(encoding="utf-8"))
        script = commands(data["scripts"]["lint:workflows"])
        self.assertIn("actionlint", script)
        self.assertIn(ZIZMOR, script)

    def test_ci_runs_actionlint(self) -> None:
        uses = [step_value(step, "uses") or "" for step in self.verify_steps()]
        self.assertTrue(any(value.startswith("raven-actions/actionlint@") for value in uses), uses)

    def test_ci_runs_zizmor_with_the_local_arguments(self) -> None:
        runs = [step_value(step, "run") or "" for step in self.verify_steps()]
        self.assertTrue(any(value.endswith(ZIZMOR) for value in runs), runs)

    def ci_text(self) -> str:
        return (self.target / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    def test_ci_grants_no_permission_at_the_workflow_level(self) -> None:
        self.assertIn("permissions: {}", self.ci_text().splitlines())

    def test_each_ci_job_names_its_permissions_and_none_writes(self) -> None:
        for name, block in jobs(self.ci_text()).items():
            with self.subTest(job=name):
                scopes = permissions(block)
                self.assertIsNotNone(scopes)
                for access in (scopes or {}).values():
                    self.assertNotIn("write", access)

    def test_each_ci_checkout_drops_its_credentials(self) -> None:
        checkouts = [
            step
            for block in jobs(self.ci_text()).values()
            for step in steps(block)
            if (step_value(step, "uses") or "").startswith("actions/checkout@")
        ]
        self.assertGreater(len(checkouts), 0)
        for step in checkouts:
            with self.subTest(step=step):
                self.assertIn("persist-credentials: false", step)

    def test_no_ci_script_expands_an_expression(self) -> None:
        for name, block in jobs(self.ci_text()).items():
            for step in steps(block):
                script = step_value(step, "run")
                if script is None:
                    continue
                body = [script] if script != "|" else step[step.index("run: |") + 1 :]
                with self.subTest(job=name, step=step[0]):
                    self.assertFalse(any("${{" in line for line in body), body)

    def test_the_actionlint_step_blocks(self) -> None:
        lint = [step for step in self.verify_steps() if "actionlint" in (step_value(step, "uses") or "")]
        self.assertEqual(len(lint), 1)
        self.assertIsNone(step_value(lint[0], "continue-on-error"))

    def test_the_zizmor_step_is_report_only_until_fp7_6(self) -> None:
        # FP7.6 pins the actions and zizmor, fixes the findings, and then turns this test into "the step blocks".
        lint = [step for step in self.verify_steps() if "zizmor" in (step_value(step, "run") or "")]
        self.assertEqual(len(lint), 1)
        step = lint[0]
        self.assertEqual(step_value(step, "continue-on-error"), "true")
        self.assertIn("report-only", step_value(step, "name") or "")
        self.assertNotIn("|| true", step_value(step, "run") or "")
        self.assertIn("FP7.6", self.ci_text())


class ReaderTests(unittest.TestCase):
    """The readers above find what they look for, so a pass of the scaffold tests means something."""

    JOB = [
        "    runs-on: ubuntu-latest",
        "    steps:",
        "      - name: Lint",
        "        uses: raven-actions/actionlint@v2",
        "      - name: Security",
        "        continue-on-error: true",
        "        run: pipx run zizmor --offline .github",
        "    env:",
        "      - name: not a step",
    ]

    def test_steps_are_split_and_end_at_the_next_job_key(self) -> None:
        found = steps(self.JOB)
        self.assertEqual([step[0] for step in found], ["name: Lint", "name: Security"])

    def test_a_step_key_is_read(self) -> None:
        security = steps(self.JOB)[1]
        self.assertEqual(step_value(security, "continue-on-error"), "true")
        self.assertEqual(step_value(security, "run"), "pipx run zizmor --offline .github")
        self.assertIsNone(step_value(security, "uses"))

    def test_permissions_are_read_in_each_form(self) -> None:
        self.assertIsNone(permissions(self.JOB))
        self.assertEqual(permissions(["    permissions: {}", "    steps:"]), {"*": "{}"})
        self.assertEqual(permissions(["    permissions: write-all"]), {"*": "write-all"})
        block = [
            "    permissions:",
            "      contents: read",
            "      pull-requests: write",
            "    steps:",
            "      - run: x",
        ]
        self.assertEqual(permissions(block), {"contents": "read", "pull-requests": "write"})

    def test_a_script_is_split_at_and(self) -> None:
        self.assertEqual(commands("actionlint && zizmor --offline .github"), ["actionlint", ZIZMOR])
        self.assertEqual(commands("actionlint"), ["actionlint"])


if __name__ == "__main__":
    unittest.main()
