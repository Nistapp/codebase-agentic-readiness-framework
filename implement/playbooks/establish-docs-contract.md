# Playbook: `establish-docs-contract`

> Theme T6 (documentation contract and navigation). Follows the anatomy in [`README.md`](README.md). Written in
> IR09.1; applied and corrected on a Gradle/Quarkus repository (IR09.2) and a multi-app Node repository (IR09.3).

## Goal

An agent finds permanent knowledge in one place: `docs/` has an index, a short style guide that the instruction
file names, a decision log with a policy, a template and an index, and a short architecture page with a diagram that was
checked. New pages start from the page templates in `docs/templates/`. Terms have one page, a glossary that the
instruction file's writing rules link. A broken relative link fails a CI job that runs on every pull request,
and the merge gate needs that job. Scratch work stays out of version control. Structural traps (very large
files, binaries) are listed, not moved.

**A page that exists.** The docs pages this playbook writes follow the
[rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes), with one item per page
(Inputs 8). They are the docs index, the style guide and the glossary. They are also the ADR index, the ADR
template, the ADR policy page, the architecture overview and the four page templates. A missing page is created
as the Steps say. An existing one is completed in place by default: it gets what it lacks and keeps every owner
line. A fuller rewrite is made only when the owner accepts the whole diff (Steps 13). The lint config, the ignore
file, the runner, the workflows and the prose check copy are config: they keep the rules of Steps 7 and 8.

## Checks resolved

| Check | Rubric | What this playbook does for it |
|---|---|---|
| DOC-01 | [03-documentation-contract.md](../../audit/checks/03-documentation-contract.md#doc-01--docs-exists) | Confirms `docs/` holds Markdown, adds `docs/README.md` as the index, or completes an existing index in place with the rows it lacks (Inputs 8); never creates a second docs home. A dense README section that the owner agrees to move gets a `docs/` page and an index row (Steps 10) |
| DOC-02 | [03-documentation-contract.md](../../audit/checks/03-documentation-contract.md#doc-02--docsstyle_guidemd-exists) | Adds `docs/STYLE_GUIDE.md` from the full greenfield template, with its placeholders filled and only whole sections that do not apply removed (Steps 3), and one line in the instruction file that names it. An existing guide is completed in place by default: a form section and a plain-language section are appended when it lacks one, so `DOC-02` reads `PASS`; the owner opts out with `none` (Inputs 8, Steps 9) |
| DOC-03 | [03-documentation-contract.md](../../audit/checks/03-documentation-contract.md#doc-03--artefacts-exists-and-is-ignored) | Creates `artefacts/` by default, as the greenfield scaffold does: a tracked `.gitkeep`, and its contents ignored by two lines appended to `.gitignore`. An existing scratch directory keeps its name and gets the ignore rule if it lacks one (Steps 7). Trigger: a confirmed finding, or the baseline item `baseline.scratch-dir`, applied by default (Preconditions) |
| DOC-04 | [03-documentation-contract.md](../../audit/checks/03-documentation-contract.md#doc-04--adr-directory-and-index) | Adds `docs/architecture/adrs/` with an ADR policy page, a template, an index and two or three first records for the owner to review. An existing index, template or policy page is completed in place (Inputs 8) |
| DOC-05 | [03-documentation-contract.md](../../audit/checks/03-documentation-contract.md#doc-05--docs-are-readable) | Adds a "Plain language" and a "Diagrams" section to the style guide: link lines to the communication rules file, or the full rules (Steps 3); the pages this theme writes pass the rules. Existing pages are not rewritten. By default, copies the prose check under the repository's own licence and wires it as a ratchet; the owner opts out with `skip` (Inputs 6, Steps 8). Trigger: a confirmed finding, or the baseline item `baseline.plain-language`, applied by default (Preconditions) |
| NAV-01 | [11-navigation.md](../../audit/checks/11-navigation.md#nav-01--declared-component-boundaries) | Verification only: lists the declared components in the architecture page |
| NAV-02 | [11-navigation.md](../../audit/checks/11-navigation.md#nav-02--obvious-entry-points) | Verification only: names the entry points in the architecture page |
| NAV-03 | [11-navigation.md](../../audit/checks/11-navigation.md#nav-03--structural-red-flags) | Census of oversized files, catch-all directories, binaries and minified assets; document, never move |
| NAV-04 | [11-navigation.md](../../audit/checks/11-navigation.md#nav-04--architecture-orientation-artifact-informational-unscored) | Writes `docs/architecture/overview.md` from the code index, with one validated Mermaid diagram; an existing overview is completed in place (Inputs 8) |
| NAV-05 | [11-navigation.md](../../audit/checks/11-navigation.md#nav-05--public-symbol-documentation-coverage-informational-unscored) | Verification only: records the ratio; no code is edited |

DOC-03, NAV-01 and NAV-05 had no confirmed finding in the two repositories this playbook was first applied to.
They stay here so a repository that has one has a procedure, and so the re-audit reads them.

## Preconditions

- The shared procedure in `SKILL.md` applies: [Stage 3](../SKILL.md#stage-3-apply) (state read first, drift first,
  worktree, one item at a time) and [Stage 4](../SKILL.md#stage-4-close-the-theme) (engine re-check, gate, ending).
- Preferences this playbook reads, when present: `format.mass_reformat` (a `no` means every docs check is a
  baseline or ratchet, never a reformat; for prose, `yes` changes nothing, see Do-not-do), `extra.prose-rewrite`
  (the pages the owner named for a prose rewrite), `layout.command_runner`, `ci.edits_authorised` (needed to add the
  docs CI job), `agents_md.pointer_section` (where the one instruction-file line goes), `docs.prose_check`
  (`template` or `skip`; default `template`; Inputs 6) and `docs.prose_check_licence` (Inputs 6),
  `file.<path>` (one per docs page: `create`, `complete`, `rewrite` or `none`; default `create` for a missing page
  and `complete` for an existing one; Inputs 8, [state contract](../state.md#files-a-playbook-writes)),
  `docs.split_readme` (`ask`, `yes` or `no`; default `ask`; Inputs 9),
  `docs.ci_gate` (`yes` or `no`; default `yes`; Inputs 10),
  `docs.link_check` (`relative` or `skip`; default `relative`; Inputs 11), `agents_md.comm_long_form` (`no` is the
  owner's opt-out from the long-form communication rules file; Steps 3),
  `docs.language` (the language of the docs; see [`adapt-agents-md`](adapt-agents-md.md#inputs-to-ask), Inputs 7),
  `extra.*`.
- The `DOC-05` steps run on a confirmed `DOC-05` finding. With no finding, they run for the baseline item
  `baseline.plain-language` ([Work a baseline item](../state.md#work-a-baseline-item)). That covers a `DOC-05` that
  passed or reads `UNKNOWN`. The item is `apply`, asked once in the triage baseline block; `skip` only when the owner
  opts out. The `DOC-05` steps are the "Plain language" and "Diagrams" sections of Steps 3 and the prose check of
  Steps 8 item 5. The item's own command in [`baseline.json`](../baseline.json) proves the two sections. The change
  has no finding for the re-audit to confirm, so say so in the pull request, under "What changed".
- The `DOC-03` step (Steps 7) runs on a confirmed `DOC-03` finding. With no finding, it runs for the baseline item
  `baseline.scratch-dir`, also when `DOC-03` passed because no scratch directory exists. The item is `apply`, asked
  once in the triage baseline block; `skip` only when the owner opts out. Its own command in
  [`baseline.json`](../baseline.json) shows the ignore rule and the tracked files under `artefacts/`.
- The page-templates step (Steps 11) has no check of its own. It runs for the baseline item
  `baseline.docs-templates`, with or without a finding. The item is `apply`, asked once in the triage baseline block;
  `skip` only when the owner opts out. Its own command in [`baseline.json`](../baseline.json) lists the four page
  templates in `docs/templates/`.
- The glossary step (Steps 12) has no check of its own. It runs for the baseline item `baseline.glossary`, with or
  without a finding. The item is `apply`, asked once in the triage baseline block; `skip` only when the owner opts
  out. Its own command in [`baseline.json`](../baseline.json) shows the tracked glossary page and the instruction
  file line that names it.
- **Drift** ([Stage 3](../SKILL.md#stage-3-apply), step 2): a finding that says "no `docs/` directory" can be stale: an
  earlier theme or an audit-report commit may have created `docs/`. The engine passes DOC-01 on any Markdown file under
  `docs/`, so the report folders alone make it pass. Add the index to the folder that exists; never create a second
  `docs/`. Re-measure every size or count a finding quotes ("340 MB in the tree").
- No earlier theme is needed. If the command-surface theme named a docs verb, reuse it in the lint step.
- **Private sources** (the hard rule in `SKILL.md`): a private model may be mentioned by description only, with
  no path and no hostname.

## Inputs to ask

1. **Docs tooling.** Detect first: an existing Markdown linter config (`.markdownlint*`, `.remarkrc*`), a docs
   job in CI, a link checker. Use what exists. If none, offer this set (the framework's recommendation) and
   the owner decides, none included. A one-off pick from an earlier theme (`docs.lint_tools`, scope one-off)
   is offered first here; adopting it is still the owner's choice. Currency checked 2026-10-30 (npm registry,
   GitHub releases API); re-check when applied.

   | Tool | Version, date | Weekly downloads | Pros | Cons |
   |---|---|---|---|---|
   | `markdownlint-cli2` | 0.24.0, 2026-10-21 | about 2.4 million | The standard rule set (MD numbers); config file; works as a ratchet by path list; no browser | Needs Node 22 or newer; no per-path rule overrides (see Steps) |
   | `@mermaid-js/mermaid-cli` (`mmdc`) | 12.0.0, 2026-09-24 | about 0.8 million | Renders every Mermaid block with the real library, so a syntax error fails the job | Pulls a Chrome build through Puppeteer (large, needs `--no-sandbox` in CI); Node 22 or newer |
   | `lychee` | v0.24.2, 2026-05-01 | not measured (binary) | Checks relative links and their anchors with no network (`--offline --include-fragments`); any stack | One more binary to pin; an external link is flaky, so the blocking run stays offline |

   Recommend `markdownlint-cli2` and `mmdc` in a **separate** CI job, path-filtered to changed Markdown, so the
   main build and a JVM or other non-Node stack gain no Node step. The relative-link check is a default of its own
   (Inputs 11). A link checker that exists runs it; otherwise `lychee` does. On a repository with Node, the
   greenfield [`docs-links.mjs`](../../greenfield/templates/scripts/docs-links.mjs) is a second choice: a copy
   with no dependency.

   > [!NOTE]
   > Why Node on a non-Node repository: markdownlint's rules and the Mermaid library exist only as JavaScript.
   > A JVM route can format Markdown but not apply those rules or validate a diagram, so it replaces the check
   > rather than implementing it. See the owner-facing comparison in the track research note
   > (`node-vs-java-docs-lint`, not part of the recipe). An owner who asks "why not Java" gets this answer; the
   > docs job stays separate from the build, so the build toolchain is unchanged.
2. **Style guide source.** Default: the full greenfield
   [`docs/STYLE_GUIDE.md`](../../greenfield/templates/docs/STYLE_GUIDE.md) (Diátaxis), with its placeholders filled
   and the sections that do not apply removed (Steps 3). The alternative (the owner's own house rules) is allowed
   only when those rules are not private to a different repository.
   Either way, the guide gains the "Plain language" and "Diagrams" sections (Steps 3) by default. A `DOC-05`
   finding or the baseline item `baseline.plain-language` adds them (Preconditions).
   A new guide also carries the form rules and the README landing-page rule (Steps 3). A guide that already exists
   is completed in place by default: it gets the form and plain-language sections it lacks (Inputs 8, Steps 9).
3. **First ADRs.** Ask which two or three existing decisions to record. With no owner preference, pick them
   from the code and the existing docs, and say why you picked them. Good candidates: a schema-migration tool, a
   search or storage engine, an authentication or tenant-selection mechanism, a branch model.
4. **Architecture overview scope.** Default: modules or apps, entry points, data stores, one authentication or
   request flow, from the code index of this repository only.
5. **Instruction-file line.** One line names `docs/STYLE_GUIDE.md`, `docs/architecture/adrs/`, the ADR policy
   page and `docs/architecture/`. It names the glossary page too, when the instruction file has no writing rules
   section yet (Steps 12). It goes in the section `agents_md.pointer_section` names. Without that
   preference, ask the owner where it goes and record the answer with `pref set agents_md.pointer_section`.
   The AGENTS.md theme (T7) reorganises the file later; tell it in the status that the line exists.
   Write the line as a plain list of pages, with no rule word such as must, never or only. With one, "`AGT-06`
   Architectural boundaries declared" reads it as a boundary rule. Never write "read ... first" on it either:
   "`AGT-10` Instruction indirection resolved" reads that as a deferral. Keep the line out of the prohibitions
   section, whose code spans "`CON-01` Allow/deny artifact present" reads.
6. **Prose check (DOC-05).** The framework has a stdlib Python template that checks the style guide's rules and can
   fail above a count: [`templates/docs_prose_check.py`](templates/docs_prose_check.py). A copy takes the
   repository's own licence in place of the framework's: the framework
   [grants that](../../docs/reference/licensing.md#what-an-implement-run-puts-into-your-repository). Offer two
   answers as a [decision request](../../audit/prompts/talking-to-the-user.md#decision-requests):
   - a. **Copy it under the repository's own licence (default).** Record `docs.prose_check=template`. The copy needs
     Python 3.11 or newer where it runs, and `ci.edits_authorised` for the runner command and the CI step.
   - b. **Skip.** Only when the owner asks for it. Add no tool. The `DOC-05` counts are recorded as debt
     (`docs.prose_check=skip`), with the owner's words as the reason.

   With answer a, find the repository's licence. Never offer a list of licences to pick from.
   - Read the root licence file (`LICENSE*`, `LICENCE*`, `COPYING*` or `UNLICENSE*`). Then read the licence field
     of the root manifest (`package.json`, `pyproject.toml` and the like).
   - When they name one licence, tell the owner the SPDX identifier you read and where you read it. Record it with
     `pref set docs.prose_check_licence <id>`, and give the file as the reason.
   - Ask the owner when no licence file exists, when the two disagree, or when the text is a custom or proprietary
     licence with no SPDX identifier. Ask for the identifier or the header line the repository's own files carry.
     Record the owner's words. Never guess a licence, and never fall back to the framework's own.
7. **NAV-03 findings.** The owner chooses per path: document (default), or skip as by-design. Moving or
   untracking a file is a separate owner decision and, for generated output, belongs to the
   [`untrack-generated`](untrack-generated.md) playbook.
8. **One item per docs page** (`file.<path>`). Each page below follows the
   [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes). Ask one item for each page the theme
   writes, in this batch. Show what an existing page lacks with its item:

   | Page | `create` (missing) | `complete in place` (existing, the default) | `rewrite (diff attached)` (existing) |
   |---|---|---|---|
   | Docs index, `docs/README.md` (DOC-01) | The index of Step 2 | A row for each page it does not list (Step 2) | The index in the form of Step 2 (Step 13) |
   | Style guide, `docs/STYLE_GUIDE.md` (DOC-02) | The full template (Step 3) | The form section and the plain-language section it lacks, and the form rules it lacks (Step 9) | The full template, filled, with every owner rule and limit kept (Step 13) |
   | ADR index, `docs/architecture/adrs/README.md` (DOC-04) | The table of Step 4 | A row for each numbered file it does not link (Step 4) | The table of Step 4 (Step 13) |
   | ADR template (DOC-04) | The greenfield `adr-template.md` (Step 4) | The sections of the greenfield template it lacks (Step 4) | The greenfield template (Step 13) |
   | ADR policy page (DOC-04) | The adapted greenfield `ADR_POLICY.md` (Step 4) | The policy rules it lacks (Step 4) | The adapted greenfield page (Step 13) |
   | Architecture overview, `docs/architecture/overview.md` (NAV-04) | The page of Steps 5 and 6 | The components, entry points, data stores, flow, diagram and Repository notes it lacks (Steps 5 and 6) | A page in the form of Step 5 (Step 13) |
   | Each page template in `docs/templates/` | The greenfield file (Step 11) | The sections of the greenfield file it lacks (Step 11) | The greenfield file (Step 13) |
   | Glossary (no check) | The page of Step 12 | The instruction file's terms it lacks (Step 12) | A table in the greenfield form, every term kept (Step 13) |

   Attach the whole diff of a rewrite to its item. Record each answer with `pref set file.<path> <value>`, the
   owner's words as `--reason` and `--by owner`. The key comes from the page's path, as the
   [state contract](../state.md#files-a-playbook-writes) says: `file.docs.style_guide.md`, `file.docs.readme.md`,
   `file.docs.glossary.md`. A refused item is `none`: the page stays as it is. With no owner present, only `create`
   and `complete in place` run, and no answer is recorded. Note the rewrite you would offer on the item.
   The first ADRs (Inputs 3) and the pages of a README split (Inputs 9) are new pages with their own question.
9. **Split a dense README** (`docs.split_readme`). Ask only when the root `README.md` has a dense section (Steps 10).
   One question, as a [decision request](../../audit/prompts/talking-to-the-user.md#decision-requests): move the dense
   sections of the README into `docs/` pages, one section per commit? a. `ask` (default): list the dense sections in
   Steps 10, then record the owner's answer as `yes` or `no`; b. `yes`: split, one section per commit; c. `no`: record
   the answer and change nothing. Record the answer with `pref set docs.split_readme`.
10. **Docs job in the merge gate** (`docs.ci_gate`). Ask only when the repository has a merge-gate job: the
    aggregate job that the platform requires (see [`add-ci-parity`](add-ci-parity.md#steps) Steps 5). One question,
    as a [decision request](../../audit/prompts/talking-to-the-user.md#decision-requests): may the merge gate
    require the docs job? Show the job and the gate's `needs` list with the question.
    - a. **Require it (default).** Record `docs.ci_gate=yes`. The docs job joins the gate's `needs` in the same
      commit (Steps 8, item 3). The lint and prose runs are ratchets, so the job fails only on new violations.
    - b. **No.** Only when the owner asks for it. Record `docs.ci_gate=no`, with the owner's words as the reason.
      The docs job stays advisory, outside the gate's `needs`.

    Record the answer with `pref set docs.ci_gate`.
11. **Relative-link check** (`docs.link_check`). One question, as a
    [decision request](../../audit/prompts/talking-to-the-user.md#decision-requests): may a blocking check of the
    relative links run in CI? Show the tool of Inputs 1 and the broken links it finds today.
    - a. **Block (default).** Record `docs.link_check=relative`. The check runs offline: relative links and their
      anchors only. It never fetches an external link. It blocks in a CI job that runs on every pull request
      (Steps 8, item 4).
    - b. **Skip.** Only when the owner asks for it. Record `docs.link_check=skip`, with the owner's words as the
      reason. Add no check.

    Record the answer with `pref set docs.link_check`.

## Steps

### Generic

1. **Baseline.** List the Markdown files under `docs/`, in the root and in sub-folders. Count
   Markdown lint violations with the pinned linter on every tracked Markdown file (report only, nothing is
   fixed). Record the count, but it is a draft: the new pages add a few violations. So **measure the final baseline
   after the last new page**, and set it then. Stage the new pages first, since the report lists tracked files.
   The census numbers in the finding text are another thing to re-measure: a stale NAV-03 count usually comes from
   untracked data on disk, so count with `git ls-files`.
2. **Docs index (DOC-01).** If `docs/README.md` (or `index.md`) does not exist, write it: one paragraph on what
   `docs/` holds, a list of the pages with one line each, and the places to look for decisions
   (`docs/architecture/adrs/`) and the map (`docs/architecture/`). A frozen report folder from the first audit is
   listed in one line as "frozen first-audit report, not current"; it is not moved, edited or restructured. Use
   flat `docs/` plus `docs/architecture/` and `docs/architecture/adrs/`; do not impose a Diátaxis folder tree on a
   handful of files. An existing index is completed in place by default (Inputs 8). Add a row for each page it does
   not list, in its own form, and the two places to look when it lacks them. Keep every owner line.
3. **Style guide (DOC-02).** A new `docs/STYLE_GUIDE.md` starts from the full greenfield
   [`STYLE_GUIDE.md`](../../greenfield/templates/docs/STYLE_GUIDE.md) template. Never cut it down to one page, and
   never reword a rule. A guide that already exists is completed in place: the rules below, and step 9 (Inputs 8).
   1. Copy the template whole. Delete each `<!-- generated:start <name> -->` and `<!-- generated:end <name> -->`
      line and the blank line after it. They mark text the framework generates; they mean nothing at the target.
   2. Fill each placeholder. The slots of § 3.1 and § 4.1 take the target's own examples: `<example_ordered_steps>`,
      `<example_flows>`, `<example_edge_case>` and `<example_warning>`. `<page_kinds_section>` names the section
      that lists the kinds of page, `section 4` in the template.
   3. A path, a folder or a command that names the scaffold's layout becomes the target's. Examples: the
      `orchestrator.ts` link of § 1 and `npm run docs:prose` of § 8. That fills a placeholder; it rewords no rule.
   4. Remove only what names a tool, a folder or a file the target does not have. Remove it whole: a section, a
      numbered item or a table row. Examples:
      - the `codebase-memory-mcp` items of § 5, when no code index is registered;
      - the `docs/api/` row of § 4, when nothing generates reference pages;
      - a § 10 row for a missing `CONVENTIONS.md`.
   5. Never remove § 3.1 Form follows content, § 4.1 A README is a landing page or § 6 ADRs. The `DOC-05`
      paragraph below says what § 8 Plain Language and § 9 Diagrams hold. Keep them by default: a `DOC-05` finding or
      the baseline item `baseline.plain-language` writes them. With no finding and `baseline.plain-language=skip`,
      keep them only when the communication rules file exists. A link is never written before its file exists.
      Without that file, keep § 8 with the full rules of the form below: "`DOC-02` docs/STYLE_GUIDE.md exists" needs
      a plain-language heading.
   6. Add a rule the target needs and the template lacks under the matching section. An example is the line
      length of the lint config. Link to the lint config instead of restating its rules.
   7. Name each removal and its reason in the pull request, under "What changed". For example: "§ 5.1 item 1
      removed: no code index is registered".

   Add the instruction-file line (Inputs 5) once the pages it names exist; [Commits](#commits) row 8 orders it. The
   check reads the literal string `STYLE_GUIDE.md`.

   **Plain language and diagrams (DOC-05).** This part runs for a confirmed `DOC-05` finding. With no finding, it runs
   for the baseline item `baseline.plain-language`, also when `DOC-05` reads `UNKNOWN`. Set the item `in_progress` and
   run its own command first: when both sections exist, end the item `done` with no commit.
   Add two sections to the style guide, headed "Plain language" and
   "Diagrams". Each rule has one home, and at a target that home is the long-form communication rules file. The
   AGENTS.md theme (T7, [`adapt-agents-md`](adapt-agents-md.md) Steps 11) writes that file by default, and T7 runs
   after this theme. So pick the form of the two sections from what exists when this step runs:
   - **Link lines.** A communication rules file already exists under `docs/` (its name holds `communicat`), and it
     has a plain-language section and a diagram section. Write each heading with one or two lines that link to the
     matching section of that file. Keep the docs-only facts beside the link: the prose check command, if one
     exists, and which pages need a diagram. The template is the greenfield style guide:
     [§ 8 Plain Language](../../greenfield/templates/docs/STYLE_GUIDE.md#8-plain-language) and
     [§ 9 Diagrams](../../greenfield/templates/docs/STYLE_GUIDE.md#9-diagrams). Record
     `pref set docs.plain_language_home communication`.
   - **Full rules.** No such file exists yet, or the owner opted out of the long form
     (`agents_md.comm_long_form=no`). Write the full rules in the two sections. Take rules 1 to 6 of the greenfield
     [communication rules](../../greenfield/templates/docs/COMMUNICATION_RULES.md#2-plain-language-rules) and its
     [diagram rules](../../greenfield/templates/docs/COMMUNICATION_RULES.md#3-diagrams). Keep the limits `DOC-05`
     measures: 25 words, 20 in a step, the same vague words. Record `pref set docs.plain_language_home style_guide`.
     When T7 later writes the long-form file, it replaces these two sections with link lines in the same commit.
     That is the default; the full rules stay only when the owner opted out.
     A link is never written before its file exists, so no run ends with a dangling link.

   Rules:
   - A style guide that already exists is completed in place (Inputs 8). Add only the missing sections or rules, in
     the file's own heading style. Append a missing section at the end of the file. Keep every owner line. Reorder,
     reword or renumber the owner's text only in a rewrite the owner accepted (step 13). A limit of its own (for
     example 30 words) stays; tell the owner how it differs from the check.
     When the guide already has both sections, write nothing and record no `docs.plain_language_home`, so T7
     leaves the owner's text alone.
   - Keep the "before" example inside `<!-- prose-check off -->` and `<!-- prose-check on -->`, or the check counts
     it.
   - With a non-English `docs.language`, the owner supplies the rules in that language. `DOC-05` then reads
     `UNKNOWN`; record the item `partial` with
     `--debt "what=style rules the check cannot read (<language>),count=1"`.
   - Every page this theme writes follows the rules: the index, the style guide, the ADR policy page, the ADRs and
     the architecture page. Re-run the engine before the theme closes: `DOC-05` cites no line on those pages.

   **Form rules and the README landing page (a new style guide).** A guide that this step writes carries them in
   [§ 3.1 Form follows content](../../greenfield/templates/docs/STYLE_GUIDE.md#31-form-follows-content) and
   [§ 4.1 A README is a landing page](../../greenfield/templates/docs/STYLE_GUIDE.md#41-a-readme-is-a-landing-page),
   word for word. The framework generates both from its own style guide, so a rewording drifts from it. The rule
   that the setup command and the single-test command stay in a root file stays too: `EXEC-03` and `TST-04` read
   them there. A guide that already exists gets these sections only through step 9.
4. **ADRs (DOC-04).** Create `docs/architecture/adrs/` with four parts:
   - `README.md`, the index: a table of number, title and a one-line summary, linking every file by its path.
   - `0000-template.md`, copied from the greenfield
     [`adr-template.md`](../../greenfield/templates/docs/templates/adr-template.md):
     Context, Decision, Alternatives Considered, Consequences. It has no status, date or decider fields.
   - An ADR policy page, adapted from the greenfield [`ADR_POLICY.md`](../../greenfield/templates/docs/ADR_POLICY.md).
     Keep its rules; replace its folder list and links with the target's. Name the page to fit the target's
     file names: `docs/ADR_POLICY.md` beside `docs/STYLE_GUIDE.md` by default, or `docs/adr-policy.md` where
     the docs use lower-case names. The instruction-file line names it (Inputs 5).
   - The first records, as `0001-short-title.md`.

   A folder that already holds a decision log keeps it: complete each part that exists in place (Inputs 8), and keep
   every owner line. An existing index gets a row for each numbered file it does not link. An existing template gets
   the sections of the greenfield template it lacks. An existing policy page gets the greenfield rules it lacks, in its
   own numbering. A record the owner wrote is never changed.

   Rules:
   - Git is the archive: no record carries a status, a date or an approval line. The owner accepts the records
     by merging the branch, and edits or deletes one before that. The pull request body (or the status note,
     when no pull request is opened) lists each record under "What was not done", as waiting for the owner's
     review.
   - The engine matches the numbered-file pattern (three or four digits, hyphen, slug, `.md`). The template file
     `0000-template.md` counts as a numbered entry, so list it in the index too.
   - Context and Decision come from the code and the existing docs, with file paths. State plainly what is
     inferred. If the reason for a decision is not in the repository, write "Rationale not recorded; owner to
     fill in" and do not invent one.
5. **Architecture overview (NAV-01, NAV-02, NAV-04).** Re-index the repository with the code index. Write
   `docs/architecture/overview.md` from `get_architecture` and targeted `search_graph` / `trace_path` calls: the
   components and where each is declared, the entry points, the data stores, and one request or authentication
   flow. Add one Mermaid diagram, checked with the `mermaid-validator` MCP before saving. Cite files by path.
   Add `docs/architecture/README.md` only if the folder holds more than one page. For a component whose source
   is private, describe the dependency in one sentence with no path. An existing overview is completed in place by
   default (Inputs 8). Add the components, entry points, data stores, flow or diagram it lacks, and keep every owner
   line.
6. **NAV-03 census.** Count, from the tracked file list (`git ls-files`), the four categories the check counts: files
   over 512 KB, catch-all directories (`utils`, `misc`, `common`, `helpers` and similar with many files), binary files,
   minified assets. A lockfile is not a large file: the engine leaves it out. The engine's counts can include on-disk or
   generated files that git does not track, so re-measure by tracked paths and use the tracked list as the census. Write
   the paths in a "Repository notes" section of the architecture page, each tagged: generated, by design (a lock file,
   public images), or needs a decision. Do not move, untrack, resize or delete anything. Untracked runtime data
   directories are a separate, owner-recorded item (an `extra.*` preference) and are mentioned, not changed.
7. **Scratch (DOC-03).** This step runs for a confirmed `DOC-03` finding. With no finding, it runs for the baseline
   item `baseline.scratch-dir`. Set the item `in_progress` and run its own command first. When the rule matches
   and nothing but `artefacts/.gitkeep` is tracked there, end the item `done` with no commit.
   - **No scratch directory.** Create `artefacts/` as the greenfield scaffold does. Add an empty
     `artefacts/.gitkeep`, and append two lines at the end of the root `.gitignore`: `artefacts/*` and
     `!artefacts/.gitkeep`. Create `.gitignore` when it is missing. Never change, reorder or remove its other lines.
     When a rule already ignores the whole folder (such as `artefacts/`), add no line and no `.gitkeep`: git
     tracks no file in an ignored folder.
   - **A scratch directory exists.** Keep its name, `artefacts/` or `artifacts/`, and create no second one. Run the
     item's command with that name. Confirm the directory is ignored and that `git ls-files` on it prints nothing
     but its `.gitkeep`. When no rule covers it, append the same two lines with its name.
     `git rm --cached` only what is tracked there, and only after the owner confirms those files are scratch.

   "`CON-03` artefacts/ excluded from index and agent reads" reads the same rule and the tracked files under it.
   Both checks allow the tracked `.gitkeep`, because a `!` rule re-includes it. The owner may keep files that are
   not scratch tracked there: then the item does not apply (its `not_applicable_when`). Tell the owner, and change
   nothing.
8. **Docs lint (needs `ci.edits_authorised`).**
   1. Write the lint config. Tune the rules to how the repository is already written (line length, allowed
      inline HTML, repeated sub-headings). `markdownlint-cli2` has no per-path rule overrides (an `overrides`
      key is silently ignored): where a folder needs different rules, use a nested config file in that folder.
      Template folders that must start with a non-heading line (rule MD041) are the usual case.
   2. Add the lint as a **ratchet**: the gating command lints a path list that only grows (the new docs plus any
      file that is already clean); a second command reports on every Markdown file and never fails. Neither
      command carries `--fix`: "`CMD-04` Write verbs separated from read-only verbs" fails on a writer under a
      read-only verb. Record the
      baseline count from step 1 (final value after the last render, see step 1) on the docs item it belongs to
      (`set-status F-nnn partial --debt "what=markdown lint violations,count=N,baseline=<lint script>"`), and keep
      the script's `BASELINE` constant and a `docs.lint_ratchet` preference equal to it. When no docs item is open,
      record the count in the `docs.lint_ratchet` preference and in the pull request, under "How it was checked".
   3. Add a separate CI job, path-filtered to changed Markdown, that runs the linter and renders every Mermaid
      block with `mmdc` (`--no-sandbox` in CI, cache the npm and Puppeteer directories keyed by the pinned
      versions). Pin both versions exactly; never use an unpinned `npx`. Put each pin in a manifest, such as the
      `devDependencies` of a root or tools `package.json`. The runner commands and the job (item 5 too) run each
      tool by name, never as `name@version`. So "`EXEC-08` Tool versions visible to
      dependency automation" finds every version in a manifest. If the repository already has Node,
      reuse the pinned `setup-node` step it uses elsewhere (same SHA and major version); otherwise leave setup out
      until a verified SHA exists. In a private repository, check out with `fetch-depth: 0` and diff the two
      commits locally: a `git fetch` fails there because `persist-credentials: false` leaves no token. Run the
      workflow linter on the changed workflow before pushing: a new job can turn the merge gate red through it.

      **Merge gate (default: `docs.ci_gate=yes`, Inputs 10).** The docs job joins the merge-gate job's `needs` in
      the same commit:
      - A job's `needs` names only jobs of its own workflow file. So put the docs job in the file that holds the
        merge-gate job.
      - Filter the docs job by path with the repository's change-detection job or a job-level `if`. Never use
        `on.paths` there, because it filters the whole workflow. A skipped docs job then means no Markdown changed.
      - Add the job to the gate's `needs` and to its result check, which passes on success or skipped only.
        "`CI-04` CI enforces the same gate as the local check" reads that check.
      - Never rename the gate job: a rename silently un-requires it. "`HYG-11` Branch protection declared as code"
        reads the required job names.

      With no merge-gate job, put the docs job in its own file, `.github/workflows/docs.yml`. Tell the CI theme
      ([`add-ci-parity`](add-ci-parity.md#steps) Steps 5) in the status that the gate must list it. With
      `docs.ci_gate=no`, also use its own file, outside any `needs`.
   4. **Relative-link check (default: `docs.link_check=relative`, Inputs 11).** The check blocks from the start.
      - Run the tool of Inputs 1 offline, on relative links and their anchors only. For `lychee`, pass
        `--offline --include-fragments`. An external link never fails the run: the network is flaky.
      - Add a runner command, `docs-links` or the runner's own spelling. It only reads, so it carries no fix flag.
      - Pin the tool as item 3 says. A copy of the greenfield script needs no pin. Its SPDX line takes the
        repository's own licence, as the prose check copy does (item 5).
      - Run the command in a CI job of its own, `docs-links`, with no `continue-on-error`. Put the job in the
        workflow file of the docs job of item 3. Add it to the gate's `needs` and result check as item 3 adds the
        docs job, so by default a broken link blocks the merge.
      - Give the `docs-links` job no path filter: it runs on every push and pull request. A pull request that
        renames or deletes any file, Markdown or not, can break a link. The docs job of item 3 skips a pull request
        that changes no Markdown, so the link step never runs inside it.
      - Count the broken links before the step goes in. With none, the step covers every Markdown file. With some,
        show each one to the owner. The owner fixes a link in its own commit, or its file stays out of the step.
        A report run with no limit lists every file. Record the count on the docs item:
        `--debt "what=broken relative links,count=N"`.
   5. **Prose check (default: `docs.prose_check=template`).** Copy the template to the place and name the
      repository uses for its scripts, for example `scripts/docs_prose_check.py`. Replace its SPDX line with
      the repository's own licence (`docs.prose_check_licence`, Inputs 6). Keep the copyright line: the template's
      author keeps the copyright, and the repository gets the copy under its own licence. Remove nothing else.
      Where the repository keeps a list of third-party code (a `THIRD_PARTY_NOTICES` file or similar), add the copy
      to it.
      Wire it as a ratchet, as for the lint. Both runs count warnings only (`--min-severity warning`): a sentence
      over 40 words, a step over 20, a vague word, a page without its diagram. A sentence of 26 to 40 words stays a
      notice, shown but not counted: a long sentence is often the clearest one (the framework's own
      [ADR 0004](../../docs/architecture/adrs/0004-plain-language-rules-and-a-prose-check.md) reversed a ratchet that
      counted them).

      - a runner command (`docs-prose` or the runner's own spelling) runs the copy with
        `--min-severity warning --max-issues 0` on the pages held clean: the pages this theme wrote, and any page
        that is already clean;
      - a second run on every Markdown page under `docs/` uses `--max-issues <baseline>`. Measure the baseline after
        the last render, with the new pages staged, as for the lint count;
      - if the explanation pages live elsewhere (for example `docs/architecture/`), pass `--diagram-dir` once per
        folder;
      - both runs go in the docs CI job from item 3. Use `--format github` there, so issues show on the pull request.
        A third run with no limit and no `--min-severity` shows the notices too, as advice;
      - keep both `--max-issues` numbers out of the root runner files (`package.json`, `Makefile`, `pyproject.toml`,
        `Taskfile.yml`). Put them in a small script
        that the runner command calls, beside the copy. "`BASE-02` Current violation counts measured" reads a
        `max-issues` number in those files as a code-quality budget. "`BASE-03` No-new-violations mechanism" then
        builds on that budget, so both could pass for the docs alone.

      Record the baseline (warnings) as debt on the `DOC-05` item, and in the `docs.prose_ratchet` preference. With
      no `DOC-05` finding, the item is `baseline.plain-language`.
9. **Style guide that already exists (`file.docs.style_guide.md`).** Run this step only when `docs/STYLE_GUIDE.md`
   existed before this theme, so step 3 did not write it. Make its commit right after step 3, before the lint
   baseline of step 1 is final. The new lines count there. Read the item's answer (Inputs 8):
   - `complete` (default, and the only answer with no owner present): complete the guide in place in one commit
     (Commits row 4). The commit only adds lines at the end.
   - `rewrite`: the owner accepted the whole diff of step 13. Run step 13 first, then this step on the new text.
   - `none` (only when the owner asked for it): record the answer and change nothing. Do not ask again in this run.

   "`DOC-02` docs/STYLE_GUIDE.md exists" passes only when the guide holds a form section and a plain-language
   section. Each counts by a heading that holds "Form follows content" or "Plain language", or by a link whose `#`
   fragment holds those words. Complete the guide so it holds both:
   - **Form section.** When no heading holds "Form follows content", append a section with that heading. It holds the
     form rules and the README landing-page rule. Adapt it from the greenfield
     [§ 3.1 Form follows content](../../greenfield/templates/docs/STYLE_GUIDE.md#31-form-follows-content) and
     [§ 4.1 A README is a landing page](../../greenfield/templates/docs/STYLE_GUIDE.md#41-a-readme-is-a-landing-page).
   - **Plain-language section.** When no heading holds "Plain language" after step 3, append a section with that
     heading. When the communication rules file exists, write one or two lines that link to its plain-language
     section. Otherwise write the full rules, as the full-rules form of step 3 says. Record
     `docs.plain_language_home` as step 3 does.
   - **Rules the guide already holds.** The guide may hold these rules under a heading in other words, such as
     "Writing style". Then the new heading holds one line that links to that section. The owner's text stays where
     it is.

   Rules:
   - Append each section at the end of the file, in the file's own heading style and numbering. Keep every owner
     line. Never rewrite, reorder or renumber the owner's text.
   - Leave out a rule the guide already has. A limit of the owner's own stays; tell the owner how it differs.
   - Keep the rule that the setup command and the single-test command stay in a root file (`EXEC-03`
     non-interactive setup path, `TST-04` fast path documented).
   - The new lines follow the plain language rules of step 3, because `DOC-05` reads this page.
   - A link is never written before its file exists.
10. **Split a dense README (`docs.split_readme`).** This step is opt-in (Inputs 9). It moves text out of the root
    `README.md` and changes no fact. Make its commits before the lint config of step 8, so the baselines of step 1
    count the new pages. Read the preference first:
    - `ask` (default): list the dense sections, then record the owner's answer as `yes` or `no`.
    - `yes`: split, one section per commit (Commits row 11).
    - `no`: record the preference and change nothing. Do not ask again in this run.

    A section is dense when it has a paragraph of more than three sentences, or a table cell of more than one
    sentence. Leave the README's landing-page parts in place: what the project is, the setup command, how to start it,
    and links into `docs/`.
    1. **Pick the page type.** Move one section, by its content. Start from the matching page template in
       `docs/templates/` (step 11); without one, from the greenfield file it copies:
       - Deployment and operations go to a how-to page, from the greenfield
         [`how-to-template.md`](../../greenfield/templates/docs/templates/how-to-template.md).
       - Settings go to a reference page, from the greenfield
         [`reference-template.md`](../../greenfield/templates/docs/templates/reference-template.md).
       - Design and behaviour go to an explanation page, from the greenfield
         [`architecture-doc-template.md`](../../greenfield/templates/docs/templates/architecture-doc-template.md).

       Place the page in the target's own docs layout and name it as the target names its pages. Do not impose
       a folder tree. A page named like a conventions file, or `docs/CONTRIBUTING.md`, is also read by "`AGT-13`
       Coding conventions written"; step 5 catches a changed verdict.
    2. **Audit before.** On a clean tree, run the engine and keep the report path:
       `python3 audit/tools/engine.py <worktree> --out-dir <dir outside the target> --no-user-config`. Use the same
       command for every run in this step. The after report of one section is the before report of the next.
    3. **Move the section.** Copy the text into the new page, in the page's own form. Leave a link table where the
       section was, with one row for each topic that moved: the topic and a relative link to the new page. Add the page
       to `docs/README.md` in the same commit.
    4. **Audit after, then compare.** Commit the section and run the same engine command again. Then run
       `python3 implement/tools/compare_reports.py <before report> <after report>`. Read the "Checks that moved"
       table. Expected: `None.`
    5. **Stop on a changed verdict.** Any row in that table stops the step. Revert the commit, or fix it in a new
       commit and audit again, before the next section. A verdict can stay while its evidence changes. So also
       compare the `summary` of three checks in the two JSON reports. They read README prose: "`HYG-01` README
       present and non-placeholder", "`BASE-03` No-new-violations mechanism" and "`BASE-04` Coverage floor
       configured". A changed summary stops the step too.
    6. **Check the commands by hand.** The comparison cannot catch one loss. `EXEC-06` documented commands resolve reads
       fenced commands in `README.md`, `AGENTS.md` and `CLAUDE.md` only. A command that moves to `docs/` leaves that
       scope. The `EXEC-06` verdict does not change, so the before-and-after audit shows nothing. Before each commit,
       list the fenced commands in the section. Check by hand that the first word of each still resolves. It is a
       verb, a script that exists, or a tool on the path. Tell the owner which commands now sit outside the check, in the
       pull request under "What changed".

    Rules:
    - Keep the setup command and the single-test command in a root file: `README.md`, `AGENTS.md` or `CONTRIBUTING.md`.
      `EXEC-03` non-interactive setup path reads fenced commands in `README.md`, `AGENTS.md`, `CLAUDE.md` and
      `CONTRIBUTING.md`. `TST-04` fast path documented reads the single-test command in the same four files. Neither
      reads `docs/`. Prefer `README.md` or `AGENTS.md`: "`EXEC-06` Documented commands resolve" reads fenced commands
      there, but not in `CONTRIBUTING.md`.
    - A fact in the section stays as written. If the section has a gap or a doubt, ask the owner. Rewording is not
      moving.
    - The new page follows the style guide: form follows content, and the plain language rules of step 3.
11. **Page templates (`baseline.docs-templates`).** No check asks for this step; it runs for the baseline item
    `baseline.docs-templates`. Set the item `in_progress` and run its own command first. All four files may exist,
    each with every section of its greenfield file. Then end the item `done` with no commit. Make the commit right
    after row 1, so the style guide of step 3 finds them.
    - **Copy the missing files.** Copy each greenfield page template the target lacks into its `docs/templates/`:
      [`adr-template.md`](../../greenfield/templates/docs/templates/adr-template.md),
      [`architecture-doc-template.md`](../../greenfield/templates/docs/templates/architecture-doc-template.md),
      [`how-to-template.md`](../../greenfield/templates/docs/templates/how-to-template.md) and
      [`reference-template.md`](../../greenfield/templates/docs/templates/reference-template.md).
      The greenfield scaffold ships the same four files.
    - **Copy each file whole.** Keep its bracketed slots: the writer of each new page fills them. A path that names
      the scaffold's layout becomes the target's, as in step 3. An example is the ADR policy page of step 4.
    - **Complete an existing file in place.** A file that already exists, also when only its name matches, is never
      overwritten. By default it gets each section of the greenfield file it lacks, with its bracketed slots
      (Inputs 8). Keep every owner line. Copy the missing files whole.
    - **One templates home.** The target may keep its page templates in another folder. Then create no second one:
      the item does not apply (its `not_applicable_when`). Tell the owner, and change nothing.

    The full style guide of step 3 says that new pages start from `docs/templates/`, and step 10 picks its pages
    there. The engine sets `docs/templates/` aside as carried data, so no check reads the copies. The lint and prose
    baselines of step 8 count them, because this commit comes first.
12. **Glossary (`baseline.glossary`).** No check asks for this step; it runs for the baseline item
    `baseline.glossary`. Set the item `in_progress` and run its own command first. It may find a glossary page and
    the line that names it. When that page also holds every term of item 3, end the item `done` with no commit. Make
    the commits right after row 20, before the lint config of step 8.
    1. **Find a glossary.** List the tracked Markdown files whose name holds `glossary`, in any case:
       `git ls-files ':(icase)*glossary*.md'`. Read the docs index too: a page under another name can hold the terms.
       A glossary that exists is completed in place by default (Inputs 8). Run item 3 for the terms it lacks: add
       each one as a row in the page's own form. Keep every owner line and move nothing. Then go to item 4.
    2. **Write the page.** With no glossary, write `docs/glossary.md` beside the docs index. Follow the folder and
       name case of the target's reference pages, as step 4 does for the ADR policy page. Start from the greenfield
       [`glossary.md`](../../greenfield/templates/docs/architecture/glossary.md). It holds a title, one line on the
       page's purpose and a table of terms. The greenfield scaffold ships the same page.
    3. **Seed it from the instruction file.** Read `AGENTS.md`, or the instruction file the target uses. Take each
       term it defines. It may be a bold term with its meaning, or an acronym with its long form. It may also be a
       "`<term>` means" sentence or a row of a terms table. Copy each definition in the file's own words, so its
       meaning does not drift. Name the section it came from. With no term defined there, keep the greenfield row
       that asks to add terms as they appear. Never invent a definition. A term with no meaning in the file stays out.
    4. **Link it from the writing rules.** The instruction file may have a writing rules section. Its heading is one
       that "`AGT-12` Communication rules stated" reads, such as "How to write for people". Then append one line at
       the end of that section, in its own numbering. The line says that the glossary defines the terms, and links the
       page by its real path. Keep the line a plain statement with no "read ... first", which `AGT-10` reads as a
       deferral. With no such section yet, the line of Inputs 5 names the page. The AGENTS.md theme (T7) writes
       the section later ([`adapt-agents-md`](adapt-agents-md.md) Steps 11). Tell it in the status that the glossary
       exists. It then gives the page as `glossary_links` in the long-form communication rules file.

    Rules:
    - Add the page to `docs/README.md` in the same commit (step 2).
    - The instruction file keeps its text. A definition is copied into the glossary, never moved out of the file.
      Tell the owner in the pull request, under "What changed", which terms now have two homes. The owner picks one.
    - The glossary follows the plain language rules of step 3, because `DOC-05` reads every page under `docs/`.
    - The private content rule of the Preconditions holds: a term from a private source is described, not named.
    - A glossary kept as a section of another page, such as a "Terms" heading in `README.md`, stays there. Write no
      second glossary: the item does not apply (its `not_applicable_when`). Tell the owner, and change nothing.
13. **Opt-in rewrite of an existing docs page.** Run this step for one page only when the owner answered its item
    `rewrite (diff attached)` (Inputs 8). It follows the
    [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes), point 2. With no owner present, it
    does not run.
    1. **Draft.** Write the rewrite in the workspace, never in the target. Start from the page's form in Inputs 8.
       That is the greenfield file of steps 3, 4, 11 or 12, or the form of steps 2 and 5. Every owner fact keeps its
       meaning: each rule, limit, term, decision, link and path.
    2. **Show the whole diff.** Attach `git diff --no-index <page> <draft>` to the page's item. List each section,
       and each text whose meaning would be lost, that the draft deletes. Each one needs the owner's explicit yes for
       that section. With no yes, it stays in the draft.
    3. **Commit and audit.** Run the engine on a clean tree. Copy the accepted draft into the worktree and commit it
       alone, before the completion commits of the page. Run the engine again and compare the two reports with
       `compare_reports.py`. Read the page's own check (Inputs 8) and `DOC-05`, which reads every page under
       `docs/`. A `regressed` or `removed` row stops the rewrite: revert its commit, and the page stays as it was.
    4. **Keep the deleted text.** Copy the text of each deleted section into the note of the page's item (State
       updates).

    A rewritten style guide keeps a heading that holds "Form follows content" and one that holds "Plain language",
    so `DOC-02` still reads `PASS`. A rewritten ADR policy page or template adds no status, date or approval field
    (step 4).

### Gradle and Quarkus

Profile: [`stacks/java.md`](../../audit/stacks/java.md#boundaries). Components: `settings.gradle` includes and the
module list for NAV-01; entry points: the `@QuarkusMain`, REST resource classes (`@Path`), the application
properties and the migration folder. Candidates for first ADRs: the schema-migration tool and where migrations
live, the search integration and its index, the tenant or authentication selection. The docs job is a separate
Node job; the Gradle build, wrapper and dependency set do not change.

### Node (npm, NestJS, React)

Profile: [`stacks/typescript-node.md`](../../audit/stacks/typescript-node.md#boundaries). Components: workspace or
per-app `package.json` files and compose service names; entry points: `main.ts`, the `start` script, the
compose file. In a per-app layout (`layout.command_runner`), put the lint config and the script at the root and
run the docs job once from there. For infrastructure folders, read the routing from the files that are actually
active (a gateway may enable its upstream rules per environment); say in the page what you could not verify.
The repository already has Node, so the job can reuse its pinned Node version.

## Commits

Docs first, then the lint config, then the wiring. The instruction-file line waits until the pages it names exist.

| # | Commit | Checks | Kind |
|---|---|---|---|
| 1 | Docs index, `docs/README.md`: new when missing, or an existing one completed in place with the rows it lacks | `DOC-01` | hand |
| 2 | Style guide, `docs/STYLE_GUIDE.md`, from the full greenfield template: placeholders filled, removed sections named in the pull request | `DOC-02` | hand |
| 3 | Plain language and Diagrams sections in the style guide: link lines or the full rules (default: a DOC-05 finding or `baseline.plain-language`; none when both sections exist) | `DOC-05` | hand |
| 4 | Existing style guide completed in place: a form section and a plain-language section appended at its end, each only when missing (default, `file.docs.style_guide.md=complete`; not with `none`) | `DOC-02` | hand |
| 5 | Decision log: `docs/architecture/adrs/` index, template, ADR policy page, first records; an existing index, template or policy page completed in place | `DOC-04` | hand |
| 6 | Architecture overview with its diagram; an existing one completed in place | `NAV-02`, `NAV-04` | hand |
| 7 | Repository notes section: the NAV-03 census | `NAV-03` | hand |
| 8 | Instruction-file line naming the docs pages | `DOC-02`, `DOC-04` | hand |
| 9 | Scratch directory: `artefacts/.gitkeep` and two ignore lines appended to `.gitignore` (default: a DOC-03 finding or `baseline.scratch-dir`; only the lines when a scratch directory exists; none when a rule covers it) | `DOC-03` | config |
| 10 | Untrack the scratch files, `git rm --cached` (only those the owner confirms) | `DOC-03` | bulk |
| 11 | One dense README section moved to a `docs/` page, with a link table left behind (one commit per section; only with `docs.split_readme=yes`) | `DOC-01` | hand |
| 12 | Markdown lint config | - | config |
| 13 | Lint ratchet: the gating and report commands, with the baseline | - | wiring |
| 14 | Docs CI job: lint and Mermaid render, in the merge-gate job's `needs` (default; not with `docs.ci_gate=no` or with no gate job) | - | wiring |
| 15 | Relative-link check: the runner command and a blocking `docs-links` job with no path filter, in the gate's `needs` (default; not with `docs.link_check=skip`) | - | wiring |
| 16 | Prose check copy with the repository's licence line (default; not with `docs.prose_check=skip`) | `DOC-05` | bulk |
| 17 | Third-party notice entry for the copy (only where the repository keeps such a list) | `DOC-05` | hand |
| 18 | Prose ratchet: the runner command and the full-tree run (same condition as 16) | `DOC-05` | wiring |
| 19 | Prose runs in the docs CI job (same condition as 16) | `DOC-05` | wiring |
| 20 | Page templates: the greenfield `docs/templates/` files the target lacks, and the sections an existing one lacks, none overwritten (default: `baseline.docs-templates`; none when all four exist and are complete) | - | bulk |
| 21 | Glossary page, `docs/glossary.md`, seeded from the terms the instruction file defines, with its docs index row; or an existing glossary completed in place with the terms it lacks (default: `baseline.glossary`; none when a glossary holds every term) | - | hand |
| 22 | Glossary line at the end of the instruction file's writing rules section (default: `baseline.glossary`; none when the section already names the page, or when no such section exists yet) | - | hand |
| 23 | One docs page rewritten as one whole diff (only when the owner accepted it, `file.<path>=rewrite`; one per page, before its completion commits) | `DOC-01`, `DOC-02`, `DOC-04`, `DOC-05`, `NAV-04` | hand |

Six rows come before the step that would place them. Row 4 follows row 3, because step 9 runs right after step 3.
Row 11 follows the docs pages and the index, so each moved section joins `docs/README.md`. It comes before row 12,
so the lint and prose baselines (rows 13 and 18) count the new pages. Row 20 follows row 1, so the style guide of
row 2 and the pages of row 11 find the templates. The baselines count them too. Rows 21 and 22 follow row 20, so
the index lists the glossary, the baselines count it, and the line of row 8 can name it. A rewrite of row 23 comes
right before the first commit that completes its page, so that commit completes the new text.

## Continue on error

- Markdown lint violations on existing files: counted at baseline, recorded as debt on the item (`partial`),
  held by the ratchet so the count cannot rise. Never mass-fix, reformat or suppress a rule to make the count
  fall unless the owner chooses that.
- Broken relative links that exist before the check: counted and shown to the owner. A file with one stays out
  of the blocking step until the owner fixes the link; the count is debt on the item (`partial`). A dead external
  link is never checked.
- No Python 3.11 where the prose check must run: tell the owner, and fall back to `docs.prose_check=skip`.
- DOC-05 counts on pages the theme did not write: the long sentences, vague words and pages without a diagram
  stay. Record one debt entry per measure on the item (`partial`). The note names the worst pages, at most five,
  worst first, from the engine's cited lines. The owner decides on a rewrite (`extra.prose-rewrite`).
- A page the theme edits anyway (for example the docs index) joins the clean path list only when it passes the
  rules. Until then it stays in the debt count.
- NAV-03 census paths: recorded in the architecture page and the state note; the check keeps reading `PARTIAL`
  because the engine counts, it does not judge. Mark the item `partial` with
  `--debt "what=NAV-03 census paths,count=N"` and that reason in the note, or `skipped` if the owner calls it by
  design.
- An ADR the owner has not reviewed: listed in the pull request under "What was not done", or in the status note,
  as waiting for the owner. The owner edits, deletes or merges it.
- No merge-gate job yet, or `docs.ci_gate=no`: the docs job stays advisory in its own workflow file. Note it for
  the CI theme in the status, with the owner's words when the answer was `no`.
- A changed verdict after a README section moved: the step stops at that section. Revert the commit, or fix it in a
  new commit and audit again. Sections already moved stay; the rest stay in the README. Say so in the pull request,
  under "What was not done".
- A dense section with a gap, a doubt or a fact that looks wrong: the section stays in the README, and the question
  goes to the owner. Move the next section.
- A section that holds the setup command or the single-test command: leave those commands in the root file. Move only
  the rest, or leave the section, and tell the owner why.
- The owner refused the style guide's item (`file.docs.style_guide.md=none`) while it lacks a section: `DOC-02` stays
  `PARTIAL`. Record the item `partial` with the owner's words in the note.
- A rewrite that regressed a verdict (Steps 13): revert its commit and complete the page in place instead. Say so in
  the pull request, under "What was not done".

## Verification

**A page that existed.** `git diff <base> -- <page>` shows only added lines (complete in place), or the whole diff
the owner accepted (Steps 13). A deleted section's text is in the item's note.

| Check | Command or file | Expected |
|---|---|---|
| DOC-01 | `git ls-files 'docs/*.md' 'docs/**/*.md'`; `git diff <base> -- docs/README.md` for an index that existed | At least one file; `docs/README.md` links every page; no second docs home; an existing index's diff only adds lines, unless the owner accepted a rewrite (`file.docs.readme.md=rewrite`) |
| DOC-02 | `test -f docs/STYLE_GUIDE.md`, `grep -n STYLE_GUIDE.md <instruction file>` and `grep -n -i -E '^#+ .*(plain.language\|form follows content)' docs/STYLE_GUIDE.md`; the engine's DOC-02 | File exists; the instruction file names it; one heading holds "Plain language" and one holds "Form follows content", or a link fragment holds those words; `PASS`, for a new guide and for an existing one completed in place. With `file.docs.style_guide.md=none` and a section missing: `PARTIAL`, the item `partial` and the owner's words recorded |
| DOC-02 new guide | `grep -n -E '<[a-z]+(_[a-z0-9]+)+>\|generated:' docs/STYLE_GUIDE.md`; compare its headings with the template's | No leftover slot and no region marker. Every template heading is present, or its removal is named in the pull request with a reason |
| DOC-02 form rules | `grep -n -i 'form follows content\|landing page' docs/STYLE_GUIDE.md`; for an existing guide, `git diff --numstat <base> -- docs/STYLE_GUIDE.md` and `git show <row 4 commit> -- docs/STYLE_GUIDE.md` | New guide, or `complete` (default): both rules present, and an existing guide shows 0 deleted lines. The row 4 commit has one hunk, at the end of the file. `rewrite`: the row 23 commit is the whole diff the owner accepted. `none`: 0 deleted lines, no added line holds either rule, and the answer recorded with the owner's words. Row 3 may still add lines to an existing guide |
| README split | After each section commit: `python3 implement/tools/compare_reports.py <before report> <after report>`; `git show --stat` | Only with `docs.split_readme=yes`. "Checks that moved" says `None.`. The commit adds one page and its `docs/README.md` row, and leaves a link table in the README. `EXEC-03` and `TST-04` still find their commands in a root file. `no`: no diff, and the preference recorded |
| DOC-05 | `grep -n -i 'plain language\|diagram' docs/STYLE_GUIDE.md`; the engine's DOC-05 | Both sections present; no cited line on a page this theme wrote; `PASS`, or `partial` with the counts as debt |
| DOC-05 links | With `docs.plain_language_home=communication`: `test -f docs/<communication file>` and `grep -n -i 'plain.language\|diagram' docs/<communication file>` | The file each link line names exists and has both sections, and each link's anchor matches one of those headings. With `style_guide`: the full rules are in the style guide |
| DOC-03 | `git ls-files artefacts artifacts` and `git check-ignore -v artefacts/x` | Default: the scratch directory exists, the rule matches, and nothing is tracked there but its `.gitkeep`. With `baseline.scratch-dir=skip` and no finding: no scratch directory, or nothing tracked and the rule matches |
| Page templates | `ls docs/templates/adr-template.md docs/templates/architecture-doc-template.md docs/templates/how-to-template.md docs/templates/reference-template.md`; `git diff --numstat <base> -- docs/templates/` | Default: all four files exist, and a file that existed before shows only added lines, unless the owner accepted a rewrite. With `baseline.docs-templates=skip`, or templates kept in another folder: no change under `docs/templates/` |
| Glossary | `git ls-files ':(icase)*glossary*.md'`; `grep -n -i glossary <instruction file>`; `git diff --numstat <base> -- <glossary page>` | Default: one glossary page, listed in `docs/README.md`. The writing rules section, or the line of Inputs 5, names it. Each term on a new page, and each term added to an existing one, has the instruction file's own definition. A glossary that existed before shows only added lines, unless the owner accepted a rewrite (`file.docs.glossary.md=rewrite`). With `baseline.glossary=skip`, or a glossary kept inside another page: no new glossary page |
| DOC-04 | List `docs/architecture/adrs/`; read `docs/architecture/adrs/README.md`; `grep -n -i 'adr' <instruction file>` | At least one numbered file; the index links every numbered file by path, the template included; the ADR policy page exists and the instruction file names it; an existing index, template or policy page shows only added lines, unless the owner accepted a rewrite |
| NAV-01 | Read the components table in the overview | Every declared component listed with its manifest path |
| NAV-02 | Read the entry-points list | Each entry point is a real path (check with `test -f`) |
| NAV-03 | The "Repository notes" section | Every counted path is listed with a tag; nothing moved (`git status` shows only docs and config) |
| NAV-04 | `docs/architecture/overview.md` exists | Present, with a diagram that rendered |
| Docs page rewrite | `git show <row 23 commit>`; `python3 implement/tools/compare_reports.py <before report> <after report>` | Only with `file.<path>=rewrite`, answered by the owner: the commit is the whole diff the owner accepted; no `regressed` or `removed` row; each deleted section's text is in the item's note |
| NAV-05 | The ratio the re-audit prints | Recorded; no source edited |
| Prose check | The runner's `docs-prose` command, then `head -2 <copy>` | Default, `docs.prose_check=template`: exit 0; the full-tree limit equals `docs.prose_ratchet`; the SPDX line is the repository's own licence (`docs.prose_check_licence`). With `skip`: no copy, the owner's reason in the preference, and the `DOC-05` counts recorded as debt |
| Lint | The repository's docs lint command and the CI job | Zero violations in the ratchet path list; baseline total not higher than recorded |
| Relative links | The runner's `docs-links` command; read the `docs-links` job and the merge-gate job | Default, `docs.link_check=relative`: exit 0, offline, with no external link checked. Break one relative link on a scratch branch: the command exits non-zero. The job has no path filter and no `continue-on-error`, so it runs on a pull request that changes no Markdown. The gate's `needs` and result check name it. A file left out is named in the debt. With `skip`: no check, and the owner's reason in the preference |
| Docs job in the gate | Read the merge-gate job and the docs job; run the workflow linter on that file | Default, `docs.ci_gate=yes`: both jobs are in one workflow file, the gate's `needs` and result check name the docs job, the check passes on success or skipped only, and the gate job keeps its name. The docs job filters by path without `on.paths`. With `no`, or with no gate job: the docs job is in its own file, and the status names it for the CI theme |

## Rollback

`git revert` the commits, newest first. Revert the prose CI runs and the prose ratchet before the prose check copy.
Revert the docs CI job and the lint ratchet before the lint config. Revert the relative-link check of row 15
before the docs job of row 14. Each revert also takes its job out of the gate's `needs`.
Revert the glossary line of row 22 before the glossary page of row 21, so no link
dangles. The instruction-file line goes with any docs
commit whose page it names. The appended sections of row 4 revert alone. A rewrite commit (row 23) comes before the
completion commits of its page, so revert those first; the revert restores the page as the owner wrote it.
Each README section of row 11 reverts alone:
the revert restores the section and removes the page and its index row. With the ratchets in place, measure the lint
and prose baselines again after that revert. The other commits revert alone. This
playbook moves, untracks and deletes nothing, except the README sections of step 10, the scratch files in step 7 and
the sections a rewrite of step 13 lets go, all with owner consent. `git revert` returns them.

## Do-not-do

- Do not mass-reformat or mass-fix existing Markdown, and do not turn off a lint rule to make a count fall.
- Do not create a second `docs/` or restructure the existing report folders.
- Do not copy content, paths, names or values from a private repository or workspace into an open-source
  repository's docs or ADRs, or from any target repository into the framework. This echoes
  the hard rule [Keep private content private](../SKILL.md#hard-rules).
- Do not invent the reason behind a decision. Say what is inferred, or write "Rationale not recorded; owner to
  fill in". The owner of this rule is rule 10 of the greenfield
  [`ADR_POLICY.md`](../../greenfield/templates/docs/ADR_POLICY.md#rules).
- Do not move, resize, delete or untrack files for NAV-03.
- Do not change, reorder or remove a line of an existing ignore file for the scratch directory. Append only.
- Do not overwrite an existing docs page with a template. Complete it in place, or rewrite it only when the owner
  accepted the whole diff (Steps 13). Do not rewrite one when no owner is present.
- Do not delete a section of an existing docs page, or text whose meaning would be lost, without the owner's explicit
  yes for that section.
- Do not create a second templates folder.
- Do not write a second glossary. Add to an existing one only the terms it lacks. Do not move a definition out of the
  instruction file, and do not invent one.
- Do not put values from env files, credentials, realm exports or keystores in any page. Such a value also fails
  "`SEC-02` No key-shaped strings in tracked files".
- Do not install a docs tool the owner has not approved, and do not use an unpinned `npx` in CI.
- Do not check external links in the blocking link step, and do not edit an owner's link to make it pass without
  the owner's yes.
- Do not rename the merge-gate job, or drop a job from its `needs`, when the docs job joins it.
- Do not rewrite existing prose to lower the DOC-05 counts, even with `format.mass_reformat=yes`. Rewording can
  change meaning, unlike a reformat. A rewrite needs the owner to name the pages (`extra.prose-rewrite`), with one
  commit per page.
- Do not copy the prose check template before the repository's licence is recorded (`docs.prose_check_licence`):
  read from its licence file, or given by the owner. Never guess it, never offer a list of licences, and never
  leave the framework's licence line on the copy. Never remove or replace the copyright line.
- Do not add a status, date or approval line to an ADR. The owner's merge is the acceptance.
- Do not rewrite, reorder or renumber the text of an existing style guide, unless the owner accepted the whole diff
  (Steps 13). By default, append the sections it lacks at the end (`file.docs.style_guide.md=complete`). With
  `none`, do not touch the file.
- Do not move the setup command or the single-test command out of the root files `README.md`, `AGENTS.md` or
  `CONTRIBUTING.md`. `EXEC-03` non-interactive setup path and `TST-04` fast path documented read only `README.md`,
  `AGENTS.md`, `CLAUDE.md` and `CONTRIBUTING.md`, never `docs/`. `TST-04` reads the single-test command, not the setup
  command.
- Do not change a fact while moving a README section. Ask the owner about a gap.
- Do not split a README the owner answered `no` to (`docs.split_readme=no`), and do not move two sections in one
  commit.

## State updates

Beyond the shared lines in [Stage 3](../SKILL.md#stage-3-apply) (`in_progress`, the theme rows) and
[Stage 4](../SKILL.md#stage-4-close-the-theme) (the ending):

```bash
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-command "test -f docs/STYLE_GUIDE.md" \
  --verification-result "present; named in the instruction file"
python3 implement/tools/progress.py set-status F-nnn partial --workspace <workspace> --phase <phase> \
  --debt "what=markdown lint violations,count=<n>,baseline=<file>" --note "<mechanism>"
python3 implement/tools/progress.py set-status F-nnn partial --workspace <workspace> --phase <phase> \
  --commit <sha> --debt "what=long sentences in docs,count=<n>" --debt "what=vague words in docs,count=<n>" \
  --debt "what=docs pages without a diagram,count=<n>" \
  --note "style guide sections added; worst pages: docs/a.md (12), docs/b.md (9)"
# With no DOC-05 finding, the baseline item; the tool records its own command from baseline.json:
python3 implement/tools/progress.py set-status baseline.plain-language done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-result "Plain language and Diagrams headings found in docs/STYLE_GUIDE.md"
python3 implement/tools/progress.py set-status baseline.scratch-dir done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-result "artefacts/scratch.md matched by .gitignore; only artefacts/.gitkeep tracked"
python3 implement/tools/progress.py set-status baseline.docs-templates done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-result "the four page templates present in docs/templates/; none overwritten"
python3 implement/tools/progress.py set-status baseline.glossary done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-result "docs/glossary.md tracked, seeded from AGENTS.md; its writing rules name it"
python3 implement/tools/progress.py pref set docs.prose_check <template|skip> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set docs.prose_check_licence <SPDX id> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
# One answer per docs page the theme writes (Inputs 8):
python3 implement/tools/progress.py pref set file.docs.style_guide.md <complete|rewrite|none> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set file.docs.glossary.md complete \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
# A section the owner let go in a rewrite (Steps 13) keeps its text in the note:
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha of the rewrite> --commit <sha> \
  --verification-command "git diff <base> -- docs/STYLE_GUIDE.md; engine DOC-02" \
  --verification-result "rewrite accepted as one diff; DOC-02 PASS" \
  --note "owner let go the section 'Old tone rules': <its text>"
python3 implement/tools/progress.py pref set docs.plain_language_home <communication|style_guide> \
  --workspace <workspace> --phase <phase> --reason "Steps 3: <link lines or full rules>" --by agent
python3 implement/tools/progress.py pref set docs.split_readme <ask|yes|no> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set docs.ci_gate <yes|no> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set docs.link_check <relative|skip> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set docs.lint_tools <markdownlint-cli2+mmdc|none> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
```
