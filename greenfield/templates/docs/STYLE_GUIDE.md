# Documentation Style Guide

> **Scope:** Governs all documentation under `docs/`. Applies to both human writers and AI documentation agents.
> **Standard:** [Diátaxis Framework](https://diataxis.fr/) + Constraint-Driven Agent Invariants.
> **Enforcement:** [`AGENTS.md`](../AGENTS.md) §3 requires compliance with this file. Link to these rules; never restate them elsewhere — restated rules drift.

---

## 1. The 5 Core Invariants

1. **Single Source of Truth:** `docs/` is the sole canonical home for permanent knowledge. `artefacts/` is transient scratch and is off-limits to automatic agent reading or indexing.
2. **Zero Specification Drift:** Code and architecture specs MUST remain synchronized. Every behavioral change requires a matching spec update **in the same change set**.
3. **Empirical Grounding:** Never document aspirational features as existing facts. All claims must be verifiable against source code or tests; planned work MUST carry an explicit notice banner.
4. **Symbol Anchoring:** Reference code symbols using fully-qualified names and explicit file paths with markdown links to source line anchors (e.g. `[orchestrator.ts#L37-L61](../src/core/orchestrator.ts#L37-L61)`).
5. **Current-State ADRs:** An ADR states only the current decision; git is the archive. The rules are in
   [`ADR_POLICY.md`](ADR_POLICY.md).

---

## 2. Writing Tones & Audiences

| Track | Audience | Focus | Tone |
|---|---|---|---|
| **User Overview** | Evaluators, Architects, CTOs | Value, capabilities, security, guarantees | Executive, clear, concise |
| **Contributor Deep Dive** | Engineers, Maintainers | Mechanics, data flow, invariants, failure modes | Tactical, technical, precise |
| **Agent Directives** | AI Coding Agents | Constraints, rules, mandatory steps | RFC 2119 (MUST, MUST NOT, REQUIRED) |

Rules:

- User-overview pages MUST NOT descend into implementation internals — link to the matching
  contributor page instead.
- Contributor pages MUST ground every claim in a source file or symbol.

---

## 3. Formatting Standards

- **Headers:** ATX style (`#`, `##`, `###`), maximum 4 levels deep.
- **Diagrams:** Use Mermaid; see §9. Do not embed external images when a Mermaid representation is possible.
- **Alerts:** Use GitHub-flavored Markdown alerts (`[!NOTE]`, `[!TIP]`, `[!IMPORTANT]`, `[!WARNING]`, `[!CAUTION]`).
- **Tables:** Use standard GFM tables with aligned headers for scannability.
- **Blank lines:** one blank line before and after headers, code blocks, tables, and alert blocks.

### 3.1 Form follows content

<!-- generated:start form-follows-content -->

Choose the form from the kind of content, not from habit. A reader scans a table or a diagram faster than a long
paragraph.

| Content | Form | Example |
|---|---|---|
| Steps in a fixed order | Numbered steps, each with a check | <example_ordered_steps> |
| Rules people cite in review | Nested numbers: `## 2.`, `### 2.1`, `2.1.1`, then `a.` | `AGENTS.md`, a style guide |
| Rules that vary along one axis | A table | Tool to what it checks; path to its rules |
| A flow or a decision | A Mermaid diagram | <example_flows> |
| A reason or an edge case | A `[!NOTE]` alert or a `<details>` block | <example_edge_case> |
| A warning that breaks things | A `[!IMPORTANT]` alert | <example_warning> |
| A setting | A one-line table row, with a link to numbered details | A tool option |

3.1.1 A lettered item (`a.`) is one full sentence: a capital first, a full stop last. End every lettered line but
the last with a backslash (`\`), so each item renders on its own line. Use a table when the items share columns.

3.1.2 A table cell holds one line. Longer text goes into numbered details below the table.

3.1.3 A paragraph holds at most three sentences. More than that becomes numbered items or a table.

3.1.4 Some files keep their own shape: ADRs ([`ADR_POLICY.md`](ADR_POLICY.md)), glossaries, tutorials, the
changelog and the issue templates.

3.1.5 An existing page changes to this form only when it is touched for another reason.

<!-- generated:end form-follows-content -->

---

## 4. Document Types & Locations

| Content Type | Location | Naming |
|---|---|---|
| This style guide | `docs/STYLE_GUIDE.md` | `STYLE_GUIDE.md` |
| Architecture overview / explanations | `docs/architecture/` | `<topic>.md` |
| Architectural Decision Records | `docs/architecture/adrs/` | `NNNN-short-title.md` |
| ADR policy | `docs/ADR_POLICY.md` | `ADR_POLICY.md` |
| ADR index & doc router | `docs/architecture/README.md` | `README.md` |
| Domain glossary | `docs/architecture/glossary.md` | `glossary.md` |
| How-to guides | `docs/how-to/` | `<task>.md` |
| Tutorials | `docs/tutorials/` | `<topic>.md` |
| Reference (generated) | `docs/api/` | TypeDoc output — never hand-edited |
| Reference (hand-written): settings, environment variables, limits | `docs/reference/` | `<topic>.md` |
| Document templates | `docs/templates/` | `<type>-template.md` |

New documents MUST start from the matching template in `docs/templates/`.

### 4.1 A README is a landing page

<!-- generated:start readme-landing-page -->

4.1.1 A repository's root `README.md` holds four things: what the project is, the setup command, how to start it,
and links into `docs/`. A folder's `README.md` is an index page.

4.1.2 Two commands stay in a root file: the setup command, and the command that runs one test. Two audit checks
look for them in `README.md`, `AGENTS.md`, `CLAUDE.md` and `CONTRIBUTING.md`, never in `docs/`:\
a. `EXEC-03` non-interactive setup path reads the setup command.\
b. `TST-04` fast path documented reads the single-test command.

4.1.3 Everything else moves to `docs/`, by kind of page (<page_kinds_section>):\
a. Deployment and operations go to a how-to guide.\
b. Settings go to a reference page.\
c. Design and behaviour go to an explanation page.

4.1.4 A section that moves leaves a link table behind in the README, so old readers still find it.

<!-- generated:end readme-landing-page -->

---

## 5. Agent-Specific Writing Rules

### 5.1 Verification first

1. **Query-first:** check symbols and file locations in `codebase-memory-mcp` before you grep or read whole files. Use `search_graph`, `get_code_snippet` and `get_architecture`, so you check against the current codebase.
2. Check existing pages in `docs/` — update rather than duplicate.
3. Before you add, change or delete an ADR, read [`ADR_POLICY.md`](ADR_POLICY.md).

### 5.2 Doc Maintenance Trigger (definition of done)

When a change alters a public interface, observable behaviour, architecture, or an ADR:

1. Run `detect_changes` on `codebase-memory-mcp`.
2. Update every affected documentation page and its source line anchors.
3. Update the ADR index in `docs/architecture/README.md` whenever an ADR is added, revised, or deleted.
4. Do all of the above **in the same change set** as the code change.

Pure internal refactors with no observable or documentation impact do not require doc edits.

### 5.3 Accuracy & status tagging

- Never state aspirational or planned capabilities as working code.
- Tag planned features explicitly: `> [!NOTE] Planned.`

---

## 6. ADRs

ADRs live in `docs/architecture/adrs/` and start from `docs/templates/adr-template.md`. How to add, change or
delete one: [`ADR_POLICY.md`](ADR_POLICY.md).

---

## 7. Content Boundaries (What Does NOT Belong in Docs)

| ❌ Forbidden in `docs/` | ✅ Proper location |
|---|---|
| In-progress agent plans, research drafts, scratch notes | `artefacts/` |
| Per-run execution logs and debug output | `.agentic-tdd/logs/` or the tool's own log directory |
| Hand-edited API signatures | `docs/api/` (generated) |
| Secrets, tokens, and environment values | `.env` (never committed) |

`artefacts/` is never an architectural source of truth and is excluded from the
`codebase-memory` index; see [`AGENTS.md` §3](../AGENTS.md).

---

## 8. Plain Language

The plain-language rules are in [`COMMUNICATION_RULES.md` § 2](COMMUNICATION_RULES.md#2-plain-language-rules).
They apply to every page under `docs/`. The audit check "`DOC-05` Docs are readable" measures rules 2 and 6 there.
Run `npm run docs:prose` on the Markdown you change, and fix its warnings. It only advises. The ratchet
`npm run docs:prose:ratchet` runs in `npm run check` and in CI: it fails when the count of prose warnings rises
above `WARNING_LIMIT` in `scripts/docs-prose.mjs`. That limit only goes down.

---

## 9. Diagrams

The diagram rules are in [`COMMUNICATION_RULES.md` § 3](COMMUNICATION_RULES.md#3-diagrams). Every page under
`docs/explanation/` and `docs/tutorials/` (an index page excepted) has at least one Mermaid diagram.

---

## 10. One home for each rule

Each topic has one home. Every other file links to the home and does not restate the rule, because a copy drifts.

10.1 **The exception.** `AGENTS.md` is the one file an agent is sure to read. A harness may not follow its links
(`AGT-10` instruction indirection resolved). So `AGENTS.md` keeps what an agent needs in every session: the
commands, the boundaries and the never-rules. It links for the rest.

10.2 **The ownership map.**

| Topic | Home | Other files |
|---|---|---|
| Commands (setup, gate, one test) | `AGENTS.md`, "Commands"; the setup command also in `README.md` | `CONTRIBUTING.md` links |
| Never-rules and boundaries | `AGENTS.md`, "Boundaries" and "Never" | No copies |
| Branches, commits, pull requests | `CONTRIBUTING.md` | `AGENTS.md` keeps what an agent may push, and links |
| Releases | `RELEASE_PROCESS.md` | `AGENTS.md` and `CONTRIBUTING.md` link |
| Code conventions | [`CONVENTIONS.md`](../CONVENTIONS.md) | `AGENTS.md` and `CONTRIBUTING.md` link |
| Plain language and diagrams | [`COMMUNICATION_RULES.md`](COMMUNICATION_RULES.md) § 2 and § 3 | This file (§ 8 and § 9) links; `AGENTS.md` keeps a summary |
| Other writing rules | This file (pages) and [`COMMUNICATION_RULES.md`](COMMUNICATION_RULES.md) (messages) | `AGENTS.md` keeps a summary |
| Definition of done | `AGENTS.md` | `CONTRIBUTING.md` links |
| Domain terms | `docs/architecture/glossary.md` | Others link |
| Decisions | `docs/architecture/adrs/` | Others link |
| Configuration and deployment | `docs/` pages (§4.1) | `README.md` links |

10.3 **Why some homes are fixed.** Two audit checks read `AGENTS.md`:\
a. `AGT-04` definition of done stated needs the rule there, so it never moves out.\
b. `AGT-12` communication rules stated needs a section on writing for people, or a link to a rules file.
