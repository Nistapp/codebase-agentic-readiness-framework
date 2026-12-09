# Hygiene (`HYG`)

> Follows the anatomy in [`README.md`](README.md). Twelve checks, all `method: automated`, all
> `catalogue.json`: `scored: true` at severity `COSMETIC` since ruleset `2026-12-04.6`, and all but `HYG-13` with
> no `req_ids`. The number between `HYG-11` and `HYG-13` is kept for a planned release-provenance
> check. See
> [Why These Checks §14](../engine/docs/architecture/user-overview/03-why-these-checks.md#14-hygiene-scored-cosmetic)
> for the consequence behind this family: README, CODEOWNERS, PR/issue templates, CONTRIBUTING,
> SECURITY, CHANGELOG, release process, dependency-update automation, license and branch protection are
> how a *team* operates. An agent works inside that team, so a missing piece costs a little on each change.
>
> **Why each is COSMETIC.** Each check's `Severity` line gives its reason. The common one: none of these stops
> an agent from doing, checking or safely touching its work, which is what a `BLOCKER` or a `DEGRADER` needs
> ([the readiness model](../engine/docs/architecture/user-overview/02-the-readiness-model.md)). Each weighs 1 in
> the score, a third of a `BLOCKER`.
>
> **Where a hygiene file counts.** `HYG-02`, `HYG-03`, `HYG-05`, `HYG-06`, `HYG-07`, `HYG-08`, `HYG-09` and
> `HYG-13` read a file at the repository root or under `.github/`, `.gitlab/` or `docs/`, never in a
> component's directory, and never under a carried-data directory (`templates/`, `examples/`, `fixtures/`),
> which is not in the inventory at all
> ([ADR-0008](../engine/docs/architecture/adrs/0008-what-counts-as-the-repository.md)). A
> `CONTRIBUTING.md` that only exists under `greenfield/templates/` is a template the repository
> ships, not the repository's own, and reads `FAIL` on `HYG-05` and `UNKNOWN` on `HYG-13`.
>
> **Verdict contract, shared by every check in this file (from the engine's own `hyg/__init__.py` docstring):
> an absent artifact is `FAIL`.** A `FAIL` lowers the readiness number by a COSMETIC weight; write it up like
> any other finding. `UNKNOWN` is reserved for "the artifact is present but its quality cannot be settled" (an
> unreadable README, an undatable changelog, an unrecognised CI provider for branch protection). It earns no
> credit, as a `FAIL` earns none, and it is never used merely because an artifact is absent, with two exceptions.
> `HYG-13` reads the content of the file whose presence `HYG-05` reports, so with no such file it is `UNKNOWN` and
> `HYG-05` owns the finding. `HYG-10` with no licence file is `UNKNOWN` when the root README leaves the licence to
> the owner as a step still to take: no tool picks a licence, so the terms are an open decision, not a
> forgotten file. None of these checks writes to the target or runs a
> command in the target's own toolchain; `HYG-07` reads git history read-only for a commit date, never
> wall-clock time ([`audit/engine/AGENTS.md` §5](../engine/AGENTS.md#5-coding-standards)).
>
> **A described cross-check this pack does not implement.** The framework overview names one exception
> that "bridges" hygiene and the constraint checks: where `CODEOWNERS` names paths the audit would also place on
> a deny list, consistency between the two is said to be "reported as a note". The engine's `HYG-02`
> checks presence only — it does not read `CODEOWNERS`'s content or compare it against `CON-01`/`CON-02`.
> Do not claim this cross-check runs; if a model notices the two disagree, that observation is the
> model's own judgment, not an engine-reported fact, and should be written up as such.

---

## HYG-01 — README present and non-placeholder

Why it matters   An agent (or a person) must be able to orient itself in this project in seconds, not by
                  opening files at random.
Severity         COSMETIC. An agent orients from `AGENTS.md` and the scored `DOC` checks; a placeholder README
                 slows a person more than an agent.
Engine           `HYG-01`. A root file whose name starts with `readme` (case-insensitive) is the
                 evidence; with more than one, `README.md` is preferred. Present, at least 200 characters
                 of trimmed body, free of a placeholder marker (`todo`, `tbd`, `placeholder`,
                 `lorem ipsum`, `coming soon`, `fill this in`, `<describe`, case-insensitive), and not a
                 bare heading with no body text, is `PASS`. Where a marker counts depends on the
                 README's length. Under 400 trimmed characters, a marker anywhere counts. `lorem ipsum`
                 and `<describe` count anywhere at any length. In a longer README, a word marker counts
                 only when it opens a line (after any heading, list or quote markup). The line's end or
                 punctuation must follow it. So `## TODO` and `TBD: install steps` count. A table row
                 that says "returns a placeholder answer" does not. Present but under the bar, carrying a
                 placeholder marker, or a bare title, is `FAIL` with the reason stated; a marker
                 reason names the line and quotes it. Present but unreadable (binary or oversized) is
                 `UNKNOWN`. Absent is `FAIL`.
Method           automated
Look for         A root `README*` file; its trimmed character count, a placeholder marker, and whether
                 any non-heading line of body text exists.
Rubric           PASS: a root README exists, reads as text, has at least 200 characters of body, carries
                 no placeholder marker where one counts (see Engine), and is not a bare title.
                 PARTIAL: not used by this check — the engine's own outcome is binary.
                 FAIL: no root README exists, or one exists but is a placeholder (too short, a
                 placeholder marker, or a bare title with no body).
                 NOT_APPLICABLE: never.
                 UNKNOWN when: a root README exists but cannot be read as text (binary or oversized).
Evidence to cite A `file` evidence item citing the README path and the specific reason (character count,
                 the marker and the line that carries it, or "a title with no body") for a placeholder
                 FAIL.
Absence proof    A FAIL for "no README" states that no file at the repository root starts with `readme`;
                 a FAIL for a placeholder cites the exact reason the content check failed.
Remediation      `add-repo-hygiene`
Pitfalls         A `FAIL` here lowers the score by a COSMETIC weight only; do not treat it as
                 equivalent in severity to a `BLOCKER` elsewhere just because the README is the
                 first thing a reader sees.

## HYG-02 — CODEOWNERS present

Why it matters   Review routing should be machine-readable, not tribal knowledge about who owns what.
Severity         COSMETIC. Without it a person routes the review by hand; the agent's change is still checked
                 and reviewed.
Engine           `HYG-02`. A `CODEOWNERS` file at the root, under `.github/`, `.gitlab/` or `docs/` is
                 `PASS`; none at any of those locations is `FAIL`. This check reads presence only — see the
                 [header note](#hygiene-hyg) above on the cross-check this pack does not implement.
Method           automated
Look for         A file named exactly `CODEOWNERS` at the root, under `.github/`, `.gitlab/` or `docs/`.
Rubric           PASS: a `CODEOWNERS` file exists at one of the recognised locations.
                 PARTIAL: not used by this check.
                 FAIL: no `CODEOWNERS` file exists at any recognised location.
                 NOT_APPLICABLE: never.
                 UNKNOWN when: never — presence at a fixed location is always determinable.
Evidence to cite A `file` evidence item citing the `CODEOWNERS` path found, for PASS.
Absence proof    A FAIL states that none of the recognised locations (root, `.github/`, `.gitlab/`,
                 `docs/`) holds a `CODEOWNERS` file.
Remediation      `add-repo-hygiene`
Pitfalls         Do not read `CODEOWNERS`'s own content to judge whether it is well-formed or complete —
                 this check only establishes that the file exists; a model that wants to compare its
                 entries against the deny list is doing its own analysis, not reading an engine verdict.

## HYG-03 — Pull-request template present

Why it matters   A reviewer needs the same information every time a change is filed, not whatever the
                  author happened to think to write.
Severity         COSMETIC. A reviewer asks for what the template would have held; nothing the agent does
                 becomes unsafe.
Engine           `HYG-03`. Any file whose basename starts with `pull_request_template`
                 (case-insensitive), normally under `.github/`, is `PASS`. None found is `FAIL`.
Method           automated
Look for         Any file whose basename starts with `pull_request_template`, at the repository root or
                 under `.github/`, `.gitlab/` or `docs/`.
Rubric           PASS: at least one `pull_request_template*` file exists.
                 PARTIAL: not used by this check.
                 FAIL: no `pull_request_template*` file exists at a repository-level location.
                 NOT_APPLICABLE: never.
                 UNKNOWN when: never.
Evidence to cite A `file` evidence item citing the template path found, for PASS.
Absence proof    A FAIL states that no file at a repository-level location has a basename starting with
                 `pull_request_template`.
Remediation      `add-repo-hygiene`
Pitfalls         A template referenced only in a GitHub organisation-level `.github` repository is
                 invisible to this check — it reads this repository's own tree only, never an
                 organisation default.

## HYG-04 — Issue templates present

Why it matters   A bug report or feature request filed in a structured way is faster to triage than free
                  text.
Severity         COSMETIC. Triage of free-text issues takes longer; the code and its gate are not touched.
Engine           `HYG-04`. At least one file under `.github/ISSUE_TEMPLATE/`, or the single-file
                 `.github/ISSUE_TEMPLATE.md`, is `PASS`. Neither found is `FAIL`.
Method           automated
Look for         Any file under `.github/ISSUE_TEMPLATE/`; the single file `.github/ISSUE_TEMPLATE.md`.
Rubric           PASS: at least one file exists under `.github/ISSUE_TEMPLATE/`, or
                 `.github/ISSUE_TEMPLATE.md` exists.
                 PARTIAL: not used by this check.
                 FAIL: neither location has any file.
                 NOT_APPLICABLE: never.
                 UNKNOWN when: never.
Evidence to cite A `file` evidence item per issue-template file found (or the single-file form), for PASS.
Absence proof    A FAIL states that `.github/ISSUE_TEMPLATE/` is empty or absent and
                 `.github/ISSUE_TEMPLATE.md` does not exist.
Remediation      `add-repo-hygiene`
Pitfalls         A GitHub "issue forms" YAML (`.github/ISSUE_TEMPLATE/bug_report.yml`) counts exactly like
                 a Markdown template — the check reads the directory's presence, not the file format.

## HYG-05 — CONTRIBUTING present

Why it matters   A contributor should not have to reverse-engineer the setup, the gate and the review
                  flow from reading commit history.
Severity         COSMETIC. An agent takes its rules from `AGENTS.md` (the scored `AGT` checks); the file
                 serves human contributors first.
Engine           `HYG-05`. Any repository-level file whose basename starts with `contributing` and is
                 either a bare name or carries a document suffix (`.md`, `.rst`, `.txt`, `.markdown`,
                 `.adoc`) is `PASS`. None found is `FAIL`.
Method           automated
Look for         Any repository-level file whose basename starts with `contributing` and is a bare name or
                 a document-suffixed file.
Rubric           PASS: at least one `CONTRIBUTING`-prefixed document exists at a repository-level location.
                 PARTIAL: not used by this check.
                 FAIL: no `CONTRIBUTING`-prefixed document exists.
                 NOT_APPLICABLE: never.
                 UNKNOWN when: never.
Evidence to cite A `file` evidence item citing the document path found, for PASS.
Absence proof    A FAIL states that no repository-level file has a basename starting with
                 `contributing` and a recognised document form.
Remediation      `add-repo-hygiene`
Pitfalls         A `CONTRIBUTING` section embedded inside `README.md` rather than its own file does not
                 count — the check looks for a separate document, however good the README's own section
                 is.

## HYG-06 — SECURITY present

Why it matters   A vulnerability should have a documented, private way to be reported, not left to
                  whatever channel the reporter happens to try first.
Severity         COSMETIC. It governs how outsiders report a flaw, not what an agent may touch; the scored
                 `SEC` checks guard the secrets an agent could leak.
Engine           `HYG-06`. The evidence is a repository-level file whose basename starts with `security`.
                 It is a bare name or carries a document suffix. With more than one, the first in path
                 order is read. It is `PASS` when no line holds a placeholder, and `FAIL` when one does.
                 Case does not matter. These are placeholders:
                 - the whole word `todo`, `tbd` or `fixme`, so `TODO(owner)` counts and `todos` does not;
                 - the phrase `placeholder`, `lorem ipsum` or `fill this in`;
                 - a template slot such as `<your-email>`, `[your email]` or `<insert contact>`, but not
                   the text of a Markdown link;
                 - an address at `example.com`, `example.org` or `example.net`.
                 Present but unreadable (binary or oversized) is `UNKNOWN`. None found is `FAIL`.
Method           automated
Look for         Any repository-level file whose basename starts with `security` and is a bare name or a
                 document-suffixed file. In the first one, look for a line that holds a placeholder.
Rubric           PASS: a `SECURITY`-prefixed document exists at a repository-level location and holds no
                 placeholder (see Engine).
                 PARTIAL: not used by this check.
                 FAIL: no `SECURITY`-prefixed document exists, or the one read still holds a
                 placeholder. The implement recipe writes `TODO(owner)` for each value the owner has
                 not supplied, and that counts.
                 NOT_APPLICABLE: never.
                 UNKNOWN when: the document exists but cannot be read as text (binary or oversized).
Evidence to cite A `file` evidence item citing the document path found, for PASS. For a placeholder FAIL,
                 the path and the line, which the summary quotes.
Absence proof    A FAIL for "no SECURITY document" states that no repository-level file has a basename
                 starting with `security` and a recognised document form. A placeholder FAIL names the
                 line and the placeholder.
Remediation      `add-repo-hygiene`
Pitfalls         Do not confuse this with `SEC-01`–`SEC-04` (the scored `SECURITY HYGIENE` family in
                 [`12-security-hygiene.md`](12-security-hygiene.md)). `HYG-06` is COSMETIC. It checks
                 that a disclosure policy exists and is filled in. It says nothing about tracked secrets,
                 ignore coverage or a secret scanner. A placeholder `FAIL` closes only when the owner
                 supplies the value. Never fill a mailbox or a response time for the owner to turn it
                 green.

## HYG-07 — CHANGELOG present and recent

Why it matters   A reader needs to see what changed between two versions without diffing the whole
                  history themselves.
Severity         COSMETIC. A reader rebuilds the history from git; no agent task depends on the changelog.
Engine           `HYG-07`. Any repository-level file whose basename starts with `changelog`,
                 `changes` or `history` and is a bare name or document-suffixed file is the candidate
                 (the first match, by sort order, is read). None found is `FAIL` outright. Found: the
                 engine compares, via read-only git queries, the candidate's own last-commit date against
                 `HEAD`'s commit date — **recency is always relative to the repository's own history,
                 never wall-clock time** ([`audit/engine/AGENTS.md` §5](../engine/AGENTS.md#5-coding-standards): no
                 `date.today()`). Within 365 days (`RECENT_WINDOW`) of `HEAD` is `PASS`; older is `FAIL`, with
                 the age stated.
                 Git unable to supply either date (no repository, git absent, or the file untracked) is
                 `UNKNOWN` — never `FAIL`, and never today's date substituted for the missing one.
Method           automated
Look for         Any file whose basename starts with `changelog`/`changes`/`history`; its own last-commit
                 date, via `git log -1 --format=%cI`, against `HEAD`'s.
Rubric           PASS: a changelog document exists and its last commit is within 365 days of `HEAD`'s.
                 PARTIAL: not used by this check.
                 FAIL: no changelog document exists, or one exists and its last commit predates `HEAD`'s
                 by more than 365 days.
                 NOT_APPLICABLE: never.
                 UNKNOWN when: a changelog document exists but git could not date it, or could not date
                 `HEAD`, against which to compare it.
Evidence to cite A `file` evidence item citing the changelog path and its age in days against `HEAD`, for
                 both PASS and a staleness FAIL.
Absence proof    A FAIL for "no changelog" states that no repository-level file matches the three recognised name
                 prefixes; a staleness FAIL states the exact day count since the changelog's last commit
                 and the 365-day window it exceeds.
Remediation      `add-repo-hygiene` (a changelog that a release tool writes is not hand-written; the item
                 waits for the first release)
Pitfalls         An abandoned repository with no commits in two years reads `FAIL` here — correctly, by
                 the engine's own documented design ("judged on its own clock, not the audit machine's")
                 — but a repository frozen in a known-stable state should still have this reported as a
                 fact, not argued away as a false positive.

## HYG-08 — Release process documented

Why it matters   Whoever cuts the next release should be following a written process, not reconstructing
                  it from whoever did it last time's memory.
Severity         COSMETIC. A release is a person's act, outside an agent's change; an unwritten process slows
                 it but does not make the agent's work unsafe.
Engine           `HYG-08`. The engine reads every text or Markdown document whose basename contains
                 `release`. It looks for the three items of a release-process page, outside fenced code:
                 - the steps that cut a release: two or more numbered steps;
                 - how the version is chosen: `semver`, Semantic Versioning or CalVer named, or the
                   word version beside major, minor, patch, bump or Conventional Commits on one line;
                 - who releases: a maintainer, a release manager, or the words "who releases".
                 An item counts in any of the documents. All three is `PASS`, one or two `PARTIAL`,
                 none `FAIL`. A CI workflow file named `release.yml` is **not** a document and does not
                 count. The engine distinguishes a described process from an automated one. No
                 document is `FAIL`.
Method           automated
Look for         Any repository-level document-suffixed file whose basename contains `release`, excluding
                 CI workflow files. In each one, look for the three items.
Rubric           PASS: the release documents hold numbered release steps, a versioning rule and who
                 releases.
                 PARTIAL: they hold one or two of the items.
                 FAIL: no such document exists, or the documents hold none of the items. A
                 release-notes page that only lists versions fails. A `release.yml` CI workflow alone
                 does not satisfy it.
                 NOT_APPLICABLE: never.
                 UNKNOWN when: documents exist but none can be read as text (binary or oversized).
Evidence to cite For PASS, the path and line of each item, which the summary quotes. For PARTIAL or FAIL,
                 the lines of the items found and each document read.
Absence proof    A FAIL for "no release document" states that no document (as opposed to a CI workflow
                 file) whose name contains `release` exists at a repository-level location. A PARTIAL or
                 a content FAIL names each missing item.
Remediation      `add-repo-hygiene`
Pitfalls         A repository automating its release entirely through `.github/workflows/release.yml`,
                 with no page describing the process in prose, is a correct `FAIL` — automation is not
                 documentation, and the two checks (this one and `HYG-09`) read different evidence.
                 The greenfield `RELEASE_PROCESS.md` holds the three items. A page started from it
                 keeps them unless a whole section that holds one is removed.

## HYG-09 — Dependency update automation configured

Why it matters   Dependencies should be patched on a schedule, not discovered stale during an incident. A
                 configuration that silently misses an ecosystem, or whose rules do not reach security
                 updates, looks like a policy and is not one.
Severity         COSMETIC. Stale dependencies are a risk to the product, but an agent's work stays as safe and
                 as checkable; "`TOOL-04` Dependency / security scan verb" is the scored guard.
Engine           `HYG-09`. Dependabot (`.github/dependabot.yml`/`.yaml`, or the same names at the root)
                 or Renovate configuration (`renovate.json[5]`, `.renovaterc[.json]`,
                 `.github/renovate.json`, `renovate.config.js`) at any of its conventional locations.
                 The engine reads it for two defects that hold whatever policy the owner chose:
                 (1) coverage: each ecosystem a manifest names, plus `github-actions` when GitHub CI is
                 detected, has an entry (Node `npm`/`bun`, Python `pip`/`uv`, JVM `maven`/`gradle`, Go
                 `gomod`, Rust `cargo`, .NET `nuget`, Ruby `bundler`, PHP `composer`); Renovate covers
                 every manager unless `enabledManagers` leaves one out; (2) the `target-branch` trap: a
                 Dependabot entry that sets `target-branch` together with `ignore` or `groups`.
Method           automated
Look for         The fixed set of conventional filenames; in a Dependabot file, each `updates:` item's
                 `package-ecosystem`, `target-branch`, `ignore` and `groups`; in a Renovate JSON file,
                 `enabledManagers`.
Rubric           PASS: a configuration exists, every detected ecosystem has an entry, and no entry has
                 the trap.
                 PARTIAL: a configuration exists, but a detected ecosystem has no entry, or an entry sets
                 `target-branch` together with `ignore` or `groups`.
                 FAIL: no file from the fixed configuration set exists at any conventional location.
                 NOT_APPLICABLE: never.
                 UNKNOWN when: every configuration found is unreadable (a Dependabot file with no
                 `updates:` list, invalid Renovate JSON), or an ecosystem is uncovered and one of the
                 files could not be read. `renovate.json5` and `renovate.config.js` count on presence.
Evidence to cite A `file` evidence item citing the configuration path, and for the trap the line of
                 `target-branch`.
Absence proof    A FAIL states that none of the fixed Dependabot/Renovate filenames were found at any of
                 their conventional locations. A coverage PARTIAL names each uncovered ecosystem and the
                 `package-ecosystem` values that would cover it.
Remediation      `add-repo-hygiene`
Pitfalls         The update policy (security pull requests only, majors advisory, a cooldown) is the
                 owner's choice and never a verdict; do not mark a repository down for weekly version
                 updates. `target-branch` matters because Dependabot drops an entry's options for
                 security updates when it is set; security pull requests always go to the default
                 branch. Coverage is per ecosystem, not per directory: a monorepo with one `npm` entry
                 for `/` passes even if a nested `package.json` has no entry. A bot configured entirely
                 through an external dashboard, with no committed file, reads `FAIL` — the engine can
                 only see what is committed.

## HYG-10 — License present

Why it matters   Anyone using or contributing to the code needs to know the terms under which it may be
                  used, without asking.
Severity         COSMETIC. The licence is a legal choice that only the owner makes; it changes who may use the
                 code, not what an agent can do in it.
Engine           `HYG-10`. A root file (root only, unlike most of this family) whose basename starts with
                 `license`, `licence`, `copying`, `copyright` or `unlicense` and is a bare name or
                 document-suffixed file is `PASS`. With none at the root, the engine reads the root README
                 (the one `HYG-01` reads). A line outside fenced code that leaves the licence to the owner
                 as a step still to take is `UNKNOWN`. The line must be an instruction: after an optional
                 list marker, task box or emphasis, it opens with "choose", "pick" or "select", then "a",
                 "the" or "your", then "license" or "licence", in any case. Prose that only mentions the
                 choice does not count. The greenfield scaffold's README says "Choose a license and add a
                 `LICENSE` file". Otherwise it is `FAIL` — a license file elsewhere in the tree does not
                 count.
Method           automated
Look for         A root-level file whose basename starts with one of the five recognised prefixes; with none,
                 a line in the root README that leaves the licence to the owner.
Rubric           PASS: a root license file (one of the five recognised name prefixes) exists.
                 PARTIAL: not used by this check.
                 FAIL: no root license file exists, and the README does not leave the licence to the owner.
                 NOT_APPLICABLE: never.
                 UNKNOWN when: no root license file exists, and the root README leaves the licence to the
                 owner as a step still to take. It earns no credit and carries no finding.
Evidence to cite A `file` evidence item citing the license file path found, for PASS. For `UNKNOWN`, the
                 README line, which the summary names.
Absence proof    A FAIL states that no root-level file starts with any of the five recognised prefixes.
Remediation      `add-repo-hygiene`
Pitfalls         A license mentioned only in `package.json`'s `license` field, or only in `README.md`'s
                 prose, does not satisfy this check — root-only, by design, matches how a license file is
                 conventionally expected and how most tooling discovers it. An `UNKNOWN` closes only when
                 the owner chooses a licence. Never pick one for the owner to turn it green.

## HYG-11 — Branch protection declared as code

Why it matters   Protected-branch rules should be reviewed like any other change, not configured by hand
                  in a settings page nobody diffs. In a two-branch model the release branch must also refuse
                  pull requests from anything but the integration branch, and a ruleset cannot say that.
Severity         COSMETIC. The scored "`TOOL-07` Local guard against commits to a protected branch" and the
                 `CI` checks keep an agent's change off a protected branch; this check asks only that the
                 rules be declared as code.
Engine           `HYG-11`. Declared as code: a GitHub ruleset file (`.github/rulesets/*.json` with a `rules`
                 list; a disabled or tag ruleset protects no branch), the Settings app's top-level `branches:`
                 in `.github/settings.yml`, a Terraform (`.tf`) file with a `github_repository_ruleset`,
                 `github_branch_protection`, `github_branch_protection_v3` or `gitlab_branch_protection`
                 resource (or any `branch_protection` text), or a non-document file whose path contains
                 `branch-protection`/`branch_protection`. When the declared rules protect an integration
                 branch (`dev`, `develop`, `development`, `integration`, `next`) and another branch, a
                 workflow line must read the pull request's source branch: GitHub `github.head_ref`,
                 `GITHUB_HEAD_REF` or `pull_request.head.ref`, GitLab `CI_MERGE_REQUEST_SOURCE_BRANCH_NAME`.
                 A `group:` (concurrency) or `ref:` (checkout) line and a comment do not count. A Markdown
                 page whose name contains `branch-protection` records the rules but does not declare them.
                 The engine never reads live settings (no network).
Method           automated
Look for         `.github/rulesets/`, `.github/settings.yml`, `.tf` files; the workflows for a source-branch
                 job; `stack.ci_providers` for github or gitlab. Optionally, the live rules, as evidence the
                 agent captures; this never changes the engine's verdict. When `gh` is authenticated and the
                 owner allows the read for this run, record the output of
                 `gh api repos/<owner>/<repo>/rulesets` and, for each protected branch,
                 `gh api repos/<owner>/<repo>/rules/branches/<branch>` (no admin scope needed); on GitLab,
                 `glab api projects/<id>/protected_branches`. A rule present live but not in a file, or the
                 reverse, is drift: note it on this check. A 403 or 404 (for example, rulesets on a private
                 repository on a free plan) is "not readable", never a pass.
Rubric           PASS: rules are declared as code, and a two-branch model has a source-branch check.
                 PARTIAL: rules are declared, but a two-branch model has no source-branch check; or only a
                 page describes the rules ("recorded, not declared").
                 FAIL: nothing declares or records the rules, and the detected CI provider (github or gitlab)
                 offers config-as-code.
                 NOT_APPLICABLE: never.
                 UNKNOWN when: a `.github/rulesets/*.json` file is not a readable ruleset and nothing else
                 declares rules; or nothing declares them and no provider offering config-as-code is
                 recognised.
Evidence to cite A `file` evidence item for each file that declares rules; for a two-branch PASS, the
                 workflow line of the source-branch check; for a PARTIAL, the protected branches and the files.
Absence proof    A FAIL names the CI provider(s) detected and states that no ruleset file, Settings file,
                 Terraform resource or page was found. A source-branch PARTIAL names the protected branches
                 and states that no workflow line reads the source branch.
Remediation      `add-repo-hygiene`
Pitfalls         A provider this check does not recognise as offering config-as-code (anything outside
                 github/gitlab) always reads `UNKNOWN`, even if that provider genuinely has no
                 equivalent mechanism — do not read the `UNKNOWN` as "probably fine", only as "not
                 determinable by this check". GitHub does not apply `.github/rulesets/` by itself: a file is
                 the declared intent, and only the live read shows enforcement. A source-branch token used
                 for another purpose (an `echo`, a cache key) passes the source-branch half; read the job.

## HYG-13 — Contributing rules written

Why it matters   A contributor should learn from one file how to set up, which gate to run and how to name a
                  branch, write a commit and open a pull request. A file that only says "thank you" leaves
                  them to guess
                  ([REQ-SH-063](../../spec/readiness-requirements.md#req-sh-063--contributing-rules-written)).
Severity         COSMETIC. The same rules for an agent live in `AGENTS.md` (the scored `AGT` checks); a thin
                 file costs human contributors a guess, caught later by review and CI.
Engine           `HYG-13`, implemented. Reads every document `HYG-05` finds (basename starts with `contributing`, at the
                 root or under `.github/`, `.gitlab/` or `docs/`) for three items. An item counts when any of
                 these files shows it. (a) Setup pointer: a Markdown link to `README.md` or `AGENTS.md`
                 (`](README.md)`, `](../README.md#development)`), or a named setup command: `make setup`,
                 `make install`, `npm install`, `npm ci`, `pnpm install`, `yarn install`, `pip install`,
                 `uv sync`, `poetry install`, `bundle install`, `./mvnw install`, `./gradlew build`,
                 `scripts/setup`, `bin/bootstrap` and the like. (b) The gate: a gate command, a `check`,
                 `verify`, `gate` or `ci` verb on a runner (`make check`, `npm run check`, `./gradlew check`,
                 `mvn verify`, `tox -e check`); and a paragraph that names CI (`CI` in capitals, "continuous
                 integration", "GitHub Actions", "GitLab CI", "pipeline") and says "same" or names a gate
                 command. (c) Branches, commits and pull requests: the words "branch", "commit" and "pull
                 request" (or "merge request", `PR`, `MR`), all three. The words are case-insensitive except
                 `CI`, `PR` and `MR`. Distrust the verdict when the file is not in English or names its gate
                 with a runner the list lacks; read the file and judge the three items by hand.
Method           automated
Look for         The `CONTRIBUTING*` documents at the repository level; in them, the link or setup command,
                 the gate command and the CI paragraph, and the three workflow words.
Rubric           PASS: the contributing documents hold all three items, a to c.
                 PARTIAL: they hold one or two of the three items.
                 FAIL: a contributing document exists and holds none of the three items.
                 NOT_APPLICABLE: never.
                 UNKNOWN when: no contributing document exists (`HYG-05` owns that finding), or none can be
                 read as text.
Evidence to cite The file and line of each item found: the setup pointer, the gate command, the CI line,
                 and the first line of each workflow word. A `FAIL` cites the contributing file at line 1.
Absence proof    A PARTIAL or FAIL names each missing item and the files read for it.
Remediation      `add-repo-hygiene`
Pitfalls         A copy of the setup commands counts as item a, but the file should link the command, not
                 copy it; the check does not judge the copy. The words show that a rule is there, not that
                 it is right: "Never commit secrets" passes the commits word. Rules for branches, commits
                 and pull requests in `AGENTS.md` alone do not count, because `CONTRIBUTING.md` is their
                 home.
