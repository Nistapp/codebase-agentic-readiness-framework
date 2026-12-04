# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""Check the implement recipe's baseline list, ``implement/baseline.json``, against its schema and its playbooks.

    baseline_check.py [--root DIR]      check the list under ``DIR`` (default: this repository)

The baseline list names the practices an implement run applies even when no confirmed finding asks for them
(implement ADR 0009). This check proves that each entry is real:

* the list validates against ``implement/baseline.schema.json``, with the subset validator the tools use;
* no two entries share a ``key`` (each key is one preference, ``baseline.<key>``);
* each ``playbook`` names a file ``implement/playbooks/<playbook>.md``;
* each ``step`` is in that playbook: the text of one of its headings, or the number of a step in its ``## Steps``
  section, such as ``3`` or ``2.4`` for the fourth sub-step of step 2;
* each ``verify`` command holds more than blanks.

Exit codes follow the tool contract in ``audit/tools/README.md``: 0 when the list holds, 1 (``UsageError``) when a
file is missing or is not JSON, or the schema is outside the subset, 2 (``ValidationFailed``) when the list fails a
rule above. Each failure is one line of the envelope's ``errors``. ``make test`` runs it through
``dev/tests/test_baseline_check.py``, so ``make check`` runs it too. Standard library only.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Sequence

REPO = Path(__file__).resolve().parent.parent
AUDIT_TOOLS = REPO / "audit" / "tools"

# `_common` and `_jsonschema_subset` live in audit/tools/, not beside this script.
if str(AUDIT_TOOLS) not in sys.path:
    sys.path.insert(0, str(AUDIT_TOOLS))

import _common  # noqa: E402
import _jsonschema_subset as subset  # noqa: E402

BASELINE = Path("implement") / "baseline.json"
SCHEMA = Path("implement") / "baseline.schema.json"
PLAYBOOKS = Path("implement") / "playbooks"
STEPS_HEADING = "Steps"

INFO = _common.ToolInfo(
    name="baseline_check",
    summary="Check implement/baseline.json against its schema, its playbooks and their steps.",
    synopsis=("baseline_check.py [--root DIR]",),
    writes="nothing",
)

_SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_STEP_NUMBER = re.compile(r"^\d+(\.\d+)*$")
_FENCE = re.compile(r"^\s*(```+|~~~+)")
_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_NUMBERED = re.compile(r"^( *)(\d+)\.\s")


def load_json(path: Path, root: Path) -> Any:
    """The JSON document at `path`, or a `UsageError` that names it relative to `root`."""
    shown = path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise _common.UsageError(f"cannot read {shown}: {exc.strerror or exc}") from exc
    except ValueError as exc:
        raise _common.UsageError(f"{shown} is not JSON: {exc}") from exc


def _unfenced(text: str) -> list[str]:
    """The lines of a Markdown page outside its code fences; a fenced line becomes an empty one."""
    lines: list[str] = []
    fenced = False
    for line in text.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
            lines.append("")
            continue
        lines.append("" if fenced else line)
    return lines


def headings(text: str) -> set[str]:
    """The text of every heading of a Markdown page, outside its code fences."""
    return {match.group(2) for line in _unfenced(text) if (match := _HEADING.match(line))}


def step_numbers(text: str) -> set[str]:
    """Every numbered step in the page's ``## Steps`` section, as ``3`` or, for a nested one, ``2.4``.

    The section runs to the next level-2 heading. A deeper heading inside it, such as a stack's own steps, stays in
    it. A step's place comes from its indent: a numbered item indented more than the one above it is its sub-step.
    """
    numbers: set[str] = set()
    inside = False
    stack: list[tuple[int, str]] = []
    for line in _unfenced(text):
        heading = _HEADING.match(line)
        if heading and len(heading.group(1)) <= 2:
            inside = len(heading.group(1)) == 2 and heading.group(2) == STEPS_HEADING
            stack = []
            continue
        item = _NUMBERED.match(line) if inside else None
        if item is None:
            continue
        indent = len(item.group(1))
        while stack and stack[-1][0] >= indent:
            stack.pop()
        stack.append((indent, item.group(2)))
        numbers.add(".".join(number for _, number in stack))
    return numbers


def _text(entry: dict[str, Any], name: str) -> str | None:
    value = entry.get(name)
    return value if isinstance(value, str) else None


def check_practices(document: Any, playbooks: Path) -> list[str]:
    """The failures of the rules the schema cannot express: unique keys, a real playbook and step, a real command."""
    practices = document.get("practices") if isinstance(document, dict) else None
    if not isinstance(practices, list):
        return []
    failures: list[str] = []
    seen: dict[str, int] = {}
    pages: dict[str, str] = {}
    for index, entry in enumerate(practices):
        if not isinstance(entry, dict):
            continue
        key = _text(entry, "key")
        where = f"/practices/{index}" + (f" ({key})" if key else "")
        if key is not None:
            if key in seen:
                failures.append(f"{where}: the key {key!r} is already used by /practices/{seen[key]}")
            seen.setdefault(key, index)
        verify = _text(entry, "verify")
        if verify is not None and not verify.strip():
            failures.append(f"{where}: the verify command is blank")
        playbook = _text(entry, "playbook")
        if playbook is None or not _SLUG.match(playbook):
            continue
        page = playbooks / f"{playbook}.md"
        if not page.is_file():
            failures.append(f"{where}: no playbook {PLAYBOOKS.as_posix()}/{playbook}.md")
            continue
        step = _text(entry, "step")
        if step is None or not step.strip():
            continue
        if playbook not in pages:
            pages[playbook] = page.read_text(encoding="utf-8")
        text = pages[playbook]
        if _STEP_NUMBER.match(step):
            if step not in step_numbers(text):
                failures.append(f"{where}: the playbook {playbook} has no step {step} in its {STEPS_HEADING} section")
        elif step not in headings(text):
            failures.append(f"{where}: the playbook {playbook} has no heading {step!r}")
    return failures


def check(root: Path) -> tuple[int, list[str]]:
    """The number of practices in the list under `root` and every failure, each as ``<place>: <message>``.

    Raises `UsageError` when a file is missing or is not JSON, or the schema is outside the subset.
    """
    schema = load_json(root / SCHEMA, root)
    lint = subset.lint_schema(schema)
    if lint:
        raise _common.UsageError(f"{SCHEMA.as_posix()} is outside the JSON Schema subset", errors=lint)
    document = load_json(root / BASELINE, root)
    failures = [str(violation) for violation in subset.SubsetValidator(schema).validate(document)]
    failures += check_practices(document, root / PLAYBOOKS)
    practices = document.get("practices") if isinstance(document, dict) else None
    return (len(practices) if isinstance(practices, list) else 0), failures


def build_parser() -> _common.ToolParser:
    parser = _common.ToolParser(prog="baseline_check.py", description=INFO.summary)
    parser.add_argument("--root", default=str(REPO), metavar="DIR", help="the repository root (default: this one)")
    return parser


def handler(argv: Sequence[str]) -> _common.Result:
    args = build_parser().parse_args(list(argv))
    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        raise _common.UsageError(f"--root {args.root!r} is not a directory")
    count, failures = check(root)
    if failures:
        raise _common.ValidationFailed(
            f"{BASELINE.as_posix()} fails {len(failures)} rule(s)",
            errors=failures,
            hint=f"the rules are in {SCHEMA.as_posix()} and dev/baseline_check.py",
        )
    return _common.Result(
        data={"baseline": BASELINE.as_posix(), "practices": count},
        summary=f"baseline_check: {BASELINE.as_posix()} holds {count} practice(s), each with a real playbook step",
    )


if __name__ == "__main__":
    raise SystemExit(_common.run_tool(INFO, handler, sys.argv[1:]))
