# Playbook: `add-repo-hygiene`

> Theme T8 (hygiene and index freshness). Follows the anatomy in [`README.md`](README.md). Written in IR11.1;
> applied and corrected on a Gradle repository (IR11.2) and a multi-component Node repository (IR11.3). Its sibling
> [`register-index`](register-index.md) owns the index checks of the same theme.

## Goal

The repository tells a newcomer, human or agent:

- who owns what (CODEOWNERS);
- how to contribute (README, CONTRIBUTING, pull-request and issue templates);
- how people treat each other, and how to report a problem (CODE_OF_CONDUCT);
- how to report a vulnerability (SECURITY);
- how releases happen: a release-process page for a repository that releases, and a changelog. The release tool
  writes the changelog; with no release tool, a keep-a-changelog skeleton is the default;
- where the rules for merging live (the rules as code, and a branch-protection page that summarises them).

Each new file starts from its full greenfield template, is true against the repository, and sits where the audit
reads it. A file that exists stays the owner's: it is completed in place and keeps every owner line.

**The rule this playbook enforces: start each new page from its full template, and never reword it.**

Take the file from [`greenfield/templates/`](../../greenfield/templates/). Fill each of its slots from the
repository's own facts. Remove only a whole section that does not apply to this repository, such as a paragraph that
names a tool the repository does not use. Do not reword, shorten or summarise the text that stays. The template
holds the full practice, and a rewording drops part of it that nobody chose to drop. A value the playbook cannot
know is a slot too: a mailbox, a response time, a second reviewer. It becomes a named placeholder plus an owner
action in the state, never an invented contact. The tool
[`render_template.py`](../tools/render_template.py) renders the release-process page and the pull request
template: it fills their slots and removes whole sections and items (Steps 4 and 6).

**A file that exists.** The hygiene pages and templates follow the
[rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes), with one item per file (Inputs
9). The full-template start above is the rule's `create` path. These files are `CONTRIBUTING.md`, `SECURITY.md`,
`CODE_OF_CONDUCT.md`, the release-process page, `CODEOWNERS`, and the pull request and issue templates. An existing
one is completed in place by default: it gets what it lacks from the template, word for word. A fuller rewrite is
made only when the owner accepts the whole diff (Step 10). `CHANGELOG.md` is history: it is complete-only, never
rewritten. The dependency-update file, the ruleset files and the source-branch job are config: they keep the rules of
Steps 7 and 8.

## Checks resolved

| Check | Rubric | What this playbook does for it |
|---|---|---|
| HYG-01 | [13-repository-hygiene.md](../../audit/checks/13-repository-hygiene.md#hyg-01--readme-present-and-non-placeholder) | A root README of at least 200 characters of body, no placeholder marker, not a bare title; written from the repository's own files |
| HYG-02 | [13-repository-hygiene.md](../../audit/checks/13-repository-hygiene.md#hyg-02--codeowners-present) | A `CODEOWNERS` file at `.github/` with a default rule, the existing path rules kept, and a commented-out second-reviewer placeholder |
| HYG-03 | [13-repository-hygiene.md](../../audit/checks/13-repository-hygiene.md#hyg-03--pull-request-template-present) | A `.github/pull_request_template.md` started from the full `PULL_REQUEST_TEMPLATE.md` template, with the repository's own commands in its slots (Step 4); an existing template is completed in place with the items it lacks (Inputs 9) |
| HYG-04 | [13-repository-hygiene.md](../../audit/checks/13-repository-hygiene.md#hyg-04--issue-templates-present) | At least one file under `.github/ISSUE_TEMPLATE/` (bug report, feature request) |
| HYG-05 | [13-repository-hygiene.md](../../audit/checks/13-repository-hygiene.md#hyg-05--contributing-present) | A `CONTRIBUTING` document naming the repository's own setup, gate, branch and review flow |
| HYG-06 | [13-repository-hygiene.md](../../audit/checks/13-repository-hygiene.md#hyg-06--security-present) | A `SECURITY` document: how to report privately, with owner-supplied contact values as a named placeholder |
| HYG-07 | [13-repository-hygiene.md](../../audit/checks/13-repository-hygiene.md#hyg-07--changelog-present-and-recent) | A keep-a-changelog skeleton by default when no release tool writes the changelog and none exists; a changelog the release tool writes is not hand-written; an existing changelog is completed only, never rewritten (Step 6) |
| HYG-08 | [13-repository-hygiene.md](../../audit/checks/13-repository-hygiene.md#hyg-08--release-process-documented) | For a repository that releases, a release-process page (name contains `release`) started from the full `RELEASE_PROCESS.md` template, with each section that does not apply removed whole (Step 6) |
| HYG-09 | [13-repository-hygiene.md](../../audit/checks/13-repository-hygiene.md#hyg-09--dependency-update-automation-configured) | An update entry for each detected ecosystem, no `target-branch` beside `ignore` or `groups`, and the update policy: weekly and grouped with a cooldown and an open-PR limit by default, another only on the owner's ask (Step 8) |
| HYG-10 | [13-repository-hygiene.md](../../audit/checks/13-repository-hygiene.md#hyg-10--license-present) | Verification only; the playbook never chooses a licence |
| HYG-11 | [13-repository-hygiene.md](../../audit/checks/13-repository-hygiene.md#hyg-11--branch-protection-declared-as-code) | The rules declared as code (GitHub ruleset files, or the repository's Terraform), a source-branch check for a two-branch model, and a page that summarises them (Step 7) |
| HYG-13 | [13-repository-hygiene.md](../../audit/checks/13-repository-hygiene.md#hyg-13--contributing-rules-written) | Improves a `CONTRIBUTING` file that exists: for each missing item (a setup link, the gate and its CI line, the branch, commit and pull-request rules), proposes a line from the repository's facts and adds the ones the owner accepts (Step 9). The file itself is `HYG-05`'s |

**Where a file counts.** The checks read the repository root, `.github/`, `.gitlab/` and `docs/` (HYG-10 and HYG-01:
the root only). A file inside a component's directory does not count, so a component README does not close HYG-01,
and nothing under a carried-data directory (`templates/`, `examples/`, `fixtures/`) counts at all. Write each file at
one of those places.

**What the engine does not check.** HYG-02 reads presence only. The engine does not compare CODEOWNERS paths with
the deny list, and the playbook never claims it does. A model that notices a disagreement writes it up as its own
observation.

## Preconditions

- The shared procedure in `SKILL.md` applies: [Stage 3](../SKILL.md#stage-3-apply) (state read first, drift first,
  worktree, one item at a time) and [Stage 4](../SKILL.md#stage-4-close-the-theme) (engine re-check, gate, ending).
- **T6 done or `partial`.** The README and CONTRIBUTING link to the documentation home and the style guide that
  [`establish-docs-contract`](establish-docs-contract.md) set up. T7 done or `partial`: CONTRIBUTING and the
  release-process page must agree with the `AGENTS.md` branch and release sentence
  ([`adapt-agents-md`](adapt-agents-md.md)).
- **Drift** ([Stage 3](../SKILL.md#stage-3-apply), step 2): a `CODEOWNERS` added with the CI work, or a
  `branch-protection` page written with the CI runbook, closes an item without the state knowing. An existing file is
  never replaced by a template.
- **Detect before writing.** For each file, list what exists at the four locations, then read it. An existing
  `CONTRIBUTING` may be generic, or name a flow this repository does not use. It is completed in place or rewritten
  with the owner's yes (Inputs 9), never overwritten.
- Preferences this playbook reads, when present:

| Key | Effect |
|---|---|
| `github.owner_handle` | The handle CODEOWNERS and the SECURITY text name. Absent: ask (Inputs 3) |
| `codeowners.default` | `owner-owns-all` (default rule `*` for the owner) or a path-by-path map the owner supplied |
| `security.disclosure` | `github-private-reporting` (default), `mailbox`, or `private-contact` for a private repository |
| `ci.commit_rule`, `commit.convention` | What CONTRIBUTING and the PR template say about titles and messages |
| `ci.branch_protection`, `ci.branch_protection_runbook` | The protected branches, the required check and approvals (Inputs 4); whether the rules are enforced or only recorded; who may change the setting |
| `agents_md.release_tags` | `never-tag-or-release` means the release page says agents never tag |
| `format.mass_reformat` | `no`: new Markdown only, no reformatting of existing pages |
| `deps.update_policy` | `weekly-grouped` (default): weekly version updates, minor and patch grouped, a cooldown and an open-PR limit. `security-only`, `security-and-minor` or `all` only when the owner asks: which pull requests the dependency-update tool opens (Inputs 2, Step 8) |
| `contributing.content` | `suggest` (default): propose each missing contributing item. `suggest-and-move`: also offer to move Git rules that live elsewhere into `CONTRIBUTING.md`. `skip`: leave the file as it is (Inputs 5, Step 9) |
| `changelog.skeleton` | `yes` (default) or `no`: whether Step 6 writes the keep-a-changelog skeleton when no release tool writes the changelog and none exists (Inputs 6) |
| `file.<path>` | The owner's answer for one hygiene page or template: `create` (default when it is missing), `complete` (default when it exists), `rewrite` or `none` (Inputs 9, [state contract](../state.md#files-a-playbook-writes)). `file.changelog.md` has no `rewrite` |

## Inputs to ask

No tool is installed. Ask once, as one batch. The playbook starts every new file below from its full template.
The templates are in [`greenfield/templates/`](../../greenfield/templates/): `SECURITY.md`, `CONTRIBUTING.md`,
`CHANGELOG.md`, `RELEASE_PROCESS.md`, and `github/` for `CODEOWNERS`, the pull-request template and the issue
templates. The playbook fills the slots from the repository's own facts and removes only whole sections that do not
apply. It shows the files together and takes one review. The owner is asked only for
the policy files, the changelog opt-out, one item per hygiene file (Inputs 9) and, when the repository shows no
release, whether it releases. Nothing else is asked:

1. **Show the batch.** The list of files to create or change, each with the check it closes and whether it already
   exists. For a new file, name the template it starts from and each whole section removed, with the reason. For an
   existing file, show its item of Inputs 9. Offer item-by-item review only if the owner asks for it.
2. **CODEOWNERS (HYG-02).** Confirm the owner handle for this repository, even when the state holds one for another
   repository: a handle is per repository. Default shape: keep the existing path rules, add a default `*` line for the
   owner, and add the second-reviewer line as a comment. **Required code-owner review stays off** when the branch
   rules require no approval. It stays off with one owner too: it would block every pull request. The file then only
   routes review requests, and its first lines say so:

   ```text
   # Code owners: the host asks these people to review a change to the matching paths.
   # No approval is required, so this file routes review requests; it does not block a merge.
   ```

   The playbook never enables required code-owner review. It never edits the host's setting: GitHub's "Require
   review from Code Owners" or GitLab's "Code owner approval".
   **Dependency updates (HYG-09).** When HYG-09 has an item, show the update policy in the same batch. The default
   is `deps.update_policy=weekly-grouped`: weekly version updates, the minor and patch updates of each ecosystem in
   one pull request, a 7-day cooldown and at most 5 open pull requests (Step 8). Nothing is asked. Record
   `security-only`, `security-and-minor` or `all` only when the owner asks for it, with the owner's words as the
   reason. It is the owner's choice: the audit never marks a policy down.
3. **SECURITY (HYG-06).** Ask for the mailbox and the response time. If the owner has not supplied them, write the
   document with the placeholder `TODO(owner)` where each value goes. The disclosure path by repository kind:
   - **Public repository:** GitHub private vulnerability reporting, plus the placeholder for a mailbox and a response
     time.
   - **Private repository:** "report privately to the repository owner", no public-disclosure promises, no response-time
     promise unless the owner states one.

   Either way record two owner actions as a note on the item (`--note "owner action: ..."`) and list them in the
   pull request body: "enable private vulnerability reporting in the repository settings" (an agent can neither
   read nor set it), and "fill the `TODO(owner)` values". The `TODO(owner)` placeholders make HYG-06 `FAIL` until
   the owner fills them.
4. **Branch protection (HYG-11).** When HYG-11 has an item, confirm in the same batch: the protected branches
   (default: the default branch, plus the integration branch when the state or `AGENTS.md` names one), the required
   status check (default: the gate job's `name:` as the workflow writes it), and the approval count (default `0` with
   one owner). Record the answer in `ci.branch_protection`.
5. **Contributing content (HYG-13)** (`contributing.content`). Ask when HYG-13 is `PARTIAL` or `FAIL` and a
   contributing file exists. It is part of the contributing file's `complete in place` item (Inputs 9). One
   question, default first: a. Propose a line for each missing item and add the ones
   you accept (default); b. do the same, and offer to move branch, commit and pull-request rules that live in
   another file (for example `CONVENTIONS.md` or `AGENTS.md`) into `CONTRIBUTING.md`, with a link left behind;
   c. skip: the file stays as it is. Without a contributing file, HYG-13 is `UNKNOWN` and HYG-05 owns the finding.
6. **Changelog skeleton (HYG-07)** (`changelog.skeleton`). Show it in the batch only when no release tool writes the
   changelog and no changelog file exists. A release tool's changelog is never seeded (Step 6).
   - a. **Write the skeleton (default).** Record `changelog.skeleton=yes`. Step 6 writes `CHANGELOG.md` from the
     template.
   - b. **No.** Only when the owner asks for it. Record `changelog.skeleton=no`, with the owner's words as the
     reason. HYG-07 stays as the audit found it.
7. **Release-process page (HYG-08).** Show in the batch whether the repository releases, and the file that shows
   it (Step 6). A repository that releases gets the page from the full template, and nothing is asked. The batch
   names each whole section removed, with the reason (item 1). With no sign of a release, ask one question:
   - a. **Yes, it releases.** The owner names the release tool, the release branch and who merges the release
     pull request. Step 6 writes the page from the template with those facts.
   - b. **No (default).** Write no page. Record the owner's words with `progress.py skip`. HYG-08 stays as the audit
     found it.
8. **Everything else** is derived, not asked. The README comes from the repository's files. CONTRIBUTING comes from
   the gate and the PR rules in `AGENTS.md`. The pull request template starts from its full template, with no
   question beyond its Inputs 9 item. Its slots come from the gate and the PR and commit rules in the state
   (Step 4). The batch names each whole item removed from it, with the reason (item 1).
9. **One item per hygiene file** (`file.<path>`). Each file below follows the
   [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes). Ask one item for each one the theme
   writes, in the batch of item 1:

   | File | `create` (missing) | `complete in place` (existing, the default) | `rewrite (diff attached)` (existing) |
   |---|---|---|---|
   | `CONTRIBUTING.md` (HYG-05) | The full template (Step 5) | The numbered sections it lacks, and the HYG-13 items (Inputs 5, Step 9) | The file in the template's sections (Step 10) |
   | `SECURITY.md` (HYG-06) | The full template, owner values as `TODO(owner)` (Inputs 3) | The reporting path, supported versions and `TODO(owner)` values it lacks (Step 5) | The file in the template's sections (Step 10) |
   | `CODE_OF_CONDUCT.md` | The Contributor Covenant, its contact as `TODO(owner)` (Step 5) | The reporting contact, scope and enforcement it lacks (Step 5) | The Contributor Covenant in place of the old file (Step 10) |
   | Release-process page (HYG-08) | The rendered template (Step 6) | The sections of the rendered template it lacks (Step 6) | The rendered template in place of the old page (Step 10) |
   | `CODEOWNERS` (HYG-02) | The template's shape (Inputs 2, Step 3) | The header, the default `*` line and the second-reviewer comment it lacks (Step 3) | The file in the template's order, every path rule kept (Step 10) |
   | Pull request template (HYG-03) | The rendered template (Step 4) | The headings and checklist items of the rendered template it lacks (Step 4) | The rendered template in place of the old one (Step 10) |
   | Issue templates (HYG-04) | Bug report and feature request (Step 4) | The sections of the template it lacks (Step 4) | The file in the template's sections (Step 10) |
   | `CHANGELOG.md` (HYG-07) | The skeleton (Inputs 6, Step 6) | The title and format lines it lacks, above the first entry (Step 6) | Never: the changelog is history, complete-only |

   Attach the whole diff of a rewrite to its item. Record each answer with `pref set file.<path> <value>`, the
   owner's words as `--reason` and `--by owner`. The key comes from the file's path, as the
   [state contract](../state.md#files-a-playbook-writes) says: `file.contributing.md`, `file.security.md`,
   `file..github.codeowners`. A refused item is `none`: the file stays as it is. With no owner present, only `create`
   and `complete in place` run, and no answer is recorded. Note the rewrite you would offer on the item.

## Steps

### Generic

1. **Baseline.** Run the audit launcher for HYG-01 to HYG-11 and HYG-13. Build the table "check, location found, verdict,
   action".
   Close every present item as `done` with the file as evidence. A check that passes and has no item gets no state
   entry, only a line in the pull request body ([Stage 3](../SKILL.md#stage-3-apply), step 5). Name each new file by
   this repository's own convention: look at the neighbouring file names, the casing of existing root
   files, and `AGENTS.md` and CONTRIBUTING first, and follow them (for example `docs/branch-protection.md` beside other
   kebab-case pages).
2. **README (HYG-01).** Skip when a root README exists and passes. Otherwise write about 40 lines, from the
   repository's own files only (manifests, `AGENTS.md`, the docs index, the scripts, the CI files): what the repository
   is, its components, how to start and test it through the documented commands, where the docs live (link the docs
   home), and the PR rules. At least 200 characters of body text, no `todo`, `tbd`, `placeholder`, `coming soon` or
   `fill this in` anywhere in it, more than a title. Do not copy another repository's description. A proprietary
   repository may describe itself in full; an open-source one describes only what is in it. The README is one more page
   to keep true, so link to the docs rather than restate them. Copy each fenced command from a verb or script that
   exists. The check "`EXEC-06` Documented commands resolve" reads every fenced command in the root README.
3. **CODEOWNERS (HYG-02).** Create the file as Inputs 2 says. Put it where the host reads it:
   `.github/CODEOWNERS` on GitHub, `.gitlab/CODEOWNERS` on GitLab. An existing file at the root or under `docs/`
   stays where it is. Complete it in place by default (Inputs 9). Add the routing-only header, the default `*` line
   and the second-reviewer comment it lacks. Keep every existing path rule and comment.
   Verify each path in a rule exists (`test -e`). An owner rule for a path that is gone is a note, not a deletion.
4. **PR template and issue templates (HYG-03, HYG-04).** Create `.github/pull_request_template.md` when the
   repository has none. An existing template, whatever its name or case, stays where it is. Complete it in place by
   default (Inputs 9). Render the template as below. Then add each heading and checklist item it lacks, word for
   word. Keep every owner line. Replace it only when the owner accepts the whole diff (Step 10).

   Start the new file from the full greenfield
   [pull request template](../../greenfield/templates/github/PULL_REQUEST_TEMPLATE.md), as the rule at the top of
   this playbook says. Never write a short checklist in its place.

   - **Keep the done-report headings.** The file opens with "What changed", "How it was checked" and "What was not
     done", as the template does.
   - **Fill the slots.** Each command the template names is a slot: write the repository's own gate and security
     commands, in the checklist and in the example under "How it was checked". So are the paths of the style guide,
     the ADR policy and the ADR index.
   - **Remove whole items that do not apply.** Remove a checklist line that is false for the repository, for
     example the TypeScript line in a Python repository, the security line with no security command, or the ADR line
     where the repository keeps no ADRs. Remove "Type of Change" whole when the repository has no commit-type rule.
     Never reword or shorten a line that stays. Name each removed item in the batch (Inputs 1).

   Render the file with [`render_template.py`](../tools/render_template.py), never by hand. Write it into the
   workspace, the folder of the audit report, then copy it into `.github/`:

   ```bash
   python3 implement/tools/render_template.py pull-request-template \
     --set check_command="make check" --set security_command="make security" \
     --set style_guide_path=docs/STYLE_GUIDE.md --set adr_policy_path=docs/ADR_POLICY.md \
     --set adr_index_path=docs/adr/README.md --drop-item 'No `any`' \
     --out <workspace>/pull_request_template.md --target <repo>
   ```

   The five slots are the gate command, the security command and the three paths. `--drop-item TEXT` removes the
   list item whose text starts with `TEXT`. `--drop-section HEADING` removes a whole section, such as "Type of
   Change". A slot that holds no value exits 2 and writes nothing. A slot in a removed part needs no value.

   Add `.github/ISSUE_TEMPLATE/bug_report.md` and `feature_request.md`, or their YAML forms. The check reads the
   directory, not the format. Name the real commands. Do not add a `config.yml` that disables blank issues unless
   the owner asks. An existing issue template is completed in place with the template's sections it lacks, as
   Inputs 9 says. A new form beside it is not needed.
5. **CONTRIBUTING and SECURITY (HYG-05, HYG-06).** CONTRIBUTING: where the setup is (link, do not restate), the gate
   command, the branch and PR flow as the repository actually runs it (squash into the integration branch, who merges),
   the title rule, and where `AGENTS.md` fits. Write a new CONTRIBUTING at the root, even when other pages live under
   `docs/`. The check "`TST-04` Fast path documented" reads it only there.
   An existing one is completed in place by default (Inputs 9). Add each numbered section of the template it lacks,
   from the repository's facts. Step 9 adds the HYG-13 items.
   SECURITY: as Inputs 3. An existing one is completed in place. Add the private reporting path, the supported
   versions and the `TODO(owner)` values it lacks. Keep every contact and promise the owner wrote.

   **Code of conduct.** No check reads it, but the playbook writes one by default, at the root. A new file is the
   Contributor Covenant, version 2.1, unreworded (`www.contributor-covenant.org/version/2/1/code_of_conduct/`).
   Confirm the text on that page before you copy it. Its one slot is the enforcement contact. Write `TODO(owner)`
   there and record the owner action, as for SECURITY. An existing code of conduct is completed in place. Add the
   reporting contact, the scope or the enforcement steps it lacks. Keep every owner line. The owner may refuse the
   file (`file.code_of_conduct.md=none`).
6. **CHANGELOG and release process (HYG-07, HYG-08).** Find out who writes the changelog:
   - **A release tool writes it** (`release-please-config.json`, `.releaserc*`, `changesets`, a release workflow that
     mentions `CHANGELOG`): do not hand-write or seed `CHANGELOG`. The tool creates it at the first release; a seeded
     file risks a malformed first entry. HYG-07 stays `partial` with the debt "no changelog until the first release
     is cut" and the revisit trigger "first release pull request merged". The check reads the file's last commit
     within 365 days of `HEAD`, so it recovers by itself once the tool commits.
   - **No tool:** by default (`changelog.skeleton=yes`; not with `no`), write the keep-a-changelog skeleton as
     `CHANGELOG.md` at the root. Adapt the [template](../../greenfield/templates/CHANGELOG.md): keep the title and
     the format lines, and drop the line that names Release Please. The repository adds one entry per release.
     An existing changelog is never overwritten, rewritten or moved, whatever its name or form.
   - **An existing hand-kept changelog is complete-only.** It is history. Add only the title and format lines it
     lacks, above the first entry. Never change, reorder or delete an entry, and offer no rewrite (Inputs 9). A
     changelog a release tool writes is not touched at all.
   - **Release automation** (a release tool, a release workflow) is offered only, never added by default. Name it as
     an option in the pull request body.

   The greenfield scaffold already ships `CHANGELOG.md`, with Release Please writing it, so it has no such default.

   **The release-process page** ("`HYG-08` Release process documented") is for a repository that releases. A
   repository releases when one of these exists:

   - a release tool's config: `release-please-config.json`, `.releaserc*` or `.changeset/`;
   - a workflow that tags, creates a release or publishes a package;
   - a version tag (`git tag --list`);
   - a changelog with version entries;
   - a publish setting in a manifest, such as `publishConfig` in `package.json`.

   With none of them, ask the owner (Inputs 7). Without the owner's yes, write no page.

   Start the page from the full [`RELEASE_PROCESS.md`](../../greenfield/templates/RELEASE_PROCESS.md) template, as
   the rule at the top of this playbook says. Never write a short summary in its place. A workflow file named
   `release.yml` does not count; the check wants prose.

   Render the page with `render_template.py release-process`, into the workspace, as Step 4 does. `--set` fills
   `github_owner` (`<org>`), `repository_name` (`<project>`) and `package_name` (`<package-name>`). Remove each
   section that does not apply with `--drop-section`, for example `--drop-section "npm Publishing"`. The tool does not
   know the other values the template names for its own stack. Change each of them in the rendered file, and only
   that value; the `diff` in Verification shows it.

   - **Fill the slots.** `<org>` and `<project>` are slots. So is each value the template names for its own stack:
     a command, a workflow or job name, a branch name, a registry. Write this repository's value.
   - **Remove whole sections that do not apply.** Remove a section with its diagram, or a paragraph or list item
     that is false for the repository. Examples: the `dev` parts for a one-branch model, "npm Publishing" when
     nothing goes to npm, "Future Plans" unless the owner has that plan. Never shorten or reword a section that
     stays. Name each removed section in the batch (Inputs 1).
   - **Release automation stays offered only.** With no release tool, remove the sections that describe one
     ("Release App", "Release Automation Workflow", the back-merge). Name the tool as an option in the pull request
     body; never add it to make the page true.
   - **Check what it states.** The page names the tool that opens release pull requests and tags. It says what a
     merge to the release branch triggers, how versions are decided and who merges the release pull request.
     When `agents_md.release_tags` says so, add one line: agents never tag or release.

   Name it with `release` in the file name, at the root or `docs/`. It needs no CI edit; if the page would need a
   workflow change to become true, say so as a finding instead of editing CI.

   An existing release page stays where it is. Complete it in place by default (Inputs 9): render the template as
   above, then add each section it lacks and that applies, word for word. Keep every owner line. The rendered page
   replaces it only when the owner accepts the whole diff (Step 10).

   Optional: one line on provenance. It says whether release artifacts carry signed provenance, and how a user
   verifies it. Use the route the stack already publishes through:
   - npm: `npm publish --provenance`.
   - PyPI: Trusted Publishing, with attestations on.
   - GitHub release files: `actions/attest` (or `attest-build-provenance`); users run `gh attestation verify`.
   - Container images: `cosign`, or buildx provenance.
   - Go modules: nothing more; the checksum database covers them.

   A repository that publishes nothing says so. These routes are not verified here: confirm each one on the
   vendor's current page before you write it. The line is never a verdict; HYG-08 still reads the page only.
7. **Branch protection (HYG-11).** Protection is a platform setting. Declare it as code, summarise it on a page, and
   leave the setting to the owner: never call the settings API, never apply a file yourself.
   - **Read what exists first:** `.github/rulesets/`, `.github/settings.yml`, Terraform protection resources, a
     `branch-protection` page. Keep the form the repository already uses. Never replace Terraform with ruleset files,
     or the reverse.
   - **GitHub, no form yet.** Write one `.github/rulesets/<branch>-protection.json` per protected branch, in GitHub's
     ruleset format: what `gh api repos/<owner>/<repo>/rulesets/<id>` returns, without `id`, `source`, `_links` and
     the timestamps. Take the rules from the repository's facts and the Inputs 4 answers, never from another
     repository. A minimal file:

     ```json
     {
       "name": "main protection",
       "target": "branch",
       "enforcement": "active",
       "conditions": { "ref_name": { "include": ["refs/heads/main"], "exclude": [] } },
       "bypass_actors": [],
       "rules": [
         { "type": "deletion" },
         { "type": "non_fast_forward" },
         { "type": "pull_request", "parameters": { "required_approving_review_count": 0,
           "dismiss_stale_reviews_on_push": false, "require_code_owner_review": false,
           "require_last_push_approval": false, "required_review_thread_resolution": false } },
         { "type": "required_status_checks", "parameters": { "strict_required_status_checks_policy": true,
           "required_status_checks": [{ "context": "<the gate job's name>" }] } }
       ]
     }
     ```

     GitHub does not apply these files. Put the apply commands in the pull request body and record them as an owner
     action:

     ```bash
     gh api repos/<owner>/<repo>/rulesets --jq '.[] | [.id, .name] | @tsv'          # existing rulesets
     gh api -X POST repos/<owner>/<repo>/rulesets --input .github/rulesets/main-protection.json
     gh api -X PUT repos/<owner>/<repo>/rulesets/<id> --input .github/rulesets/main-protection.json
     ```

     When classic branch protection is already set, say so in the body: the owner chooses between the two, the
     playbook does not.
   - **GitLab.** Protected branches have no repository file. When the repository keeps Terraform, add a
     `gitlab_branch_protection` resource per branch beside the existing resources. Otherwise write the page only: the
     item is `partial` (see Continue on error).
   - **Source-branch check (two-branch model).** When the rules protect an integration branch (`dev`, `develop`) and a
     release branch, a ruleset cannot say "the release branch accepts pull requests from the integration branch
     only". Add a CI job that fails otherwise, and add its name to the release branch's required checks. When a
     release tool opens pull requests from its own branch (release-please: `release-please--branches--<branch>`,
     opened by a bot), allow that branch too. GitHub Actions:

     ```yaml
     name: PR source branch
     on:
       pull_request:
         branches: [main]
         types: [opened, reopened, synchronize, edited]
     permissions: {}
     jobs:
       check-source-branch:
         name: Check source branch
         runs-on: ubuntu-latest
         timeout-minutes: 5
         steps:
           - name: Require the head branch to be dev
             env:
               HEAD_REF: ${{ github.head_ref }}
               HEAD_REPO: ${{ github.event.pull_request.head.repo.full_name }}
               THIS_REPO: ${{ github.repository }}
             run: |
               if [[ "$HEAD_REPO" != "$THIS_REPO" || "$HEAD_REF" != "dev" ]]; then
                 echo "::error::A pull request into main must come from dev. Open it against dev."
                 exit 1
               fi
     ```

     GitLab CI (the owner also turns on "Pipelines must succeed"). The variables are GitLab's predefined ones
     (`docs.gitlab.com/ci/variables/predefined_variables/`); the two branch names exist only in merge request
     pipelines. GitLab does not run a pipeline that holds only `.pre` jobs, so the file needs a job in another
     stage:

     ```yaml
     check-source-branch:
       stage: .pre
       rules:
         - if: $CI_PIPELINE_SOURCE == "merge_request_event" && $CI_MERGE_REQUEST_TARGET_BRANCH_NAME == "main"
       script:
         - '[ "$CI_MERGE_REQUEST_SOURCE_BRANCH_NAME" = "dev" ] || { echo "main accepts merge requests from dev only" >&2; exit 1; }'
     ```

     Pass the source branch through `env:`, never inline in `run:`: a branch name is input the pull request's author
     controls. Run the repository's workflow linter on the new file (CI-05).
   - **The page.** Write or keep a page whose path contains `branch-protection` (for example
     `docs/branch-protection.md`) in the repository's own words: the protected branches, the required checks by name,
     whether review is required, the source-branch rule, and how to apply and change the files. It names the files as
     the source of truth. If the state says the platform plan cannot enforce protection (a private repository on a
     free plan returns an error for rulesets), the page says **"recorded, not enforced"** at the top; it must not
     read as enforcement.
   - **Name each newly protected branch.** T7 and T4 ran before this theme, so their files do not name a branch
     that a new rule file protects. Add the name to the `AGENTS.md` release sentence (Commits row 16). The check
     "`AGT-09` Branch and release boundary declared" reads it there. Add it to the local branch guard too (row 17),
     for "`TOOL-07` Local guard against commits to a protected branch". Change no other word of either file.
8. **Dependency updates (HYG-09).** Read what exists first; never replace one tool with the other.
   - **Tool.** Keep the tool the repository already uses. With none: Dependabot on GitHub, Renovate on GitLab,
     Azure DevOps or Bitbucket, where Dependabot does not run.
   - **Coverage.** One entry per ecosystem the audit detected from a manifest, with the `package-ecosystem` the
     stack profile names (Node `npm`, Python `pip` or `uv`, Java `maven` or `gradle`, Go `gomod`, Rust `cargo`, .NET
     `nuget`, Ruby `bundler`, PHP `composer`). Add `github-actions` when the repository has GitHub workflows. With a
     `.pre-commit-config.yaml` and a policy other than `security-only`, add a `pre-commit` entry: Dependabot updates
     the hooks' `rev:` lines. It has no security updates for this ecosystem (GitHub's "Supported ecosystems and
     repositories" page). Set `directory` (or `directories`) to where each manifest lives. Renovate needs no entry
     per ecosystem; remove a detected one from `enabledManagers` only when the owner asks.
   - **The `target-branch` trap.** Dependabot drops an entry's `ignore` and `groups` for security updates when the
     entry sets `target-branch`; security pull requests always go to the default branch. If `target-branch` names
     the default branch, delete the line. If it names another branch, do not change it: ask the owner whether to
     make that branch the default (a setting the playbook never edits) or to drop `ignore`/`groups` there.
   - **Policy (`deps.update_policy`).** The default is `weekly-grouped`. For Dependabot, each entry the playbook
     writes gets `schedule: interval: "weekly"`, `cooldown: default-days: 7`, `open-pull-requests-limit: 5` and one
     group for version updates:

     ```yaml
         groups:
           minor-and-patch:
             applies-to: version-updates
             update-types: ["minor", "patch"]
     ```

     Each week, the minor and patch updates of an ecosystem come as one pull request; a major update comes as its
     own. The cooldown matches zizmor's `dependabot-cooldown` rule (CI-05). The limit keeps the queue of open pull
     requests short. An entry that exists keeps its own schedule, limit and groups; a change to it is a diff the
     owner reviews. The group is one more reason to resolve the `target-branch` trap above first. For Renovate,
     `weekly-grouped` extends the `schedule:weekly` and `group:allNonMajor` presets, and adds the cooldown and the
     limit:

     ```json
     { "extends": ["config:recommended", "schedule:weekly", "group:allNonMajor"],
       "minimumReleaseAge": "7 days", "prConcurrentLimit": 5 }
     ```

     The other values are the owner's opt-out. For Dependabot, `security-only` writes `open-pull-requests-limit: 0`
     (version updates off; security updates are a repository setting and an owner action), an `ignore` for
     `version-update:semver-major` (a major stays an advisory alert), a `security-fixes` group with
     `applies-to: security-updates`, and `cooldown: default-days: 7`. `security-and-minor` drops the limit and
     keeps the major `ignore`; `all` drops both.
     For Renovate, `security-only` extends the `security:only-security-updates` preset and adds
     `minimumReleaseAge: "7 days"`:

     ```json
     { "extends": ["config:recommended", "security:only-security-updates"], "minimumReleaseAge": "7 days" }
     ```

     The preset turns off every other update (`packageRules` with `matchPackageNames: ["*"]` and
     `enabled: false`). It turns on `vulnerabilityAlerts` and `osvVulnerabilityAlerts`. `vulnerabilityAlerts`
     reads GitHub's alerts, so it works on GitHub only. On GitLab, Azure DevOps and Bitbucket, the security pull
     requests come from `osvVulnerabilityAlerts` (osv.dev). Renovate marks it experimental, and it covers direct
     dependencies only; say so in the pull request body. Source: Renovate's docs, "Security presets"
     (`docs.renovatebot.com/presets-security/`) and the `vulnerabilityAlerts` and `osvVulnerabilityAlerts`
     options (`docs.renovatebot.com/configuration-options/`).
   - **Custom managers.** The check "`EXEC-08` Tool versions visible to dependency automation" skips each file
     that a Renovate `customManagers` entry matches. Add such an entry only for a file whose versions Renovate
     really updates.
   - **Owner action.** Record "turn on Dependabot security updates in the repository settings" as a note on the
     item: an agent can neither read nor set it.
   - When HYG-09 passed and has no item, name it in the pull request body and change nothing.
   - **Licence (HYG-10).** Verify only. If a `LICENSE` is missing, do not pick one: raise it as an owner question
     and set the item `blocked` (reason: the owner chooses a licence).
9. **Contributing content (HYG-13).** Run the engine's `HYG-13` and read which of the three items it names as
   missing. Then follow the owner's answer (Inputs 5). The file itself is `HYG-05`'s: this step improves a file that
   exists and never creates one. Text comes from
   [`greenfield/templates/CONTRIBUTING.md`](../../greenfield/templates/CONTRIBUTING.md), adapted to the repository's
   own commands, branch names and file names.
   - **a. Propose, from facts.** For each missing item, write one proposed line from what the repository shows. Cite
     the file behind it. Three items:
     - **Setup:** a link to the place that holds the setup command (`README.md` or `AGENTS.md`). Link the command;
       never copy it, because a copy drifts.
     - **Gate:** the gate command, found in `AGENTS.md`, the manifest scripts or the CI workflow, and one sentence
       that CI runs the same command. Read the workflow to confirm that it does.
     - **Workflow:** the rules for branches, commits and pull requests, as the repository runs them: the branch base
       and naming, the commit or title rule and the tool that checks it, who reviews and how the pull request is
       merged.
   - **b. Add only what the owner accepts.** Show the proposals together. Commit each accepted item on its own. A
     declined item stays out. A fact the repository does not show (a branch name rule nobody follows) stays out too.
   - **c. Rules that live elsewhere.** When the branch or commit rules sit in `CONVENTIONS.md`, `AGENTS.md` or another
     file, `CONTRIBUTING.md` is their one home. With `contributing.content=suggest-and-move`, offer the move: show
     the lines, the file they leave and the link that replaces them. Move a rule only after the owner says yes, one
     file per commit, and leave a link in the old place. Under `suggest`, name the rules in the pull request body
     and move nothing.
   - **d. Check the neighbours.** The `AGENTS.md` branch and release sentence (`AGT-09`) and the "same change set"
     rule (`AGT-04`) must still read as they did. Run the engine's `AGT-04` and `AGT-09` after a move. Three
     more readers need care:
     - A line of the prohibitions section stays in `AGENTS.md`. "`AGT-07` Do-not-do / deny rules present",
       "`CON-01` Allow/deny artifact present" and "`CON-02` Test directories protected" read it there.
     - The link left behind is a reference, never "read `CONTRIBUTING.md` first". That form is a deferral for
       "`AGT-10` Instruction indirection resolved".
     - The conventions file keeps its other items for "`AGT-13` Coding conventions written". Run these five checks
       after the move too; a fall stops it.

   Then run the engine's `HYG-13`.
10. **Opt-in rewrite of an existing hygiene file.** Run this step for one file only when the owner answered its item
    `rewrite (diff attached)` (Inputs 9). It follows the
    [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes), point 2. With no owner present, it
    does not run. It never runs for `CHANGELOG.md`.
    1. **Draft.** Write the rewrite in the workspace, never in the target. Start from the file's template, rendered
       as Steps 4 and 6 say where the tool renders it. Every owner fact keeps its meaning: each contact, promise,
       path rule, command and branch rule.
    2. **Show the whole diff.** Attach `git diff --no-index <file> <draft>` to the file's item. List each section,
       and each text whose meaning would be lost, that the draft deletes. Each one needs the owner's explicit yes for
       that section. With no yes, it stays in the draft.
    3. **Commit and audit.** Run the engine on a clean tree. Copy the accepted draft into the worktree and commit it
       alone, before the completion commits of the file. Run the engine again and compare the two reports with
       `compare_reports.py`. Read the file's own check (HYG-02 to HYG-08) and each check that reads the file. For
       `CONTRIBUTING.md`, those include HYG-13 and TST-04. A `regressed` or `removed` row stops the rewrite: revert
       its commit, and the file stays as it was.
    4. **Keep the deleted text.** Copy the text of each deleted section into the note of the file's item (State
       updates).

### Gradle and Quarkus

Profile: [`stacks/java.md`](../../audit/stacks/java.md). The README and CONTRIBUTING name the wrapper commands (`./gradlew
...`) and the Java version the toolchain needs. For `HYG-13` (Step 9), the gate is usually `./gradlew check` (the
engine reads it), and the CI sentence names that task when the workflow runs it. CODEOWNERS paths follow the Gradle
layout (`/src/main/`, `/src/test/`, `/scripts/ci/`). Release tools in this stack are usually release-please (`simple`
type, root) or the Gradle release plugin; the release page says which tags the tool creates.

### Node (npm, NestJS, React) with several components

Profile: [`stacks/typescript-node.md`](../../audit/stacks/typescript-node.md). In a repository with several apps, one root
README links to the apps' own READMEs; it does not replace them and they do not replace it. CODEOWNERS uses one path
rule per app only if the owner supplies different owners; otherwise the default `*` line is enough. A release tool that
tags per package (component in the tag) is described in the release page with the tag format. Commands in the README
and CONTRIBUTING are the root scripts, or per-app commands with the directory named. For `HYG-13` (Step 9), the gate is
the root script (`npm run check`) when one exists. With per-app gates only, name each one with its directory, and say
which one CI runs.

## Commits

One commit per file or concern. A check that already passes makes no commit.

| # | Commit | Checks | Kind |
|---|---|---|---|
| 1 | Root README (only when missing or failing) | `HYG-01` | hand |
| 2 | CODEOWNERS, routing-only header; new, or completed in place with every existing rule kept | `HYG-02` | config |
| 3 | Pull-request template from the full `PULL_REQUEST_TEMPLATE.md` template when the repository has none; an existing one completed in place with the items it lacks | `HYG-03` | hand |
| 4 | Issue templates, new or completed in place | `HYG-04` | hand |
| 5 | CONTRIBUTING, new from the full template or completed in place | `HYG-05` | hand |
| 6 | SECURITY, new or completed in place, with `TODO(owner)` placeholders | `HYG-06` | hand |
| 7 | Changelog skeleton (default with no release tool and no changelog; not with `changelog.skeleton=no`); an existing hand-kept changelog completed only with the format lines it lacks, no entry touched, never rewritten | `HYG-07` | hand |
| 8 | Release-process page from the full `RELEASE_PROCESS.md` template (only for a repository that releases); an existing page completed in place with the sections it lacks | `HYG-08` | hand |
| 9 | Branch rules as code: ruleset files or Terraform (none on GitLab without Terraform) | `HYG-11` | config |
| 10 | Source-branch CI job (only for a two-branch model) | `HYG-11` | wiring |
| 11 | Source-branch job in the release branch's required checks (same condition as 10) | `HYG-11` | config |
| 12 | Branch-protection page | `HYG-11` | hand |
| 13 | Dependency-update file: weekly, minor and patch grouped, a 7-day cooldown, an open-PR limit (`deps.update_policy=weekly-grouped`, the default) | `HYG-09` | config |
| 14 | Contributing items the owner accepted (only at `PARTIAL` or `FAIL`; one per item) | `HYG-13` | hand |
| 15 | Git rules moved into `CONTRIBUTING.md`, with a link left behind (only on the owner's yes; one per source file) | `HYG-13` | hand |
| 16 | A newly protected branch named in the `AGENTS.md` release sentence (after row 9, only for a branch it does not name) | - | hand |
| 17 | A newly protected branch added to the local branch guard (after row 9, only when a guard exists and misses it) | - | wiring |
| 18 | Code of conduct: the Contributor Covenant with a `TODO(owner)` contact when none exists, or an existing one completed in place (not with `file.code_of_conduct.md=none`) | - | hand |
| 19 | One hygiene file rewritten as one whole diff (only when the owner accepted it, `file.<path>=rewrite`; one per file, before its completion commits; never `CHANGELOG.md`) | `HYG-02`, `HYG-03`, `HYG-04`, `HYG-05`, `HYG-06`, `HYG-08` | hand |

## Continue on error

- **A value the owner has not supplied** (mailbox, response time, second reviewer): the file is written with a
  `TODO(owner)` placeholder, the item is `done` for the check (presence), and the missing value is a state note and an
  owner action. Nothing is invented.
- **HYG-07 under a release tool:** `partial`, `--debt "what=changelog absent until first release,count=1"`, with the
  revisit trigger in the note.
- **HYG-11 on a plan that cannot enforce protection:** `done` for the check (the files and the page exist) with the
  note "recorded, not enforced"; the unenforced setting is an owner action, not debt.
- **HYG-11 on GitLab without Terraform:** `partial` (the engine reads the page only as recorded), with
  `--debt "what=protected branches with no repository file,count=N"`. N is the number of branches the page protects.
  The note says "declare them in Terraform to close", and the setting is an owner action.
- **HYG-13 with items the owner declines, or a fact the repository does not show:** the item is `partial`, with
  `--debt "what=contributing items missing (<names>),count=N"`. The names are each missing item (`setup`, `gate`,
  `workflow`), and N is how many. `progress.py` refuses `partial` without debt.
- **HYG-13 with no contributing file:** the check gives `UNKNOWN`. Close the `HYG-05` item first, then run Step 9.
- **A missing licence:** the item is `blocked` until the owner chooses one; it is not debt the playbook can fix. The
  check reads `FAIL`, or `UNKNOWN` when the root README already leaves the licence to the owner as a step.
- None of this is a count of violations, so no ratchet or baseline file applies: report-only is the wiring.

## Verification

**Every new file from a template.** Run `diff` between the file and its template in `greenfield/templates/`.
Expected: each change fills a slot, or removes a whole section that the batch named. No sentence that stays is
reworded. A file that existed before the run shows only added lines in `git diff <base> -- <file>` (complete in
place), or the whole diff the owner accepted (Step 10). A deleted section's text is in the item's note.
`CHANGELOG.md` never shows a changed or deleted entry.

| Check | Command or file | Expected |
|---|---|---|
| [`HYG-01`](../../audit/checks/13-repository-hygiene.md#hyg-01--readme-present-and-non-placeholder) | `wc -m README.md`; read the first lines; grep for the marker words | Root file, 200+ characters of body, no marker, not a bare title; `PASS` |
| HYG-02 | `ls .github/CODEOWNERS` (or `.gitlab/`); `test -e` on each path in a rule; `git diff <base> -- <the file>` for a file that existed | File present; routing-only header when no approval is required; an existing file keeps every path rule, unless the owner accepted a rewrite (`file..github.codeowners=rewrite`); `PASS` |
| HYG-03 | `ls .github/pull_request_template*`; `grep -n '^## ' .github/pull_request_template.md`; `diff` it against `greenfield/templates/github/PULL_REQUEST_TEMPLATE.md`; `git diff <base> -- <the file>` for a template that existed | Present; a new template starts with "What changed", "How it was checked" and "What was not done"; each change fills a slot or removes a whole item the batch named; an existing template's diff only adds the items it lacked, word for word, unless the owner accepted a rewrite; `PASS` |
| HYG-04 | `ls .github/ISSUE_TEMPLATE/`; `git diff <base> -- .github/ISSUE_TEMPLATE/` | At least one file; an existing file's diff only adds sections, unless the owner accepted a rewrite; `PASS` |
| HYG-05 | `ls CONTRIBUTING*` at the root or `docs/`; `git diff <base> -- <the file>` for a file that existed | Present, and its commands resolve; an existing file's diff only adds lines, unless the owner accepted a rewrite (`file.contributing.md=rewrite`); `PASS` |
| HYG-06 | `ls SECURITY*` at the root, `.github/` or `docs/`; `git diff <base> -- <the file>` for a file that existed | Present; an existing file keeps every contact and promise the owner wrote, unless the owner accepted a rewrite; `PASS` only once the `TODO(owner)` values are filled; until then `FAIL` |
| HYG-07 | Launcher run; `git diff --stat` of the row 7 commit; `git diff <base> -- <the changelog>` for one that existed | Release tool: `PASS` once the release tool has committed the file; until then `FAIL` and the item is `partial`. No tool, `changelog.skeleton=yes` (default): the commit adds `CHANGELOG.md` and changes no other file; `PASS`. With `no`: no commit, and the preference recorded with the owner's words. An existing changelog's diff only adds lines above the first entry |
| HYG-08 | `ls` for a document with `release` in its name; `diff` it against `greenfield/templates/RELEASE_PROCESS.md`; `git diff <base> -- <the page>` for a page that existed | Present as prose, not only `release.yml`; each change fills a slot or removes a whole section the batch named; an existing page's diff only adds sections, unless the owner accepted a rewrite; `PASS`. A repository that does not release: no page, and the item `skipped` in the owner's words |
| HYG-09 | Launcher run; read each `updates:` entry (or the Renovate config) | An entry per detected ecosystem, no `target-branch` beside `ignore` or `groups`. With `weekly-grouped` (default), each new entry is weekly, with the `minor-and-patch` version-update group, `cooldown: default-days: 7` and `open-pull-requests-limit: 5`; Renovate extends `schedule:weekly` and `group:allNonMajor`. Another policy only with the owner's words recorded; `PASS` |
| HYG-10 | `ls LICENSE*` | Present; `PASS` (verified, not added) |
| HYG-11 | `python3 -m json.tool` on each `.github/rulesets/*.json`; launcher run | Each file parses; the source-branch job exists for a two-branch model; the page says "recorded, not enforced" where that is true; `PASS` (`PARTIAL` on GitLab without Terraform) |
| HYG-13 | The engine's `HYG-13`; `grep -n -i 'ci\|branch\|commit' CONTRIBUTING.md` | A setup link, the gate with its CI line, and the branch, commit and pull-request rules; `PASS`, or `partial` with the missing items named |
| Code of conduct | `ls CODE_OF_CONDUCT*`; `grep -n 'TODO(owner)' CODE_OF_CONDUCT.md`; `git diff <base> -- CODE_OF_CONDUCT.md` for a file that existed | Present, unless the owner refused it; a new file is the Contributor Covenant unreworded, with the contact as `TODO(owner)` until the owner fills it; an existing file's diff only adds lines, unless the owner accepted a rewrite (`file.code_of_conduct.md=rewrite`) |

## Rollback

`git revert` the commits, newest first, one per concern. Each reverts alone, except the source-branch job: revert
its required-check entry first, or the release branch requires a check that never runs. Nothing outside the
repository changes: GitHub settings (private
vulnerability reporting, branch protection, required reviews) are never touched, so there is nothing to put back.
A contributing item (Step 9) reverts alone. A moved rule reverts alone too, and puts the lines back in their old file.
Rows 16 and 17 name the branch that row 9 protects: revert them with row 9, before it. A rewrite commit (row 19)
comes before the completion commits of its file, so revert those first; the revert restores the file as the owner
wrote it.

## Do-not-do

- Do not overwrite an existing hygiene file with a template. Complete it in place, or rewrite it only when the owner
  accepted the whole diff (Step 10). Do not rewrite one when no owner is present.
- Do not delete a section of an existing hygiene file, or text whose meaning would be lost, without the owner's
  explicit yes for that section.
- Do not reword, shorten or summarise a template's text. Fill its slots and remove only whole sections.
- Do not hand-write or seed a changelog that a release tool owns, and do not tag or release.
- Do not overwrite, rewrite or move an existing changelog, or change one of its entries. Do not add release
  automation unless the owner asks.
- Do not enable required code-owner review, and do not edit any GitHub or GitLab setting.
- Do not apply a ruleset file (`gh api -X POST` or `PUT`); the owner does.
- Do not invent a mailbox, a response time or a second reviewer.
- Do not write a short release page in place of `RELEASE_PROCESS.md`. Do not keep a section of it that is false
  for the repository; remove the section whole.
- Do not write a short checklist in place of the full pull request template. Do not replace an existing one unless
  the owner accepted the rewrite.
- Do not copy a private runbook, another repository's page, or its values into a repository's file. This echoes
  the hard rule [Keep private content private](../SKILL.md#hard-rules).
- Do not choose a licence.
- Do not add a contributing item the owner has not accepted, or a rule the repository does not show. Do not write
  contributing text that does not come from `greenfield/templates/`.
- Do not copy the setup commands into `CONTRIBUTING.md`; link them. Do not move a branch or commit rule out of
  another file unasked, and do not move one without leaving a link.
- Do not replace Renovate with Dependabot or the reverse, and do not turn on security updates in the settings.
- Do not create a file in a component directory expecting it to count.
- Do not reformat existing pages (`format.mass_reformat`).

## State updates

Beyond the shared lines in [Stage 3](../SKILL.md#stage-3-apply) and [Stage 4](../SKILL.md#stage-4-close-the-theme), on
the T8 branch shared with [`register-index`](register-index.md):

```bash
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-command "ls .github/CODEOWNERS" --verification-result "present"
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-command "ls SECURITY.md" --verification-result "present" \
  --note "owner action: enable private vulnerability reporting; fill TODO(owner) mailbox and response time"
python3 implement/tools/progress.py set-status F-nnn partial --workspace <workspace> --phase <phase> \
  --debt "what=changelog absent until first release,count=1" \
  --note "release tool writes it; revisit when the first release pull request is merged"
python3 implement/tools/progress.py skip F-nnn --reason "<the owner's words: the repository does not release>" \
  --by owner --workspace <workspace> --phase <phase>
python3 implement/tools/progress.py pref set github.owner_handle <@handle> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set codeowners.default owner-owns-all \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set security.disclosure <github-private-reporting|private-contact> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set contributing.content <suggest|suggest-and-move|skip> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set changelog.skeleton <yes|no> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set deps.update_policy <security-only|security-and-minor|all> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py set-status F-nnn partial --workspace <workspace> --phase <phase> \
  --commit <sha> --debt "what=contributing items missing (gate),count=1" --note "owner declined the line"
# One answer per hygiene file the theme writes (Inputs 9):
python3 implement/tools/progress.py pref set file.contributing.md complete \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set file.security.md rewrite \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
# A section the owner let go in a rewrite (Step 10) keeps its text in the note:
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha of the rewrite> --commit <sha> \
  --verification-command "git diff <base> -- SECURITY.md; engine HYG-06" \
  --verification-result "rewrite accepted as one diff; HYG-06 not lower" \
  --note "owner let go the section 'Old disclosure': <its text>"
```

Record a preference only when the owner answers; absent means the default in [Inputs to ask](#inputs-to-ask). The
theme closes once, after both playbooks of the theme T8 Hygiene and index ([themes](../SKILL.md#themes),
[Stage 4](../SKILL.md#stage-4-close-the-theme)).
