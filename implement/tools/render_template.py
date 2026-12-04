# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""Render a greenfield template for an existing repository: fill its slots from the owner's values.

    render_template.py TEMPLATE [--set NAME=VALUE ...] [--drop-section HEADING ...] [--drop-item TEXT ...]
                       [--out PATH --target REPO]

A template is a file of ``greenfield/templates/``. This tool fills it for the implement recipe, so an agent copies
the text and never rewrites it. The templates are the communication rules, which ``dev/build_templates.py`` writes
from a page of the framework, and two hygiene pages of the ``add-repo-hygiene`` playbook: the release-process page
and the pull request template.

Each ``--set NAME=VALUE`` fills the slot ``NAME``. A slot is a token such as ``<check_command>``, or a named piece
of the template's text that holds a value of the greenfield project, such as the command `npm run check` in the
pull request template (:data:`LITERAL_SLOTS`). The tool fills ``<framework_version>`` itself, with the release of
these tools (``progress.FRAMEWORK_RELEASE``, which release-please writes).

A hygiene template keeps only the parts that apply to the repository. ``--drop-section HEADING`` removes the
section under that heading whole, with its subsections, up to the next heading of its level or higher.
``--drop-item TEXT`` removes the one list item whose text starts with ``TEXT``, with its continuation lines. The
tool never rewords: the text that stays is the template's. The communication rules are rendered whole.

Without ``--out`` the rendered text is ``data.text`` in the envelope. With ``--out PATH --target REPO`` the tool
writes the text to ``PATH``, a new file, and refuses a path inside the target repository (ADR 0004): the recipe
renders into the workspace, the folder of the audit report, and the agent copies the file into the target.

The template is read from ``scripts/templates/<path>.tmpl`` in the implement skill bundle (``build_skills.py``
carries it there) and from ``greenfield/templates/<path>`` in a framework checkout.

Failure behaviour: exit 1 for bad usage: an unknown template, a malformed ``--set``, an unknown or repeated slot
name, an empty value or one that holds a slot token (or a backtick, for a slot in a code span), a ``--drop-section``
or ``--drop-item`` that matches no part, more than one part or a part named twice, a drop on a template that is
rendered whole, ``--out`` without ``--target``, an ``--out`` path inside the target or one that exists. Exit 2 when
a slot is left unfilled: ``data.errors`` names each one, and nothing is written.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import _audit_tools_path  # noqa: F401  (puts audit/tools on sys.path in a checkout)
import _common
import progress

INFO = _common.ToolInfo(
    name="render_template",
    summary="Fill a greenfield template's slots with the owner's values and remove whole sections that do not apply.",
    synopsis=(
        "render_template.py TEMPLATE [--set NAME=VALUE ...] [--drop-section HEADING ...] [--drop-item TEXT ...] "
        "[--out PATH --target REPO]",
    ),
    writes="With --out PATH --target REPO: the new file PATH, outside REPO. Without --out: nothing.",
)

TOOLS_DIR = Path(__file__).resolve().parent
RECIPES = TOOLS_DIR.parent
FRAMEWORK_ROOT = RECIPES.parent

#: Each template's name and its path below the template folder.
TEMPLATES = {
    "communication-rules": "docs/COMMUNICATION_RULES.md",
    "release-process": "RELEASE_PROCESS.md",
    "pull-request-template": "github/PULL_REQUEST_TEMPLATE.md",
}

#: The templates rendered whole: no section or item of them may be dropped.
WHOLE_TEMPLATES = frozenset({"communication-rules"})

#: The bundle's copy of a template carries this suffix (`build_skills.TEMPLATE_SUFFIX`).
BUNDLE_SUFFIX = ".tmpl"
BUNDLE_TEMPLATES = RECIPES / "templates"
CHECKOUT_TEMPLATES = FRAMEWORK_ROOT / "greenfield" / "templates"

#: The slot form `dev/build_templates.py` accepts: lower case, one underscore or more.
SLOT_NAME = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)+")
SLOT_TOKEN = re.compile(r"<[a-z][a-z0-9]*(?:_[a-z0-9]+)+>")

#: The slots the tool fills itself, and with what.
TOOL_SLOTS = {"framework_version": progress.FRAMEWORK_RELEASE}


@dataclass(frozen=True)
class Literal:
    """A slot that is a piece of the template's text: a placeholder or a value of the greenfield project.

    With `code_span`, the text stands in backticks in the template, and the owner's value replaces only what is
    between them.
    """

    text: str
    code_span: bool = False

    @property
    def found(self) -> str:
        """The text the tool looks for in the template."""
        return f"`{self.text}`" if self.code_span else self.text

    def written(self, value: str) -> str:
        """What the tool writes in place of :attr:`found`."""
        return f"`{value}`" if self.code_span else value


#: The slots of each hygiene template that are pieces of its text, by the slot name `--set` fills.
LITERAL_SLOTS: dict[str, dict[str, Literal]] = {
    "release-process": {
        "github_owner": Literal("<org>"),
        "repository_name": Literal("<project>"),
        "package_name": Literal("<package-name>"),
    },
    "pull-request-template": {
        "check_command": Literal("npm run check", code_span=True),
        "security_command": Literal("npm run security", code_span=True),
        "style_guide_path": Literal("docs/STYLE_GUIDE.md", code_span=True),
        "adr_policy_path": Literal("docs/ADR_POLICY.md", code_span=True),
        "adr_index_path": Literal("docs/architecture/README.md", code_span=True),
    },
}

HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t]*$")
FENCE = re.compile(r"^[ \t]*(```|~~~)")
LIST_ITEM = re.compile(r"^([ \t]*)(?:[-*+]|\d+[.)])[ \t]+(?:\[[ xX]\][ \t]+)?(.*)$")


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
    """The slot names `text` holds as tokens, in the order of their first use."""
    return list(dict.fromkeys(token[1:-1] for token in SLOT_TOKEN.findall(text)))


def literal_slots_of(text: str, literals: Mapping[str, Literal]) -> list[str]:
    """The names of the slots in `literals` whose text `text` still holds, in the order of `literals`."""
    return [name for name, literal in literals.items() if literal.found in text]


def parse_values(
    pairs: Sequence[str], known: Sequence[str], literals: Mapping[str, Literal] | None = None
) -> dict[str, str]:
    """The `--set NAME=VALUE` pairs as a dict. Each name must be a slot of the template that the owner fills."""
    literals = literals or {}
    placeholders = [literal.found for literal in literals.values() if not literal.code_span]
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
        held = token.group(0) if token else next((text for text in placeholders if text in value), None)
        if held:
            raise _common.UsageError(f"--set {name}: the value holds the slot token {held}")
        if name in literals and literals[name].code_span and "`" in value:
            raise _common.UsageError(f"--set {name}: the value holds a backtick; the template sets it in a code span")
        values[name] = value
    return values


def fill(text: str, values: dict[str, str], literals: Mapping[str, Literal] | None = None) -> str:
    """`text` with each slot in `values` (and each slot the tool fills) replaced, in one pass."""
    every = {**values, **TOOL_SLOTS}
    by_text = {literal.found: name for name, literal in (literals or {}).items()}
    alternatives = [re.escape(found) for found in sorted(by_text, key=len, reverse=True)]
    pattern = re.compile("|".join([*alternatives, SLOT_TOKEN.pattern]))

    def replace(match: re.Match[str]) -> str:
        found = match.group(0)
        if found in by_text:
            name = by_text[found]
            return (literals or {})[name].written(every[name]) if name in every else found
        return every.get(found[1:-1], found)

    return pattern.sub(replace, text)


def _outside_fences(lines: Sequence[str]) -> list[bool]:
    """For each line, whether it is Markdown text, outside a fenced code block and not a fence line itself."""
    flags: list[bool] = []
    fence = ""
    for line in lines:
        opener = FENCE.match(line)
        if fence:
            flags.append(False)
            if opener and opener.group(1) == fence:
                fence = ""
        elif opener:
            flags.append(False)
            fence = opener.group(1)
        else:
            flags.append(True)
    return flags


def _named_once(option: str, names: Sequence[str]) -> None:
    seen: set[str] = set()
    for name in names:
        if not name.strip():
            raise _common.UsageError(f"{option}: the text is empty")
        if name in seen:
            raise _common.UsageError(f"{option} {name!r} is given twice")
        seen.add(name)


def drop_sections(text: str, headings: Sequence[str]) -> str:
    """`text` without the section under each heading in `headings`: the heading line up to the next heading of its
    level or higher. Each heading must be the text of exactly one heading of `text`."""
    _named_once("--drop-section", headings)
    if not headings:
        return text
    lines = text.splitlines(keepends=True)
    found: list[tuple[int, int, str]] = []
    for index, (line, prose) in enumerate(zip(lines, _outside_fences(lines))):
        heading = HEADING.match(line.rstrip("\n")) if prose else None
        if heading:
            found.append((index, len(heading.group(1)), heading.group(2)))
    removed: set[int] = set()
    for name in headings:
        matches = [(index, level) for index, level, title in found if title == name]
        if not matches:
            titles = "; ".join(title for _, _, title in found)
            raise _common.UsageError(
                f"--drop-section {name!r}: the template has no such heading; its headings are {titles}"
            )
        if len(matches) > 1:
            raise _common.UsageError(f"--drop-section {name!r}: {len(matches)} headings have this text")
        start, level = matches[0]
        end = next((index for index, other, _ in found if index > start and other <= level), len(lines))
        removed.update(range(start, end))
    kept = "".join(line for index, line in enumerate(lines) if index not in removed)
    return kept.rstrip("\n") + "\n"


def drop_items(text: str, starts: Sequence[str]) -> str:
    """`text` without the list item whose text (after its bullet and any checkbox) starts with each of `starts`,
    with its continuation lines. Each start must match exactly one item of `text`."""
    _named_once("--drop-item", starts)
    lines = text.splitlines(keepends=True)
    items: list[tuple[int, int, str]] = []
    for index, (line, prose) in enumerate(zip(lines, _outside_fences(lines))):
        item = LIST_ITEM.match(line.rstrip("\n")) if prose else None
        if item:
            items.append((index, len(item.group(1)), item.group(2)))
    removed: set[int] = set()
    for start in starts:
        matches = [(index, indent) for index, indent, body in items if body.startswith(start)]
        if not matches:
            raise _common.UsageError(f"--drop-item {start!r}: no list item of the template starts with this text")
        if len(matches) > 1:
            raise _common.UsageError(
                f"--drop-item {start!r}: {len(matches)} list items start with this text; give more of it"
            )
        first, indent = matches[0]
        end = first + 1
        while end < len(lines) and lines[end].strip() and len(lines[end]) - len(lines[end].lstrip()) > indent:
            end += 1
        removed.update(range(first, end))
    return "".join(line for index, line in enumerate(lines) if index not in removed)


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
        "--set", dest="values", action="append", default=[], metavar="NAME=VALUE", help="fill a slot (repeatable)"
    )
    parser.add_argument(
        "--drop-section",
        dest="sections",
        action="append",
        default=[],
        metavar="HEADING",
        help="remove the section under this heading whole (repeatable; not for the communication rules)",
    )
    parser.add_argument(
        "--drop-item",
        dest="items",
        action="append",
        default=[],
        metavar="TEXT",
        help="remove the list item whose text starts with TEXT (repeatable; not for the communication rules)",
    )
    parser.add_argument("--out", metavar="PATH", help="write the text to this new file, outside --target")
    parser.add_argument("--target", metavar="REPO", help="the target repository (needed with --out)")
    return parser


def handler(argv: Sequence[str]) -> _common.Result:
    args = build_parser().parse_args(list(argv))
    path = template_path(args.template)
    if args.template in WHOLE_TEMPLATES and (args.sections or args.items):
        raise _common.UsageError(f"{args.template} is rendered whole: --drop-section and --drop-item do not apply")
    literals = LITERAL_SLOTS.get(args.template, {})
    text = path.read_text(encoding="utf-8")
    values = parse_values(args.values, [*slots_of(text), *literals], literals)
    kept = drop_items(drop_sections(text, args.sections), args.items)
    destination = out_path(args.out, args.target) if args.out is not None else None
    rendered = fill(kept, values, literals)
    leftover = [*slots_of(rendered), *(name for name in literal_slots_of(kept, literals) if name not in values)]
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
        "dropped_sections": list(args.sections),
        "dropped_items": list(args.items),
    }
    if destination is None:
        data["text"] = rendered
        return _common.Result(data=data, summary=f"render_template: rendered {args.template} into data.text")
    _common.create_file(destination, rendered)
    data["out"] = str(destination)
    return _common.Result(data=data, summary=f"render_template: wrote {args.template} to {destination}")


if __name__ == "__main__":
    raise SystemExit(_common.run_tool(INFO, handler, sys.argv[1:]))
