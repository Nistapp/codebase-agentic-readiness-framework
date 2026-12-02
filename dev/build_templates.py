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

A job's ``write`` says how the target is written. ``whole`` writes the whole file from every portable part, in
order. ``regions`` writes only into the generated regions of a hand-kept target and leaves the rest alone:

- A source part may carry a name: ``<!-- portable:start form-rules -->``. A name is lower-case words joined by
  hyphens, and a source uses each name once. The end marker may repeat the name.
- The target holds each region between ``<!-- generated:start <name> -->`` and ``<!-- generated:end <name> -->``,
  each marker on its own line. The generator replaces the text between them with a blank line, the region text and
  a blank line.
- The job's ``regions`` list names each region, the source ``parts`` that feed it (joined by one blank line), and
  an optional ``renumber`` map, such as ``{"5.1": "3.1"}``, that turns the source's item numbers ``5.1.N`` into the
  target's ``3.1.N``. The ``slots`` and ``drops`` apply across the regions; each ``local`` string must occur in one.

A regions job fails when a region marker is missing or unbalanced in the target, when a named part is missing in
the source, and when a name is used twice.

The template is never edited by hand: edit the source and run ``make update-templates``. ``make check`` runs
``--check``, so a source change that leaves a template stale fails the gate, in CI too. The template carries no
"generated" notice, because a target owner edits their own copy.

Exit 1 when a template is stale. Exit 2 when a job, its source or a regions target is malformed: a missing or
unbalanced marker, a mapped string the source no longer holds, a bad slot token, a name used twice. Messages go to stderr. Standard library only.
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
WRITE_MODES = ("whole", "regions")
SLOT_TOKEN = re.compile(r"<[a-z][a-z0-9]*(?:_[a-z0-9]+)+>")
JOB_KEYS = frozenset({"about", "source", "target", "write", "slots", "drops", "append", "regions"})
SLOT_KEYS = frozenset({"local", "slot"})
DROP_KEYS = frozenset({"local", "reason"})
REGION_KEYS = frozenset({"region", "parts", "renumber"})
PART_NAME = r"[a-z0-9]+(?:-[a-z0-9]+)*"
PORTABLE_MARKER = re.compile(rf"<!-- portable:(start|end)(?: ({PART_NAME}))? -->")
GENERATED_MARKER = re.compile(rf"<!-- generated:(start|end) ({PART_NAME}) -->")
SECTION_NUMBER = re.compile(r"\d+(?:\.\d+)*")


class SourceError(Exception):
    """A job file, its source page or its map is malformed."""


@dataclass(frozen=True)
class Replacement:
    """One map entry: the ``local`` string and what replaces it (a slot token, or nothing for a drop)."""

    local: str
    replace_with: str


@dataclass(frozen=True)
class Region:
    """One generated region of a ``regions`` job: its name, the source parts that feed it, and its renumbering."""

    name: str
    parts: tuple[str, ...]
    renumber: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Part:
    """One portable part of a source page; ``name`` is ``None`` for an unnamed part."""

    name: str | None
    text: str


@dataclass(frozen=True)
class Job:
    """One source page, one target template and the map between them."""

    name: str
    source: Path
    target: Path
    write: str
    replacements: tuple[Replacement, ...]
    append: tuple[str, ...] = ()
    regions: tuple[Region, ...] = ()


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
        regions=parse_regions(name, job, write),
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


def _region_name(value: Any, where: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(PART_NAME, value):
        raise SourceError(f"{where}: {value!r} must be lower-case words joined by hyphens, such as form-rules")
    return value


def _renumber(value: Any, where: str) -> tuple[tuple[str, str], ...]:
    if not isinstance(value, dict) or not value:
        raise SourceError(f'{where}: `renumber` must be a non-empty object, such as {{"5.1": "3.1"}}')
    pairs = []
    for old, new in value.items():
        if not SECTION_NUMBER.fullmatch(old) or not isinstance(new, str) or not SECTION_NUMBER.fullmatch(new):
            raise SourceError(f"{where}: `renumber` maps a section number to a section number, not {old!r}: {new!r}")
        pairs.append((old, new))
    return tuple(pairs)


def parse_regions(name: str, job: dict[str, Any], write: str) -> tuple[Region, ...]:
    """The ``regions`` list of a ``regions`` job; any other job must not have one."""
    if write != "regions":
        if "regions" in job:
            raise SourceError(f"{name}: `regions` needs `write` to be 'regions', not {write!r}")
        return ()
    raw_regions = _entries(job, "regions", name)
    if not raw_regions:
        raise SourceError(f"{name}: a regions job needs a non-empty `regions` list")
    regions: list[Region] = []
    for index, raw in enumerate(raw_regions):
        where = f"{name}: regions[{index}]"
        entry = _object(raw, REGION_KEYS, where)
        region = _region_name(entry.get("region"), f"{where}: `region`")
        if any(seen.name == region for seen in regions):
            raise SourceError(f"{where}: the region name {region!r} is used twice")
        parts = entry.get("parts")
        if not isinstance(parts, list) or not parts:
            raise SourceError(f"{where}: `parts` must be a non-empty list of part names")
        names = tuple(_region_name(part, f"{where}: `parts`") for part in parts)
        renumber = _renumber(entry["renumber"], where) if "renumber" in entry else ()
        regions.append(Region(region, names, renumber))
    return tuple(regions)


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


def portable_parts(text: str, source: str) -> list[Part]:
    """Every part of ``text`` between the portable markers, in order, each without its outer blank lines."""
    parts: list[Part] = []
    open_line = 0
    open_name: str | None = None
    named: dict[str, int] = {}
    lines = text.splitlines(keepends=True)
    for number, line in enumerate(lines, 1):
        marker = PORTABLE_MARKER.fullmatch(line.strip())
        if marker is None:
            if "<!-- portable:" in line:
                raise SourceError(
                    f"{source}:{number}: a portable marker must stand alone on its line, as "
                    f"{START} or <!-- portable:start <name> -->"
                )
            continue
        kind, name = marker.group(1), marker.group(2)
        if kind == "start":
            if open_line:
                raise SourceError(f"{source}:{number}: {START} inside the region opened on line {open_line}")
            if name is not None:
                if name in named:
                    raise SourceError(
                        f"{source}:{number}: the portable part name {name!r} is used twice (first on line {named[name]})"
                    )
                named[name] = number
            open_line, open_name = number, name
            continue
        if not open_line:
            raise SourceError(f"{source}:{number}: {END} with no open region")
        if name is not None and name != open_name:
            raise SourceError(
                f"{source}:{number}: the end marker names {name!r}; line {open_line} opened {open_name!r}"
            )
        region = "".join(lines[open_line : number - 1]).strip("\n")
        if not region.strip():
            raise SourceError(f"{source}:{open_line}: the portable region is empty")
        parts.append(Part(open_name, region))
        open_line, open_name = 0, None
    if open_line:
        raise SourceError(f"{source}:{open_line}: {START} is never closed")
    if not parts:
        raise SourceError(f"{source}: no {START} marker")
    return parts


def extract_portable(text: str, source: str) -> str:
    """Every portable part of ``text``, named or not, joined by one blank line, ending in one newline."""
    return "\n\n".join(part.text for part in portable_parts(text, source)) + "\n"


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
    if job.write == "regions":
        return render_regions(job, root)
    source_text = (root / job.source).read_text(encoding="utf-8")
    portable = extract_portable(source_text, str(job.source))
    leftover = sorted({token for token in SLOT_TOKEN.findall(portable)})
    if leftover:
        raise SourceError(f"{job.source}: the portable text already holds the slot token {leftover[0]}")
    text = apply_map(portable, job.replacements, str(job.source))
    if job.append:
        text += "\n" + "\n".join(job.append) + "\n"
    return text


# --- Writing generated regions (write: regions) -----------------------------------------------------------


def renumber(text: str, pairs: Sequence[tuple[str, str]], where: str) -> str:
    """``text`` with each item number ``old.N`` turned into ``new.N``; a pair that matches nothing is an error."""
    for old, new in pairs:
        pattern = re.compile(rf"(?<![\d.]){re.escape(old)}\.(?=\d)")
        text, count = pattern.subn(f"{new}.", text)
        if not count:
            raise SourceError(f"{where}: `renumber` {old!r} matches no item number {old}.N in the region text")
    return text


def region_texts(job: Job, source_text: str) -> dict[str, str]:
    """The text of each region of ``job``: its named source parts, with the map and the renumbering applied."""
    source = str(job.source)
    named = {part.name: part.text for part in portable_parts(source_text, source) if part.name is not None}
    texts: dict[str, str] = {}
    for region in job.regions:
        missing = [part for part in region.parts if part not in named]
        if missing:
            raise SourceError(
                f"{source}: no portable part named {missing[0]!r} (region {region.name!r} of {job.name}); "
                f"mark it with <!-- portable:start {missing[0]} -->"
            )
        text = "\n\n".join(named[part] for part in region.parts) + "\n"
        leftover = sorted(set(SLOT_TOKEN.findall(text)))
        if leftover:
            raise SourceError(f"{source}: the portable text already holds the slot token {leftover[0]}")
        texts[region.name] = text
    for entry in job.replacements:
        if not any(entry.local in text for text in texts.values()):
            raise SourceError(
                f"{source}: the mapped string {entry.local!r} is not in the text of any region; "
                "update the map in dev/portable/ to match the source"
            )
        texts = {name: text.replace(entry.local, entry.replace_with) for name, text in texts.items()}
    where = f"{job.name}: region"
    return {
        region.name: renumber(texts[region.name], region.renumber, f"{where} {region.name!r}") for region in job.regions
    }


def _region_spans(lines: Sequence[str], target: str) -> dict[str, tuple[int, int]]:
    """The line indexes of each generated region's start and end marker in ``lines``."""
    spans: dict[str, tuple[int, int]] = {}
    open_index = -1
    open_name = ""
    for index, line in enumerate(lines):
        marker = GENERATED_MARKER.fullmatch(line.strip())
        if marker is None:
            if "<!-- generated:" in line:
                raise SourceError(
                    f"{target}:{index + 1}: a generated-region marker must stand alone on its line, as "
                    "<!-- generated:start <name> -->"
                )
            continue
        kind, name = marker.group(1), marker.group(2)
        if kind == "start":
            if open_index >= 0:
                raise SourceError(
                    f"{target}:{index + 1}: a region starts inside the one opened on line {open_index + 1}"
                )
            if name in spans:
                raise SourceError(f"{target}:{index + 1}: the region name {name!r} is used twice")
            open_index, open_name = index, name
        elif open_index < 0 or name != open_name:
            raise SourceError(f"{target}:{index + 1}: <!-- generated:end {name} --> has no open region of that name")
        else:
            spans[name] = (open_index, index)
            open_index = -1
    if open_index >= 0:
        raise SourceError(f"{target}:{open_index + 1}: the region {open_name!r} is never closed")
    return spans


def fill_regions(text: str, texts: dict[str, str], target: str) -> str:
    """``text`` with the body of each generated region replaced by its new text; the rest stays as it is."""
    lines = text.splitlines(keepends=True)
    spans = _region_spans(lines, target)
    for name in texts:
        if name not in spans:
            raise SourceError(f"{target}: no <!-- generated:start {name} --> marker for the region {name!r}")
    for name in spans:
        if name not in texts:
            raise SourceError(f"{target}: the region {name!r} has no entry in the job's `regions`")
    out: list[str] = []
    cursor = 0
    for name, (start, end) in sorted(spans.items(), key=lambda item: item[1]):
        out.extend(lines[cursor : start + 1])
        out.extend(["\n", texts[name], "\n"])
        cursor = end
    out.extend(lines[cursor:])
    return "".join(out)


def render_regions(job: Job, root: Path) -> str:
    """The target text of a ``regions`` job: the hand-kept target with each generated region rewritten."""
    if not (root / job.target).is_file():
        raise SourceError(f"{job.name}: the target {job.target} of a regions job must exist; it is kept by hand")
    texts = region_texts(job, (root / job.source).read_text(encoding="utf-8"))
    return fill_regions((root / job.target).read_text(encoding="utf-8"), texts, str(job.target))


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
