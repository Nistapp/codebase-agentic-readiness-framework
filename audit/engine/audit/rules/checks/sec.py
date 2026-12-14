# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""`SEC` pack — security hygiene.

Anchor: `docs/framework/phased-approach.md` § Key Deliverables.

Implemented here: `SEC-01` … `SEC-04`.

What each check reads and what makes it `UNKNOWN` rather than `FAIL`:

* **SEC-01** — the tracked `.env` half reads `audit.ignore.tracked_files`; the ignore half reads the
  ignore files directly (the scoped matcher, `audit.rules.checks._common.scoped_rules`), so a tracked `.env`
  that is *also* git-ignored is still seen. A tracked ``.env``/``.env.*`` (excluding committed templates such as
  ``.env.example``) is the blocker. So is a tracked file an ignore rule also matches
  (`audit.rules.checks._common.tracked_and_ignored`) with an env-like name: ``.env*``, ``*.env`` or ``env.*``,
  templates excepted (``config/prod.env`` force-added past ``*.env``). No tracked `.env` but ignore rules that miss the shape is
  `PARTIAL`. When git cannot report the tracked set the blocker half is `UNKNOWN` — never `PASS`,
  and the tracked set is never inferred from the walk.
* **SEC-02** — a pattern scan of **tracked text files** for the credential shapes in
  :data:`audit.probes.REDACTION_PATTERNS`. Findings carry path and line only; the matched value is
  never placed in the report (AGENTS.md §9). With no tracked set the scan falls back to the whole
  inventory and says so in `detail`. Committed templates (``*.example``/``*.sample``/``*.template``)
  and lines whose value is an obvious placeholder are skipped by a deterministic rule, so a
  documentation file that quotes the shape does not fail the check. A keyword (``token``, ``password``,
  ``api_key``) counts only when what it is assigned is a literal: a quoted string that is not a reference
  to the environment or a secret store (``os.environ/NAME``, ``${NAME}``, ``{{ secrets.NAME }}``), or,
  outside source code, a single plain unquoted token. In source code an unquoted value is a name or an
  expression (``token = match.group(1) or x``), never a literal. The keyword may end a compound name
  (``DB_PASSWORD``); a properties or env-style file counts a short value (6 characters, not 12); a token that
  names itself a sentinel (``Bearer sanity.check.invalid``) and a badge URL's public token do not count.
* **SEC-03** — ignore rules must cover a documented set of key/certificate/credential shapes
  (:data:`_SECRET_SHAPES`). Every required shape covered is `PASS`; some is `PARTIAL`; none is
  `FAIL`. The covered labels are stated in `detail`. A tracked file an ignore rule also matches whose name is
  one of the non-dotenv shapes (``server.key`` force-added past ``*.key``) is a `FAIL` with its own finding;
  when git cannot report the tracked set, that half is skipped and the coverage half stands alone.
* **SEC-04** — a known secret scanner (gitleaks, trufflehog, detect-secrets, secretlint and others) runs from a
  local hook (the root hook-manager files, ``.husky/*``, ``.githooks/*``) or from a CI file: named on one line, run
  through lint-staged whose config names it, or run through a runner target the line calls (an npm script, a make
  target followed through the Makefile). Either place is `PASS`. A scanner config or a runner target that runs a
  scanner no hook or CI line calls is `PARTIAL`. With no scanner seen, a GitHub job that calls a reusable workflow
  of another repository is `UNKNOWN`, since that workflow may scan; otherwise `FAIL`.

Deliberate limits, recorded rather than hidden. Ignore matching is the documented subset in
``audit.ignore`` (ADR-0009), so a shape is only credited when one of the probes actually matches. Content
reads are bounded by ``audit.scan``; a tracked file that is binary, oversized, or under a hard-excluded
directory is not scanned, and SEC-02 says which set it scanned. A tracked file an ignore rule covers stays in
the walk, so SEC-02 scans it.
"""

from __future__ import annotations

from audit.rules.spec import CheckSpec
from audit.evaluate import CheckOutcome
from audit.findings import Finding, Verdict
from audit.ignore import IgnoreRule, decide
from audit.rules.payloads import Payload, SecretShape, SecretShapes
from audit.findings import Evidence, Severity, statement
from audit.rules.spec import declare
from audit.rules.checks._common import scoped_rules, tracked_and_ignored, tracked_in_scope
import re
from audit.rules.checks._secret_allowlist import SecretAllowlist, load_secret_allowlist
from audit.probes import REDACTION_PATTERNS
from audit.scan import Inventory
from audit.rules.payloads import CredentialFile, CredentialMatrix
from audit.ignore import decide_path
import json
from audit.rules.checks._common import follow_makefile, runner_commands, runner_target, strip_shell_comment
from audit.stack import CI_PROVIDERS

# --- shared helpers ---

#: Committed templates that legitimately hold key *names* without secrets.
_ENV_TEMPLATE_BASENAMES: frozenset[str] = frozenset(
    {
        ".env.example",
        ".env.sample",
        ".env.template",
        ".env.dist",
        ".env.defaults",
        "env.example",
    }
)

_MAX_SECRET_FILES = 25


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


def _is_template_file(rel: str) -> bool:
    base = rel.rsplit("/", 1)[-1]
    return base in _ENV_TEMPLATE_BASENAMES or base.endswith((".example", ".sample", ".template", ".dist"))


def _path_covered(rel: str, rules: list[IgnoreRule]) -> bool:
    """Whether the rules ignore ``rel`` after every ``!`` exception, at the root and in a nested directory.

    A rule anchored with a leading ``/`` covers the root only (``/.env`` skips ``a/.env``); that is
    :func:`_root_only`. A rule that names a path with a slash inside it (``.aws/*``) is read as git reads it,
    anchored to the directory of its ignore file, and is credited as it always was.
    """
    return decide(rel, rules).ignored and (_nested_ignored(rel, rules) or not _leading_slash_rule(rel, rules))


def _nested_ignored(rel: str, rules: list[IgnoreRule]) -> bool:
    return decide("pkg/" + rel, rules).ignored


def _leading_slash_rule(rel: str, rules: list[IgnoreRule]) -> bool:
    rule = decide(rel, rules).rule
    return rule is not None and rule.pattern.startswith("/")


def _root_only(rel: str, rules: list[IgnoreRule]) -> bool:
    """Whether ``rel`` is covered only by a root-anchored rule (``/.env``), which skips the nested ``a/.env``."""
    return decide(rel, rules).ignored and not _path_covered(rel, rules)


def _shape_coverage(
    rules: list[IgnoreRule], probes: tuple[tuple[str, str], ...]
) -> tuple[list[str], list[str], list[str]]:
    """``(covered, root_only, missing)`` labels. Root-anchored rules cover the root, not nested files."""
    covered = [label for label, sample in probes if _path_covered(sample, rules)]
    root_only = [label for label, sample in probes if _root_only(sample, rules)]
    missing = [label for label, sample in probes if label not in covered and label not in root_only]
    return covered, root_only, missing


def _shapes_payload(
    rules: list[IgnoreRule], probes: tuple[tuple[str, str], ...], suggest: dict[str, str]
) -> SecretShapes:
    covered, root_only, missing = _shape_coverage(rules, probes)
    return SecretShapes(
        shapes=tuple(
            SecretShape(
                label=label,
                probe=sample,
                suggested=suggest.get(label, ""),
                covered=label in covered,
                root_only=label in root_only,
            )
            for label, sample in probes
        ),
        covered=tuple(covered),
        missing=tuple(missing),
        root_only=tuple(root_only),
    )


def _gaps(root_only: list[str], missing: list[str]) -> str:
    """The reason ignore coverage is incomplete, saying which shapes cover the root only."""
    parts = []
    if root_only:
        parts.append(
            f"root-anchored only: {', '.join(root_only)} (the rule covers the root, not nested files such as `a/.env`)"
        )
    if missing:
        parts.append(f"missing: {', '.join(missing)}")
    return "; ".join(parts)


# --- sec_01 ---

_SPEC_SEC_01 = declare("SEC-01", ".env untracked and ignored", "B", Severity.BLOCKER)


#: The `.env` shapes SEC-01 requires the ignore rules to cover.
_ENV_SHAPE_PROBES: tuple[tuple[str, str], ...] = (
    ("dotenv", ".env"),
    ("dotenv variant", ".env.local"),
)

_ENV_SHAPE_SUGGEST: dict[str, str] = {
    "dotenv": ".env",
    "dotenv variant": ".env.*",
}


def _unknown(spec, reason: str) -> CheckOutcome:
    return _outcome(spec, Verdict.UNKNOWN, reason)


def _is_env_name(rel: str) -> bool:
    base = rel.rsplit("/", 1)[-1]
    if base in _ENV_TEMPLATE_BASENAMES:
        return False
    return base == ".env" or base.startswith(".env.")


def _is_env_like_name(rel: str) -> bool:
    """Whether a tracked file an ignore rule also matches has an environment-file name (issue #12).

    The basename starts with ``.env`` (``.env``, ``.env.prod``, ``.envrc``), ends with ``.env`` (``prod.env``) or
    starts with ``env.`` (``env.prod``), and is not a committed template (:func:`_is_template_file`). This wider
    name rule applies only to a tracked file past an ignore rule; any other tracked file counts only by
    :func:`_is_env_name`.
    """
    if _is_template_file(rel):
        return False
    base = rel.rsplit("/", 1)[-1]
    return base.startswith(".env") or base.endswith(".env") or base.startswith("env.")


# ===========================================================================
# SEC-01 — .env untracked and ignored
# ===========================================================================


def check_sec01(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    rules = scoped_rules(target, inventory)
    covered, root_only, missing = _shape_coverage(rules, _ENV_SHAPE_PROBES)
    ignore_ok = not missing and not root_only
    shapes = _shapes_payload(rules, _ENV_SHAPE_PROBES, _ENV_SHAPE_SUGGEST)

    tracked = tracked_in_scope(target, inventory)
    if tracked is None:
        ignore_note = "ignore rules cover .env" if ignore_ok else f"ignore rules: {_gaps(root_only, missing)}"
        return _unknown(
            spec, f"git could not report tracked files, so a tracked .env cannot be ruled out ({ignore_note})"
        )

    ignored = tracked_and_ignored(target, inventory, rules) or []
    tracked_env = sorted({rel for rel in tracked if _is_env_name(rel)} | {r for r in ignored if _is_env_like_name(r)})
    if tracked_env:
        return _outcome(
            spec,
            Verdict.FAIL,
            f"tracked: {', '.join(tracked_env)}",
            [
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.FAIL,
                    statement=statement(
                        "read the repository without a credential leak", f"{', '.join(tracked_env)} is tracked by git"
                    ),
                    evidence=[Evidence(rel) for rel in tracked_env],
                    path=tracked_env[0],
                    remediation="Untrack the environment file (git rm --cached), add its shape to "
                    ".gitignore, and rotate any value it held.",
                ),
            ],
            data=shapes,
        )

    if ignore_ok:
        return _outcome(spec, Verdict.PASS, "no tracked .env and ignore rules cover the shape", data=shapes)

    return _outcome(
        spec,
        Verdict.PARTIAL,
        f"no tracked .env, but ignore rules are incomplete: {_gaps(root_only, missing)}",
        [
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.PARTIAL,
                statement=statement(
                    "trust that a future .env stays out of history",
                    f"ignore rules are incomplete ({_gaps(root_only, missing)})",
                ),
                evidence=[Evidence(rule.source, note=rule.pattern) for rule in rules[:8]],
                remediation="Add the .env shape without a leading slash (for example `.env` and `.env.*`) to "
                ".gitignore so an environment file cannot be committed by accident, at any depth.",
            ),
        ],
        data=shapes,
    )


def _reads_sec_01():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(ANY_DEPTH, ".env", ".env.*", "*.env", "env.*", ".gitignore"),
            *_at(ROOT, ".cbmignore", ".cursorignore", ".aiderignore", ".rooignore"),
        ),
        what=What("exists"),
        binding="file",
        note=(
            "Tracked files (git) whose base name is .env or starts with .env., less six template names, fail;"
            " so does a tracked file an ignore rule also matches whose base name starts with .env, ends with .env"
            " or starts with env., less the templates. The ignore rules (the five root ignore files and every nested .gitignore) are probed with .env "
            "and .env.local at the root and one folder down."
        ),
    )


# --- sec_02 ---

_SPEC_SEC_02 = declare("SEC-02", "No key-shaped strings in tracked files", "B", Severity.BLOCKER)


#: Values that are obviously not a secret, so a documentation line quoting a shape does not fire.
_PLACEHOLDER_RE = re.compile(
    r"(?i)<[^>]+>|your[_-]|xxx+|changeme|change[_-]?me|replace|example|placeholder|redacted|"
    r"dummy|fake|todo|none|null|\.\.\."
)


# ===========================================================================
# SEC-02 — no key-shaped strings in tracked files
# ===========================================================================

#: The keyword-assignment redaction pattern is the one that can over-fire: `id-token: write` in a CI
#: workflow is a permission, not a credential. The purely shape-based patterns (sk-, ghp_, AKIA,
#: BEGIN PRIVATE KEY, Bearer) are unambiguous and always fire.
_REDACTION_KEYWORD = next(p for p in REDACTION_PATTERNS if "api" in p.pattern)
_SHAPE_PATTERNS = tuple(p for p in REDACTION_PATTERNS if p is not _REDACTION_KEYWORD)
#: SEC-02's keyword pattern reads the redaction keywords as the last part of a compound name too:
#: ``DB_PASSWORD``, ``JWT_SECRET``, ``AUTH_TOKEN``, ``SECRET_KEY`` and ``AWS_SECRET_ACCESS_KEY``, which env-style
#: files and properties files use. ``\b`` alone missed them, because ``_`` is a word character. The keyword
#: must still be what is assigned, so ``TOKEN_URL=`` and ``password.min-length=`` are not credentials.
_KEYWORD_PATTERN = re.compile(
    r"(?i)(?:\b|(?<=_))(api[_-]?key|secret|token|password|passwd|pwd)(?:[_-]?(?:access[_-]?)?key)?\s*[:=]"
)
#: A token body that says it is not a credential: ``Bearer sanity.check.invalid`` in a test that asserts a 401.
_SENTINEL_RE = re.compile(r"(?i)invalid|example|dummy|placeholder|changeme|fake|sample|bogus|redacted|notreal")
#: A badge or shield image URL. Its ``?token=`` is a public read token for the badge, not a credential.
_BADGE_URL_RE = re.compile(r"""(?i)https?://[^\s"'<>()]*(?:badge|shields\.io)[^\s"'<>()]*""")
#: The redaction Bearer shape, and the same shape with its body captured so the body can be tested for a sentinel.
_BEARER_SHAPE = next(p for p in _SHAPE_PATTERNS if "Bearer" in p.pattern)
_BEARER_RE = re.compile(r"(?i)\bBearer\s+([A-Za-z0-9._\-]{16,})")
#: Files whose values are plain configuration (``key=value``): a properties file and an env-style file. A short
#: password there is still a password, so the length floor drops from 12 to 6. Commented-out lines count too:
#: ``# DB_PASSWORD=...`` is a credential kept in the file.
_SHORT_VALUE_SUFFIXES = (".properties", ".env")
_MIN_SECRET_LEN = 12
_MIN_SECRET_LEN_CONFIG = 6

#: What a keyword assignment assigns: the rest of the line after ``:``, ``=`` or ``:=``.
_ASSIGNED_VALUE_RE = re.compile(r"(?::=|[:=])\s*(.*)$")
_SECRET_VALUE_CHARSET_RE = re.compile(r"[0-9A-Z]|[^A-Za-z0-9\s]")
#: A string prefix that makes the literal a plain string (raw, bytes, unicode) and one that interpolates (f).
_STRING_PREFIX_RE = re.compile(r"^([rRbBuUfF]{1,2})(?=['\"])")
#: A value that names where a secret lives and is not the secret: a variable (``$X``, ``${X}``), a template
#: (``{{ secrets.X }}``, ``<%= X %>``, ``%(X)s``), LiteLLM's ``os.environ/NAME`` or a process-environment read.
_REFERENCE_RE = re.compile(r"^(?:\$|\{\{|<%|%\(|os\.environ/|process\.env\.|env:)")

#: A file in one of these languages assigns names and expressions, so ``token = a.b(c)`` there is code. Only a
#: quoted literal in it can be a credential. Configuration, scripts and documents assign plain values, so an
#: unquoted value in them can be one.
_CODE_SUFFIXES = (
    ".py",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".java",
    ".kt",
    ".scala",
    ".go",
    ".rs",
    ".rb",
    ".cs",
    ".php",
    ".swift",
    ".c",
    ".h",
    ".cc",
    ".cpp",
    ".hpp",
)


def _looks_secret_value(raw: str, *, in_code: bool = False, min_len: int = _MIN_SECRET_LEN) -> bool:
    """A deterministic guard for the keyword pattern: is what the keyword is assigned a credential?

    A credential is a literal. A quoted string is one unless it is a reference to a secret store or the
    environment. An unquoted value is one only in configuration, a script or a document, where it is a single
    plain token: in source code it is a name or an expression (``token = match.group(1) or x``), never a
    literal. A literal is long (``min_len`` characters or more: 12, or 6 in a properties or env-style file) and
    mixes in a capital, a digit or a symbol, which a CI permission such as ``id-token: write`` and a bare word
    are not. A literal that names itself a sentinel (``invalid``, ``dummy``, ``fake``) is not a credential.
    """
    value = raw.strip()
    prefix = _STRING_PREFIX_RE.match(value)
    if prefix:
        if "f" in prefix.group(1).lower():
            return False
        value = value[len(prefix.group(1)) :]
    quote = value[:1]
    if quote in ("'", '"'):
        end = value.find(quote, 1)
        literal = value[1 : end if end != -1 else len(value)]
    elif in_code:
        return False
    else:
        words = value.split()
        if not words:
            return False
        literal = words[0].rstrip(",;")
        if any(char in literal for char in "()[]"):
            return False
    literal = literal.strip()
    if _REFERENCE_RE.match(literal) or len(literal) < min_len or _SENTINEL_RE.search(literal):
        return False
    return bool(_SECRET_VALUE_CHARSET_RE.search(literal))


def _is_short_value_file(rel: str) -> bool:
    """A properties file or an env-style file (``.env``, ``.env.local``, ``prod.env``): plain ``key=value``."""
    base = rel.rsplit("/", 1)[-1]
    return base.endswith(_SHORT_VALUE_SUFFIXES) or base == ".env" or base.startswith(".env.")


def _shape_hit(line: str) -> bool:
    """An unambiguous credential shape. A Bearer token whose body names itself a sentinel is not one."""
    if any(pattern.search(line) for pattern in _SHAPE_PATTERNS if pattern is not _BEARER_SHAPE):
        return True
    return any(not _SENTINEL_RE.search(match.group(1)) for match in _BEARER_RE.finditer(line))


def _line_is_secret(line: str, *, in_code: bool = False, min_len: int = _MIN_SECRET_LEN) -> bool:
    line = _BADGE_URL_RE.sub(" ", line)
    if _shape_hit(line):
        return True
    for match in _KEYWORD_PATTERN.finditer(line):
        assignment = _ASSIGNED_VALUE_RE.search(line, match.start(1))
        if assignment and _looks_secret_value(assignment.group(1), in_code=in_code, min_len=min_len):
            return True
    return False


def _scan_secrets_allowlisted(
    inventory: Inventory, tracked: set[str] | None, allowlist: SecretAllowlist | None
) -> tuple[str, list[tuple[str, int]], list[tuple[str, int, str]]]:
    """``(scope, hits, suppressed)``: hits the repository has not allowlisted, and the ones it has (with the file)."""
    if tracked is None:
        scan_rels = sorted(f.rel for f in inventory.files if f.has_text)
        source = "whole inventory (tracked state unavailable)"
    else:
        scan_rels = sorted(f.rel for f in inventory.files if f.has_text and f.rel in tracked)
        source = "tracked text files"

    hits: set[tuple[str, int]] = set()
    suppressed: set[tuple[str, int, str]] = set()
    for rel in scan_rels:
        if _is_template_file(rel):
            continue
        text = inventory.read(rel)
        if not text:
            continue
        in_code = rel.endswith(_CODE_SUFFIXES)
        min_len = _MIN_SECRET_LEN_CONFIG if _is_short_value_file(rel) else _MIN_SECRET_LEN
        for line_no, line in enumerate(text.splitlines(), start=1):
            if not _line_is_secret(line, in_code=in_code, min_len=min_len):
                continue
            if _PLACEHOLDER_RE.search(line):
                continue
            by = allowlist.covering_source(rel, line_no, line) if allowlist else None
            if by:
                suppressed.add((rel, line_no, by))
            else:
                hits.add((rel, line_no))
    return source, sorted(hits), sorted(suppressed)


def _scan_secrets(inventory: Inventory, tracked: set[str] | None) -> tuple[str, list[tuple[str, int]]]:
    source, hits, _suppressed = _scan_secrets_allowlisted(inventory, tracked, None)
    return source, hits


def _by_file(pairs: list[tuple[str, int]]) -> dict[str, list[int]]:
    grouped: dict[str, list[int]] = {}
    for rel, line in pairs:
        grouped.setdefault(rel, []).append(line)
    return grouped


def check_sec02(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    tracked = tracked_in_scope(target, inventory)
    allowlist = load_secret_allowlist(inventory)
    source, hits, suppressed = _scan_secrets_allowlisted(inventory, tracked, allowlist)

    allowed_note = ""
    if suppressed:
        sources = sorted({by for _rel, _line, by in suppressed})
        allowed_note = f"{len(suppressed)} allowlisted by {', '.join(f'`{name}`' for name in sources)}"
    suppressed_files = tuple(
        CredentialFile(path=rel, lines=tuple(lines))
        for rel, lines in sorted(_by_file([(rel, line) for rel, line, _by in suppressed]).items())
    )
    allowlisted_by = tuple(sorted({by for _rel, _line, by in suppressed}))

    if not hits:
        summary = f"no credential-shaped strings in {source}"
        if allowed_note:
            summary = f"0 credential-shaped lines outside the allowlist in {source}; {allowed_note}"
        return _outcome(
            spec,
            Verdict.PASS,
            summary,
            data=CredentialMatrix(
                total=0,
                source=source,
                allowlisted=len(suppressed),
                allowlisted_by=allowlisted_by,
                suppressed=suppressed_files,
            ),
        )

    by_file = _by_file(hits)

    findings: list[Finding] = []
    for rel in sorted(by_file)[:_MAX_SECRET_FILES]:
        findings.append(
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.FAIL,
                statement=statement(
                    "keep credentials out of the repository and its history",
                    f"{rel} contains {len(by_file[rel])} credential-shaped line(s)",
                ),
                evidence=[Evidence(rel, line=line, note="credential-shaped string") for line in by_file[rel]],
                path=rel,
                remediation="Remove the value from the file and its history, load it from the "
                "environment, and rotate the credential. The report never records the "
                "value itself.",
            )
        )

    matrix = CredentialMatrix(
        total=len(hits),
        source=source,
        files=tuple(CredentialFile(path=rel, lines=tuple(by_file[rel])) for rel in sorted(by_file)),
        allowlisted=len(suppressed),
        allowlisted_by=allowlisted_by,
        suppressed=suppressed_files,
    )
    because = f"{len(hits)} credential-shaped line(s) across {len(by_file)} file(s) in {source}"
    if allowed_note:
        because += f"; {allowed_note}"
    return _outcome(spec, Verdict.FAIL, because, findings, data=matrix)


def _reads_sec_02():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import GLOB, ROOT, Reads, What, _at

    return Reads(
        where=(
            *_at(GLOB, "**"),
            *_at(ROOT, ".secrets.baseline", ".gitleaksignore", ".gitleaks.toml"),
        ),
        what=What("phrase"),
        binding="line",
        note=(
            "Each line of every tracked text file (less template names) is tested for a key shape or a "
            "keyword with a secret-looking literal; a line with a placeholder word is skipped. The root "
            "allowlists suppress a hit, .secrets.baseline and .gitleaksignore by path and line number."
        ),
    )


# --- sec_03 ---

_SPEC_SEC_03 = declare("SEC-03", "Ignore patterns cover secret shapes", "B", Severity.DEGRADER)


#: The ignore-rule shapes SEC-03 requires, as (label, representative path).
_SECRET_SHAPES: tuple[tuple[str, str], ...] = (
    ("dotenv", ".env"),
    ("dotenv variant", ".env.local"),
    ("ssh private key", "id_rsa"),
    ("PEM", "server.pem"),
    ("key", "server.key"),
    ("PKCS#12", "server.p12"),
    ("PFX", "server.pfx"),
    ("keystore", "app.keystore"),
    ("certificate (.crt)", "server.crt"),
    ("certificate (.cer)", "server.cer"),
    ("AWS credentials", ".aws/credentials"),
)

#: Suggested `.gitignore` entry per shape, surfaced in the report so the fix is concrete.
_SECRET_SHAPE_SUGGEST: dict[str, str] = {
    "dotenv": ".env",
    "dotenv variant": ".env.*",
    "ssh private key": "id_rsa*",
    "PEM": "*.pem",
    "key": "*.key",
    "PKCS#12": "*.p12",
    "PFX": "*.pfx",
    "keystore": "*.keystore",
    "certificate (.crt)": "*.crt",
    "certificate (.cer)": "*.cer",
    "AWS credentials": ".aws/*",
}

#: The shapes SEC-03 calls key material when a tracked file matches one past an ignore rule: every shape of
#: :data:`_SECRET_SHAPES` but the dotenv ones, which are SEC-01's. Each is matched by its suggested ignore entry, at
#: any depth (``.aws/*`` is read as ``**/.aws/*``), so the two lists cannot drift apart.
_KEY_MATERIAL_RULES: tuple[tuple[str, IgnoreRule], ...] = tuple(
    (label, IgnoreRule(pattern=("**/" + glob) if "/" in glob else glob, source="SEC-03"))
    for label, glob in _SECRET_SHAPE_SUGGEST.items()
    if label not in {"dotenv", "dotenv variant"}
)


def _key_material(rel: str) -> str | None:
    """The key shape (:data:`_KEY_MATERIAL_RULES`) a path's name matches, or ``None``."""
    for label, rule in _KEY_MATERIAL_RULES:
        if decide_path(rel, [rule]).ignored:
            return label
    return None


# ===========================================================================
# SEC-03 — ignore patterns cover secret shapes
# ===========================================================================


def check_sec03(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    rules = scoped_rules(target, inventory)
    no_rules_shapes = SecretShapes(
        shapes=tuple(
            SecretShape(label=label, probe=sample, suggested=_SECRET_SHAPE_SUGGEST.get(label, ""), covered=False)
            for label, sample in _SECRET_SHAPES
        ),
        missing=tuple(label for label, _sample in _SECRET_SHAPES),
    )
    if not rules:
        return _outcome(
            spec,
            Verdict.FAIL,
            "no ignore rules exist",
            [
                Finding(
                    check=spec.id,
                    severity=spec.severity,
                    phase=spec.phase,
                    verdict=Verdict.FAIL,
                    statement=statement(
                        "rely on the repository to keep secret shapes out",
                        "no .gitignore (or equivalent ignore file) exists",
                    ),
                    remediation="Add a .gitignore covering secrets (.env*, *.pem, *.key, *.p12, "
                    "*.pfx, *.keystore, id_rsa*, *.crt, *.cer, .aws/*).",
                )
            ],
            data=no_rules_shapes,
        )

    covered, root_only, missing = _shape_coverage(rules, _SECRET_SHAPES)
    shapes = _shapes_payload(rules, _SECRET_SHAPES, _SECRET_SHAPE_SUGGEST)
    detail = f"covered: {', '.join(covered)}" if covered else "no secret shapes covered"
    committed = _committed_key_material(target, inventory, rules)
    if not missing and not root_only and not committed:
        return _outcome(spec, Verdict.PASS, detail, data=shapes)

    findings: list[Finding] = []
    summary = [detail]
    verdict = Verdict.PASS
    if missing or root_only:
        verdict = Verdict.PARTIAL if covered or root_only else Verdict.FAIL
        summary.append(_gaps(root_only, missing))
        findings.append(
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=verdict,
                statement=statement(
                    "trust that secret shapes cannot be committed",
                    f"ignore rules are incomplete ({_gaps(root_only, missing)})",
                ),
                evidence=[Evidence(rule.source, note=rule.pattern) for rule in rules[:8]],
                remediation="Add the missing shapes to .gitignore — for example `.env.*`, `*.pem`, "
                "`*.key`, `*.p12`, `*.pfx`, `*.keystore`, `id_rsa*`, `*.crt`, `*.cer`, "
                "`.aws/*`.",
            )
        )
    if committed:
        verdict = Verdict.FAIL
        paths = [rel for rel, _label in committed]
        summary.append(f"tracked although ignored: {', '.join(paths[:_MAX_SECRET_FILES])}")
        findings.append(
            Finding(
                check=spec.id,
                severity=spec.severity,
                phase=spec.phase,
                verdict=Verdict.FAIL,
                statement=statement(
                    "trust that the ignore rules kept key material out of history",
                    f"{len(paths)} key file(s) an ignore rule matches are tracked by git",
                ),
                evidence=[Evidence(rel, note=label) for rel, label in committed[:_MAX_SECRET_FILES]],
                path=paths[0],
                remediation="Untrack the key file (git rm --cached), keep its ignore rule, and rotate the key "
                "or certificate it held.",
            )
        )
    return _outcome(spec, verdict, "; ".join(summary), findings, data=shapes)


def _committed_key_material(target, inventory, rules: list[IgnoreRule]) -> list[tuple[str, str]]:
    """``(path, shape)`` for each tracked file an ignore rule matches whose name is a key shape (issue #12).

    Empty when git cannot report the tracked set: the coverage half of SEC-03 still stands on its own.
    """
    return [
        (rel, label)
        for rel in tracked_and_ignored(target, inventory, rules) or []
        if (label := _key_material(rel)) is not None
    ]


def _reads_sec_03():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit import ignore
    from audit.rules.reads import ANY_DEPTH, ROOT, Reads, What, _held

    return Reads(
        where=(*_held(ignore, "IGNORE_FILE_NAMES", ROOT, {".gitignore": ANY_DEPTH}),),
        what=What("exists"),
        binding="file",
        note=(
            "The ignore rules are probed with eleven sample paths (.env, .env.local, id_rsa, server.pem, "
            "server.key, server.p12, server.pfx, app.keystore, server.crt, server.cer, .aws/credentials); "
            "nested .gitignore files come from the scan and from git ls-files. A tracked file an ignore rule also "
            "matches whose name is one of the nine non-dotenv shapes fails."
        ),
    )


# --- sec_04 ---

_SPEC_SEC_04 = declare(
    "SEC-04",
    "Secret scanner wired in a hook or CI",
    "B",
    Severity.DEGRADER,
    rule="A known secret scanner runs from a local hook (a hook-manager file, .husky/ or .githooks/) or from a CI "
    "workflow, directly, through lint-staged or through a runner target the hook or the workflow calls.",
)


#: The secret scanners SEC-04 knows, as (name, pattern on one command). A pattern never matches the scanner's own
#: config file (``.gitleaks.toml``, ``.secretlintrc.json``) or a scoped package (``@secretlint/...``): naming a
#: config is not running the tool.
_SCANNERS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(pattern))
    for name, pattern in (
        ("gitleaks", r"(?<![\w.-])gitleaks(?!\w)"),
        ("trufflehog", r"(?<![\w.-])trufflehog(?!\w)"),
        ("detect-secrets", r"(?<![\w.-])detect-secrets(?!\w)"),
        ("secretlint", r"(?<![\w.@/-])secretlint(?![\w/-])"),
        ("ggshield", r"(?<![\w.-])ggshield(?!\w)"),
        ("git-secrets", r"(?<![\w.-])git-secrets(?!\w)|\bgit\s+secrets\s+--(?:scan|pre_commit_hook)\b"),
        ("talisman", r"(?<![\w.-])talisman(?!\w)"),
        ("ripsecrets", r"(?<![\w.-])ripsecrets(?!\w)"),
        ("noseyparker", r"(?<![\w.-])nosey-?parker(?!\w)"),
        ("GitLab secret detection", r"\bSecret-Detection\.gitlab-ci\.yml\b"),
    )
)

#: One command of a line: a shell line runs each part between these separators.
_COMMAND_SPLIT = re.compile(r"&&|\|\||;|\|")

#: A command that installs a tool rather than runs it (``pip install detect-secrets``).
_INSTALL_RE = re.compile(
    r"\b(?:pip3?|pipx|uv\s+(?:pip|tool)|npm|pnpm|yarn|bun|brew|apt(?:-get)?|go|cargo|gem)\s+(?:install|add|i)\b"
)

#: A command that runs lint-staged, whose config then names the commands each staged file gets.
_LINT_STAGED_RE = re.compile(r"(?<![\w@/.-])lint-staged(?![\w-])")

#: A line that runs ``make`` (or ``$(MAKE)``), which :func:`follow_makefile` follows through the root Makefile.
_MAKE_RE = re.compile(r"(?:^|[\s;&|(])(?:make|\$[({]MAKE[)}])\s")

#: A GitHub Actions job that calls a reusable workflow of another repository, which the audit cannot read.
_REMOTE_WORKFLOW_RE = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?[\w.-]+/[\w.-]+/\.github/workflows/[^@\s'\"]+@")

#: How many runner targets deep a hook or CI line is followed (``npm run check`` -> ``npm run secrets`` -> ...).
_MAX_DEPTH = 4

#: The hook-manager files at the root, read line by line.
_HOOK_MANAGER_FILES: tuple[str, ...] = (".pre-commit-config.yaml", "lefthook.yml", "lefthook.yaml")

#: The hook folders whose files are the hooks themselves.
_HOOK_FOLDERS: tuple[str, ...] = (".husky/*", ".githooks/*")

#: lint-staged's config files at the root; the ``lint-staged`` key of the root ``package.json`` is read too.
_LINT_STAGED_FILES: tuple[str, ...] = (
    ".lintstagedrc",
    ".lintstagedrc.json",
    ".lintstagedrc.yaml",
    ".lintstagedrc.yml",
    ".lintstagedrc.js",
    ".lintstagedrc.cjs",
    ".lintstagedrc.mjs",
    "lint-staged.config.js",
    "lint-staged.config.cjs",
    "lint-staged.config.mjs",
)

#: A scanner's own config or baseline file: evidence that a scanner is set up, not that anything runs it.
_SCANNER_CONFIGS: tuple[str, ...] = (
    ".gitleaks.toml",
    ".gitleaksignore",
    ".secrets.baseline",
    ".secretlintrc",
    ".secretlintrc.json",
    ".secretlintrc.yaml",
    ".secretlintrc.yml",
    ".secretlintrc.js",
    ".secretlintrc.cjs",
    ".talismanrc",
    ".gitguardian.yaml",
    ".gitguardian.yml",
)


def _scanner_in(text: str) -> str | None:
    """The scanner one command line runs, or ``None``. A part of the line that installs a tool runs nothing."""
    for part in _COMMAND_SPLIT.split(text):
        if _INSTALL_RE.search(part):
            continue
        for name, pattern in _SCANNERS:
            if pattern.search(part):
                return name
    return None


#: A YAML ``name:`` line labels a job, a step or a hook; it runs nothing (``name: Scan with gitleaks``).
_NAME_LINE_RE = re.compile(r"^\s*(?:-\s+)?name\s*:")


def _code(line: str) -> str:
    """A line less its comment: a whole-line ``#`` comment or a ``name:`` label is no code, and a trailing comment is
    cut off."""
    if line.lstrip().startswith("#") or _NAME_LINE_RE.match(line):
        return ""
    return strip_shell_comment(line)


#: The lint-staged config files that are JavaScript, whose comments start with ``//`` or ``/*``.
_JS_SUFFIXES: tuple[str, ...] = (".js", ".cjs", ".mjs")


def _js_code(line: str) -> str:
    """A line of a JavaScript config less its comment: a line that opens or goes on with a block comment (``/*``,
    ``*``) is no code, and a ``//`` comment is cut off unless it sits inside a quoted string."""
    stripped = line.lstrip()
    if stripped.startswith(("/*", "*")):
        return ""
    quote = ""
    index = 0
    while index < len(line):
        char = line[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = ""
        elif char in "'\"`":
            quote = char
        elif line.startswith("//", index):
            return line[:index]
        index += 1
    return line


def _runs_lint_staged(text: str) -> bool:
    """Whether one command line runs lint-staged. A part of the line that installs it runs nothing."""
    return any(_LINT_STAGED_RE.search(part) and not _INSTALL_RE.search(part) for part in _COMMAND_SPLIT.split(text))


def _strings(value: object) -> list[str]:
    """Every string a JSON value holds, in order."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [text for item in value for text in _strings(item)]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings(item)]
    return []


def _lint_staged(inventory) -> tuple[str, str] | None:
    """``(config, scanner)`` when a lint-staged config runs a scanner on staged files, else ``None``.

    Every config place is read, so the answer does not hang on which one a fixture holds.
    """
    found: list[tuple[str, str]] = []
    try:
        manifest = json.loads(inventory.read("package.json") or "{}")
    except json.JSONDecodeError:
        manifest = {}
    block = manifest.get("lint-staged") if isinstance(manifest, dict) else None
    for command in _strings(block):
        name = _scanner_in(command)
        if name:
            found.append(("package.json lint-staged", name))
            break
    for rel in _LINT_STAGED_FILES:
        code = _js_code if rel.endswith(_JS_SUFFIXES) else _code
        for line in (inventory.read(rel) or "").splitlines():
            name = _scanner_in(code(line))
            if name:
                found.append((rel, name))
                break
    return found[0] if found else None


class _Runs:
    """What a hook or CI line runs: a scanner by name, through lint-staged, or through a runner target."""

    def __init__(self, inventory) -> None:
        runners = runner_commands(inventory)
        self.runners = runners
        self.targets: dict[str, str] = {}
        for _runner, commands in reversed(runners):
            self.targets.update(commands)
        self.makefile = any(runner == "Makefile" for runner, _commands in runners)
        self.inventory = inventory
        self.lint_staged = _lint_staged(inventory)

    def scanner(self, text: str, depth: int = 0) -> str | None:
        name = _scanner_in(text)
        if name:
            return name
        if self.lint_staged and _runs_lint_staged(text):
            config, name = self.lint_staged
            return f"{name} through lint-staged ({config})"
        if depth >= _MAX_DEPTH:
            return None
        if self.makefile and _MAKE_RE.search(" " + text):
            hit = follow_makefile(self.inventory, text, lambda line: _scanner_in(line) is not None)
            if hit:
                where, line = hit
                name = _scanner_in(line) or ""
                return f"{name} through make {where}" if where else name
        for part in _COMMAND_SPLIT.split(text):
            target = runner_target(part)
            if target and target in self.targets:
                via = self.scanner(self.targets[target], depth + 1)
                if via:
                    return via if " through " in via else f"{via} through {target}"
        return None


def _hits(inventory, runs: _Runs, files: list[str]) -> list[tuple[str, int, str]]:
    """``(file, line, what)`` for each line of ``files`` that runs a secret scanner."""
    hits: list[tuple[str, int, str]] = []
    for rel in files:
        for number, line in enumerate((inventory.read(rel) or "").splitlines(), start=1):
            code = _code(line)
            what = runs.scanner(code) if code.strip() else None
            if what:
                hits.append((rel, number, what))
    return hits


def _ci_files(inventory) -> list[str]:
    return [rel for globs in CI_PROVIDERS.values() for rel in sorted(inventory.match(*globs))]


def _remote_workflows(inventory, ci_files: list[str]) -> list[tuple[str, int]]:
    """``(workflow, line)`` for each job that calls a reusable workflow of another repository."""
    return [
        (rel, number)
        for rel in ci_files
        if rel.startswith(".github/workflows/")
        for number, line in enumerate((inventory.read(rel) or "").splitlines(), start=1)
        if _REMOTE_WORKFLOW_RE.match(line)
    ]


def _configured(inventory, runs: _Runs) -> list[Evidence]:
    """A scanner that is set up but that no hook or CI line runs: each config file at the path where it sits, or a
    runner target that runs it."""
    evidence = [Evidence(rel, note="scanner config") for rel in sorted(inventory.match(*_SCANNER_CONFIGS))]
    for runner, commands in runs.runners:
        for target, command in sorted(commands.items()):
            name = _scanner_in(command)
            if name:
                evidence.append(Evidence(runner, note=f"{target} runs {name}"))
    return evidence


def _finding(spec, verdict: Verdict, because: str, evidence: list[Evidence], remediation: str) -> Finding:
    return Finding(
        check=spec.id,
        severity=spec.severity,
        phase=spec.phase,
        verdict=verdict,
        statement=statement("trust that a committed secret is caught before it reaches the remote", because),
        evidence=evidence,
        remediation=remediation,
    )


_REMEDIATION = (
    "Run a pinned secret scanner (gitleaks, detect-secrets, secretlint or trufflehog) on the staged files in the "
    "pre-commit hook and on the whole tree in a blocking CI step, with a committed baseline for the known hits."
)


# ===========================================================================
# SEC-04 — secret scanner wired in a hook or CI
# ===========================================================================


def check_sec04(*, spec, target, inventory, stack, components, session) -> CheckOutcome:
    runs = _Runs(inventory)
    hook_files = [*_HOOK_MANAGER_FILES, *sorted(inventory.match(*_HOOK_FOLDERS))]
    hook = _hits(inventory, runs, hook_files)
    ci_files = _ci_files(inventory)
    ci = _hits(inventory, runs, ci_files)
    seen_hook = ", ".join(sorted({f"{what} ({rel})" for rel, _line, what in hook}))
    seen_ci = ", ".join(sorted({f"{what} ({rel})" for rel, _line, what in ci}))
    detail = f"hook: {seen_hook or 'none'}; CI: {seen_ci or 'none'}"
    if hook or ci:
        return _outcome(spec, Verdict.PASS, detail)

    remote = _remote_workflows(inventory, ci_files)
    if remote:
        return _outcome(
            spec,
            Verdict.UNKNOWN,
            f"{detail}; a workflow calls a reusable workflow of another repository, which may run a scanner the "
            "audit cannot read",
        )

    configured = _configured(inventory, runs)
    if configured:
        return _outcome(
            spec,
            Verdict.PARTIAL,
            f"{detail}; a scanner is set up, but no hook or CI step runs it",
            [
                _finding(
                    spec,
                    Verdict.PARTIAL,
                    "a secret scanner is set up, but no hook and no CI step runs it",
                    configured,
                    "Call the scanner from the pre-commit hook on the staged files and from a blocking CI step on "
                    "the whole tree.",
                )
            ],
        )

    searched = [
        Evidence(rel, note="runs no secret scanner")
        for rel in [*hook_files, *ci_files]
        if inventory.read(rel) is not None
    ]
    return _outcome(
        spec,
        Verdict.FAIL,
        f"{detail}; no secret scanner runs in a hook or in CI",
        [
            _finding(
                spec,
                Verdict.FAIL,
                "no hook and no CI step runs a secret scanner",
                searched or [Evidence("<repository>", note="no hook and no CI workflow")],
                _REMEDIATION,
            )
        ],
    )


def _reads_sec_04():
    """What this check reads in a target; ``audit/rules/reads.py`` gathers it into ``READS``."""
    from audit.rules.reads import ANY_DEPTH, GLOB, ROOT, Reads, What, _at, _runners

    return Reads(
        where=(
            *_at(ROOT, *_HOOK_MANAGER_FILES),
            *_at(GLOB, *_HOOK_FOLDERS),
            *_at(GLOB, ".github/workflows/*.yml", ".github/workflows/*.yaml"),
            *_at(ANY_DEPTH, ".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml"),
            *_at(ROOT, ".circleci/config.yml"),
            *_at(GLOB, ".buildkite/**/*.yml"),
            *_runners(),
            *_at(ROOT, *_LINT_STAGED_FILES),
            *_at(ANY_DEPTH, *_SCANNER_CONFIGS),
        ),
        what=What("phrase"),
        binding="line",
        note=(
            "One line of a hook-manager file, a .husky/ or .githooks/ hook, or a CI file runs a known secret scanner "
            "(gitleaks, trufflehog, detect-secrets, secretlint, ggshield, git-secrets, talisman, ripsecrets, nosey "
            "parker, GitLab's Secret-Detection template): by name, through lint-staged whose config (the root "
            "package.json lint-staged key or a lint-staged config file) runs one, or through a runner target "
            "(npm script, make target followed through the Makefile, and the other root runners). A scanner config "
            "file at any depth, or a runner target that runs a scanner no hook or CI line calls, is PARTIAL; a "
            "reusable workflow of another repository with no scanner seen is UNKNOWN."
        ),
    )


#: Pack checks, in catalogue order. The registry assembles every family's SPECS into the catalogue.
SPECS: tuple[CheckSpec, ...] = (
    _SPEC_SEC_01,
    _SPEC_SEC_02,
    _SPEC_SEC_03,
    _SPEC_SEC_04,
)

IMPLEMENTATIONS = {
    "SEC-01": check_sec01,
    "SEC-02": check_sec02,
    "SEC-03": check_sec03,
    "SEC-04": check_sec04,
}

READS = {
    "SEC-01": _reads_sec_01,
    "SEC-02": _reads_sec_02,
    "SEC-03": _reads_sec_03,
    "SEC-04": _reads_sec_04,
}
