# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""Put a "Which file do I need?" guide on top of a release's notes.

    release_notes.py --tag TAG < NOTES > NOTES_WITH_GUIDE

release-please writes each release's notes (the changelog entry) before ``.github/workflows/release.yml`` attaches
the files. The release job then reads the notes, runs this script, and writes the result back. The guide says, for
each kind of reader, which of the release files to take, and that most readers need none of them: one command
installs the skills from the distribution repository.

The guide starts with :data:`MARKER`. Notes that already hold it come back unchanged, so a re-run of the release
workflow adds no second guide. The repository names come from ``dev/skill-bundles.json`` (through
``build_skills.DISTRIBUTION``), so they are written once. Exit 0 on success, 1 for a tag that is not ``vX.Y.Z``.
Standard library only.
"""

from __future__ import annotations

import argparse
import re
import sys
from typing import Sequence

import build_skills

#: The first line of the guide. Notes that hold it already have the guide.
MARKER = "<!-- release-file-guide -->"
_TAG = re.compile(r"^v\d+\.\d+\.\d+\Z")


def guide(tag: str) -> str:
    """The guide for release `tag`, ending in a rule that sets it apart from the changelog entry below it."""
    dist = build_skills.DISTRIBUTION
    source = dist["source_repository"]
    install = f"https://github.com/{source}/blob/{tag}/docs/how-to/install-the-skills.md"
    archive = build_skills.archive_name(tag)
    audit_archive = build_skills.skill_archive_name(build_skills.BUNDLE_NAME, tag)
    implement_archive = build_skills.skill_archive_name(build_skills.IMPLEMENT_BUNDLE_NAME, tag)
    return (
        f"{MARKER}\n"
        "## Which file do I need?\n"
        "\n"
        "Most people need none of these files. To use the skills in an AI coding tool, install them with one "
        f"command, for example `claude plugin install {dist['plugin_name']} --marketplace {dist['repository']}`. "
        f"The command for each tool is in [Install the skills]({install}).\n"
        "\n"
        "| You want to | Take |\n"
        "| --- | --- |\n"
        f"| Upload a skill in claude.ai (one skill at a time) | `{audit_archive}` and `{implement_archive}` |\n"
        f"| Install both skills offline, or check them before you install | `{archive}` and `SHA256SUMS` |\n"
        "| Run the audit engine on its own, for example in CI | `audit.pyz` |\n"
        "| Check that a download is not damaged | `SHA256SUMS` |\n"
        f"| Check that a file was built by this repository's release workflow | `{tag}.sigstore.json` |\n"
        "| Read the source code | Source code (zip or tar.gz), which GitHub adds to every release |\n"
        "\n"
        "---\n"
        "\n"
    )


def with_guide(notes: str, tag: str) -> str:
    """`notes` with the guide for `tag` on top; `notes` unchanged when they already hold the guide."""
    if MARKER in notes:
        return notes
    return guide(tag) + notes.lstrip("\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="release_notes.py", description=__doc__.splitlines()[0])
    parser.add_argument("--tag", required=True, help="the release tag, vX.Y.Z")
    args = parser.parse_args(argv)
    if not _TAG.match(args.tag):
        print(f"release_notes: --tag {args.tag!r} is not vX.Y.Z", file=sys.stderr)
        return 1
    sys.stdout.write(with_guide(sys.stdin.read(), args.tag))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
