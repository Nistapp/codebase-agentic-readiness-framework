# AGENTS.md

> **Adapted from:** the greenfield (`greenfield/`) `AGENTS.md` template v1.1.0, retargeted from npm/TypeScript
> to this stdlib-only Python project.
> **Purpose:** This file governs how AI coding agents (Antigravity, Claude Code, Gemini CLI, opencode, etc.)
> work inside this repository.
> **Action:** Treat it as authoritative for agent behaviour here. Changes to it are code changes — review
> them the same way.

---

## 1. Project Overview

`python-agentic-audit` is a **read-only agentic-readiness scanner for existing repositories**. It is the
brownfield half of the agentic-readiness toolchain: `python-agentic-bootstrap` proves a new project *starts*
ready; this audit measures how far an existing repository is from the same bar and reports an ordered backlog.
It is also the deterministic engine of the brownfield recipes in `audit/` and `implement/` ([README](../README.md)).
The "no LLM" rules below bind this engine, not the recipes around it.

It is written in **Python 3.11+ using the standard library only**, with **no install step** — a fresh clone
runs `python3 -m audit <target>` immediately. That constraint is not stylistic: the audit must run before the
target's toolchain exists and on a machine where nothing is installed.

**Key Design Invariants:**

- **Reports, does not gate.** A completed scan exits `0` whatever it finds; exit `2` only with `--fail-on`
  or a `--baseline` regression (ADR-0001).
- **Read-only on the target.** Output goes to `--out`; the writer refuses when the CWD is inside the target
  (ADR-0002).
- **Deterministic.** No LLM, no network by default. Same target + flags + ruleset ⇒ identical report,
  differing only in the provenance timestamp (ADR-0004).
- **`UNKNOWN` and `ATTEST` earn no credit** and are never rendered as passes. Absence of evidence is not a
  pass.
- **Standard library only.** No third-party import may ever be added to `audit/` or `build.py`.
- **Zero specification drift.** Code and the architecture specs stay synchronized in the same change set.
- **Empirical grounding.** Never document an aspirational feature as an existing fact; `UNKNOWN` is stated as
  `UNKNOWN`.

---

## 2. Architectural Boundaries

Agents MUST respect the following structural rules.

### 2.1 Pipeline modules (`audit/`)

| Module | Responsibility |
|---|---|
| `audit/__main__.py` | Process entry point: `main(argv=None) -> int`, callable with no arguments (future console script), and `entry()`, the zipapp entry point that exits with `main()`'s code. |
| `audit/cli.py` | Argument surface and exit codes only — no scan logic. |
| `audit/target.py` | Target guard and git provenance capture. |
| `audit/scan.py` | Bounded traversal, file classification, bounded content reads, grep. |
| `audit/globs.py` | The one path-glob matcher: a glob from the root, matched folder by folder (`*` stays inside a name, `**` matches any number of folders). |
| `audit/stack.py` | Ecosystem / package manager / CI / test-framework / hook detection. |
| `audit/components.py` | Declared components (depth 1) plus candidate components. |
| `audit/probes.py` | Tier-C runner: allow-list, timeouts, **capture-time** redaction. |
| `audit/evaluate.py` | Verdicts, scoring, exit codes, the unattested list, provenance. |
| `audit/findings.py` | Severity ordering, the finding model, the "An agent cannot X because Y" sentence form. |
| `audit/rules/registry.py` | The check catalogue, assembled from the families' `SPECS` in the order of `FAMILIES`; framework anchors; `ruleset_hash()`. |
| `audit/rules/spec.py` | The check specification type (`CheckSpec`), `declare`, and the pack anchors. Imports no check module. |
| `audit/rules/variants.py` | **The** instruction-variant table — one data structure, in code. |
| `audit/rules/payloads.py` | Typed, `kind`-discriminated structured check payloads (ADR-0007). |
| `audit/rules/reads.py` | The read types and helpers, and `READS`: what each check reads (places, text, binding), keyed by check id, gathered from each check module's `reads()`. Data for the consistency map, never for a verdict: a check module imports it only inside `reads()`, so an audit run never loads it, and the ruleset hash leaves it out. |
| `audit/rules/checks/` | One package per check pack, `<family>/<pack>_NN.py` per check plus `_shared.py`. Each family exposes `SPECS` and an `IMPLEMENTATIONS` dict. |
| `audit/report/model.py` | **The** schema-v2 report model — the JSON render contract (ADR-0007). |
| `audit/report/presentation.py` | The Markdown template (sections, columns, editorial wording), in code. |
| `audit/report/md_render.py` | Generic section/table renderer over the report dict. |
| `audit/report/md_writer.py` | Thin file-facing Markdown writer over the model. |
| `build.py` | Zipapp builder producing `dist/audit.pyz`. |
| `tests/` | Stdlib `unittest` suite: cross-pack and pipeline tests at the top, one package per check pack under `tests/packs/<pack>/`, fixtures under `tests/fixtures/`. |

### 2.2 Hard boundary rules

1. **Core logic never writes to the target.** Every artifact goes to `--out`, which must be outside the
   target. The writer refuses to drop a report inside the repository it audits.
2. **Tier-C probes are opt-in by construction.** A probe runs only when `--run-gates` is set **and** the
   verb is named in `--allow-probe`. There is no default probe.
3. **No third-party dependency.** `audit/` and `build.py` import from the standard library only. A data file
   cannot ship inside a `.pyz` via `Path(__file__)` — that is why `variants.py` is code, and it stays code.
4. **The framework is normative.** Where this tool's docs and
   the framework (the root of this repository, [README](../../README.md)) disagree, **the framework wins and this tool has a defect**.
   Resolve it here, never by weakening the tool.
5. **Findings carry evidence.** No verdict without the evidence that produced it. `UNKNOWN` is used when
   evidence cannot be gathered — it is never upgraded to `PASS` for convenience.

---

## 3. Tech Stack & Tooling

| Concern | Tool | Rule |
|---|---|---|
| Language | Python 3.11+ | Standard library only; `from __future__ import annotations`. |
| Runtime | `python3` | No install step: `python3 -m audit <target>` from a fresh clone. |
| Tests | stdlib `unittest` | `python3 -m unittest discover -s tests`. No pytest dependency. |
| Dev tools | ruff, mypy, detect-secrets via `uvx` | Pinned in `dev/tools/pyproject.toml`, never in the `Makefile` (ADR 0003). Never imported by `audit/` or `build.py`. |
| Build | `zipapp` | `python3 build.py` → `dist/audit.pyz`; source tree is the artifact of record. |
| Index | `codebase-memory-mcp` | Mandatory for structural queries (see [§4](#4-codebase-memory-mcp-integration)). |
| Docs | Diátaxis + [`../docs/STYLE_GUIDE.md`](../../docs/STYLE_GUIDE.md) | The shared style guide is canonical (see [§8](#8-documentation-contract)). |

### 3.1 Standardized command surface

The framework's verbs are the contract. The runner is the **root `Makefile`** of this repository
([root `AGENTS.md`](../../AGENTS.md)); CI runs the same targets. Run them from the repository root.

| Verb | Command | What it covers here |
|---|---|---|
| `format` | `make format` | ruff format over `audit`, `implement`, `dev` and `greenfield/bootstrap`. |
| `format:check` | `make format:check` (alias `make format-check`) | ruff format check plus ruff lint rules, over `audit`, `implement`, `dev` and `greenfield/bootstrap`, counted against `.quality-baseline.json`. |
| `lint` | `make lint` | ruff lint rules over `audit`, `implement`, `dev` and `greenfield/bootstrap`, read-only. |
| `typecheck` | `make typecheck` | mypy strict, on `audit/tools`, `implement/tools`, `dev`, `greenfield/bootstrap` and this directory's `build.py`. The rest of the engine joins later through a ratchet. |
| `test` | `make test` | `python3 -m unittest discover -s tests` in this directory, then the audit tools' suite in `audit/tools/tests`, the implement tools' in `implement/tools/tests`, the greenfield scaffolder's in `greenfield/bootstrap/tests`, then the dev checks' in `dev/tests`. |
| `check` | `make check` | `format:check`, `typecheck`, `test`, `--verify-rules`, the schema cross-check (`crosscheck`), `recipe-lint`, `recipe-paths`, `adr-lint`, `masters-check`, `templates-check`, `eval-expected-check`, `workflow-lint` and `spell`. |
| `security` | `make security` | Secrets scan against the committed baseline, then osv-scanner on the dev tools' lockfiles. The engine itself has no dependencies to audit. |

The dev tools (ruff, mypy, detect-secrets) are pinned in `dev/tools/pyproject.toml` and run through `uvx`. They
are never imported by the engine's `audit/` package or by `build.py`, so the standard-library-only rule stands.

Commands that run the engine itself, from this directory:

```bash
python3 -m unittest discover -s tests                                   # the test suite
python3 -m audit --list-checks                                          # catalogue: implemented vs planned
python3 -m audit --list-checks --format json                            # the same, as JSON
python3 -m audit --verify-rules                                         # every anchor must resolve
python3 build.py && ./dist/audit.pyz --list-checks                      # the single-file distributable
```

> [!IMPORTANT]
> CI MUST invoke the identical targets a human or agent runs locally. A gate with no local equivalent cannot be
> honoured by an agent.

---

## 4. Codebase-Memory-MCP Integration

`codebase-memory-mcp` is mandatory. Use it proactively before reading full files.

**Priority Order:**

1. `get_architecture` — understand the structure.
2. `search_graph` / `query_graph` — find symbols and relationships.
3. `trace_path` — understand call chains.
4. `get_code_snippet` — read specific function bodies.
5. `detect_changes` — check the blast radius and index freshness after edits.

**File Reading Policy:**

- Prefer querying by symbol name over opening whole files.
- **`artefacts/` is prohibited.** It holds transient, unverified scratch documents. Agents MUST NOT crawl,
  glob, grep, or read files there, and MUST NOT treat its contents as architectural source of truth. Access
  is permitted only when a human passes a specific file path in their prompt.
- The index excludes `artefacts/`, `dist/` and `__pycache__/` by design; that is not a coverage failure.

---

## 5. Coding Standards

- **Types:** annotate public functions and return types (PEP 484 / PEP 604). Use `from __future__ import
  annotations`. No untyped pass-through.
- **No third-party imports** anywhere in `audit/` or `build.py`. If a capability needs a library, it does not
  ship in v1.
- **Determinism is a requirement, not a nicety:** sort traversal and check evaluation; never use wall-clock
  time inside a verdict; derive finding ids from `check id + path`, never from a counter.
- **Scope-contract docstrings:** modules that define a pipeline stage state their responsibility and failure
  behaviour in the module docstring, matching `docs/architecture/contributor-deep-dive/01-scan-engine-and-tiering.md`.
- **Errors:** raise `AuditUsageError` for bad input; the CLI converts it to exit code `1` with a message,
  never a traceback.
- **Naming:** files `snake_case.py`; private helpers prefixed `_`; check ids keep the catalogue's
  `PACK-NN` form.
- **Comments:** do not add comments unless they explain non-obvious *why*, not *what*.

---

## 6. Testing Standards

- **Framework:** stdlib `unittest` (import from `unittest`, not `pytest`).
- **Location:** a check pack's tests go in its package, `tests/packs/<pack>/` (`agt`, `cmd`, `exec`, `tool`, ...);
  cross-pack and pipeline tests (the fixture matrix, scan, report, CLI) and the `support` helpers stay in `tests/`;
  fixtures under `tests/fixtures/`. A fixture's row in the fixture matrix goes in the table of its check's family,
  `tests/packs/<family>/matrix.py`; a fixture of no one family goes in `tests/packs/cross_family/matrix.py`.
  A test module name is unique across the suite (CI's shards find a module by
  name). Keep each folder at 50 files or fewer: the self-audit's `NAV-03` reads a larger one as a catch-all.
- **Fixtures:** one directory per check id, each a minimal repository that fails **exactly one** check.
  The catalogue's § Adding a Check makes this a merge requirement: **no fixture, no check.**
- **Positive fixture:** a freshly generated scaffold from `greenfield/bootstrap/bootstrap.py`, **generated in
  the test run, never vendored**. If a scaffold ever fails this audit, one of the two tools is wrong — that is a
  defect to fix, not a false positive to tune away. The scaffolder lives in this repository, so the test runs
  everywhere, CI included; `AUDIT_BOOTSTRAP` overrides its path, and the test fails loudly when it is absent.
- **Load-bearing tests:** determinism (two full reports differ only by timestamp) and the zipapp
  entry-point contract (`main` callable with no arguments) must not be weakened.
- **Pass rate:** 100% required. Never `.skip` or comment out a failing test; never relax an assertion to get
  green.
- **Gate:** run `make check` and `make security` ([§3.1](#31-standardized-command-surface)) from the repository
  root before proposing a change.
- **Ruleset revision:** when two branches each add a revision, `make ruleset-renumber` renumbers yours after the
  base's newest one (`RULESET_ARGS=check` lists them and changes nothing).

---

## 7. Git Conventions

> [!NOTE]
> This tool now lives inside the framework repository, under `audit/engine/`, and
> its original history is preserved there. Branches and commits follow the repository's own conventions; the
> bullets below describe this tool's own conventions.

- **Branching:** the repository's model applies (`RELEASE_PROCESS.md`, the root
  [ADR 0002](../../docs/architecture/adrs/0002-dev-integrates-main-releases.md)).
  `dev` is the integration branch; `main` takes pull requests from `dev` only. Work branches start from `dev` and are
  named `<type>/<topic>`, for example `feat/<slug>`, `fix/<slug>` or `refactor/<slug>`.
- **Commits (Conventional Commits):** `<type>(<scope>): <description>` with types `feat`, `fix`, `refactor`,
  `test`, `docs`, `chore`, `ci`, `perf`, `revert`.
- **Agent commits:** `chore(ai): pass-[N] - <description>`.
- **Commit only when asked**, or when the instructions for your session say to commit per item. Never push, open a
  pull request, merge, or publish without explicit permission from the user or developer in this session; never run
  `git init`, update git config, force-push, or create empty commits.

---

## 8. Documentation Contract

- **Single source of truth:** `docs/` is the sole canonical home for permanent knowledge. `artefacts/` is
  transient scratch (see [§4](#4-codebase-memory-mcp-integration)).
- **Canonical rules:** the shared style guide, [`../docs/STYLE_GUIDE.md`](../../docs/STYLE_GUIDE.md), holds the
  authoring rules. Link to it; do **not** restate its rules elsewhere, because restated rules drift.
- **Doc router:** `docs/architecture/README.md` is the entry point and the ADR index.
- **Categories (Diátaxis):** tutorial, how-to, reference, explanation; architecture material lives under
  `docs/architecture/`.
- **ADRs:** `docs/architecture/adrs/NNNN-short-title.md`, indexed in `docs/architecture/README.md`. Read
  [`../docs/ADR_POLICY.md`](../../docs/ADR_POLICY.md) before you add, change or delete one.
- **Definition of done:** when a change alters a public interface, observable behaviour, architecture, a
  check's semantics, or an ADR, update the affected documentation pages, their source line anchors, and the
  ADR index **in the same change set**. Pure internal refactors with no documentation impact are exempt.
- **No restating the framework:** the framework at the root of this repository ([README](../../README.md)) is
  the source of truth.
  Cite it by phase and section and link to it; never copy its prose into `docs/`.
- **Empirical grounding:** never document a check as implemented while it exists only in the catalogue. The
  catalogue is the design; the implementation status column is the fact.

---

## 9. Environment & Secrets

- **Secrets never enter a report.** Redaction happens at capture time in `audit/probes.py`, not at render
  time. Never move redaction later in the pipeline.
- Secrets belong in `.env` (never committed); templates belong in `.env.example`.
- Never log, echo, or print the contents of `.env` or any sensitive variable.
- **No network by default.** Probes that need one are excluded unless explicitly permitted with
  `--allow-probe`.
- No real credential-shaped values in fixtures or test data.

---

## 10. Explicit "Do Not Do" Rules

1. ❌ **Do not** write, or cause a write, anywhere inside the scanned target. Output goes to `--out`.
2. ❌ **Do not** run a Tier-C probe without `--run-gates` **and** an explicit `--allow-probe` verb.
3. ❌ **Do not** add a third-party import to `audit/` or `build.py`. Standard library only.
4. ❌ **Do not** treat `UNKNOWN` or `ATTEST` as a pass, in code or in prose.
5. ❌ **Do not** call an LLM or make a network request by default. Determinism depends on this.
6. ❌ **Do not** move secret redaction out of capture time.
7. ❌ **Do not** read, grep, or glob `artefacts/` unless a human passes an explicit file path.
8. ❌ **Do not** document aspirational features as existing facts. Tag what is missing as `UNKNOWN`.
9. ❌ **Do not** restate the shared style guide (`../docs/STYLE_GUIDE.md`) or the readiness framework — link to them.
10. ❌ **Do not** document a check as implemented while it is only in the catalogue.
11. ❌ **Do not** merge a check without its one-defect fixture (no fixture, no check).
12. ❌ **Do not** add, change or delete an ADR without following [`../docs/ADR_POLICY.md`](../../docs/ADR_POLICY.md).
13. ❌ **Do not** weaken, `.skip`, or comment out a failing test to get green.
14. ❌ **Do not** push, `git init`, or commit unless KC asks or your session's instructions say to commit.
15. ❌ **Do not** verify work with an ad-hoc command; use the sanctioned surface in §3.1.
