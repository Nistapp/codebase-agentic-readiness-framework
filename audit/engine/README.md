# python-agentic-audit

> **Status:** v1 complete — the `audit/` package runs end to end, and the `IDX`, `AGT`, `EXEC`, `CMD`, `DOC`, `NAV`,
> `SEC`, `TOOL`, `CI`, `TST`, `BASE`, `CON` and `HYG` packs are live. All 74 scoreable checks are implemented. The
> `HYG` set is among them, scored at COSMETIC since ruleset `2026-12-04.6`. The fixture matrix covers every check, and a freshly generated
> `python-agentic-bootstrap` scaffold fails no implemented check. The documentation in [`docs/`](docs/) remains the
> design of record.

`python-agentic-audit` scans an existing repository and reports what to improve so that **AI coding agents can
work in it effectively**. It is the brownfield half of the agentic-readiness toolchain: `python-agentic-bootstrap`
([`greenfield/bootstrap/`](../../greenfield/bootstrap/README.md))
proves a new project *starts* ready; this audit measures how far an existing one is from the same bar.

> [!NOTE]
> This is the deterministic engine of the [audit recipe](../README.md), at `audit/engine/` in this repository. The
> recipe runs it first, then adds an LLM-assisted assessment of what a program cannot decide. This engine never
> calls a model. The repository's docs start at [`docs/README.md`](../../docs/README.md).

**It reports; it does not gate.** A completed scan exits `0` whatever it finds. Regression detection is a ratchet
against an accepted baseline, so it is safe to introduce into a legacy repository on day one.

---

## Scope

| Scored | Reported, never scored | Never claimed |
|---|---|---|
| Phase 1 (Bootstrap) of the readiness framework and repository hygiene (`HYG`, at COSMETIC since ruleset `2026-12-04.6`) — 74 scoreable checks (77 catalogued, 3 informational or emitter-only) | Phase 2–4 presence signals | Whether the index is used, whether baselines are adequate, whether the suite is trustworthy, whether docs are accurate, whether the gate will be honoured |

Two axes are always reported separately: **phase** (which framework requirement — provenance) and **severity**
(blocker / degrader / cosmetic — the work queue).

---

## Non-Goals

- Not a gate, a linter, a security scanner, or a coverage tool.
- Not a code-quality score. Readiness and quality are different axes.
- Not an LLM: this engine calls no model, so the same repository and flags produce the same report. Model-assisted
  audits are the job of the [audit recipe](../README.md).
- Not a rewriter. It never modifies the target.

---

## Quick Start

```bash
# from audit/engine/ — no install step, no dependencies
python3 -m audit <target> --format both --out ./audit-out/<name>   # writes <name>.json and <name>.md

# verdicts that do not depend on this machine: read nothing under $HOME (the IDX checks)
python3 -m audit <target> --no-user-config --out ./audit-out/<name>

# a report to commit or publish: write "." as provenance.target, not the local absolute path
python3 -m audit <target> --target-label . --out ./audit-out/<name>

# add executed probes, explicitly and with a time budget
python3 -m audit <target> --run-gates --allow-probe check --allow-probe test --timeout 600

# what is implemented right now, and whether every rule still traces to the framework
python3 -m audit --list-checks                 # a text table
python3 -m audit --list-checks --format json    # the same catalogue as JSON
python3 -m audit --verify-rules

# tests, and the single-file distributable
python3 -m unittest discover -s tests
python3 tools/build.py && ./dist/audit.pyz <target>
```

Full walkthrough: [How to run an audit](docs/how-to/run-an-audit.md).

The engine decides what counts as the repository ([ADR-0008](docs/architecture/adrs/0008-what-counts-as-the-repository.md)):
a root manifest outranks a nested one, and files under a directory named `templates`, `examples`, `fixtures`,
`samples`, `testdata` or `scaffold` (singular forms too) are carried data that no check reads. Below a JVM source root
(`src/main/java/`, `src/test/kotlin/` and the like) such a folder is a package and is read. The report lists them in
`inventory.set_aside`. `--exclude` is therefore no longer needed for template, example or fixture directories; it
stays for anything else you want left out (`artefacts/**`, a vendored tree).

The walk reads every nested `.gitignore`, scoped to its directory, as do `DOC-03`, `CON-03`, `SEC-01` and `SEC-03`.
All of them honour anchoring, `**` and `!` negation
([ADR-0009](docs/architecture/adrs/0009-nested-ignore-files-and-negation.md)). A git-ignored, untracked folder (build
output, a cache, an agent worktree) is not read, and the report names it in `inventory.ignored_dirs`. A file git
tracks is read even when an ignore rule covers it.

---

## Examples

A real report, produced by this tool against a pre-existing repository (`v1`…`v3` packages on the
project side). The Markdown is a pure function of the JSON ([ADR-0007](docs/architecture/adrs/0007-json-report-render-contract.md)),
so the two always describe the same run.

| Example | Files |
|---|---|
| Digital-Assistant-SDK | [audit-report.md](examples/digital-assistant-sdk/audit-report.md) · [audit-report.json](examples/digital-assistant-sdk/audit-report.json) |

How to read it: [Read the report](docs/how-to/read-the-report.md).

---

## Layout

```text
audit/                     the tool: standard library only, no install step
  __main__.py              main(argv=None) -> int   ·  python3 -m audit <target>
  cli.py                   argument surface and exit codes
  target.py                target guard + provenance capture
  scan.py                  bounded traversal, classification, bounded reads
  stack.py                 ecosystem / CI / test-runner detection
  components.py            declared components (depth 1) + candidate components
  probes.py                Tier-C runner: allow-list, timeouts, capture-time redaction
  evaluate.py              verdicts, scoring, exit codes, the unattested list
  findings.py              finding model, severity ordering, sentence form
  rules/
    variants.py            THE instruction-variant table (one data structure, in code)
    spec.py                the check specification type and declare()
    registry.py            check catalogue (joined from the families) + framework anchors + ruleset hash
    reads.py               what each check reads, gathered from the check modules' reads()
    checks/                one package per check family, one module per check (doc/doc_01.py, ...)
  report/                  report model (schema v2), Markdown template, writer
tools/build.py             python3 tools/build.py  ->  dist/audit.pyz
tests/                     stdlib unittest suite + fixtures
docs/                      the design of record, and the source of the doc-link checker
examples/                  real audit reports rendered by this tool
```

Running the tool needs nothing installed. Building the single-file distributable needs nothing but Python, and
produces an archive that runs anywhere Python does — see
[ADR-0005](docs/architecture/adrs/0005-module-layout-and-zipapp-distribution.md).

---

## Documentation

Start at the **[architecture index and doc router](docs/architecture/README.md)**. The repository's root router is
[`docs/README.md`](../../docs/README.md).

| Track | Entry point | Audience |
|---|---|---|
| Purpose & non-goals | [1. Purpose & Non-Goals](docs/architecture/user-overview/01-purpose-and-non-goals.md) | Evaluators, CTOs, clients |
| The readiness model | [2. The Readiness Model](docs/architecture/user-overview/02-the-readiness-model.md) | Anyone reading a report |
| Why these checks | [3. Why These Checks](docs/architecture/user-overview/03-why-these-checks.md) | Anyone arguing with a finding |
| Scan engine & tiering | [Contributor Deep Dive 1](docs/architecture/contributor-deep-dive/01-scan-engine-and-tiering.md) | Engineers |
| Check catalogue | [Contributor Deep Dive 2](docs/architecture/contributor-deep-dive/02-check-catalogue.md) | Engineers |
| Decisions of record | [ADR index](docs/architecture/README.md#adr-index) | Everyone |
| Authoring rules | [STYLE_GUIDE.md](../../docs/STYLE_GUIDE.md) | Writers, documentation agents |

All documentation follows the shared [style guide](../../docs/STYLE_GUIDE.md), which is canonical.

---

## Dependencies

| Dependency | Role |
|---|---|
| Python 3.11+ | Runtime. Standard library only — nothing to install, so the audit runs before the target's toolchain exists. |
| [The framework](../../README.md) (the root of this repository) | The methodology. Rule packs cite its Phase 1 anchors; where the two disagree, the framework wins. |
| `codebase-memory-mcp` | The index the audit probes and the agents query. |

---

## Roadmap

| Version | Scope |
|---|---|
| v1 | Python, deterministic, Phase-1 scoring, tiers A–C, JSON + Markdown reports, baseline ratchet, self-verification fixtures. **Current state:** all packs live — `IDX`, `AGT`, `EXEC`, `CMD`, `DOC`, `NAV`, `SEC`, `TOOL`, `CI`, `TST`, `BASE`, `CON` and `HYG`, the hygiene set scored at COSMETIC since ruleset `2026-12-04.6` (74 of 74 scoreable checks, plus 3 informational or emitter-only reported and never scored, as `--list-checks` prints) |
| v2 | TypeScript npm package with the same contract, matching the scaffolder's distribution path |
| v3 | `--narrate` (prose only, never verdicts), Phase 2–4 rule packs with real depth, non-JS/TS ecosystem packs |

---

## License

The code in this directory is licensed under the
[GNU Affero General Public License, version 3 or later](../../LICENSE-CODE) (`AGPL-3.0-or-later`).
The documentation (this README, `AGENTS.md` and everything under [`docs/`](docs/LICENSING.md)) and the example
reports under [`examples/`](examples/LICENSING.md) are licensed under the GNU Free Documentation License,
version 1.3 (`GFDL-1.3-only`), whose text is the [`LICENSE`](../../LICENSE) at the root of this repository.
Neither licence covers the repositories the tool audits or the reports you produce with it. See
[Licensing](../../docs/reference/licensing.md).
