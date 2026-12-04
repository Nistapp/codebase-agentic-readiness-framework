# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""TOOL-05: Local hook chain active.

A wired chain passes only when one of its hooks runs a check. The engine reads each wired source: a hook-manager
file (``.pre-commit-config.yaml``, ``lefthook.yml``/``.yaml``), the hook files straight in a ``core.hooksPath``
folder, and the hook files straight in a referenced ``.husky/``. In lefthook, a ``run`` or ``script`` entry and
each script named under a ``scripts:`` map of a git hook stage are read. A command counts as a check unless it
only prints, sets a variable, exits, tests a condition, sources husky's helper or reads the branch (the branch guard
is ``TOOL-07``'s). Quoted text and here-document bodies are data, also across lines. A ``lint-staged`` call counts
only when a lint-staged configuration runs a command that counts.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from audit.evaluate import CheckOutcome
from audit.findings import Evidence, Severity, Verdict
from audit.rules.spec import declare
from audit.scan import Kind
from audit.rules.checks.tool._shared import (
    _WIRED_HOOK_FILES,
    _finding,
    _hook_wiring,
    _husky_referenced,
    _manifest_evidence,
    _outcome,
    _unknown,
)

SPEC = declare("TOOL-05", "Local hook chain active", "B", Severity.DEGRADER)


# ===========================================================================
# TOOL-05 — local hook chain active
# ===========================================================================

#: Git's client-side hook names. Git runs only a file of one of these names, straight in the hooks folder.
_GIT_HOOK_NAMES = frozenset(
    {
        "applypatch-msg",
        "pre-applypatch",
        "post-applypatch",
        "pre-commit",
        "pre-merge-commit",
        "prepare-commit-msg",
        "commit-msg",
        "post-commit",
        "pre-rebase",
        "post-checkout",
        "post-merge",
        "pre-push",
        "pre-auto-gc",
        "post-rewrite",
    }
)

#: A first word that runs no check: output, shell control, a test of a condition, a variable or an exit.
_NOOP_WORDS = frozenset(
    {
        "echo",
        "printf",
        "cat",
        "true",
        "false",
        ":",
        "exit",
        "return",
        "set",
        "export",
        "unset",
        "readonly",
        "local",
        "declare",
        "cd",
        "pushd",
        "popd",
        "shift",
        "wait",
        "sleep",
        "trap",
        "case",
        "esac",
        "fi",
        "done",
        "for",
        "in",
        "test",
        "[",
        "[[",
        "}",
        ")",
    }
)

#: Words that only lead a command; the next word is the command.
_PREFIX_WORDS = frozenset(
    {"if", "elif", "while", "until", "then", "else", "do", "!", "{", "(", "exec", "command", "time"}
)

#: Runners that start the tool named by the next word.
_LAUNCHERS = frozenset({"npx", "bunx", "pnpx"})

#: pre-commit hooks that check nothing in the change: the branch guard (``TOOL-07``) and pre-commit's meta hooks.
_NOOP_PRE_COMMIT_IDS = frozenset({"no-commit-to-branch", "identity", "check-hooks-apply", "check-useless-excludes"})

#: A command that reads the branch being committed to: the branch guard, which ``TOOL-07`` owns.
_BRANCH_READ_RE = re.compile(r"\bgit\s+(?:symbolic-ref\b|branch\s+--show-current\b|rev-parse\s+--abbrev-ref\s+HEAD\b)")

#: A shell variable assignment, with a quoted, substituted or plain value.
_ASSIGNMENT_RE = re.compile(r"""[A-Za-z_]\w*=(?:"(?:[^"\\]|\\.)*"|'[^']*'|\$\((?:[^()]|\([^()]*\))*\)|[^\s;&|])*\s*""")

#: A ``case`` pattern before its command, such as ``main|dev)``: at the start of a line, after ``in`` or after ``;;``.
#: It goes before the text is split, so its ``|`` is not read as a pipe.
_CASE_PATTERN_RE = re.compile(
    r"""(^\s*|\bin\s+|;;\s*)\(?\s*[\w.*?/"'$\-]+(?:\s*\|\s*[\w.*?/"'$\-]+)*\s*\)""", re.MULTILINE
)

#: The head of a ``case`` statement, ``case <word> in``; on one line the command of the first branch follows it.
_CASE_HEAD_RE = re.compile(r"""case\s+(?:"(?:[^"\\]|\\.)*"|'[^']*'|\S+)\s+in(?:\s+|$)""")

#: A here-document operator and its delimiter word, plain or quoted: ``<<EOF``, ``<<-'EOF'``, ``<< "END"``.
_HEREDOC_RE = re.compile(r"""<<(-?)[ \t]*(?:"([^"\n]+)"|'([^'\n]+)'|\\?([A-Za-z_][\w.-]*))""")

#: The folder that a ``core.hooksPath`` setting names.
_HOOKS_PATH_RE = re.compile(r"""core\.hooksPath(?:\s*=\s*|\s+)["']?([^\s"'`;&|)]+)""")

#: lint-staged configuration files other than a ``package.json`` key; read as present, not parsed.
_LINT_STAGED_FILES = (
    ".lintstagedrc",
    ".lintstagedrc.json",
    ".lintstagedrc.yaml",
    ".lintstagedrc.yml",
    ".lintstagedrc.mjs",
    ".lintstagedrc.cjs",
    ".lintstagedrc.js",
    "lint-staged.config.js",
    "lint-staged.config.mjs",
    "lint-staged.config.cjs",
    "lint-staged.config.ts",
)


@dataclass
class _Chain:
    """What the wired hooks hold: each check command, each file read, and each source that could not be read."""

    checks: list[tuple[str, int, str]] = field(default_factory=list)
    read: list[str] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)


def _drop_case_pattern(match: re.Match[str]) -> str:
    """Remove a ``case`` pattern but keep its newlines, so line numbers stay true."""
    return match.group(1) + "\n" * match.group(0).count("\n", len(match.group(1)))


def _numbered_segments(text: str) -> list[tuple[int, str]]:
    """Split shell text into simple commands at ``;``, ``&&``, ``||``, ``|``, ``&`` and newlines, each with the
    number of the line it starts on.

    Quotes and ``$( )`` keep their content whole, also across lines; a backslash escapes the next character and a
    backslash before a newline joins the lines; a ``#`` that starts a word starts a comment; ``>&2`` or ``&>`` is a
    redirection, not a separator; and the body of a here-document (``<<EOF`` up to the ``EOF`` line) is data, so it
    is skipped. A here-document inside ``$( )`` is not recognised.
    """
    text = _CASE_PATTERN_RE.sub(_drop_case_pattern, text)
    out: list[tuple[int, str]] = []
    buf: list[str] = []
    start = line = 1
    quote = ""
    depth = 0
    heredocs: list[str] = []

    def push(chunk: str) -> None:
        nonlocal start
        if not buf:
            start = line
        buf.append(chunk)

    def flush() -> None:
        segment = "".join(buf).strip()
        if segment:
            out.append((start, segment))
        buf.clear()

    i = 0
    while i < len(text):
        char = text[i]
        if quote:
            push(char)
            if char == "\\" and quote == '"' and i + 1 < len(text):
                push(text[i + 1])
                line += text[i + 1] == "\n"
                i += 2
                continue
            line += char == "\n"
            if char == quote:
                quote = ""
        elif char == "\\" and i + 1 < len(text):
            if text[i + 1] == "\n":
                push(" ")
                line += 1
            else:
                push(text[i : i + 2])
            i += 2
            continue
        elif char in "'\"":
            quote = char
            push(char)
        elif char == "#" and (not buf or buf[-1][-1:].isspace()):
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("$(", i):
            depth += 1
            push("$(")
            i += 2
            continue
        elif char == ")" and depth:
            depth -= 1
            push(char)
        elif depth == 0 and text.startswith("<<<", i):
            push("<<<")
            i += 3
            continue
        elif depth == 0 and (heredoc := _HEREDOC_RE.match(text, i)):
            heredocs.append(next(word for word in heredoc.groups()[1:] if word))
            push(heredoc.group(0))
            i = heredoc.end()
            continue
        elif depth == 0 and char in ";|&\n":
            redirect = char == "&" and ((buf and buf[-1][-1:] in ("<", ">")) or text.startswith("&>", i))
            if redirect:
                push(char)
            else:
                flush()
                if char == "\n":
                    line += 1
                    i += 1
                    while heredocs and i < len(text):
                        end = text.find("\n", i)
                        end = len(text) if end == -1 else end
                        if text[i:end].strip() == heredocs[0]:
                            heredocs.pop(0)
                        i = end + 1
                        line += 1
                    continue
        else:
            push(char)
            line += char == "\n"
        i += 1
    flush()
    return out


def _segments(text: str) -> list[str]:
    """The simple commands of shell text, as :func:`_numbered_segments` splits them."""
    return [segment for _, segment in _numbered_segments(text)]


def _command(segment: str) -> str:
    """The command a simple command runs, or ``""`` when it runs no check."""
    if _BRANCH_READ_RE.search(segment):
        return ""
    rest = segment.strip()
    while rest:
        assignment = _ASSIGNMENT_RE.match(rest)
        if assignment:
            rest = rest[assignment.end() :]
            continue
        case_head = _CASE_HEAD_RE.match(rest)
        if case_head:
            rest = rest[case_head.end() :]
            continue
        word, _, tail = rest.partition(" ")
        if word in _PREFIX_WORDS:
            rest = tail.strip()
            continue
        break
    if not rest:
        return ""
    word = rest.split()[0]
    if word in _NOOP_WORDS or re.fullmatch(r"\d*[<>]&?\d*", word):
        return ""
    if word in (".", "source") and "husky.sh" in rest:
        return ""
    return rest


def _shell_checks(text: str) -> list[tuple[int, str]]:
    """Each command of shell text that runs a check, with the number of the line it starts on."""
    return [(number, command) for number, segment in _numbered_segments(text) if (command := _command(segment))]


def _text_checks(text: str) -> list[str]:
    """Each check command in one shell text that may span lines, such as a hook-manager ``run`` value."""
    return [command for segment in _segments(text) if (command := _command(segment))]


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _scalar(lines: list[str], index: int, value: str, column: int) -> str:
    """A YAML scalar value: plain or quoted on its line, or a block (``|``, ``>``) or a plain value that continues on
    the more indented lines after it."""
    value = value.strip()
    folded = value.startswith(">")
    block = value.startswith(("|", ">"))
    if block:
        value = ""
    elif value[:1] in "'\"" and value.endswith(value[:1]) and len(value) > 1:
        return value[1:-1]
    more: list[str] = []
    for line in lines[index + 1 :]:
        if line.strip() and _indent(line) <= column:
            break
        if not block and re.match(r"^\s*[\w-]+:\s", line + " "):
            break
        more.append(line.strip())
    joiner = "\n" if block and not folded else " "
    return joiner.join(part for part in [value, *more] if part)


def _stage(lines: list[str], index: int) -> str:
    """The top-level key above line ``index``: a lefthook stage name."""
    for line in reversed(lines[: index + 1]):
        if line.strip() and not line[0].isspace() and not line.startswith("#"):
            return line.split(":", 1)[0].strip()
    return ""


def _map_keys(lines: list[str], index: int) -> list[tuple[int, str]]:
    """The keys of the YAML block map under the key on line ``index``, each with its line number.

    lefthook's ``scripts:`` map names each script file it runs (``"check.sh":``); the keys under each name
    (``runner:``) are deeper and are not keys of this map.
    """
    column = _indent(lines[index])
    child = -1
    keys: list[tuple[int, str]] = []
    for offset, other in enumerate(lines[index + 1 :], start=index + 1):
        if not other.strip() or other.lstrip().startswith("#"):
            continue
        if _indent(other) <= column:
            break
        if child < 0:
            child = _indent(other)
        key = re.match(r"""^\s*(?:"([^"]+)"|'([^']+)'|([^\s"'#:-][^:#]*?))\s*:(?:\s|$)""", other)
        if _indent(other) == child and key:
            keys.append((offset + 1, next(word for word in key.groups() if word)))
    return keys


def _lefthook_checks(text: str, rel: str, chain: _Chain, lint_staged: bool) -> None:
    lines = text.splitlines()
    before = len(chain.checks)
    for index, line in enumerate(lines):
        if re.match(r"^\s+scripts:\s*(?:#.*)?$", line) and _stage(lines, index) in _GIT_HOOK_NAMES:
            for number, name in _map_keys(lines, index):
                chain.checks.append((rel, number, f"script {name}"))
            continue
        match = re.match(r"^(\s*)(?:-\s+)?(run|script):\s*(.*)$", line)
        if not match or _stage(lines, index) not in _GIT_HOOK_NAMES:
            continue
        if match.group(2) == "script":
            chain.checks.append((rel, index + 1, f"script {match.group(3).strip()}"))
            continue
        value = _scalar(lines, index, match.group(3), _indent(line))
        for command in _text_checks(value):
            if lint_staged or not _runs_lint_staged(command):
                chain.checks.append((rel, index + 1, command))
                break
    if len(chain.checks) == before and re.search(r"^(?:extends|remotes):", text, re.MULTILINE):
        chain.unread.append(f"{rel} (extends or remotes)")


def _items(lines: list[str]) -> list[dict[str, tuple[str, int, int]]]:
    """The items of a YAML block list: for each ``- key: value`` line, its keys -> (value, line index, column)."""
    items: list[dict[str, tuple[str, int, int]]] = []
    for index, line in enumerate(lines):
        match = re.match(r"^(\s*)-\s+([\w-]+):\s*(.*)$", line)
        if not match:
            continue
        column = match.start(2)
        keys = {match.group(2): (match.group(3), index, column)}
        for offset, other in enumerate(lines[index + 1 :], start=index + 1):
            if not other.strip() or other.lstrip().startswith("#"):
                continue
            if _indent(other) < column:
                break
            key = re.match(r"^\s*([\w-]+):\s*(.*)$", other)
            if _indent(other) == column and key:
                keys.setdefault(key.group(1), (key.group(2), offset, column))
        items.append(keys)
    return items


def _pre_commit_checks(text: str, rel: str, chain: _Chain, lint_staged: bool) -> None:
    lines = [line if not line.lstrip().startswith("#") else "" for line in text.splitlines()]
    for keys in _items(lines):
        if "id" not in keys:
            continue
        hook_id, index, column = keys["id"]
        hook_id = hook_id.strip().strip("'\"")
        stages = keys.get("stages", ("", 0, 0))[0]
        if hook_id in _NOOP_PRE_COMMIT_IDS or re.fullmatch(r"\[\s*['\"]?manual['\"]?\s*\]", stages.strip()):
            continue
        if "entry" in keys:
            value, line_index, _ = keys["entry"]
            commands = [
                command
                for command in _text_checks(_scalar(lines, line_index, value, column))
                if lint_staged or not _runs_lint_staged(command)
            ]
            if not commands:
                continue
        chain.checks.append((rel, index + 1, hook_id))
        return


def _runs_lint_staged(command: str) -> bool:
    words = command.split()
    while words and (words[0] in _LAUNCHERS or words[0].startswith("-") or words[0] in ("npm", "pnpm", "yarn", "exec")):
        words = words[1:]
    return bool(words) and words[0] == "lint-staged"


def _lint_staged_runs_a_check(inventory) -> bool:
    """Whether a lint-staged configuration runs a command that counts as a check.

    A ``"lint-staged"`` key in any ``package.json`` is read; a dedicated configuration file counts on presence,
    because its form (YAML or JavaScript) is not parsed.
    """
    if inventory.match(*_LINT_STAGED_FILES):
        return True
    for rel in inventory.match("package.json"):
        try:
            data = json.loads(inventory.read(rel) or "")
        except ValueError:
            continue
        config = data.get("lint-staged") if isinstance(data, dict) else None
        if not isinstance(config, dict):
            continue
        for commands in config.values():
            for command in commands if isinstance(commands, list) else [commands]:
                if isinstance(command, str) and _text_checks(command):
                    return True
    return False


def _hook_file_checks(inventory, rel: str, chain: _Chain, lint_staged: bool) -> None:
    text = inventory.read(rel)
    if text is None:
        chain.unread.append(rel)
        return
    chain.read.append(rel)
    for number, command in _shell_checks(text):
        if lint_staged or not _runs_lint_staged(command):
            chain.checks.append((rel, number, command))
            return


def _hook_files(inventory, folder: str) -> list[str]:
    folder = folder.strip("/")
    return sorted(
        entry.rel
        for entry in inventory.files
        if entry.rel.rsplit("/", 1)[0] == folder and entry.rel.rsplit("/", 1)[-1] in _GIT_HOOK_NAMES
    )


def _wired_chain(inventory) -> _Chain:
    """Read every wired source of the hook chain for the commands it runs."""
    chain = _Chain()
    lint_staged = _lint_staged_runs_a_check(inventory)
    for entry in inventory.files:
        name = entry.rel.rsplit("/", 1)[-1]
        if name not in _WIRED_HOOK_FILES:
            continue
        text = inventory.read(entry.rel)
        if text is None:
            chain.unread.append(entry.rel)
            continue
        chain.read.append(entry.rel)
        if name == ".pre-commit-config.yaml":
            _pre_commit_checks(text, entry.rel, chain, lint_staged)
        else:
            _lefthook_checks(text, entry.rel, chain, lint_staged)

    hits = inventory.grep(r"core\.hooksPath", kinds=(Kind.MANIFEST, Kind.CONFIG, Kind.SCRIPT, Kind.CI, Kind.BUILD))
    for rel, line, text in hits:
        match = _HOOKS_PATH_RE.search(text)
        folder = match.group(1).removeprefix("./") if match else ""
        if not folder or "$" in folder or folder.startswith("-"):
            chain.unread.append(f"{rel}:{line} core.hooksPath")
            continue
        for hook in _hook_files(inventory, folder):
            _hook_file_checks(inventory, hook, chain, lint_staged)

    if _husky_referenced(inventory):
        for hook in _hook_files(inventory, ".husky"):
            _hook_file_checks(inventory, hook, chain, lint_staged)
    return chain


def check_tool05(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    wired, configured = _hook_wiring(inventory)

    if wired:
        sources = ", ".join(sorted(set(wired)))
        chain = _wired_chain(inventory)
        if chain.checks:
            return _outcome(spec, Verdict.PASS, f"wired: {sources}")
        if chain.unread:
            return _unknown(
                spec,
                f"wired: {sources}, but what it runs cannot be read ({', '.join(sorted(set(chain.unread)))})",
            )
        read = sorted(set(chain.read))
        return _outcome(
            spec,
            Verdict.FAIL,
            f"wired: {sources}, but no hook runs a check",
            [
                _finding(
                    spec,
                    "rely on local hooks to check a change before it is committed",
                    f"the wired hook chain ({sources}) runs no check: its hooks are empty, or only print, exit or "
                    "read the branch",
                    Verdict.FAIL,
                    [Evidence(rel) for rel in read] or [Evidence(rel.split(" ")[0]) for rel in sorted(set(wired))],
                    "Make the hooks run real checks: a format or lint step on the staged files, a secret scan, and "
                    "a commit-message check in `commit-msg` (for example lint-staged running the linter and "
                    "secretlint, and commitlint).",
                )
            ],
        )

    if configured:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"hooks present but not wired: {', '.join(sorted(set(configured)))}",
            [
                _finding(
                    spec,
                    "rely on local hooks to run before a commit",
                    f"a hook manager is present but not wired ({', '.join(sorted(set(configured)))})",
                    Verdict.PARTIAL,
                    [Evidence(rel.split(" ")[0]) for rel in sorted(set(configured))],
                    "Wire the hooks: set `core.hooksPath`, add a `prepare`/install script, or commit a "
                    "`.pre-commit-config.yaml`.",
                )
            ],
        )

    if stack.ecosystems:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no hook chain configured",
            [
                _finding(
                    spec,
                    "rely on local hooks to run before a commit",
                    "no hook manager is configured",
                    Verdict.FAIL,
                    _manifest_evidence(inventory),
                    "Adopt a hook manager (pre-commit, lefthook, husky) and wire it so checks run before a "
                    "commit rather than only in CI.",
                )
            ],
        )

    return _unknown(spec, "no recognised ecosystem and no hook configuration, so a hook chain cannot be ruled out")


def reads():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, Reads, What, _at, _runners

    return Reads(
        where=(
            *_at(ANY_DEPTH, ".pre-commit-config.yaml", "lefthook.yml", "lefthook.yaml"),
            *_at(GLOB, ".githooks/*", ".husky/*", "**"),
            *_at(ANY_DEPTH, "package.json", *_LINT_STAGED_FILES),
            *_runners(),
        ),
        what=What("exists"),
        binding="file",
        note=(
            "A hook-manager file at any depth, or core.hooksPath in any manifest, config, script, CI or build"
            " file (glob **), is wired; .husky/ is wired only when a root package.json script names husky. "
            "A wired chain passes only when a hook runs a check: a pre-commit hook other than"
            " no-commit-to-branch and the meta hooks, a lefthook run or script or a name under scripts in a git"
            " hook stage, or a command of a hook file straight in the core.hooksPath folder or .husky/."
            " Printing (a here-document body included), a variable, an exit, a test, husky's helper and a branch"
            " read are no check; lint-staged counts only when a"
            " lint-staged file exists or a package.json lint-staged command counts. "
            "With no hook chain, the FAIL cites the runner manifests that the runner resolver finds."
        ),
    )
