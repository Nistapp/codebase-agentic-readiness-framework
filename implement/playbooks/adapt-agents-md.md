# Playbook: `adapt-agents-md`

> Theme T7 (`AGENTS.md` and governance). Follows the anatomy in [`README.md`](README.md). Written in IR10.1;
> applied and corrected on a Gradle repository (IR10.2) and a multi-component Node repository (IR10.3). Its sibling
> [`add-deny-rules`](add-deny-rules.md) owns the prohibitions section; this playbook owns the rest of the file.

## Goal

The canonical instruction file states this repository's own facts, and only those: the seven verbs as the team runs
them, a single-test command, where documentation lives, when docs change with code, which paths are boundaries,
what an agent may do with branches and releases, which harnesses read the file, and nothing an agent could infer
from the code. Every line is true against the repository, and the file stays within the 400-line budget.

**The rule this playbook enforces: the playbook drafts, the owner edits.** `AGENTS.md` is the owner's voice. Each
finding gets the smallest diff that closes it, proposed and reviewed one at a time. The root `AGENTS.md`, the
conventions file and the long-form communication rules file follow the
[rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes) (Inputs 13). An existing file is
completed in place by default. It is rewritten only when the owner accepts the whole diff (Step 17). When no
instruction file exists, the playbook creates a bare skeleton first and fills it one section, one commit at a time
([details](#no-instruction-file-yet)).

## Checks resolved

| Check | Rubric | What this playbook does for it |
|---|---|---|
| AGT-01 | [02-agent-governance.md](../../audit/checks/02-agent-governance.md#agt-01--instruction-file-present-canonical-and-non-trivial) | Verification: a canonical root `AGENTS.md`, correctly cased, no stub markers, no override file. Creates the file from the greenfield skeleton when none exists |
| AGT-02 | [02-agent-governance.md](../../audit/checks/02-agent-governance.md#agt-02--component-coverage-by-instruction-files) | Verification; a component `AGENTS.md` by default for each component whose stack, command surface or boundary differs from the root, built from facts; an existing component file completed in place; the state records each other component's choice (Step 10) |
| AGT-03 | [02-agent-governance.md](../../audit/checks/02-agent-governance.md#agt-03--documentation-contract-named) | One line each for `docs/`, `docs/STYLE_GUIDE.md` and the scratch directory |
| AGT-04 | [02-agent-governance.md](../../audit/checks/02-agent-governance.md#agt-04--definition-of-done-stated) | One definition-of-done sentence tying documentation triggers to the same change set |
| AGT-05 | [02-agent-governance.md](../../audit/checks/02-agent-governance.md#agt-05--seven-verbs-named) | The seven verbs named as whole tokens, in the runner's own spelling, annotated with inline comments |
| AGT-06 | [02-agent-governance.md](../../audit/checks/02-agent-governance.md#agt-06--architectural-boundaries-declared) | Two or more boundary rules, each naming a path that exists |
| AGT-08 | [02-agent-governance.md](../../audit/checks/02-agent-governance.md#agt-08--no-competing-instruction-files-and-the-reach-matrix-is-stated) | The "This file is read by ..." line; vendor pointer files kept and reconciled, never deleted unasked |
| AGT-09 | [02-agent-governance.md](../../audit/checks/02-agent-governance.md#agt-09--branch-and-release-boundary-declared) | One release-boundary sentence built from the state and the repository |
| AGT-10 | [02-agent-governance.md](../../audit/checks/02-agent-governance.md#agt-10--instruction-indirection-resolved) | A "read X first" deferral becomes an ordinary link, with the must-always rules moved into `AGENTS.md` |
| AGT-11 | [02-agent-governance.md](../../audit/checks/02-agent-governance.md#agt-11--instructions-are-specific-and-not-inferable) | Generic text moves to `docs/`; contradicted rules become target state with the exception count; stale lines corrected |
| AGT-12 | [02-agent-governance-2.md](../../audit/checks/02-agent-governance-2.md#agt-12--communication-rules-stated) | A "How to write for people" section that names the six elements: the reader, a status or done report, what was not done, evidence labels, the decision request and the default. Trigger: a confirmed finding, or the baseline item `baseline.comm-rules`, applied by default (Preconditions) |
| AGT-13 | [02-agent-governance-2.md](../../audit/checks/02-agent-governance-2.md#agt-13--coding-conventions-written) | Writes `CONVENTIONS.md` from the greenfield template when no conventions exist; at `PARTIAL`, suggests the missing items and adds the ones the owner accepts. Trigger: a confirmed finding |
| EXEC-06 | [09-execution-determinism.md](../../audit/checks/09-execution-determinism.md#exec-06--documented-commands-resolve) | Every fenced command in `AGENTS.md` resolves; the one command a finding names is fixed inline |
| TST-04 | [10-tests.md](../../audit/checks/10-tests.md#tst-04--fast-path-documented) | Verification only, when T5 wrote the fenced single-test line; written here when the item sits in T7 |

AGT-07 and the `CON` checks are [`add-deny-rules`](add-deny-rules.md)'s. The rubric that governs the whole family
(score non-inferable content, the overview is never scored, the 400-line budget) is the
[A14 rubric](../../audit/checks/02-agent-governance.md#the-a14-rubric-r-16-score-content-not-presence); read it once
before the first diff.

## Preconditions

- The shared procedure in `SKILL.md` applies: [Stage 3](../SKILL.md#stage-3-apply) (state read first, drift first,
  worktree, one item at a time) and [Stage 4](../SKILL.md#stage-4-close-the-theme) (engine re-check, gate, ending).
- A finding the owner rejected at triage (for example an AGT-08 finding on a `CLAUDE.md` import stub) is never
  re-proposed, not even as a side effect of another diff.
- **T1 to T6 done or `partial`.** This theme writes what the earlier themes made true: the verbs (T1), the pinned
  environment and the lock regeneration line (T2), the secrets rules (T3), the hooks and CI (T4), the baselines and
  the single-test line (T5), the docs home, style guide and decision log (T6). A fact an earlier theme has not made
  true is not written as if it were; it stays a finding for that theme.
- **Drift** ([Stage 3](../SKILL.md#stage-3-apply), step 2) matters most here: earlier themes edit `AGENTS.md` (T1 the
  verbs, T5 the fenced test line, T6 the docs line), so a T7 finding is often stale. Verbs a finding calls "not named"
  may now be named; a line it calls stale may already be fixed; a count such as "rule contradicted in five services" is
  re-measured.
- Preferences this playbook reads, when present:

| Key | Effect |
|---|---|
| `agents_md.pointer_section` | Where the docs line already sits; keep it there |
| `agents_md.stubs` | `keep` (default) or `delete-asked`: what happens to a vendor pointer file (Inputs 3) |
| `agents_md.deferral` | `inline` (default) or `harness-config`: how a deferral to a second rules file is resolved (Inputs 4) |
| `agents_md.generic_text` | `move-to-docs` (default) or `delete`, per section if the owner chose per section (Inputs 5) |
| `agents_md.contradicted_rules` | `target-state` (default) or `describe-code` (Inputs 5) |
| `baseline.comm-rules` | `apply` (default, asked once in the triage baseline block): Step 11 writes the "How to write for people" section and the long-form file, also with no `AGT-12` finding. `skip` only when the owner opts out. With no finding, the item's own command in [`baseline.json`](../baseline.json) proves it ([Work a baseline item](../state.md#work-a-baseline-item)) |
| `agents_md.reader` | The reader persona the owner confirmed for the AGT-12 section (Inputs 7) |
| `agents_md.comm_long_form` | `yes` (default, never asked): write the long-form communication rules file. `no` only when the owner asks to leave it out (Inputs 7) |
| `docs.language` | The language the docs are written in; `en` (default) or another (Inputs 7) |
| `agents_md.release_tags` | What an agent may do with tags and releases; feeds the AGT-09 sentence (Inputs 6) |
| `ci.pr_by_agent` | Whether the AGT-09 sentence allows pushing a branch and opening a pull request ([ADR 0003](../docs/architecture/adrs/0003-push-and-pr-policy.md)) |
| `docs.agents_line` | T6 already wrote the docs line; AGT-03 then only verifies it |
| `layout.command_runner` | `per-app`: verbs are listed per app, not at the root |
| `format.mass_reformat` | `no` (usual): never reflow or reformat the file to make it shorter |
| `agents_md.create` | `yes` or `no`: create `AGENTS.md` when no instruction file exists (Inputs 9). Asked in Stage 1, because earlier themes write to the file |
| `agents_md.numbering` | `keep` (default for an existing file): its numbering stays. `nested` (a created file, or an existing one by opt-in): Steps 13 and 15 |
| `agents_md.conventions` | `create` (default): write or complete the conventions. `skip`: leave them as they are (Inputs 11, Step 16) |
| `agents_md.components` | `write` (default, never asked): Step 10 writes a component `AGENTS.md` for each component that differs from the root, and completes an existing one in place. `skip` only when the owner asks to leave component files out (Inputs 12) |
| `file.<component>.agents.md` | The owner's answer for one component file: `create`, `complete` (default for an existing file), `rewrite` or `none` (Inputs 12, [state contract](../state.md#files-a-playbook-writes)) |
| `file.agents.md` | The owner's answer for the root `AGENTS.md`: `complete` (default for an existing file) or `rewrite` (Inputs 13, Step 17). A missing file is `agents_md.create` (Inputs 9) |
| `file.conventions.md` | The owner's answer for the conventions file: `create` (default when none exists), `complete` (default for an existing file), `rewrite` or `none` (Inputs 11 and 13). Another name gives another key: `CODE_STYLE.md` is `file.code_style.md` |
| `file.docs.communication_rules.md` | The owner's answer for the long-form communication rules file: `create` (default when none exists), `complete` (default for an existing file) or `rewrite` (Inputs 7 and 13). Another name or folder gives another key |

## Inputs to ask

No tool is installed by this playbook: the instruction file is plain Markdown and the checks are read by the audit
engine. The questions are about text. Ask them per finding or baseline item, before the diff for that item.

1. **Order of the diffs.** Default order, smallest risk first: AGT-05 and EXEC-06 (commands), TST-04 (verify),
   AGT-03, AGT-04, AGT-06, AGT-09, AGT-08, AGT-10, AGT-11, AGT-12, AGT-13. The owner may reorder or skip any; a skip
   goes through `progress.py skip` by the owner.
2. **Boundary rules (AGT-06).** Propose two or three rules from the code index (which directory may import which,
   which layer owns persistence, which folder is generated or vendored). The owner picks; never invent a boundary
   the code does not show. If the code index shows no boundary, ask the owner for one or record the item `partial`
   (see Continue on error).
   With no code index, a `grep` over the import lines can stand in for it to check a layer rule (which directory
   imports which); say which one you used.
3. **Vendor pointer files (AGT-08, the "ask about stub files" rule).** Default `keep`:
   - A vendor file whose content is only an import or a pointer at `AGENTS.md` (`@AGENTS.md`, "See AGENTS.md")
     stays. It is what gives that harness its reach (Claude Code loads `CLAUDE.md`, not `AGENTS.md`). Add the reach
     line to `AGENTS.md` (Steps 7). Ask before deleting anything; deletion is the owner's choice
     (`agents_md.stubs=delete-asked`) and loses that harness's reach.
   - A vendor file that carries extra rules beside the pointer: offer to move those rules into `AGENTS.md` (move,
     not copy) and ask whether the vendor file then becomes the one-line pointer. Move a line that names
     `STYLE_GUIDE.md` as well: "`DOC-02` docs/STYLE_GUIDE.md exists" reads that name in `AGENTS.md`. A rule that
     only makes sense for that harness (a tool preference, a harness setting) may stay there; say so in the pull
     request, under
     "What changed".
   - A vendor file with independent rules and no pointer (a true competitor): reconcile its rules into `AGENTS.md`
     and offer the one-line pointer. Never delete it unasked.
4. **A second rules file the instruction file defers to (AGT-10).** Default `inline`: move the rules that must
   always apply (formatting, naming, branch and commit rules not already in `AGENTS.md`) into `AGENTS.md` within the
   budget, and turn the "read X first" line into an ordinary reference link ("Conventions for people: `X`"). The
   second file stays as human reference. Option `harness-config` (name the file in each harness's configuration) is
   offered **only** when the repository already has those harness files; never create a harness file for it.
   Merging the second file wholesale breaks the budget and is not offered.
5. **Generic and contradicted text (AGT-11).** Defaults:
   - Generic text (persona and role-play prompts, general maxims, restated tool defaults) moves to a page under
     `docs/` named in the repository's own convention, with a one-line link from `AGENTS.md`. Nothing the owner
     wrote is lost. Option `delete` is offered per section. A reader persona (who the docs and messages are
     written for, AGT-12) is a communication rule, not a role-play prompt: it stays.
   - A rule the code contradicts becomes **target state**: "New code must X. N existing files do not yet; find them
     with `<command>`." The count is measured, not copied from the finding. Option `describe-code` (reword the rule
     to describe the code as it is) is offered per rule. T7 never edits code to make a rule true.
   - A stale line (a path hint, a claim about ignored or tracked files that no longer holds) is corrected to match
     the repository. When the correct wording depends on an owner decision recorded elsewhere in the state (a file
     tracked on purpose), the line states that decision; it does not change the files.
6. **Release boundary (AGT-09).** Default: one sentence built from facts (Steps 6). The owner reviews the sentence;
   never ask the owner to write it from scratch.
7. **Communication rules (AGT-12).** Two questions, asked together in one numbered block with lettered options
   ([decision requests](../../audit/prompts/talking-to-the-user.md#decision-requests)):
   1. **The reader** (`agents_md.reader`). Draft the persona from the stack profile and the code, for example "a new
      engineer who knows Java and Gradle, but not this repository or its terms". a. the draft (default); b. the
      owner's edit. Never ask the owner to write it from nothing.
   2. **The docs language** (`docs.language`). a. English, `en` (default); b. another language: the owner supplies
      the rules in that language, and the item is `partial` (see Continue on error), because the check reads
      English words.

   The long-form communication rules file is written by default (Steps 11). It is one item of the Inputs 13 batch:
   `create` when the target has none, `complete in place` (the default) or `rewrite (diff attached)` when it has
   one. Leave the file out only when the owner asks for that. Record the request with
   `pref set agents_md.comm_long_form no`, the owner's words as `--reason` and `--by owner` (State updates). The
   style guide then holds the full docs rules ([`establish-docs-contract`](establish-docs-contract.md) Steps 3).
8. **Owner-only values.** None is needed for this playbook. If a step seems to need one (a reviewer name, a
   contact), ask in the order `SKILL.md` Stage 2, step 6 gives (supply it, draft one for review, or skip).
9. **No instruction file yet** (`agents_md.create`). Asked in [Stage 1](../SKILL.md#stage-1-triage), step 5,
   when no instruction file of any kind exists and AGT-01 is a confirmed finding. One question: create `AGENTS.md`
   from the skeleton? a. yes (default); b. no: earlier themes write to `CONTRIBUTING.md`, and the owner skips the
   AGT-01 item. If a vendor file such as `CLAUDE.md` carries real rules, do not create a second file: handle it as
   Inputs 3 says. This question is the root file's `create` item (Inputs 13). An existing root file gets the
   `complete in place` or `rewrite (diff attached)` item instead.
10. **Renumbering an existing file** (`agents_md.numbering`). Ask only when the file exists and the owner raises
    numbering or asks for nested style. One question: a. `keep` (default): the file's numbering stays; b. `nested`:
    Step 15 renumbers it, one top-level section per commit, with an audit before and after each commit. Never renumber
    a file the owner did not opt in for.
11. **Coding conventions (AGT-13)** (`agents_md.conventions`). Ask when `AGT-13` is a confirmed finding. One question,
    with the options that fit the verdict. It is the conventions file's item of the Inputs 13 batch:
    1. No conventions yet (`FAIL`). a. `create`: write `CONVENTIONS.md` from the greenfield template, one section at a
       time (default); b. skip: record the item `skipped`.
    2. Conventions exist at `PARTIAL`. a. `complete in place` (default): list the missing items as suggestions.
       Add each one the owner accepts. b. `rewrite (diff attached)`: the file in the template's five sections, as
       one whole diff (Step 17). c. Leave the conventions as they are: the item is `partial`, with debt.

    The owner confirms every section before it is committed. A stub word (`TBD`, `TODO`) in the conventions goes to the
    owner as a question, never as a guess. With no owner present, only `create` and `complete in place` run.
12. **Component instruction files (AGT-02)** (`agents_md.components`). The key is not asked. The default is `write`.
    Step 10 writes a component `AGENTS.md` for each component whose stack, command surface or boundary differs from
    the root. Each component file follows the
    [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes). So each one is its own item in the
    batch of Inputs 1, with the facts behind it:
    - `create`: the component differs and has no `AGENTS.md` (Step 10, sub-step 5);
    - `complete in place`, the default for an existing file: add the facts it lacks, keep every owner line
      (sub-step 6);
    - `rewrite (diff attached)`: a fuller rewrite of an existing file, shown as one whole diff (sub-step 6).

    Record each answer with `pref set file.<component>.agents.md <value>` (State updates). Give the owner's words as
    `--reason`, and `--by owner`. With no owner present, only `create` and `complete in place` run. The owner can opt
    out of all component files, or of one. Record an opt-out of all with `pref set agents_md.components skip`, the
    owner's words and `--by owner`. An opt-out of one component is the value `none` for its file, with the owner's
    words in the item's note.
13. **The root file, the conventions and the communication rules** (`file.<path>`). Each of these files follows the
    [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes). Ask one item for each one the theme
    writes, in the batch of Inputs 1, before its first diff:

    | File | `create` (missing) | `complete in place` (existing, the default) | `rewrite (diff attached)` (existing) |
    |---|---|---|---|
    | Root `AGENTS.md` | The skeleton (Inputs 9) | The finding diffs of Steps 2 to 11 and 16 | The file in the six sections of the greenfield template (Step 17) |
    | The conventions file | `CONVENTIONS.md` from the template (Inputs 11, Step 16 a) | The missing items the owner accepts (Step 16 c) | The file in the template's five sections (Step 17) |
    | The communication rules file | The rendered file (Steps 11) | The rules it lacks, word for word from the rendered file (Steps 11) | The rendered file in place of the old one (Step 17) |

    Attach the whole diff of a rewrite to its item. Record each answer with `pref set file.<path> <value>`, the
    owner's words as `--reason` and `--by owner`. The key comes from the file's path, as the
    [state contract](../state.md#files-a-playbook-writes) says: `file.agents.md`, `file.conventions.md` and
    `file.docs.communication_rules.md` by default. With no owner present, only `create` and `complete in place` run,
    and no answer is recorded. Note the rewrite you would offer on the item.

## Steps

### Generic

1. **Baseline.** Record: the line count of `AGENTS.md` (and of each per-component file), the
   instruction-shaped files present (the engine's variant table, or list them: `AGENTS.md`, `CLAUDE.md`,
   `GEMINI.md`, `CONVENTIONS.md`, `.cursorrules`, `.cursor/rules/`, `.github/copilot-instructions.md`,
   `.windsurfrules` and similar), the harness configuration files present (`.claude/`, `opencode.json`, `.codex/`,
   `.gemini/`, `.aider.conf.yml`), and the rule lines (non-heading, non-blank, non-table-separator) for AGT-11.
   Re-index with the code index; Steps 4 and 9 need it.
2. **Commands (AGT-05, EXEC-06).** Name each of `format`, `format:check`, `lint`, `typecheck`, `test`, `check`,
   `security` as a whole token in a fenced block, in the runner's own spelling, with an inline `#` comment that names
   the framework verb when the spelling differs. The engine strips the comment before resolving the command
   (EXEC-06) and reads the verb name in it (AGT-05):

   ```bash
   ./gradlew formatCheck            # format:check, read-only
   npm --prefix app run typecheck   # typecheck
   ```

   A verb that does not resolve is T1's ([`define-command-surface`](define-command-surface.md)); do not document a
   verb the runner does not define. For an EXEC-06 finding, fix the one command it names, inline, and re-run the
   engine; do not rewrite the block. Commands that need a precondition (a JDK version, a running stack) say so in
   one line next to the command (`JAVA_HOME` must point at JDK 21); a line T2 deferred to T7 (the pinned runtime, the
   lock regeneration command) is added here if it is missing, verified if it is present.
3. **Single test (TST-04).** If T5 wrote the fenced single-test line, verify it is still fenced and still matches the
   runner. If the item sits in T7, add one: `./gradlew test --tests 'org.example.FooTest'`,
   `npx jest -t '<test name>'` (or a `.test.` or `.spec.` file path),
   `python3 -m unittest tests.test_module -k name`. The framework's own [`AGENTS.md`](../../AGENTS.md#commands)
   is the worked example.
4. **Documentation contract and boundaries (AGT-03, AGT-06).** Three facts, each on its own line: `docs/` is the
   documentation home, `docs/STYLE_GUIDE.md` holds the writing rules, the scratch directory (`artefacts/`) is scratch
   and off-limits as a source of truth. T6 usually wrote the first two in the section `agents_md.pointer_section`
   names (`docs.agents_line`). Keep them there and add only what is missing. If the repository has no scratch
   directory, the third line says where scratch goes, so the rule exists before the folder does. Then add the
   boundary rules the owner picked (Inputs 2), one line each, each naming a path that exists (`test -e <path>`), in
   the section where the file describes its structure.
5. **Definition of done (AGT-04).** One sentence, in the definition-of-done section (create the section only if none
   exists), naming the triggers and the same change set. The framework's own wording is the example:
   "When a change alters a public interface, observable behaviour, the architecture or a decision, update the
   affected documentation and the decision records in the same change set." Name this repository's decision log
   path (`docs/architecture/adrs/`) if T6 created one.
6. **Release boundary (AGT-09).** Build one sentence from facts, never from a template:
   - the branches that exist: the integration branch (from the state or the branch rule already in the file) and
     the default branch (`git symbolic-ref refs/remotes/origin/HEAD`);
     the branch that receives releases comes from the release workflow's trigger (`on.push.branches`), not from the
     default branch: the two can differ, and the old line "default remote branch is `main`" may be the stale one;
   - every branch the declared branch rules protect by name. Read them where the repository keeps them. GitHub
     ruleset files: `.github/rulesets/*.json`, each `conditions.ref_name.include` entry, `refs/heads/` removed. The
     Settings app: the `branches:` list in `.github/settings.yml`. Terraform: a `github_repository_ruleset`,
     `github_branch_protection` or `gitlab_branch_protection` resource. Skip `~DEFAULT_BRANCH`, `~ALL` and glob
     patterns such as `release/*`; the default branch is already named above. Name each other branch as written
     (`staging`, not "the staging branch" alone), or AGT-09 stays `PARTIAL`. When the rules live only in the
     provider's settings, nothing is read; do not guess the list;
   - whether an agent may push a branch and open a pull request: only when the state records `ci.pr_by_agent=yes`
     ([ADR 0003](../docs/architecture/adrs/0003-push-and-pr-policy.md)); otherwise it stops at a local branch;
   - that an agent never merges, tags, publishes a release or pushes to the default branch;
   - when a release tool is tracked (`release-please-config.json`, `.releaserc*`, a release workflow), that the
     tool cuts releases.

   Example: "Branch from `dev` and open pull requests into `dev`; `main` receives releases only. An agent may push
   its branch and open a pull request; it never merges, tags, publishes a release or pushes to `main` or `dev`.
   Releases are cut by release-please." Re-check the sentence whenever `ci.pr_by_agent` or
   `agents_md.release_tags` changes. The prohibition half also lands in the prohibitions section through
   [`add-deny-rules`](add-deny-rules.md) (default branch); keep the two consistent, do not state the rule twice in
   different words. The sentence is the one line of its section that holds never, do not or must not (Step 14).
   Keep it the only one. Three such lines make the section a prohibitions section for "`AGT-07` Do-not-do / deny
   rules present"
   ([its Engine field](../../audit/checks/02-agent-governance.md#agt-07--do-not-do--deny-rules-present)).
   Then "`CON-01` Allow/deny artifact present" and "`CON-02` Test directories protected" read it too.
7. **Reach and vendor files (AGT-08).** Add one line near the top of `AGENTS.md`: `This file is read by <harnesses>.`
   Name only harnesses that really reach it: native `AGENTS.md` readers, plus each harness whose vendor file points
   at it (a `CLAUDE.md` that imports `@AGENTS.md` makes Claude Code a reader). The engine takes the line as given; the
   line must be true. Then handle each vendor file per Inputs 3. A shadowed pair or an override file is reported to
   the owner with the harness it affects; do not delete either side unasked.
   Close all `AGT-08` findings here as one item. The audit may list up to three: vendor files, a shadowed pair
   and harness reach.
8. **Deferral (AGT-10).** Find the "read X first" line. Per Inputs 4: list the must-always rules in X that
   `AGENTS.md` does not already state, propose moving them (a diff that adds them to `AGENTS.md` and, if the owner
   agrees, removes them from X, so the rule lives in one place), and turn the deferral into a reference link. Check
   the tree or layout description in X against the repository while there: a stale tree is reported, and fixed only
   if the owner asks (X is not this playbook's file). X may be the conventions file or `CONTRIBUTING.md`. Then run
   "`AGT-13` Coding conventions written" and "`HYG-13` Contributing rules written" after the move. If either verdict
   falls, put the rule back in X.
9. **Specificity (AGT-11).** Classify every rule line as the check does (specific or generic), and verify every
   specific line against the repository: the command resolves, the path exists, the convention holds in the code.
   Then, per Inputs 5:
   - move each generic block to the `docs/` page and leave one link line. Move only a section that no root-only
     check reads: the sections Step 12 lists stay in the root `AGENTS.md`, and so does a conventions section;
   - reword each contradicted rule as target state with the measured exception count and the command that finds
     them (a code-index query or a `grep`); count with the code index (`search_graph`) and cross-check with `grep`;
   - correct each stale line.

   Recount the rule lines after the moves and record the ratio in the state note.
10. **Instruction file and components (AGT-01, AGT-02).** Verify: root `AGENTS.md`, exact case, no stub marker, no
    override file beside it. In a multi-component repository, each component that differs from the root gets its own
    `AGENTS.md` by default (Inputs 12). A component that does not differ gets no new file, and the state records that
    choice. An existing component file is completed in place (sub-step 6). Name a component file `AGENTS.md`, never
    a vendor name such as `CLAUDE.md`. "`AGT-08` No competing instruction files, and the reach matrix is stated"
    counts only vendor-named files as competitors.
    1. **Facts.** Run the facts tool on the worktree, and write its file into the workspace, never into the target:
       `python3 audit/tools/facts.py <worktree> --out <workspace>/<label>-facts.json --repo-label <label>`.
       Pass the `--exclude` paths the audit used. Its `components.declared` list holds each component's `name`,
       `path` and `manifest`. "`AGT-02` Component coverage by instruction files" reads the same list.
    2. **Trigger.** A component differs from the root when one of these facts holds. Test each component in turn:
       - stack: its `manifest` has another file name than the root's build manifest (`api/pyproject.toml` beside
         a root `package.json`);
       - command surface: `layout.command_runner` is `per-app`, or its manifest defines a verb that the root command
         block does not run, or spells a verb another way;
       - boundary: a boundary rule of Step 4 names a path inside the component.
    3. **Content.** The file holds four facts and nothing else. A fact the repository does not show stays out:
       - a link line to the root file: "The root [`AGENTS.md`](../AGENTS.md) applies here too.";
       - the component's commands, in a fenced block, as its own manifest spells them, annotated as in Step 2;
       - its fast test path: the single-test command run from the component folder, in the forms of Step 3;
       - its boundary: each rule of Step 4 that names a path inside the component, one line each (Step 14).

       Each fenced command resolves from the component folder. Copy no root rule into the file: the link carries
       them. Add no overview, persona or generic line to fill it.
    4. **No difference.** A component where no trigger fact holds gets no new file. Record it in the `AGT-02` item's
       note with the facts compared. Example: "`web`: same manifest as the root, root runner, no boundary of its
       own". With `agents_md.components=skip`, write no component file and record the owner's opt-out.
    5. **Missing file.** For each component that differs and has no `AGENTS.md`, create the file. Its content is the
       four facts of sub-step 3, taken from the facts of sub-step 1. The item is `create`.
    6. **Existing file.** A component that already has an `AGENTS.md` keeps it, whether it differs or not. Check the
       file against the four facts of sub-step 3 and the facts of sub-step 1. Then follow the
       [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes), point 2. By default, complete
       the file in place: add each fact it lacks, in the style of the file. Keep every owner line, also a line
       beyond the four facts. A stale command, or a root rule copied into the file, needs the rewrite that rule
       allows. That rewrite is one whole diff, made only when the owner accepts it. A section deleted with the
       owner's yes keeps its text in the `AGT-02` item's note. With no owner present, the file is only completed
       (Inputs 12).

    The greenfield scaffold is one component, so it gets no component file. "`AGT-02` Component coverage by instruction
    files" passes on it, because it has no declared component beyond the root.
11. **Communication rules (AGT-12).** This step runs for a confirmed `AGT-12` finding. With no finding, it runs for
    the baseline item `baseline.comm-rules`. That item is `apply` unless the owner opts out at triage
    ([Work a baseline item](../state.md#work-a-baseline-item)). Ask Inputs 7 before its diff, as for a finding.
    Add a section headed "How to write for people". Match the file's heading level and style. Keep a heading word
    that the [`AGT-12` check](../../audit/checks/02-agent-governance-2.md#agt-12--communication-rules-stated) reads
    (`communication`, `how to write`, `writing for people`, `reporting`, `talking to the user`). Place it after the
    section `agents_md.pointer_section` names; without that preference, place it before the prohibitions section.
    Start from the template in the greenfield
    [`AGENTS.md` § 5](../../greenfield/templates/AGENTS.md#5-how-to-write-for-people). It holds a scope line (5.1)
    with the link to the long form and the trigger line. It also holds six numbered rules (5.2 to 5.7). Name the
    long-form file in the trigger line when the owner kept the file. The trigger line is:

    > Read the communication rules before you write a report, a plan, a pull request description or a docs page.

    The rules are:
    - the reader: the persona the owner confirmed (Inputs 7);
    - bottom line first;
    - plain language: short sentences (at most 25 words; 20 in a step), active voice, one term per meaning;
    - form: choose the form from the content (numbered rules, tables, diagrams or alerts), and link the style
      guide's form rules;
    - reports: a status report (done, not done, blocked, next) and a done report (what changed, how it was checked,
      what was not done);
    - what was not done, in the same rule: skipped steps, known gaps and failures, said plainly;
    - evidence labels, in the same rule: mark each claim as checked, inferred or assumed;
    - decisions: the context, two to four options with pros and cons, a recommendation and the default.

    The check reads the section and the linked file together. It needs six elements: the reader, a status or done
    report, what was not done, evidence labels, the decision request and the default. An existing section that
    already covers some of them gets only the missing rules.

    **The long-form file.** Write it unless the owner opted out (`agents_md.comm_long_form=no`). Never write it by
    hand. The render tool fills the greenfield template
    [`docs/COMMUNICATION_RULES.md`](../../greenfield/templates/docs/COMMUNICATION_RULES.md) with the target's values.
    It fills the framework version of the source stamp itself. Give each slot a value:

    | Slot | Value | Where it comes from |
    |---|---|---|
    | `reader_persona` | The persona, as confirmed | `agents_md.reader` (Inputs 7) |
    | `check_command` | The `check` verb as the target spells it, with no backticks | The command block of Step 2; the `test` verb when no `check` exists |
    | `glossary_links` | A Markdown link to the glossary, relative to the file's folder: from `docs/`, a glossary at `docs/glossary.md` is `glossary.md` | The target's glossary. With none, the plain phrase `the page that first uses each term` |
    | `example_codes` | Two codes in code spans, such as `` `OPS-12` or `RFC-3` `` | The target's own tracker keys, from its issues, commits or ADRs. With none, `` `ENG-142` or `ADR-0001` `` |
    | `example_code_names` | The same two codes with names, such as `"OPS-12 slow login" and "RFC-3 queue design"` | The same source. With none, `"ENG-142 login timeout" and "ADR-0001 initial architecture"` |
    | `mermaid_check` | The command that validates a Mermaid block | The target's command, if it has one. Else `render it with the Mermaid CLI, or a Mermaid validator` |
    | `scratch_folder` | The scratch directory, such as `artefacts/` | The scratch line of Step 4 |

    1. Render into the workspace, never into the target:

       ```bash
       python3 implement/tools/render_template.py communication-rules \
         --set reader_persona="<agents_md.reader>" --set check_command="<check verb>" \
         --set glossary_links="<link or phrase>" --set example_codes="<two codes>" \
         --set example_code_names="<two named codes>" --set mermaid_check="<command or phrase>" \
         --set scratch_folder="<scratch directory>" \
         --out <workspace>/<label>-communication-rules.md --target <target>
       ```

       Exit 2 names each slot with no value. Give the value and render again; never fill a slot by hand.
    2. Copy the rendered file into the worktree under `docs/`. Follow the target's naming convention, and keep
       `communicat` in the name: AGT-12 reads a linked file whose name holds it. The default is
       `docs/COMMUNICATION_RULES.md`.
    3. Do not reword the rendered text. Change only a relative link that the file's place breaks. The template links
       `../AGENTS.md` and `STYLE_GUIDE.md` from `docs/`, and the glossary link you gave.
    4. Link the file from the section (rule 5.1 of the template). Then run the engine's AGT-12.

    The baseline item's own command reads `AGENTS.md` the way the AGT-12 check does. It passes on a section heading
    that AGT-12 reads. It also passes on a linked or code-spanned file whose name holds `communicat`, in any folder.
    So it passes when the owner left the long-form file out (`agents_md.comm_long_form=no`). The Verification row
    "AGT-12 long form" checks the file itself.

    A target that already has a communication rules file keeps its text by default
    (`file.docs.communication_rules.md`, Inputs 13). It is completed in place: it gets only the rules it lacks, each
    taken word for word from the rendered file. The rendered file replaces it only when the owner accepts that
    rewrite as one whole diff (Step 17). With `docs.plain_language_home=style_guide`, the same commit swaps the
    style guide's "Plain language" and "Diagrams" sections for the link lines of
    [`establish-docs-contract`](establish-docs-contract.md) Steps 3. It also sets that preference to `communication`.
12. **Budget.** Count the lines. Over 400: link instead of inlining (move a long section to `docs/` with a link) and
    record the overage as debt. Never shorten by reflowing or deleting the owner's rules. Move only a section that
    no root-only check reads. These stay in the root `AGENTS.md`, because the checks read them there and nowhere else:
    - the commands: "`AGT-05` Seven verbs named", "`EXEC-03` Non-interactive setup path", "`EXEC-06` Documented
      commands resolve" and "`TST-04` Fast path documented";
    - the documentation contract and the boundaries: "`AGT-03` Documentation contract named", "`DOC-02`
      docs/STYLE_GUIDE.md exists" and "`AGT-06` Architectural boundaries declared";
    - the definition of done ("`AGT-04` Definition of done stated") and the release boundary ("`AGT-09` Branch and
      release boundary declared");
    - the "How to write for people" section ("`AGT-12` Communication rules stated");
    - the baseline and coverage lines: "`BASE-01` Baseline artifact exists", "`BASE-03` No-new-violations
      mechanism" and "`BASE-04` Coverage floor configured".
13. **Numbering.** Text this playbook writes into a target comes from `greenfield/templates/`. It follows the form
    rules of the greenfield [style guide](../../greenfield/templates/docs/STYLE_GUIDE.md#31-form-follows-content).
    Read those rules there and do not copy them here. Then read `agents_md.numbering`:
    - `keep` (default for an existing file): leave the file's own numbering as it is. Write each new line in the
      style of the section it joins.
    - `nested` (used for a file this playbook creates): number the sections, rules and sub-rules in the nested style
      the style guide names (`## 1.`, `1.1`, `1.1.1`).

    The fourth level follows decision 4.2. Lettered `a.` items end each line but the last with a trailing `\`.
    Each lettered item is a full sentence that ends in a full stop. A table suits items that share columns.
14. **Two parsing traps.** The engine reads `AGENTS.md` line by line, so a tidy edit can break a check that passed.
    - Keep a boundary path and its rule word on one line. `AGT-06` boundaries declared counts a line only when that
      one line holds a path that exists and a word such as must, never or only. A line break between them hides
      the rule.
    - Keep prohibition words out of sections that are not prohibitions. The engine reads any section with three or
      more lines that hold never, do not or must not as a prohibitions section, whatever its heading. `AGT-07`
      prohibitions cover the four areas, and the deny-list checks (`CON-01`, `CON-02`), then read that section too.
      State the rules of other sections in positive form.
15. **Opt-in restructure of an existing file (`agents_md.numbering=nested`).** Run this step only when the owner chose
    `nested` for a file that already exists (Inputs 10). A file this playbook creates is numbered as it is written, so
    it skips this step. Renumber one top-level section per commit, never the whole file at once.
    1. **Audit before.** On a clean tree, run the engine and keep the report path:
       `python3 audit/tools/engine.py <worktree> --out-dir <dir outside the target> --no-user-config`. Use the same
       command for every run in this step.
    2. **Renumber one section.** Number its heading, rules and sub-rules in the style of Step 13. Change only the
       number or marker that starts a line, and the trailing `\` of a lettered item. Never change a rule's words, never
       move text between sections, and never reflow a line.
    3. **Audit after, then compare.** Commit the section and run the same engine command again. Then run
       `python3 implement/tools/compare_reports.py <before report> <after report>`. That tool reads two engine reports
       and writes nothing. The engine's `--baseline` is not used: it flags only new findings, not a changed verdict.
       The tool exits 0 even when checks moved, so read the "Checks that moved" table. Expected: `None.`
    4. **Stop on a changed verdict.** Any row in that table (`improved`, `regressed`, `changed`, `added` or `removed`)
       stops the step. Revert the commit, or fix it in a new commit and audit again, before the next section. The
       after report is the before report of the next section.
    5. **Read the section as rendered.** Two traps pass the engine comparison, so look at the page before each commit:
       - A dropped trailing `\` joins two lettered lines. `make docs-lint` and the verdicts do not catch it.
       - A lettered line that ends in `;` makes one long sentence for `DOC-05` docs are readable. Each lettered
         item is a full sentence that ends in a full stop. If an item is not one, ask the owner: rewording a rule
         is not renumbering.

    The two traps of Step 14 still hold: the renumbering never splits a boundary path from its rule word, and never
    moves a prohibition word into another section. This step fits the Do-not-do line on reflowing: a line keeps its
    words, its breaks and its place, and only its number, marker or trailing `\` changes.
16. **Coding conventions (AGT-13).** Run the engine's `AGT-13` first and read which of the five items it names as
    missing: naming, layering, errors and logging, testing, and the link to the formatter or linter config. Then follow
    the owner's answer (Inputs 11). A conventions file or section holds only rules that a tool does not enforce and a
    reader cannot infer from the code.
    - **a. No conventions.** Write `CONVENTIONS.md` from the greenfield
      [`CONVENTIONS.md`](../../greenfield/templates/CONVENTIONS.md) template. Adapt it to the target's stack and to its
      own naming of files: a repository that already calls its docs `CODE_STYLE.md` or keeps them under `docs/`
      gets that name and place, because the engine finds any of the names the check page lists. Keep the template's
      five sections. Replace `[Project Name]` and every example with the target's own. Text comes from
      `greenfield/templates/` only: write no rule from memory or from this playbook. Add one link line to `AGENTS.md`,
      in the section that names the documentation, and state no convention there a second time. Word it as a
      reference ("Coding conventions: `CONVENTIONS.md`"), never as "read `CONVENTIONS.md` first". The check
      "`AGT-10` Instruction indirection resolved" reads that second form as a deferral.
    - **b. Evidence for every rule.** Every rule written comes from the code. Find it with the code index
      (`search_graph` for the types, the layers and the error classes) and cross-check it with a `grep` or `rg`. With
      no code index, a `grep` stands in; say which one you used. Evidence by item:
      - naming: the file names and the type names in the source tree and the test tree;
      - layering: the import lines between directories, as in Inputs 2;
      - errors and logging: the error classes that exist and the logger the code calls;
      - testing: the test directories, the runner config and the test file names;
      - the config link: the formatter and linter config files that exist (`test -e <path>`). Link each one. Never copy
        its settings.

      The owner confirms each section before its commit. A rule with no evidence stays out, and the item is `partial`
      with that rule counted as debt (see Continue on error).
    - **c. Conventions at `PARTIAL`.** Complete the file in place, the default (`file.conventions.md=complete`).
      List the missing items as suggestions, each with the evidence behind it. Add only the items the owner accepts,
      and keep every owner line. A rewrite of the file is Step 17. Never invent the missing rule. A stub word
      (`TBD`, `TODO`) goes to the owner as a question: "this line says `TBD`; what is the rule?" Remove the word only
      when the owner answers or says to drop the line.
    - **d. Where it stays.** A conventions section in `AGENTS.md` or `CONTRIBUTING.md` stays where it is, unless the
      owner asks to move it. Complete it in place.
    - **Git rules.** Branch and commit rules belong in `CONTRIBUTING.md`, the home of branches, commits and pull
      requests. Link to it from the conventions and write none of them there. Moving the Git rules out of an existing
      conventions file is a separate diff, made only when the owner asks.

    Then run the engine's `AGT-13`. Run `AGT-08` too: it must not count the new file as a vendor instruction file.
17. **Opt-in rewrite of an existing file.** The files are the root `AGENTS.md`, the conventions file and the
    communication rules file. Run this step for one of them only when the owner answered its item
    `rewrite (diff attached)` (Inputs 13). It follows the
    [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes), point 2. With no owner present, it
    does not run.
    1. **Draft.** Write the rewrite in the workspace, never in the target. The root file takes the six sections of
       the greenfield [`AGENTS.md`](../../greenfield/templates/AGENTS.md) template. Number them as Step 13 says. The
       conventions file takes the five sections of the greenfield
       [`CONVENTIONS.md`](../../greenfield/templates/CONVENTIONS.md) template. The communication rules file is the
       file rendered in Steps 11, unreworded. Every owner rule keeps its meaning. The root file's prohibitions
       section stays as it is. So do the two traps of Step 14 and the root-only sections of Step 12.
    2. **Show the whole diff.** Attach `git diff --no-index <file> <draft>` to the file's item. List each section,
       and each text whose meaning would be lost, that the draft deletes. Each one needs the owner's explicit yes for
       that section. With no yes, it stays in the draft.
    3. **Commit and audit.** Run the engine on a clean tree, as in Step 15, sub-step 1. Copy the accepted draft into
       the worktree and commit it alone, before the finding diffs of the file. Each finding diff then stays revertible
       alone. Run the engine again and compare the two reports with `compare_reports.py`, as in Step 15, sub-step 3.
       A `regressed` or `removed` row stops the rewrite: revert its commit, and the file stays as it was.
    4. **Keep the deleted text.** Copy the text of each deleted section into the note of the item the file serves
       (State updates).

### No instruction file yet

Use this branch only when the engine's AGT-01 finds no instruction file in any variant (`AGENTS.md`, `CLAUDE.md`,
`GEMINI.md`, `.cursorrules` and the rest of the variant table) and `agents_md.create=yes` (Inputs 9). A stub that
holds the owner's text is an existing file: use the Generic steps. A vendor file with real rules is AGT-08's
(Inputs 3).

1. **Skeleton.** The first theme that writes to the instruction file makes this step, often T1
   ([Stage 3, step 11](../SKILL.md#stage-3-apply)). Create `AGENTS.md` at the repository root with the title and
   the six section headings of the [greenfield `AGENTS.md` template](../../greenfield/templates/AGENTS.md), and
   nothing else. Number the headings in nested style (`## 1.` to `## 6.`, Step 13): the file is created, so
   `agents_md.numbering` is `nested`. The template is a filled example for one Node project: none of its body
   text is written into the target. That theme then writes its own lines into the matching section. When T7
   starts, the file exists and steps 2 to 4 below fill the rest.
2. **Fill each section with the Generic step that owns it, one commit per section.** Every fact comes from the
   repository, never from the template. A line you cannot make true stays out, and no `<placeholder>` or `TODO`
   remains in the file.

   | Skeleton section | Generic step | Fact comes from |
   |---|---|---|
   | Reach line | Step 7 | The harnesses that load the file (a `CLAUDE.md` import counts) |
   | 1. Commands | Steps 2 and 3 | The runner and the stack profile; verbs T1 made true |
   | 2. Boundaries | Step 4 and Inputs 2 | The code index or the import lines; two or more rules, each naming a path that exists. Naming rules appear only when the owner states one a linter does not enforce |
   | 3. Documentation | Steps 4 and 5 | The docs home, style guide and decision log T6 made true |
   | 4. Branches and releases | Step 6 | The branches, rulesets and release tool the repository declares |
   | 5. How to write for people | Step 11 | The persona the owner confirms (Inputs 7) |
   | 6. Never | [`add-deny-rules`](add-deny-rules.md) | Not written here; it runs on the same branch |

   Section 6 stays empty until `add-deny-rules` fills it. Then "`AGT-07` Do-not-do / deny rules present",
   "`CON-01` Allow/deny artifact present" and "`CON-02` Test directories protected" read it.

3. **Review.** The owner reads each section as its diff arrives (Inputs 1 sets the order). The file is a draft until
   the owner has seen every section. Then run the engine's AGT-01, AGT-05 and AGT-12.
4. **Budget.** The skeleton is far below 400 lines. [Generic](#generic) step 12 applies if a filled file is not.

If a fact is missing (no boundary the code shows, no release tool), leave that line out. Record the item `partial`
with `--debt "what=facts the code does not show (<names>),count=N"` and a note. Do not fill a gap with generic text.

### Gradle and Quarkus

Profile: [`stacks/java.md`](../../audit/stacks/java.md#command-surface-map). Verbs are Gradle task names
(`formatCheck` for `format:check`), always through the wrapper (`./gradlew`); annotate each with the framework verb.
The single-test form is `./gradlew test --tests '<fully.qualified.Class>'` (add `.<method>` for one method). Boundary candidates
come from the package layout: REST resources, services, repositories or entities, and the migration folder
(`src/main/resources/db/migration/`); a "never inject X in Y" rule is the usual contradicted rule, counted with a
code-index query on the injection points. JDK and wrapper preconditions sit next to the commands. The AGT-12 persona names
the language and the build tool: "a new engineer who knows Java, Quarkus and Gradle". For `AGT-13` (Step 16), naming
evidence comes from the package and class names (`*Resource`, `*Service`, `*Repository`) and the test class names;
layering evidence comes from the package layout and the injection points; the config links are `.editorconfig`,
`checkstyle*.xml` and the `spotless` block of `build.gradle`; testing evidence is `src/test/` and the JUnit setup.

### Node (npm, NestJS, React)

Profile: [`stacks/typescript-node.md`](../../audit/stacks/typescript-node.md#command-surface-map). In a per-app layout
(`layout.command_runner=per-app`) list the verbs under each app's heading with `npm --prefix <app> run <verb>` or a
`cd <app>` line, annotated. A verb an app does not have (no `typecheck` in a plain JavaScript app) is stated as such,
not invented. Jest single test: `npx jest -t '<name>'` from the app folder. Boundary candidates: the app folders
themselves (one app never imports another), `src/` versus `test/`, generated clients, and the infrastructure folder.
The AGT-12 persona names the languages and frameworks the apps use: "a new engineer who knows TypeScript, NestJS
and React". For `AGT-13` (Step 16), write one conventions file per repository, not one per app, and name the app a
rule covers when the apps differ. Naming evidence comes from the file names under each `src/` (`*.controller.ts`,
`*.module.ts`, `*.test.tsx`); layering evidence comes from the import lines between app folders and the NestJS module
layout; the config links are `.editorconfig`, `.prettierrc`, `eslint.config.*` and `biome.json`, with `tsconfig.json`
for strict mode; testing evidence is the Jest or Vitest config and the test folders.

## Commits

One commit per finding, so the owner can revert any one alone. A row that says "one per" repeats for each case. A
finding the owner skips makes no commit, and the owner's order (Inputs 1) replaces the order below.

| # | Commit | Checks | Kind |
|---|---|---|---|
| 1 | Skeleton: title and section headings (only when no instruction file existed; made by the first theme that writes to the file) | `AGT-01` | hand |
| 2 | The seven verbs in a fenced block, annotated | `AGT-05` | hand |
| 3 | Fix of the command a finding names (one per finding) | `EXEC-06` | hand |
| 4 | Precondition lines and lines T2 deferred, beside the commands (only when missing) | - | hand |
| 5 | Fenced single-test line (only when the item sits in T7) | `TST-04` | hand |
| 6 | Documentation contract lines (only the missing ones) | `AGT-03` | hand |
| 7 | Boundary rules the owner picked | `AGT-06` | hand |
| 8 | Definition-of-done sentence | `AGT-04` | hand |
| 9 | Release-boundary sentence | `AGT-09` | hand |
| 10 | Reach line | `AGT-08` | hand |
| 11 | Vendor file reconciled (one per file the owner agreed to change) | `AGT-08` | hand |
| 12 | Deferral resolved: must-always rules moved in, link line | `AGT-10` | hand |
| 13 | Generic text moved to a `docs/` page (one per section) | `AGT-11` | hand |
| 14 | Contradicted rule as target state (one per rule) | `AGT-11` | hand |
| 15 | Stale lines corrected | `AGT-11` | hand |
| 16 | Component `AGENTS.md` built from facts (one per component file: created when a component that differs has none, completed in place when it exists, rewritten only when the owner accepts the whole diff; none with `agents_md.components=skip`) | `AGT-02` | hand |
| 17 | "How to write for people" section | `AGT-12` | hand |
| 18 | Long-form communication rules file, rendered and copied, and its link (unless the owner opted out with `agents_md.comm_long_form=no`); an existing file completed in place with the rules it lacks, word for word from the rendered file | `AGT-12` | hand |
| 19 | Long section moved to `docs/` (only when over the 400-line budget) | - | hand |
| 20 | One top-level section renumbered in nested style (only with `agents_md.numbering=nested` on an existing file; one per section) | - | hand |
| 21 | `CONVENTIONS.md` written from the template, one section per commit (only when no conventions exist) | `AGT-13` | hand |
| 22 | Link line to the conventions in `AGENTS.md` (only when the file is new) | `AGT-13` | hand |
| 23 | Missing conventions items the owner accepted, completed in place (only at `PARTIAL`; one per item) | `AGT-13` | hand |
| 24 | Stub word settled with the owner's answer (one per word) | `AGT-13` | hand |
| 25 | Root `AGENTS.md` rewritten as one whole diff (only when the owner accepted it, `file.agents.md=rewrite`; before the finding diffs) | `AGT-01` | hand |
| 26 | Conventions file rewritten in the template's five sections as one whole diff (only when the owner accepted it, `file.conventions.md=rewrite`) | `AGT-13` | hand |
| 27 | Communication rules file replaced by the rendered file as one whole diff (only when the owner accepted it, `file.docs.communication_rules.md=rewrite`) | `AGT-12` | hand |

## Continue on error

- **Over budget:** an `AGENTS.md` over 400 lines after the moves is `partial` with
  `--debt "what=AGENTS.md lines over the 400 budget,count=N"`. The next theme or the owner moves more text out.
  The [A14 rubric](../../audit/checks/02-agent-governance.md#the-a14-rubric-r-16-score-content-not-presence) sets the
  budget.
- **Contradicted rules:** each rule kept as target state carries its exception count as debt
  (`what=files that break the <rule> rule,count=N`). The count may only go down; the item is `partial` until it is 0
  or the owner records the rule as describing the code.
- **Stale claims the owner has not settled** (a line whose correct wording needs an owner decision not in the state):
  the line is left as it is, flagged in the pull request under "What was not done", and the item is `partial`
  with `--debt "what=stale claims waiting for the owner,count=N"`.
- **Generic text the owner keeps:** the item is `partial` with the measured ratio as debt
  (`what=generic rule lines,count=N`), or `skipped` if the owner says so.
- A verb that does not resolve is not fixed here; record it and point at T1.
- **A changed verdict in the renumbering (Step 15):** the step stops at that section. The item is `partial` with
  `--debt "what=sections not renumbered,count=N"` and a note that names the check and the section. Sections already
  renumbered stay; the rest keep their old numbering.
  Say so in the pull request, under "What was not done".
- **The owner declines conventions items (Step 16):** the item is `partial`, with each declined item as debt
  (`what=conventions items missing (<names>),count=N`). The count may only go down. A rule with no evidence in the code
  stays out and counts the same way.
- **A stub word the owner has not answered:** the line stays as it is. The item is `partial` with
  `--debt "what=stub words not answered,count=N"`, and the pull request says so under "What was not done".
- **No boundary the code shows (AGT-06), and the owner gives none:** `partial` with
  `--debt "what=boundary rules missing,count=N"`, where N is the rules short of two.
- **A non-English docs language (AGT-12):** `partial` with `--debt "what=communication rules the check cannot
  read (<language>),count=1"`.
- **The render tool exits 2 (Steps 11):** a slot has no value. Find the value where the Steps 11 table says, and
  render again. A value the target cannot give takes the neutral value in that table. Never fill a slot by hand.
- **The render tool exits 1:** fix the argument. An `--out` path inside the target is refused: render into the
  workspace and copy the file.
- `progress.py` refuses `partial` without a `--debt` entry. Every `partial` above names one.

## Verification

| Check | Command or file | Expected |
|---|---|---|
| AGT-01 | `ls AGENTS.md` and the engine's AGT-01 | Present, exact case; `PASS` |
| AGT-02 | The engine's AGT-02; the facts file's `components.declared`; `ls <component>/AGENTS.md`; `git diff <base> -- <component>/AGENTS.md` for a file that existed | Each component that differs has its file, with the root link, its commands, its fast test path and its boundary only; each other component is named in the item's note with the facts compared. An existing file's diff only adds lines, unless the owner accepted a rewrite (`file.<component>.agents.md=rewrite`); a deleted section's text is in the item's note. `PASS`, or the owner's recorded choice |
| AGT-03 | `grep -n 'docs/\|STYLE_GUIDE.md\|artefacts/' AGENTS.md` | Three lines, one fact each; `PASS` |
| AGT-04 | `grep -n -i 'same change set' AGENTS.md` | One sentence naming the triggers; `PASS` |
| AGT-05 | The fenced command block; the engine's AGT-05 and CMD-01 | All seven named and resolved; `PASS` |
| AGT-06 | Each boundary rule's path: `test -e <path>` | Two or more rules, every path exists; `PASS` |
| AGT-08 | `grep -n 'read by' AGENTS.md`; each vendor file's content | The reach line is true; every vendor file is a pointer or reconciled; `PASS` |
| AGT-09 | The release-boundary sentence | Branches named, each protected branch the declared rules name included; push and PR only as the state allows; never merge, tag or release; `PASS` |
| AGT-10 | `grep -n -i 'read .* first' AGENTS.md` | No unconfigured deferral; `PASS` |
| AGT-11 | The rule-line tally in the state note | At least 80% specific, every specific line verified; else `partial` with the count |
| AGT-12 | `grep -n -i -A6 'write for' AGENTS.md`; the engine's AGT-12 | The section names the confirmed persona and the other five elements (a status or done report, what was not done, evidence labels, the decision request, the default); `PASS` (`partial` for a non-English docs language) |
| AGT-12 long form | `grep -n -i -E 'communicat[^ )]*\.md' AGENTS.md`; `grep -n -E '<[a-z]+(_[a-z]+)+>' <the file>`; the engine's AGT-12; `git diff <base> -- <the file>` for a file that existed | The file exists and the section links it, unless the owner opted out; the slot `grep` prints nothing (no slot left); the six elements pass: `PASS`. An existing file's diff only adds rules, word for word from the rendered file, unless the owner accepted a rewrite (`file.docs.communication_rules.md=rewrite`); a deleted section's text is in the item's note |
| AGT-13 | The engine's AGT-13; `grep -n -i 'TBD\|TODO' CONVENTIONS.md`; `git diff <base> -- CONVENTIONS.md` for a file that existed | Naming, layering, errors and logging, testing and the config link are covered, with no stub word; `PASS`, or `partial` with the missing items named. An existing file's diff only adds lines, apart from a settled stub word, unless the owner accepted a rewrite (`file.conventions.md=rewrite`); a deleted section's text is in the item's note |
| Root file kept | `git diff <base> -- AGENTS.md` for a file that existed | Each owner line is still in the file or on a page it links to, unless a reviewed finding diff changed it (Steps 8, 9 and 15) or the owner accepted a rewrite (`file.agents.md=rewrite`); a deleted section's text is in the item's note |
| EXEC-06 | The engine's EXEC-06 | Every fenced command resolves; `PASS` |
| TST-04 | `grep -n -A2 'single test' AGENTS.md` | A fenced single-test command for the runner; `PASS` |
| Budget | `wc -l AGENTS.md` | 400 or fewer, or the overage recorded as debt |
| Renumbering | After each section commit: `python3 implement/tools/compare_reports.py <before report> <after report>` | "Checks that moved" says `None.`: no changed verdict. `git show --word-diff` shows only numbers, markers and `\` |

## Rollback

`git revert` the commits, newest first: one per finding, each revertible alone. Some commits move a rule or a
text block: a reconciled vendor file, the deferral, generic text, a long section. The revert returns the text to its
old place. This playbook touches only `AGENTS.md`, each component `AGENTS.md` (new, or completed in place), the
new `docs/` page, the long-form communication rules file and `CONVENTIONS.md` (each new, completed in place, or
rewritten with the owner's yes). It also
touches a vendor pointer file or the second rules file, but only where the owner agreed. A renumbering commit
(Step 15) reverts alone and restores that section's old numbering. A conventions commit (Step 16) reverts alone too.
A rewrite commit (Step 17) comes before the finding diffs of its file, so revert those first; the revert restores
the file as the owner wrote it.

## Do-not-do

- Do not rewrite an existing `AGENTS.md` wholesale, reorder its sections, or reflow its lines, unless the owner
  accepted that rewrite as one whole diff (Step 17). The opt-in renumbering (Step 15) keeps this true: it changes
  only the number, marker or trailing `\` of a line.
- Do not delete a section of the root `AGENTS.md`, the conventions file or the communication rules file, or text
  whose meaning would be lost, without the owner's explicit yes for that section. Do not rewrite one of them when no
  owner is present.
- Do not renumber an existing file the owner did not opt in for, renumber two top-level sections in one commit, or
  go on after a changed verdict.
- Do not copy the template's example text, a placeholder or a generic line into a created file, and do not create
  `AGENTS.md` beside a vendor file that holds real rules.
- Do not write the long-form communication rules file by hand, reword its rendered text, or fill a slot by hand.
- Do not reword the rest of `AGENTS.md` to meet the plain-language rules. Only the new AGT-12 section follows
  them, and no prose debt is recorded for the file.
- Do not delete a vendor instruction file, or re-propose a finding the owner rejected, unasked.
- Do not edit the prohibitions section; that is [`add-deny-rules`](add-deny-rules.md).
  It is the section that "`AGT-07` Do-not-do / deny rules present", "`CON-01` Allow/deny artifact present" and
  "`CON-02` Test directories protected" read.
- Do not edit code to make a rule true, and do not drop a rule because the code breaks it.
- Do not create a harness configuration file to point at a second rules file.
- Do not write a fact an earlier theme has not made true (a verb that does not resolve, a docs page that does not
  exist), and do not name a harness in the reach line that does not load the file.
- Do not add generic prose, role-play persona text or an overview to fill a section. The reader persona of the
  AGT-12 section is not generic text.
- Do not write a conventions rule that the code does not show, fill a missing item with generic text, or invent the
  rule behind a `TBD` or `TODO` line. Do not write conventions text that does not come from `greenfield/templates/`.
- Do not move or rewrite a conventions section in `AGENTS.md` or `CONTRIBUTING.md` unasked, copy a Git rule into the
  conventions, or copy a formatter or linter setting into them.
- Do not copy content from a private repository or workspace into an open-source one, or from any target into the
  framework. This echoes the hard rule [Keep private content private](../SKILL.md#hard-rules).

## State updates

Beyond the shared lines in [Stage 3](../SKILL.md#stage-3-apply) (`in_progress`, the theme rows) and
[Stage 4](../SKILL.md#stage-4-close-the-theme) (the ending):

```bash
python3 implement/tools/progress.py pref set agents_md.stubs keep \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set agents_md.generic_text move-to-docs \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-command "grep -n -i 'same change set' AGENTS.md" \
  --verification-result "one sentence, triggers named"
python3 implement/tools/progress.py pref set agents_md.reader "a new engineer who knows Java and Gradle" \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha> --commit <sha of the long-form file> \
  --verification-command "grep -n -E '<[a-z]+(_[a-z]+)+>' docs/COMMUNICATION_RULES.md; engine AGT-12" \
  --verification-result "section names the reader, reports and decisions; long form has no slot; AGT-12 PASS"
# With no AGT-12 finding, the baseline item; the tool records its own command from baseline.json:
python3 implement/tools/progress.py set-status baseline.comm-rules done --workspace <workspace> --phase <phase> \
  --commit <sha> --commit <sha of the long-form file> \
  --verification-result "section heading found; docs/COMMUNICATION_RULES.md present"
# Only when the owner asked to leave the long-form file out:
python3 implement/tools/progress.py pref set agents_md.comm_long_form no \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py set-status F-nnn partial --workspace <workspace> --phase <phase> \
  --commit <sha> --debt "what=files that break the <rule> rule,count=<N>" --note "rule kept as target state"
python3 implement/tools/progress.py pref set agents_md.conventions create \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py set-status F-nnn partial --workspace <workspace> --phase <phase> \
  --commit <sha> --debt "what=conventions items missing (testing),count=1" --note "owner declined the testing item"
# Component files (Step 10): one item and one commit per component file. The owner's answer for each file:
python3 implement/tools/progress.py pref set file.api.agents.md create \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set file.worker.agents.md complete \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
# The note names each component that does not differ, and keeps the text of a section the owner let go:
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha of api/AGENTS.md> --commit <sha of worker/AGENTS.md> \
  --verification-command "ls api/AGENTS.md worker/AGENTS.md; git diff <base> -- worker/AGENTS.md; engine AGT-02" \
  --verification-result "api differs (pyproject.toml beside package.json): file written; worker: lines added only" \
  --note "web: same manifest as the root, root runner, no boundary of its own; no file"
# Only when the owner asked to leave component files out:
python3 implement/tools/progress.py pref set agents_md.components skip \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
# The root file, the conventions and the communication rules (Inputs 13): one answer per file the theme writes:
python3 implement/tools/progress.py pref set file.agents.md complete \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set file.conventions.md rewrite \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
# A section the owner let go in a rewrite (Step 17) keeps its text in the note:
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha of the rewrite> --commit <sha> \
  --verification-command "git diff <base> -- CONVENTIONS.md; engine AGT-13" \
  --verification-result "rewrite accepted as one diff; AGT-13 PASS" \
  --note "owner let go the section 'Old naming': <its text>"
```

T7 is one theme with two playbooks: run this one and [`add-deny-rules`](add-deny-rules.md) on the same branch, and
close the theme once ([Stage 4](../SKILL.md#stage-4-close-the-theme)).
