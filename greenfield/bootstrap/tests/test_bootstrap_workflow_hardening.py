# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""A scaffolded project's `.github` files stay clean of the zizmor findings that were fixed in them.

zizmor audits GitHub workflows and the Dependabot file for security faults. These tests render the templates
in-process and read the output as text. Each action reference is pinned by a full commit SHA with its version as a
trailing comment, and an action pinned in two places has one SHA. The release workflow grants nothing at the
workflow level, names least permissions per job, drops the checkout credentials and caches no dependency in the job
that publishes. The dev-base check passes the branch names through `env` and holds no token scope. No action is
pinned by a tag, not even in a commented example. zizmor is pinned with its hashes in
`.github/workflow-lint/requirements.txt`, CI installs it from there, and Dependabot's pip entry watches that folder.
Each Dependabot ecosystem waits at least seven days before it proposes a new release.
"""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from _bootstrap_support import IDENTITY, bootstrap, run_main
from test_bootstrap_ci_gate import jobs
from test_bootstrap_workflow_lint import permissions, step_value, steps

#: The SHAs the owner looked up on 2026-12-03, and the ones this repository's own workflows pin for the same major.
OWNER_PINS = {
    "actions/checkout": ("3d3c42e5aac5ba805825da76410c181273ba90b1", "v7.0.1"),
    "actions/setup-node": ("949feb2413d6458794dcd2491c4babbbce0c15c1", "v7.1.0"),
    "dorny/paths-filter": ("0e4a8c6effa4802afeda77dc8d303f8176d7dfad", "v3.0.4"),
    "raven-actions/actionlint": ("3d39aea434753780c3b3d4a1a31c854b4dbf49d7", "v2.2.0"),
    "googleapis/release-please-action": ("5c625bfb5d1ff62eadeeb3772007f7f66fdcf071", "v4.4.1"),
    "actions/setup-python": ("6d4fd22b20465ccc0f7354476588e8df7c9ca0e0", "v7.1.0"),
    "actions/cache": ("55cc8345863c7cc4c66a329aec7e433d2d1c52a9", "v6.1.0"),
    "crate-ci/typos": ("7f9d0819ca1c008ade73f4b41fa9d258d48f605b", "v1.51.1"),
    "actions/create-github-app-token": ("64ab729a6294000f5aa4a4bc0b73d1f32bc45510", "v3.3.0"),
}

#: Where the scaffold pins zizmor, and the folder Dependabot's pip entry watches.
ZIZMOR_PINS = ".github/workflow-lint/requirements.txt"
ZIZMOR_PINS_DIRECTORY = "/.github/workflow-lint"

#: Dependabot's cooldown that zizmor's `dependabot-cooldown` audit accepts.
MIN_COOLDOWN_DAYS = 7

_USES = re.compile(r"^\s*(?:- )?uses:\s*(?P<action>[^@\s]+)@(?P<ref>\S+)(?:\s+#\s*(?P<comment>.*\S))?\s*$")
#: Any action reference on a line, a commented one too: `owner/repo@ref`.
_ANY_USES = re.compile(r"\buses:\s*(?P<action>[\w.-]+/[\w./-]+)@(?P<ref>[^\s#]+)")
_ZIZMOR_PIN = re.compile(r"^zizmor==(?P<version>\d+\.\d+\.\d+)\b", re.M)
_HASH = re.compile(r"--hash=sha256:[0-9a-f]{64}\b")
_SHA = re.compile(r"^[0-9a-f]{40}$")
_VERSION = re.compile(r"^v\d+\.\d+\.\d+$")


def uses(text: str) -> list[tuple[str, str, str | None]]:
    """Each `uses:` of a workflow outside a comment: the action, the ref and the trailing comment, if any."""
    found: list[tuple[str, str, str | None]] = []
    for line in text.splitlines():
        match = _USES.match(line)
        if match:
            found.append((match["action"], match["ref"], match["comment"]))
    return found


def any_uses(text: str) -> list[tuple[str, str]]:
    """Each action reference of a workflow, also in a comment: the action and the ref."""
    return [(match["action"], match["ref"]) for match in _ANY_USES.finditer(text)]


def entry_value(block: list[str], key: str) -> str | None:
    """The value of one top-level key of a Dependabot entry, unquoted, or None."""
    for line in block:
        if line.startswith(f"    {key}:"):
            return line.split(":", 1)[1].strip().strip('"')
    return None


def ecosystems(text: str) -> dict[str, list[str]]:
    """Each Dependabot update entry by its ecosystem, with the lines of its block."""
    blocks: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in text.splitlines():
        if line.startswith("  - package-ecosystem:"):
            current = [line]
            blocks[line.split(":", 1)[1].strip().strip('"')] = current
        elif current is not None and line.startswith("    "):
            current.append(line)
        elif line.strip():
            current = None
    return blocks


def cooldown_days(block: list[str]) -> int | None:
    """The `default-days` of an entry's `cooldown`, or None when it has none."""
    inside = False
    for line in block:
        if line.startswith("    ") and not line.startswith("     "):
            inside = line.strip() == "cooldown:"
            continue
        if inside and line.strip().startswith("default-days:"):
            return int(line.split(":", 1)[1].strip())
    return None


class ScaffoldWorkflowHardeningTests(unittest.TestCase):
    """One render with default flags; the tests read its `.github` folder."""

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

    def workflows(self) -> dict[str, str]:
        folder = self.target / ".github" / "workflows"
        return {path.name: path.read_text(encoding="utf-8") for path in sorted(folder.glob("*.yml"))}

    def workflow(self, name: str) -> str:
        return (self.target / ".github" / "workflows" / name).read_text(encoding="utf-8")

    def all_uses(self) -> list[tuple[str, str, str, str | None]]:
        return [(name, *use) for name, text in self.workflows().items() for use in uses(text)]

    def test_every_sha_pin_names_its_version(self) -> None:
        pinned = [use for use in self.all_uses() if _SHA.match(use[2])]
        self.assertGreater(len(pinned), 0)
        for name, action, _ref, comment in pinned:
            with self.subTest(workflow=name, action=action):
                self.assertIsNotNone(comment)
                self.assertRegex(comment or "", _VERSION)

    def test_the_owner_pins_are_used(self) -> None:
        for name, action, ref, comment in self.all_uses():
            if action not in OWNER_PINS:
                continue
            with self.subTest(workflow=name, action=action):
                self.assertEqual((ref, comment), OWNER_PINS[action])

    def test_an_action_has_one_pin(self) -> None:
        refs: dict[str, set[tuple[str, str | None]]] = {}
        for _name, action, ref, comment in self.all_uses():
            refs.setdefault(action, set()).add((ref, comment))
        for action, pins in refs.items():
            with self.subTest(action=action):
                self.assertEqual(len(pins), 1, pins)

    def test_the_release_and_dev_base_workflows_pin_every_action_by_sha(self) -> None:
        for name in ("release-and-sync.yml", "enforce-dev-base.yml"):
            for action, ref, _comment in uses(self.workflow(name)):
                with self.subTest(workflow=name, action=action):
                    self.assertRegex(ref, _SHA)

    def test_no_action_is_pinned_by_a_tag_anywhere(self) -> None:
        # Commented examples too: an owner who uncomments one gets a pinned action.
        found = [(name, *use) for name, text in self.workflows().items() for use in any_uses(text)]
        self.assertGreater(len(found), 0)
        for name, action, ref in found:
            with self.subTest(workflow=name, action=action):
                self.assertRegex(ref, _SHA)
                if action in OWNER_PINS:
                    self.assertEqual(ref, OWNER_PINS[action][0])

    def test_the_commented_app_token_example_is_pinned(self) -> None:
        text = self.workflow("release-and-sync.yml")
        sha, version = OWNER_PINS["actions/create-github-app-token"]
        self.assertIn(f"  #       uses: actions/create-github-app-token@{sha} # {version}", text.splitlines())

    def test_zizmor_is_pinned_with_hashes(self) -> None:
        text = (self.target / ZIZMOR_PINS).read_text(encoding="utf-8")
        self.assertEqual(len(_ZIZMOR_PIN.findall(text)), 1, text)
        self.assertGreater(len(_HASH.findall(text)), 0, text)

    def test_zizmor_pins_are_a_mandatory_file(self) -> None:
        self.assertIn(ZIZMOR_PINS, bootstrap.MANDATORY_FILES)

    def test_ci_installs_zizmor_from_its_pins(self) -> None:
        verify = steps(jobs(self.workflow("ci.yml"))["verify"])
        scripts = [step_value(step, "run") or "" for step in verify]
        install = [script for script in scripts if f"-r {ZIZMOR_PINS}" in script]
        self.assertEqual(len(install), 1, scripts)
        self.assertIn("--require-hashes", install[0])
        self.assertFalse(any("pipx run zizmor" in script for script in scripts), scripts)

    def test_dependabot_watches_the_zizmor_pin(self) -> None:
        found = ecosystems((self.target / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
        self.assertIn("pip", found)
        self.assertEqual(entry_value(found["pip"], "directory"), ZIZMOR_PINS_DIRECTORY)
        self.assertEqual(ZIZMOR_PINS_DIRECTORY.lstrip("/") + "/requirements.txt", ZIZMOR_PINS)

    def test_the_release_workflow_grants_nothing_at_the_workflow_level(self) -> None:
        self.assertIn("permissions: {}", self.workflow("release-and-sync.yml").splitlines())

    def test_each_release_job_names_least_permissions(self) -> None:
        expected = {
            "release-please": {"contents": "write", "pull-requests": "write"},
            "back-merge": {"contents": "read", "pull-requests": "write"},
            "publish": {"contents": "read", "id-token": "write"},
        }
        found = {
            name: {scope: access.split("#", 1)[0].strip() for scope, access in (permissions(block) or {}).items()}
            for name, block in jobs(self.workflow("release-and-sync.yml")).items()
        }
        self.assertEqual(found, expected)

    def test_each_release_checkout_drops_its_credentials(self) -> None:
        checkouts = [
            step
            for block in jobs(self.workflow("release-and-sync.yml")).values()
            for step in steps(block)
            if (step_value(step, "uses") or "").startswith("actions/checkout@")
        ]
        self.assertEqual(len(checkouts), 2)
        for step in checkouts:
            with self.subTest(step=step):
                self.assertIn("persist-credentials: false", step)

    def test_the_publish_job_caches_no_dependency(self) -> None:
        publish = steps(jobs(self.workflow("release-and-sync.yml"))["publish"])
        setup = [step for step in publish if (step_value(step, "uses") or "").startswith("actions/setup-node@")]
        self.assertEqual(len(setup), 1)
        self.assertIsNone(step_value(setup[0], "cache"))
        self.assertEqual(step_value(setup[0], "package-manager-cache"), "false")
        self.assertFalse(any((step_value(step, "uses") or "").startswith("actions/cache@") for step in publish))

    def test_the_dev_base_check_holds_no_token_scope(self) -> None:
        text = self.workflow("enforce-dev-base.yml")
        self.assertIn("permissions: {}", text.splitlines())
        for name, block in jobs(text).items():
            with self.subTest(job=name):
                self.assertEqual(permissions(block), {"*": "{}"})

    def test_the_dev_base_check_reads_the_branch_names_through_env(self) -> None:
        for name, block in jobs(self.workflow("enforce-dev-base.yml")).items():
            for step in steps(block):
                script = step_value(step, "run")
                if script is None:
                    continue
                body = [script] if script != "|" else step[step.index("run: |") + 1 :]
                with self.subTest(job=name, step=step[0]):
                    self.assertFalse(any("${{" in line for line in body), body)
                    self.assertIn("HEAD_REF: ${{ github.head_ref }}", step)

    def test_each_workflow_limits_its_concurrency(self) -> None:
        for name, text in self.workflows().items():
            with self.subTest(workflow=name):
                self.assertIn("concurrency:", text.splitlines())

    def test_each_dependabot_ecosystem_has_a_cooldown(self) -> None:
        text = (self.target / ".github" / "dependabot.yml").read_text(encoding="utf-8")
        found = ecosystems(text)
        self.assertIn("npm", found)
        self.assertIn("github-actions", found)
        self.assertIn("pip", found)
        for name, block in found.items():
            with self.subTest(ecosystem=name):
                self.assertGreaterEqual(cooldown_days(block) or 0, MIN_COOLDOWN_DAYS)


class ReaderTests(unittest.TestCase):
    """The readers above find what they look for, so a pass of the scaffold tests means something."""

    def test_uses_are_read_with_their_comment(self) -> None:
        text = "\n".join(
            [
                "    steps:",
                "      - uses: actions/checkout@" + "a" * 40 + " # v7.0.1",
                "      - name: Lint",
                "        uses: raven-actions/actionlint@v2",
                "  #       uses: actions/create-github-app-token@v2",
            ]
        )
        self.assertEqual(
            uses(text),
            [("actions/checkout", "a" * 40, "v7.0.1"), ("raven-actions/actionlint", "v2", None)],
        )

    def test_any_uses_reads_commented_references_too(self) -> None:
        text = "\n".join(
            [
                "      - uses: actions/checkout@" + "a" * 40 + " # v7.0.1",
                "  #       uses: actions/create-github-app-token@v2",
                "        uses: github/codeql-action/init@v4",
            ]
        )
        self.assertEqual(
            any_uses(text),
            [
                ("actions/checkout", "a" * 40),
                ("actions/create-github-app-token", "v2"),
                ("github/codeql-action/init", "v4"),
            ],
        )

    def test_a_dependabot_entry_value_is_read(self) -> None:
        block = ['  - package-ecosystem: "pip"', '    directory: "/.github/workflow-lint"', "      day: x"]
        self.assertEqual(entry_value(block, "directory"), "/.github/workflow-lint")
        self.assertIsNone(entry_value(block, "day"))

    def test_the_zizmor_pin_and_hashes_are_read(self) -> None:
        text = "# zizmor==0.0.1 in a comment\nzizmor==1.32.0 \\\n    --hash=sha256:" + "0" * 64 + "\n"
        self.assertEqual(_ZIZMOR_PIN.findall(text), ["1.32.0"])
        self.assertEqual(len(_HASH.findall(text)), 1)
        self.assertEqual(_ZIZMOR_PIN.findall("zizmor>=1.32.0\n"), [])

    def test_ecosystems_and_their_cooldown_are_read(self) -> None:
        text = "\n".join(
            [
                "version: 2",
                "updates:",
                '  - package-ecosystem: "npm"',
                "    cooldown:",
                "      default-days: 7",
                "    labels:",
                '      - "dependencies"',
                "",
                '  - package-ecosystem: "pip"',
                "    schedule:",
                '      interval: "weekly"',
                "      default-days: 30",
            ]
        )
        found = ecosystems(text)
        self.assertEqual(sorted(found), ["npm", "pip"])
        self.assertEqual(cooldown_days(found["npm"]), 7)
        self.assertIsNone(cooldown_days(found["pip"]))


if __name__ == "__main__":
    unittest.main()
