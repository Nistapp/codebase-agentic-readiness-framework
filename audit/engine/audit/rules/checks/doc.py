# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`DOC` pack — documentation contract.

Anchor: `docs/framework/phased-approach.md` § Key Deliverables.

Implemented here: `DOC-01` … `DOC-05`. What each check reads, what makes a `PASS`, and the one place
``UNKNOWN`` is correct:

* **DOC-01** — a markdown file anywhere under `docs/` is the evidence. Absence of the directory is a
  real finding (`FAIL`), because a framework deliverable that does not exist is a fact, not an
  ambiguous one. `docs/` present with no markdown at all is `PARTIAL`. ``UNKNOWN`` is never used:
  the directory either has markdown or it does not.
* **DOC-02** — `docs/STYLE_GUIDE.md` present is the primary evidence; the entry instruction file
  naming it (the same reference `AGT-03` reads) is the second half. The guide must also hold the
  plain-language and the form sections (:data:`SECTIONS`), each by a heading or by a link to the section
  that holds the rules. Present, named and holding both is `PASS`; present but unnamed, or missing a
  section, is `PARTIAL`; absent is `FAIL`. Named but unreadable is ``UNKNOWN``: its sections cannot be
  seen. `AGT-03` is **not** required to have passed.
* **DOC-03** — `artefacts/` (or `artifacts/`) present and matched by an ignore rule, with no tracked
  member, is `PASS`. No scratch directory in the inventory is `PASS` ("no scratch directory in
  use"). Present but unmatched by any ignore rule is `FAIL` — that half is knowable without git.
  When the directory is ignored but git cannot report the tracked set the check returns ``UNKNOWN``
  rather than infer it (the same degradation `SEC-01` uses).
* **DOC-04** — an ADR directory (`docs/architecture/adrs/` or `docs/adr/`) with numbered entries and
  an index (a `README.md`/`index.md` beside them, or the directory's parent README) that lists them.
  No directory is `FAIL`; entries without an index, or an index that omits some, is `PARTIAL`. An entry that
  is a tombstone (:func:`_adr_tombstone`: marked superseded, deprecated, rejected or obsolete) is `PARTIAL`
  too: an agent loads it as a current instruction.
* **DOC-05** — the plain-language measures of the prose in `docs/` (``audit.rules.checks._prose``): the share of
  sentences over 25 words (20 in a numbered step), vague words per 1,000 words, and explanation or tutorial pages
  without a Mermaid diagram. Within every pass level is `PASS`; a long-sentence share over
  :data:`LONG_SHARE_FAIL` is `FAIL`; anything else outside a pass level is `PARTIAL`. Fewer than
  :data:`MIN_SENTENCES` sentences, or prose that is not English, is ``UNKNOWN``: the rules are for English.

Deliberate limit, recorded rather than hidden: ignore matching is the documented subset in
``audit.ignore`` (anchoring and ``**`` approximated), and an empty `docs/` directory is only visible
through the filesystem, so DOC-01 consults the target directly for that one case.
"""

from __future__ import annotations

from audit.rules.spec import CheckSpec
from audit.evaluate import CheckOutcome
from audit.findings import Finding, Verdict
from audit.scan import Inventory
from audit.rules.payloads import Payload
from audit.findings import Evidence, Severity, statement
from audit.rules.spec import declare
from audit.target import Target
import re
from dataclasses import dataclass
from audit.ignore import decide
from audit.rules.checks._common import directory_decision, is_sanctioned_member, scoped_rules, tracked_in_scope
from audit.rules.checks import _prose
from audit.rules.payloads import Counter

# --- shared helpers ---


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


def _has_exact(inventory: Inventory, rel: str) -> bool:
    """Exact path membership: unlike ``Inventory.has``, never a suffix match at any depth."""
    return any(f.rel == rel for f in inventory.files)


# --- doc_01 ---

_SPEC_DOC_01 = declare("DOC-01", "docs/ exists", "A", Severity.DEGRADER)


# ===========================================================================
# DOC-01 — docs/ exists with markdown
# ===========================================================================


def check_doc01(*, spec, target: Target, inventory, stack, components, session) -> CheckOutcome:
    markdown = sorted(
        f.rel for f in inventory.files if f.rel.startswith("docs/") and f.rel.lower().endswith((".md", ".markdown"))
    )
    if markdown:
        return _outcome(spec, Verdict.PASS, f"{len(markdown)} markdown file(s) under docs/")

    if (target.path / "docs").is_dir():
        return _outcome(
            spec,
            Verdict.PARTIAL,
            "docs/ exists but holds no markdown file",
            [
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.PARTIAL,
                    statement=statement(
                        "read the project's documentation", "docs/ exists but contains no markdown file"
                    ),
                    evidence=[Evidence("docs/")],
                    remediation="Add the canonical documentation pages to docs/ — a project overview "
                    "and the style guide at minimum.",
                ),
            ],
        )

    return _outcome(
        spec,
        Verdict.FAIL,
        "no docs/ directory",
        [
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.FAIL,
                statement=statement("find the project's documentation", "no docs/ directory exists in the repository"),
                remediation="Create docs/ as the canonical home for permanent knowledge, with "
                "docs/STYLE_GUIDE.md holding the authoring rules.",
            ),
        ],
    )


def _reads_doc_01():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import GLOB, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(GLOB, "docs/**/*.md", "docs/**/*.markdown"),
            *_at(ROOT, "docs"),
        ),
        what=What("exists"),
        binding="file",
        threshold="one or more Markdown files under docs/",
        note=("With no Markdown file, the folder docs is looked for on disk: present is PARTIAL, absent is FAIL."),
    )


# --- doc_02 ---

_SPEC_DOC_02 = declare("DOC-02", "docs/STYLE_GUIDE.md exists", "A", Severity.DEGRADER)


STYLE_GUIDE = "docs/STYLE_GUIDE.md"


@dataclass(frozen=True)
class Section:
    """One section the style guide must hold, by a heading or by a link to the section that holds the rules.

    ``phrase`` is matched as whole words in a heading's text, and in a link target's ``#`` fragment, after both are
    folded to lower case with each run of other characters read as one space. So "## 8. Plain Language",
    "### 3.1 Form follows content" and ``COMMUNICATION_RULES.md#2-plain-language-rules`` all count.
    """

    label: str
    phrase: str
    heading: str


#: The sections the style guide must hold (ruleset 2026-12-04.1), in the order a finding names them.
SECTIONS: tuple[Section, ...] = (
    Section("plain-language", "plain language", "Plain language"),
    Section("form", "form follows content", "Form follows content"),
)

_FENCE = re.compile(r"^\s*(```|~~~)")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
_CODE_SPAN = re.compile(r"(`+).+?\1")
#: An inline link's target, up to a space (a title follows) or the closing parenthesis.
_INLINE_TARGET = re.compile(r"\]\(\s*<?([^)\s>]*)")
#: A reference definition: ``[label]: target``.
_REF_TARGET = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s|$)")
_NOT_WORD = re.compile(r"[^a-z0-9]+")


def _instruction_text(inventory: Inventory) -> tuple[str, str]:
    """The entry instruction file and its text: canonical first, then the CLAUDE.md fallback."""
    for name in ("AGENTS.md", "CLAUDE.md"):
        text = inventory.read(name)
        if text:
            return name, text
    return "", ""


def _words(text: str) -> str:
    """``text`` in lower case, each run of other characters one space, padded so a phrase matches whole words."""
    return f" {_NOT_WORD.sub(' ', text.lower()).strip()} "


def _headings_and_fragments(text: str) -> tuple[list[str], list[str]]:
    """The heading texts and the link fragments of a Markdown page, outside fenced blocks and code spans."""
    headings: list[str] = []
    fragments: list[str] = []
    fenced = False
    for line in text.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        heading = _HEADING.match(line)
        if heading:
            headings.append(_words(heading.group(1)))
        prose = _CODE_SPAN.sub("", line)
        targets = _INLINE_TARGET.findall(prose)
        ref = _REF_TARGET.match(prose)
        if ref:
            targets.append(ref.group(1))
        fragments += [_words(target.split("#", 1)[1]) for target in targets if "#" in target]
    return headings, fragments


def missing_sections(text: str) -> list[Section]:
    """The sections of :data:`SECTIONS` that ``text`` holds neither as a heading nor as a link fragment."""
    headings, fragments = _headings_and_fragments(text)
    return [
        section for section in SECTIONS if not any(f" {section.phrase} " in place for place in (*headings, *fragments))
    ]


def _sections_gap(missing: list[Section]) -> str:
    return f"it has no {' or '.join(section.label for section in missing)} section"


def _sections_remediation(missing: list[Section]) -> str:
    headings = " and ".join(f'"{section.heading}"' for section in missing)
    plural = "sections" if len(missing) > 1 else "section"
    return (
        f"Add the {headings} {plural} to {STYLE_GUIDE}: the rules under a heading of that name, or the heading "
        "with a link to the section that holds the rules (for example COMMUNICATION_RULES.md#2-plain-language-rules)."
    )


# ===========================================================================
# DOC-02 — docs/STYLE_GUIDE.md exists, is named, and holds the plain-language and form sections
# ===========================================================================


def check_doc02(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    if not _has_exact(inventory, STYLE_GUIDE):
        return _outcome(
            spec,
            Verdict.FAIL,
            f"{STYLE_GUIDE} is not present",
            [
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.FAIL,
                    statement=statement(
                        "find the canonical authoring rules for documentation", f"{STYLE_GUIDE} does not exist"
                    ),
                    remediation="Create docs/STYLE_GUIDE.md and name it from the instruction file so "
                    "writers have one set of authoring rules.",
                ),
            ],
        )

    name, text = _instruction_text(inventory)
    named = bool(name and re.search(r"STYLE_GUIDE\.md", text))
    guide = inventory.read(STYLE_GUIDE)
    missing = missing_sections(guide) if guide is not None else []

    if named and guide is None:
        return _outcome(
            spec,
            Verdict.UNKNOWN,
            f"{STYLE_GUIDE} present and named in {name}, but it cannot be read (binary, too large or unreadable), "
            "so its plain-language and form sections are unknown",
        )
    if named and not missing:
        return _outcome(spec, Verdict.PASS, f"{STYLE_GUIDE} present and named in {name}")

    gaps: list[str] = []
    remediations: list[str] = []
    if not named:
        gaps.append(f"{name} does not name it" if name else "no instruction file names it")
        remediations.append(f"Name {STYLE_GUIDE} as canonical from the instruction file (see AGT-03).")
    if missing:
        gaps.append(_sections_gap(missing))
        remediations.append(_sections_remediation(missing))
    why = f"{STYLE_GUIDE} exists but {', and '.join(gaps)}"
    need = "know which authoring rules govern documentation" if not named else "find the plain-language and form rules"
    return _outcome(
        spec,
        Verdict.PARTIAL,
        why,
        [
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.PARTIAL,
                statement=statement(need, why),
                evidence=[Evidence(STYLE_GUIDE)],
                remediation=" ".join(remediations),
            ),
        ],
    )


def _reads_doc_02():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ROOT, Reads, What, _at

    return Reads(
        where=(*_at(ROOT, "docs/STYLE_GUIDE.md", "AGENTS.md", "CLAUDE.md"),),
        what=What("phrase", tuple(section.phrase for section in SECTIONS)),
        binding="file",
        threshold="present, named, and holding both sections",
        note=(
            "The exact path docs/STYLE_GUIDE.md, never a suffix match. The entry file (the DOC-02 module's own reader) "
            "must hold STYLE_GUIDE.md on any line, else PARTIAL. The guide must hold each phrase as whole words, in "
            "any case, in a heading or in the # fragment of a link target, outside fenced blocks and code spans, else "
            "PARTIAL; a guide named but unreadable is UNKNOWN."
        ),
    )


# --- doc_03 ---

_SPEC_DOC_03 = declare("DOC-03", "artefacts/ exists and is ignored", "B", Severity.DEGRADER)


#: Scratch directories the documentation contract keeps off-limits; both spellings are seen in the wild.
_SCRATCH_ROOTS: tuple[str, ...] = ("artefacts", "artifacts")


def _inventory_scratch(inventory: Inventory) -> list[str]:
    return sorted(f.rel for f in inventory.files if f.rel.split("/", 1)[0] in _SCRATCH_ROOTS)


# ===========================================================================
# DOC-03 — artefacts/ present and ignored
# ===========================================================================


def check_doc03(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    scratch = _inventory_scratch(inventory)
    inventory_roots = {rel.split("/", 1)[0] for rel in scratch}
    fs_roots = {root for root in _SCRATCH_ROOTS if (target.path / root).is_dir()}
    present_roots = sorted(inventory_roots | fs_roots)

    tracked = tracked_in_scope(target, inventory)
    rules = scoped_rules(target, inventory)
    tracked_scratch = sorted(
        rel
        for rel in (tracked or set())
        if rel.split("/", 1)[0] in _SCRATCH_ROOTS and not is_sanctioned_member(rel, rel.split("/", 1)[0], rules)
    )

    if not present_roots and not tracked_scratch:
        return _outcome(spec, Verdict.PASS, "no scratch directory in use")

    if tracked_scratch:
        return _outcome(
            spec,
            Verdict.FAIL,
            f"tracked: {', '.join(tracked_scratch[:8])}",
            [
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.FAIL,
                    statement=statement(
                        "treat the scratch directory as transient",
                        f"{len(tracked_scratch)} path(s) under {', '.join(present_roots or ['scratch'])}/"
                        f" are tracked by git",
                    ),
                    evidence=[Evidence(rel) for rel in tracked_scratch[:12]],
                    path=tracked_scratch[0],
                    remediation="Untrack the scratch contents (git rm --cached) — the ignore rule only "
                    "keeps future files out.",
                ),
            ],
        )

    decisions = {root: directory_decision(root, rules) for root in present_roots}
    for root in present_roots:
        if not decisions[root].ignored:
            for rel in scratch:
                inside = decide(rel, rules)
                if rel.startswith(root + "/") and inside.ignored:
                    decisions[root] = inside
                    break
    covered = any(decision.ignored for decision in decisions.values())
    if not covered:
        return _outcome(
            spec,
            Verdict.FAIL,
            f"{', '.join(present_roots)}/ present but not matched by any ignore rule",
            [
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.FAIL,
                    statement=statement(
                        "rely on transient scratch staying out of the repository",
                        f"{', '.join(present_roots)}/ exists but no ignore rule covers it",
                    ),
                    evidence=[Evidence(rel) for rel in scratch[:12]],
                    remediation=f"Add `{present_roots[0]}/` to .gitignore so scratch documents cannot "
                    f"be committed and agents do not read them as source of truth.",
                ),
            ],
        )

    if tracked is None:
        return _outcome(
            spec,
            Verdict.UNKNOWN,
            f"ignore rules cover {', '.join(present_roots)}/, but git could not report the tracked set",
        )

    by = sorted({d.rule.source for d in decisions.values() if d.ignored and d.rule is not None})
    via = f" by {', '.join(by)}" if by else ""
    return _outcome(spec, Verdict.PASS, f"{', '.join(present_roots)}/ present, ignored{via}, and untracked")


def _reads_doc_03():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit import ignore
    from audit.rules.checks import doc
    from audit.rules.reads import ANY_DEPTH, ROOT, Reads, What, _held

    return Reads(
        where=(
            *_held(doc, "_SCRATCH_ROOTS", ROOT),
            *_held(ignore, "IGNORE_FILE_NAMES", ROOT, {".gitignore": ANY_DEPTH}),
        ),
        what=What("exists"),
        binding="file",
        note=(
            "The scratch folders in the scan or on disk, the files git tracks there, and every ignore rule: "
            "the five root ignore files and each nested .gitignore. The folder's own .gitignore and a file a "
            "! rule re-includes are allowed."
        ),
    )


# --- doc_04 ---

_SPEC_DOC_04 = declare("DOC-04", "ADR directory and index", "A", Severity.COSMETIC)


#: The two ADR locations the framework's own docs use.
_ADR_DIRS: tuple[str, ...] = ("docs/architecture/adrs", "docs/adr")

_ADR_FILE_RE = re.compile(r"^\d{3,4}-[A-Za-z0-9._-]+\.md$")


# ===========================================================================
# DOC-04 — ADR directory and index
# ===========================================================================


def _adr_dir(inventory: Inventory) -> str | None:
    for directory in _ADR_DIRS:
        if any(f.rel.startswith(directory + "/") for f in inventory.files):
            return directory
    return None


#: ``0000-template.md`` is the blank a new ADR is copied from, not a decision.
_ADR_TEMPLATE_RE = re.compile(r"^\d{3,4}-(?:adr-)?template[._-]", re.IGNORECASE)


def _adr_entries(inventory: Inventory, directory: str) -> list[str]:
    return sorted(
        f.rel
        for f in inventory.files
        if f.rel.startswith(directory + "/")
        and _ADR_FILE_RE.match(f.rel.rsplit("/", 1)[-1])
        and not _ADR_TEMPLATE_RE.match(f.rel.rsplit("/", 1)[-1])
    )


#: A status line or field that retires the record: `Status: Superseded`, `* **Status:** Deprecated`,
#: `| Status | Rejected |` or front matter `status: superseded by ADR-0005`.
_TOMBSTONE_STATUS_RE = re.compile(
    r"^[ \t>*_|#-]*status[ \t*_:|-]*(superseded|deprecated|rejected|obsolete)\b", re.IGNORECASE | re.MULTILINE
)
#: A line that opens by pointing at the record that replaced this one.
_TOMBSTONE_POINTER_RE = re.compile(
    r"^[ \t>*_-]*(superseded\s+by|replaced\s+by|deprecated\s+(by|in\s+favou?r\s+of))\b",
    re.IGNORECASE | re.MULTILINE,
)
#: The MADR form: a `## Status` heading whose first line of text retires the record.
_STATUS_SECTION_RE = re.compile(
    r"^#{1,6}\s*status\s*\n(?:[ \t]*\n)*[ \t>*_-]*(superseded|deprecated|rejected|obsolete)\b",
    re.IGNORECASE | re.MULTILINE,
)


def _adr_tombstone(text: str) -> int | None:
    """The 1-based line that marks this ADR as retired, or ``None`` for a current record.

    Only a status line or field, a `## Status` section, or a line that opens with "superseded by",
    "replaced by" or "deprecated by / in favour of" counts. A word like "superseded" inside a sentence or a
    table of alternatives does not, so an ADR may still discuss a rejected option.
    """
    hits = [
        m.start() for rx in (_TOMBSTONE_STATUS_RE, _TOMBSTONE_POINTER_RE, _STATUS_SECTION_RE) for m in rx.finditer(text)
    ]
    if not hits:
        return None
    return text.count("\n", 0, min(hits)) + 1


def _adr_index(inventory: Inventory, directory: str) -> str | None:
    """A README/index beside the ADRs, falling back to the parent directory's README."""
    for candidate in (f"{directory}/README.md", f"{directory}/index.md", f"{directory}/_index.md"):
        if _has_exact(inventory, candidate):
            return candidate
    parent = directory.rsplit("/", 1)[0]
    for candidate in (f"{parent}/README.md", f"{parent}/index.md"):
        if _has_exact(inventory, candidate):
            return candidate
    return None


def check_doc04(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    directory = _adr_dir(inventory)
    if directory is None:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no ADR directory",
            [
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.FAIL,
                    statement=statement(
                        "find the decisions of record", "no ADR directory (docs/architecture/adrs/ or docs/adr/) exists"
                    ),
                    remediation="Add docs/architecture/adrs/ with NNNN-short-title.md files and a "
                    "README index that lists them.",
                ),
            ],
        )

    entries = _adr_entries(inventory, directory)
    if not entries:
        return _outcome(spec, Verdict.PARTIAL, f"{directory}/ exists but holds no numbered ADR")

    index = _adr_index(inventory, directory)
    findings: list[Finding] = []
    summaries: list[str] = []

    if index is None:
        summaries.append(f"{len(entries)} ADR(s) present but no index file")
        findings.append(
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.PARTIAL,
                statement=statement(
                    "discover the decisions of record from one page",
                    f"{directory}/ holds {len(entries)} ADR(s) but no index lists them",
                ),
                evidence=[Evidence(rel) for rel in entries[:12]],
                remediation="Add a README (or index) beside the ADRs, or list them from the architecture README.",
            )
        )
    else:
        text = inventory.read(index) or ""
        listed = [
            rel
            for rel in entries
            if rel.rsplit("/", 1)[-1] in text or re.search(rf"\b{rel.rsplit('/', 1)[-1][:4]}\b", text)
        ]
        if len(listed) < len(entries):
            summaries.append(f"{len(listed)}/{len(entries)} ADR(s) listed in {index}")
            findings.append(
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.PARTIAL,
                    statement=statement(
                        "find every decision of record",
                        f"{index} lists {len(listed)} of {len(entries)} ADRs in {directory}/",
                    ),
                    evidence=[Evidence(index)],
                    remediation="Add a row to the ADR index for each entry, in the same change set that adds the ADR.",
                )
            )

    tombstones = [(rel, line) for rel in entries if (line := _adr_tombstone(inventory.read(rel) or "")) is not None]
    if tombstones:
        summaries.append(f"{len(tombstones)} ADR(s) marked superseded, deprecated or rejected")
        findings.append(
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.PARTIAL,
                statement=statement(
                    "trust that every ADR it loads is a current decision",
                    f"{len(tombstones)} ADR(s) in {directory}/ are marked superseded, deprecated or rejected, "
                    "and an agent can apply them as current rules",
                ),
                evidence=[Evidence(rel, line, note="retired record") for rel, line in tombstones[:12]],
                remediation="Delete each retired ADR, with its index row and every reference to it; git keeps its "
                "history. When a decision changed, overwrite the current ADR in place and list the old choice under "
                "Alternatives Considered.",
            )
        )

    if findings:
        return _outcome(spec, Verdict.PARTIAL, "; ".join(summaries), findings)
    return _outcome(spec, Verdict.PASS, f"{len(entries)} ADR(s) indexed in {index}")


def _reads_doc_04():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import GLOB, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(GLOB, "docs/architecture/adrs/**/*.md", "docs/adr/**/*.md"),
            *_at(
                ROOT,
                "docs/architecture/adrs/README.md",
                "docs/architecture/adrs/index.md",
                "docs/architecture/adrs/_index.md",
                "docs/architecture/README.md",
                "docs/architecture/index.md",
                "docs/adr/README.md",
                "docs/adr/index.md",
                "docs/adr/_index.md",
                "docs/README.md",
                "docs/index.md",
            ),
        ),
        what=What("exists"),
        binding="file",
        threshold="every ADR listed in the index and none retired",
        note=(
            "Entries are NNN- or NNNN-slug.md files in the first folder that holds a file, less a template; "
            "each must appear in the index by file name or its first four characters. A status line, a "
            "superseded-by or replaced-by line, or a Status section that retires a record is PARTIAL."
        ),
    )


# --- doc_05 ---

_SPEC_DOC_05 = declare("DOC-05", "Docs are readable", "B", Severity.COSMETIC)


# ===========================================================================
# DOC-05 — docs are readable
# ===========================================================================

#: Pass levels and the FAIL level, documented in the check catalogue (02-check-catalogue.md) and the rubric.
LONG_SHARE_PASS = 0.10
LONG_SHARE_FAIL = 0.25
VAGUE_PER_1000_PASS = 1.0
#: Below this many sentences there is too little prose to measure.
MIN_SENTENCES = 10
#: Each list of places a finding cites is capped at this many entries.
_CITE = 8


def check_doc05(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    pages = sorted(
        f.rel
        for f in inventory.files
        if f.rel.startswith("docs/") and f.rel.lower().endswith((".md", ".markdown")) and f.has_text
    )
    if not pages:
        return _outcome(spec, Verdict.UNKNOWN, "no Markdown page under docs/ to read; DOC-01 owns that finding")

    total = _prose.ProseCounts()
    no_diagram: list[str] = []
    for rel in pages:
        counts, has_mermaid = _prose.measure(rel, inventory.read(rel) or "")
        total.add(counts)
        if _prose.needs_diagram(rel) and not has_mermaid:
            no_diagram.append(rel)

    if total.sentences < MIN_SENTENCES:
        return _outcome(
            spec,
            Verdict.UNKNOWN,
            f"{total.sentences} sentence(s) of prose in {len(pages)} page(s) under docs/; at least {MIN_SENTENCES} "
            "are needed to measure",
        )
    english = _prose.english_share(total)
    if english < _prose.ENGLISH_MIN_SHARE:
        return _outcome(
            spec,
            Verdict.UNKNOWN,
            f"the prose under docs/ does not read as English ({english:.0%} common English words, below "
            f"{_prose.ENGLISH_MIN_SHARE:.0%}); the plain-language rules are for English",
        )

    long_share = total.long_sentences / total.sentences
    vague_rate = 1000 * total.vague_words / total.words if total.words else 0.0
    data = Counter(
        value=total.long_sentences,
        unit="long sentences",
        breakdown={
            "sentences": total.sentences,
            "words": total.words,
            "long_sentences": total.long_sentences,
            "vague_words": total.vague_words,
            "pages": len(pages),
            "pages_without_diagram": len(no_diagram),
        },
    )
    measured = (
        f"{total.long_sentences}/{total.sentences} sentences over the limit ({long_share:.1%}), "
        f"{total.vague_words} vague word(s) ({vague_rate:.2f} per 1,000 words), "
        f"{len(no_diagram)} explanation or tutorial page(s) without a diagram, in {len(pages)} page(s)"
    )

    gaps: list[str] = []
    evidence: list[Evidence] = []
    if long_share > LONG_SHARE_PASS:
        gaps.append(f"{long_share:.1%} of sentences are over 25 words (pass: at most {LONG_SHARE_PASS:.0%})")
        evidence += [Evidence(rel, line=line, note="long sentence") for rel, line in total.long_at[:_CITE]]
    if vague_rate > VAGUE_PER_1000_PASS:
        gaps.append(f"{vague_rate:.2f} vague words per 1,000 words (pass: at most {VAGUE_PER_1000_PASS:g})")
        evidence += [Evidence(rel, line=line, note=f"vague: {word}") for rel, line, word in total.vague_at[:_CITE]]
    if no_diagram:
        gaps.append(f"{len(no_diagram)} explanation or tutorial page(s) have no Mermaid diagram")
        evidence += [Evidence(rel, note="no diagram") for rel in no_diagram[:_CITE]]

    if not gaps:
        return _outcome(spec, Verdict.PASS, measured, data=data)

    verdict = Verdict.FAIL if long_share > LONG_SHARE_FAIL else Verdict.PARTIAL
    why = "; ".join(gaps)
    return _outcome(
        spec,
        verdict,
        measured,
        [
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=verdict,
                statement=statement("rely on the documentation reading clearly to a new engineer", why),
                evidence=evidence,
                remediation="Rewrite the worst pages first: split sentences over 25 words, name the real item "
                "instead of a vague word, and add a Mermaid diagram to each explanation or tutorial page. Put the "
                "rules in the communication rules file under docs/ and link them from docs/STYLE_GUIDE.md, or put "
                "them in docs/STYLE_GUIDE.md itself. Add a prose check with a baseline that only goes down.",
            ),
        ],
        data=data,
    )


def _reads_doc_05():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import GLOB, Reads, What, _at

    return Reads(
        where=(*_at(GLOB, "docs/**/*.md", "docs/**/*.markdown"),),
        what=What(
            "word-list",
            (
                "simply",
                "just",
                "obviously",
                "clearly",
                "basically",
                "easily",
                "utilize",
                "utilise",
                "leverage",
                "in order to",
                "and/or",
                "etc",
            ),
        ),
        binding="file",
        threshold="at most 10% long sentences and 1 vague word per 1,000 words",
        note=(
            "Prose only (fences, tables, headings, comments, code spans and prose-check off regions skipped);"
            " a sentence over 25 words, or 20 in a numbered step, is long. Each page under docs/explanation/ "
            "or docs/tutorials/, less README.md and index.md, needs a Mermaid block."
        ),
    )


#: Pack checks, in catalogue order. The registry assembles every family's SPECS into the catalogue.
SPECS: tuple[CheckSpec, ...] = (
    _SPEC_DOC_01,
    _SPEC_DOC_02,
    _SPEC_DOC_03,
    _SPEC_DOC_04,
    _SPEC_DOC_05,
)

IMPLEMENTATIONS = {
    "DOC-01": check_doc01,
    "DOC-02": check_doc02,
    "DOC-03": check_doc03,
    "DOC-04": check_doc04,
    "DOC-05": check_doc05,
}

READS = {
    "DOC-01": _reads_doc_01,
    "DOC-02": _reads_doc_02,
    "DOC-03": _reads_doc_03,
    "DOC-04": _reads_doc_04,
    "DOC-05": _reads_doc_05,
}
