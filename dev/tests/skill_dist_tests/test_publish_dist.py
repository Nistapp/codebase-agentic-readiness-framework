# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`publish_dist.py` publishes the distribution tree as one commit and one tag, and never moves a published tag.

Each test publishes into a local bare repository in a temporary folder (`git init --bare`), so no test reaches the
network. The input trees are small hand-made folders, except one test that publishes a real `--dist` tree with
`--dry-run`.
"""

from __future__ import annotations

import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any, Mapping, Sequence

import _dev_paths  # noqa: F401
import _common
import build_skills as bs
import publish_dist
import skill_dist

SOURCE_COMMIT = "0123456789abcdef0123456789abcdef01234567"
#: A small tree: each file's text and whether it is executable.
FILES: dict[str, tuple[str, bool]] = {
    "README.md": ("# Readme\n", False),
    "skills/demo/SKILL.md": ("---\nname: demo\n---\n", False),
    "skills/demo/scripts/run.py": ("print('hi')\n", True),
}


def run_git(args: Sequence[str], cwd: Path) -> str:
    """Run git for a test, with the tool's environment, and return its stdout."""
    proc = subprocess.run(
        ["git", *args], cwd=cwd, env=publish_dist.git_env(), capture_output=True, text=True, check=False
    )
    if proc.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {proc.stderr}")
    return proc.stdout


def call(argv: Sequence[str]) -> tuple[int, dict[str, Any], str]:
    out, err = io.StringIO(), io.StringIO()
    code = _common.run_tool(publish_dist.INFO, publish_dist.handler, list(argv), stdout=out, stderr=err)
    return code, json.loads(out.getvalue()), err.getvalue()


def make_tree(root: Path, version: str, files: Mapping[str, tuple[str, bool]] = FILES) -> Path:
    """A hand-made distribution tree: `.claude-plugin/plugin.json` with `version`, and `files`."""
    plugin = root / ".claude-plugin" / "plugin.json"
    plugin.parent.mkdir(parents=True)
    plugin.write_text(json.dumps({"name": "demo", "version": version}) + "\n", encoding="utf-8")
    for relative, (text, executable) in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755 if executable else 0o644)
    return root


class PublishDistTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.remote = self.tmp / "remote.git"
        run_git(["init", "--quiet", "--bare", str(self.remote)], cwd=self.tmp)

    def publish(self, tree: Path, tag: str, *extra: str) -> tuple[int, dict[str, Any], str]:
        return call(
            ["--tree", str(tree), "--remote", str(self.remote), "--tag", tag, "--source-commit", SOURCE_COMMIT, *extra]
        )

    def remote_tree(self, ref: str) -> dict[str, tuple[str, str]]:
        """Each file of `ref` in the remote: its git mode and its text."""
        entries: dict[str, tuple[str, str]] = {}
        for line in run_git(["--git-dir", str(self.remote), "ls-tree", "-r", ref], cwd=self.tmp).splitlines():
            meta, path = line.split("\t", 1)
            mode, _, blob = meta.split()
            text = run_git(["--git-dir", str(self.remote), "cat-file", "blob", blob], cwd=self.tmp)
            entries[path] = (mode, text)
        return entries

    def refs(self) -> str:
        return run_git(["--git-dir", str(self.remote), "for-each-ref"], cwd=self.tmp)

    def expected(self, tree: Path) -> dict[str, tuple[str, str]]:
        return {
            p.relative_to(tree).as_posix(): (
                "100755" if p.stat().st_mode & 0o111 else "100644",
                p.read_text(encoding="utf-8"),
            )
            for p in tree.rglob("*")
            if p.is_file()
        }

    def test_a_first_publish_creates_the_branch_one_commit_and_the_tag(self) -> None:
        tree = make_tree(self.tmp / "tree", "1.0.0")
        code, envelope, _ = self.publish(tree, "v1.0.0")
        self.assertEqual(code, 0, envelope)
        data = envelope["data"]
        self.assertEqual(
            (data["published"], data["tag"], data["branch"], data["files"], data["dry_run"]),
            (True, "v1.0.0", "main", 4, False),
        )
        commits = run_git(["--git-dir", str(self.remote), "rev-list", "refs/heads/main"], cwd=self.tmp).split()
        self.assertEqual(commits, [data["commit"]])
        tagged = run_git(["--git-dir", str(self.remote), "rev-parse", "v1.0.0^{commit}"], cwd=self.tmp).strip()
        self.assertEqual(tagged, data["commit"])
        kind = run_git(["--git-dir", str(self.remote), "cat-file", "-t", "refs/tags/v1.0.0"], cwd=self.tmp).strip()
        self.assertEqual(kind, "tag", "the tag must be annotated")
        self.assertEqual(self.remote_tree("v1.0.0"), self.expected(tree))
        self.assertEqual(self.remote_tree("v1.0.0")["skills/demo/scripts/run.py"][0], "100755")

    def test_an_ignore_file_in_the_tree_drops_no_file(self) -> None:
        files = {
            **FILES,
            ".gitignore": ("*.log\nbuild/\n", False),
            "skills/demo/notes.log": ("kept\n", False),
            "skills/demo/build/out.txt": ("kept\n", False),
        }
        tree = make_tree(self.tmp / "tree", "1.0.0", files)
        code, envelope, _ = self.publish(tree, "v1.0.0")
        self.assertEqual(code, 0, envelope)
        self.assertEqual(envelope["data"]["files"], len(files) + 1)
        self.assertEqual(self.remote_tree("v1.0.0"), self.expected(tree))

    def test_a_second_publish_removes_a_dropped_file_and_keeps_the_first_tag(self) -> None:
        first = make_tree(self.tmp / "first", "1.0.0")
        self.assertEqual(self.publish(first, "v1.0.0")[0], 0)
        before = self.remote_tree("v1.0.0")
        smaller = {k: v for k, v in FILES.items() if k != "README.md"}
        second = make_tree(self.tmp / "second", "1.1.0", smaller)
        code, envelope, _ = self.publish(second, "v1.1.0")
        self.assertEqual(code, 0, envelope)
        self.assertNotIn("README.md", self.remote_tree("v1.1.0"))
        self.assertEqual(self.remote_tree("v1.1.0"), self.expected(second))
        self.assertEqual(self.remote_tree("refs/heads/main"), self.expected(second))
        self.assertEqual(self.remote_tree("v1.0.0"), before)
        commits = run_git(["--git-dir", str(self.remote), "rev-list", "refs/heads/main"], cwd=self.tmp).split()
        self.assertEqual(len(commits), 2)

    def test_a_rerun_of_a_published_tag_with_the_same_tree_changes_nothing(self) -> None:
        tree = make_tree(self.tmp / "tree", "1.0.0")
        _, first, _ = self.publish(tree, "v1.0.0")
        refs = self.refs()
        code, envelope, err = self.publish(tree, "v1.0.0")
        self.assertEqual(code, 0, envelope)
        self.assertIs(envelope["data"]["published"], False)
        self.assertEqual(envelope["data"]["commit"], first["data"]["commit"])
        self.assertIn("already published", err)
        self.assertEqual(self.refs(), refs)

    def test_a_published_tag_with_another_tree_is_refused(self) -> None:
        self.assertEqual(self.publish(make_tree(self.tmp / "first", "1.0.0"), "v1.0.0")[0], 0)
        refs = self.refs()
        changed = dict(FILES, **{"README.md": ("# Changed\n", False)})
        code, envelope, _ = self.publish(make_tree(self.tmp / "other", "1.0.0", changed), "v1.0.0")
        self.assertEqual(code, 2, envelope)
        self.assertIn("never moves", envelope["data"]["error"])
        self.assertIn("M README.md", envelope["data"]["errors"])
        self.assertEqual(self.refs(), refs)

    def test_a_tag_that_does_not_match_the_tree_version_is_refused(self) -> None:
        code, envelope, _ = self.publish(make_tree(self.tmp / "tree", "1.0.0"), "v2.0.0")
        self.assertEqual(code, 2, envelope)
        self.assertEqual(self.refs(), "")

    def test_a_malformed_tag_is_a_usage_error(self) -> None:
        for tag in ("1.0.0", "v1.0", "v1.0.0-rc1", "v1.0.0\n"):
            with self.subTest(tag=tag):
                code, envelope, _ = self.publish(make_tree(self.tmp / f"tree{len(tag)}", "1.0.0"), tag)
                self.assertEqual(code, 1, envelope)

    def test_a_tree_without_skills_is_a_usage_error(self) -> None:
        tree = make_tree(self.tmp / "tree", "1.0.0", {"README.md": ("# Readme\n", False)})
        code, envelope, _ = self.publish(tree, "v1.0.0")
        self.assertEqual(code, 1, envelope)
        self.assertIn("skills/", envelope["data"]["error"])

    def test_a_symlink_in_the_tree_is_refused(self) -> None:
        tree = make_tree(self.tmp / "tree", "1.0.0")
        (self.tmp / "outside.txt").write_text("secret\n", encoding="utf-8")
        (tree / "skills" / "demo" / "link.txt").symlink_to(self.tmp / "outside.txt")
        code, envelope, _ = self.publish(tree, "v1.0.0")
        self.assertEqual(code, 2, envelope)
        self.assertEqual(self.refs(), "")

    def test_a_dry_run_pushes_nothing(self) -> None:
        code, envelope, err = self.publish(make_tree(self.tmp / "tree", "1.0.0"), "v1.0.0", "--dry-run")
        self.assertEqual(code, 0, envelope)
        self.assertEqual((envelope["data"]["dry_run"], envelope["data"]["published"]), (True, False))
        self.assertRegex(envelope["data"]["commit"], r"^[0-9a-f]{40}$")
        self.assertIn("pushed nothing", err)
        self.assertEqual(self.refs(), "")

    def test_the_commit_message_names_the_source_the_tag_and_the_commit(self) -> None:
        self.assertEqual(self.publish(make_tree(self.tmp / "tree", "1.0.0"), "v1.0.0")[0], 0)
        message = run_git(["--git-dir", str(self.remote), "log", "-1", "--format=%B", "main"], cwd=self.tmp)
        self.assertEqual(message.splitlines()[0], "release: v1.0.0")
        self.assertIn(bs.DISTRIBUTION["source_repository"], message)
        self.assertIn(SOURCE_COMMIT, message)
        self.assertIn("python3 dev/build_skills.py --dist DIR", message)
        author = run_git(["--git-dir", str(self.remote), "log", "-1", "--format=%an <%ae>|%cn <%ce>", "main"], self.tmp)
        bot = f"{publish_dist.BOT_NAME} <{publish_dist.BOT_EMAIL}>"
        self.assertEqual(author.strip(), f"{bot}|{bot}")

    def test_a_git_failure_never_prints_the_remote(self) -> None:
        tree = make_tree(self.tmp / "tree", "1.0.0")
        missing = str(self.tmp / "missing-s3cret.git")
        out, err = io.StringIO(), io.StringIO()
        argv = ["--tree", str(tree), "--remote", missing, "--tag", "v1.0.0", "--source-commit", SOURCE_COMMIT]
        code = _common.run_tool(publish_dist.INFO, publish_dist.handler, argv, stdout=out, stderr=err)
        self.assertEqual(code, 1, out.getvalue())
        self.assertNotIn("s3cret", out.getvalue() + err.getvalue())

    def test_redact_hides_url_credentials(self) -> None:
        text = "fatal: unable to access 'https://user:t0ken@example.com/x.git/'"
        self.assertNotIn("t0ken", publish_dist.redact(text, ""))
        self.assertEqual(publish_dist.redact("at git@host:a/b.git", "git@host:a/b.git"), "at <remote>")

    def test_the_default_remote_is_the_distribution_repository(self) -> None:
        self.assertEqual(publish_dist.DEFAULT_REMOTE, f"https://github.com/{bs.DISTRIBUTION['repository']}.git")
        self.assertIs(publish_dist.INFO.manifest()["network"], True)


class PublishRealTreeTests(unittest.TestCase):
    def test_a_real_dist_tree_publishes_in_a_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            tmp = Path(name)
            bundles = [bs.build_bundle(tmp / "skills"), bs.build_implement_bundle(tmp / "skills")]
            version = bs.release_version()
            dist = tmp / "dist"
            files = skill_dist.write_dist(
                dist,
                bundles,
                version,
                metadata=bs.DISTRIBUTION,
                license_file=bs.LICENSE_CODE,
                icon_file=bs.REPO / bs.DISTRIBUTION["icon"],
                pages_dir=bs.PUBLISHED_PAGES,
            )
            remote = tmp / "remote.git"
            run_git(["init", "--quiet", "--bare", str(remote)], cwd=tmp)
            argv = ["--tree", str(dist), "--remote", str(remote), "--tag", f"v{version}"]
            code, envelope, _ = call([*argv, "--source-commit", SOURCE_COMMIT, "--dry-run"])
            self.assertEqual(code, 0, envelope)
            self.assertEqual(envelope["data"]["files"], len(files))
            self.assertEqual(run_git(["--git-dir", str(remote), "for-each-ref"], cwd=tmp), "")


if __name__ == "__main__":
    unittest.main()
