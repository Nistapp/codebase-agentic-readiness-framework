# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""Build the two skill bundles: self-contained copies of the audit recipe and of the implement recipe.

One command::

    build_skills.py [--out-dir DIR] [--archive DIR --tag TAG] [--dist DIR]

A bundle is what a harness installs and runs with no checkout of this repository: `skills-ref validate`
(S4.5.2) and an install smoke-run (S4.5.3) both act on it, never on the source tree directly. Both are written
under ``<repo>/dev/dist/skills/`` by default (``dev/dist/`` is gitignored); ``--out-dir``
changes where ``skills/`` itself goes, for a build that is not meant to land there.
Each bundle is replaced whole on every run, so a stale leftover from an earlier build can never survive.

The list of shipped files is data, in ``dev/skill-bundles.json`` (:func:`load_manifest`). The module constants
below (:data:`TOOL_FILES`, :data:`AUDIT_REFERENCES` and the others) are values read from it; add or drop a shipped
file there, not here.

**agentic-readiness-audit** has three parts and a ``LICENSE`` (the repository's ``LICENSE-CODE``, AGPL-3.0):

- ``SKILL.md``: the recipe's own file (``audit/SKILL.md``), with its frontmatter ``name`` rewritten from
  ``audit`` (the source folder's name, which `recipe_lint.py` requires there) to the bundle's own name,
  ``agentic-readiness-audit`` (the name `skills-ref` checks against the bundle's folder name), and a
  ``metadata.version`` key added: the release version from ``.release-please-manifest.json``
  (:func:`stamp_frontmatter`), so an installed bundle says which release it is.
- ``references/``: the check files (``audit/checks/``), the stack profiles (``audit/stacks/``), the shared prompt
  on how to talk to the user (``audit/prompts/talking-to-the-user.md``, which the implement bundle carries too) and
  the schema docs (``SCHEMA.md``, ``LICENSING.md``), and the parts of the Tools CLI reference that cover the audit
  tools (:data:`AUDIT_TOOLS_CLI_SECTIONS`) — read by the model, not run.
- ``scripts/``: the five tools the recipe's Tools table calls (``facts.py``, ``engine.py``, ``report.py``,
  ``validate_report.py``, ``render_report.py``, from ``audit/tools/``) and the private modules they import; the
  schema files (:data:`SCHEMA_FILES`) and ``catalogue.json`` those tools read at a fixed path next to themselves
  (``validate_report.RECIPES``), the one copy of each that the schema docs link to; and the engine's own ``audit``
  package, which ``engine.py`` imports from ``../engine`` relative to itself, so ``scripts/`` has the same shape as
  ``audit/`` in this repository (``scripts/engine/audit/``). The engine's single-file build, ``audit.pyz``, is not
  carried: the release attaches it as a file of its own.

**agentic-readiness-implement** carries the implement recipe and a ``LICENSE`` like the audit bundle's:

- ``SKILL.md``: ``implement/SKILL.md``, its ``name`` rewritten from ``implement`` to the bundle's name, and the
  same ``metadata.version`` added.
- ``references/``: the state contract, the tool-choice procedures, the theme checks, the playbooks, the kickoff prompt, the shared
  prompt on how to talk to the user (from ``audit/prompts/``), the check files, the stack profiles,
  ADR 0003, the greenfield ADR policy and ADR template, ``spec/command-surface.md`` and the spec decisions, the
  schema docs, and the parts of the Tools CLI reference that cover the carried tools (:data:`TOOLS_CLI_SECTIONS`).
  The playbook templates (:data:`IMPLEMENT_TEMPLATE_FILES`) sit beside the playbooks in ``references/playbooks/templates/``, so a playbook
  step can copy one into the target.
- ``scripts/templates/``: the greenfield templates that ``render_template.py`` fills
  (:data:`IMPLEMENT_GREENFIELD_FILES`, such as ``docs/COMMUNICATION_RULES.md``), copied byte for byte from
  ``greenfield/templates/``, keeping their path below it and gaining the suffix :data:`TEMPLATE_SUFFIX`. They are
  data for a tool, not pages for the model: their links are written for the target's copy, so they are not
  rewritten, and the suffix keeps a link check of the bundle's Markdown away from them.
- ``scripts/``: ``progress.py``, ``check_drift.py``, ``compare_reports.py``, ``check_regressions.py``,
  ``check_gates.py`` and ``render_template.py`` (from ``implement/tools/``), and ``validate_report.py`` and
  ``engine.py`` with the private modules they import (from ``audit/tools/``), side by side in ``scripts/tools/``;
  ``_audit_tools_path.py``, which the implement tools import first and which does nothing in the bundle (there is
  no ``../../audit/tools`` there); the schema files (:data:`IMPLEMENT_SCHEMA_FILES`, the one copy the schema docs
  link to) and ``catalogue.json``; and its own copy of the engine's ``audit`` package in ``scripts/engine/audit/``,
  the same as the audit bundle's (:func:`_write_engine`). So the skill runs alone: ``engine.py`` scans,
  ``validate_report.py`` reads the engine's credential patterns and ``check_regressions.py`` its read declarations,
  all from the skill's own folder.
  The recipe's data files (:data:`IMPLEMENT_DATA_FILES`: ``baseline.json`` and its schema) sit in ``scripts/``,
  one folder above the tools, as they sit in ``implement/`` in this repository.

Both bundles resolve every link they keep. Every carried Markdown file is rewritten in two ways. A command ``python3 audit/tools/<tool>.py`` or
``python3 implement/tools/<tool>.py`` becomes the path from the skill's own folder
(``python3 scripts/tools/<tool>.py``, ``engine.py`` included).
A relative link to a
carried file is rewritten to that file's place in the bundle; a link to anything else becomes plain text naming the
framework path, so no link leaves the bundle.

Every file is a file copy or a deterministic text rewrite, so two builds from the same source tree are byte-for-byte
identical.

``--archive DIR --tag TAG`` also writes three byte-reproducible zips in ``DIR``: the combined
``DIR/agentic-readiness-skills-<TAG>.zip`` (both bundles at its root, for unzipping into a skills folder) and one
per-skill zip each, ``DIR/agentic-readiness-audit-<TAG>.zip`` and ``DIR/agentic-readiness-implement-<TAG>.zip`` (for
harnesses such as claude.ai that upload one skill zip at a time). ``.github/workflows/release.yml`` attaches all three.
Each zip is byte-reproducible (:func:`write_archive`): entries in sorted path order, every timestamp fixed at
:data:`ARCHIVE_DATE_TIME`, fixed Unix permissions (``0o644`` for a file, ``0o755`` for a folder or an executable file),
Deflate at level 9 for every file, and no extra field, comment, owner or user ID. So nothing of the build host leaks
in: not its file-system order, its mtimes, its umask or its user. Two builds of the same commit with the same Python
and zlib give the same bytes.

``--dist DIR`` also writes the distribution tree into ``DIR``, after the bundles are built, with or without
``--archive``: the content of the distribution repository ``Nistapp/agentic-readiness-skills``. It holds the pages
of ``docs/published-skills/`` (``README.md`` and ``docs/``), a generated ``docs/install.md``, ``LICENSE``, the Claude Code manifests ``.claude-plugin/marketplace.json`` and ``.claude-plugin/plugin.json``, the
Agent Plugins 1.0 ``plugin.json``, the Gemini CLI ``gemini-extension.json``, the Cursor
``.cursor-plugin/plugin.json``, and each bundle in ``skills/<bundle name>/``, file for file. ``dev/skill_dist.py``
writes it (``skill_dist.write_dist``). Every manifest takes its values from the ``distribution`` key of
``dev/skill-bundles.json`` (:data:`DISTRIBUTION`) and the release version. ``DIR`` is replaced whole, and two builds
give the same bytes.

Failure behaviour: a source file whose frontmatter ``name`` line or Tools CLI section is missing, or whose
frontmatter already has a ``metadata`` key, is exit 1. So is ``--archive`` without ``--tag``, ``--tag`` without
``--archive``, or a tag that is not one file-name part (letters, digits, ``.``, ``_`` and ``-``). So is a ``--dist``
folder that holds this repository or a bundle, lies inside a bundle, or is a file, and a non-empty ``--dist`` folder
that is not an earlier tree (it has no ``.claude-plugin/plugin.json``). A ``distribution`` key with a
missing or wrongly typed value stops the build with a tool error, like any other malformed value in
``dev/skill-bundles.json`` (:func:`load_manifest`).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Sequence

REPO = Path(__file__).resolve().parent.parent
AUDIT = REPO / "audit"
AUDIT_TOOLS = AUDIT / "tools"
AUDIT_SCHEMA = AUDIT / "schema"
ENGINE = AUDIT / "engine"
IMPLEMENT = REPO / "implement"
IMPLEMENT_TOOLS = IMPLEMENT / "tools"
IMPLEMENT_TEMPLATES = IMPLEMENT / "playbooks" / "templates"
GREENFIELD_TEMPLATES = REPO / "greenfield" / "templates"
LICENSE_CODE = REPO / "LICENSE-CODE"
#: The pages of the distribution repository, in its layout: `README.md`, and the other pages under `docs/`.
PUBLISHED_PAGES = REPO / "docs" / "published-skills"
MANIFEST = REPO / ".release-please-manifest.json"

# `_common` (and `recipe_lint`'s own `_common` import) live in audit/tools/, not beside this script.
if str(AUDIT_TOOLS) not in sys.path:
    sys.path.insert(0, str(AUDIT_TOOLS))

import _common  # noqa: E402
import skill_dist  # noqa: E402

INFO = _common.ToolInfo(
    name="build_skills",
    summary="Build the agentic-readiness-audit and agentic-readiness-implement skill bundles under dev/dist/skills/.",
    synopsis=("build_skills.py [--out-dir DIR] [--archive DIR --tag TAG] [--dist DIR]",),
    writes=(
        "dev/dist/skills/agentic-readiness-audit/ and dev/dist/skills/agentic-readiness-implement/ (SKILL.md, LICENSE, "
        "references/, scripts/), each replaced whole on each run; "
        "--out-dir changes where skills/ itself goes; "
        "--archive DIR --tag TAG also writes DIR/agentic-readiness-skills-<TAG>.zip, both bundles, byte-reproducible; "
        "--dist DIR also writes the distribution tree (README.md, LICENSE, .claude-plugin/marketplace.json, "
        ".claude-plugin/plugin.json, plugin.json, gemini-extension.json, .cursor-plugin/plugin.json, "
        "skills/<bundle name>/) into DIR, replaced whole, byte-reproducible."
    ),
)

DEFAULT_OUT_DIR = REPO / "dev" / "dist" / "skills"
BUNDLES_FILE = Path(__file__).resolve().parent / "skill-bundles.json"

_REFERENCE_KINDS = ("markdown", "sections", "skill")


def _string_list(value: object, where: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise _common.ToolError(f"{BUNDLES_FILE.name}: {where} must be a list of strings")
    return tuple(value)


def _reference_entries(bundle: dict[str, Any], where: str) -> list[dict[str, Any]]:
    entries = bundle.get("references")
    if not isinstance(entries, list):
        raise _common.ToolError(f"{BUNDLES_FILE.name}: {where}.references must be a list")
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or not all(isinstance(entry.get(k), str) for k in ("source", "place")):
            raise _common.ToolError(f"{BUNDLES_FILE.name}: {where}.references[{index}] needs a source and a place")
        if entry.get("kind") not in _REFERENCE_KINDS:
            raise _common.ToolError(
                f"{BUNDLES_FILE.name}: {where}.references[{index}].kind must be one of {', '.join(_REFERENCE_KINDS)}"
            )
    return entries


#: The text values of the `distribution` key: the plugin metadata every generated manifest reads.
DISTRIBUTION_TEXT_KEYS = (
    "plugin_name",
    "marketplace_name",
    "display_name",
    "description",
    "owner",
    "license",
    "repository",
    "source_repository",
    "homepage",
    "icon",
)
#: Anthropic's directory shows at most this many characters of a plugin's description.
DESCRIPTION_MAX = 200
_OWNER_NAME = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
#: A plugin name every manifest accepts: Gemini CLI allows letters, digits and dashes; Cursor wants kebab-case.
PLUGIN_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*\Z")


def _check_distribution(value: object, name: str) -> None:
    """Refuse a `distribution` key with a missing or wrongly typed value: each manifest of the tree reads it."""
    if not isinstance(value, dict):
        raise _common.ToolError(f"{name}: the 'distribution' key must be an object")
    for key in DISTRIBUTION_TEXT_KEYS:
        if not isinstance(value.get(key), str) or not value[key]:
            raise _common.ToolError(f"{name}: distribution.{key} must be a non-empty string")
    if not PLUGIN_NAME.match(value["plugin_name"]):
        raise _common.ToolError(
            f"{name}: distribution.plugin_name must be lowercase kebab-case (letters, digits, single dashes), "
            f"not {value['plugin_name']!r}"
        )
    if len(value["description"]) > DESCRIPTION_MAX:
        raise _common.ToolError(f"{name}: distribution.description is longer than {DESCRIPTION_MAX} characters")
    for key in ("repository", "source_repository"):
        if not _OWNER_NAME.match(value[key]):
            raise _common.ToolError(f"{name}: distribution.{key} must be 'owner/name', not {value[key]!r}")
    if not value["homepage"].startswith("https://"):
        raise _common.ToolError(f"{name}: distribution.homepage must be an https:// URL")
    icon = PurePosixPath(value["icon"])
    if icon.is_absolute() or ".." in icon.parts or icon.suffix != ".png":
        raise _common.ToolError(
            f"{name}: distribution.icon must be a relative path to a .png file in this repository, not {value['icon']!r}"
        )
    keywords = value.get("keywords")
    if not isinstance(keywords, list) or not keywords or not all(isinstance(k, str) and k for k in keywords):
        raise _common.ToolError(f"{name}: distribution.keywords must be a non-empty list of non-empty strings")


def load_manifest(path: Path = BUNDLES_FILE) -> dict[str, dict[str, Any]]:
    """Read the shipped-file lists of the two bundles and the plugin metadata from `dev/skill-bundles.json`
    (stable, sorted JSON)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise _common.ToolError(f"{path.name}: cannot read the bundle manifest: {exc}") from exc
    if not isinstance(data, dict):
        raise _common.ToolError(f"{path.name}: the bundle manifest must be a JSON object")
    for key in ("audit", "implement"):
        if not isinstance(data.get(key), dict) or not isinstance(data[key].get("name"), str):
            raise _common.ToolError(f"{path.name}: the '{key}' bundle needs a name")
    _check_distribution(data.get("distribution"), path.name)
    manifest: dict[str, dict[str, Any]] = data
    return manifest


def _pairs(bundle: dict[str, Any], where: str) -> tuple[tuple[str, str], ...]:
    return tuple((str(e["source"]), str(e["place"])) for e in _reference_entries(bundle, where))


def _kinds(bundle: dict[str, Any], where: str) -> dict[str, str]:
    """The kind of each reference, by its place in the bundle. A folder's files are `markdown`."""
    return {str(e["place"]): str(e["kind"]) for e in _reference_entries(bundle, where)}


def _rewrites(bundle: dict[str, Any], where: str) -> tuple[tuple[str, str], ...]:
    """The tool-command rewrites, in order: each replaces its `from` text with its `to` text."""
    entries = bundle.get("command_rewrites")
    if not isinstance(entries, list) or not all(
        isinstance(e, dict) and isinstance(e.get("from"), str) and isinstance(e.get("to"), str) for e in entries
    ):
        raise _common.ToolError(f"{BUNDLES_FILE.name}: {where}.command_rewrites must be a list of from/to pairs")
    return tuple((e["from"], e["to"]) for e in entries)


def _sections(bundle: dict[str, Any], where: str) -> tuple[str, ...]:
    for entry in _reference_entries(bundle, where):
        if entry["kind"] == "sections":
            return _string_list(entry.get("sections"), f"{where}.references sections")
    raise _common.ToolError(f"{BUNDLES_FILE.name}: {where} has no 'sections' reference")


_MANIFEST = load_manifest()
_AUDIT = _MANIFEST["audit"]
_IMPLEMENT = _MANIFEST["implement"]
_AUDIT_KINDS = _kinds(_AUDIT, "audit")
_IMPLEMENT_KINDS = _kinds(_IMPLEMENT, "implement")

#: The plugin metadata (`distribution` in `dev/skill-bundles.json`): every manifest of the distribution tree reads it.
DISTRIBUTION: dict[str, Any] = _MANIFEST["distribution"]

BUNDLE_NAME = str(_AUDIT["name"])
IMPLEMENT_BUNDLE_NAME = str(_IMPLEMENT["name"])

#: The five tools `audit/SKILL.md`'s Tools table calls, plus the private modules they import (checked by
#: grepping their own `import` lines, not guessed).
TOOL_FILES = _string_list(_AUDIT["tool_files"], "audit.tool_files")

#: The audit bundle's schema files, in `scripts/schema/` only. The tools above read three of them at a path fixed
#: relative to themselves (`validate_report.RECIPES`), so they sit beside `scripts/tools/` the same way they sit
#: beside `audit/tools/` in this repository; `SCHEMA.md` links all four. `eval-expected.schema.json` stays out: it
#: describes the evals' expected files, and no carried tool reads it and no carried file links it.
SCHEMA_FILES = _string_list(_AUDIT["schema_files"], "audit.schema_files")

#: The source of each carried Markdown file or folder of the audit bundle and its place in the bundle, as
#: :data:`IMPLEMENT_REFERENCES` is for the implement bundle. Each source has one place, the one links point at.
AUDIT_REFERENCES = _pairs(_AUDIT, "audit")

#: The schema docs, carried once, in `references/schema/`; their links to a schema file point into `scripts/schema/`.
SCHEMA_DOC_FILES = tuple(Path(s).name for s, _ in AUDIT_REFERENCES if s.startswith("audit/schema/"))

#: The prompts in `audit/prompts/` the audit bundle carries, under `references/prompts/`. `kickoff.md` stays out:
#: a person pastes it into a harness; the skill does not read it.
AUDIT_PROMPT_FILES = tuple(Path(s).name for s, _ in AUDIT_REFERENCES if s.startswith("audit/prompts/"))

#: The level-2 sections of the Tools CLI reference the audit bundle carries, in page order: the five tools of
#: `audit/SKILL.md`'s Tools table and the contract every tool shares.
AUDIT_TOOLS_CLI_SECTIONS = _sections(_AUDIT, "audit")

#: The audit sources name a tool by its file name alone; a command written for a checkout still gets the bundle path.
AUDIT_COMMAND_REWRITES = _rewrites(_AUDIT, "audit")

SKILL_MD_SOURCE_NAME = f"name: {_AUDIT['source_name']}\n"
SKILL_MD_BUNDLE_NAME = f"name: {BUNDLE_NAME}\n"


def _copy_tree(source: Path, dest: Path) -> None:
    shutil.copytree(source, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))


def _write_license(bundle_dir: Path) -> None:
    shutil.copy2(LICENSE_CODE, bundle_dir / "LICENSE")


def release_version() -> str:
    """The release version: the root package's entry in `.release-please-manifest.json` (ADR 0005)."""
    version = json.loads(MANIFEST.read_text(encoding="utf-8"))["."]
    if not isinstance(version, str):
        raise _common.ToolError(f".release-please-manifest.json: the '.' entry is not a string: {version!r}")
    return version


def stamp_frontmatter(text: str, source: str, source_name: str, bundle_name: str, version: str) -> str:
    """Rewrite a `SKILL.md` for its bundle: the `name` line, and a `metadata.version` key before the closing `---`.

    The Agent Skills spec allows `metadata` (a string map) and rejects a top-level `version`, so the release
    version goes under `metadata`. `source` names the file in an error.
    """
    if source_name not in text:
        raise _common.ToolError(
            f"{source}'s frontmatter does not contain {source_name!r}; it may have been renamed without updating this tool"
        )
    if not text.startswith("---\n") or "\n---\n" not in text[3:]:
        raise _common.ToolError(f"{source} does not start with a frontmatter block between two '---' lines")
    end = text.index("\n---\n", 3) + 1
    frontmatter = text[:end]
    if "\nmetadata:" in frontmatter:
        raise _common.ToolError(f"{source}'s frontmatter already has a metadata key; merge the version into it here")
    frontmatter = frontmatter.replace(source_name, bundle_name, 1) + f'metadata:\n  version: "{version}"\n'
    return frontmatter + text[end:]


def _audit_carried_other() -> dict[Path, str]:
    """The audit bundle's carried files that are not Markdown: tools, schema files, the catalogue, the licence."""
    carried = {(AUDIT_TOOLS / name).resolve(): f"scripts/tools/{name}" for name in TOOL_FILES}
    for name in SCHEMA_FILES:
        carried[(AUDIT_SCHEMA / name).resolve()] = f"scripts/schema/{name}"
    carried[(AUDIT / "catalogue.json").resolve()] = "scripts/catalogue.json"
    carried[LICENSE_CODE.resolve()] = "LICENSE"
    return carried


def _write_audit_markdown(bundle_dir: Path) -> None:
    """Write every carried Markdown file of the audit bundle, its commands and links rewritten for the bundle."""
    markdown = _carried_markdown(AUDIT_REFERENCES)
    carried = {**_audit_carried_other(), **markdown}
    texts: dict[str, tuple[Path, str]] = {}
    for source, dest in _reference_places(AUDIT_REFERENCES):
        text = source.read_text(encoding="utf-8")
        kind = _AUDIT_KINDS.get(dest, "markdown")
        if kind == "skill":
            text = stamp_frontmatter(
                text, "audit/SKILL.md", SKILL_MD_SOURCE_NAME, SKILL_MD_BUNDLE_NAME, release_version()
            )
        elif kind == "sections":
            text = extract_sections(text, AUDIT_TOOLS_CLI_SECTIONS)
        texts[dest] = (source, text)
    _write_rewritten(bundle_dir, texts, carried, AUDIT_COMMAND_REWRITES)


def _write_scripts(bundle_dir: Path) -> None:
    scripts = bundle_dir / "scripts"
    tools_dir = scripts / "tools"
    tools_dir.mkdir(parents=True)
    for name in TOOL_FILES:
        shutil.copy2(AUDIT_TOOLS / name, tools_dir / name)
    schema_dir = scripts / "schema"
    schema_dir.mkdir()
    for name in SCHEMA_FILES:
        shutil.copy2(AUDIT_SCHEMA / name, schema_dir / name)
    shutil.copy2(AUDIT / "catalogue.json", scripts / "catalogue.json")
    _write_engine(scripts)


def _write_engine(scripts: Path) -> None:
    """Copy the engine's `audit` package to `scripts/engine/audit/`, where `scripts/tools/engine.py` imports it."""
    _copy_tree(ENGINE / "audit", scripts / "engine" / "audit")


def build_bundle(out_dir: Path) -> Path:
    """Build the bundle fresh under `out_dir` and return its path."""
    bundle_dir = out_dir / BUNDLE_NAME
    if bundle_dir.exists():
        shutil.rmtree(bundle_dir)
    bundle_dir.mkdir(parents=True)
    _write_license(bundle_dir)
    _write_scripts(bundle_dir)
    _write_audit_markdown(bundle_dir)
    return bundle_dir


# --- The implement bundle ----------------------------------------------------------------------------------

#: The implement recipe's own tools (in `implement/tools/`), and `_audit_tools_path`, which they import first: in a
#: checkout it puts `audit/tools/` on `sys.path`; in the bundle that folder does not exist, so it does nothing.
IMPLEMENT_OWN_TOOL_FILES = _string_list(_IMPLEMENT["own_tool_files"], "implement.own_tool_files")

#: The shared modules the implement tools import (in `audit/tools/`): `progress`, `check_drift`, `compare_reports`,
#: `check_regressions` and `check_gates` import `validate_report`, which imports `_summary` and `engine`. `engine` is
#: the real launcher; it imports only `_common`, and loads the engine package the bundle carries in `scripts/engine/`.
IMPLEMENT_SHARED_TOOL_FILES = _string_list(_IMPLEMENT["shared_tool_files"], "implement.shared_tool_files")

#: Every file in the implement bundle's `scripts/tools/`, in one flat folder.
IMPLEMENT_TOOL_FILES = IMPLEMENT_OWN_TOOL_FILES + IMPLEMENT_SHARED_TOOL_FILES

#: The files a playbook copies into a target (in `implement/playbooks/templates/`), carried beside the playbooks.
IMPLEMENT_TEMPLATE_FILES = _string_list(_IMPLEMENT["template_files"], "implement.template_files")

#: The greenfield templates `render_template.py` fills (relative to `greenfield/templates/`), carried byte for byte in
#: `scripts/templates/` with :data:`TEMPLATE_SUFFIX` added, where the tool finds them in the bundle; in a checkout it
#: reads `greenfield/templates/`.
IMPLEMENT_GREENFIELD_FILES = _string_list(
    _IMPLEMENT["greenfield_template_files"], "implement.greenfield_template_files"
)
TEMPLATE_SUFFIX = ".tmpl"

#: Read at a fixed path next to the tools (`validate_report.RECIPES`, `progress.STATE_SCHEMA`), in `scripts/schema/`
#: only; `catalogue.schema.json` is there because `SCHEMA.md` links it.
IMPLEMENT_SCHEMA_FILES = _string_list(_IMPLEMENT["schema_files"], "implement.schema_files")

#: The implement recipe's own data files (in `implement/`): the baseline list (implement ADR 0009) and its schema.
#: They go in `scripts/`, one folder above `scripts/tools/`, as `implement/` is one folder above `implement/tools/`.
IMPLEMENT_DATA_FILES = _string_list(_IMPLEMENT["data_files"], "implement.data_files")

#: The level-2 sections of the Tools CLI reference the implement bundle carries, in page order.
TOOLS_CLI_SECTIONS = _sections(_IMPLEMENT, "implement")

#: The source of each carried Markdown file or folder (relative to the repository root) and its place in the
#: bundle. A folder carries every Markdown file in it. Order matters only for the shown order of a listing.
IMPLEMENT_REFERENCES = _pairs(_IMPLEMENT, "implement")

IMPLEMENT_SKILL_SOURCE_NAME = f"name: {_IMPLEMENT['source_name']}\n"
IMPLEMENT_SKILL_BUNDLE_NAME = f"name: {IMPLEMENT_BUNDLE_NAME}\n"

#: Tool commands in the source text are written for a framework checkout. In the bundle they run from the skill's
#: own folder, where the audit and implement tools sit side by side in `scripts/tools/`, `engine.py` among them.
COMMAND_REWRITES = _rewrites(_IMPLEMENT, "implement")

_FENCE = re.compile(r"^\s*(```+|~~~+)")
#: A Markdown link. Its text may wrap over lines, as Markdown allows, but not over a blank line.
_LINK = re.compile(r"(?<!!)\[((?:[^\]\n]|\n(?![ \t]*\n))*)\]\(([^)\s]+)\)")
_EXTERNAL = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:|^mailto:")
_LEVEL2 = re.compile(r"^## (.+?)\s*$")


def _reference_places(references: Sequence[tuple[str, str]]) -> list[tuple[Path, str]]:
    """Every carried Markdown source file (absolute) and each of its places in the bundle (POSIX, relative)."""
    places: list[tuple[Path, str]] = []
    for source, dest in references:
        path = REPO / source
        if path.is_dir():
            places.extend(
                (file.resolve(), f"{dest}/{file.relative_to(path).as_posix()}") for file in sorted(path.rglob("*.md"))
            )
        else:
            places.append((path.resolve(), dest))
    return places


def _carried_markdown(references: Sequence[tuple[str, str]]) -> dict[Path, str]:
    """Every carried Markdown source file and the place in the bundle a link to it points at: its first place."""
    carried: dict[Path, str] = {}
    for source, dest in _reference_places(references):
        carried.setdefault(source, dest)
    return carried


def _write_rewritten(
    bundle_dir: Path,
    texts: dict[str, tuple[Path, str]],
    carried: dict[Path, str],
    commands: Sequence[tuple[str, str]],
) -> None:
    """Write each text at its bundle place `dest`, its tool commands and relative links rewritten for that place."""
    slugs = {dest: _heading_slugs(text) for dest, (_, text) in texts.items()}
    for dest, (source, text) in texts.items():
        target = bundle_dir / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rewrite_text(text, source, dest, carried, slugs, commands), encoding="utf-8")


def _carried_other() -> dict[Path, str]:
    """The carried files that are not Markdown: tools and schema files, which links may point at too."""
    carried = {(IMPLEMENT_TOOLS / name).resolve(): f"scripts/tools/{name}" for name in IMPLEMENT_OWN_TOOL_FILES}
    for name in IMPLEMENT_SHARED_TOOL_FILES:
        carried[(AUDIT_TOOLS / name).resolve()] = f"scripts/tools/{name}"
    for name in IMPLEMENT_SCHEMA_FILES:
        carried[(AUDIT_SCHEMA / name).resolve()] = f"scripts/schema/{name}"
    for name in IMPLEMENT_TEMPLATE_FILES:
        carried[(IMPLEMENT_TEMPLATES / name).resolve()] = f"references/playbooks/templates/{name}"
    for name in IMPLEMENT_GREENFIELD_FILES:
        carried[(GREENFIELD_TEMPLATES / name).resolve()] = f"scripts/templates/{name}{TEMPLATE_SUFFIX}"
    for name in IMPLEMENT_DATA_FILES:
        carried[(IMPLEMENT / name).resolve()] = f"scripts/{name}"
    carried[(AUDIT / "catalogue.json").resolve()] = "scripts/catalogue.json"
    carried[LICENSE_CODE.resolve()] = "LICENSE"
    return carried


def extract_sections(text: str, titles: Sequence[str], note_tail: str = "") -> str:
    """The page's title line, a note (ending with `note_tail`), and only the level-2 sections named in `titles`,
    in page order."""
    lines = text.splitlines(keepends=True)
    sections: dict[str, list[str]] = {}
    current: str | None = None
    fenced = False
    for line in lines:
        if _FENCE.match(line):
            fenced = not fenced
        heading = None if fenced else _LEVEL2.match(line)
        if heading:
            current = heading.group(1)
            sections[current] = []
        if current is not None:
            sections[current].append(line)
    missing = [title for title in titles if title not in sections]
    if missing:
        raise _common.ToolError(f"docs/reference/tools-cli.md has no section {', '.join(missing)}")
    title = lines[0] if lines and lines[0].startswith("# ") else "# Tools CLI Reference\n"
    note = "\nThe sections of the framework's Tools CLI reference that cover the tools this skill carries." + (
        f" {note_tail}" if note_tail else ""
    )
    note += "\n\n"
    body = "".join("".join(sections[t]).rstrip("\n") + "\n\n" for t in titles)
    return title + note + body.rstrip("\n") + "\n"


def _heading_slugs(text: str) -> set[str]:
    import recipe_lint  # a sibling tool, imported where it is used

    return recipe_lint.heading_slugs(Path("x.md"), text.splitlines())


def rewrite_text(
    text: str,
    source: Path,
    dest: str,
    carried: dict[Path, str],
    slugs: dict[str, set[str]],
    commands: Sequence[tuple[str, str]] = COMMAND_REWRITES,
) -> str:
    """Rewrite one carried file's tool commands and relative links for its place `dest` in the bundle."""
    for old, new in commands:
        text = text.replace(old, new)
    out: list[str] = []
    prose: list[str] = []  # the lines since the last fence, rewritten together: a link's text may wrap over lines

    def flush() -> None:
        out.append(_LINK.sub(lambda match: _rewrite_link(match, source, dest, carried, slugs), "".join(prose)))
        prose.clear()

    fenced = False
    for line in text.splitlines(keepends=True):
        fence = _FENCE.match(line) is not None
        if fence or fenced:
            flush()
            out.append(line)
        else:
            prose.append(line)
        if fence:
            fenced = not fenced
    flush()
    return "".join(out)


def _plain(label: str, where: str) -> str:
    return f"{label} (framework: `{where}`)" if where else label


def _rewrite_link(
    match: "re.Match[str]", source: Path, dest: str, carried: dict[Path, str], slugs: dict[str, set[str]]
) -> str:
    label, target = match.group(1), match.group(2)
    if _EXTERNAL.match(target):
        return match.group(0)
    path_part, _, fragment = target.partition("#")
    if not path_part:
        return match.group(0) if fragment in slugs.get(dest, set()) else label
    resolved = (source.parent / path_part).resolve()
    try:
        framework_path = resolved.relative_to(REPO).as_posix()
    except ValueError:
        framework_path = path_part
    bundle_path = carried.get(resolved)
    if bundle_path is None:
        return _plain(label, framework_path)
    if fragment and bundle_path.endswith(".md") and fragment not in slugs.get(bundle_path, set()):
        return _plain(label, f"{framework_path}#{fragment}")
    relative = os.path.relpath(bundle_path, os.path.dirname(dest) or ".").replace(os.sep, "/")
    return f"[{label}]({relative}{'#' + fragment if fragment else ''})"


def build_implement_bundle(out_dir: Path) -> Path:
    """Build the implement bundle fresh under `out_dir` and return its path."""
    bundle_dir = out_dir / IMPLEMENT_BUNDLE_NAME
    if bundle_dir.exists():
        shutil.rmtree(bundle_dir)
    bundle_dir.mkdir(parents=True)
    _write_license(bundle_dir)
    markdown = _carried_markdown(IMPLEMENT_REFERENCES)
    carried = {**_carried_other(), **markdown}
    texts: dict[str, tuple[Path, str]] = {}
    for source, dest in _reference_places(IMPLEMENT_REFERENCES):
        text = source.read_text(encoding="utf-8")
        kind = _IMPLEMENT_KINDS.get(dest, "markdown")
        if kind == "skill":
            text = stamp_frontmatter(
                text, "implement/SKILL.md", IMPLEMENT_SKILL_SOURCE_NAME, IMPLEMENT_SKILL_BUNDLE_NAME, release_version()
            )
        elif kind == "sections":
            text = extract_sections(text, TOOLS_CLI_SECTIONS)
        texts[dest] = (source, text)
    _write_rewritten(bundle_dir, texts, carried, COMMAND_REWRITES)
    templates_dir = bundle_dir / "references" / "playbooks" / "templates"
    templates_dir.mkdir(parents=True, exist_ok=True)
    for name in IMPLEMENT_TEMPLATE_FILES:
        shutil.copy2(IMPLEMENT_TEMPLATES / name, templates_dir / name)
    for name in IMPLEMENT_GREENFIELD_FILES:
        copy = bundle_dir / "scripts" / "templates" / f"{name}{TEMPLATE_SUFFIX}"
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(GREENFIELD_TEMPLATES / name, copy)
    tools_dir = bundle_dir / "scripts" / "tools"
    tools_dir.mkdir(parents=True)
    for name in IMPLEMENT_OWN_TOOL_FILES:
        shutil.copy2(IMPLEMENT_TOOLS / name, tools_dir / name)
    for name in IMPLEMENT_SHARED_TOOL_FILES:
        shutil.copy2(AUDIT_TOOLS / name, tools_dir / name)
    schema_dir = bundle_dir / "scripts" / "schema"
    schema_dir.mkdir()
    for name in IMPLEMENT_SCHEMA_FILES:
        shutil.copy2(AUDIT_SCHEMA / name, schema_dir / name)
    shutil.copy2(AUDIT / "catalogue.json", bundle_dir / "scripts" / "catalogue.json")
    for name in IMPLEMENT_DATA_FILES:
        shutil.copy2(IMPLEMENT / name, bundle_dir / "scripts" / name)
    _write_engine(bundle_dir / "scripts")
    return bundle_dir


def _file_count(bundle_dir: Path) -> int:
    return sum(1 for p in bundle_dir.rglob("*") if p.is_file())


#: The one timestamp every zip entry carries: the earliest a ZIP (DOS) date can hold, the same constant
#: ``audit/engine/build.py`` pins on the shim it synthesises. A real mtime would make each build differ.
ARCHIVE_DATE_TIME = (1980, 1, 1, 0, 0, 0)
ARCHIVE_FILE_MODE = 0o644
ARCHIVE_EXEC_MODE = 0o755
ARCHIVE_DIR_MODE = 0o755
ARCHIVE_COMPRESSLEVEL = 9
#: A tag becomes part of a file name, so it may not hold a path separator or start with a dot.
_TAG = re.compile(r"^[A-Za-z0-9_-][A-Za-z0-9._-]*$")


#: The release zip's name before the tag. It matches the distribution repository's name.
ARCHIVE_STEM = "agentic-readiness-skills"


def archive_name(tag: str) -> str:
    """The release file name of the combined skills zip: ``agentic-readiness-skills-v0.4.0.zip`` for tag ``v0.4.0``."""
    return f"{ARCHIVE_STEM}-{tag}.zip"


def skill_archive_name(bundle_name: str, tag: str) -> str:
    """The release file name of one skill's zip: ``agentic-readiness-audit-v0.4.0.zip`` for tag ``v0.4.0``."""
    return f"{bundle_name}-{tag}.zip"


def _archive_info(name: str, mode: int, *, is_dir: bool) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=ARCHIVE_DATE_TIME)
    info.create_system = 3  # Unix, so an unzip tool reads the permission bits in external_attr
    info.external_attr = ((stat.S_IFDIR if is_dir else stat.S_IFREG) | mode) << 16
    if is_dir:
        info.external_attr |= 0x10  # the MS-DOS directory flag, as `zip` sets it
        info.compress_type = zipfile.ZIP_STORED
    else:
        info.compress_type = zipfile.ZIP_DEFLATED
    return info


def write_archive(bundle_dirs: Sequence[Path], archive: Path) -> Path:
    """Zip the bundles into one `archive`, each bundle's folder at the zip's root, byte-reproducibly.

    Every entry is written from a fresh `ZipInfo`, never from the file's own `stat`, so only the path, the
    content and whether the file is executable reach the zip. The bundles go in name order; inside each, entries
    go in sorted path order, a folder before what it holds. Two bundles with one folder name are refused. An
    existing `archive` is replaced.
    """
    names = [bundle.name for bundle in bundle_dirs]
    if len(set(names)) != len(names):
        raise _common.ToolError(f"two bundles share a folder name: {', '.join(sorted(names))}")
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "w") as zf:
        for bundle_dir in sorted(bundle_dirs, key=lambda d: d.name):
            root = bundle_dir.name
            paths = sorted(bundle_dir.rglob("*"), key=lambda p: p.relative_to(bundle_dir).parts)
            zf.writestr(_archive_info(f"{root}/", ARCHIVE_DIR_MODE, is_dir=True), b"")
            for path in paths:
                name = f"{root}/{path.relative_to(bundle_dir).as_posix()}"
                if path.is_dir():
                    zf.writestr(_archive_info(f"{name}/", ARCHIVE_DIR_MODE, is_dir=True), b"")
                    continue
                mode = ARCHIVE_EXEC_MODE if path.stat().st_mode & 0o111 else ARCHIVE_FILE_MODE
                info = _archive_info(name, mode, is_dir=False)
                zf.writestr(info, path.read_bytes(), compresslevel=ARCHIVE_COMPRESSLEVEL)
    return archive


def build_parser() -> _common.ToolParser:
    parser = _common.ToolParser(prog="build_skills.py", description=INFO.summary)
    parser.add_argument(
        "--out-dir",
        default=str(DEFAULT_OUT_DIR),
        metavar="DIR",
        help=f"where to build skills/ (default: {DEFAULT_OUT_DIR.relative_to(REPO)})",
    )
    parser.add_argument(
        "--archive",
        metavar="DIR",
        help=(f"also write DIR/{ARCHIVE_STEM}-<TAG>.zip and one zip per skill, byte-reproducibly (needs --tag)"),
    )
    parser.add_argument("--tag", metavar="TAG", help="the release tag in the zip names, for example v0.4.0")
    parser.add_argument(
        "--dist",
        metavar="DIR",
        help="also write the distribution tree (skills/, manifests, README.md, LICENSE) into DIR, replaced whole",
    )
    return parser


def handler(argv: Sequence[str]) -> _common.Result:
    args = build_parser().parse_args(list(argv))
    if (args.archive is None) != (args.tag is None):
        raise _common.UsageError("--archive and --tag go together: give both or neither")
    if args.tag is not None and not _TAG.match(args.tag):
        raise _common.UsageError(f"--tag {args.tag!r} is not one file-name part (letters, digits, '.', '_', '-')")
    out_dir = Path(args.out_dir).expanduser().resolve()
    dist_dir = None if args.dist is None else Path(args.dist).expanduser().resolve()
    if dist_dir is not None:
        skill_dist.check_dist_dir(dist_dir, (out_dir / BUNDLE_NAME, out_dir / IMPLEMENT_BUNDLE_NAME))
    bundle_dir = build_bundle(out_dir)
    implement_dir = build_implement_bundle(out_dir)
    bundles: list[dict[str, object]] = [
        {"name": d.name, "bundle": str(d), "files": _file_count(d)} for d in (bundle_dir, implement_dir)
    ]
    summary = "build_skills: wrote " + "; ".join(f"{b['files']} files to {b['bundle']}" for b in bundles)
    data: dict[str, object] = {"bundle": str(bundle_dir), "files": bundles[0]["files"], "bundles": bundles}
    if args.archive is not None:
        archive_dir = Path(args.archive).expanduser().resolve()
        archive = archive_dir / archive_name(args.tag)
        data["archive"] = str(write_archive((bundle_dir, implement_dir), archive))
        skill_archives = {
            d.name: str(write_archive((d,), archive_dir / skill_archive_name(d.name, args.tag)))
            for d in (bundle_dir, implement_dir)
        }
        data["skill_archives"] = skill_archives
        summary += f"; zipped both into {archive} and each skill separately"
    if dist_dir is not None:
        files = skill_dist.write_dist(
            dist_dir,
            (bundle_dir, implement_dir),
            release_version(),
            metadata=DISTRIBUTION,
            license_file=LICENSE_CODE,
            icon_file=REPO / DISTRIBUTION["icon"],
            pages_dir=PUBLISHED_PAGES,
        )
        data["dist"] = {"path": str(dist_dir), "files": len(files)}
        summary += f"; wrote the distribution tree, {len(files)} files, to {dist_dir}"
    return _common.Result(data=data, summary=summary)


if __name__ == "__main__":
    raise SystemExit(_common.run_tool(INFO, handler, sys.argv[1:]))
