# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The release workflow publishes the distribution tree in a job of its own, and the deploy key reaches only it.

The `publish` job of ``release.yml`` runs after the `release` job. It builds the tree with ``build_skills.py --dist``
and publishes it with ``dev/publish_dist.py`` (ADR 0013, ``RELEASE_PROCESS.md``). It reads the secret
``DIST_DEPLOY_KEY`` through ``env`` only, skips with a notice while the secret is empty, and checks GitHub's host key
against a pinned line. The workflow is YAML; the standard library has no YAML parser, so these tests read the text.
"""

from __future__ import annotations

import re
import unittest

import _dev_paths  # noqa: F401  (puts dev/ on sys.path)
import build_skills
from _dev_paths import REPO
from test_release_provenance import job_permissions

RELEASE = REPO / ".github" / "workflows" / "release.yml"
SECRET = "DIST_DEPLOY_KEY"
#: GitHub's ed25519 SSH host key, as the workflow pins it.
GITHUB_HOST_KEY = "github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl"


def jobs(text: str) -> dict[str, str]:
    """Each job of the workflow by its id: the text of its block, from its id line to the next job."""
    body = text[text.index("\njobs:\n") + len("\njobs:\n") :]
    parts = re.split(r"(?m)^  ([A-Za-z0-9_-]+):[ \t]*\n", body)
    return {parts[i]: f"  {parts[i]}:\n" + parts[i + 1] for i in range(1, len(parts), 2)}


def run_scripts(block: str) -> list[str]:
    """The text of each `run:` of a job: a one-line command, or the indented lines below `run: |`."""
    scripts: list[str] = []
    lines = block.splitlines()
    for index, line in enumerate(lines):
        match = re.match(r"^( *)(?:- )?run: ?(.*)$", line)
        if match is None:
            continue
        if match.group(2) != "|":
            scripts.append(match.group(2))
            continue
        indent = len(match.group(1))
        script: list[str] = []
        for following in lines[index + 1 :]:
            if following.strip() and len(following) - len(following.lstrip()) <= indent:
                break
            script.append(following)
        scripts.append("\n".join(script))
    return scripts


class ReleasePublishesTheDistributionTree(unittest.TestCase):
    def setUp(self) -> None:
        self.text = RELEASE.read_text(encoding="utf-8")
        self.jobs = jobs(self.text)
        self.publish = self.jobs["publish"]
        self.script = next(s for s in run_scripts(self.publish) if "publish_dist.py" in s)

    def test_the_workflow_has_the_release_and_the_publish_job(self) -> None:
        self.assertEqual(sorted(self.jobs), ["publish", "release"])

    def test_publish_runs_after_release(self) -> None:
        self.assertRegex(self.publish, r"(?m)^    needs: release$")

    def test_each_job_sets_its_own_permissions(self) -> None:
        self.assertRegex(self.text, r"(?m)^permissions: \{\}$")
        self.assertEqual(job_permissions(self.publish), ["contents: read"])
        self.assertTrue(job_permissions(self.jobs["release"]))

    def test_the_secret_reaches_only_the_publish_step_through_env(self) -> None:
        self.assertNotIn(SECRET, self.jobs["release"])
        self.assertNotIn("secrets: inherit", self.text)
        uses = [i for i, line in enumerate(self.text.splitlines()) if f"secrets.{SECRET}" in line]
        self.assertEqual(len(uses), 1)
        lines = self.text.splitlines()
        self.assertEqual(lines[uses[0]].strip(), f"{SECRET}: ${{{{ secrets.{SECRET} }}}}")
        indent = len(lines[uses[0]]) - len(lines[uses[0]].lstrip())
        parent = next(
            line for line in reversed(lines[: uses[0]]) if len(line) - len(line.lstrip()) < indent and line.strip()
        )
        self.assertEqual(parent.strip(), "env:")
        self.assertIn(f"secrets.{SECRET}", self.publish)

    def test_no_run_script_of_publish_interpolates_an_expression(self) -> None:
        for script in run_scripts(self.publish):
            with self.subTest(script=script[:60]):
                self.assertNotIn("${{", script)

    def test_an_empty_secret_skips_before_any_git_or_ssh_command(self) -> None:
        skip = re.search(rf'if \[\[ -z "\${SECRET}" \]\]; then\n(.*?)\n *fi\n', self.script, re.S)
        self.assertIsNotNone(skip)
        assert skip is not None
        self.assertIn("::notice::", skip.group(1))
        self.assertIn("RELEASE_PROCESS.md", skip.group(1))
        self.assertRegex(skip.group(1), r"(?m)^ *exit 0$")
        before = self.script[: skip.end()]
        self.assertNotRegex(before, r"\b(git|ssh)\b|GIT_SSH_COMMAND|publish_dist")

    def test_the_key_file_is_private_and_removed(self) -> None:
        self.assertIn("set -euo pipefail", self.script)
        self.assertIn("umask 077", self.script)
        self.assertRegex(self.script, r"trap 'rm -f \"\$key\"' EXIT")
        self.assertLess(self.script.index("trap "), self.script.index(f'"${SECRET}" > "$key"'))

    def test_the_checkout_keeps_no_credentials(self) -> None:
        self.assertIn("persist-credentials: false", self.publish)
        self.assertIn("ref: refs/tags/${{ inputs.tag }}", self.publish)

    def test_the_host_key_is_pinned_and_checked_strictly(self) -> None:
        self.assertIn(GITHUB_HOST_KEY, self.script)
        self.assertIn("-o StrictHostKeyChecking=yes", self.script)
        self.assertIn("-o UserKnownHostsFile=", self.script)
        self.assertIn("-o IdentitiesOnly=yes", self.script)
        self.assertNotIn("ssh-keyscan", self.text)
        self.assertNotRegex(self.text, r"StrictHostKeyChecking=(no|accept-new)")

    def test_builds_with_dist_and_publishes_with_the_tool(self) -> None:
        build = self.publish.index('python3 dev/build_skills.py --dist "$RUNNER_TEMP/dist"')
        publish = self.publish.index('python3 dev/publish_dist.py --tree "$RUNNER_TEMP/dist"')
        self.assertLess(build, publish)
        self.assertIn('--tag "$TAG"', self.script)
        self.assertIn('--source-commit "$GITHUB_SHA"', self.script)

    def test_the_repository_name_comes_from_the_bundle_manifest(self) -> None:
        repository = build_skills.DISTRIBUTION["repository"]
        named = re.findall(r"github\.com[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?\b", self.text)
        self.assertTrue(all(name == repository for name in named), named)
        if "--remote" in self.script:
            self.assertIn(f"git@github.com:{repository}.git", self.script)

    def test_publish_adds_no_action(self) -> None:
        release_uses = set(re.findall(r"(?m)^ *- uses: (\S+ # \S+)$", self.jobs["release"]))
        publish_uses = re.findall(r"(?m)^ *- uses: (\S+ # \S+)$", self.publish)
        self.assertTrue(publish_uses)
        self.assertLessEqual(set(publish_uses), release_uses)

    def test_no_push_trigger(self) -> None:
        on = self.text[self.text.index("\non:\n") : self.text.index("\npermissions:")]
        self.assertNotIn("push:", on)
        self.assertIn("workflow_dispatch:", on)


if __name__ == "__main__":
    unittest.main()
