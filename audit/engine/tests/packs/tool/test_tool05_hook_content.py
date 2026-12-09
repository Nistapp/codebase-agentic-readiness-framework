# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`TOOL-05` passes a wired hook chain only when one of its hooks runs a check (ruleset 2026-12-04.5).

An empty hook, a hook that only prints, exits or reads the branch, and a `lint-staged` call whose configuration
runs nothing are no check. The greenfield scaffold's husky hooks and this repository's `lefthook.yml` pass.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import support  # noqa: E402

from audit.rules.checks.tool import check_tool05 as CHECK  # noqa: E402
from audit.rules.checks.tool.tool_05 import _command, _segments, _shell_checks  # noqa: E402
from audit.rules.registry import REGISTRY_BY_ID  # noqa: E402
from audit.scan import build_inventory  # noqa: E402
from audit.stack import detect_stack  # noqa: E402

CHECK_ID = "TOOL-05"
REPO_ROOT = Path(__file__).resolve().parents[5]

PACKAGE_WITH_HUSKY = json.dumps({"name": "x", "private": True, "scripts": {"prepare": "husky"}})

GUARD_ONLY = """#!/bin/sh
. "$(dirname -- "$0")/_/husky.sh"
# Stop a commit on main.
branch="$(git branch --show-current)"
case "$branch" in
  main|dev)
    echo "Do not commit on '$branch'." >&2
    exit 1
    ;;
esac
echo "Remember to run the linter." 2>&1
exit 0
"""


def package(lint_staged: object | None = None) -> str:
    data: dict[str, object] = {"name": "x", "private": True, "scripts": {"prepare": "husky"}}
    if lint_staged is not None:
        data["lint-staged"] = lint_staged
    return json.dumps(data)


class Tool05HookContentTests(unittest.TestCase):
    def check(self, files: dict[str, str]) -> dict:
        """Run the check in-process on a repository built from ``files``."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel, text in files.items():
                support.write(root, rel, text)
            inventory = build_inventory(root)
            outcome = CHECK(
                spec=REGISTRY_BY_ID[CHECK_ID],
                target=None,
                inventory=inventory,
                stack=detect_stack(inventory),
                components=None,
                session=None,
            )
        return {
            "verdict": outcome.verdict.value,
            "summary": outcome.summary,
            "findings": [finding.to_dict() for finding in outcome.findings],
        }

    # -- husky --------------------------------------------------------------------------------------------------

    def test_a_husky_hook_that_only_guards_the_branch_and_prints_fails(self):
        check = self.check({"package.json": PACKAGE_WITH_HUSKY, ".husky/pre-commit": GUARD_ONLY})
        self.assertEqual(check["verdict"], "FAIL")
        self.assertEqual(check["summary"], "wired: .husky/ (referenced), but no hook runs a check")
        [finding] = check["findings"]
        self.assertEqual([e["path"] for e in finding["evidence"]], [".husky/pre-commit"])
        self.assertIn("runs no check", finding["statement"])

    def test_an_empty_husky_hook_fails(self):
        check = self.check({"package.json": PACKAGE_WITH_HUSKY, ".husky/pre-commit": "#!/bin/sh\n# nothing yet\n"})
        self.assertEqual(check["verdict"], "FAIL")

    def test_a_husky_hook_that_runs_a_linter_passes(self):
        check = self.check(
            {"package.json": PACKAGE_WITH_HUSKY, ".husky/pre-commit": GUARD_ONLY.replace("exit 0", "npx eslint .")}
        )
        self.assertEqual(check["verdict"], "PASS")
        self.assertEqual(check["summary"], "wired: .husky/ (referenced)")

    def test_a_commit_msg_hook_alone_is_a_check(self):
        check = self.check(
            {
                "package.json": PACKAGE_WITH_HUSKY,
                ".husky/pre-commit": GUARD_ONLY,
                ".husky/commit-msg": 'npx --no -- commitlint --edit "$1"\n',
            }
        )
        self.assertEqual(check["verdict"], "PASS")

    def test_a_husky_hook_that_only_prints_a_here_document_fails(self):
        hook = (
            "#!/bin/sh\ncat <<'EOF' >&2\nRun these before you commit:\n  npx eslint .\n  npx secretlint '**/*'\nEOF\n"
        )
        check = self.check({"package.json": PACKAGE_WITH_HUSKY, ".husky/pre-commit": hook})
        self.assertEqual(check["verdict"], "FAIL")

    def test_a_file_that_is_not_a_git_hook_is_not_read(self):
        check = self.check(
            {
                "package.json": PACKAGE_WITH_HUSKY,
                ".husky/pre-commit": GUARD_ONLY,
                ".husky/README.md": "npx eslint .\n",
            }
        )
        self.assertEqual(check["verdict"], "FAIL")

    # -- lint-staged --------------------------------------------------------------------------------------------

    def test_lint_staged_running_secretlint_passes(self):
        check = self.check(
            {
                "package.json": package({"*": "secretlint", "*.ts": ["biome check --fix"]}),
                ".husky/pre-commit": "npx lint-staged\n",
            }
        )
        self.assertEqual(check["verdict"], "PASS")

    def test_lint_staged_that_only_prints_fails(self):
        check = self.check(
            {"package.json": package({"*": "echo staged"}), ".husky/pre-commit": "npx --no -- lint-staged\n"}
        )
        self.assertEqual(check["verdict"], "FAIL")

    def test_lint_staged_with_no_configuration_fails(self):
        check = self.check({"package.json": package(), ".husky/pre-commit": "exec npx lint-staged\n"})
        self.assertEqual(check["verdict"], "FAIL")

    def test_a_lint_staged_configuration_file_counts_on_presence(self):
        check = self.check(
            {
                "package.json": package(),
                ".lintstagedrc.yaml": "'*.ts': eslint --fix\n",
                ".husky/pre-commit": "npx lint-staged\n",
            }
        )
        self.assertEqual(check["verdict"], "PASS")

    # -- lefthook -----------------------------------------------------------------------------------------------

    def test_lefthook_that_only_prints_and_guards_fails(self):
        lefthook = (
            "pre-commit:\n"
            "  commands:\n"
            "    protected-branch:\n"
            "      run: >-\n"
            '        branch="$(git symbolic-ref --quiet --short HEAD || true)";\n'
            "        case \"$branch\" in main) echo 'no' >&2; exit 1;; esac\n"
            "    hello:\n"
            '      run: "true"\n'
            "lint:\n"
            "  commands:\n"
            "    eslint:\n"
            "      run: npx eslint .\n"
        )
        check = self.check({"lefthook.yml": lefthook})
        self.assertEqual(check["verdict"], "FAIL")
        self.assertEqual(check["summary"], "wired: lefthook.yml, but no hook runs a check")

    def test_lefthook_with_a_job_list_passes(self):
        check = self.check({"lefthook.yml": "pre-commit:\n  jobs:\n    - name: lint\n      run: make lint\n"})
        self.assertEqual(check["verdict"], "PASS")

    def test_lefthook_with_a_script_passes(self):
        check = self.check({"lefthook.yml": "commit-msg:\n  scripts:\n    check.sh:\n      runner: bash\n"})
        self.assertEqual(check["verdict"], "PASS")
        check = self.check(
            {"lefthook.yml": 'pre-commit:\n  scripts:\n    # a comment\n    "lint.sh":\n      runner: sh\n'}
        )
        self.assertEqual(check["verdict"], "PASS")
        check = self.check({"lefthook.yml": "commit-msg:\n  jobs:\n    - script: check.sh\n      runner: bash\n"})
        self.assertEqual(check["verdict"], "PASS")

    def test_a_lefthook_scripts_map_outside_a_git_hook_stage_is_no_check(self):
        check = self.check(
            {"lefthook.yml": "pre-commit:\n  parallel: true\nlint:\n  scripts:\n    check.sh:\n      runner: bash\n"}
        )
        self.assertEqual(check["verdict"], "FAIL")
        self.assertEqual(check["summary"], "wired: lefthook.yml, but no hook runs a check")

    def test_an_empty_lefthook_scripts_map_is_no_check(self):
        check = self.check({"lefthook.yml": "pre-commit:\n  scripts:\n  parallel: true\n"})
        self.assertEqual(check["verdict"], "FAIL")

    def test_lefthook_that_extends_a_remote_config_is_unknown(self):
        check = self.check({"lefthook.yml": "extends:\n  - shared/lefthook.yml\npre-commit:\n  parallel: true\n"})
        self.assertEqual(check["verdict"], "UNKNOWN")

    def test_this_repositorys_lefthook_passes(self):
        check = self.check({"lefthook.yml": (REPO_ROOT / "lefthook.yml").read_text(encoding="utf-8")})
        self.assertEqual(check["verdict"], "PASS")

    # -- pre-commit ---------------------------------------------------------------------------------------------

    def test_pre_commit_with_only_the_branch_guard_and_an_echo_fails(self):
        config = (
            "repos:\n"
            "  - repo: https://github.com/pre-commit/pre-commit-hooks\n"
            "    rev: v5.0.0\n"
            "    hooks:\n"
            "      - id: no-commit-to-branch\n"
            "        args: [--branch, main]\n"
            "  - repo: local\n"
            "    hooks:\n"
            "      - name: reminder\n"
            "        id: reminder\n"
            "        entry: echo remember\n"
            "        language: system\n"
            "      - id: manual-lint\n"
            "        entry: npx eslint .\n"
            "        language: system\n"
            "        stages: [manual]\n"
        )
        check = self.check({".pre-commit-config.yaml": config})
        self.assertEqual(check["verdict"], "FAIL")
        self.assertEqual([e["path"] for e in check["findings"][0]["evidence"]], [".pre-commit-config.yaml"])

    def test_pre_commit_with_a_published_hook_passes(self):
        config = (
            "repos:\n"
            "  - repo: https://github.com/pre-commit/pre-commit-hooks\n"
            "    rev: v5.0.0\n"
            "    hooks:\n"
            "      - id: no-commit-to-branch\n"
            "      - id: detect-private-key\n"
        )
        self.assertEqual(self.check({".pre-commit-config.yaml": config})["verdict"], "PASS")

    def test_pre_commit_with_no_hooks_fails(self):
        self.assertEqual(self.check({".pre-commit-config.yaml": "repos: []\n"})["verdict"], "FAIL")

    # -- core.hooksPath -----------------------------------------------------------------------------------------

    def test_core_hookspath_reads_the_folder_it_names(self):
        files = {
            "package.json": json.dumps({"scripts": {"prepare": "git config core.hooksPath tools/hooks"}}),
            "tools/hooks/pre-commit": "#!/bin/sh\nexit 0\n",
            ".githooks/pre-commit": "#!/bin/sh\nmake lint\n",
        }
        self.assertEqual(self.check(files)["verdict"], "FAIL")
        files["tools/hooks/pre-commit"] = "#!/bin/sh\nmake lint\n"
        self.assertEqual(self.check(files)["verdict"], "PASS")

    def test_core_hookspath_from_a_variable_is_unknown(self):
        files = {
            "scripts/setup.sh": '#!/bin/sh\ngit config core.hooksPath "$HOOKS_DIR"\n',
            ".githooks/pre-commit": "#!/bin/sh\n",
        }
        self.assertEqual(self.check(files)["verdict"], "UNKNOWN")

    # -- the greenfield scaffold --------------------------------------------------------------------------------

    def test_the_greenfield_husky_hooks_pass(self):
        templates = REPO_ROOT / "greenfield" / "templates"
        check = self.check(
            {
                "package.json": (templates / "package.json").read_text(encoding="utf-8"),
                ".husky/pre-commit": (templates / "husky" / "pre-commit").read_text(encoding="utf-8"),
                ".husky/commit-msg": (templates / "husky" / "commit-msg").read_text(encoding="utf-8"),
            }
        )
        self.assertEqual(check["verdict"], "PASS")


class ShellCommandTests(unittest.TestCase):
    """The shell reader that decides which commands of a hook are checks."""

    def checks(self, text: str) -> list[str]:
        return [command for segment in _segments(text) if (command := _command(segment))]

    def test_output_exits_and_assignments_are_no_check(self):
        self.assertEqual(self.checks('echo "a; b && c" >&2; exit 1'), [])
        self.assertEqual(self.checks('files="$(git diff --cached --name-only)"'), [])
        self.assertEqual(self.checks('[ -z "$CI" ] && true || :'), [])
        self.assertEqual(self.checks("set -eu\nexport PATH=$PATH:node_modules/.bin"), [])

    def test_a_command_after_a_prefix_or_an_assignment_is_a_check(self):
        self.assertEqual(self.checks("if npx eslint .; then echo ok; fi"), ["npx eslint ."])
        self.assertEqual(self.checks("CI=1 npm test"), ["npm test"])
        self.assertEqual(self.checks("main|dev) make lint ;;"), ["make lint"])

    def test_a_comment_is_dropped_but_a_hash_inside_a_word_is_not(self):
        self.assertEqual(self.checks("# npx eslint ."), [])
        self.assertEqual(self.checks("echo ${#x} # make lint"), [])

    def test_a_one_line_case_runs_the_command_of_its_branch(self):
        self.assertEqual(self.checks('case "$b" in main) npx eslint . ;; esac'), ["npx eslint ."])
        self.assertEqual(self.checks("case $b in\n  main) echo no; exit 1 ;;\nesac"), [])

    def test_a_multi_line_string_is_data(self):
        self.assertEqual(self.checks('echo "Before you commit,\nnpx eslint .\nby hand."'), [])
        self.assertEqual(self.checks("printf '%s\\n' 'one\nmake lint'\nmake test"), ["make test"])

    def test_a_here_document_body_is_data(self):
        self.assertEqual(self.checks("cat <<EOF\nnpx eslint .\nmake lint\nEOF\n"), [])
        self.assertEqual(self.checks("cat <<-'END' >&2\n\tnpx eslint .\n\tEND\nmake lint\n"), ["make lint"])
        self.assertEqual(self.checks('grep -q x <<< "$msg"'), ['grep -q x <<< "$msg"'])

    def test_an_escaped_quote_does_not_open_a_string_and_a_continuation_joins_lines(self):
        self.assertEqual(self.checks('echo \\"\nmake lint'), ["make lint"])
        self.assertEqual(self.checks("npx \\\n  eslint ."), ["npx    eslint ."])

    def test_each_check_keeps_the_number_of_the_line_it_starts_on(self):
        text = '#!/bin/sh\necho "one\ntwo"\ncat <<EOF\nx\nEOF\ncase "$b" in\n  main)\n    make lint ;;\nesac\n'
        self.assertEqual(_shell_checks(text), [(9, "make lint")])

    def test_the_branch_read_is_no_check(self):
        self.assertEqual(self.checks("git rev-parse --abbrev-ref HEAD"), [])
        self.assertEqual(self.checks("git diff --cached --check"), ["git diff --cached --check"])


if __name__ == "__main__":
    unittest.main()
