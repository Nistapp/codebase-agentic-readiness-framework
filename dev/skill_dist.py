# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""Write the distribution tree: the content of the distribution repository, built from the two skill bundles.

`build_skills.py --dist DIR` calls :func:`write_dist`. The tree it writes::

    README.md                           a copy of docs/published-skills/README.md: the front page
    docs/<page>.md                      a copy of each other page under docs/published-skills/, at the same path
    docs/install.md                     generated: what the skills do and the install command of each harness
    LICENSE                             the bytes of the repository's LICENSE-CODE
    .claude-plugin/marketplace.json     an adapter (below)
    .claude-plugin/plugin.json          an adapter (below)
    plugin.json                         an adapter: Agent Plugins 1.0 (GitHub Copilot CLI, Codex, Cursor)
    gemini-extension.json               an adapter: the Gemini CLI extension
    .cursor-plugin/plugin.json          an adapter: the Cursor plugin
    assets/icon.png                     the bytes of the plugin icon (``distribution.icon``), checked by
                                        :func:`check_icon`
    skills/<bundle name>/               each bundle, file for file

One data file drives every manifest: each adapter and the install page take their values from the ``distribution`` key
of ``dev/skill-bundles.json`` (``build_skills.load_manifest``) and from the release version. This module holds no
skill text and no licence text. The install page's one line per skill is the first sentence of the ``description`` in
the bundle's own ``SKILL.md``.

An adapter is one generated manifest that a harness reads. :data:`ADAPTERS` lists each one as a pair: its path in
the tree and a function of the metadata and the version that returns the file's text. To serve one more harness,
add one small function and one pair.

The tree is byte-reproducible. Every file is a copy or a text built from the metadata and the version only, so no
time, user or absolute path of the host reaches it. A copied file keeps the bundle file's mode; a generated file is
mode ``0o644``. The tree is replaced whole on every run, so no stale file survives. An existing folder is replaced
only when it is empty or an earlier tree (it holds ``.claude-plugin/plugin.json``), so a mistyped `--dist` cannot
wipe other work.
"""

from __future__ import annotations

import json
import posixpath
import re
import shutil
import struct
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import _common

#: The source repository's root. The tree must never hold it, so a mistaken `--dist` cannot remove it.
SOURCE_ROOT = Path(__file__).resolve().parent.parent

#: A generated file's mode: the same on every host, whatever its umask.
GENERATED_MODE = 0o644

Metadata = Mapping[str, Any]
Adapter = Callable[[Metadata, str], str]

#: Where the plugin icon sits in the tree. Claude Code's `icon` and Cursor's `logo` point here.
ICON_PATH = "assets/icon.png"
#: Where the generated install page sits in the tree. No page of the source folder may take this path.
INSTALL_PATH = "docs/install.md"
#: The target of an inline Markdown link or of a link definition.
_LINK = re.compile(r"\]\(([^)\s]+)[^)]*\)|^\[[^\]]+\]:\s*(\S+)", re.MULTILINE)
#: Anthropic's directory takes a square PNG of this many pixels a side, at least and at most, below this size.
ICON_MIN_SIDE = 512
ICON_MAX_SIDE = 2048
ICON_MAX_BYTES = 2 * 1024 * 1024
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def json_text(value: object) -> str:
    """JSON as every manifest of the tree is written: sorted keys, a two-space indent and a final newline."""
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def github_url(owner_name: str) -> str:
    """The web address of a GitHub repository named `owner/name`."""
    return f"https://github.com/{owner_name}"


def marketplace_json(metadata: Metadata, version: str) -> str:
    """`.claude-plugin/marketplace.json`: a marketplace of one plugin, whose source is the tree's own root.

    The entry holds no `version`: `plugin.json` sets it, and it wins.
    """
    del version  # the marketplace entry carries no version
    return json_text(
        {
            "name": metadata["marketplace_name"],
            "owner": {"name": metadata["owner"]},
            "description": metadata["description"],
            "plugins": [
                {
                    "name": metadata["plugin_name"],
                    "source": "./",
                    "description": metadata["description"],
                }
            ],
        }
    )


def _plugin_fields(metadata: Metadata, version: str) -> dict[str, Any]:
    """The plugin fields that Claude Code, Agent Plugins 1.0 and Cursor share, with the same meaning in each."""
    return {
        "name": metadata["plugin_name"],
        "version": version,
        "description": metadata["description"],
        "author": {"name": metadata["owner"]},
        "homepage": metadata["homepage"],
        "repository": github_url(metadata["repository"]),
        "license": metadata["license"],
        "keywords": list(metadata["keywords"]),
    }


def plugin_json(metadata: Metadata, version: str) -> str:
    """`.claude-plugin/plugin.json`: the plugin manifest of Claude Code and Anthropic's directory.

    It adds `displayName`, the name shown to users, and `icon`, the directory listing's icon.
    """
    return json_text({**_plugin_fields(metadata, version), "displayName": metadata["display_name"], "icon": ICON_PATH})


#: The schema that an Agent Plugins 1.0 `plugin.json` names in its required `$schema` key.
AGENT_PLUGINS_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"


def agent_plugin_json(metadata: Metadata, version: str) -> str:
    """`plugin.json` at the root: the Agent Plugins 1.0 manifest of GitHub Copilot CLI, Codex and Cursor.

    Its schema allows no key beyond its own list, so it holds the shared plugin fields and `$schema` only.
    """
    return json_text({"$schema": AGENT_PLUGINS_SCHEMA, **_plugin_fields(metadata, version)})


def gemini_extension_json(metadata: Metadata, version: str) -> str:
    """`gemini-extension.json`: the Gemini CLI extension manifest. Its skills load from `skills/`."""
    return json_text({"name": metadata["plugin_name"], "version": version, "description": metadata["description"]})


def cursor_plugin_json(metadata: Metadata, version: str) -> str:
    """`.cursor-plugin/plugin.json`: the Cursor plugin manifest, with the icon as its `logo`."""
    return json_text({**_plugin_fields(metadata, version), "logo": ICON_PATH})


#: Each generated manifest of the tree, in write order: its POSIX path in the tree and the function that writes it.
ADAPTERS: tuple[tuple[str, Adapter], ...] = (
    (".claude-plugin/marketplace.json", marketplace_json),
    (".claude-plugin/plugin.json", plugin_json),
    ("plugin.json", agent_plugin_json),
    ("gemini-extension.json", gemini_extension_json),
    (".cursor-plugin/plugin.json", cursor_plugin_json),
)


def skill_summary(skill_md: Path) -> str:
    """The first sentence of the `description` in a bundle's `SKILL.md` frontmatter."""
    text = skill_md.read_text(encoding="utf-8")
    end = text.find("\n---\n", 3)
    if not text.startswith("---\n") or end < 0:
        raise _common.ToolError(f"{skill_md}: no frontmatter block between two '---' lines")
    for line in text[4:end].splitlines():
        if line.startswith("description: "):
            description = line.removeprefix("description: ").strip()
            first, dot, _ = description.partition(". ")
            return first + "." if dot else description
    raise _common.ToolError(f"{skill_md}: the frontmatter has no description line")


def gh_skill_command(repository: str, tag: str, agent: str) -> str:
    """The `gh skill` command that installs every skill of `repository` at `tag` for one agent, at user scope."""
    return f"gh skill install {repository} --all --pin {tag} --agent {agent} --scope user"


def npx_skills_command(repository: str, tag: str, agent: str) -> str:
    """The `npx skills` command that installs every skill of `repository` at `tag` for one agent, globally."""
    return f"npx skills add {repository}@{tag} --skill '*' -g -a {agent} -y"


def install_text(metadata: Metadata, version: str, skills: Sequence[tuple[str, str]]) -> str:
    """The tree's `docs/install.md`: where it comes from, what each skill does, and the install command of each harness.

    `skills` holds each skill's name and its one-line summary. A command marked "checked" is shown in the
    harness's own docs; one marked "not yet run" combines documented flags in a way nobody has run yet.
    """
    repo = metadata["repository"]
    plugin = metadata["plugin_name"]
    market = metadata["marketplace_name"]
    source = metadata["source_repository"]
    tag = f"v{version}"
    skill_lines = "".join(f"- `{name}`: {summary}\n" for name, summary in skills)

    def either(agent: str) -> str:
        return f"`{gh_skill_command(repo, tag, agent)}` or `{npx_skills_command(repo, tag, agent)}`"

    rows = (
        (
            "Claude Code 2.1.292 or newer, one step",
            f"`claude plugin install {plugin} --marketplace {repo}`",
            "checked",
        ),
        (
            "Claude Code, two steps",
            f"`claude plugin marketplace add {repo}`, then `claude plugin install {plugin}@{market}`",
            "checked",
        ),
        (
            "GitHub CLI 2.90.0 or newer (`gh skill`, public preview)",
            f"`{gh_skill_command(repo, tag, 'claude-code')}`",
            "not yet run",
        ),
        (
            "`npx skills` (Node 22.20 or newer)",
            f"`{npx_skills_command(repo, tag, 'claude-code')}`",
            "not yet run",
        ),
        (
            "GitHub Copilot CLI",
            f"`copilot plugin install {repo}`",
            "checked",
        ),
        (
            "Gemini CLI, as an extension",
            f"`gemini extensions install {github_url(repo)} --ref {tag}`",
            "checked",
        ),
        (
            "Gemini CLI, as skills",
            f"`gemini skills install {github_url(repo)}.git --path skills`",
            "checked",
        ),
        (
            "Codex, as a plugin",
            f"`codex plugin marketplace add {repo} --ref {tag}`, then `codex plugin add {plugin}@{market}`",
            "not yet run",
        ),
        (
            "Codex, as skills",
            either("codex"),
            "not yet run",
        ),
        (
            "Cursor",
            either("cursor"),
            "not yet run",
        ),
        (
            "opencode",
            either("opencode"),
            "not yet run",
        ),
    )
    table = "".join(f"| {harness} | {command} | {status} |\n" for harness, command, status in rows)
    return (
        f"# Install {metadata['display_name']}\n"
        "\n"
        f"The release workflow of [{source}]({github_url(source)}) generates this repository. Do not edit it by "
        "hand: each release replaces it whole. Send a change to the source repository. "
        "The [front page](../README.md) says what the skills are for.\n"
        "\n"
        f"{metadata['description']} This tree is release {tag}.\n"
        "\n"
        f"[![skills.sh](https://skills.sh/b/{repo})](https://skills.sh/{repo})\n"
        "\n"
        "## The skills\n"
        "\n"
        f"{skill_lines}"
        "\n"
        "Each skill runs alone, from its own folder under `skills/`. Install both from the same release.\n"
        "\n"
        "## Prerequisites\n"
        "\n"
        "- Python 3.11 or newer, as `python3`.\n"
        "- git.\n"
        "\n"
        "## Install\n"
        "\n"
        "Run the command for your harness. Each one installs both skills.\n"
        "\n"
        "| Harness | Command | Status |\n"
        "| --- | --- | --- |\n"
        f"{table}"
        "\n"
        '"Checked" means the command is in the harness\'s own docs. "Not yet run" means each flag is documented, '
        "but nobody has run this combination yet.\n"
        "\n"
        f"- Claude Code installs the plugin `{plugin}` at user scope by default. To pin this release, add the "
        f"marketplace as `{repo}#{tag}`. Its skills are `/{plugin}:<skill name>`.\n"
        "- `gh skill` and `npx skills` serve other agents too: replace `claude-code` with `codex`, `cursor`, "
        "`gemini-cli`, `opencode` or `github-copilot`.\n"
        "- `gemini extensions install` pins this release with `--ref`. `gemini skills install` cannot pin a tag: it "
        "installs from the default branch.\n"
        "- Codex reads this tree's plugin manifests, but nobody has confirmed that its plugin install works end to "
        "end. Until then, the skills row is the safe path for Codex.\n"
        "- Cursor and opencode have no confirmed one-line install of their own. Install through `gh skill` or "
        "`npx skills`.\n"
        "\n"
        "## Licence\n"
        "\n"
        f"The skills are licensed {metadata['license']} (see `../LICENSE`). Install them at user scope or as a "
        "plugin. Do not commit them into a proprietary repository.\n"
    )


def png_size(data: bytes) -> tuple[int, int] | None:
    """The width and height of a PNG image, from its header; None when `data` is not a PNG."""
    if len(data) < 24 or not data.startswith(_PNG_SIGNATURE) or data[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def check_icon(icon_file: Path) -> bytes:
    """The bytes of the plugin icon, after the checks of Anthropic's directory: a square PNG, 512 to 2048 pixels a
    side, smaller than 2 MiB. Any other file stops the build."""
    try:
        data = icon_file.read_bytes()
    except OSError as exc:
        raise _common.ToolError(f"cannot read the plugin icon {icon_file}: {exc}") from exc
    size = png_size(data)
    if size is None:
        raise _common.ToolError(f"the plugin icon {icon_file} is not a PNG image")
    width, height = size
    if width != height or not ICON_MIN_SIDE <= width <= ICON_MAX_SIDE:
        raise _common.ToolError(
            f"the plugin icon {icon_file} is {width}x{height} pixels; it must be square, "
            f"{ICON_MIN_SIDE} to {ICON_MAX_SIDE} pixels a side"
        )
    if len(data) >= ICON_MAX_BYTES:
        raise _common.ToolError(f"the plugin icon {icon_file} is {len(data)} bytes; it must be under {ICON_MAX_BYTES}")
    return data


#: The file that marks a folder as an earlier distribution tree: only such a folder is replaced when it is not empty.
TREE_MARKER = ".claude-plugin/plugin.json"


def check_dist_dir(dist_dir: Path, bundle_dirs: Sequence[Path]) -> None:
    """Refuse a tree folder that the replace step would wreck: one that holds the source repository or a bundle,
    one inside a bundle, a path that is not a folder, or a non-empty folder that is not an earlier tree (it has no
    :data:`TREE_MARKER`)."""
    dist_dir = dist_dir.resolve()
    if SOURCE_ROOT.is_relative_to(dist_dir):
        raise _common.UsageError(f"--dist {dist_dir} holds the source repository; give a folder of its own")
    for bundle in bundle_dirs:
        bundle = bundle.resolve()
        if bundle.is_relative_to(dist_dir) or dist_dir.is_relative_to(bundle):
            raise _common.UsageError(f"--dist {dist_dir} overlaps the bundle {bundle}; give a folder of its own")
    if dist_dir.exists() and not dist_dir.is_dir():
        raise _common.UsageError(f"--dist {dist_dir} is not a folder")
    if dist_dir.is_dir() and any(dist_dir.iterdir()) and not (dist_dir / TREE_MARKER).is_file():
        raise _common.UsageError(
            f"--dist {dist_dir} is not empty and holds no {TREE_MARKER}, so it is not an earlier distribution tree; "
            "give an empty or new folder"
        )


def read_pages(pages_dir: Path) -> dict[str, str]:
    """The text of each page under `pages_dir`, by its path in the tree, which is its path in the folder.

    The folder has the layout of the tree. It holds a `README.md`, and other Markdown files under `docs/` only. A
    relative link must lead to another page of the folder or to the generated install page, so no published link
    breaks.
    """
    pages: dict[str, str] = {}
    for path in sorted(p for p in pages_dir.rglob("*") if not p.is_dir()):
        relative = path.relative_to(pages_dir).as_posix()
        if path.is_symlink() or path.suffix != ".md" or not (relative == "README.md" or relative.startswith("docs/")):
            raise _common.ToolError(f"{pages_dir} may hold README.md and docs/**/*.md only, not {relative}")
        if relative == INSTALL_PATH:
            raise _common.ToolError(f"{path}: the build generates {INSTALL_PATH}; give the page another name")
        pages[relative] = path.read_text(encoding="utf-8")
    if "README.md" not in pages:
        raise _common.ToolError(f"{pages_dir} holds no README.md, the front page of the distribution repository")
    for relative, text in pages.items():
        for inline, definition in _LINK.findall(text):
            target = (inline or definition).split("#")[0]
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(relative), target))
            if resolved not in pages and resolved != INSTALL_PATH:
                raise _common.ToolError(f"{pages_dir / relative}: the link {target} leads to no published page")
    return pages


def _write_generated(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(GENERATED_MODE)


def write_dist(
    dist_dir: Path,
    bundle_dirs: Sequence[Path],
    version: str,
    *,
    metadata: Metadata,
    license_file: Path,
    icon_file: Path,
    pages_dir: Path,
) -> list[str]:
    """Replace `dist_dir` whole with the distribution tree and return the POSIX path of each file in it, sorted.

    Each bundle goes to `skills/<bundle folder name>/`, file for file; `license_file`'s bytes become `LICENSE`, and
    `icon_file`'s bytes become :data:`ICON_PATH`, after :func:`check_icon`. Each page under `pages_dir` keeps its path,
    after :func:`read_pages`, and the install page is generated.
    """
    check_dist_dir(dist_dir, bundle_dirs)
    icon = check_icon(icon_file)
    pages = read_pages(pages_dir)
    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    dist_dir.mkdir(parents=True)
    skills: list[tuple[str, str]] = []
    for bundle in bundle_dirs:
        shutil.copytree(bundle, dist_dir / "skills" / bundle.name, copy_function=shutil.copy)
        skills.append((bundle.name, skill_summary(bundle / "SKILL.md")))
    (dist_dir / "LICENSE").write_bytes(license_file.read_bytes())
    (dist_dir / "LICENSE").chmod(GENERATED_MODE)
    (dist_dir / ICON_PATH).parent.mkdir(parents=True)
    (dist_dir / ICON_PATH).write_bytes(icon)
    (dist_dir / ICON_PATH).chmod(GENERATED_MODE)
    for relative, adapter in ADAPTERS:
        _write_generated(dist_dir / relative, adapter(metadata, version))
    for relative, text in pages.items():
        _write_generated(dist_dir / relative, text)
    _write_generated(dist_dir / INSTALL_PATH, install_text(metadata, version, skills))
    return sorted(p.relative_to(dist_dir).as_posix() for p in dist_dir.rglob("*") if p.is_file())
