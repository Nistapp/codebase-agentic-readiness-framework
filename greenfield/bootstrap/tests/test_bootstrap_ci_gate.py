# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The merge gate of the scaffolded CI workflow requires every other job of that workflow.

The template `github/workflows/ci.yml` becomes `.github/workflows/ci.yml` in a new project. Its `ci-gate` job is the
one check the platform requires, so a job outside its `needs` can fail and still let a pull request merge. A docs job
added to the workflow joins the gate by default, as the implement recipe's `establish-docs-contract` playbook says
(`docs.ci_gate=yes`). These tests read the template as text: the scaffolder is standard library only, with no YAML
parser.
"""

from __future__ import annotations

import re
import unittest

from _bootstrap_support import TEMPLATES

CI = TEMPLATES / "github" / "workflows" / "ci.yml"
GATE = "ci-gate"

_JOB = re.compile(r"^  ([A-Za-z0-9_-]+):\s*$")
_KEY = re.compile(r"^    ([A-Za-z0-9_-]+):\s*(.*?)\s*$")
_ITEM = re.compile(r"^      -\s*([A-Za-z0-9_-]+)\s*$")


def jobs(text: str) -> dict[str, list[str]]:
    """Each job id under the top-level `jobs:` key, with the lines of its block."""
    blocks: dict[str, list[str]] = {}
    current: list[str] | None = None
    inside = False
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            inside = line.rstrip() == "jobs:"
            current = None
            continue
        if not inside:
            continue
        found = _JOB.match(line)
        if found:
            current = blocks.setdefault(found.group(1), [])
        elif current is not None:
            current.append(line)
    return blocks


def needs(block: list[str]) -> list[str]:
    """The job ids a job's `needs` names: one id, an inline list or a block list."""
    for index, line in enumerate(block):
        found = _KEY.match(line)
        if not found or found.group(1) != "needs":
            continue
        value = found.group(2)
        if value.startswith("["):
            return [item.strip() for item in value.strip("[]").split(",") if item.strip()]
        if value:
            return [value]
        names = []
        for item in block[index + 1 :]:
            listed = _ITEM.match(item)
            if not listed:
                break
            names.append(listed.group(1))
        return names
    return []


def ungated(text: str) -> list[str]:
    """The jobs of a workflow that its merge-gate job does not name in `needs`."""
    blocks = jobs(text)
    gated = set(needs(blocks.get(GATE, [])))
    return sorted(job for job in blocks if job != GATE and job not in gated)


class TemplateGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = CI.read_text(encoding="utf-8")
        self.jobs = jobs(self.text)

    def test_the_workflow_has_a_merge_gate_job(self) -> None:
        self.assertIn(GATE, self.jobs)
        self.assertIn("    if: always()", self.jobs[GATE])

    def test_the_gate_needs_every_other_job(self) -> None:
        self.assertGreater(len(self.jobs), 1)
        self.assertEqual(ungated(self.text), [])


class ReaderTests(unittest.TestCase):
    """The reader above finds a job left out of the gate, so a pass of the template tests means something."""

    WORKFLOW = "\n".join(
        [
            "name: CI",
            "on: push",
            "jobs:",
            "  build:",
            "    runs-on: ubuntu-latest",
            "  docs:",
            "    # a docs job outside the gate",
            "    runs-on: ubuntu-latest",
            f"  {GATE}:",
            "    needs: [build]",
            "    if: always()",
            "    runs-on: ubuntu-latest",
            "",
        ]
    )

    def test_a_job_outside_the_gate_is_reported(self) -> None:
        self.assertEqual(ungated(self.WORKFLOW), ["docs"])

    def test_every_form_of_needs_is_read(self) -> None:
        forms = {
            "    needs: [build, docs]": ["build", "docs"],
            "    needs: build": ["build"],
            "    needs:\n      - build\n      - docs": ["build", "docs"],
        }
        for line, expected in forms.items():
            with self.subTest(line=line):
                text = self.WORKFLOW.replace("    needs: [build]", line)
                self.assertEqual(needs(jobs(text)[GATE]), expected)

    def test_a_job_key_outside_jobs_is_not_a_job(self) -> None:
        text = "on:\n  push:\n    branches: [main]\n" + self.WORKFLOW.split("\n", 2)[2]
        self.assertNotIn("push", jobs(text))


if __name__ == "__main__":
    unittest.main()
