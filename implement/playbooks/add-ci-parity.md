# Playbook: `add-ci-parity`

> Theme T4 (CI parity). Follows the anatomy in [`README.md`](README.md). Written in IR07.1; applied and corrected
> on a Gradle/Quarkus repository (IR07.2) and a multi-app Node repository (IR07.3).

## Goal

The gate an agent runs locally is the gate CI runs. CI calls the same verbs (`check`, and `security` where it
exists), every scan or test step either blocks the merge or says in its name that it is report-only with its debt
recorded, and a committed record shows which CI job the platform requires before a merge. A report-only scan's
count is guarded too: by default a scan-count compare blocks the merge when the count rises. The secret scanner
scans the full tree in CI and blocks the merge on a new hit.

## Checks resolved

| Check | Rubric | What this playbook does for it |
|---|---|---|
| CI-01 | [06-ci.md](../../audit/checks/06-ci.md#ci-01--pipeline-present-triggered-on-prs) | Verification only in most repositories: a workflow with a pull-request trigger exists. Adds or fixes the trigger block when it does not |
| CI-02 | [06-ci.md](../../audit/checks/06-ci.md#ci-02--localci-parity) | CI runs the local verbs, directly or through a wrapper script that calls them |
| CI-03 | [06-ci.md](../../audit/checks/06-ci.md#ci-03--ci-only-steps-flagged) | Every CI step is a local command; a step that exists only in CI is flagged in its name and in the CI doc |
| CI-04 | [06-ci.md](../../audit/checks/06-ci.md#ci-04--ci-enforces-the-same-gate-as-the-local-check) | No gating step swallows its exit code; non-gating steps are visibly report-only; the required-check wiring is recorded with evidence |
| CI-05 | [06-ci.md](../../audit/checks/06-ci.md#ci-05--workflow-files-are-linted) | A workflow linter that knows the CI provider runs from the local surface and in CI |
| SEC-02 | [12-security-hygiene.md](../../audit/checks/12-security-hygiene.md#sec-02--no-key-shaped-strings-in-tracked-files) | The secret scanner runs over the full tree in CI as a blocking step, so a new hit fails the merge gate |
| SEC-04 | [12-security-hygiene.md](../../audit/checks/12-security-hygiene.md#sec-04--secret-scanner-wired-in-a-hook-or-ci) | The CI step calls the local `secrets` target, which the engine follows to the scanner and reads as wired |

## Preconditions

- The shared procedure in `SKILL.md` applies: [Stage 3](../SKILL.md#stage-3-apply) (state read first, drift first,
  worktree, one item at a time) and [Stage 4](../SKILL.md#stage-4-close-the-theme) (engine re-check, gate, ending).
- **T1 done:** the verbs exist locally ([`define-command-surface`](define-command-surface.md)). **T2 done:** the
  toolchain CI uses is pinned ([`pin-execution-environment`](pin-execution-environment.md)). If a verb CI should
  call does not exist, stop and report; do not invent a CI-only command.
- **T3 done for the secret scanner:** [`env-inventory-and-secrets`](env-inventory-and-secrets.md) found the
  repository's scanner, or pinned gitleaks with its baseline file `.gitleaksignore`. This theme runs that scanner
  at that one pin. It never pins a scanner of its own.
- Preferences read, when present: `ci.edits_authorised` (a `no` or a scoped value limits which files may change;
  honour the exact scope), `ci.image_scan_debt`, `scanner.choice`, `format.mass_reformat`, `layout.command_runner`,
  `lint.mode`, `security.verb`, `ci.workflow_linter`, `hooks.manager`, `scanner.secrets`, `deps.tool_manifest`,
  `scan.count_compare`.
- **Drift** ([Stage 3](../SKILL.md#stage-3-apply), step 2): a step already fixed or a wrapper already calling the verb
  makes a finding stale; re-read the workflow on the current integration branch.
- **The prose files it writes.** The CI doc lists the CI-only steps (Step 3), and the branch-protection record
  holds the required check (Step 6). Each follows the
  [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes). No playbook rewrites either file,
  so each is [complete-only](README.md#lines-in-a-file-another-playbook-owns): created when missing, completed in
  place by default, and never rewritten (Inputs 7). Workflows, wrapper scripts and linter pins are not prose: they
  keep this playbook's own rules.

## Inputs to ask

1. **CI shape.** Detect first: does CI already use wrapper scripts (`scripts/ci/*.sh`, one workflow step per
   script)? If yes, keep the convention.

   | Option | Pros | Cons |
   |---|---|---|
   | Keep wrappers, make them call the verbs (recommended where wrappers exist) | Keeps the repository's CI convention, the required job names and the docs-only skip; the same command runs locally | "`CI-02` Local↔CI parity" reads a shell script a step runs, one script deep, so a wrapper's verbs count. "`TOOL-04` Dependency / security scan verb" and "`TOOL-06` Commit convention enforced" read workflow lines only, so they miss a scan or commit check inside a wrapper |
   | Call the verbs directly in `run:` | Visible to the engine | Reverses the wrapper convention and moves logic back into YAML |

   Say the engine blind spot to the owner before choosing. Record the answer as a preference.
2. **Scan policy.** Per scan step: blocking now, or report-only with recorded debt (see Continue on error). The
   default is "real scan, blocking where it can be, visibly report-only where debt exists". Making everything
   blocking at once turns CI red until the debt is cleared; leaving a placeholder green is not allowed.
   By default a report-only scan still gets a blocking scan-count compare (`scan.count_compare=block`). A rise
   in its count per severity fails the merge. Its baseline is the measured count, and it only goes down. The
   baselines theme asks this and adds the compare
   ([`add-baselines-and-ratchet`](add-baselines-and-ratchet.md), Inputs 5). The owner opts out only by asking.
3. **Scanner.** Use the existing one or the `scanner.choice` preference. For a lockfile scan offer OSV-Scanner
   (v2.7.0, 2026-10-12, binary) or the ecosystem's own audit command. Currency checked 2026-10-31 (GitHub
   releases API); re-check when applied. Not a new third-party `uses:` action without owner approval: call the
   pinned binary from the wrapper script the way the repository already runs its secret scanner. Keep the
   pin in a manifest that dependency automation reads, such as a Go tool module or a `package.json`. The check
   "`EXEC-08` Tool versions visible to dependency automation" does not read wrapper scripts. Use the scanner's
   existing config, never a second one: "`EXEC-07` No competing configs for one concern" reads both.
4. **Branch-protection evidence.** The owner or an orchestrator with platform access supplies: protection
   mechanism (classic rule or ruleset), required checks, the up-to-date setting, bypass actors, and whether the
   plan allows protection at all. **A session never guesses these.** If they are not supplied, stop for that part.
5. **Names to preserve:** the merge-gate job name and the docs-only skip (path filter or change-detection job).
6. **Workflow linter (CI-05).** Detect first and keep a linter that already runs. Look in Makefile targets,
   `package.json` scripts, hooks (`.husky/`, `.pre-commit-config.yaml`, `lefthook.yml`) and CI steps. If there is
   none, choose the linter by CI provider and the route by stack (the stack profile's Tooling options).
   For GitHub Actions the default is actionlint and zizmor together (`ci.workflow_linter=actionlint+zizmor`).
   Each finds faults the other misses. Where one of them already runs, add the other beside it. The owner opts
   out to one linter by asking for it; record the owner's words as the reason.
   Currency checked 2026-11-09 (GitHub releases API, PyPI); re-check when applied.

   | Provider | Recommend | Version, date | Notes |
   |---|---|---|---|
   | GitHub Actions | actionlint and zizmor together (default) | actionlint v1.7.12, 2026-03-30; zizmor 1.32.0, 2026-11-02 | actionlint checks syntax, expressions and action inputs; zizmor finds script injection and over-broad permissions. Run zizmor with `--offline`: no token, no network. CI-05 passes with either one; one alone is an opt-out |
   | GitLab, Azure, Bitbucket, CircleCI, Buildkite | check-jsonschema with the provider's built-in schema | 0.39.0, 2026-10-26 | Offline. `glab ci lint` and `circleci config validate` also count but need the platform CLI |
   | Jenkins | none offline | — | CI-05 reads `UNKNOWN`; say so, add nothing |

   | Stack | Local route |
   |---|---|
   | Node with Husky | a `lint:workflows` script that runs both (`actionlint && zizmor --offline .github`), called from `.husky/pre-commit` when workflow files are staged |
   | Python with pre-commit | the `actionlint` hook (`rhysd/actionlint`) and `zizmorcore/zizmor-pre-commit` for GitHub; check-jsonschema's `check-github-workflows` / `check-gitlab-ci` hooks otherwise |
   | Make, Gradle, lefthook or mixed | a `workflow-lint` target or lefthook command that runs each chosen linter on the workflow folder |

   Each developer installs the linter once. Pin its version where the repository pins its other dev tools, never
   in the workflow alone. That place is a manifest, so "`EXEC-08` Tool versions visible to dependency automation"
   sees the pin. Record the choice as the preference `ci.workflow_linter`: `actionlint+zizmor` by default.
7. **The CI doc and the branch-protection record** (`file.<path>`). One item per file in the batch, as the
   [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes) says:
   - `create`: the file is missing. Write the CI doc's list of CI-only steps, or the branch-protection record
     (Step 6), from the project's facts.
   - `complete in place`, the default for an existing file. Add the CI-only steps or the record's missing fields
     where the file's own sections put them. Keep every owner line. A line this theme must correct, such as a
     renamed required check, changes only with the owner's yes for that line. Its old text goes in the item's
     note.

   No rewrite is offered: both files are complete-only
   ([table](README.md#lines-in-a-file-another-playbook-owns)). Record each answer with
   `pref set file.<path> <value>`, the owner's words as `--reason` and `--by owner`. With no owner present,
   `create` and `complete in place` run and no answer is recorded.

## Steps

### Generic

1. **Baseline.** List every workflow job and step with its command, `continue-on-error`, `|| true`, `if:` guard
   and `needs`. List the local verbs and what each runs. Write both as a table in the working notes: this is the
   diff between local and CI.
2. **Trigger (CI-01).** Confirm `pull_request` (or the provider's equivalent). Add it only if missing.
3. **Parity (CI-02, CI-03).** For each local verb the gate needs (`check` composes the read-only ones), make the
   CI step run it. In a wrapper repository: edit the wrapper first so it calls the verb, run the wrapper locally,
   then change the workflow only where a step is missing or must be renamed. A wrapper uses only CI's own
   variables or the names the example env file lists. "`EXEC-04` Env-var inventory complete" reads each
   `${VAR}` in a shell script. Every CI command must exist
   locally; a CI-only step (an image scan, a deploy) is named so (`CI-only: ...`) and listed in the CI doc.
   Complete an existing CI doc in place (Inputs 7). Add the list where the doc names its CI steps. Keep every
   owner line.
   - Call a verb on one `run:` line in the runner's own form (`make security`, `npm run security`). The engine
     follows such a line to the verb's command. So "`TOOL-04` Dependency / security scan verb" still finds the
     scan in CI, and "`TOOL-06` Commit convention enforced" the commit check. Neither reads a wrapper script, so
     a wrapper hides both: with wrappers, tell the owner. "`CI-02` Local↔CI parity" reads a wrapper, one script deep.
   - When the CI doc is the root README, list the CI-only steps as prose or a table, not in a fenced block.
     "`EXEC-06` Documented commands resolve" reads every fenced command in the README, and a CI-only one does not
     resolve locally. Write no stub word such as `TODO` there: "`HYG-01` README present and non-placeholder" reads
     the whole file.
4. **Honest scans (CI-04).**
   - A placeholder that prints "skipped" and exits 0 is replaced by the real scan or deleted with the reason
     recorded. Never leave a green no-op.
   - A step that cannot block yet because of existing debt stays non-blocking **only if** all of these hold.
     Its job is outside the merge gate's `needs`. Its name says so (for example `Scan (report-only)`). It writes
     the finding count to the job summary. The count and a review date are committed in the repository. They go
     in the step's row of the CI doc (step 3), or stay in the comment `configure-quality-tools` wrote beside the
     step. The state file records them too, but a later audit cannot see it.
   - That count is the scan's baseline: the measured count, which only goes down. With
     `scan.count_compare=block` (the default), a scan-count compare guards it. The compare runs as a blocking
     step in a job the merge gate's `needs` lists, never in the report-only job. It fails when a count rises.
     [`add-baselines-and-ratchet`](add-baselines-and-ratchet.md) adds it with the counts file (its step 4). The
     scan step itself stays report-only while the findings exist; at zero it blocks, inside `needs`.
   - A blocking scan with debt uses an ignore list with a reason and an expiry per entry, so the gate blocks on
     new findings only.
   - Do not weaken a gate that already blocks.
5. **Merge gate.** The aggregate job (the one the platform requires) lists every blocking job in `needs`, runs
   `if: always()`, and fails on anything but success or skipped. A report-only job stays outside `needs`; the
   job that runs its scan-count compare is inside. Do not rename the job; a rename silently un-requires it.
6. **Branch-protection record (CI-04).** Commit a short page in `docs/` (or the repository's CI doc): mechanism,
   required check name, up-to-date setting, bypass actors, the date the owner confirmed, and the exact read-only
   command that re-checks it. If the platform cannot enforce a required check (plan limitation), the page says
   so and lists the mitigations; the check is then recorded `partial` (see Continue on error), never `done`.
   Put `branch-protection` in
   the page's path, such as `docs/branch-protection.md`, or extend that page if `add-repo-hygiene` wrote it. The
   check "`HYG-11` Branch protection declared as code" finds the record by that name only. Extend an existing
   page in place (Inputs 7): add the fields it lacks and keep every owner line.
7. **Workflow lint (CI-05).** Add the chosen linter to the local surface (the route from Inputs 6). Run the same
   command in CI as a blocking step, beside the gate. By default both actionlint and zizmor run, locally and in
   CI; a repository that runs one already gets the other. Prefer calling the local command over a third-party
   `uses:` action; an action needs the owner's approval. Fix what the linter reports in the workflows you edit.
   Record older findings as debt, as for scans. Lint every workflow you changed before pushing. Edit workflows
   only in a PR. A fix keeps the line that reads the pull request's source branch (`github.head_ref`) outside a
   `group:` or `ref:` key. "`HYG-11` Branch protection declared as code" reads that line for the source-branch
   rule.
8. **Secret scan (SEC-02).** Run the scanner that the secrets theme found or wired (`scanner.secrets`) over the
   full tree, as a blocking CI step. It guards "`SEC-02` No key-shaped strings in tracked files" against a new
   hit. It also passes "`SEC-04` Secret scanner wired in a hook or CI". A CI step that already runs the scanner
   stays: check only that it blocks. With `scanner.secrets=none`,
   the owner opted out: add nothing, and say in the note that no CI step guards SEC-02.
   - **Local command first.** Add a runner target named `secrets` (`make secrets`, `npm run secrets`, a Taskfile
     task) when no local command runs the scanner. For a gitleaks pinned by the secrets theme, the target runs
     the pin from the root: `go tool gitleaks dir . --redact --no-banner`, or the pin's own run. It writes no
     version: "`EXEC-08` Tool versions visible to dependency automation" reads a runner file for a literal one.
     gitleaks reads the baseline file `.gitleaksignore` at the root, so only a new hit fails.
   - **CI step.** One `run:` line calls the target, in a job the merge gate's `needs` lists (step 5). No
     `continue-on-error`, no `|| true`. Set up the toolchain the pin needs as the gate's other jobs do, such
     as `actions/setup-go` with `go-version-file` set to the tool module's `go.mod`. Use the repository's existing
     pin for the action. No version literal in the workflow, and no third-party scanner action.
   - **Tracked files only.** A CI checkout holds no ignored file. A local run reads ignored files too, such as a
     real `.env`. Run the target locally in a clean worktree, as Step 7 of the secrets theme does. Say so in the
     CI doc.
   - **A moved baselined hit.** An edit above a baselined hit changes its line, so its fingerprint no longer
     matches and the scan fails. Regenerate that fingerprint with the scanner's own command in the same change,
     and list it for the owner by path and line.

### GitHub Actions and Gradle

Profile: [`stacks/java.md`](../../audit/stacks/java.md#boundaries). CI usually runs the build and the tests as separate
wrappers. Make the test wrapper (or a new `check` wrapper) run `./gradlew check`, so formatter, static analysis
and tests run as locally. Lockfile-based dependency scan: the scanner reads the committed lockfile; no Gradle
plugin is needed. Keep the image scan (if any) separate from the dependency scan and name it report-only while
its accepted count is recorded.

### GitHub Actions and multi-app Node

Profile: [`stacks/typescript-node.md`](../../audit/stacks/typescript-node.md#boundaries). With a per-app layout
(`layout.command_runner`) there is no root `check`: each app's job runs that app's `format:check`, `typecheck`,
`lint` and `test` verbs through the wrapper, with the same flags as local. A verb that is a ratchet locally
(changed files, strict-clean list) is the same ratchet in CI. `npm audit` with the high threshold is the
`security` verb; while findings exist it is report-only by the rule above. A test suite gated by an environment
flag runs in CI by default (set the flag in the wrapper), and any text saying it stays skipped is corrected.

Lessons from the multi-app Node application (IR07.3):

- The wrapper runs the same three steps as the app's `check` (`format:check`, `typecheck`, tests), each in its own
  `echo "==> ..."` block, so a failure names the step. The changed-files ratchets need the merge-base, so every job
  that runs them checks out with `fetch-depth: 0` (the default shallow clone makes them fail or pass vacuously).
- Point `setup-node` at each app's own `.nvmrc` (`node-version-file`), one source of truth per app.
- A report-only audit step keeps the script's non-zero exit (the step shows its real outcome) and
  `continue-on-error` keeps it out of the gate. The script writes the counts per severity to
  `GITHUB_STEP_SUMMARY` when it is set; test that locally with `GITHUB_STEP_SUMMARY=/tmp/x.md`. An image scan
  needs Docker and the built image, so its first count comes from the pull request's own CI run, not from the
  session. The scan-count compare reruns the audit in its own job inside the merge gate's `needs`, so a rise in
  a count blocks while the audit step stays report-only.
- A finding's second clause can be stale while the first stands (here: the test flag already defaulted to on).
  Mark the clause stale in the item's note; do not rewrite the finding.
- A README table row you add counts against any Markdown lint baseline. Keep new rows under the line limit and put
  longer notes in a wrapped paragraph.

## Commits

| # | Commit | Checks | Kind |
|---|---|---|---|
| 1 | Pull-request trigger (only when missing) | `CI-01` | wiring |
| 2 | Wrapper calls the local verb (only with wrappers) | `CI-02` | wiring |
| 3 | Workflow steps run the verbs; CI-only steps named so | `CI-02`, `CI-03` | wiring |
| 4 | CI doc lists the CI-only steps, added in place, every owner line kept | `CI-03` | hand |
| 5 | Real scans for placeholders; report-only names on debt steps, each with its measured count and review date committed beside it (only when needed) | `CI-04` | wiring |
| 6 | Scan ignore list, a reason and expiry per entry (only for a blocking scan with debt) | `CI-04` | config |
| 7 | Merge gate: `needs`, `if: always()`, the result check | `CI-04` | wiring |
| 8 | Branch-protection record: a new page, or an existing one completed in place, every owner line kept | `CI-04` | hand |
| 9 | Workflow-linter version pins (actionlint and zizmor by default), with the lockfile when a pin adds a dev dependency | `CI-05` | config |
| 10 | Fixes the linters report in the edited workflows | `CI-05` | hand |
| 11 | Local workflow-lint command that runs actionlint and zizmor (one only on the owner's opt-out) | `CI-05` | wiring |
| 12 | Workflow-lint CI steps: actionlint and zizmor, both blocking | `CI-05` | wiring |
| 13 | Local `secrets` target: the secret scanner at its one pin over the full tree (only when no local command runs it; not with `scanner.secrets=none`) | `CI-02`, `SEC-02` | wiring |
| 14 | Secret-scan CI step that calls the `secrets` target, blocking, in the merge gate's `needs` (not with `scanner.secrets=none`) | `CI-03`, `CI-04`, `SEC-02`, `SEC-04` | wiring |

Commits 13 and 14 write no version: the pin stays where the secrets theme put it. The scan-count compare that
guards a report-only scan is a commit of the baselines theme (its rows 18 and 19), not of this one.

## Continue on error

- Existing scan findings: counted once with the real scan. They are recorded as debt on the item (`partial`) with
  count, mechanism (ignore file or report-only step) and review date. A report-only step's count and review date
  are also committed in the repository (step 4). The step cannot get worse: a blocking scan fails on new findings.
  A report-only step's count is guarded by the scan-count compare, which blocks the merge when the count rises.
  Only with the owner's `scan.count_compare=report` does the step only print the count. Never mass-fix, suppress
  or raise an ignore list without a reason and expiry per entry.
- Local verbs that are ratchets or report-only (T1) stay so in CI.
- The secret scan fails on a hit that is not in the baseline file: the step stays blocking. Hand the path and
  line to the owner; never print the value. A hit enters the baseline file only with the owner's yes.
- A plan that cannot enforce required checks: item `partial` with
  `--debt "what=required checks the plan cannot enforce,count=N"` and that reason in the note.

## Verification

| Check | Command or file | Expected |
|---|---|---|
| CI-01 | Read the workflow's trigger block | A pull-request trigger |
| CI-02 | Read each CI step and wrapper; run the wrapper locally | Every verb CI runs is the local verb with the same arguments; local run is green |
| CI-03 | `grep -n "continue-on-error\|\|\| true" .github/workflows/*.yml scripts/ci/*.sh` plus the step list; `git diff <base> -- <the CI doc>` for a doc that existed | Every CI-only step is named so and listed in the CI doc. An existing doc's diff only adds lines, apart from a line the owner said yes to |
| CI-04 | The same grep; the job summary of a CI run; the branch-protection record; `git diff <base> -- <the record>` for a page that existed | No swallowed gating command. Every non-blocking step says report-only, and the repository holds its count and review date. The record names the required check, or says protection cannot be enforced. An existing record's diff only adds lines, apart from a line the owner said yes to |
| CI-04 (scan count) | After the baselines theme: the scan-count compare step, its job and the merge gate's `needs`; the report-only scan step | The compare step blocks, and its job is in `needs`; the scan step says report-only and stays outside `needs`. With `scan.count_compare=report`, no compare step |
| SEC-02 (CI) | Run the `secrets` target in a clean worktree; read the CI step and the merge gate's `needs` | The scan exits 0 with the baseline file and fails on a fake token added in a scratch worktree; the step blocks; the scanner version is written in the tool manifest only |
| SEC-04 | Re-run the audit's `SEC-04` | `PASS`, and its summary names the scanner and the workflow |
| CI-05 | Run the local workflow-lint command; read the CI steps | Both linters (actionlint and zizmor, unless the owner opted out to one) run locally and in CI and are clean on the edited workflows; the engine reads CI-05 `PASS` |

"`CI-02` Local↔CI parity" reads a wrapper script one script deep. "`CI-03` CI-only steps flagged" reads `run:`
text only. After a correct wrapper-based fix a re-audit can still read CI-03 wrongly (a known engine defect). It can
read CI-02 wrongly when a wrapper reaches the verb through a second script. CI-04 needs the platform confirmation.
Say so in the pull request body; the close-out comparison (`SKILL.md` Stage 5) labels the move.

## Rollback

`git revert` the commits, newest first: the workflow-lint CI step and local command before the linter pin. The pin
carries its lockfile, so "`EXEC-02` Lockfile committed and consistent" holds after the revert. The other commits
revert alone. Revert the secret-scan CI step before its `secrets` target, and both before the secrets theme's pin
and baseline file. A reverted scan returns to its prior state,
but a reverted placeholder is a green no-op again: record that in the PR.

## Do-not-do

- Do not add a third-party `uses:` action without owner approval; do not install a scanner the owner has not
  approved.
- Do not rename the merge-gate job, drop a job from its `needs`, or lower a gate that already blocks.
- Do not leave a green no-op (a step that prints "skipped" and exits 0), and do not hide debt: a non-blocking
  step says so in its name.
- Do not claim a required check exists without the owner-supplied evidence; do not mark CI-04 `done` where the
  platform cannot enforce it.
- Do not edit workflows outside a PR, or beyond the scope of `ci.edits_authorised`.
- Do not mass-fix findings the scan reveals.
- Do not pin a second secret scanner or write its version in a workflow: run the one pin of the secrets theme.
- Do not rewrite the CI doc or the branch-protection record, or delete an owner line in either; add lines in
  place only.

## State updates

Beyond the shared lines in [Stage 3](../SKILL.md#stage-3-apply) (`in_progress`, the theme rows) and
[Stage 4](../SKILL.md#stage-4-close-the-theme) (the ending):

```bash
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-command "<wrapper or grep>" --verification-result "<result>"
python3 implement/tools/progress.py set-status F-nnn partial --workspace <workspace> --phase <phase> \
  --debt "what=dependency findings,count=<n>,baseline=<file>" --note "<report-only step, review date>"
python3 implement/tools/progress.py pref set ci.shape <wrappers-call-verbs|direct> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set ci.edits_authorised <value> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set ci.workflow_linter <actionlint+zizmor|actionlint|zizmor|check-jsonschema|...> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
# One answer per prose file (Inputs 7), such as the branch-protection record:
python3 implement/tools/progress.py pref set file.docs.branch-protection.md complete \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
```
