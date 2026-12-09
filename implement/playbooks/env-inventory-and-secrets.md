# Playbook: `env-inventory-and-secrets`

> Theme T3 (secrets and environment). Follows the anatomy in [`README.md`](README.md). Written in IR06.1;
> applied and corrected on a Gradle/Quarkus repository (IR06.2) and a multi-app Node repository (IR06.3).

## Goal

An agent can list every variable a script, build or application reads without seeing one value: a committed
example file declares the names (required or optional), no secret-bearing file is tracked without a recorded
owner decision, and the ignore rules cover every secret shape the audit probes. A repository with no secret
scanner gets gitleaks by default, pinned, with a baseline file for the hits it already has.

## Checks resolved

| Check | Rubric | What this playbook does for it |
|---|---|---|
| EXEC-04 | [09-execution-determinism.md](../../audit/checks/09-execution-determinism.md#exec-04--env-var-inventory-complete) | Builds the names-only inventory and commits an example file that declares every variable the code reads |
| SEC-01 | [12-security-hygiene.md](../../audit/checks/12-security-hygiene.md#sec-01--env-untracked-and-ignored) | Finds tracked `.env`-shaped files and hands each to the owner for a decision; never edits one |
| SEC-02 | [12-security-hygiene.md](../../audit/checks/12-security-hygiene.md#sec-02--no-key-shaped-strings-in-tracked-files) | Counts key-shaped lines by path and line number, wires the repository's existing scanner, or a pinned gitleaks with a baseline file when there is none; never prints a hit |
| SEC-03 | [12-security-hygiene.md](../../audit/checks/12-security-hygiene.md#sec-03--ignore-patterns-cover-secret-shapes) | Adds the missing secret shapes to the ignore file, with a tracked-file check before and after |
| SEC-04 | [12-security-hygiene.md](../../audit/checks/12-security-hygiene.md#sec-04--secret-scanner-wired-in-a-hook-or-ci) | Sets up the scanner that the hook and CI themes run. Its baseline file alone reads `PARTIAL`; a hook or CI step that runs it reads `PASS` |

## Preconditions

- The shared procedure in `SKILL.md` applies: [Stage 3](../SKILL.md#stage-3-apply) (state read first, drift first,
  worktree, one item at a time) and [Stage 4](../SKILL.md#stage-4-close-the-theme) (engine re-check, gate, ending).
- A tracked secret-bearing file the owner decided to keep is a recorded exception, not a finding to re-raise.
- Preferences this playbook reads, when present: `extra.t3` (what the owner already chose for a tracked key
  file), `layout.command_runner` (per-app layout means one example file per app), `ci.edits_authorised`,
  `scanner.choice` (a dependency scanner is not a secret scanner), `format.mass_reformat`. It also reads
  `scanner.secrets` (the secret scanner) and `deps.tool_manifest` (where the repository pins its dev tools).
- No earlier theme is needed. If the command-surface theme
  ([T1 Command surface and quality tools](../SKILL.md#themes)) already named the `security` verb, reuse it in the
  scanner step; do not create a second one.
- **Hard rules, every step:** never print, quote, log or copy a value from any env, properties, realm,
  keystore or credentials file, not in a commit message, a status file or a summary. Count lines, list key
  names. Do not open a `.env`-like file at all (the audit does not, even to confirm a finding). If a judgment
  needs the value ("is this real?"), ask the owner. Rotation and history rewrite are the owner's job: the
  playbook reports and stops.
- **The prose files it writes.** The pointers to the example file go in the instruction file, the CI README and a
  deploy doc, and a doc that names an untracked file gets its path changed (Steps 3 and 9). Each follows the
  [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes). This playbook adds lines to files
  other playbooks own, so it [completes them in place](README.md#lines-in-a-file-another-playbook-owns) by default
  and offers no rewrite (Inputs 5). The example file and the ignore file are not prose: an example file is
  extended and never loses a name (Step 4), and an ignore file is only appended to (Step 6).

## Inputs to ask

1. **Example file name and place.** Detect first: an existing example file (`.env.example`, `.env.sample`,
   `.env.template`, `env.example`, `*.env.example`) is extended, not replaced. If none exists, offer:

   | Option | Pros | Cons |
   |---|---|---|
   | One `.env.example` at the root | The engine reads it with no configuration; one place | Not a dotenv the code loads when the variables are CI or repository variables: it is a documentation file |
   | `scripts/ci/env.example` beside the scripts and their README | Sits next to the code that reads the variables | Covers only the scripts in its folder and below; a reader at the root does not find it |
   | One example file per app and per service (follows a per-app `layout.command_runner`) | Matches the layout; each app's variables stay with the app | Several files to keep aligned; step 5 adds a cross-check |

   "`EXEC-04` Env-var inventory complete" reads four names at any depth: `.env.example`, `.env.sample`,
   `.env.template` and `env.example`. An example file covers the files in its own folder and below it, so a root
   file covers every name, and `api/.env.example` covers only what `api/` reads. Recommend the first. Offer the
   second or the third when the owner wants each file beside the code that reads it. Record the choice as a
   preference. Ask also whether optional framework overrides (for example `QUARKUS_*`) are listed; the default is
   yes, marked optional, names only.
2. **Tracked secret-bearing files.** Take each path from [Steps](#generic) step 3. Show the owner the path and the
   reason it was flagged, never its content. Ask: untrack, keep as a documented exception, or skip. Only the owner can say
   a tracked local-development file holds throwaway values or must stay for developers' setup. A keep or a skip is
   recorded in the owner's words; a skip is final.
3. **Scanner.** Detect the secret scanner the repository already runs. Look for a script that CI calls, a
   pre-commit entry, or a scanner file: `.gitleaks.toml`, `.gitleaksignore` or `.secrets.baseline`. If one
   exists, use it and add no tool (the tool is the owner's choice). A second scanner config would fail
   "`EXEC-07` No competing configs for one concern".
   A repository with none gets gitleaks by default (`scanner.secrets=gitleaks`), the tool this table recommends.
   Show the table with the default marked. The owner opts out, to trufflehog or to no scanner, by asking for it.
   Record the owner's words as the reason. With no scanner, "`SEC-02` No key-shaped strings in tracked files"
   has no guard against a new hit: say so.

   | Tool | Last release | Pros | Cons |
   |---|---|---|---|
   | gitleaks (MIT), the default | v8.30.1, 2026-03-21; repo active 2026-10 | Single binary; fast; history and working-tree scans; config file; large user base | Pattern based, so entropy-only secrets are missed; false positives need an allowlist |
   | trufflehog (AGPL-3.0) | v3.99.7, 2026-10-24 | Verifies some hits against the live service; many detectors | AGPL licence; verification makes network calls with a found credential, which an owner may not want |

   Dropped: detect-secrets (v1.5.0, 2024-05-06; no stable release in over two years). A repository that already
   runs it keeps it.

   Currency checked 2026-10-30 (GitHub releases API, PyPI). Re-check it when the playbook is applied: it
   dates. The [tool currency](../tool-choice.md#tool-currency) rule applies.

   **Pin gitleaks in one place.** Pin it in the manifest where the repository pins its other dev tools. That
   place is the `deps.tool_manifest` preference ([`pin-execution-environment`](pin-execution-environment.md)).
   gitleaks is a Go binary, so the usual place is a `tool` directive in a Go tool module. Use the release the
   table names, re-checked: `go get -tool github.com/zricethezav/gitleaks/v8@<version>` writes the pin, and
   `go tool gitleaks` runs it. A repository that runs pre-commit may keep the one pin as the gitleaks hook's
   `rev:` instead. Never write the version in a hook, a workflow or a `Makefile`. "`EXEC-08` Tool versions
   visible to dependency automation" reads those files for a literal version. Commit `go.sum` with the pin, for
   "`EXEC-02` Lockfile committed and consistent". A new Go tool module keeps its own `go` directive: a parent
   `go.mod` does not reach it for "`EXEC-01` Toolchain pinned / wrapper committed".
   This theme adds the pin and the baseline file. The hook theme runs gitleaks on staged files and the CI theme
   on the full tree, both from this pin ([`add-hooks-and-commit-rules`](add-hooks-and-commit-rules.md),
   [`add-ci-parity`](add-ci-parity.md)).
4. **Realm, vault or identity-provider exports** that contain a secret field (for example a Keycloak realm
   JSON). These are owner-review only: list the paths and the count of secret-field keys per file; ask nothing
   about values; do not edit or template them.
5. **The docs that get a pointer or a path** (`file.<path>`). One item per prose file in the batch, as the
   [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes) says:
   - `complete in place`, the default: add one pointer line to the example file where the doc lists variables
     (Step 9). Keep every owner line.
   - A path change in a doc that names an untracked file (Step 3): show the line before and after in the item.
     The owner's yes to untrack the file (Inputs step 2) is the yes for that line. Its old text goes in the
     item's note.

   No `create`: this playbook writes a pointer only where a doc already lists variables. A rewrite of the whole
   file is its owning playbook's item ([table](README.md#lines-in-a-file-another-playbook-owns)). Record each
   answer with `pref set file.<path> <value>`, the owner's words as `--reason` and `--by owner`. With no owner
   present, `complete in place` runs, no path changes and no answer is recorded.

## Steps

### Generic

1. **Baseline.** Record `git ls-files -ci --exclude-standard` (tracked files an ignore rule matches) and the
   list of tracked paths whose names match a secret shape: `.env`, `.env.*`, `*.env`, `*.pem`, `*.key`,
   `*.p12`, `*.pfx`, `*.jks`, `*.keystore`, `*.crt`, `*.cer`, `id_rsa*`, `id_ed25519*`, `.aws/credentials`.
   Paths only. Also list `!` negation lines in every ignore file: a negation can re-include a secret shape that
   a rule above it ignores.
2. **Inventory the reads, names only.** Search for variable reads with a pattern per source kind (the stack
   subsections give the patterns). Never open a `.env`-like file for this; the code and the scripts are the
   source. In a repository whose scripts and apps were added after the audit, run the inventory over the
   current tree, not the audit's list (new script directories carry variables the audit never saw). Output
   one table: `name | required or optional | read by (script, app or CI) | source file:line`.
   Rules for the table:
   - Shell `${VAR:-default}` or `${VAR-}` marks an optional variable; `${VAR:?msg}` or a bare `${VAR}` under
     `set -u` marks a required one.
   - **Shell builtins and script-internal names are not variables.** `SECONDS`, `RANDOM`, `PWD`, `HOME`,
     `BASH_SOURCE`, loop counters and any name the script assigns before it reads it are not inputs. The
     engine reports some of them as missing (a known engine defect). Do not add them to the example file;
     record each as a false positive with the reason, and say in the example file's header that the
     engine's list is not the inventory.
   - A name assigned in a script and read by a later script is an input of the second one only if no caller sets
     it. A literal assigned at the top of a script (`NAME=value`, no `${NAME:-...}`) is a constant, not an input,
     even when its name looks like a setting; a name that appears only inside a printed hint is container-side.
   - A name the code reads through a multi-line call (the key on the next line) is missed by a one-line grep:
     check each declared-but-unread name with a plain `grep -rn NAME` before calling it stale.
3. **Find tracked secret-bearing files** from the baseline and apply the owner's answer (Inputs step 2).
   Untracking, when the owner chooses it, is `git rm --cached <path>`: keep the working-tree file, fix any doc
   that names it, and do not rotate or rewrite history. If the file is read by a stack script or a compose
   file, find the reader first and say what breaks; verify through the repository's own script, never by
   starting containers by hand. A kept file stays as it is (no edit, no ignore rule changed for it).
   In a doc that names an untracked file, change only the path. An `AGENTS.md` line that forbids committing secrets
   keeps its prohibition word and its concern word. "`AGT-07` Do-not-do / deny rules present" reads both on one
   line. A fenced command that named the file must still resolve, for "`EXEC-06` Documented commands resolve".
   Keep each old line's text in the item's note (Inputs 5).
4. **Write the example file(s)** (Inputs step 1). In a per-app repository write one file per app plus one for
   the script areas (CI, deploy, identity-provider scripts), each with its own false-positive header. Extend an
   existing example file: add the names it lacks, mark a declared name the code never reads `# legacy` (do not
   delete it). In a public-bundle app (`REACT_APP_*`, `VITE_*`) say in the header that every value is published.
   Names only: `NAME=` with a one-line comment (what reads it, required or optional, a placeholder format
   such as `<aws-role-arn>`; low-entropy, never a real-looking value).
   Optional variables are commented out or marked `# optional`. Do not copy a value from any real file.
   A nested example file names every variable read in its folder and below. A variable read in two folders goes
   in an example file that covers both (Inputs 1). Each one counts for "`EXEC-04` Env-var
   inventory complete" for the files it covers.
5. **Cross-check.** Every name in the inventory is in an example file or is on the false-positive list with a
   reason; every name in an example file is read somewhere (a stale name is removed or marked legacy). In a
   per-app layout, check each app's file against its own reads.
6. **SEC-03 ignore rules.**
   1. Run `git ls-files` against each missing shape. A shape that a tracked file already uses (an intentional
      public certificate, a test fixture) gets a named `!` exception with a comment, never a silent gap.
   2. Add the missing shapes from the check's own suggestion list (the audit's SEC-03 output names them): SSH
      private keys, PKCS#12, PFX, keystore, `.crt`, `.cer`, the AWS credentials folder. Append, do not reorder.
      Git applies the last matching rule, so a new order can change what "`SEC-01` .env untracked and ignored"
      sees. The same holds for "`DOC-03` artefacts/ exists and is ignored" and "`CON-03` artefacts/ excluded from
      index and agent reads".
      `*.cer` and `*.crt` share one caveat: a future public certificate needs a named `!` line. Verify with
      `git check-ignore -q` on one sample path per shape, including one under a directory a negation re-includes.
   3. Read each existing `!` line: if it re-includes a secret shape, report it to the owner (do not remove it).
      When the owner keeps the files, add one comment above the negation block saying they are retained by owner
      decision (comment only, no rule change), so the next reader does not try to untrack them.
   4. Re-run `git ls-files -ci --exclude-standard`. A path newly listed was tracked and is now matched by a
      rule: hand it to step 3. An ignore rule never untracks a file, which is why a force-added key stays
      tracked until `git rm --cached`.
7. **SEC-02.** Run the scanner the repository already has (Inputs step 3). With none, wire gitleaks first, unless
   the owner opted out:
   1. Add the pin (Inputs step 3) with its lockfile. Run `go tool gitleaks version`, or the pin's own run, to
      prove it resolves.
   2. Scan in the theme's worktree, which holds no ignored file, with the report outside the repository:
      `go tool gitleaks dir . --redact --no-banner --report-format json --report-path <scratch>/gitleaks.json`.
      Read only each finding's `File`, `RuleID`, `StartLine` and `Fingerprint`. Never print the report; delete it.
   3. Write each existing hit's fingerprint into `.gitleaksignore` at the root, one per line, as gitleaks gives
      it (`<file>:<rule>:<line>`). This is the baseline file: the scan now reports only a new hit. Add no
      `.gitleaks.toml`: the default rules apply. A second security config can fail "`EXEC-07` No competing
      configs for one concern".
   4. Re-run the scan. It must exit 0. List each baselined hit for the owner by path and line, in the state note
      and the pull request body. A baselined hit is recorded debt on SEC-02, never a judgement that it is fake.
      A hit the owner calls real is the owner's to rotate. A hit in a tracked secret-bearing file keeps the
      owner's answer for that file (Inputs step 2). This step never edits or untracks it.

   Record hit counts by path and line, never the line. A hit is a candidate for the owner, not an edit. With a
   scanner the repository already had, list test fixtures with fake tokens as such. Record them in the
   scanner's allowlist only if the owner agrees. Write each entry with the
   scanner's own command, for the file and line as they stand at that commit. "`SEC-02` No key-shaped strings in
   tracked files" accepts an allowlisted hit only on its listed line. A later edit above it means a regenerated
   allowlist.
8. **Realm and identity exports** (Inputs step 4): write the path list and counts into the state note and
   the pull request body, for the owner. No change to the files.
9. **Docs.** Add the example file(s) to the instruction file's variables paragraph and to the CI README, if either
   documents variables by hand: one pointer, not a second copy. If the instruction file says env files are
   ignored and a tracked one exists, record the contradiction; the AGENTS.md theme fixes it. A deploy doc that
   names variables by hand gets one pointer line to the example file, not a copy. Add each pointer in place
   (Inputs 5), and keep every owner line, the hand-written variable list included.

### Gradle and Quarkus

Profile: [`stacks/java.md`](../../audit/stacks/java.md#execution-determinism). Reads to search, names only:
`System.getenv("NAME")`, `@ConfigProperty(name = "x.y")` and `${NAME}` or `${NAME:default}` in
`application.properties`/`application.yaml`; a Quarkus property `a.b.c` is overridable by the variable
`A_B_C` and the framework's `QUARKUS_*` set (optional by definition). `gradle.properties` keys read with
`providers.environmentVariable("NAME")` or `System.getenv` in `build.gradle`. Keystores and JKS files are the
usual force-added file: SEC-03's `*.jks` rule can already exist while one is tracked.

### Node (npm, CRA, NestJS)

Profile: [`stacks/typescript-node.md`](../../audit/stacks/typescript-node.md#execution-determinism). Reads to search,
names only: `process.env.NAME` and `process.env['NAME']`, `ConfigService.get('NAME')` and
`configService.getOrThrow`, schema files (`Joi.object`, `class-validator` environment classes), `REACT_APP_*`
and `VITE_*` (build-time, bundled into the public output, which makes them inventory entries and a
publication risk: say so in the example file's comment), `dotenv`/`env_file` loads. A tracked `local.env` the
owner calls a by-design local file is listed, never opened.

### Dockerfiles, compose and CI

`ARG NAME` and `ENV NAME` in Dockerfiles; `${NAME}`, `${NAME:-x}` and `env_file:` in compose files (the
`env_file` path is a tracked-file candidate for step 3); `vars.NAME`, `secrets.NAME` and `env:` in workflow
files. Repository variables and secrets are not in the repo: the example file is their only declaration.

## Commits

| # | Commit | Checks | Kind |
|---|---|---|---|
| 1 | Untrack the files the owner chose to untrack, `git rm --cached` (only with that answer) | `SEC-01` | bulk |
| 2 | Fix the docs that name an untracked file: the path only, its old line in the item's note (only when a doc names one) | `SEC-01` | hand |
| 3 | Example file(s), names only | `EXEC-04` | hand |
| 4 | Missing secret shapes, named `!` exceptions and the owner-kept comment in the ignore file | `SEC-03` | config |
| 5 | Fake-token fixtures in the scanner's allowlist (only when the owner agrees) | `SEC-02` | config |
| 6 | Pointers to the example file in the instruction file, CI README and deploy doc, added in place, every owner line kept | `EXEC-04` | hand |
| 7 | gitleaks version pin in the tool manifest, with its lockfile (only with no secret scanner and no owner opt-out) | `SEC-02` | config |
| 8 | Baseline file `.gitleaksignore` with the fingerprint of each existing hit (only after commit 7, when the scan finds a hit) | `SEC-02`, `SEC-04` | config |

Commits 7 and 8 exist only where the repository had no secret scanner. They go after commit 4 and before
commit 5. A path that [Steps](#generic) step 6.4 newly lists goes back to step 3: its untracking is one more
commit like commit 1 in the table above, after commit 4.

## Continue on error

- Key-shaped lines the scanner reports in tracked files: counted by path, recorded as debt on SEC-02, not edited.
  The existing CI scan stays as the guard against new ones. A repository with no scanner gets gitleaks, with
  these hits in its baseline file ([Steps](#generic) step 7); the hook and CI themes run it as the guard.
  "`SEC-04` Secret scanner wired in a hook or CI" passes once one of them does.
- A tracked secret-bearing file the owner keeps: a recorded exception (`skipped` with the owner's words, or the
  item `partial` with `--debt "what=tracked secret-bearing files kept,count=N"` and each path in the note). It
  stays as it is; the check keeps reading FAIL in re-audit and the note says why.
- A variable whose owner or requiredness cannot be told from the code: listed as `unknown` in the table, asked
  once, never guessed.
- An ignore shape that would hide an intentional tracked file: add the named `!` exception rather than skip the
  shape.
- No mass edit, no rewrite of a properties or env file to make a scan pass.

## Verification

| Check | Command or file | Expected |
|---|---|---|
| EXEC-04 | Re-run the audit's EXEC-04, or compare the inventory table with the example file; `git diff <base> -- <each doc with a pointer>` | Every inventory name is declared or on the false-positive list with a reason; no value in the file. Each doc's diff only adds its pointer line |
| SEC-01 | `git ls-files` filtered to `.env`/`.env.*` shapes; `git diff <base> -- <each doc that named the file>` | None tracked, or each remaining path is a recorded owner exception (the re-audit still reads FAIL; the note says why). A doc's diff changes only the path, and the old line is in the item's note |
| SEC-02 | The repository's scanner; for a wired gitleaks, `go tool gitleaks dir . --redact --no-banner` (or the pin's own run) | Hit count equals the recorded baseline or lower; no new path. A wired gitleaks exits 0 with `.gitleaksignore`, and its version is written in one manifest only |
| SEC-03 | Re-run the audit's SEC-03; `git ls-files -ci --exclude-standard` | All eleven shapes covered; the ls-files list is empty or each path is a recorded exception |
| SEC-04 | Re-run the audit's SEC-04 after the hook and CI themes | `PASS`; before them, a wired gitleaks with its baseline file reads `PARTIAL` |

## Rollback

`git revert` the commits, newest first: the pointers, the allowlist, the ignore rules, the example file, then the
doc fix and the untracking. Each reverts alone, except the doc fix, which goes with its untracking. The gitleaks
baseline file and its pin revert as a pair, the baseline file first, after any hook or CI step that runs it.
Untracking only removes the path from the index; `git revert` returns it. Nothing was rotated, so nothing else
needs undoing.

## Do-not-do

- Do not print, quote, log or copy a value from any env, properties, realm, keystore or credentials file, and
  do not open a `.env`-like file. This echoes the hard rule [Never touch secrets](../SKILL.md#hard-rules).
- Do not rotate a credential, remove one from history or run a history-rewriting command: report and stop.
- Do not touch a tracked env file the owner keeps; do not add an ignore rule or `git rm --cached` for it.
- Do not re-raise a finding the owner rejected or skipped; new observations go to the pull request body.
- Do not template, edit or "clean" realm or identity-provider exports.
- Do not add gitleaks beside a scanner the repository already runs, and add no scanner after the owner opted
  out. Any scanner other than the default needs the owner's pick.
- Do not put shell builtins or script-internal names in the example file.
- Do not rewrite a doc, or delete an owner line in it, to add a pointer; do not replace a hand-written variable
  list with the pointer.
- Do not start containers or the local stack by hand to test a change; use the repository's scripts, unless the
  person asks for that exact action ([Hard rules](../SKILL.md#hard-rules)).

## State updates

Beyond the shared lines in [Stage 3](../SKILL.md#stage-3-apply) (`in_progress`, the theme rows) and
[Stage 4](../SKILL.md#stage-4-close-the-theme) (the ending):

```bash
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-command "git ls-files -ci --exclude-standard" \
  --verification-result "<empty, or only the recorded exceptions>"
python3 implement/tools/progress.py skip F-nnn --workspace <workspace> --phase <phase> \
  --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set layout.env_example <path> --workspace <workspace> --phase <phase> \
  --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set scanner.secrets <gitleaks|trufflehog|none|the existing tool> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
# One answer per doc that gets a pointer (Inputs 5):
python3 implement/tools/progress.py pref set file.docs.deploy.md complete \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
```

A keystore decision is already a preference (`extra.t3`) when the owner made
it; do not ask again, confirm it in one line.
