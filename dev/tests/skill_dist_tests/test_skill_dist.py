# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The distribution tree (`build_skills.py --dist`): its layout, its manifests and its install page follow
`dev/skill-bundles.json` and the release version, each skill equals its bundle file for file, two builds agree
byte for byte, and no pointer skill or hidden folder of the source repository reaches it.

Builds for real, into a temporary folder, once per class: the tree is a copy of this repository's own bundles, so
a double would prove nothing.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import struct
import tempfile
import unittest
from pathlib import Path
from typing import Any, Sequence

import _dev_paths  # noqa: F401
import _common
import build_skills as bs
import skill_dist

#: The layout of the tree, as Claude Code's single-plugin repository shows it.
TOP_LEVEL = {
    "README.md",
    "LICENSE",
    ".claude-plugin",
    "skills",
    "plugin.json",
    "gemini-extension.json",
    ".cursor-plugin",
    "assets",
    "docs",
}
#: The hidden folders the tree may hold: each holds one harness's manifests.
MANIFEST_FOLDERS = {".claude-plugin", ".cursor-plugin"}
#: The keys an Agent Plugins 1.0 `plugin.json` may hold (`additionalProperties: false` in its schema).
AGENT_PLUGINS_KEYS = {
    "$schema",
    "name",
    "version",
    "description",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "extensions",
}
#: A Gemini CLI extension name: letters, digits and dashes only.
GEMINI_NAME = re.compile(r"[A-Za-z0-9-]+")
#: Anthropic's Claude Plugin Directory (claude.ai/directory/manage): at most 512 files per plugin bundle,
#: each non-image/non-font file under 256 KiB, and a README of at least 40 words.
#: Claude's skill ZIP uploader enforces at most 200 files per uploaded skill ZIP.
MAX_FILES = 512
MAX_FILE_BYTES = 256 * 1024
MAX_SKILL_FILES = 200
MIN_README_WORDS = 40


def tree(root: Path) -> dict[str, tuple[bytes, int]]:
    """Each file under `root` by its POSIX path: its bytes and its permission bits."""
    return {
        p.relative_to(root).as_posix(): (p.read_bytes(), p.stat().st_mode & 0o777)
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def call(argv: Sequence[str]) -> tuple[int, dict[str, Any]]:
    out, err = io.StringIO(), io.StringIO()
    code = _common.run_tool(bs.INFO, bs.handler, list(argv), stdout=out, stderr=err)
    return code, json.loads(out.getvalue())


def build_dist(root: Path) -> tuple[Path, list[Path], list[str]]:
    """Build both bundles under `root/skills` and the tree in `root/dist`; return the tree, the bundles, the files."""
    bundles = [bs.build_bundle(root / "skills"), bs.build_implement_bundle(root / "skills")]
    dist = root / "dist"
    files = skill_dist.write_dist(
        dist,
        bundles,
        bs.release_version(),
        metadata=bs.DISTRIBUTION,
        license_file=bs.LICENSE_CODE,
        icon_file=bs.REPO / bs.DISTRIBUTION["icon"],
        pages_dir=bs.PUBLISHED_PAGES,
    )
    return dist, bundles, files


class DistTreeTests(unittest.TestCase):
    _tmp: tempfile.TemporaryDirectory[str]
    tmp: Path
    dist: Path
    bundles: list[Path]
    files: list[str]

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._tmp.name)
        cls.dist, cls.bundles, cls.files = build_dist(cls.tmp)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def _json(self, relative: str) -> Any:
        return json.loads((self.dist / relative).read_text(encoding="utf-8"))

    def test_the_tree_holds_exactly_the_expected_entries(self) -> None:
        self.assertEqual({p.name for p in self.dist.iterdir()}, TOP_LEVEL)
        for folder in sorted(MANIFEST_FOLDERS):
            self.assertEqual(
                {p.relative_to(self.dist).as_posix() for p in (self.dist / folder).iterdir()},
                {relative for relative, _ in skill_dist.ADAPTERS if relative.startswith(folder + "/")},
                folder,
            )
        self.assertEqual({p.name for p in (self.dist / "skills").iterdir()}, {bs.BUNDLE_NAME, bs.IMPLEMENT_BUNDLE_NAME})
        self.assertEqual(self.files, sorted(tree(self.dist)))
        self.assertEqual(
            {relative for relative in self.files if not relative.startswith("skills/")},
            {
                "LICENSE",
                skill_dist.ICON_PATH,
                skill_dist.INSTALL_PATH,
                *skill_dist.read_pages(bs.PUBLISHED_PAGES),
                *(relative for relative, _ in skill_dist.ADAPTERS),
            },
        )
        self.assertEqual([p.name for p in (self.dist / "assets").iterdir()], ["icon.png"])

    def test_the_adapters_are_exactly_those_harness_facts_lists(self) -> None:
        self.assertEqual(
            [relative for relative, _ in skill_dist.ADAPTERS],
            [
                ".claude-plugin/marketplace.json",
                ".claude-plugin/plugin.json",
                "plugin.json",
                "gemini-extension.json",
                ".cursor-plugin/plugin.json",
            ],
        )
        for absent in (".agents", ".codex-plugin", ".cursor-plugin/marketplace.json"):
            self.assertFalse((self.dist / absent).exists(), absent)

    def test_each_skill_equals_its_bundle_file_for_file(self) -> None:
        for bundle in self.bundles:
            with self.subTest(bundle=bundle.name):
                self.assertEqual(tree(self.dist / "skills" / bundle.name), tree(bundle))

    def test_the_licence_is_the_bytes_of_license_code(self) -> None:
        self.assertEqual((self.dist / "LICENSE").read_bytes(), bs.LICENSE_CODE.read_bytes())

    def test_generated_files_have_a_fixed_mode(self) -> None:
        pages = skill_dist.read_pages(bs.PUBLISHED_PAGES)
        fixed = ("LICENSE", skill_dist.ICON_PATH, skill_dist.INSTALL_PATH, *pages, *(r for r, _ in skill_dist.ADAPTERS))
        for relative in fixed:
            self.assertEqual((self.dist / relative).stat().st_mode & 0o777, skill_dist.GENERATED_MODE, relative)

    def test_the_marketplace_lists_one_plugin_at_the_root(self) -> None:
        meta = bs.load_manifest()["distribution"]
        self.assertEqual(
            self._json(".claude-plugin/marketplace.json"),
            {
                "name": meta["marketplace_name"],
                "owner": {"name": meta["owner"]},
                "description": meta["description"],
                "plugins": [{"name": meta["plugin_name"], "source": "./", "description": meta["description"]}],
            },
        )

    def test_the_plugin_manifest_takes_every_value_from_the_metadata(self) -> None:
        meta = bs.load_manifest()["distribution"]
        self.assertEqual(
            self._json(".claude-plugin/plugin.json"),
            {
                "name": meta["plugin_name"],
                "version": bs.release_version(),
                "description": meta["description"],
                "author": {"name": meta["owner"]},
                "homepage": meta["homepage"],
                "repository": f"https://github.com/{meta['repository']}",
                "license": meta["license"],
                "keywords": meta["keywords"],
                "displayName": meta["display_name"],
                "icon": "assets/icon.png",
            },
        )

    def test_the_icon_is_the_bytes_of_the_source_icon(self) -> None:
        source = bs.REPO / bs.DISTRIBUTION["icon"]
        self.assertEqual((self.dist / skill_dist.ICON_PATH).read_bytes(), source.read_bytes())
        self.assertEqual(skill_dist.png_size(source.read_bytes()), (512, 512))

    def _plugin_fields(self) -> dict[str, Any]:
        meta = bs.load_manifest()["distribution"]
        return {
            "name": meta["plugin_name"],
            "version": bs.release_version(),
            "description": meta["description"],
            "author": {"name": meta["owner"]},
            "homepage": meta["homepage"],
            "repository": f"https://github.com/{meta['repository']}",
            "license": meta["license"],
            "keywords": meta["keywords"],
        }

    def test_the_agent_plugins_manifest_takes_every_value_from_the_metadata(self) -> None:
        plugin = self._json("plugin.json")
        self.assertEqual(
            plugin,
            {"$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json", **self._plugin_fields()},
        )
        self.assertLessEqual(set(plugin), AGENT_PLUGINS_KEYS)
        self.assertEqual(set(plugin["author"]), {"name"})

    def test_the_gemini_extension_takes_every_value_from_the_metadata(self) -> None:
        meta = bs.load_manifest()["distribution"]
        self.assertEqual(
            self._json("gemini-extension.json"),
            {"name": meta["plugin_name"], "version": bs.release_version(), "description": meta["description"]},
        )

    def test_the_gemini_extension_name_holds_letters_digits_and_dashes_only(self) -> None:
        meta = bs.load_manifest()["distribution"]
        self.assertRegex(meta["plugin_name"], GEMINI_NAME)
        self.assertIsNotNone(GEMINI_NAME.fullmatch(self._json("gemini-extension.json")["name"]))

    def test_the_cursor_manifest_takes_every_value_from_the_metadata_and_its_logo_is_the_icon(self) -> None:
        cursor = self._json(".cursor-plugin/plugin.json")
        self.assertEqual(cursor, {**self._plugin_fields(), "logo": "assets/icon.png"})
        self.assertTrue((self.dist / cursor["logo"]).is_file())
        self.assertRegex(cursor["name"], r"^[a-z0-9]+(?:-[a-z0-9]+)*\Z")

    def test_every_manifest_with_a_version_has_the_release_version(self) -> None:
        versions: dict[str, str] = {}
        for relative, _ in skill_dist.ADAPTERS:
            data = self._json(relative)
            if "version" in data:
                versions[relative] = data["version"]
        self.assertEqual(
            set(versions),
            {".claude-plugin/plugin.json", "plugin.json", "gemini-extension.json", ".cursor-plugin/plugin.json"},
        )
        self.assertEqual(set(versions.values()), {bs.release_version()})

    def test_the_plugin_version_is_the_release_version(self) -> None:
        released = json.loads((bs.REPO / ".release-please-manifest.json").read_text(encoding="utf-8"))["."]
        self.assertEqual(self._json(".claude-plugin/plugin.json")["version"], released)
        self.assertEqual(bs.release_version(), released)

    def test_each_manifest_is_sorted_json_with_a_final_newline(self) -> None:
        for relative, _ in skill_dist.ADAPTERS:
            text = (self.dist / relative).read_text(encoding="utf-8")
            self.assertEqual(text, json.dumps(json.loads(text), indent=2, sort_keys=True, ensure_ascii=False) + "\n")

    def test_the_install_page_names_its_source_each_skill_and_each_install_command(self) -> None:
        meta = bs.load_manifest()["distribution"]
        readme = (self.dist / skill_dist.INSTALL_PATH).read_text(encoding="utf-8")
        first = readme.split("\n\n")[1]
        self.assertIn(f"https://github.com/{meta['source_repository']}", first)
        self.assertIn("Do not edit it by hand", first)
        for name in (bs.BUNDLE_NAME, bs.IMPLEMENT_BUNDLE_NAME):
            self.assertIn(f"- `{name}`: ", readme)
        tag = f"v{bs.release_version()}"
        repo, plugin = meta["repository"], meta["plugin_name"]
        for command in (
            f"claude plugin install {plugin} --marketplace {repo}",
            f"claude plugin marketplace add {repo}",
            f"claude plugin install {plugin}@{meta['marketplace_name']}",
            f"gh skill install {repo} --all --pin {tag}",
            f"npx skills add {repo}@{tag}",
            f"gemini skills install https://github.com/{repo}.git --path skills",
        ):
            self.assertIn(command, readme)
        self.assertIn("not yet run", readme)
        self.assertIn("Python 3.11 or newer", readme)
        self.assertIn(meta["license"], readme)
        self.assertIn("proprietary repository", readme)

    def test_the_install_page_lists_each_adapter_harness_with_its_status(self) -> None:
        meta = bs.load_manifest()["distribution"]
        readme = (self.dist / skill_dist.INSTALL_PATH).read_text(encoding="utf-8")
        rows = {line.split(" | ")[0].removeprefix("| "): line for line in readme.splitlines() if line.startswith("| ")}
        tag = f"v{bs.release_version()}"
        repo, plugin, market = meta["repository"], meta["plugin_name"], meta["marketplace_name"]
        expected = {
            "GitHub Copilot CLI": (f"`copilot plugin install {repo}`", "checked"),
            "Gemini CLI, as an extension": (
                f"`gemini extensions install https://github.com/{repo} --ref {tag}`",
                "checked",
            ),
            "Codex, as a plugin": (
                f"`codex plugin marketplace add {repo} --ref {tag}`, then `codex plugin add {plugin}@{market}`",
                "not yet run",
            ),
        }
        for agent, harness in (("codex", "Codex, as skills"), ("cursor", "Cursor"), ("opencode", "opencode")):
            expected[harness] = (
                f"`gh skill install {repo} --all --pin {tag} --agent {agent} --scope user` or "
                f"`npx skills add {repo}@{tag} --skill '*' -g -a {agent} -y`",
                "not yet run",
            )
        for harness, (command, status) in expected.items():
            with self.subTest(harness=harness):
                self.assertEqual(rows[harness], f"| {harness} | {command} | {status} |")
        checked = {harness for harness, row in rows.items() if row.endswith("| checked |")}
        self.assertEqual(
            checked,
            {
                "Claude Code 2.1.292 or newer, one step",
                "Claude Code, two steps",
                "GitHub Copilot CLI",
                "Gemini CLI, as an extension",
                "Gemini CLI, as skills",
            },
        )
        self.assertIn("nobody has confirmed that its plugin install works end to end", readme)
        self.assertIn("Cursor and opencode have no confirmed one-line install of their own", readme)

    def test_the_install_page_carries_the_skills_sh_badge_and_no_other(self) -> None:
        repo = bs.load_manifest()["distribution"]["repository"]
        readme = (self.dist / skill_dist.INSTALL_PATH).read_text(encoding="utf-8")
        badge = f"[![skills.sh](https://skills.sh/b/{repo})](https://skills.sh/{repo})"
        self.assertIn(f"\n\n{badge}\n\n", readme)
        self.assertEqual(readme.count("[!["), 1)

    def test_each_page_equals_its_source(self) -> None:
        sources = {p.relative_to(bs.PUBLISHED_PAGES).as_posix() for p in bs.PUBLISHED_PAGES.rglob("*.md")}
        self.assertIn("README.md", sources)
        self.assertIn("docs/what-changes-in-your-repository.md", sources)
        for relative in sources:
            with self.subTest(page=relative):
                self.assertEqual((self.dist / relative).read_bytes(), (bs.PUBLISHED_PAGES / relative).read_bytes())

    def test_the_front_page_leads_to_the_generated_install_page(self) -> None:
        repo = bs.load_manifest()["distribution"]["repository"]
        front = (self.dist / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"https://github.com/{repo}/blob/main/{skill_dist.INSTALL_PATH}", front)

    def test_no_pointer_skill_and_no_hidden_folder_reaches_the_tree(self) -> None:
        for relative in self.files:
            parts = relative.split("/")
            self.assertNotIn(".claude", parts, relative)
            hidden = [p for p in parts if p.startswith(".") and p not in MANIFEST_FOLDERS]
            self.assertEqual(hidden, [], relative)
        pointers = [p for p in (bs.REPO / ".claude" / "skills").rglob("*") if p.is_file()]
        self.assertTrue(pointers, "the source repository keeps its pointer skills")
        pointer_digests = {hashlib.sha256(p.read_bytes()).hexdigest() for p in pointers}
        for relative, (data, _) in tree(self.dist).items():
            self.assertNotIn(hashlib.sha256(data).hexdigest(), pointer_digests, relative)

    def test_nothing_of_the_host_reaches_a_file(self) -> None:
        for marker in (str(self.tmp).encode(), str(bs.REPO).encode()):
            for relative, (data, _) in tree(self.dist).items():
                self.assertNotIn(marker, data, relative)

    def test_the_tree_fits_the_limits_of_anthropics_directory(self) -> None:
        self.assertLessEqual(len(self.files), MAX_FILES)
        for relative in self.files:
            self.assertLess((self.dist / relative).stat().st_size, MAX_FILE_BYTES, relative)
        words = (self.dist / "README.md").read_text(encoding="utf-8").split()
        self.assertGreaterEqual(len(words), MIN_README_WORDS)

    def test_each_skill_bundle_fits_claudes_zip_file_limit(self) -> None:
        for bundle in self.bundles:
            entries = list(bundle.rglob("*"))
            files = [p for p in entries if p.is_file()]
            self.assertLessEqual(len(files), MAX_SKILL_FILES, f"{bundle.name}: {len(files)} files")
            # Count folders + root folder too, so the cap holds even if an uploader counts directory entries.
            self.assertLessEqual(len(entries) + 1, MAX_SKILL_FILES, f"{bundle.name}: {len(entries) + 1} entries")

    def test_a_second_build_agrees_byte_for_byte(self) -> None:
        again = self.tmp / "again"
        skill_dist.write_dist(
            again,
            self.bundles,
            bs.release_version(),
            metadata=bs.DISTRIBUTION,
            license_file=bs.LICENSE_CODE,
            icon_file=bs.REPO / bs.DISTRIBUTION["icon"],
            pages_dir=bs.PUBLISHED_PAGES,
        )
        self.assertEqual(tree(again), tree(self.dist))

    def test_a_build_into_a_used_folder_leaves_no_stale_file(self) -> None:
        used = self.tmp / "used"
        (used / "skills" / "old-skill").mkdir(parents=True)
        (used / "skills" / "old-skill" / "SKILL.md").write_text("stale\n", encoding="utf-8")
        (used / "stray.txt").write_text("stale\n", encoding="utf-8")
        # An earlier tree: only a folder that holds the tree marker is replaced.
        (used / skill_dist.TREE_MARKER).parent.mkdir()
        (used / skill_dist.TREE_MARKER).write_text("{}\n", encoding="utf-8")
        skill_dist.write_dist(
            used,
            self.bundles,
            bs.release_version(),
            metadata=bs.DISTRIBUTION,
            license_file=bs.LICENSE_CODE,
            icon_file=bs.REPO / bs.DISTRIBUTION["icon"],
            pages_dir=bs.PUBLISHED_PAGES,
        )
        self.assertEqual(tree(used), tree(self.dist))

    def test_the_module_holds_no_skill_or_licence_text(self) -> None:
        source = Path(skill_dist.__file__).read_text(encoding="utf-8")
        licence_lines = [line for line in bs.LICENSE_CODE.read_text(encoding="utf-8").splitlines() if len(line) > 40]
        self.assertTrue(licence_lines)
        for line in licence_lines[:20]:
            self.assertNotIn(line.strip(), source)
        for bundle in self.bundles:
            self.assertNotIn(skill_dist.skill_summary(bundle / "SKILL.md"), source)


class PageTests(unittest.TestCase):
    """The build refuses a page folder that would publish a broken or a misplaced page."""

    def _read(self, pages: dict[str, str]) -> dict[str, str]:
        with tempfile.TemporaryDirectory() as tmp:
            for relative, text in pages.items():
                path = Path(tmp) / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            return skill_dist.read_pages(Path(tmp))

    def test_links_between_pages_and_to_the_install_page_are_accepted(self) -> None:
        pages = {
            "README.md": "[a](docs/a.md#part) [b](https://example.org/x.md) [c](#here) [i][install]\n\n[install]: docs/install.md\n",
            "docs/a.md": "[up](../README.md) [install](install.md)\n",
        }
        self.assertEqual(self._read(pages), pages)

    def test_a_bad_folder_is_refused(self) -> None:
        cases = {
            "no front page": ({"docs/a.md": "text\n"}, "holds no README.md"),
            "a broken inline link": ({"README.md": "[a](docs/gone.md)\n"}, "docs/gone.md"),
            "a broken link definition": ({"README.md": "[a][b]\n\n[b]: docs/gone.md\n"}, "docs/gone.md"),
            "a link out of the tree": ({"README.md": "[a](../../AGENTS.md)\n"}, "leads to no published page"),
            "the generated page": ({"README.md": "x\n", skill_dist.INSTALL_PATH: "x\n"}, "generates"),
            "a page outside docs/": ({"README.md": "x\n", "skills/a.md": "x\n"}, "not skills/a.md"),
            "a file that is no page": ({"README.md": "x\n", "docs/a.txt": "x\n"}, "not docs/a.txt"),
        }
        for name, (pages, message) in cases.items():
            with self.subTest(name), self.assertRaisesRegex(_common.ToolError, re.escape(message)):
                self._read(pages)


class AdapterTests(unittest.TestCase):
    """Each generated file follows the metadata it is given: change a value in a copy and the output changes."""

    def _changed(self) -> dict[str, Any]:
        meta = dict(bs.load_manifest()["distribution"])
        for key in bs.DISTRIBUTION_TEXT_KEYS:
            meta[key] = f"changed-{key}"
        meta["repository"] = "Changed/distribution"
        meta["source_repository"] = "Changed/source"
        meta["homepage"] = "https://example.org/changed"
        meta["keywords"] = ["changed-keyword"]
        return meta

    def test_the_plugin_manifest_follows_the_metadata(self) -> None:
        meta = self._changed()
        plugin = json.loads(skill_dist.plugin_json(meta, "9.8.7"))
        self.assertEqual(plugin["name"], meta["plugin_name"])
        self.assertEqual(plugin["displayName"], meta["display_name"])
        self.assertEqual(plugin["version"], "9.8.7")
        self.assertEqual(plugin["description"], meta["description"])
        self.assertEqual(plugin["author"], {"name": meta["owner"]})
        self.assertEqual(plugin["homepage"], meta["homepage"])
        self.assertEqual(plugin["repository"], "https://github.com/Changed/distribution")
        self.assertEqual(plugin["license"], meta["license"])
        self.assertEqual(plugin["keywords"], meta["keywords"])

    def test_the_new_adapters_follow_the_metadata_and_the_version(self) -> None:
        meta = self._changed()
        shared = json.loads(skill_dist.plugin_json(meta, "9.8.7"))
        self.assertEqual(shared.pop("icon"), skill_dist.ICON_PATH)
        self.assertEqual(shared.pop("displayName"), meta["display_name"])
        agent = json.loads(skill_dist.agent_plugin_json(meta, "9.8.7"))
        self.assertEqual(agent.pop("$schema"), skill_dist.AGENT_PLUGINS_SCHEMA)
        self.assertEqual(agent, shared)
        cursor = json.loads(skill_dist.cursor_plugin_json(meta, "9.8.7"))
        self.assertEqual(cursor.pop("logo"), skill_dist.ICON_PATH)
        self.assertEqual(cursor, shared)
        self.assertEqual(
            json.loads(skill_dist.gemini_extension_json(meta, "9.8.7")),
            {"name": meta["plugin_name"], "version": "9.8.7", "description": meta["description"]},
        )

    def test_a_plugin_name_that_a_manifest_refuses_stops_the_build(self) -> None:
        data = json.loads(bs.BUNDLES_FILE.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "skill-bundles.json"
            for bad in ("Agentic-Readiness", "agentic_readiness", "agentic.readiness", "-agentic", "agentic--x"):
                data["distribution"]["plugin_name"] = bad
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.subTest(name=bad), self.assertRaises(_common.ToolError):
                    bs.load_manifest(path)
            data["distribution"]["plugin_name"] = "agentic-readiness-2"
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(bs.load_manifest(path)["distribution"]["plugin_name"], "agentic-readiness-2")

    def test_the_marketplace_follows_the_metadata_and_carries_no_version(self) -> None:
        meta = self._changed()
        market = json.loads(skill_dist.marketplace_json(meta, "9.8.7"))
        self.assertEqual(market["name"], meta["marketplace_name"])
        self.assertEqual(market["owner"], {"name": meta["owner"]})
        self.assertEqual(
            market["plugins"], [{"name": meta["plugin_name"], "source": "./", "description": meta["description"]}]
        )
        self.assertNotIn("9.8.7", json.dumps(market))

    def test_the_install_page_follows_the_metadata_and_the_version(self) -> None:
        meta = self._changed()
        readme = skill_dist.install_text(meta, "9.8.7", [("one-skill", "Does one thing.")])
        for key in ("display_name", "description", "license", "plugin_name", "marketplace_name"):
            self.assertIn(meta[key], readme, key)
        self.assertIn("https://github.com/Changed/source", readme)
        self.assertIn("Changed/distribution#v9.8.7", readme)
        self.assertIn("- `one-skill`: Does one thing.", readme)
        self.assertNotIn("Nistapp", readme)

    def test_the_summary_is_the_first_sentence_of_the_description(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp) / "SKILL.md"
            skill.write_text("---\nname: x\ndescription: First part. Second part.\n---\n\n# X\n", encoding="utf-8")
            self.assertEqual(skill_dist.skill_summary(skill), "First part.")
            skill.write_text("---\nname: x\ndescription: Only one\n---\n", encoding="utf-8")
            self.assertEqual(skill_dist.skill_summary(skill), "Only one")
            for text in ("no frontmatter\n", "---\nname: x\n---\n"):
                skill.write_text(text, encoding="utf-8")
                with self.assertRaises(_common.ToolError):
                    skill_dist.skill_summary(skill)


class DistDirTests(unittest.TestCase):
    """The replace step never removes the source repository or a bundle."""

    def test_a_folder_that_holds_the_repository_is_refused(self) -> None:
        for folder in (bs.REPO, bs.REPO.parent):
            with self.assertRaises(_common.UsageError):
                skill_dist.check_dist_dir(folder, ())
        self.assertTrue((bs.REPO / "dev" / "skill_dist.py").is_file())

    def test_a_folder_that_overlaps_a_bundle_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "skills" / bs.BUNDLE_NAME
            for folder in (Path(tmp) / "skills", bundle, bundle / "inside"):
                with self.assertRaises(_common.UsageError):
                    skill_dist.check_dist_dir(folder, (bundle,))
            skill_dist.check_dist_dir(Path(tmp) / "dist", (bundle,))

    def test_a_non_empty_folder_that_is_not_a_tree_is_refused_and_kept(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "work"
            (folder / ".claude-plugin").mkdir(parents=True)
            (folder / "notes.txt").write_text("keep me\n", encoding="utf-8")
            with self.assertRaises(_common.UsageError):
                skill_dist.check_dist_dir(folder, ())
            with self.assertRaises(_common.UsageError):
                skill_dist.write_dist(
                    folder,
                    (),
                    bs.release_version(),
                    metadata=bs.DISTRIBUTION,
                    license_file=bs.LICENSE_CODE,
                    icon_file=bs.REPO / bs.DISTRIBUTION["icon"],
                    pages_dir=bs.PUBLISHED_PAGES,
                )
            self.assertEqual((folder / "notes.txt").read_text(encoding="utf-8"), "keep me\n")

    def test_an_empty_folder_and_an_earlier_tree_are_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty"
            empty.mkdir()
            skill_dist.check_dist_dir(empty, ())
            earlier = Path(tmp) / "earlier"
            (earlier / skill_dist.TREE_MARKER).parent.mkdir(parents=True)
            (earlier / skill_dist.TREE_MARKER).write_text("{}\n", encoding="utf-8")
            (earlier / "stray.txt").write_text("stale\n", encoding="utf-8")
            skill_dist.check_dist_dir(earlier, ())

    def test_a_file_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "dist"
            file.write_text("x\n", encoding="utf-8")
            with self.assertRaises(_common.UsageError):
                skill_dist.check_dist_dir(file, ())


class HandlerTests(unittest.TestCase):
    """`build_skills.py --dist`: the path and count it reports, and all three flags at once."""

    _tmp: tempfile.TemporaryDirectory[str]
    tmp: Path
    first: tuple[int, dict[str, Any]]

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._tmp.name)
        cls.first = call(
            [
                "--out-dir",
                str(cls.tmp / "a" / "skills"),
                "--archive",
                str(cls.tmp / "a" / "zips"),
                "--tag",
                "v9.9.9",
                "--dist",
                str(cls.tmp / "a" / "dist"),
            ]
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_dist_reports_its_path_and_file_count(self) -> None:
        code, envelope = self.first
        self.assertEqual(code, 0, envelope)
        dist = self.tmp / "a" / "dist"
        self.assertEqual(envelope["data"]["dist"], {"path": str(dist.resolve()), "files": len(tree(dist))})

    def test_the_three_flags_work_together(self) -> None:
        code, envelope = self.first
        self.assertEqual(code, 0, envelope)
        self.assertTrue(Path(envelope["data"]["archive"]).is_file())
        for bundle in envelope["data"]["bundles"]:
            self.assertEqual(
                tree(self.tmp / "a" / "dist" / "skills" / bundle["name"]), tree(Path(bundle["bundle"])), bundle["name"]
            )

    def test_two_full_builds_agree_byte_for_byte(self) -> None:
        code, envelope = call(["--out-dir", str(self.tmp / "b" / "skills"), "--dist", str(self.tmp / "b" / "dist")])
        self.assertEqual(code, 0, envelope)
        self.assertNotIn("archive", envelope["data"]["bundles"][0])
        self.assertEqual(tree(self.tmp / "b" / "dist"), tree(self.tmp / "a" / "dist"))

    def test_without_dist_no_tree_is_reported(self) -> None:
        code, envelope = call(["--out-dir", str(self.tmp / "c" / "skills")])
        self.assertEqual(code, 0, envelope)
        self.assertNotIn("dist", envelope["data"])

    def test_a_dist_that_overlaps_the_bundles_is_a_usage_error(self) -> None:
        out = self.tmp / "d" / "skills"
        for dist in (out, out / bs.BUNDLE_NAME):
            code, envelope = call(["--out-dir", str(out), "--dist", str(dist)])
            self.assertEqual(code, 1, dist)
            self.assertFalse(envelope["ok"])
        self.assertFalse(out.exists())

    def test_a_dist_that_is_not_an_earlier_tree_is_a_usage_error(self) -> None:
        dist = self.tmp / "e" / "dist"
        dist.mkdir(parents=True)
        (dist / "notes.txt").write_text("keep me\n", encoding="utf-8")
        code, envelope = call(["--out-dir", str(self.tmp / "e" / "skills"), "--dist", str(dist)])
        self.assertEqual(code, 1, envelope)
        self.assertFalse(envelope["ok"])
        self.assertEqual(sorted(p.name for p in dist.iterdir()), ["notes.txt"])


class IconTests(unittest.TestCase):
    """`check_icon` takes only what Anthropic's directory takes: a square PNG, 512 to 2048 pixels a side, < 2 MiB."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def _png(self, width: int, height: int, extra: int = 0) -> Path:
        header = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", width, height)
        path = self.tmp / f"{width}x{height}-{extra}.png"
        path.write_bytes(header + bytes(5 + extra))
        return path

    def test_a_square_png_in_range_is_taken(self) -> None:
        for side in (512, 1024, 2048):
            with self.subTest(side=side):
                path = self._png(side, side)
                self.assertEqual(skill_dist.check_icon(path), path.read_bytes())

    def test_a_wrong_size_is_refused(self) -> None:
        for width, height in ((511, 511), (2049, 2049), (512, 600), (32, 32)):
            with self.subTest(size=(width, height)), self.assertRaisesRegex(_common.ToolError, "square"):
                skill_dist.check_icon(self._png(width, height))

    def test_a_file_of_two_mib_or_more_is_refused(self) -> None:
        with self.assertRaisesRegex(_common.ToolError, "under"):
            skill_dist.check_icon(self._png(512, 512, extra=skill_dist.ICON_MAX_BYTES))

    def test_a_file_that_is_not_a_png_is_refused(self) -> None:
        other = self.tmp / "icon.png"
        other.write_bytes(b"<svg xmlns='http://www.w3.org/2000/svg'/>")
        with self.assertRaisesRegex(_common.ToolError, "not a PNG"):
            skill_dist.check_icon(other)
        self.assertIsNone(skill_dist.png_size(b"\x89PNG"))

    def test_a_missing_file_is_refused(self) -> None:
        with self.assertRaisesRegex(_common.ToolError, "cannot read"):
            skill_dist.check_icon(self.tmp / "missing.png")

    def test_a_bad_icon_stops_the_build_before_the_tree_is_touched(self) -> None:
        dist = self.tmp / "dist"
        with self.assertRaisesRegex(_common.ToolError, "square"):
            skill_dist.write_dist(
                dist,
                [],
                "1.2.3",
                metadata=bs.DISTRIBUTION,
                license_file=bs.LICENSE_CODE,
                icon_file=self._png(32, 32),
                pages_dir=bs.PUBLISHED_PAGES,
            )
        self.assertFalse(dist.exists())


if __name__ == "__main__":
    unittest.main()
