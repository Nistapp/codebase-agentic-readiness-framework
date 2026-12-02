# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""Render a greenfield template for an existing repository: fill its slots from the owner's values.

    render_template.py TEMPLATE [--set NAME=VALUE ...] [--out PATH --target REPO]

A template is a file of ``greenfield/templates/`` that holds slot tokens, such as ``<check_command>``.
``dev/build_templates.py`` writes it from a page of the framework, and the greenfield scaffolder fills it for a new
project. This tool fills it for the implement recipe, so an agent copies the text and never rewrites it.

Each ``--set NAME=VALUE`` fills the slot ``<NAME>``. The tool fills ``<framework_version>`` itself, with the release
of these tools (``progress.FRAMEWORK_RELEASE``, which release-please writes). Without ``--out`` the rendered text is
``data.text`` in the envelope. With ``--out PATH --target REPO`` the tool writes the text to ``PATH``, a new file,
and refuses a path inside the target repository (ADR 0004): the recipe renders into the workspace, the folder of the
audit report, and the agent copies the file into the target.

The template is read from ``scripts/templates/<path>.tmpl`` in the implement skill bundle (``build_skills.py``
carries it there) and from ``greenfield/templates/<path>`` in a framework checkout.

Failure behaviour: exit 1 for bad usage: an unknown template, a malformed ``--set``, an unknown or repeated slot
name, an empty value or one that holds a slot token, ``--out`` without ``--target``, an ``--out`` path inside the
target or one that exists. Exit 2 when a slot is left unfilled: ``data.errors`` names each one, and nothing is
written.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Sequence

import _audit_tools_path  # noqa: F401  (puts audit/tools on sys.path in a checkout)
import _common
import progress

INFO = _common.ToolInfo(
    name="render_template",
    summary="Fill the slots of a greenfield template, such as the communication rules, with the owner's values.",
    synopsis=("render_template.py TEMPLATE [--set NAME=VALUE ...] [--out PATH --target REPO]",),
    writes="With --out PATH --target REPO: the new file PATH, outside REPO. Without --out: nothing.",
)

TOOLS_DIR = Path(__file__).resolve().parent
RECIPES = TOOLS_DIR.parent
FRAMEWORK_ROOT = RECIPES.parent

#: Each template's name and its path below the template folder.
TEMPLATES = {"communication-rules": "docs/COMMUNICATION_RULES.md"}

#: The bundle's copy of a template carries this suffix (`build_skills.TEMPLATE_SUFFIX`).
BUNDLE_SUFFIX = ".tmpl"
BUNDLE_TEMPLATES = RECIPES / "templates"
CHECKOUT_TEMPLATES = FRAMEWORK_ROOT / "greenfield" / "templates"

#: The slot form `dev/build_templates.py` accepts: lower case, one underscore or more.
SLOT_NAME = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)+")
SLOT_TOKEN = re.compile(r"<[a-z][a-z0-9]*(?:_[a-z0-9]+)+>")

#: The slots the tool fills itself, and with what.
TOOL_SLOTS = {"framework_version": progress.FRAMEWORK_RELEASE}


def template_path(name: str) -> Path:
    """The file of template `name`: the bundle's copy when it exists, else the checkout's."""
    if name not in TEMPLATES:
        raise _common.UsageError(f"no template {name!r}; the templates are {', '.join(sorted(TEMPLATES))}")
    relative = TEMPLATES[name]
    bundled = BUNDLE_TEMPLATES / f"{relative}{BUNDLE_SUFFIX}"
    path = bundled if bundled.is_file() else CHECKOUT_TEMPLATES / relative
    if not path.is_file():
        raise _common.UsageError(f"the template {name!r} is missing: neither {bundled} nor {path} exists")
    return path


def slots_of(text: str) -> list[str]:
    """The slot names `text` holds, in the order of their first use."""
    return list(dict.fromkeys(token[1:-1] for token in SLOT_TOKEN.findall(text)))


def parse_values(pairs: Sequence[str], known: Sequence[str]) -> dict[str, str]:
    """The `--set NAME=VALUE` pairs as a dict. Each name must be a slot of the template that the owner fills."""
    values: dict[str, str] = {}
    for pair in pairs:
        name, equals, value = pair.partition("=")
        if not equals or not SLOT_NAME.fullmatch(name):
            raise _common.UsageError(f"--set {pair!r} is not NAME=VALUE with a slot name such as check_command")
        if name in TOOL_SLOTS:
            raise _common.UsageError(f"--set {name}: the tool fills <{name}> itself")
        if name not in known:
            choices = ", ".join(slot for slot in known if slot not in TOOL_SLOTS) or "none"
            raise _common.UsageError(f"--set {name}: the template has no slot <{name}>; its slots are {choices}")
        if name in values:
            raise _common.UsageError(f"--set {name} is given twice")
        if not value.strip():
            raise _common.UsageError(f"--set {name}: the value is empty")
        token = SLOT_TOKEN.search(value)
        if token:
            raise _common.UsageError(f"--set {name}: the value holds the slot token {token.group(0)}")
        values[name] = value
    return values


def fill(text: str, values: dict[str, str]) -> str:
    """`text` with each slot in `values` (and each slot the tool fills) replaced, in one pass."""
    every = {**values, **TOOL_SLOTS}
    return SLOT_TOKEN.sub(lambda match: every.get(match.group(0)[1:-1], match.group(0)), text)


def out_path(out: str, target_arg: str | None) -> Path:
    """The `--out` file, resolved: a new file whose folder exists, outside the target."""
    if target_arg is None:
        raise _common.UsageError("--out needs --target: the tool refuses to write inside the target repository")
    target = _common.resolve_target(target_arg)
    try:
        resolved = Path(out).expanduser().resolve()
    except (OSError, RuntimeError):
        raise _common.PathNotAllowed(f"cannot resolve --out {out}") from None
    if _common.is_within(target, resolved):
        raise _common.PathNotAllowed(
            f"refusing to write inside the target: {resolved}",
            hint="render into the workspace, the folder of the audit report, then copy the file into the target",
        )
    if not resolved.parent.is_dir():
        raise _common.UsageError(f"the folder of --out does not exist: {resolved.parent}")
    return resolved


def build_parser() -> _common.ToolParser:
    parser = _common.ToolParser(prog="render_template.py", description=INFO.summary)
    parser.add_argument("template", help=f"the template to render: {', '.join(sorted(TEMPLATES))}")
    parser.add_argument(
        "--set", dest="values", action="append", default=[], metavar="NAME=VALUE", help="fill <NAME> (repeatable)"
    )
    parser.add_argument("--out", metavar="PATH", help="write the text to this new file, outside --target")
    parser.add_argument("--target", metavar="REPO", help="the target repository (needed with --out)")
    return parser


def handler(argv: Sequence[str]) -> _common.Result:
    args = build_parser().parse_args(list(argv))
    path = template_path(args.template)
    text = path.read_text(encoding="utf-8")
    slots = slots_of(text)
    values = parse_values(args.values, slots)
    destination = out_path(args.out, args.target) if args.out is not None else None
    rendered = fill(text, values)
    leftover = slots_of(rendered)
    if leftover:
        raise _common.ValidationFailed(
            f"{len(leftover)} slots of {args.template} are not filled; give each with --set",
            errors=[f"<{slot}>: missing --set {slot}=VALUE" for slot in leftover],
        )
    data: dict[str, object] = {
        "template": args.template,
        "source": path.as_posix(),
        "framework_version": TOOL_SLOTS["framework_version"],
        "filled": sorted(values),
    }
    if destination is None:
        data["text"] = rendered
        return _common.Result(data=data, summary=f"render_template: rendered {args.template} into data.text")
    _common.create_file(destination, rendered)
    data["out"] = str(destination)
    return _common.Result(data=data, summary=f"render_template: wrote {args.template} to {destination}")


if __name__ == "__main__":
    raise SystemExit(_common.run_tool(INFO, handler, sys.argv[1:]))
