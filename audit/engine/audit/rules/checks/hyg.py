# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`HYG` pack — repository hygiene (scored, COSMETIC).

Anchor: `docs/framework/phased-approach.md` § Phase 1: Agentic Bootstrap.

Implemented here: `HYG-01` … `HYG-11` and `HYG-13` (`HYG-12` is reserved for a planned release-provenance
check). Every check reads its artifact through
:class:`audit.scan.Inventory`; none writes to the target and none runs a command in the target's
toolchain — `HYG-07` reads git metadata, read-only, through :func:`_git_output`.

Verdict contract for this pack — **absent artifacts are `FAIL`**. These checks are scored since ruleset
`2026-12-04.6`, each at severity COSMETIC (weight 1), so a `FAIL` lowers the readiness number a little.
``UNKNOWN`` is reserved for "the artifact is present but its quality cannot be settled":
an unreadable README, an undatable changelog, or an unrecognisable CI provider for branch
protection. It earns no credit, as a `FAIL` earns none. It is never used merely because an artifact is absent, with
two exceptions. `HYG-13` reads the content of the file whose presence `HYG-05` reports, so with no such file it is
``UNKNOWN`` and `HYG-05` owns the finding. `HYG-10` with no licence file is ``UNKNOWN`` when the root README leaves
the licence to the owner as a step still to take: the terms are the owner's open decision, which no tool may make.

* **HYG-01** — a root `README*` is the evidence. Present and at least
  :data:`MIN_README_CHARS` characters of body, free of a :data:`STUB_MARKERS` marker and not a bare
  title, is `PASS`. Present but below the bar is `FAIL` (with the file as evidence); present but
  unreadable (binary or oversized) is ``UNKNOWN``; absent is `FAIL`.
* **HYG-02** — `CODEOWNERS` at the root, under `.github/`, `.gitlab/` or `docs/`.
* **HYG-03** — any `pull_request_template*` (case-insensitive), normally under `.github/`.
* **HYG-04** — at least one file under `.github/ISSUE_TEMPLATE/`, or `.github/ISSUE_TEMPLATE.md`.
* **HYG-05** — a `CONTRIBUTING*` document at the root or under `.github/`, `.gitlab/` or `docs/`.
* **HYG-06** — a `SECURITY*` document at the same places, free of placeholder text. The first one in path order
  is read: a whole word of :data:`PLACEHOLDER_WORDS` in any case (so the implement recipe's `TODO(owner)` counts), a
  :data:`PLACEHOLDER_PHRASES` phrase, a template slot such as `<your-email>` (:data:`_SLOT_RE`) or an address at a
  domain reserved for examples (:data:`_EXAMPLE_ADDRESS_RE`) in any line is `FAIL`, with the line as evidence.
  Present but unreadable (binary or oversized) is ``UNKNOWN``; absent is `FAIL`.
* **HYG-07** — a `CHANGELOG*` document, **dated recently**. This is the only time-sensitive rule.
  Recency is derived from the repository's own git history, never from wall-clock time (AGENTS.md §5):
  the changelog's last commit date is compared with the `HEAD` commit date and is "recent" when it
  falls within :data:`RECENT_WINDOW`. When git cannot supply either date — no repository, git absent,
  or the changelog untracked — the verdict is ``UNKNOWN``, not ``FAIL`` and never ``date.today()``.
* **HYG-08** — the text/markdown documents whose filename contains "release", at the same places, read for the
  three items of a release-process page (:data:`_RELEASE_ITEMS`), outside fenced code: (a) the steps that cut a
  release, :data:`MIN_RELEASE_STEPS` or more numbered steps; (b) how the version is chosen, a named scheme
  (:data:`_SCHEME_RE`) or the word version beside major, minor, patch, bump or Conventional Commits on one line;
  (c) who releases (:data:`_RELEASER_RE`). All three is `PASS`, one or two `PARTIAL`, none `FAIL`, so a
  release-notes page alone fails. CI workflow files named `release.yml` are not documents and do not count; no
  document is `FAIL`; documents of which none can be read as text are ``UNKNOWN``.
* **HYG-09** — Dependabot or Renovate configuration at any of its conventional locations, read for two defects
  that hold whatever update policy the owner chose. (1) **Coverage:** every ecosystem the stack names from a
  manifest, plus `github-actions` when GitHub CI is detected, has a Dependabot entry of an accepted
  `package-ecosystem` (:data:`_DEPENDABOT_ECOSYSTEMS`); Renovate covers every manager unless `enabledManagers`
  leaves one out (:data:`_RENOVATE_MANAGERS`). (2) **The `target-branch` trap:** a Dependabot entry that sets
  `target-branch` together with `ignore` or `groups`, whose options then do not apply to security updates. Either
  defect is `PARTIAL`. A configuration whose content cannot be read (no `updates:` list, invalid JSON) is
  ``UNKNOWN`` when it is the only one or when an ecosystem is uncovered; `renovate.json5` and `renovate.config.js`
  count on presence. Coverage is per ecosystem, not per directory.
* **HYG-10** — a root license file: `LICENSE*`, `LICENCE*`, `COPYING*`, `COPYRIGHT*` or `UNLICENSE*`
  (case-insensitive, bare name or document suffix). With none, a root README instruction line outside fenced code that
  leaves the licence to the owner ("1. Choose a license", :data:`hyg_10._LICENCE_PENDING_RE`) is ``UNKNOWN``;
  otherwise `FAIL`. Prose that only mentions the choice does not count.
* **HYG-11** — branch protection declared as code, where the provider allows it
  (:func:`audit.rules.checks._common.declared_branch_rules`). A GitHub ruleset file (`.github/rulesets/*.json`), the
  Settings app's `branches:` (`.github/settings.yml`), a Terraform protection resource, or a non-document file whose
  path names branch protection is `PASS`; when the rules protect an integration branch (`dev`, `develop`, ...) and
  another branch, a workflow must also read the pull request's source branch (GitHub `github.head_ref`, GitLab
  `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME`), or the verdict is `PARTIAL`. A document only (`docs/branch-protection.md`)
  records the rules without declaring them: `PARTIAL`. A ruleset file that is not a ruleset is ``UNKNOWN``. None
  found is `FAIL` when the CI provider offers config-as-code (GitHub, GitLab); otherwise ``UNKNOWN``, because
  whether protection *can* be declared as code is provider-dependent. Live settings are never read (no network).
* **HYG-13** — the content of the `CONTRIBUTING*` documents `HYG-05` finds, read for three items (P9.3.3 a to c):
  (a) a pointer to the setup command, a Markdown link to `README.md` or `AGENTS.md` or a named setup command
  (:data:`_SETUP_LINK_RE`, :data:`_SETUP_COMMAND_RE`); (b) the gate command (:data:`_GATE_COMMAND_RE`) and a paragraph
  that names CI and says "same" or names the gate command; (c) the words for branches, commits and pull requests
  (:data:`_WORKFLOW_SUBJECTS`). All three is `PASS`, one or two `PARTIAL`, none `FAIL`; no document is ``UNKNOWN``.

Presence is repository-level (ADR-0008): a hygiene file counts at the root or under `.github/`, `.gitlab/` or
`docs/` (:func:`_repository_level`), never in a component's or a template's directory. Carried data
(`templates/`, `examples/`, `fixtures/`) is not in the inventory at all.

Deliberate limit, recorded rather than hidden: "recently" is always relative to the repository's
latest commit, so an abandoned repository is judged on its own clock, not the audit machine's.
"""

from __future__ import annotations

from audit.rules.spec import CheckSpec
from audit.evaluate import CheckOutcome
from audit.findings import Evidence, Finding, Verdict, statement
from audit.scan import Inventory
from audit.rules.payloads import Payload
import re
from audit.findings import Severity
from audit.rules.spec import declare
from audit.rules.checks._common import root_readme
import datetime as dt
import subprocess
from pathlib import Path
import json
from dataclasses import dataclass, field
from audit.rules.checks._common import _indent
from audit.stack import Stack
from audit.rules.checks._common import BranchRules, declared_branch_rules
from audit.stack import CI_PROVIDERS

# --- shared helpers ---

#: Suffixes treated as documents for the presence checks that accept "any name plus a doc suffix".
_DOC_SUFFIXES = (".md", ".rst", ".txt", ".markdown", ".adoc")

#: Renovate files the engine can parse with the standard library; the others count on presence.
_RENOVATE_JSON = frozenset({"renovate.json", ".renovaterc", ".renovaterc.json"})


def _outcome(
    spec, verdict: Verdict, summary: str = "", findings: list[Finding] | None = None, data: Payload | None = None
) -> CheckOutcome:
    return CheckOutcome(
        spec.id,
        spec.title,
        spec.tier,
        spec.severity,
        spec.phase,
        verdict,
        spec.status,
        summary=summary,
        data=data,
        findings=findings or [],
    )


def _finding(
    spec,
    verdict: Verdict,
    cannot: str,
    because: str,
    *,
    evidence: list[Evidence] | None = None,
    path: str | None = None,
    remediation: str | None = None,
) -> Finding:
    return Finding(
        check=spec.id,
        severity=spec.severity,
        phase=spec.phase,
        verdict=verdict,
        statement=statement(cannot, because),
        evidence=evidence or [],
        path=path,
        remediation=remediation,
    )


# ---------------------------------------------------------------------------
# artifact locators (all read the inventory; none touches the filesystem directly)
# ---------------------------------------------------------------------------


def _basename(rel: str) -> str:
    return rel.rsplit("/", 1)[-1]


#: The top-level directories where a repository-level file may live besides the root itself.
_REPOSITORY_LEVEL_DIRS = frozenset({".github", ".gitlab", "docs"})


def _repository_level(rel: str) -> bool:
    """Whether ``rel`` is at the root or under ``.github/``, ``.gitlab/`` or ``docs/`` (ADR-0008)."""
    return "/" not in rel or rel.split("/", 1)[0] in _REPOSITORY_LEVEL_DIRS


def _present(inventory: Inventory, *names: str) -> list[str]:
    """Repository-level files whose path equals, or ends with, one of ``names``."""
    wanted = tuple(name.strip("/") for name in names)
    return sorted(
        f.rel
        for f in inventory.files
        if _repository_level(f.rel)
        and (f.rel.strip("/") in wanted or any(f.rel.strip("/").endswith("/" + name) for name in wanted))
    )


def _named_documents(inventory: Inventory, prefixes: tuple[str, ...], *, root_only: bool = False) -> list[str]:
    """Repository-level files whose basename starts with a prefix and is a bare name or a document suffix."""
    out: list[str] = []
    for entry in inventory.files:
        if root_only and "/" in entry.rel:
            continue
        if not _repository_level(entry.rel):
            continue
        base = _basename(entry.rel).lower()
        if not any(base.startswith(prefix) for prefix in prefixes):
            continue
        if base.endswith(_DOC_SUFFIXES) or "." not in base:
            out.append(entry.rel)
    return sorted(out)


# --- hyg_01 ---

_SPEC_HYG_01 = declare("HYG-01", "README present and non-placeholder", "A", Severity.COSMETIC)


#: A README below this many characters of trimmed text is present but not documentation.
MIN_README_CHARS = 200

#: Case-insensitive markers that make a README a stub rather than a description.
STUB_MARKERS = ("todo", "tbd", "placeholder", "lorem ipsum", "coming soon", "fill this in", "<describe")

#: Markers that are filler text wherever they stand, so they count anywhere in a README of any length.
FILLER_MARKERS = ("lorem ipsum", "<describe")

#: A README shorter than this many characters is short enough for any marker anywhere in it to make it a stub. The
#: floor is the one AGT-01 sets for an instruction file. In a longer README a word marker counts only when it opens a
#: line (issue #51): a substantive README that says "returns a placeholder answer" in a table row is not a stub.
STUB_MARKER_ANYWHERE_CHARS = 400

#: Markdown that can open a line before its text: indentation, a heading, a quote, a list item, a task box or a cell.
_LINE_MARKUP_RE = re.compile(r"^(?:[\s#>|*+-]|\d+[.)]\s|\[[ xX]\]\s)*")

#: The characters that may follow a marker that opens a line: the end of the line or punctuation, never a word.
_MARKER_END_RE = re.compile(r"[\s*_]*(?:$|[:.!,;()\[\]—–-])")


# ===========================================================================
# HYG-01 — README present and non-placeholder
# ===========================================================================


def _marker_line(text: str) -> tuple[int, str, str] | None:
    """The first line that carries a placeholder marker, as ``(line number, marker, line)``, or ``None``.

    In a README shorter than :data:`STUB_MARKER_ANYWHERE_CHARS` a marker anywhere counts, and a
    :data:`FILLER_MARKERS` marker counts anywhere in a README of any length. In a longer README a word marker
    must open the line, after any Markdown that starts it (``## TODO``, ``- TBD: install steps``,
    ``Coming soon.``), and be followed by the line's end or punctuation, so a word that merely starts with it
    does not count.
    """
    anywhere = len(text.strip()) < STUB_MARKER_ANYWHERE_CHARS
    for number, line in enumerate(text.splitlines(), start=1):
        lowered = line.lower()
        for marker in STUB_MARKERS:
            if anywhere or marker in FILLER_MARKERS:
                if marker in lowered:
                    return number, marker, line.strip()
                continue
            lead = lowered[_LINE_MARKUP_RE.match(lowered).end() :]
            if lead.startswith(marker) and _MARKER_END_RE.match(lead, len(marker)):
                return number, marker, line.strip()
    return None


def _readme_reason(text: str) -> str | None:
    stripped = text.strip()
    if len(stripped) < MIN_README_CHARS:
        return f"only {len(stripped)} characters (minimum {MIN_README_CHARS})"
    found = _marker_line(text)
    if found is not None:
        number, marker, line = found
        shown = line if len(line) <= 80 else line[:77] + "..."
        return f"line {number} carries the placeholder marker {marker!r}: {shown}"
    body = [line.strip() for line in stripped.splitlines() if line.strip() and not line.strip().startswith("#")]
    if not body:
        return "a title with no body"
    return None


def check_hyg01(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    primary = root_readme(inventory)
    if primary is None:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no README at the repository root",
            [
                _finding(
                    spec,
                    Verdict.FAIL,
                    "orient itself in this project in seconds",
                    "no README exists at the repository root",
                    remediation="Add a root README that says what the project is, how to run it, "
                    "and how to contribute.",
                ),
            ],
        )

    text = inventory.read(primary)
    if text is None:
        return _outcome(spec, Verdict.UNKNOWN, f"{primary} present but not readable as text (binary or oversized)")

    reason = _readme_reason(text)
    if reason is None:
        return _outcome(spec, Verdict.PASS, f"{primary} present and non-placeholder")

    return _outcome(
        spec,
        Verdict.FAIL,
        f"{primary} is a placeholder — {reason}",
        [
            _finding(
                spec,
                Verdict.FAIL,
                "learn what this project is",
                f"{primary} exists but is a placeholder — {reason}",
                evidence=[Evidence(primary)],
                path=primary,
                remediation="Replace the stub with a description, a quick-start, and a link to the documentation.",
            ),
        ],
    )


def _reads_hyg_01():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import GLOB, Reads, What, _at

    return Reads(
        where=(*_at(GLOB, "README*"),),
        what=What(
            "word-list",
            (
                "todo",
                "tbd",
                "placeholder",
                "lorem ipsum",
                "coming soon",
                "fill this in",
                "<describe",
            ),
        ),
        binding="file",
        note=(
            "Root files whose base name starts with readme, any case; README.md is read first. It needs 200 "
            "trimmed characters, no stub marker, and one line that is not a heading. Under 400 characters a marker "
            "anywhere counts, and lorem ipsum or <describe counts at any length; in a longer README a word marker "
            "counts only when it opens a line and the line's end or punctuation follows it."
        ),
    )


# --- hyg_02 ---

_SPEC_HYG_02 = declare("HYG-02", "CODEOWNERS present", "A", Severity.COSMETIC)


# ===========================================================================
# HYG-02 — CODEOWNERS
# ===========================================================================


def check_hyg02(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = _present(inventory, "CODEOWNERS")
    if found:
        return _outcome(spec, Verdict.PASS, f"CODEOWNERS present at {', '.join(found[:3])}")
    return _outcome(
        spec,
        Verdict.FAIL,
        "no CODEOWNERS file",
        [
            _finding(
                spec,
                Verdict.FAIL,
                "know who owns a path before changing it",
                "no CODEOWNERS file exists at the root, under .github/, .gitlab/ or docs/",
                remediation="Add .github/CODEOWNERS mapping paths to owners so review routing is machine-readable.",
            ),
        ],
    )


def _reads_hyg_02():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import REPOSITORY_LEVEL, Reads, What, _at

    return Reads(
        where=(*_at(REPOSITORY_LEVEL, "CODEOWNERS"),),
        what=What("exists"),
        binding="file",
    )


# --- hyg_03 ---

_SPEC_HYG_03 = declare("HYG-03", "Pull-request template present", "A", Severity.COSMETIC)


# ===========================================================================
# HYG-03 — pull-request template
# ===========================================================================


def check_hyg03(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = sorted(
        f.rel
        for f in inventory.files
        if _repository_level(f.rel) and _basename(f.rel).lower().startswith("pull_request_template")
    )
    if found:
        return _outcome(spec, Verdict.PASS, f"pull-request template present at {found[0]}")
    return _outcome(
        spec,
        Verdict.FAIL,
        "no pull-request template",
        [
            _finding(
                spec,
                Verdict.FAIL,
                "file a change with the information reviewers need",
                "no .github/pull_request_template file exists",
                remediation="Add .github/pull_request_template.md describing what a good change records.",
            ),
        ],
    )


def _reads_hyg_03():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import REPOSITORY_LEVEL, Reads, What, _at

    return Reads(
        where=(*_at(REPOSITORY_LEVEL, "pull_request_template*"),),
        what=What("exists"),
        binding="file",
        note="The base name is matched case-insensitively.",
    )


# --- hyg_04 ---

_SPEC_HYG_04 = declare("HYG-04", "Issue templates present", "A", Severity.COSMETIC)


# ===========================================================================
# HYG-04 — issue templates
# ===========================================================================


def check_hyg04(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = sorted(
        f.rel
        for f in inventory.files
        if f.rel.startswith(".github/ISSUE_TEMPLATE/") or f.rel == ".github/ISSUE_TEMPLATE.md"
    )
    if found:
        return _outcome(spec, Verdict.PASS, f"{len(found)} issue template(s) present")
    return _outcome(
        spec,
        Verdict.FAIL,
        "no issue templates",
        [
            _finding(
                spec,
                Verdict.FAIL,
                "report a bug or request in a structured way",
                "no .github/ISSUE_TEMPLATE entry exists",
                remediation="Add at least one file under .github/ISSUE_TEMPLATE/ (a bug report "
                "and a feature request are a good start).",
            ),
        ],
    )


def _reads_hyg_04():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import GLOB, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(GLOB, ".github/ISSUE_TEMPLATE/**"),
            *_at(ROOT, ".github/ISSUE_TEMPLATE.md"),
        ),
        what=What("exists"),
        binding="file",
    )


# --- hyg_05 ---

_SPEC_HYG_05 = declare("HYG-05", "CONTRIBUTING present", "A", Severity.COSMETIC)


# ===========================================================================
# HYG-05 — CONTRIBUTING
# ===========================================================================


def check_hyg05(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = _named_documents(inventory, ("contributing",))
    if found:
        return _outcome(spec, Verdict.PASS, f"CONTRIBUTING present at {found[0]}")
    return _outcome(
        spec,
        Verdict.FAIL,
        "no CONTRIBUTING document",
        [
            _finding(
                spec,
                Verdict.FAIL,
                "contribute without reverse-engineering the process",
                "no CONTRIBUTING document exists",
                remediation="Add CONTRIBUTING.md covering setup, the gate, and the review flow.",
            ),
        ],
    )


def _reads_hyg_05():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import REPOSITORY_LEVEL, Reads, What, _at

    return Reads(
        where=(*_at(REPOSITORY_LEVEL, "CONTRIBUTING*"),),
        what=What("exists"),
        binding="file",
        note=(
            "The base name starts with contributing, any case, and has a doc suffix (.md, .rst, .txt, "
            ".markdown, .adoc) or none."
        ),
    )


# --- hyg_06 ---

_SPEC_HYG_06 = declare("HYG-06", "SECURITY present", "A", Severity.COSMETIC)


#: Words that stand for a value the owner has not supplied yet. Each counts as a whole word in any case, so the
#: implement recipe's ``TODO(owner)`` and the scaffolder's ``TODO-owner`` count, and a word such as ``todos`` does not.
PLACEHOLDER_WORDS = ("todo", "tbd", "fixme")

#: Filler phrases that count anywhere in a line, in any case.
PLACEHOLDER_PHRASES = ("placeholder", "lorem ipsum", "fill this in")

#: A template slot: ``<your-email>``, ``<your email>``, ``[your email]`` or ``<insert contact>``, in any case. A
#: Markdown link such as ``[your report](url)`` is link text, not a slot.
_SLOT_RE = re.compile(r"[<\[](?:your|insert)[\s_-][^<>\[\]\n]*(?:>|\](?!\())", re.IGNORECASE)

#: An address at a domain reserved for examples (RFC 2606): nobody reads that mailbox.
_EXAMPLE_ADDRESS_RE = re.compile(r"@example\.(?:com|org|net)\b", re.IGNORECASE)

_WORD_RE = re.compile(r"\b(?:" + "|".join(PLACEHOLDER_WORDS) + r")\b", re.IGNORECASE)
_PHRASE_RE = re.compile("|".join(re.escape(phrase) for phrase in PLACEHOLDER_PHRASES), re.IGNORECASE)

#: The placeholder patterns in the order a line is tried; the first that matches names the placeholder.
_PLACEHOLDER_PATTERNS = (_WORD_RE, _PHRASE_RE, _SLOT_RE, _EXAMPLE_ADDRESS_RE)


# ===========================================================================
# HYG-06 — SECURITY
# ===========================================================================


def _placeholder_line(text: str) -> tuple[int, str, str] | None:
    """The first line that holds a placeholder, as ``(line number, placeholder, line)``, or ``None``."""
    for number, line in enumerate(text.splitlines(), start=1):
        for pattern in _PLACEHOLDER_PATTERNS:
            match = pattern.search(line)
            if match is not None:
                return number, match.group(0), line.strip()
    return None


def check_hyg06(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = _named_documents(inventory, ("security",))
    if not found:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no SECURITY document",
            [
                _finding(
                    spec,
                    Verdict.FAIL,
                    "report a vulnerability responsibly",
                    "no SECURITY document exists at the root, under .github/, .gitlab/ or docs/",
                    remediation="Add SECURITY.md with a private disclosure channel and a response expectation.",
                ),
            ],
        )

    primary = found[0]
    text = inventory.read(primary)
    if text is None:
        return _outcome(spec, Verdict.UNKNOWN, f"{primary} present but not readable as text (binary or oversized)")

    placeholder = _placeholder_line(text)
    if placeholder is None:
        return _outcome(spec, Verdict.PASS, f"SECURITY present at {primary}")

    number, marker, line = placeholder
    shown = line if len(line) <= 80 else line[:77] + "..."
    reason = f"line {number} still holds the placeholder {marker!r}: {shown}"
    return _outcome(
        spec,
        Verdict.FAIL,
        f"{primary} holds placeholder text — {reason}",
        [
            _finding(
                spec,
                Verdict.FAIL,
                "report a vulnerability responsibly",
                f"{primary} exists but still holds placeholder text — {reason}",
                evidence=[Evidence(primary, number, "placeholder")],
                path=primary,
                remediation="Replace each placeholder with the owner's value: the private reporting channel "
                "and the response expectation.",
            ),
        ],
    )


def _reads_hyg_06():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import REPOSITORY_LEVEL, Reads, What, _at

    return Reads(
        where=(*_at(REPOSITORY_LEVEL, "SECURITY*"),),
        what=What("word-list", (*PLACEHOLDER_WORDS, *PLACEHOLDER_PHRASES, "<your ...>", "@example.com")),
        binding="line",
        note=(
            "The base name starts with security, any case, and has a doc suffix or none. The first such file in path "
            "order is read. It fails on a placeholder in any line: the whole word todo, tbd or fixme in any case (so "
            "TODO(owner) counts), placeholder, lorem ipsum, fill this in, a slot such as <your-email>, [your email] or "
            "<insert contact>, or an address at example.com, example.org or example.net."
        ),
    )


# --- hyg_07 ---

_SPEC_HYG_07 = declare("HYG-07", "CHANGELOG present and recent", "A", Severity.COSMETIC)


#: How recent a changelog change must be, measured against the `HEAD` commit date — never wall clock.
RECENT_WINDOW = dt.timedelta(days=365)


def _git_output(target_path: Path, *args: str) -> str | None:
    """Run a read-only git query. ``None`` when git is absent, fails, or the path is not a repo."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(target_path), *args],
            text=True,
            capture_output=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout.strip() if proc.returncode == 0 else None


def _commit_date(target_path: Path, *pathspec: str) -> dt.datetime | None:
    """The committer date of the last commit touching ``pathspec`` (or ``HEAD``)."""
    raw = _git_output(target_path, "log", "-1", "--format=%cI", *pathspec)
    if not raw:
        return None
    try:
        return dt.datetime.fromisoformat(raw)
    except ValueError:
        return None


# ===========================================================================
# HYG-07 — CHANGELOG present and recent
# ===========================================================================


def check_hyg07(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = _named_documents(inventory, ("changelog", "changes", "history"))
    if not found:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no CHANGELOG document",
            [
                _finding(
                    spec,
                    Verdict.FAIL,
                    "see what changed between two versions",
                    "no CHANGELOG (or CHANGES/HISTORY) document exists",
                    remediation="Add CHANGELOG.md and record notable changes under a version heading.",
                ),
            ],
        )

    primary = found[0]
    head_date = _commit_date(target.path, "HEAD")
    changelog_date = _commit_date(target.path, "--", primary)
    if head_date is None or changelog_date is None:
        return _outcome(spec, Verdict.UNKNOWN, f"{primary} present, but git could not date it against HEAD")

    age = head_date - changelog_date
    if age <= RECENT_WINDOW:
        return _outcome(spec, Verdict.PASS, f"{primary} last changed {age.days} day(s) before HEAD")

    return _outcome(
        spec,
        Verdict.FAIL,
        f"{primary} last changed {age.days} day(s) before HEAD (window {RECENT_WINDOW.days})",
        [
            _finding(
                spec,
                Verdict.FAIL,
                "trust that the changelog reflects the current release",
                f"{primary} has not changed in {age.days} days of repository history",
                evidence=[Evidence(primary)],
                path=primary,
                remediation="Record the current release in the changelog in the same change set that cuts it.",
            ),
        ],
    )


def _reads_hyg_07():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import REPOSITORY_LEVEL, Reads, What, _at

    return Reads(
        where=(*_at(REPOSITORY_LEVEL, "CHANGELOG*", "CHANGES*", "HISTORY*"),),
        what=What("exists"),
        binding="file",
        note=(
            "The first match in sort order (any case, doc suffix or none) is dated by git against HEAD; at "
            "most 365 days apart passes."
        ),
    )


# --- hyg_08 ---

_SPEC_HYG_08 = declare("HYG-08", "Release process documented", "A", Severity.COSMETIC)


def _documents_containing(inventory: Inventory, needle: str) -> list[str]:
    return sorted(
        f.rel
        for f in inventory.files
        if _repository_level(f.rel)
        and needle in _basename(f.rel).lower()
        and _basename(f.rel).lower().endswith(_DOC_SUFFIXES)
    )


# ===========================================================================
# HYG-08 — release process documented
# ===========================================================================


#: A line that opens or closes a fenced code block. Text inside a fence is never read as prose.
_FENCE_RE = re.compile(r"^\s*(?:```|~~~)")

#: (a) One step of a numbered list: `1. Merge the release pull request.`, `2) Tag the commit.`
_STEP_RE = re.compile(r"^\s*(?:[-*+>]\s+)?\d{1,3}[.)]\s+\S")

#: (a) The fewest numbered steps that make a written procedure.
MIN_RELEASE_STEPS = 2

#: (b) A named versioning scheme.
_SCHEME_RE = re.compile(r"(?i)\b(?:semver|semantic versioning|calver|calendar versioning)\b")

#: (b) A line that ties the version to a rule: the word version beside major, minor, patch, bump or
#: Conventional Commits.
_VERSION_WORD_RE = re.compile(r"(?i)\bversion(?:s|ed|ing)?\b")
_VERSION_RULE_RE = re.compile(r"(?i)\b(?:major|minor|patch|bump(?:s|ed)?|conventional commits?)\b")

#: (c) A person or role that releases: a maintainer, a release manager, or a sentence that says who releases.
_RELEASER_RE = re.compile(
    r"(?i)\b(?:maintainers?|release (?:managers?|captains?|owners?|engineers?)|releasers?"
    r"|who (?:releases|cuts|publishes|approves|can release))\b"
)

#: The three items of a release-process page, in order, as the check names them.
_RELEASE_ITEMS = (
    "the steps that cut a release",
    "how the version is chosen",
    "who releases",
)


def _prose_lines(text: str) -> list[tuple[int, str]]:
    """Each line of ``text`` outside a fenced code block, with its 1-based number."""
    out: list[tuple[int, str]] = []
    in_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append((number, line))
    return out


def _versioning_line(line: str) -> bool:
    return bool(_SCHEME_RE.search(line) or (_VERSION_WORD_RE.search(line) and _VERSION_RULE_RE.search(line)))


def _release_items(rel: str, text: str) -> dict[int, list[Evidence]]:
    """For each item of a release-process page (0, 1, 2) that ``text`` shows, the evidence lines that show it."""
    found: dict[int, list[Evidence]] = {}
    lines = _prose_lines(text)
    steps = [number for number, line in lines if _STEP_RE.match(line)]
    if len(steps) >= MIN_RELEASE_STEPS:
        found[0] = [Evidence(rel, line=steps[0], note=f"{len(steps)} numbered steps")]
    versioning = next((number for number, line in lines if _versioning_line(line)), None)
    if versioning is not None:
        found[1] = [Evidence(rel, line=versioning, note="versioning")]
    releaser = next((number for number, line in lines if _RELEASER_RE.search(line)), None)
    if releaser is not None:
        found[2] = [Evidence(rel, line=releaser, note="who releases")]
    return found


def check_hyg08(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = _documents_containing(inventory, "release")
    if not found:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no release document",
            [
                _finding(
                    spec,
                    Verdict.FAIL,
                    "know how a release is cut",
                    "no text or markdown document describing the release process exists",
                    remediation="Add RELEASE_PROCESS.md (or docs/release-process.md): number the steps that cut a "
                    "release, say how the version is chosen and name who releases.",
                ),
            ],
        )

    texts = [(rel, text) for rel in found if (text := inventory.read(rel)) is not None]
    if not texts:
        return _outcome(
            spec, Verdict.UNKNOWN, f"{', '.join(found)} present but not readable as text (binary or oversized)"
        )

    shown: dict[int, list[Evidence]] = {}
    for rel, text in texts:
        for item, evidence in _release_items(rel, text).items():
            shown.setdefault(item, evidence)
    where = ", ".join(rel for rel, _ in texts)
    held = [_RELEASE_ITEMS[i] for i in sorted(shown)]
    missing = [label for i, label in enumerate(_RELEASE_ITEMS) if i not in shown]
    if not missing:
        lines = "; ".join(f"{e.note} at {e.path}:{e.line}" for i in sorted(shown) for e in shown[i])
        return _outcome(spec, Verdict.PASS, f"{where} holds {', '.join(held)} ({lines})")

    verdict = Verdict.PARTIAL if shown else Verdict.FAIL
    evidence = [e for i in sorted(shown) for e in shown[i]]
    evidence += [Evidence(rel, line=1, note="release document") for rel, _ in texts]
    return _outcome(
        spec,
        verdict,
        f"{where} holds {len(shown)} of 3 release-process items; missing: {'; '.join(missing)}",
        [
            _finding(
                spec,
                verdict,
                "know how a release is cut",
                f"{where} does not hold {'; '.join(missing)}",
                evidence=evidence,
                path=texts[0][0],
                remediation="Complete the release-process page: number the steps that cut a release, say how the "
                "version is chosen (for example Semantic Versioning from Conventional Commits), and name who "
                "releases (the greenfield RELEASE_PROCESS.md is a model).",
            ),
        ],
    )


def _reads_hyg_08():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import FOLD, REPOSITORY_LEVEL, Reads, What, _at

    return Reads(
        where=(*_at(REPOSITORY_LEVEL, "*release*", case=FOLD),),
        what=What("phrase"),
        binding="line",
        note=(
            "The lower-case base name holds release and ends with a doc suffix, so a release.yml workflow never counts."
            " Every such file is read, outside fenced code: (a) two or more numbered steps; (b) a line that names "
            "semver, Semantic Versioning or CalVer, or holds version beside major, minor, patch, bump or Conventional "
            "Commits; (c) a line that names a maintainer, a release manager or says who releases."
        ),
    )


# --- hyg_09 ---

_SPEC_HYG_09 = declare("HYG-09", "Dependency update automation configured", "A", Severity.COSMETIC)


_DEPENDENCY_AUTOMATION = (
    ".github/dependabot.yml",
    ".github/dependabot.yaml",
    "dependabot.yml",
    "dependabot.yaml",
    "renovate.json",
    "renovate.json5",
    ".renovaterc",
    ".renovaterc.json",
    ".github/renovate.json",
    "renovate.config.js",
)
_RENOVATE_UNPARSED = frozenset({"renovate.json5", "renovate.config.js"})

#: Stack ecosystem (or ``github`` for the CI provider) -> the Dependabot ``package-ecosystem`` values that cover it.
_DEPENDABOT_ECOSYSTEMS: dict[str, tuple[str, ...]] = {
    "node": ("npm", "bun"),
    "python": ("pip", "uv"),
    "jvm": ("maven", "gradle"),
    "go": ("gomod",),
    "rust": ("cargo",),
    "dotnet": ("nuget",),
    "ruby": ("bundler",),
    "php": ("composer",),
    "github": ("github-actions",),
}

#: The same, as Renovate manager names for ``enabledManagers``.
_RENOVATE_MANAGERS: dict[str, tuple[str, ...]] = {
    "node": ("npm", "bun"),
    "python": ("pep621", "pip_requirements", "pip_setup", "pip-compile", "pipenv", "poetry", "setuptools"),
    "jvm": ("maven", "gradle"),
    "go": ("gomod",),
    "rust": ("cargo",),
    "dotnet": ("nuget",),
    "ruby": ("bundler",),
    "php": ("composer",),
    "github": ("github-actions",),
}

#: The Dependabot entry options that the owner expects to bind security updates, and that ``target-branch`` drops.
_TRAPPED_OPTIONS = frozenset({"ignore", "groups"})


# ===========================================================================
# HYG-09 — dependency update automation
# ===========================================================================


@dataclass
class _UpdateEntry:
    """One item of a Dependabot ``updates:`` list: its ecosystem, its option keys and their line numbers."""

    line: int
    ecosystem: str | None = None
    keys: dict[str, int] = field(default_factory=dict)


@dataclass
class _AutomationConfig:
    """What one dependency-update file tells the check. ``covers`` is ``None`` when it covers every ecosystem."""

    path: str
    readable: bool = True
    covers: set[str] | None = None
    traps: list[_UpdateEntry] = field(default_factory=list)


def _scalar(value: str) -> str:
    value = re.sub(r"\s+#.*$", "", value).strip()
    return value.strip("\"'")


def _dependabot_entries(text: str) -> list[_UpdateEntry] | None:
    """Minimal reader for the ``updates:`` list of a Dependabot file; ``None`` when there is no such list.

    No YAML library is available (stdlib only), so this understands block style: ``- key: value`` items and
    their sibling keys. Anchors, flow-style items and multi-document files are not interpreted.
    """
    lines = text.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if re.match(r"^updates:\s*(#.*)?$", line))
    except StopIteration:
        return None
    entries: list[_UpdateEntry] = []
    item_indent: int | None = None
    key_indent = 0
    for number, line in enumerate(lines[start + 1 :], start=start + 2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = _indent(line)
        stripped = line.strip()
        if stripped.startswith("- ") and (item_indent is None or indent == item_indent):
            item_indent = indent
            key_indent = indent + 2
            entries.append(_UpdateEntry(line=number))
            stripped = stripped[2:].strip()
            indent = key_indent
        elif item_indent is None or indent <= item_indent:
            break
        key = re.match(r"^([A-Za-z0-9_-]+):(.*)$", stripped)
        if entries and key and indent == key_indent:
            name, value = key.group(1), key.group(2)
            entries[-1].keys.setdefault(name, number)
            if name == "package-ecosystem":
                entries[-1].ecosystem = _scalar(value)
    return entries


def _read_dependabot(rel: str, text: str | None) -> _AutomationConfig:
    entries = _dependabot_entries(text or "")
    if entries is None:
        return _AutomationConfig(rel, readable=False, covers=set())
    named = {entry.ecosystem for entry in entries if entry.ecosystem}
    covers = {eco for eco, accepted in _DEPENDABOT_ECOSYSTEMS.items() if named & set(accepted)}
    traps = [entry for entry in entries if "target-branch" in entry.keys and _TRAPPED_OPTIONS & set(entry.keys)]
    return _AutomationConfig(rel, covers=covers, traps=traps)


def _read_renovate(rel: str, text: str | None) -> _AutomationConfig:
    if _basename(rel) in _RENOVATE_UNPARSED:
        return _AutomationConfig(rel)
    try:
        config = json.loads(text or "")
    except ValueError:
        return _AutomationConfig(rel, readable=False, covers=set())
    if not isinstance(config, dict):
        return _AutomationConfig(rel, readable=False, covers=set())
    enabled = config.get("enabledManagers")
    if not isinstance(enabled, list):
        return _AutomationConfig(rel)
    names = {str(name) for name in enabled}
    return _AutomationConfig(rel, covers={eco for eco, accepted in _RENOVATE_MANAGERS.items() if names & set(accepted)})


def _required_coverage(stack: Stack) -> set[str]:
    """The ecosystems a dependency-update policy must reach: those a manifest names, plus GitHub Actions."""
    required = {eco for eco in stack.ecosystems - stack.source_only if eco in _DEPENDABOT_ECOSYSTEMS}
    if "github" in stack.ci_providers:
        required.add("github")
    return required


def _coverage_label(eco: str) -> str:
    return "github-actions" if eco == "github" else eco


def check_hyg09(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = _present(inventory, *_DEPENDENCY_AUTOMATION)
    if not found:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no dependency update automation",
            [
                _finding(
                    spec,
                    Verdict.FAIL,
                    "keep dependencies patched without manual sweeps",
                    "no Dependabot or Renovate configuration exists",
                    remediation="Add .github/dependabot.yml (or renovate.json) with an update schedule.",
                ),
            ],
        )

    configs = [
        _read_renovate(rel, inventory.read(rel)) if "renovate" in rel else _read_dependabot(rel, inventory.read(rel))
        for rel in found
    ]
    required = _required_coverage(stack)
    covered: set[str] = set()
    for config in configs:
        covered |= required if config.covers is None else config.covers
    missing = sorted(required - covered)
    unreadable = [config.path for config in configs if not config.readable]

    findings = [
        _finding(
            spec,
            Verdict.PARTIAL,
            "rely on the update policy reaching security updates",
            f"the `{entry.ecosystem or 'unnamed'}` entry sets `target-branch` together with "
            f"`{'`, `'.join(sorted(_TRAPPED_OPTIONS & set(entry.keys)))}`, and Dependabot drops those options for "
            "security updates, which always go to the default branch",
            evidence=[Evidence(config.path, line=entry.keys["target-branch"], note="target-branch")],
            path=f"{config.path}:{entry.keys['target-branch']}",
            remediation="Remove `target-branch` when it names the default branch; otherwise make that branch the "
            "default, so the entry's options apply to security updates too.",
        )
        for config in configs
        for entry in config.traps
    ]
    if missing and not unreadable:
        labels = ", ".join(_coverage_label(eco) for eco in missing)
        accepted = "; ".join(f"{_coverage_label(eco)}: {' or '.join(_DEPENDABOT_ECOSYSTEMS[eco])}" for eco in missing)
        findings.append(
            _finding(
                spec,
                Verdict.PARTIAL,
                "keep every ecosystem's dependencies under the update policy",
                f"the dependency-update configuration has no entry for {labels}",
                evidence=[Evidence(config.path) for config in configs],
                path=configs[0].path,
                remediation=f"Add an update entry for each detected ecosystem (Dependabot `package-ecosystem` "
                f"{accepted}), or the matching Renovate manager to `enabledManagers`.",
            )
        )
    if findings:
        return _outcome(
            spec, Verdict.PARTIAL, f"dependency automation at {found[0]} has {len(findings)} defect(s)", findings
        )
    if missing or len(unreadable) == len(configs):
        return _outcome(
            spec,
            Verdict.UNKNOWN,
            f"dependency automation at {', '.join(unreadable)} could not be read; coverage is not settled",
        )
    reach = ", ".join(_coverage_label(eco) for eco in sorted(required)) or "no ecosystem with a manifest"
    return _outcome(spec, Verdict.PASS, f"dependency automation configured at {found[0]}; covers {reach}")


def _reads_hyg_09():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.checks import hyg
    from audit.rules.reads import REPOSITORY_LEVEL, Reads, What, _held

    return Reads(
        where=(*_held(hyg, "_DEPENDENCY_AUTOMATION", REPOSITORY_LEVEL),),
        what=What("key"),
        binding="file",
        note=(
            "Dependabot: the package-ecosystem of each updates item, and target-branch with ignore or groups "
            "is a defect; Renovate JSON: enabledManagers. Each detected ecosystem, plus github-actions with "
            "GitHub CI, must be covered."
        ),
    )


# --- hyg_10 ---

_SPEC_HYG_10 = declare("HYG-10", "License present", "A", Severity.COSMETIC)

#: A line of the root README that leaves the licence to the owner as a step still to take: "Choose a license",
#: "pick a licence", "select the license", in any case. The greenfield scaffold's README says "Choose a license and add
#: a `LICENSE` file", because no tool picks a licence for the owner (a protective default). The line counts only when
#: it is an instruction: it opens with the verb, after an optional list marker (``-``, ``*``, ``+``, ``1.``, ``1)``),
#: task box (``[ ]``) or emphasis (``**``, ``_``). Prose that only mentions the choice ("This guide explains how to
#: choose a license") does not count, so a README without a licence step keeps its FAIL and its finding.
_LICENCE_PENDING_RE = re.compile(
    r"\s*(?:(?:[-*+]|\d+[.)])\s+)?(?:\[[ xX]\]\s+)?(?:\*\*|__|\*|_)?"
    r"(?:choose|pick|select)\s+(?:a|the|your)\s+licen[cs]e\b",
    re.IGNORECASE,
)


# ===========================================================================
# HYG-10 — license
# ===========================================================================


def _licence_pending_line(text: str) -> int | None:
    """The number of the first instruction line outside fenced code that leaves the licence to the owner, or None."""
    fenced = False
    for number, line in enumerate(text.splitlines(), start=1):
        if _FENCE_RE.match(line):
            fenced = not fenced
            continue
        if not fenced and _LICENCE_PENDING_RE.match(line):
            return number
    return None


def check_hyg10(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = _named_documents(inventory, ("license", "licence", "copying", "copyright", "unlicense"), root_only=True)
    if found:
        return _outcome(spec, Verdict.PASS, f"license present at {found[0]}")

    # No licence file. When the README records the licence as the owner's step still to take, the terms are an open
    # decision that no tool may make, so the verdict is UNKNOWN: it earns no credit, as a FAIL earns none, but it does
    # not report the owner's pending choice as a defect.
    readme = root_readme(inventory)
    text = inventory.read(readme) if readme else None
    pending = _licence_pending_line(text) if text else None
    if readme and pending is not None:
        return _outcome(
            spec,
            Verdict.UNKNOWN,
            f"no license file at the repository root; {readme}:{pending} leaves the licence to the owner, so the "
            "terms are not settled yet",
        )

    return _outcome(
        spec,
        Verdict.FAIL,
        "no license file at the repository root",
        [
            _finding(
                spec,
                Verdict.FAIL,
                "know the terms under which the code may be used",
                "no LICENSE (or COPYING) file exists at the repository root",
                remediation="Add a LICENSE file; choose one deliberately rather than defaulting "
                "to all rights reserved.",
            ),
        ],
    )


def _reads_hyg_10():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import GLOB, Reads, What, _at

    return Reads(
        where=(*_at(GLOB, "LICENSE*", "LICENCE*", "COPYING*", "COPYRIGHT*", "UNLICENSE*", "README*"),),
        what=What("exists"),
        binding="file",
        note=(
            "Root files only, any case, with a doc suffix or none. With no licence file, the root README is read for an "
            "instruction line outside fenced code that leaves the licence to the owner (the line, after an optional "
            "list marker, task box or emphasis, opens with choose, pick or select, then a, the or your, then license "
            "or licence, any case): that is UNKNOWN, not FAIL."
        ),
    )


# --- hyg_11 ---

_SPEC_HYG_11 = declare("HYG-11", "Branch protection declared as code", "B", Severity.COSMETIC)


#: CI providers that expose branch protection as configuration-as-code.
_PROTECTION_PROVIDERS = frozenset({"github", "gitlab"})


# ===========================================================================
# HYG-11 — branch protection declared as code
# ===========================================================================


#: An integration branch name: with another protected branch beside it, the repository runs a two-branch model
#: (work branch -> integration -> release), and the release branch needs a source-branch check.
_INTEGRATION_BRANCHES = frozenset({"dev", "develop", "development", "integration", "next"})

#: Per CI provider, the variables that hold a pull request's source branch.
_SOURCE_BRANCH_TOKENS: dict[str, tuple[str, ...]] = {
    "github": ("github.head_ref", "GITHUB_HEAD_REF", "pull_request.head.ref"),
    "gitlab": ("CI_MERGE_REQUEST_SOURCE_BRANCH_NAME",),
}

#: Keys whose value uses the source branch for something else: a concurrency group, a checkout ref.
_NOT_A_SOURCE_CHECK_RE = re.compile(r"^\s*-?\s*(?:group|ref)\s*:")


def _protection_pages(inventory: Inventory) -> tuple[list[str], list[str]]:
    """Files whose path names branch protection: ``(documents, other files)``. A document records the rules; any
    other such file (``.github/branch-protection.yml``) is read as configuration."""
    named = sorted(
        f.rel for f in inventory.files if "branch-protection" in f.rel.lower() or "branch_protection" in f.rel.lower()
    )
    documents = [rel for rel in named if _basename(rel).lower().endswith(_DOC_SUFFIXES)]
    return documents, [rel for rel in named if rel not in documents]


def _two_branch_model(rules: BranchRules) -> bool:
    literal = set(rules.literal_branches)
    integration = literal & _INTEGRATION_BRANCHES
    return bool(integration) and len(set(rules.branches) - integration) >= 1


def _source_branch_check(inventory: Inventory) -> tuple[str, int] | None:
    """The first workflow line that reads a pull request's source branch, outside a concurrency group or a
    checkout ref."""
    for provider, globs in CI_PROVIDERS.items():
        tokens = _SOURCE_BRANCH_TOKENS.get(provider)
        if not tokens:
            continue
        for rel in sorted(inventory.match(*globs)):
            for number, line in enumerate((inventory.read(rel) or "").splitlines(), start=1):
                code = line.split(" #", 1)[0]
                if code.lstrip().startswith("#") or _NOT_A_SOURCE_CHECK_RE.match(code):
                    continue
                if any(token in code for token in tokens):
                    return rel, number
    return None


def check_hyg11(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    rules = declared_branch_rules(inventory)
    documents, configs = _protection_pages(inventory)
    sources = sorted(set(rules.sources) | set(configs))
    if sources:
        declared = f"branch protection declared as code at {', '.join(sources)}"
        if not _two_branch_model(rules):
            return _outcome(spec, Verdict.PASS, declared)
        source_check = _source_branch_check(inventory)
        if source_check:
            rel, line = source_check
            return _outcome(spec, Verdict.PASS, f"{declared}; source-branch check at {rel}:{line}")
        protected = ", ".join(rules.branches)
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"{declared}; {protected} are protected but no CI job checks a pull request's source branch",
            [
                _finding(
                    spec,
                    Verdict.PARTIAL,
                    "rely on the release branch accepting changes from the integration branch only",
                    f"the rules protect {protected}, and no workflow reads the pull request's source branch",
                    evidence=[Evidence(rel, note="declares branch rules") for rel in sources],
                    remediation="Add a CI job on pull requests into the release branch that fails unless the source "
                    "branch is the integration branch, and make it a required status check (rulesets cannot "
                    "restrict the source branch).",
                ),
            ],
        )

    if rules.unreadable:
        return _outcome(
            spec,
            Verdict.UNKNOWN,
            f"{', '.join(rules.unreadable)} cannot be read as a ruleset (invalid JSON, or no rules list)",
        )

    if documents:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"branch protection recorded at {documents[0]}, not declared as code",
            [
                _finding(
                    spec,
                    Verdict.PARTIAL,
                    "review a change to the protected-branch rules like any other change",
                    f"{documents[0]} describes the rules, but no ruleset file or Terraform resource declares them",
                    evidence=[Evidence(rel, note="describes the rules") for rel in documents],
                    remediation="Export the rules as code: a JSON file per ruleset under .github/rulesets/ on "
                    "GitHub, or a Terraform protection resource. Keep the page as the summary.",
                ),
            ],
        )

    recognised = sorted(_PROTECTION_PROVIDERS & set(stack.ci_providers))
    if recognised:
        return _outcome(
            spec,
            Verdict.FAIL,
            f"{', '.join(recognised)} offers branch protection as code, none found",
            [
                _finding(
                    spec,
                    Verdict.FAIL,
                    "reproduce the protected-branch rules as code",
                    f"the {', '.join(recognised)} provider is detected but no branch-protection configuration exists",
                    remediation="Declare branch protection in code (a JSON file per ruleset under .github/rulesets/ "
                    "on GitHub, or a Terraform protection resource) so it is reviewed like any other change.",
                ),
            ],
        )

    return _outcome(
        spec,
        Verdict.UNKNOWN,
        "no CI provider recognised; whether branch protection can be declared as code is provider-dependent",
    )


def _reads_hyg_11():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, Reads, What, _at

    return Reads(
        where=(
            *_at(GLOB, ".github/rulesets/**/*.json"),
            *_at(ANY_DEPTH, ".github/settings.yml", "*.tf"),
            *_at(
                GLOB,
                "**/*branch-protection*",
                "**/*branch_protection*",
                ".github/workflows/*.yml",
                ".github/workflows/*.yaml",
            ),
            *_at(ANY_DEPTH, ".gitlab-ci.yml"),
        ),
        what=What("key"),
        binding="line",
        note=(
            "Declared rules: ruleset JSON, the branches: list of .github/settings.yml, Terraform protection "
            "resources, and any path holding branch-protection or branch_protection (a document records, "
            "another file declares). With an integration branch and another protected branch, one GitHub or "
            "GitLab CI line must read the pull request's source branch, outside a group: or ref: key. "
            ".github/settings.yml passes Inventory.has at any depth but is read at the root only."
        ),
    )


# --- hyg_13 ---

_SPEC_HYG_13 = declare(
    "HYG-13",
    "Contributing rules written",
    "B",
    Severity.COSMETIC,
    rule="The CONTRIBUTING document (root, .github/, .gitlab/ or docs/) points to the setup command, names the gate "
    "command and says CI runs the same, and states the rules for branches, commits and pull requests; no "
    "CONTRIBUTING document is UNKNOWN, because HYG-05 owns that finding.",
)


# ===========================================================================
# HYG-13 — contributing rules written
# ===========================================================================


#: (a) A Markdown link to the root README or AGENTS file, where the setup command lives: `[README.md](README.md)`,
#: `[setup](../README.md#development)`.
_SETUP_LINK_RE = re.compile(r"(?i)\]\(\s*/?(?:\.{1,2}/)*(?:readme|agents)\.md(?:#[^)\s]*)?\s*\)")

#: (a) A named setup command: `make setup`, `npm ci`, `pip install`, `uv sync`, `./scripts/bootstrap.sh`.
_SETUP_COMMAND_RE = re.compile(
    r"(?i)(?<![\w-])(?:"
    r"(?:make|just|task|mise run|(?:npm|pnpm|yarn|bun) run) (?:setup|bootstrap|install|init)"
    r"|(?:npm|pnpm|yarn|bun) (?:install|ci)"
    r"|(?:python3? -m )?pip install|uv sync|poetry install|pipenv install|bundle install|go mod download"
    r"|(?:\./)?(?:gradlew|mvnw) (?:build|assemble|install)|mvn install"
    r"|(?:\./)?(?:scripts?|bin)/(?:setup|bootstrap)"
    r")(?![\w-])"
)

#: (b) The gate command: a `check`, `verify`, `gate` or `ci` verb on a task runner: `make check`, `npm run check`,
#: `./gradlew check`, `mvn verify`.
_GATE_COMMAND_RE = re.compile(
    r"(?i)(?<![\w-])(?:make|just|task|mise run|(?:npm|pnpm|yarn|bun) run|pnpm|yarn|nox -s|tox -e|hatch run|poe"
    r"|(?:\./)?gradlew|(?:\./)?mvnw|mvn|gradle) (?:check|verify|gate|ci)(?![\w-])"
)

#: (b) A word that names CI. `CI` is upper case only, so "ci" in a command does not count.
_CI_WORD_RE = re.compile(r"\bCI\b|(?i:\bcontinuous integration\b|\bgithub actions\b|\bgitlab ci\b|\bpipelines?\b)")

#: (b) The word that says CI runs the same command as the contributor.
_SAME_RE = re.compile(r"(?i)\bsame\b")

#: (c) The three subjects whose rules the contributing file holds, each with the words that show it.
_WORKFLOW_SUBJECTS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("branches", re.compile(r"(?i)\bbranch(?:es|ing)?\b")),
    ("commits", re.compile(r"(?i)\bcommit(?:s|ted|ting)?\b")),
    ("pull requests", re.compile(r"(?i:\bpull[ -]requests?\b|\bmerge requests?\b)|\bPRs?\b|\bMRs?\b")),
)

#: The three items of P9.3.3 a to c, in order, as the check names them.
_CONTRIBUTING_ITEMS = (
    "a pointer to the setup command",
    "the gate command, and that CI runs the same",
    "the rules for branches, commits and pull requests",
)


def _paragraphs(text: str) -> list[tuple[int, str]]:
    """Each paragraph of ``text`` (lines between blank lines) with the number of its first line."""
    out: list[tuple[int, str]] = []
    start = 0
    lines: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if line.strip():
            if not lines:
                start = number
            lines.append(line)
        elif lines:
            out.append((start, "\n".join(lines)))
            lines = []
    if lines:
        out.append((start, "\n".join(lines)))
    return out


def _first_line(text: str, pattern: re.Pattern[str]) -> int | None:
    """The 1-based line of the first match of ``pattern`` in ``text``, or ``None``."""
    match = pattern.search(text)
    return None if match is None else text.count("\n", 0, match.start()) + 1


def _ci_runs_the_gate(text: str) -> int | None:
    """The line of the first CI word in a paragraph that also says "same" or names the gate command."""
    for start, paragraph in _paragraphs(text):
        line = _first_line(paragraph, _CI_WORD_RE)
        if line and (_SAME_RE.search(paragraph) or _GATE_COMMAND_RE.search(paragraph)):
            return start + line - 1
    return None


def _contributing_items(rel: str, text: str) -> dict[int, list[Evidence]]:
    """For each item of P9.3.3 a to c (0, 1, 2) that ``text`` shows, the evidence lines that show it."""
    found: dict[int, list[Evidence]] = {}
    setup = _first_line(text, _SETUP_LINK_RE) or _first_line(text, _SETUP_COMMAND_RE)
    if setup:
        found[0] = [Evidence(rel, line=setup, note="setup pointer")]
    gate = _first_line(text, _GATE_COMMAND_RE)
    ci_line = _ci_runs_the_gate(text)
    if gate and ci_line:
        found[1] = [Evidence(rel, line=gate, note="gate command"), Evidence(rel, line=ci_line, note="CI runs it")]
    subjects = [(label, _first_line(text, pattern)) for label, pattern in _WORKFLOW_SUBJECTS]
    if all(line for _, line in subjects):
        found[2] = [Evidence(rel, line=line, note=label) for label, line in subjects if line]
    return found


def check_hyg13(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    found = _named_documents(inventory, ("contributing",))
    if not found:
        return _outcome(
            spec,
            Verdict.UNKNOWN,
            "no CONTRIBUTING document to read; HYG-05 (CONTRIBUTING present) owns that finding",
        )
    texts = [(rel, text) for rel in found if (text := inventory.read(rel)) is not None]
    if not texts:
        return _outcome(
            spec, Verdict.UNKNOWN, f"{', '.join(found)} present but not readable as text (binary or oversized)"
        )

    shown: dict[int, list[Evidence]] = {}
    for rel, text in texts:
        for item, evidence in _contributing_items(rel, text).items():
            shown.setdefault(item, evidence)
    where = ", ".join(rel for rel, _ in texts)
    held = [_CONTRIBUTING_ITEMS[i] for i in sorted(shown)]
    missing = [label for i, label in enumerate(_CONTRIBUTING_ITEMS) if i not in shown]
    if not missing:
        lines = "; ".join(f"{e.note} at {e.path}:{e.line}" for i in sorted(shown) for e in shown[i])
        return _outcome(spec, Verdict.PASS, f"{where} holds {', '.join(held)} ({lines})")

    verdict = Verdict.PARTIAL if shown else Verdict.FAIL
    because = f"{where} does not hold {'; '.join(missing)}"
    evidence = [e for i in sorted(shown) for e in shown[i]]
    evidence += [Evidence(rel, line=1, note="contributing file") for rel, _ in texts]
    return _outcome(
        spec,
        verdict,
        f"{where} holds {len(shown)} of 3 contributing items; missing: {'; '.join(missing)}",
        [
            _finding(
                spec,
                verdict,
                "learn how to set up, check and propose a change from the contributing file",
                because,
                evidence=evidence,
                path=texts[0][0],
                remediation="Complete the contributing file: link the setup command in README.md or AGENTS.md "
                "rather than copy it, name the gate command and say that CI runs the same command, and state "
                "the rules for branches, commits and pull requests (the greenfield CONTRIBUTING.md is a model).",
            ),
        ],
    )


def _reads_hyg_13():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import REPOSITORY_LEVEL, Reads, What, _at

    return Reads(
        where=(*_at(REPOSITORY_LEVEL, "CONTRIBUTING*"),),
        what=What("phrase"),
        binding="paragraph",
        note=(
            "Item (b) needs a CI word and either same or the gate command in one paragraph (lines between "
            "blank lines); items (a), a link to README.md or AGENTS.md or a setup command, and (c), words for"
            " branches, commits and pull requests, are file-wide. The link target is never read."
        ),
    )


#: Pack checks, in catalogue order. The registry assembles every family's SPECS into the catalogue.
SPECS: tuple[CheckSpec, ...] = (
    _SPEC_HYG_01,
    _SPEC_HYG_02,
    _SPEC_HYG_03,
    _SPEC_HYG_04,
    _SPEC_HYG_05,
    _SPEC_HYG_06,
    _SPEC_HYG_07,
    _SPEC_HYG_08,
    _SPEC_HYG_09,
    _SPEC_HYG_10,
    _SPEC_HYG_11,
    _SPEC_HYG_13,
)

IMPLEMENTATIONS = {
    "HYG-01": check_hyg01,
    "HYG-02": check_hyg02,
    "HYG-03": check_hyg03,
    "HYG-04": check_hyg04,
    "HYG-05": check_hyg05,
    "HYG-06": check_hyg06,
    "HYG-07": check_hyg07,
    "HYG-08": check_hyg08,
    "HYG-09": check_hyg09,
    "HYG-10": check_hyg10,
    "HYG-11": check_hyg11,
    "HYG-13": check_hyg13,
}

READS = {
    "HYG-01": _reads_hyg_01,
    "HYG-02": _reads_hyg_02,
    "HYG-03": _reads_hyg_03,
    "HYG-04": _reads_hyg_04,
    "HYG-05": _reads_hyg_05,
    "HYG-06": _reads_hyg_06,
    "HYG-07": _reads_hyg_07,
    "HYG-08": _reads_hyg_08,
    "HYG-09": _reads_hyg_09,
    "HYG-10": _reads_hyg_10,
    "HYG-11": _reads_hyg_11,
    "HYG-13": _reads_hyg_13,
}
