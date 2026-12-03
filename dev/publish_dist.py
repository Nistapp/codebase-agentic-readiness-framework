# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""Publish the distribution tree to the distribution repository: one commit and one tag per release.

The release workflow runs it after ``build_skills.py --dist DIR``. It clones the remote into a temporary folder,
replaces the whole content of the branch with the tree, commits, makes an annotated tag with the release tag, and
pushes the branch and the tag in one ``git push --atomic``. A file that the new tree lacks disappears.

A published tag never moves. When the tag exists on the remote with the same tree, the tool changes nothing and
exits 0, so a re-run of the release workflow is safe. When the tag exists with another tree, it refuses (exit 2).

The tool reads no secret. The workflow gives git the release app's token as an HTTP header, through git's
configuration environment (``GIT_CONFIG_COUNT``). The author and committer come from the environment of each git
call, so the tool needs no git config and works with an empty ``HOME``. It never prints the remote's address or an
environment value: git's messages are shown with the remote replaced.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

DEV = Path(__file__).resolve().parent
AUDIT_TOOLS = DEV.parent / "audit" / "tools"

# `_common` lives in audit/tools/, not beside this script; `build_skills` puts it on the path too.
if str(AUDIT_TOOLS) not in sys.path:
    sys.path.insert(0, str(AUDIT_TOOLS))

import _common  # noqa: E402
import build_skills  # noqa: E402


@dataclass(frozen=True)
class NetworkToolInfo(_common.ToolInfo):
    """A tool's identity for a tool that reaches a git remote: its `--describe` says `network: true`."""

    def manifest(self) -> dict[str, Any]:
        manifest = super().manifest()
        manifest["network"] = True
        return manifest


#: The distribution repository, `owner/name`, from `distribution.repository` in `dev/skill-bundles.json`.
REPOSITORY: str = build_skills.DISTRIBUTION["repository"]
#: The source repository, `owner/name`, from `distribution.source_repository` in `dev/skill-bundles.json`.
SOURCE_REPOSITORY: str = build_skills.DISTRIBUTION["source_repository"]
#: Where the tool pushes when `--remote` is not given: the distribution repository over HTTPS.
DEFAULT_REMOTE = f"https://github.com/{REPOSITORY}.git"
DEFAULT_BRANCH = "main"

#: The author and committer of each commit and the tagger of each tag: the bot that runs the release workflow.
BOT_NAME = "github-actions[bot]"
BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"

INFO = NetworkToolInfo(
    name="publish_dist",
    summary=f"Publish the distribution tree to {REPOSITORY}: one commit and one tag per release.",
    synopsis=("publish_dist.py --tree DIR --tag TAG --source-commit SHA [--remote URL] [--branch main] [--dry-run]",),
    writes=(
        "nothing in this repository; a temporary clone of --remote, removed at the end. It pushes --branch and the "
        "annotated tag TAG to --remote in one atomic push, unless --dry-run."
    ),
)

_TAG = re.compile(r"^v(\d+\.\d+\.\d+)\Z")
_SHA = re.compile(r"^[0-9a-f]{7,64}\Z")
_BRANCH = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*\Z")
#: The user and password part of a URL: the text between `://` and `@`.
_URL_CREDENTIALS = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*://)[^/@\s]+@")
#: Variables that would point git at another repository than the temporary clone (a git hook sets them).
_GIT_LOCATION_VARIABLES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_NAMESPACE")
#: At most this many differing paths are listed when a published tag holds another tree.
MAX_LISTED_CHANGES = 50


class GitFailed(_common.UsageError):
    """A git command failed: the remote cannot be reached, refuses the push, or is not a repository (exit 1)."""


def redact(text: str, remote: str) -> str:
    """`text` with the remote's address and any URL credentials replaced, so no secret reaches the output."""
    if remote:
        text = text.replace(remote, "<remote>")
    return _URL_CREDENTIALS.sub(r"\1***@", text)


def git_env() -> dict[str, str]:
    """The environment of every git call: this process's, with the bot as author and committer and no prompt."""
    env = {key: value for key, value in os.environ.items() if key not in _GIT_LOCATION_VARIABLES}
    env.update(
        GIT_AUTHOR_NAME=BOT_NAME,
        GIT_AUTHOR_EMAIL=BOT_EMAIL,
        GIT_COMMITTER_NAME=BOT_NAME,
        GIT_COMMITTER_EMAIL=BOT_EMAIL,
        GIT_TERMINAL_PROMPT="0",
    )
    return env


def git(args: Sequence[str], *, cwd: Path, remote: str) -> str:
    """Run `git args` in `cwd` with an argument list, never a shell, and return its stdout.

    No hook, no signing and no user config value changes what it does. A failure raises :class:`GitFailed` with
    git's message, the remote's address redacted.
    """
    command = [
        "git",
        "-c",
        "core.hooksPath=/dev/null",
        "-c",
        "commit.gpgSign=false",
        "-c",
        "tag.gpgSign=false",
        *args,
    ]
    try:
        proc = subprocess.run(command, cwd=cwd, env=git_env(), capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise GitFailed("git is not installed or not on PATH") from exc
    if proc.returncode != 0:
        message = redact((proc.stderr or proc.stdout).strip(), remote)
        raise GitFailed(f"git {args[0]} failed with exit code {proc.returncode}: {message}")
    return proc.stdout


def tree_files(tree: Path) -> list[str]:
    """The POSIX path of each file under `tree`, sorted. Refuses a symlink, a special file and a `.git` entry."""
    files: list[str] = []
    problems: list[str] = []
    for folder, dirnames, filenames in os.walk(tree, followlinks=False):
        here = Path(folder)
        for name in sorted(dirnames + filenames):
            path = here / name
            relative = path.relative_to(tree).as_posix()
            if name == ".git":
                problems.append(f"{relative}: a .git entry; the tree must not be a repository")
            elif path.is_symlink():
                problems.append(f"{relative}: a symlink; the tree holds plain files and folders only")
            elif name in filenames and not path.is_file():
                problems.append(f"{relative}: not a regular file")
            elif name in filenames:
                files.append(relative)
        dirnames[:] = [d for d in dirnames if d != ".git" and not (here / d).is_symlink()]
    if problems:
        raise _common.ValidationFailed(f"--tree {tree} holds entries that cannot be published", errors=problems)
    return sorted(files)


def tree_version(tree: Path) -> str:
    """The `version` of the tree's `.claude-plugin/plugin.json`."""
    plugin = tree / ".claude-plugin" / "plugin.json"
    try:
        data = json.loads(plugin.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise _common.ValidationFailed(f"cannot read {plugin}: {exc}") from exc
    version = data.get("version") if isinstance(data, dict) else None
    if not isinstance(version, str) or not version:
        raise _common.ValidationFailed(f"{plugin} has no version")
    return version


def commit_message(tag: str, source_commit: str) -> str:
    """The message of the release commit: where the tree comes from, and how to rebuild it."""
    return (
        f"release: {tag}\n"
        "\n"
        f"Generated from {SOURCE_REPOSITORY} at tag {tag},\n"
        f"commit {source_commit}.\n"
        "\n"
        "The release workflow generates this tree and replaces it whole on each\n"
        "release. Do not edit it by hand. To rebuild it, check out the tag\n"
        f"{tag} of https://github.com/{SOURCE_REPOSITORY} and run:\n"
        "\n"
        "    python3 dev/build_skills.py --dist DIR\n"
        "\n"
        "The tree is byte-reproducible, so DIR equals this commit's tree.\n"
    )


def copy_tree(tree: Path, files: Sequence[str], work: Path) -> None:
    """Copy each file of `tree` into the work tree `work`, keeping its executable bit."""
    for relative in files:
        target = work / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tree / relative, target, follow_symlinks=False)
        target.chmod(0o755 if (tree / relative).stat().st_mode & 0o111 else 0o644)


def _remote_has(work: Path, remote: str, ref: str) -> bool:
    return bool(git(["ls-remote", "origin", ref], cwd=work, remote=remote).strip())


def _changes(work: Path, remote: str, old: str, new: str) -> list[str]:
    lines = git(["diff-tree", "-r", "--name-status", old, new], cwd=work, remote=remote).splitlines()
    listed = [line.replace("\t", " ") for line in lines[:MAX_LISTED_CHANGES]]
    if len(lines) > MAX_LISTED_CHANGES:
        listed.append(f"... and {len(lines) - MAX_LISTED_CHANGES} more")
    return listed


def build_parser() -> _common.ToolParser:
    parser = _common.ToolParser(prog="publish_dist.py", description=INFO.summary)
    parser.add_argument("--tree", required=True, metavar="DIR", help="the distribution tree (build_skills.py --dist)")
    parser.add_argument(
        "--remote",
        default=DEFAULT_REMOTE,
        metavar="URL",
        help=f"the git remote to publish to (default: the distribution repository {REPOSITORY} over HTTPS)",
    )
    parser.add_argument("--tag", required=True, metavar="TAG", help="the release tag, vX.Y.Z")
    parser.add_argument(
        "--source-commit", required=True, metavar="SHA", help="the source repository's commit the tree was built from"
    )
    parser.add_argument(
        "--branch", default=DEFAULT_BRANCH, help=f"the branch to publish to (default: {DEFAULT_BRANCH})"
    )
    parser.add_argument("--dry-run", action="store_true", help="do everything except the push")
    return parser


def _check_inputs(tree: Path, tag: str, source_commit: str, branch: str) -> None:
    if not (tree / "skills").is_dir():
        raise _common.UsageError(f"--tree {tree} has no skills/ folder; build it with build_skills.py --dist")
    if not (tree / ".claude-plugin" / "plugin.json").is_file():
        raise _common.UsageError(
            f"--tree {tree} has no .claude-plugin/plugin.json; build it with build_skills.py --dist"
        )
    match = _TAG.match(tag)
    if match is None:
        raise _common.UsageError(f"--tag {tag!r} is not a release tag of the form vX.Y.Z")
    if not _SHA.match(source_commit):
        raise _common.UsageError(f"--source-commit {source_commit!r} is not a lowercase hexadecimal commit id")
    if not _BRANCH.match(branch) or ".." in branch or branch.endswith((".", "/", ".lock")):
        raise _common.UsageError(f"--branch {branch!r} is not a plain branch name")
    version = tree_version(tree)
    if version != match.group(1):
        raise _common.ValidationFailed(
            f"the tree is version {version}, but the tag is {tag}; a tree is never published under another tag"
        )


def handler(argv: Sequence[str]) -> _common.Result:
    args = build_parser().parse_args(list(argv))
    tree = Path(args.tree).expanduser().resolve()
    tag: str = args.tag
    branch: str = args.branch
    remote: str = args.remote
    _check_inputs(tree, tag, args.source_commit, branch)
    files = tree_files(tree)
    data: dict[str, Any] = {"published": False, "commit": "", "tag": tag, "files": len(files), "branch": branch}
    data["dry_run"] = bool(args.dry_run)
    with tempfile.TemporaryDirectory(prefix="publish_dist-") as tmp:
        work = Path(tmp) / "repo"
        # --no-checkout: the work tree starts empty, so the tree copied in below is the whole new content.
        git(["clone", "--quiet", "--no-checkout", "--", remote, str(work)], cwd=Path(tmp), remote=remote)
        git(["read-tree", "--empty"], cwd=work, remote=remote)
        tag_ref = f"refs/tags/{tag}"
        tag_exists = _remote_has(work, remote, tag_ref)
        if tag_exists:
            git(["fetch", "--quiet", "--no-tags", "origin", f"+{tag_ref}:{tag_ref}"], cwd=work, remote=remote)
        if _remote_has(work, remote, f"refs/heads/{branch}"):
            git(["update-ref", f"refs/heads/{branch}", f"refs/remotes/origin/{branch}"], cwd=work, remote=remote)
        git(["symbolic-ref", "HEAD", f"refs/heads/{branch}"], cwd=work, remote=remote)
        copy_tree(tree, files, work)
        # --force: no ignore file (the tree's own, info/exclude or a global one) may drop a file of the tree.
        git(["add", "--all", "--force"], cwd=work, remote=remote)
        new_tree = git(["write-tree"], cwd=work, remote=remote).strip()
        if tag_exists:
            old_tree = git(["rev-parse", f"{tag_ref}^{{tree}}"], cwd=work, remote=remote).strip()
            if old_tree != new_tree:
                raise _common.ValidationFailed(
                    f"tag {tag} is already published with another tree; a published tag never moves",
                    errors=_changes(work, remote, old_tree, new_tree),
                )
            data["commit"] = git(["rev-parse", f"{tag_ref}^{{commit}}"], cwd=work, remote=remote).strip()
            return _common.Result(data=data, summary=f"publish_dist: tag {tag} is already published; nothing changed")
        message = Path(tmp) / "message.txt"
        message.write_text(commit_message(tag, args.source_commit), encoding="utf-8")
        git(["commit", "--quiet", "--allow-empty", "--no-verify", "--file", str(message)], cwd=work, remote=remote)
        git(["tag", "--annotate", tag, "--message", f"release: {tag}"], cwd=work, remote=remote)
        data["commit"] = git(["rev-parse", "HEAD"], cwd=work, remote=remote).strip()
        if args.dry_run:
            return _common.Result(
                data=data,
                summary=f"publish_dist: dry run: committed {len(files)} files and tagged {tag} on {branch}; "
                "pushed nothing",
            )
        git(
            ["push", "--atomic", "--quiet", "--no-verify", "origin", f"refs/heads/{branch}", tag_ref],
            cwd=work,
            remote=remote,
        )
    data["published"] = True
    return _common.Result(
        data=data, summary=f"publish_dist: published {len(files)} files as {tag} on {branch} ({data['commit']})"
    )


if __name__ == "__main__":
    raise SystemExit(_common.run_tool(INFO, handler, sys.argv[1:]))
