# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""Build the target templates from the portable parts of this repository's pages, or check that they are current.

    build_templates.py --check   exit 1 when a template differs from what its source gives (``make templates-check``)
    build_templates.py --write   rewrite every template in place (``make update-templates``)

Each JSON file in ``dev/portable/`` is one job. A job names a ``source`` page of this repository, a ``target``
template and a map. The generator takes the parts of the source between ``<!-- portable:start -->`` and
``<!-- portable:end -->``, joins them with one blank line, and applies the map:

- ``slots``: each entry replaces a ``local`` string (a fact true only here, such as ``make check``) with a ``slot``
  token (such as ``<check_command>``). A tool fills the slots for a new project: the greenfield scaffolder,
  ``greenfield/bootstrap/bootstrap.py``, with its fixed stack values.
- ``drops``: each entry removes a ``local`` string (such as a table row that only makes sense here), and says why.

- ``append`` (optional): lines of fixed text that close the template, after one blank line. A line may hold a slot
  token, such as the framework version in the source stamp. Use it for text a target needs and the source page has
  no place for, such as the "Local rules" section a target owner fills.

A slot token is an angle-bracket name with at least one underscore, such as ``<glossary_links>``. A hyphen-only
name such as ``<glossary-links>`` is a valid HTML tag name, so the Markdown lint reads it as inline HTML.

A job's ``write`` says how the target is written. ``whole`` writes the whole file. Another way, such as writing
only into generated regions of a hand-kept template, is a later extension; today it fails as an unknown value.

The template is never edited by hand: edit the source and run ``make update-templates``. ``make check`` runs
``--check``, so a source change that leaves a template stale fails the gate, in CI too. The template carries no
"generated" notice, because a target owner edits their own copy.

Exit 1 when a template is stale. Exit 2 when a job or its source is malformed: a missing or unbalanced marker, a
mapped string the source no longer holds, a bad slot token. Messages go to stderr. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

ROOT = Path(__file__).resolve().parent.parent
JOBS_DIR = Path("dev/portable")
START = "<!-- portable:start -->"
END = "<!-- portable:end -->"
WRITE_MODES = ("whole",)
SLOT_TOKEN = re.compile(r"<[a-z][a-z0-9]*(?:_[a-z0-9]+)+>")
JOB_KEYS = frozenset({"about", "source", "target", "write", "slots", "drops", "append"})
SLOT_KEYS = frozenset({"local", "slot"})
DROP_KEYS = frozenset({"local", "reason"})


class SourceError(Exception):
    """A job file, its source page or its map is malformed."""


@dataclass(frozen=True)
class Replacement:
    """One map entry: the ``local`` string and what replaces it (a slot token, or nothing for a drop)."""

    local: str
    replace_with: str


@dataclass(frozen=True)
class Job:
    """One source page, one target template and the map between them."""

    name: str
    source: Path
    target: Path
    write: str
    replacements: tuple[Replacement, ...]
    append: tuple[str, ...] = ()


# --- Reading the jobs -----------------------------------------------------------------------------------------


def _text_field(entry: dict[str, Any], key: str, where: str) -> str:
    value = entry.get(key)
    if not isinstance(value, str) or not value:
        raise SourceError(f"{where}: `{key}` must be a non-empty string")
    return value


def _object(value: Any, keys: frozenset[str], where: str) -> dict[str, Any]:
    """``value`` as an object whose keys are all in ``keys``; a typo in a key fails instead of being ignored."""
    if not isinstance(value, dict):
        raise SourceError(f"{where} must be an object")
    unknown = sorted(set(value) - keys)
    if unknown:
        raise SourceError(f"{where}: unknown key {unknown[0]!r}; known: {', '.join(sorted(keys))}")
    return value


def _entries(data: dict[str, Any], key: str, where: str) -> list[Any]:
    value = data.get(key, [])
    if not isinstance(value, list):
        raise SourceError(f"{where}: `{key}` must be a list")
    return value


def parse_job(name: str, data: Any) -> Job:
    """The job in one map file's parsed JSON; ``name`` is the file name, for messages."""
    job = _object(data, JOB_KEYS, f"{name}: the top level")
    write = _text_field(job, "write", name)
    if write not in WRITE_MODES:
        raise SourceError(f"{name}: `write` is {write!r}; known: {', '.join(WRITE_MODES)}")
    replacements: list[Replacement] = []
    for index, raw in enumerate(_entries(job, "slots", name)):
        where = f"{name}: slots[{index}]"
        entry = _object(raw, SLOT_KEYS, where)
        slot = _text_field(entry, "slot", where)
        if not SLOT_TOKEN.fullmatch(slot):
            raise SourceError(f"{where}: slot {slot!r} must look like <word_word> (lower case, one underscore or more)")
        replacements.append(Replacement(_text_field(entry, "local", where), slot))
    for index, raw in enumerate(_entries(job, "drops", name)):
        where = f"{name}: drops[{index}]"
        entry = _object(raw, DROP_KEYS, where)
        _text_field(entry, "reason", where)
        replacements.append(Replacement(_text_field(entry, "local", where), ""))
    return Job(
        name=name,
        source=Path(_text_field(job, "source", name)),
        target=Path(_text_field(job, "target", name)),
        write=write,
        replacements=tuple(replacements),
        append=_appended_lines(job, name),
    )


def _appended_lines(job: dict[str, Any], name: str) -> tuple[str, ...]:
    """The job's optional ``append`` lines: a list of strings, each one line, with at least one that is not blank."""
    lines = _entries(job, "append", name)
    for index, line in enumerate(lines):
        if not isinstance(line, str) or "\n" in line:
            raise SourceError(f"{name}: append[{index}] must be a string of one line")
        for token in re.findall(r"<[^<>\s]+>", line):
            if not SLOT_TOKEN.fullmatch(token) and not token.startswith("<!"):
                raise SourceError(f"{name}: append[{index}]: {token} must look like <word_word> to be a slot")
    if lines and not any(line.strip() for line in lines):
        raise SourceError(f"{name}: `append` holds only blank lines")
    return tuple(lines)


def load_jobs(root: Path) -> list[Job]:
    """Every job in ``dev/portable/``, in file-name order."""
    folder = root / JOBS_DIR
    files = sorted(folder.glob("*.json"))
    if not files:
        raise SourceError(f"{JOBS_DIR} holds no job file")
    jobs = []
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SourceError(f"{path.name}: not valid JSON: {exc}") from exc
        jobs.append(parse_job(path.name, data))
    return jobs


# --- Building a template --------------------------------------------------------------------------------------


def extract_portable(text: str, source: str) -> str:
    """The parts of ``text`` between the portable markers, joined by one blank line, ending in one newline."""
    parts: list[str] = []
    start_line = 0
    lines = text.splitlines(keepends=True)
    for number, line in enumerate(lines, 1):
        marker = line.strip()
        if marker == START:
            if start_line:
                raise SourceError(f"{source}:{number}: {START} inside the region opened on line {start_line}")
            start_line = number
        elif marker == END:
            if not start_line:
                raise SourceError(f"{source}:{number}: {END} with no open region")
            region = "".join(lines[start_line : number - 1]).strip("\n")
            if not region.strip():
                raise SourceError(f"{source}:{start_line}: the portable region is empty")
            parts.append(region)
            start_line = 0
        elif START in line or END in line:
            raise SourceError(f"{source}:{number}: a portable marker must stand alone on its line")
    if start_line:
        raise SourceError(f"{source}:{start_line}: {START} is never closed")
    if not parts:
        raise SourceError(f"{source}: no {START} marker")
    return "\n\n".join(parts) + "\n"


def apply_map(text: str, replacements: Sequence[Replacement], source: str) -> str:
    """``text`` with every map entry applied in order; a ``local`` string absent from the text is an error."""
    for entry in replacements:
        if entry.local not in text:
            raise SourceError(
                f"{source}: the mapped string {entry.local!r} is not in the portable text; "
                "update the map in dev/portable/ to match the source"
            )
        text = text.replace(entry.local, entry.replace_with)
    return text


def render(job: Job, root: Path) -> str:
    """The template text that ``job`` gives."""
    source_text = (root / job.source).read_text(encoding="utf-8")
    portable = extract_portable(source_text, str(job.source))
    leftover = sorted({token for token in SLOT_TOKEN.findall(portable)})
    if leftover:
        raise SourceError(f"{job.source}: the portable text already holds the slot token {leftover[0]}")
    text = apply_map(portable, job.replacements, str(job.source))
    if job.append:
        text += "\n" + "\n".join(job.append) + "\n"
    return text


def render_all(root: Path) -> dict[Path, str]:
    """Every template, keyed by its path relative to ``root``."""
    pages: dict[Path, str] = {}
    for job in load_jobs(root):
        if job.target in pages:
            raise SourceError(f"{job.name}: another job already writes {job.target}")
        pages[job.target] = render(job, root)
    return pages


# --- Entry point --------------------------------------------------------------------------------------------


def main(argv: Sequence[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="exit 1 when a template is stale")
    mode.add_argument("--write", action="store_true", help="rewrite every template in place")
    args = parser.parse_args(argv)
    try:
        pages = render_all(root)
    except (SourceError, OSError, UnicodeDecodeError) as exc:
        print(f"build_templates: {exc}", file=sys.stderr)
        return 2
    stale = [
        path
        for path, text in pages.items()
        if not (root / path).is_file() or (root / path).read_text(encoding="utf-8") != text
    ]
    if args.write:
        for path in stale:
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(pages[path], encoding="utf-8")
            print(f"build_templates: wrote {path}")
        return 0
    for path in stale:
        print(f"build_templates: {path} is stale; run `make update-templates` and commit the result", file=sys.stderr)
    return 1 if stale else 0


if __name__ == "__main__":
    raise SystemExit(main())
