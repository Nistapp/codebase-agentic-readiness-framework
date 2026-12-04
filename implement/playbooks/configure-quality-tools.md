# Playbook: `configure-quality-tools`

> Theme T1 (command surface and quality tools). Follows the anatomy in [`README.md`](README.md). Written in
> IR04.1; applied and corrected on a Gradle repository (IR04.2) and a multi-component Node repository (IR04.3).

## Goal

The repository has a formatter, a linter, a type checker in its strictest practical mode and a dependency
scan, each configured in a committed file and reachable through its verb, adopted so that today's code keeps
`check` green and existing debt is counted, recorded and cannot grow. By default a spelling check runs too, locally
and as a blocking CI step, so a new misspelling fails the merge.

## Checks resolved

| Check | Rubric | Verb |
|---|---|---|
| TOOL-01 | [05-tooling.md](../../audit/checks/05-tooling.md#tool-01--formatter-configured) | `format`, `format:check` |
| TOOL-02 | [05-tooling.md](../../audit/checks/05-tooling.md#tool-02--linter-configured) | `lint` |
| TOOL-03 | [05-tooling.md](../../audit/checks/05-tooling.md#tool-03--type-checker-configured-strict) | `typecheck` |
| TOOL-04 | [05-tooling.md](../../audit/checks/05-tooling.md#tool-04--dependency--security-scan-verb) | `security` |

The verb names, `check`'s composition and the split of write verbs belong to
[`define-command-surface`](define-command-surface.md). Run both in the same theme branch. TOOL-05 and TOOL-06
(hooks, commit convention) are T4's, not this playbook's.

This playbook also writes `.editorconfig` from the formatter's own settings (Steps 7). No check reads that file; the
baseline item `baseline.editorconfig` asks for it. It also adds the spelling check (Inputs 5, Steps 8). No check
reads that either.

**Config files keep their own rule; the style document is completed in place.** The tool configs, `.editorconfig`
and `_typos.toml` are config files, so they keep the rules of Steps 2, 7 and 8. The one prose file this playbook
writes is an existing style document (`CONVENTIONS.md`, `CONTRIBUTING.md` or a style guide). It follows the
[rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes). The playbook adds lines to a file
another playbook owns, so it [completes it in place](README.md#lines-in-a-file-another-playbook-owns) and offers no
rewrite (Inputs 6, Steps 9).

## Preconditions

- The shared procedure in `SKILL.md` applies: [Stage 3](../SKILL.md#stage-3-apply) (state read first, drift first,
  worktree, one item at a time) and [Stage 4](../SKILL.md#stage-4-close-the-theme) (engine re-check, gate, ending).
- Preferences this playbook reads, when present: `format.mass_reformat` (`no` forbids reformatting the tree:
  check-only or ratchet), any `format.*`, `lint.*` or `scanner.*` choice already made, `ci.edits_authorised`
  (build-file and CI edits), and any rule that dependency versions stay locked. A step that conflicts stops
  and asks ([state contract](../state.md#skip-defer-and-preferences)). It also reads `spell.check` (`typos` or
  `skip`; default `typos`; Inputs 5).
- **`security` needs what its scanner reads.** A lockfile-based scanner (OSV-Scanner, `npm audit`) needs a
  tracked lockfile. When it is missing and T2 (`pin-execution-environment`) adds it, the TOOL-04 item is
  `blocked` with reason "needs T2 lockfile", and the `security` verb lands in T2's pull request together with
  the lockfile. Do not pull dependency locking forward into T1 and do not add a placeholder verb.
- The build host meets each tool's own requirement (for example Spotless needs a JDK 17+ host and Gradle 8.1+).
  Check before offering the tool.
- The `.editorconfig` step (Steps 7) has no finding to run on. It runs for the baseline item
  `baseline.editorconfig`, after the formatter is settled. The item is `apply`, asked once in the triage baseline
  block; `skip` only when the owner opts out. Its own command in [`baseline.json`](../baseline.json) shows the
  editor settings. The change has no finding for the re-audit to confirm, so say so in the pull request, under
  "What changed".
- The spelling step (Steps 8) has no finding to run on either. It runs whenever this playbook runs, after the
  four tools. Its commits have no finding for the re-audit to confirm; say so in the pull request too.

## Inputs to ask

1. **Detect first.** Read build plugins, `devDependencies`, config files (`.prettierrc*`, `eslint.config.*`,
   `.eslintrc*`, `biome.json`, `tsconfig.json`, `.editorconfig`, `config/pmd/`, `config/checkstyle/`), the
   style document (`CONVENTIONS.md`, `CONTRIBUTING.md`) and existing CI scan scripts. **A tool the repository
   already has is used, at the version it has.** Upgrading it is not T1 work; offer it only as a separate
   owner choice.
2. **Offer only when nothing exists.** Two to four current options, pros and cons, a recommendation, from the
   tables below, plus none. The owner decides; record it with `progress.py pref set`. A one-off pick from an
   earlier step is offered first. A blanket go-ahead picks no tool; see
   [When a needed tool is missing](../tool-choice.md#when-a-needed-tool-is-missing).
3. **Style.** When a style document fixes indentation, line endings or width, the formatter MUST honour it.
   Changing the style document instead is the owner's alternative, never the default. It changes an owner line,
   so it is made only with the owner's explicit yes for that line. Show the diff of the line, and keep its old text
   in the item's note (Inputs 6).
4. **Adoption mode** for a tool that fails on today's code: ratchet (changed files only) inside `check`, plus a
   report-only full run in CI; or, with the owner's agreement only, the strict full run inside `check`.
   A mass reformat or mass auto-fix is never the default; if the owner wants one, it is its own pull request
   with a `.git-blame-ignore-revs` entry.
5. **Spelling check** (`spell.check`). Ask one
   [decision request](../../audit/prompts/talking-to-the-user.md#decision-requests). May a spelling check run
   locally and block the merge in CI? Detect first. A spell checker the repository already runs stays, at its
   version. Look for a cspell, codespell or typos config, or a `spell` command. Show the misspellings it finds
   today.
   - a. **Check (default).** Record `spell.check=typos`, or the name of the checker the repository has. The check
     starts from a measured baseline. Today's misspellings are counted as debt, and one fails the check only
     when a change touches its file (Steps 8).
   - b. **Skip.** Only when the owner asks for it. Record `spell.check=skip`, with the owner's words as the reason.
     Add no check.

   Record the answer with `pref set spell.check`.
6. **The style document** (`file.<path>`, such as `file.conventions.md`). Ask only when a style document exists.
   It is one item in the batch, as the [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes)
   says:
   - `complete in place`, the default: add a line that names each tool config enforcing the document's rules, when
     it lacks one (Steps 9). Keep every owner line, and copy no tool setting into the document.
   - A value changed to the formatter's (Inputs 3): only with the owner's explicit yes for that line.

   No `create`: a missing style document is written by `adapt-agents-md` (`CONVENTIONS.md`) or
   `establish-docs-contract` (the style guide). A rewrite of the whole document is the owning playbook's item
   ([table](README.md#lines-in-a-file-another-playbook-owns)). Record the answer with `pref set file.<path> <value>`,
   the owner's words as `--reason` and `--by owner`. A refused item is `none`: the document stays as it is. With no
   owner present, `complete in place` runs, no value changes and no answer is recorded.

### Tool currency

Checked 2026-10-30 against GitHub releases, the Gradle plugin portal and the npm registry. Re-check before
offering a tool; drop one with no stable release in the last 12 months
([tool currency](../tool-choice.md#tool-currency)).

| Tool | Latest | Released | Notes |
|---|---|---|---|
| Spotless Gradle plugin `com.diffplug.spotless` | 8.10.4 | 2026-10-08 | JRE 17+, Gradle 8.1+; `ratchetFrom` built in |
| google-java-format | 1.37.0 | 2026-10-01 | 2-space indent, no options |
| palantir-java-format | 2.102.0 | 2026-10-05 | 120 columns, 4 spaces, no tabs |
| Eclipse JDT formatter (Spotless `eclipse()` step) | ships with Spotless | 2026-10-08 | XML profile, tabs and width configurable |
| PMD | 7.29.0 | 2026-10-30 | Gradle core `pmd` plugin; set `toolVersion` to a 7.x release |
| Error Prone (+ `net.ltgt.errorprone` 5.1.1) | 2.51.0 | 2026-10-22 | `javac` plugin |
| Checkstyle | 14.3.0 | 2026-09-27 | Gradle core `checkstyle` plugin |
| SpotBugs (+ Gradle plugin 6.5.13) | 4.10.5 | 2026-10-12 | Bytecode analysis |
| OSV-Scanner | 2.7.0 | 2026-10-12 | Reads `gradle.lockfile`, `gradle/verification-metadata.xml`, `pom.xml`, npm/pnpm/yarn/bun lockfiles; no API key |
| OWASP Dependency-Check Gradle plugin | 13.0.0 | 2026-08-03 | Needs an NVD API key in practice |
| Trivy | 0.76.1 | 2026-10-21 | `trivy fs`; broad scanner |
| Prettier | 3.9.10 | 2026-10-10 | 181 M weekly downloads |
| ESLint | 10.13.0 | 2026-10-16 | 204 M weekly; `.eslintrc*` removed in 10; bulk suppressions file since 9.24 |
| Biome | 2.6.4 | 2026-10-28 | 25 M weekly; formatter and linter in one |
| TypeScript | 7.0.2 | 2026-07-08 | 402 M weekly; a repository keeps its own major |
| typos | 1.51.1 | 2026-10-06 | Spelling in prose and code identifiers, few false positives; a binary on PyPI (`typos`) and the `crate-ci/typos` action; no baseline file |

Dropped: `audit-ci` (7.1.0, last release 2024-07-03, older than 12 months). The typos row comes from this
repository's own pin (`dev/tools/pyproject.toml`), read on 2026-12-03.

## Steps

1. Same worktree and branch as `define-command-surface`: T1 is one branch.
2. Per tool, in this order: formatter, linter, type checker, scan. For each one:
   1. Add the config file (or reuse the existing one) and the dependency, pinned to an exact version. Keep one
      config per concern, for "`EXEC-07` No competing configs for one concern". The pin lives in the manifest.
   2. Point the verb at it (`define-command-surface`). The verb runs the tool by name, never as `name@version`.
      "`EXEC-08` Tool versions visible to dependency automation" reads the verb. A read-only verb never writes:
      no `--fix`, `--write` or `audit fix`, no `tsc` without `--noEmit`, no install. "`CMD-04` Write verbs
      separated from read-only verbs" fails on such a form.
   3. Run the full read-only form once, on the untouched tree, and count the violations. That count is the debt.
   4. If the count is 0, wire the full run into the verb and `check`. If not, wire the ratchet form into the
      verb `check` uses. Record the debt: its count and a review date. Then add the full run to CI as a
      report-only step. It runs a local verb or the tool by name, never a runner target that no local runner
      defines. "`CI-02` Local↔CI parity" and "`CI-03` CI-only steps flagged" read its command. Its job is outside
      the merge gate's `needs`, and its name says report-only. Commit the
      count and the review date in a comment beside the step, in the CI file's own syntax. A later audit reads
      that comment; it cannot see the state file. "`CI-04` CI enforces the same gate as the local check" accepts
      that step.
3. **Formatter (TOOL-01).** `format` writes, `format:check` reads. "`CMD-04` Write verbs separated from read-only
   verbs" reads that split, and the `lint` split of step 4. With debt, `format:check` checks changed
   files only (ratchet against the integration branch). Never run `format` on the whole tree.
4. **Linter (TOOL-02).** `lint` is read-only; the auto-fix form is a separate write verb. Start with a small,
   bug-oriented ruleset rather than every rule; widening it is a later owner choice.
5. **Type checker (TOOL-03).** Use the strictest mode the codebase passes today. Turning strict on in a
   codebase that fails it is ratcheted (per-file or per-folder), not flipped repository-wide with errors.
   On ecosystems with no strict-mode concept (JVM, Go, Rust), the compiler is the type checker and the engine
   reads TOOL-03 as `UNKNOWN` by design; do not invent a config file.
6. **Scan (TOOL-04).** `security` runs a dependency-vulnerability scan with a fixed severity threshold. It is the
   dependency gate only: secrets scanning (gitleaks and the like) stays in T3 and T4 hooks, not in `security`.
   Reuse a scan command the repository already runs in CI rather than adding a second scanner.
   Then run the verb in CI as its own job, beside the `check` job. "`CI-02` Local↔CI parity" maps that job to the
   verb. TOOL-04 reads `PARTIAL` when only one of the
   two runs the scan. Use the stack profile's CI idiom line. The job may need the network; keep it out of `check`.
   A scan that is red on day one gets a report-only job outside the merge gate's `needs`, named report-only. A
   comment beside the step holds its count and review date, as CI-04 accepts. On GitHub Actions use
   `continue-on-error: true`; on GitLab CI use `allow_failure: true`. Dependabot and Renovate never count as the scan.
7. **Editor settings (baseline item `baseline.editorconfig`).** Set the item `in_progress` and run its own command
   first. When the root `.editorconfig` exists, end the item `done` with no commit. Never overwrite, reorder or
   extend an existing `.editorconfig`; name a value that disagrees with the formatter to the owner.
   1. Read the formatter's own settings from the config that step 3 kept or added. Take the indent style, indent
      size, line length and line ending. A key the config does not set takes the tool's documented default.
      Examples: Biome `indentStyle`, `indentWidth`, `lineWidth`, `lineEnding`; Prettier `useTabs`, `tabWidth`,
      `printWidth`, `endOfLine`; palantir-java-format 4 spaces and 120 columns.
   2. Write the root `.editorconfig`: `root = true`, then one `[*]` section. It holds `charset = utf-8`,
      `end_of_line`, `indent_style`, `indent_size`, `max_line_length`, `insert_final_newline = true` and
      `trim_trailing_whitespace = true`. Add a comment that names the formatter config the values follow.
   3. Write every value, defaults included. A formatter that also reads `.editorconfig` (Prettier does) then
      formats exactly as before. When components use different formatters, give each its own section by file
      glob, such as `[*.java]`.
   4. Add a section only where a file type needs other values: `[Makefile]` with `indent_style = tab`, and `[*.md]`
      with `trim_trailing_whitespace = false`. Add `max_line_length = off` to `[*.md]` when the formatter skips
      Markdown.
   5. A style document that fixes a value wins over a default (Inputs 3). When it disagrees with the formatter
      config, stop and ask the owner; change neither.
   6. Run `format:check` again. It must give the same result as before the commit.

   The greenfield [`.editorconfig`](../../greenfield/templates/.editorconfig) template follows its `biome.json` the
   same way. With no formatter config, and none added in this run, the item does not apply.
8. **Spelling check (default: `spell.check=typos`, Inputs 5).** It runs after the four tools. With
   `spell.check=skip`, add nothing.
   1. Keep a spell checker the repository already runs, with its config and its version. Otherwise pin typos
      exactly, in the manifest that holds the other dev tools, such as a Python tools group (`typos==<version>`).
      With no such manifest, the action tag of item 6 is the pin. Never write a version in the runner file:
      "`EXEC-08` Tool versions visible to dependency automation" reads it.
   2. Write the config, `_typos.toml` at the root. Its `[files] extend-exclude` lists data that is not prose:
      lockfiles, a generated changelog, fixtures and vendored text. Its `[default.extend-words]` holds only a
      project term or a code token, each with a comment that says why. Start from the greenfield
      [`_typos.toml`](../../greenfield/templates/_typos.toml).
   3. Add a `spell` command that only reads. Add a separate write command, `spell:fix` or `spell-fix`, with
      `--write-changes`. "`CMD-04` Write verbs separated from read-only verbs" reads that split.
   4. Run `spell` once on the untouched tree and count the misspellings. That count is the baseline. Show each
      one to the owner.
   5. With a count of 0, `spell` checks the whole tree. With some, the owner may fix them in a commit of their
      own, with `spell:fix` and a reviewed diff. What stays is debt. With debt, `spell` checks only the files a
      change adds or edits. It passes their list to typos with `--file-list -`. The list comes from the script of
      row 3 or from `git diff --name-only --diff-filter=ACMR origin/<branch>...HEAD`. Record the count and a
      review date: `--debt "what=misspellings,count=N"`.
   6. Run the check in CI as a blocking step in a job the merge gate's `needs` lists, with no
      `continue-on-error`. Call `spell` on one `run:` line, with the pinned tool set up as the other jobs set up
      theirs. Where no manifest holds the pin, the step uses the `crate-ci/typos` action at an exact tag, with
      the same config. That is a third-party action: name it to the owner first. Run the job on every pull
      request, docs-only ones too, because most misspellings are in prose.
   7. With debt, also run the full check in CI as a report-only step, as step 2 says. It stays outside the gate's
      `needs`, and its name says report-only. A comment beside it holds the count and the review date.

   The greenfield scaffold does the same. It has `_typos.toml`, the `spell` and `spell:fix` scripts, and a
   `spell` job that the CI Gate needs. That job runs the action at an exact tag.
9. **Style document (default: `complete in place`, Inputs 6).** It runs after the tools are settled, only when a
   style document exists. With `file.<path>=none`, add nothing.
   1. Read the document. Find each rule a tool config now enforces: formatting, lint rules, the type-check mode,
      the editor settings, spelling.
   2. The document may not yet say which config enforces them. Then add one line for each config. Use the form of
      the greenfield [`CONVENTIONS.md`](../../greenfield/templates/CONVENTIONS.md) opening: the config's path, as
      a link, and what it sets. Put the lines where the document's own sections put tooling, or at its top.
   3. Keep every owner line, the rules a tool now enforces included. Moving such a rule out of the document is a
      rewrite: the owning playbook offers it.
   4. Write each added line as one short sentence, so "`DOC-05` Docs are readable" finds no long one. A config
      name in the conventions file also counts for "`AGT-13` Coding conventions written". A vendor file whose
      lines only point to `AGENTS.md` is not a style document: add nothing to it. A line there competes with
      `AGENTS.md`, and "`AGT-08` No competing instruction files, and the reach matrix is stated" reads it.
   5. The owner may change a value to the formatter's (Inputs 3). That change is its own commit. Make it only on
      the owner's yes for that line, and put its old text in the item's note. The commit changes that value and no
      other word of the line.

### Java (Gradle)

Profile: [`stacks/java.md`](../../audit/stacks/java.md#tooling-options).

| Concern | Options | Recommend |
|---|---|---|
| Formatter | Spotless + Eclipse JDT profile (tabs, any width); Spotless + palantir-java-format (120 columns, spaces); Spotless + google-java-format (2 spaces, no config); change the style document | Eclipse JDT when a style document requires tabs or a custom width; palantir or google when there is no style document |
| Linter | PMD (own `pmdMain`/`pmdTest` tasks, ruleset file); Error Prone (compiler plugin, very few false positives, runs inside `javac`); Checkstyle (style; overlaps a formatter); SpotBugs (bytecode, slower) | PMD first: a standalone read-only `lint` task that can be baselined. Error Prone as the alternative. Checkstyle only when no formatter enforces layout |
| Type check | `compileJava compileTestJava` | This; `-Xlint:all -Werror` later, by owner choice |
| Scan | OSV-Scanner on `gradle.lockfile`; OWASP Dependency-Check (NVD key); Trivy fs; GitHub dependency review (pull requests only) | OSV-Scanner once dependency locking exists (T2); keep an existing OWASP plugin only if the owner has a working NVD key |

- Spotless: `spotless { ratchetFrom 'origin/<integration branch>' }` makes `spotlessCheck` and `spotlessApply`
  touch only files changed since that ref. `formatCheck` depends on `spotlessCheck`, `format` on
  `spotlessApply`. CI needs the integration branch fetched (no shallow clone, or fetch the ref first), or
  `ratchetFrom` fails with "No such reference". Every CI job that has its own checkout and runs the build
  (a code-scanning job included, not only the main build job) needs `fetch-depth: 0`. The full report-only
  run uses a property that disables the ratchet (for example `-PspotlessFull`), read in the build file.
- Eclipse JDT profile: export or write a formatter XML under `config/` that encodes the style document (tabs,
  line endings, width, brace placement), and point `java { eclipse().configFile(...) }` at it.
- PMD: `pmd { toolVersion = '<7.x>'; ruleSetFiles = files('config/pmd/ruleset.xml'); ruleSets = [] }`.
  `lint` depends on `pmdMain` and `pmdTest`. PMD has no baseline file: the ratchet is the ruleset's
  `<exclude-pattern>` list naming each file that has violations today. New files are checked in full; the list
  only shrinks. Applying `pmd` adds `pmdMain` to lifecycle `check`, so the exclude list (or, only by owner
  choice, `ignoreFailures = true` as report-only) must be in place in the same commit.
- `security` depends on the scanner's task or an `Exec` task running `osv-scanner scan -L gradle.lockfile`.

### TypeScript and Node

Profile: [`stacks/typescript-node.md`](../../audit/stacks/typescript-node.md#tooling-options).

| Concern | Options | Recommend |
|---|---|---|
| Formatter | Prettier; Biome (formatter and linter in one) | Prettier when ESLint stays; Biome only for a new component with no ESLint plugins in use |
| Linter | ESLint (flat config from 9, required from 10); Biome lint | Keep the ESLint the repository has, at its version |
| Type check | `tsc --noEmit` with `strict: true` | This; ratchet strict per folder when today's code fails it |
| Scan | `npm audit --omit=dev --audit-level=high` (built in); OSV-Scanner on the lockfile | `npm audit`, or the exact command the repository's CI scan already runs |

- `format:check` = `prettier --check .` when the tree is clean today, else the same on changed files only
  (`git diff --name-only --diff-filter=ACMR origin/<branch>...HEAD`).
- `lint` = `eslint <paths>` without `--fix`. With debt: on ESLint 9.24 or newer the owner may choose a committed
  `eslint-suppressions.json` (`--suppress-all`, without `--fix`) as the baseline; on older ESLint, lint changed
  files with `--max-warnings=0` in `check`, and run the full lint report-only in CI.
- `typecheck` = `tsc --noEmit -p <config>`. A NestJS scaffold has `strict` off (see the
  [NestJS section](../../audit/stacks/typescript-node.md#nestjs)); count the errors `strict: true` gives before
  proposing the flip, and ratchet if there are any.
- Strict ratchet (TypeScript): `strict: true` does not override an option the base config sets explicitly to
  `false`, so a second config (`tsconfig.strict.json`, extends the base) must set each of those flags to
  `true` itself, or it measures a weaker check than it claims. `tsc` reports errors in imported files, so an
  include list of "clean files" cannot isolate them: include the whole source, run `tsc`, and fail only on
  errors in files absent from a committed debt list (a small script; the list only shrinks, new files are strict
  at once). Count debt with the final config, not with a `--strict` command-line run.
- Changed-files ratchets (`format:check`, `lint`) on a per-app layout: a small script prints the files changed
  since the merge-base with `origin/<branch>` (committed, uncommitted and untracked), the verbs call it, and it
  fails with a clear message when the ref is missing. A writer verb (`format`) that only touches changed files
  keeps `format.mass_reformat=no` safe; a whole-tree writer gets a separate name (`format:all`) and the
  instruction file says it needs the owner's approval.
- A component with no formatter (for example a Create React App component, which bundles only ESLint) gets the
  formatter the other component uses, pinned exact, with the same config; the lockfile diff must be the new
  package only (check `git diff --stat` after `npm install --save-exact`).
- `npm audit` as the `security` verb is red on most real repositories: the item is `partial` (verb exists, debt
  recorded as counts per severity and a review date), never `done`, and the verb stays out of `check`.
- A Create React App component may already be TypeScript and strict: read its `tsconfig.json` before treating
  TOOL-03 as open for it.
- The greenfield [`biome.json`](../../greenfield/templates/biome.json) and
  [`tsconfig.json`](../../greenfield/templates/tsconfig.json) templates are references, never
  copied.

## Commits

The rows follow step 2, one tool at a time: formatter, linter, type checker, scan. A tool the repository already
has skips its dependency row, and its config row when the config stays as it is. Row 19, the `.editorconfig` of
step 7, comes after the four tools, because it reads the formatter config of the rows before it. Rows 20 to 23,
the spelling check of step 8, come after it; a spell checker the repository already runs skips rows 20 and 21. Rows
24 and 25, the style document of step 9, come last.

| # | Commit | Checks | Kind |
|---|---|---|---|
| 1 | Formatter dependency, pinned exact, with its lockfile change | `TOOL-01` | bulk |
| 2 | Formatter config file | `TOOL-01` | config |
| 3 | Changed-files script for the ratchets (only on a per-app Node layout with debt) | `TOOL-01`, `TOOL-02` | hand |
| 4 | `format` and `format:check` run the formatter, in ratchet form with debt | `TOOL-01` | wiring |
| 5 | Report-only full `format:check` in CI (only with debt) | `TOOL-01` | wiring |
| 6 | Linter dependency, pinned exact, with its lockfile change | `TOOL-02` | bulk |
| 7 | Linter config: the ruleset, with the PMD exclude list when there is debt | `TOOL-02` | config |
| 8 | ESLint suppressions file (only when the owner chose it as the baseline) | - | bulk |
| 9 | `lint` runs the linter read-only, in ratchet form with debt | `TOOL-02` | wiring |
| 10 | Report-only full lint in CI (only with debt) | `TOOL-02` | wiring |
| 11 | Type-check config in its strictest passing mode (not on the JVM) | `TOOL-03` | config |
| 12 | Strict ratchet script (only with type errors under strict) | `TOOL-03` | hand |
| 13 | Strict debt list (only with type errors under strict) | `TOOL-03` | bulk |
| 14 | `typecheck` runs the type checker, in ratchet form with debt | `TOOL-03` | wiring |
| 15 | Report-only full type check in CI (only with debt) | `TOOL-03` | wiring |
| 16 | Scanner dependency, pinned exact (only for a scanner that is not built in) | `TOOL-04` | bulk |
| 17 | `security` runs the scan with its threshold | `TOOL-04` | wiring |
| 18 | CI job runs `security`, report-only when the scan is red today | `TOOL-04` | wiring |
| 19 | `.editorconfig` with the formatter's indent, line length and line ending (default: `baseline.editorconfig`; none when the file exists) | - | config |
| 20 | Spell checker pin, exact, in the dev-tools manifest, with its lockfile change (default: `spell.check=typos`; none when the pin is the CI action tag) | - | bulk |
| 21 | `_typos.toml`: the excluded data paths and the word list of project terms (same condition as 20) | - | config |
| 22 | `spell` runs the spell checker read-only, on changed files only with debt, and a separate `spell:fix` writes (not with `spell.check=skip`) | - | wiring |
| 23 | Spelling CI step: blocking, in the merge gate's `needs`; with debt, a report-only full run with its count and review date beside it (not with `spell.check=skip`) | - | wiring |
| 24 | Style document: a line naming each tool config that enforces its rules, added in place, every owner line kept (default: `file.<path>=complete`; only when a style document exists and lacks the lines) | - | hand |
| 25 | A style document value set to the formatter's (only on the owner's yes for that line, Inputs 3; its old text in the item's note) | - | hand |

On Gradle a plugin is one line in `build.gradle`, with no lockfile. So the plugin and its config are one
`config` commit (rows 1 and 2, rows 6 and 7). PMD's exclude list lands in that same commit, because applying `pmd` adds
`pmdMain` to `check`.

## Continue on error

| Debt | How it is counted | How it cannot grow |
|---|---|---|
| Unformatted files | Files the full `format:check` lists | Ratchet on changed files in `check`; full run report-only in CI |
| Lint violations | Violations of the adopted ruleset, full run | Ratchet (changed files, or the exclude or suppressions file); full run report-only in CI |
| Type errors under strict | Errors of the strict run | Strict on for clean folders or files; the rest listed, the list only shrinks |
| Known vulnerabilities | Findings at or above the threshold | `security` fails on new ones; existing ones listed with an owner review date, not suppressed silently |
| Misspellings | Hits of the full `spell` run on the untouched tree | `spell` checks changed files in the blocking CI step; full run report-only in CI; no word added to the list to hide one |

Record each count on its item (`--debt what=...,count=N[,baseline=FILE]`), with the review date in `--note`, and
set the item `partial`. T5 (`add-baselines-and-ratchet`) hardens the ratchets and tracks the counts down.

## Verification

| Check | Command or file | Expected |
|---|---|---|
| TOOL-01 | The config file; run `format:check` on the untouched branch | Config present, `format` and `format:check` resolve, `format:check` exits 0 (ratchet) |
| TOOL-02 | The config file; run `lint` | Config present, `lint` resolves, read-only (`git status` clean), exits 0 under the ratchet |
| TOOL-03 | The type-check config; run `typecheck` | Strict flag on where the codebase allows; `typecheck` exits 0. JVM: compile passes; the engine's `UNKNOWN` is expected |
| TOOL-04 | Run `security`; read the CI workflow | Runs the scanner with its threshold and exits as the scanner says; a CI job runs the same verb; a `blocked` item names the theme it waits for |
| Editor settings | The item's own command in [`baseline.json`](../baseline.json); read the formatter config; run `format:check` | The `[*]` section's indent style, indent size, line length and line ending equal the formatter's; `format:check` gives the same result as before. An existing `.editorconfig` is unchanged (`git diff` shows no line of it) |
| Spelling | Run `spell`; add a misspelling on a scratch branch and run it again; read the CI step and the merge gate's `needs` | Default, `spell.check=typos`: exit 0 on the branch, non-zero with the scratch misspelling. The step has no `continue-on-error`, and its job is in the gate's `needs`. The version is written in a manifest or the action tag only. Each word-list entry is a project term with its reason. With `skip`: no check, and the owner's reason in the preference |
| Style document | `git diff <base> -- <the style document>` | Default, `complete`: only added lines, each naming a tool config that exists, and no tool setting copied in. A changed value only where the owner said yes for that line, with its old text in the item's note. With `none`: no diff |

[Stage 4](../SKILL.md#stage-4-close-the-theme), step 1 re-runs the engine; explain each remaining TOOL non-`PASS` with
the evidence above.

## Rollback

Revert the commits newest first, one tool at a time: scan, type checker, linter, formatter. Within a tool that is
the CI step, the verb wiring, the debt list or suppressions file, the ratchet script, the config, then the
dependency. To drop one tool alone, revert only its rows; keep the changed-files script (row 3) while the other
ratchet still calls it. Row 19, the `.editorconfig`, reverts alone. The spelling check reverts newest first: the
CI step (row 23), the `spell` command (row 22), the config (row 21), then the pin (row 20). Rows 24 and 25, the
style document's lines, each revert alone. Nothing outside those files changes.

## Do-not-do

- No mass reformat and no mass auto-fix of the tree, unless the owner chooses it (then its own pull request).
- No rule turned off and no blanket suppression to get green; a baseline file is recorded as debt.
- No dependency upgrade of an existing tool as part of T1.
- No tool the owner did not approve, and no version range: pin exact versions.
- No secrets scanner inside `security`; no placeholder `security` verb.
- Do not put a failing strict check inside `check` without the owner's recorded agreement.
- Do not overwrite, reorder or extend an existing `.editorconfig`, and do not write one value that differs from
  the formatter's.
- Do not add a misspelling to the spell checker's word list to get green. Do not run `spell:fix` on the whole
  tree without the owner's yes.
- Do not rewrite the style document, delete an owner line in it, or change one of its values without the owner's
  explicit yes for that line. Do not copy a tool's settings into it.

## State updates

Beyond the shared lines in [Stage 3](../SKILL.md#stage-3-apply) (`in_progress`, the theme rows) and
[Stage 4](../SKILL.md#stage-4-close-the-theme) (the ending):

```bash
python3 implement/tools/progress.py pref set lint.java pmd --reason "<owner's words>" --by owner \
  --workspace <workspace> --phase <phase>
python3 implement/tools/progress.py set-status F-nnn partial --workspace <workspace> --phase <phase> \
  --commit <sha> --debt "what=PMD violations,count=<N>,baseline=config/pmd/ruleset.xml" \
  --verification-command "./gradlew lint" --verification-result "exit 0 under the exclude list"
python3 implement/tools/progress.py set-status F-nnn blocked --workspace <workspace> --phase <phase> \
  --reason "needs T2 lockfile"
python3 implement/tools/progress.py pref set spell.check <typos|skip> --reason "<owner's words>" --by owner \
  --workspace <workspace> --phase <phase>
# The baseline item of step 7; the tool records its own command from baseline.json:
python3 implement/tools/progress.py set-status baseline.editorconfig done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-result "indent, line length and line ending match <formatter config>"
# The answer for the style document (Inputs 6):
python3 implement/tools/progress.py pref set file.conventions.md complete --workspace <workspace> --phase <phase> \
  --reason "<the owner's words>" --by owner
```
