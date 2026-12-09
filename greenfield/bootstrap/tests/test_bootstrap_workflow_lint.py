# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project lints its workflow files with actionlint and zizmor together, locally and in CI.

The implement recipe's `add-ci-parity` playbook makes both linters the default for GitHub Actions
(`ci.workflow_linter=actionlint+zizmor`): actionlint finds workflow mistakes, zizmor finds security faults. These
tests render the templates in-process and read the output as text: the `lint:workflows` script runs both, and the
CI workflow's `verify` job runs both, zizmor with the same `--offline .github` arguments. Both steps block: a
finding fails the job, so neither step may carry `continue-on-error` or swallow the exit code. The CI workflow passes
the zizmor audits: no permission at the workflow level, each job names least permissions, each checkout drops its
credentials, and no script expands an expression. `test_bootstrap_workflow_hardening.py` covers the pins.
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

#: Ways a script keeps a failing command from failing its step: an `||` fallback, a trailing `true` or `exit 0`,
#: `set +e`, and zizmor's own flags that exit 0 on a finding.
_SWALLOWED = re.compile(
    r"\|\|"
    r"|(?:^|[;&]\s*)(?:true|:)\s*$"
    r"|(?:^|[;&]\s*)exit\s+0\b"
    r"|\bset\s+\+e\b"
    r"|--no-exit-codes\b",
    re.M,
)


def run_script(step: list[str]) -> str | None:
    """A step's `run` script, joined when it is a block, or None when the step runs no script."""
    script = step_value(step, "run")
    if script is None or script not in ("|", ">"):
        return script
    return "\n".join(step[step.index(f"run: {script}") + 1 :])


def blocks(step: list[str]) -> bool:
    """Whether a failing step fails its job: no `continue-on-error`, and no script that swallows the exit code."""
    if (step_value(step, "continue-on-error") or "false").lower() != "false":
        return False
    return not _SWALLOWED.search(run_script(step) or "")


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

    def zizmor_steps(self) -> list[list[str]]:
        """The verify steps that run zizmor itself, not the one that installs it."""
        return [step for step in self.verify_steps() if (run_script(step) or "").startswith("zizmor ")]

    def test_the_zizmor_step_blocks(self) -> None:
        lint = self.zizmor_steps()
        self.assertEqual(len(lint), 1)
        step = lint[0]
        self.assertEqual(run_script(step), ZIZMOR)
        self.assertTrue(blocks(step), step)
        self.assertNotIn("report-only", step_value(step, "name") or "")

    def test_the_steps_that_install_zizmor_block(self) -> None:
        # A failed install would leave no zizmor to run, so the install must fail the job too.
        lint = self.zizmor_steps()[0]
        steps_ = self.verify_steps()
        before = steps_[: steps_.index(lint)]
        install = [step for step in before if "workflow-lint/requirements.txt" in (run_script(step) or "")]
        self.assertEqual(len(install), 1)
        self.assertTrue(blocks(install[0]), install[0])

    def test_the_python_that_runs_zizmor_is_pinned_in_a_file_ci_reads(self) -> None:
        # The pin makes the Python that requirements.txt brings in reproducible: "EXEC-01 Toolchain pinned" reads it.
        pin = self.target / ".github" / "workflow-lint" / ".python-version"
        self.assertTrue(pin.is_file(), pin)
        self.assertRegex(pin.read_text(encoding="utf-8"), r"\A\d+\.\d+(?:\.\d+)?\n\Z")
        lint = self.zizmor_steps()[0]
        steps_ = self.verify_steps()
        setup = [
            step
            for step in steps_[: steps_.index(lint)]
            if (step_value(step, "uses") or "").startswith("actions/setup-python@")
        ]
        self.assertEqual(len(setup), 1)
        self.assertIn("python-version-file: .github/workflow-lint/.python-version", setup[0])
        self.assertFalse(any(line.startswith("python-version:") for line in setup[0]), setup[0])

    def test_the_verify_job_does_not_continue_on_error(self) -> None:
        text = (self.target / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        block = jobs(text)["verify"]
        self.assertFalse(any(line.startswith("    continue-on-error:") for line in block), block)

    def test_no_step_mentions_a_report_only_mode(self) -> None:
        self.assertNotIn("report-only", self.ci_text())
        self.assertNotIn("FP7.6", self.ci_text())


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

    def test_a_blocking_step_is_told_from_a_report_only_one(self) -> None:
        # The zizmor test above passes only when blocks() is true, so each report-only form must read as false.
        self.assertTrue(blocks(["name: Security", f"run: {ZIZMOR}"]))
        self.assertTrue(blocks(["name: Security", "continue-on-error: false", f"run: {ZIZMOR}"]))
        report_only = {
            "continue-on-error": ["name: Security", "continue-on-error: true", f"run: {ZIZMOR}"],
            "continue-on-error expression": [
                "name: Security",
                "continue-on-error: ${{ always() }}",
                f"run: {ZIZMOR}",
            ],
            "|| true": ["name: Security", f"run: {ZIZMOR} || true"],
            "|| exit 0": ["name: Security", f"run: {ZIZMOR} || exit 0"],
            "; true": ["name: Security", f"run: {ZIZMOR}; true"],
            "--no-exit-codes": ["name: Security", "run: zizmor --no-exit-codes --offline .github"],
            "set +e": ["name: Security", "run: |", "set +e", ZIZMOR],
            "trailing exit 0": ["name: Security", "run: |", ZIZMOR, "exit 0"],
            "trailing true": ["name: Security", "run: |", ZIZMOR, "true"],
        }
        for label, step in report_only.items():
            with self.subTest(form=label):
                self.assertFalse(blocks(step))

    def test_a_block_script_is_joined(self) -> None:
        self.assertEqual(run_script(["name: x", "run: |", "a", "b"]), "a\nb")
        self.assertEqual(run_script(["name: x", f"run: {ZIZMOR}"]), ZIZMOR)
        self.assertIsNone(run_script(["uses: a/b@c"]))

    def test_a_script_is_split_at_and(self) -> None:
        self.assertEqual(commands("actionlint && zizmor --offline .github"), ["actionlint", ZIZMOR])
        self.assertEqual(commands("actionlint"), ["actionlint"])


if __name__ == "__main__":
    unittest.main()
