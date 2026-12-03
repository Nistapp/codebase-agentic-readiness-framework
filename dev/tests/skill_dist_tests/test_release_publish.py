# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The release workflow publishes the distribution tree in a job of its own, with a token of the release app.

The `publish` job of ``release.yml`` runs after the `release` job. It builds the tree with ``build_skills.py --dist``
and publishes it with ``dev/publish_dist.py`` (ADR 0013, ``RELEASE_PROCESS.md``). It skips with a notice until the
repository variable ``DIST_PUBLISH`` is ``required``. Then it makes a one-hour token of the release app for the
distribution repository only, and gives it to git as an HTTP header through the environment. The workflow is YAML;
the standard library has no YAML parser, so these tests read the text.
"""

from __future__ import annotations

import re
import unittest

import _dev_paths  # noqa: F401  (puts dev/ on sys.path)
import build_skills
from _dev_paths import REPO
from test_release_provenance import job_permissions

RELEASE = REPO / ".github" / "workflows" / "release.yml"
WORKFLOWS = REPO / ".github" / "workflows"
#: The release app's private key, the one secret the publish job reads.
APP_KEY = "RELEASE_APP_PRIVATE_KEY"
#: The `if:` of each step that publishes, and of the step that skips.
ON = "if: vars.DIST_PUBLISH == 'required'"
OFF = "if: vars.DIST_PUBLISH != 'required'"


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


def steps(block: str) -> dict[str, str]:
    """Each named step of a job by its name: the text of its block, from its `- name:` line to the next step."""
    parts = re.split(r"(?m)^      - (?=name: |uses: )", block)
    named: dict[str, str] = {}
    for part in parts[1:]:
        match = re.match(r"name: (.+)", part)
        if match:
            named[match.group(1).strip()] = part
    return named


class ReleasePublishesTheDistributionTree(unittest.TestCase):
    def setUp(self) -> None:
        self.text = RELEASE.read_text(encoding="utf-8")
        self.jobs = jobs(self.text)
        self.publish = self.jobs["publish"]
        self.script = next(s for s in run_scripts(self.publish) if "publish_dist.py" in s)
        self.steps = steps(self.publish)

    def test_the_workflow_has_the_release_and_the_publish_job(self) -> None:
        self.assertEqual(sorted(self.jobs), ["publish", "release"])

    def test_publish_runs_after_release(self) -> None:
        self.assertRegex(self.publish, r"(?m)^    needs: release$")

    def test_each_job_sets_its_own_permissions(self) -> None:
        self.assertRegex(self.text, r"(?m)^permissions: \{\}$")
        self.assertEqual(job_permissions(self.publish), ["contents: read"])
        self.assertTrue(job_permissions(self.jobs["release"]))

    def test_the_app_key_reaches_only_the_token_step(self) -> None:
        self.assertNotIn(APP_KEY, self.jobs["release"])
        self.assertNotIn("secrets: inherit", self.text)
        uses = [name for name, step in self.steps.items() if f"secrets.{APP_KEY}" in step]
        self.assertEqual(uses, ["Make a token for the distribution repository"])
        self.assertEqual(self.publish.count("secrets."), 1)

    def test_the_token_is_for_the_distribution_repository_only(self) -> None:
        token = self.steps["Make a token for the distribution repository"]
        self.assertIn("uses: actions/create-github-app-token@", token)
        self.assertIn("client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}", token)
        self.assertIn("owner: ${{ steps.dist.outputs.owner }}", token)
        self.assertIn("repositories: ${{ steps.dist.outputs.name }}", token)
        self.assertEqual(re.findall(r"permission-[a-z-]+: \S+", token), ["permission-contents: write"])

    def test_the_token_reaches_git_only_as_a_masked_header(self) -> None:
        publish = self.steps["Publish the distribution tree"]
        self.assertIn("DIST_TOKEN: ${{ steps.app-token.outputs.token }}", publish)
        self.assertIn("set -euo pipefail", self.script)
        self.assertLess(self.script.index("::add-mask::$basic"), self.script.index("GIT_CONFIG_VALUE_0"))
        self.assertIn('GIT_CONFIG_KEY_0="http.https://github.com/.extraheader"', self.script)
        self.assertIn('GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $basic"', self.script)
        self.assertNotRegex(self.text, r"x-access-token[^:]|://[^/\s]*@|git config|--remote")
        self.assertNotRegex(self.script, r">\s*\S*(key|token)", "the token is never written to a file")

    def test_no_run_script_of_publish_interpolates_an_expression(self) -> None:
        for script in run_scripts(self.publish):
            with self.subTest(script=script[:60]):
                self.assertNotIn("${{", script)

    def test_publishing_is_off_until_the_variable_says_required(self) -> None:
        skip = self.steps["Skip while publishing is off"]
        self.assertIn(OFF, skip)
        self.assertIn("::notice::", skip)
        self.assertIn("RELEASE_PROCESS.md", skip)
        for name in (
            "Name the distribution repository",
            "Make a token for the distribution repository",
            "Publish the distribution tree",
        ):
            with self.subTest(step=name):
                self.assertIn(ON, self.steps[name])
        self.assertEqual(self.publish.count("vars.DIST_PUBLISH"), 4)

    def test_no_deploy_key_and_no_ssh(self) -> None:
        for word in ("DIST_DEPLOY_KEY", "GIT_SSH_COMMAND", "ssh-keyscan", "known_hosts", "ssh "):
            with self.subTest(word=word):
                self.assertNotIn(word, self.text)

    def test_the_checkout_keeps_no_credentials(self) -> None:
        self.assertIn("persist-credentials: false", self.publish)
        self.assertIn("ref: refs/tags/${{ inputs.tag }}", self.publish)

    def test_builds_with_dist_and_publishes_with_the_tool(self) -> None:
        build = self.publish.index('python3 dev/build_skills.py --dist "$RUNNER_TEMP/dist"')
        publish = self.publish.index('python3 dev/publish_dist.py --tree "$RUNNER_TEMP/dist"')
        self.assertLess(build, publish)
        self.assertIn('--tag "$TAG"', self.script)
        self.assertIn('--source-commit "$GITHUB_SHA"', self.script)

    def test_the_repository_name_comes_from_the_bundle_manifest(self) -> None:
        self.assertNotIn(build_skills.DISTRIBUTION["repository"], self.text)
        name = self.steps["Name the distribution repository"]
        self.assertIn('json.load(open("dev/skill-bundles.json"))["distribution"]["repository"]', name)
        self.assertIn('>> "$GITHUB_OUTPUT"', name)

    def test_publish_adds_no_new_action(self) -> None:
        """Each action of the publish job is already used, with the same pin, by another job or workflow."""
        elsewhere = set(re.findall(r"(?m)^ *(?:- )?uses: (\S+ # \S+)$", self.jobs["release"]))
        for workflow in WORKFLOWS.glob("*.yml"):
            if workflow != RELEASE:
                elsewhere |= set(re.findall(r"(?m)^ *(?:- )?uses: (\S+ # \S+)$", workflow.read_text(encoding="utf-8")))
        publish_uses = re.findall(r"(?m)^ *(?:- )?uses: (\S+ # \S+)$", self.publish)
        self.assertTrue(publish_uses)
        self.assertLessEqual(set(publish_uses), elsewhere)

    def test_no_push_trigger(self) -> None:
        on = self.text[self.text.index("\non:\n") : self.text.index("\npermissions:")]
        self.assertNotIn("push:", on)
        self.assertIn("workflow_dispatch:", on)


if __name__ == "__main__":
    unittest.main()
