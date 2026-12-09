# Playbook: `pin-execution-environment`

> Theme T2 (execution determinism). Follows the anatomy in [`README.md`](README.md). Written in IR05.1;
> applied and corrected on a Gradle repository (IR05.2) and a multi-component Node repository (IR05.3).

## Goal

Every run of the repository gets the same toolchain and the same dependency versions: each ecosystem has a
committed pin (JDK, Node, package manager), each component has a tracked lockfile that matches its manifest, the
pins in CI, Dockerfiles and version files agree with each other, and every tool version the gate runs sits in a
manifest that dependency automation reads.

## Checks resolved

| Check | Rubric | What this playbook does for it |
|---|---|---|
| EXEC-01 | [09-execution-determinism.md](../../audit/checks/09-execution-determinism.md#exec-01--toolchain-pinned--wrapper-committed) | Commits a pin for every detected ecosystem and makes every other place that names a version agree with it |
| EXEC-02 | [09-execution-determinism.md](../../audit/checks/09-execution-determinism.md#exec-02--lockfile-committed-and-consistent) | Commits a lockfile that resolves exactly what the manifest resolves today |
| EXEC-03 | [09-execution-determinism.md](../../audit/checks/09-execution-determinism.md#exec-03--non-interactive-setup-path) | Check only (step 9): [`define-command-surface`](define-command-surface.md) owns the fix |
| EXEC-08 | [09-execution-determinism.md](../../audit/checks/09-execution-determinism.md#exec-08--tool-versions-visible-to-dependency-automation) | Moves each tool version written into a command into a manifest with a lockfile, and has the command read it (step 10) |

## Preconditions

- The shared procedure in `SKILL.md` applies: [Stage 3](../SKILL.md#stage-3-apply) (state read first, drift first,
  worktree, one item at a time) and [Stage 4](../SKILL.md#stage-4-close-the-theme) (engine re-check, gate, ending).
- Preferences this playbook reads, when present: `layout.command_runner` (per component or one root runner; a
  per-component preference forbids a root workspace manifest), `ci.edits_authorised` (whether workflow files may
  be changed), `format.mass_reformat`, `extra.*` entries that name a pin the owner already chose (for example a
  JDK toolchain block). A step that conflicts with one stops and asks
  ([state contract](../state.md#skip-defer-and-preferences)).
- No earlier theme is needed. Run it before any scanner step that reads a lockfile
  ([`configure-quality-tools`](configure-quality-tools.md) blocks `security` until the lockfile exists), and
  before the CI theme ([`add-ci-parity`](add-ci-parity.md)), which copies these pins into workflows.
- The integration branch builds today. Take a baseline first (step 1): a lockfile is only safe if it changes no
  resolved version.
- **The prose files it writes.** The lockfile line goes in the instruction file (Gradle section), a documented
  prerequisite gets the pinned version (Step 6), and a false claim about the lockfiles or the pin is corrected
  (Step 7). Each file follows the [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes). This
  playbook adds lines to files other playbooks own, so it
  [completes them in place](README.md#lines-in-a-file-another-playbook-owns) by default and offers no rewrite
  (Inputs 8). The pin files, the lockfiles, the manifests and the workflows are not prose: they keep the rules of
  the Steps.

## Inputs to ask

1. **Detect first.** List, per ecosystem and per component: the toolchain pin that exists (`gradle-wrapper.properties`,
   `java { toolchain }`, `.nvmrc`, `.node-version`, `.tool-versions`, `engines`, `packageManager`,
   `.python-version`), the lockfile that exists and whether `git ls-files` tracks it, and **every other place that
   names a version**: CI workflows (`java-version`, `node-version`), every `Dockerfile*` `FROM`, compose images,
   `README` and `AGENTS.md` prerequisites. Version drift between those places is a finding of its own; copy the
   values from the files, never from the finding text, which may be stale.
2. **The version itself is the owner's call.** The playbook never assumes a runtime major. Offer the supported
   releases from the project's own schedule (Node: <https://nodejs.org/en/about/previous-releases>; JDK: the
   vendor's support table), say which one CI, the Dockerfiles and the dependencies already use, name the one that
   is in active or maintenance LTS, and say what has to be checked before moving (does the framework and its
   build tool run on that major, does `npm ci` or `./gradlew build` still succeed). When the repository already
   agrees on one version in most places, recommend that one and make the outliers follow it. Record the answer
   as a preference.
3. **Mechanism (Node).** Detect an existing version manager or pin file and keep it. If none exists, offer:

   | Option | Pros | Cons |
   |---|---|---|
   | `.nvmrc` + `engines.node` + `packageManager` per component (recommended) | Read by the engine (`.nvmrc`, `engines.node`); works with nvm, fnm and `actions/setup-node` `node-version-file`; no extra tool in the repository | Three places per component to keep aligned (the file, `engines`, the Dockerfile `FROM`); step 6 adds the cross-check |
   | `.tool-versions` with mise or asdf | One file for Node and other runtimes; the engine reads it | A tool every contributor and CI image must install; an extra concept for a small repository |
   | Volta (`volta` block in `package.json`) | Pins Node and the package manager per project | **Dropped:** the project's own README states it is unmaintained (last release v2.0.2, 2024-12-05); the engine's pin table does not list it |

   Tool currency checked 2026-10-30 (GitHub releases API, Node's `dist/index.json`): nvm v0.40.8 (2026-09-21),
   fnm v1.39.0 (2026-03-06), mise v2026.10.24 (2026-10-30), asdf v0.20.2 (2026-09-22), `actions/setup-node`
   v7.1.0 (2026-10-08). Node release lines then: 22 "Jod" (v22.23.4, 2026-10-20), 24 "Krypton" (v24.22.2,
   2026-10-27), 26 "Lithium" (v26.13.0, 2026-10-28); 25 and 23 are non-LTS. Re-check the table when the playbook
   is applied: it dates.
4. **Mechanism (Gradle).** The wrapper is the Gradle pin; keep it. For the JDK offer:

   | Option | Pros | Cons |
   |---|---|---|
   | `java { toolchain { languageVersion = JavaLanguageVersion.of(N) } }` (recommended) | Built in; the build no longer depends on `JAVA_HOME`; CI and local runs use the same JDK | Gradle fails if no matching JDK is installed, unless a resolver plugin is added |
   | Toolchain block + `org.gradle.toolchains.foojay-resolver-convention` (1.0.0, 2025-05-19) in `settings.gradle` | Downloads the missing JDK automatically | Network fetch of a JDK during a build; one more plugin in `settings.gradle`; owner approves it first |
   | `.sdkmanrc` or `.tool-versions` only | Cheap hint for developers | Not read by Gradle; the engine reads a `.tool-versions` `java` line, not `.sdkmanrc`; does not pin CI |

5. **Lock width (Gradle).** Recommend `dependencyLocking { lockAllConfigurations() }` and one `gradle.lockfile`:
   built into Gradle, read by Dependabot and by OSV-Scanner. Locking only `runtimeClasspath` and
   `compileClasspath` gives a smaller file but leaves test and plugin classpaths free to drift, so EXEC-02 reads
   only partly met. A version catalog alone is not a lock. Record the choice as a preference.
6. **Monorepo or several components with no root manifest.** Per-component lockfiles are accepted when the owner chose a
   per-component layout (`layout.command_runner`). The playbook then verifies each component. It adds no root
   workspace manifest unless the owner asks, because that changes install paths and image builds. The engine
   compares each lockfile with the manifest in its own folder, so a tracked component lockfile in step with its
   manifest reads `PASS` ([EXEC-02](../../audit/checks/09-execution-determinism.md#exec-02--lockfile-committed-and-consistent)).
7. **Where tool versions go (EXEC-08).** List each literal the audit cited (tool, version, file, line) and confirm
   the versions stay as they are: this step moves a version, it never upgrades one. The place follows the stack
   profile; offer the owner the matching option:

   | Stack | Manifest for tool versions | How the command reads it |
   |---|---|---|
   | Node | `devDependencies` of the root (or a `tools/`) `package.json`, with its lockfile | `npx <tool>` with no version, or an npm script |
   | Python | A dependency group (`[dependency-groups] tools`) in a `pyproject.toml`, locked in `uv.lock`; `requirements-dev.txt` with `pip-tools` on a pip project | `uv run <tool>`, or a runner variable that reads the pin from the manifest |
   | Go | A `tool` directive in `go.mod` (Go 1.24 or newer), or a `tools/go.mod` | `go tool <name>` |
   | Rust | No manifest holds a `cargo install` tool: ask the owner; a Renovate custom manager is the fallback | — |
   | Any, with Renovate | A `customManagers` regex entry whose file pattern matches the runner file | The command keeps its version; Renovate updates it in place |

   A tool-installer action's `version` input (`setup-uv`, `pnpm/action-setup`) moves to the file the action reads
   (`version-file:` pointing at the manifest, or `packageManager` in `package.json`). Record the choice as the
   preference `deps.tool_manifest`.
8. **The docs this theme writes to** (`file.<path>`). One item per prose file in the batch, as the
   [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes) says:
   - `complete in place`, the default: add the lockfile line next to the build verbs (Gradle). Keep every owner
     line.
   - A line this theme must change: a documented prerequisite that names another version (Step 6), or a false
     claim about the lockfiles or the pin (Step 7). Show the line before and after in the item. The owner's
     choice of the version (Inputs 2) is the yes for a prerequisite line; a claim needs its own yes. The old text
     goes in the item's note.

   No `create`: this theme adds no doc. A rewrite of the whole file is its owning playbook's item
   ([table](README.md#lines-in-a-file-another-playbook-owns)). Record each answer with
   `pref set file.<path> <value>`, the owner's words as `--reason` and `--by owner`. With no owner present,
   `complete in place` runs, no owner line changes and no answer is recorded.

## Steps

1. **Baseline.** On the theme branch `agentic-readiness/<phase>-determinism` ([Stage 3](../SKILL.md#stage-3-apply), step
   1), record what resolves today: the dependency report (`./gradlew dependencies --configuration <c>`, `npm ls --all`)
   per component, saved outside the repository. Nothing below may change it.
2. **Pin the toolchain** with the mechanism chosen in Inputs, once per ecosystem and per component. Use the
   exact version the owner chose, not a range, in the version file.
3. **Pin the package manager** where the ecosystem has a field for it (`packageManager` in `package.json`;
   the Gradle wrapper for Gradle). Keep the version you already use.
4. **Lock the dependencies.** Generate the lockfile with the tool's own command, from the pinned toolchain, and
   commit it with the manifest. Never hand-edit a lockfile. Keep the tool's own lockfile name.
   "`NAV-03` Structural red flags" leaves only those names out of its size count.
5. **Compare.** Re-run the step 1 reports. The resolved versions must be identical. A difference is a defect in
   this change (a wrong toolchain, a floating version, a forced version the lock did not honour): fix the cause
   before committing, never record it as debt.
6. **Cross-check every other place that names a version** (found in Inputs step 1): CI workflows, `Dockerfile*`
   `FROM` lines, compose images, documented prerequisites. Make each agree with the pin, or read it from the pin
   (`node-version-file: .nvmrc`, `java-version-file`). Edit workflow files only when `ci.edits_authorised` allows;
   otherwise list the mismatches as debt and stop short of the edit. The CI theme
   ([`add-ci-parity`](add-ci-parity.md)) repeats this check. In a prose doc, change only the version on the
   prerequisite line. Keep its old text in the item's note (Inputs 8).
7. **Keep claims true.** A comment or document that says "versions are locked" must be true after this change or
   be corrected: `dependabot.yml` headers and `AGENTS.md` lines are typical. A claim that is stale for a reason
   other than this playbook is recorded and left to the `AGENTS.md` theme, **except** a false claim about the
   lockfiles or the pin this playbook just made true or checked (for example "component X has no tracked
   lockfile" when it has one): correct that line in its own small commit once the owner agrees, and look the
   line up by text, not by the finding's line number (earlier themes move lines). Keep a path and its rule word
   on one line, as "`AGT-06` Architectural boundaries declared" reads them. Keep the old line's text in the
   item's note (Inputs 8).
8. **Tell the scanner theme.** If a scanner reads the lockfile (OSV-Scanner reads `gradle.lockfile` and
   `package-lock.json`), note in the item that the lockfile now exists, so `configure-quality-tools` can unblock
   its `security` verb.
9. **EXEC-03 (check only).** Read the instruction file and the runner for one non-interactive setup command per
   component. If [`define-command-surface`](define-command-surface.md) has not added it, add it there; this
   playbook adds no setup script. Record the engine's limit when the documented command is a project script it
   does not recognise.
10. **Move tool versions (EXEC-08).** With the place chosen in Inputs 7: add each tool, at the same version, to the
    manifest, lock it with the tool's own command (`npm install --save-dev --save-exact`, `uv lock`,
    `go get -tool`), then change each command to read it. Run the gate: it must pass with the same tool versions.
    Make sure `dependabot.yml` (or the Renovate config) has an entry for the manifest's ecosystem and directory
    ([`add-repo-hygiene`](add-repo-hygiene.md), HYG-09). Edit a workflow only when `ci.edits_authorised` allows;
    otherwise list its literals as debt. A repeated copy of a pin (EXEC-08 `PARTIAL`) is removed the same way.
    Four more reads need care:
    - A new tool manifest needs a toolchain pin that reaches it, such as `engines.node` or `requires-python`.
      Else "`EXEC-01` Toolchain pinned / wrapper committed" reads it as an unpinned module.
    - Give a tool manifest no script named like a verb. "`CMD-01` Seven verbs resolvable on one runner" reads
      the scripts of the shallowest `package.json`.
    - Where a workflow or hook line ran the tool, call the verb there or keep the tool's name on the line
      (`go tool actionlint`, `uv run zizmor`). "`TOOL-04` Dependency / security scan verb", "`TOOL-06` Commit
      convention enforced" and "`CI-05` Workflow files are linted" find the tool by its name. "`CI-02`
      Local↔CI parity" maps the line to a verb.
    - Copy the form of the existing update entries, with no `target-branch` beside `ignore` or `groups`.
      "`HYG-09` Dependency update automation configured" reads that pair as a defect.

### Gradle

Profile: [`stacks/java.md`](../../audit/stacks/java.md#execution-determinism).

- Add the toolchain block to `build.gradle` first, then the locking block, then generate the lock. The order
  matters: a lock written under the wrong JDK records the wrong resolution.
- `dependencyLocking { lockAllConfigurations() }`, then `./gradlew dependencies --write-locks` writes one
  `gradle.lockfile` at the project root. Commit it.
- A build with `resolutionStrategy { force ... }` or an `enforcedPlatform` BOM is the case to watch: the lock
  records what resolves *after* those rules, so the before and after reports must match exactly. A mismatch means
  a rule moved.
- Every dependency bump from now on regenerates the lockfile (`--write-locks`, or `--update-locks <group:name>`).
  Say so in the instruction file next to the build verbs, as a line added in place (Inputs 8).
- The engine reads only whether a `gradle.lockfile` exists and is tracked. It does not read `dependencyLocking`,
  and it cannot compare the lock with `build.gradle`. So "`EXEC-02` Lockfile committed and consistent" reads
  `FAIL` for an unlocked Gradle build, which has no lockfile. A tracked root `gradle.lockfile` reads `PARTIAL`
  at best (consistency unverified), never `PASS`. Verify by reading `build.gradle` and `gradle.lockfile`
  directly, then record the finding as [engine-limit debt](#continue-on-error).
- Invoke only through the wrapper (`./gradlew`). Then "`EXEC-06` Documented commands resolve" finds the wrapper
  for each documented Gradle command. The rule is in
  [`spec/command-surface.md`](../../spec/command-surface.md#spelling-per-runner).

### Node (npm, pnpm, yarn)

Profile: [`stacks/typescript-node.md`](../../audit/stacks/typescript-node.md#execution-determinism).

- Per component: the version file (`.nvmrc` holding the exact version), `engines.node` with the matching major
  range, and `packageManager` (`npm@x.y.z`). `.nvmrc` is the stronger pin; `engines` is what the engine and
  `npm` itself read.
- Keep the existing lockfile if it is tracked and `npm ci` passes. Regenerate it only when `npm ci` fails on
  the pinned Node; if that happens, the manifest and lockfile disagree and the owner decides how to repair it.
- Setup is `npm ci` (never a bare `npm install`). Run it in every component on the pinned major and run the
  component's build once.
  A stack start-up script that installs dependencies when `node_modules` is missing must use `npm ci` too; it is
  a one-line edit the owner approves like any script change.
- Create React App components ship `react-scripts` 5, whose build chain predates recent Node majors: build on
  the chosen major before committing the pin, and surface a failure to the owner rather than lowering the pin
  silently.
- CI uses `actions/setup-node` with `node-version-file` pointing at the component's `.nvmrc`
  (`cache-dependency-path` for the component's lockfile).
- A second Dockerfile for the same app (a dev image) may already name the target major while the finding text
  still says an old one: copy every value from the files and list only the places that really differ.
- Docker images build only through the repository's own scripts, never by hand, unless the person asks for that
  exact action ([Hard rules](../SKILL.md#hard-rules)). Align the Dockerfile `FROM` and any dev Dockerfile with
  the pin.

### .NET (NuGet)

- The SDK pin is `global.json` (`sdk.version`, with a `rollForward` policy the owner chooses).
- NuGet writes `packages.lock.json` only when a project sets `RestorePackagesWithLockFile` to `true`. Set it once
  in `Directory.Build.props` at the root, or in each project. Run `dotnet restore` and commit every
  `packages.lock.json` it writes, one beside each project.
- CI restores with `dotnet restore --locked-mode`, so a restore that would change a lock fails.
- The engine compares only a root `packages.lock.json` with the project files in the root folder. A lock beside
  each project of a solution is tracked but not compared, so "`EXEC-02` Lockfile committed and consistent" reads
  `PARTIAL`
  ([check pitfall](../../audit/checks/09-execution-determinism.md#exec-02--lockfile-committed-and-consistent)).

### PHP (Composer)

- The PHP pin is a `.php-version` file, a `php` line in `.tool-versions`, or a key in `composer.json`.
  "`EXEC-01` Toolchain pinned / wrapper committed" reads `config.platform.php` first, then `require.php`.
  `config.platform.php` makes Composer resolve as if that PHP ran; `require.php` only refuses an install outside
  the range.
- Each `composer.json` is its own unit: a parent `composer.json` does not pin a nested Composer project. Pin
  each one in its own `composer.json`, or put a `.php-version` in its folder or a parent folder. A project no
  pin reaches reads `PARTIAL`.
- The lockfile is `composer.lock`. Keep a tracked one if `composer install` passes. With none, run
  `composer install` once, and commit each `composer.lock` it writes, one beside each `composer.json`.
- CI installs with `composer install`, never `composer update`, so it installs what the lock records.
- The engine reads only whether each `composer.lock` exists and is tracked. It does not compare the lock with
  `composer.json`, so "`EXEC-02` Lockfile committed and consistent" reads `PARTIAL` at best (consistency
  unverified). Verify by running `composer install`, then `git status --porcelain`. Then record the finding as
  [engine-limit debt](#continue-on-error).

### Ruby (Bundler)

- The Ruby pin is a `.ruby-version` file or a `ruby` line in `.tool-versions`. "`EXEC-01` Toolchain pinned /
  wrapper committed" does not read the `ruby` line of a `Gemfile` or the `RUBY VERSION` of `Gemfile.lock`.
  Commit one of the two pin files.
- The lockfile is `Gemfile.lock`. Keep a tracked one if `bundle install` passes. With none, run
  `bundle install` once and commit the `Gemfile.lock` it writes.
- CI installs with Bundler's `frozen` setting (`BUNDLE_FROZEN=true`), so an install that would change the lock
  fails.
- The engine reads only whether each `Gemfile.lock` exists and is tracked. It does not compare the lock with the
  `Gemfile`, so "`EXEC-02` Lockfile committed and consistent" reads `PARTIAL` at best (consistency unverified).
  Verify by running `bundle install`, then `git status --porcelain`. Then record the finding as
  [engine-limit debt](#continue-on-error).

## Commits

Steps 1, 5, 8 and 9 make no commit.

| # | Commit | Checks | Kind |
|---|---|---|---|
| 1 | Toolchain pin: `.nvmrc` and `engines.node`, or the Gradle toolchain block | `EXEC-01` | config |
| 2 | Package-manager pin, `packageManager` (Node only) | `EXEC-08` | config |
| 3 | Lockfile from the tool's own command, with the `dependencyLocking` block on Gradle (only when none is tracked, or by owner choice) | `EXEC-02` | bulk |
| 4 | Instruction-file line: a dependency bump regenerates the lockfile, added in place, every owner line kept (Gradle only) | `EXEC-02` | hand |
| 5 | Stack start-up script installs with `npm ci` (only when it runs a bare install) | `EXEC-02` | hand |
| 6 | `Dockerfile*`, compose images and documented prerequisites match the pin; in a doc only the version on the line, its old text in the item's note | `EXEC-01` | hand |
| 7 | CI workflows read the pin (only with `ci.edits_authorised`) | `EXEC-01` | wiring |
| 8 | A false claim about the lockfiles or the pin, corrected, its old text in the item's note (only once the owner agrees) | - | hand |
| 9 | Tool versions in a manifest, with its lockfile, at the same versions | `EXEC-08` | bulk |
| 10 | Each command reads the tool from the manifest (workflows only with `ci.edits_authorised`) | `EXEC-08` | wiring |
| 11 | `dependabot.yml` or Renovate entry for the tool manifest (only when missing) | `EXEC-08` | config |

## Continue on error

- A lockfile that changes a resolved version is not debt: fix the cause before committing.
- A mismatch in a file the owner has not authorised editing (CI, a Dockerfile in another team's folder) is
  debt: count the mismatched places, record them with `--debt`, mark the item `partial`, and list each place
  in the note. There is nothing to ratchet; the CI theme
  ([`add-ci-parity`](add-ci-parity.md)) closes it.
- Some "`EXEC-02` Lockfile committed and consistent" `PARTIAL` findings are an engine limit. Their statement
  says "`<lockfile>` is tracked, but the engine does not compare `php` lockfiles" (or `ruby`, `jvm`). No edit
  turns one into `PASS`. Run the verification its ecosystem section gives. When it is clean, mark the item
  `partial` with `--debt "what=engine cannot compare this lockfile with its manifest,count=1"`. The note names
  the lockfile and quotes the verification result. Report-only is the wiring: there is no count to ratchet. A
  failed verification is no debt: fix the lockfile first. An `EXEC-02` `PARTIAL` with any other reason is not
  covered here.
- A component whose build fails on the pinned major: record `blocked` with the error and the owner's options
  (a different major, an upgrade of the failing dependency). Never pin a version the build cannot use.

## Verification

| Check | Command or file | Expected |
|---|---|---|
| EXEC-01 | Read the pin file per ecosystem; `grep` the version in every workflow and `Dockerfile*`; `git diff <base> -- <each doc>` | One pin per ecosystem and component; every other place names the same version. A doc's diff changes only the version on a prerequisite line, with its old text in the item's note |
| EXEC-02 | Gradle: `./gradlew dependencies` compared to the step 1 report, read `gradle.lockfile`. Node: `npm ci` per component, then `git status --porcelain`. `git diff <base> -- AGENTS.md` | Gradle: identical resolved versions, lockfile tracked. Node: `npm ci` succeeds and leaves the tree clean. The instruction file's diff only adds the lockfile line, and a corrected claim changes only its line, with the owner's yes |
| EXEC-03 | Read the instruction file | One non-interactive setup command per component (owned by `define-command-surface`) |
| EXEC-08 | Launcher run; `grep` each cited line | No literal tool version in a command, workflow or hook; each tool is in a manifest with a lockfile; `PASS` |

Also run the repository's own gate (`./gradlew build`, `npm run build` per component) once on the pinned
toolchain. Read the CI run on the branch too: it must be green. The engine's re-audit still reads EXEC-02 as
`PARTIAL` for a Gradle, Composer or Bundler lockfile, whose consistency it does not read. Record that as
[engine-limit debt](#continue-on-error) with the evidence above.

## Rollback

Revert the commits newest first. First the dependency-automation entry, the commands and the tool manifest.
Then the claim correction, the CI workflows, the `Dockerfile*` and prerequisite alignment, and the start-up script.
Last the instruction-file line, the lockfile with its locking block, the package-manager pin and the toolchain pin.
No two commits must go together: a CI workflow that reads `.nvmrc` is reverted before the pin it reads. No
dependency version changed, so no runtime change needs undoing.

## Do-not-do

- Do not choose a runtime major for the owner, and do not move a major in this theme without the owner's
  decision and a green build on it.
- Do not hand-edit a lockfile or regenerate one that already passes.
- Do not run `npm install`, `npm update` or `./gradlew dependencies --update-locks` to "refresh" while
  locking: the point is to record what resolves today.
- Do not add a root workspace manifest to a per-component repository unless the owner asks.
- Do not edit workflow files without `ci.edits_authorised`.
- Do not build images or start containers by hand: use the repository's scripts, unless the person asks for that
  exact action ([Hard rules](../SKILL.md#hard-rules)).
- Do not install a version manager the owner did not approve.
- Do not upgrade a tool while moving its version into a manifest.
- Do not rewrite a doc, or change an owner line in it beyond the version or the false claim the owner agreed to.

## State updates

Beyond the shared lines in [Stage 3](../SKILL.md#stage-3-apply) (`in_progress`, the theme rows) and
[Stage 4](../SKILL.md#stage-4-close-the-theme) (the ending):

```bash
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-command "./gradlew dependencies (before and after)" \
  --verification-result "<resolved versions identical; gradle.lockfile tracked>"
python3 implement/tools/progress.py set-status F-nnn partial --workspace <workspace> --phase <phase> \
  --debt "what=version mismatch in CI,count=2" --note "<places, why not edited>"
python3 implement/tools/progress.py set-status F-nnn partial --workspace <workspace> --phase <phase> \
  --debt "what=engine cannot compare this lockfile with its manifest,count=1" \
  --note "<lockfile>: composer install, then git status --porcelain: clean"
python3 implement/tools/progress.py pref set tools.node_major <value> --reason "<owner's words>" \
  --by owner --workspace <workspace> --phase <phase>
# One answer per doc this theme writes to (Inputs 8):
python3 implement/tools/progress.py pref set file.agents.md complete --reason "<owner's words>" \
  --by owner --workspace <workspace> --phase <phase>
```

Owner choices to record as preferences: runtime major, pin mechanism, Gradle lock width, accepted
per-component lockfiles, and the answer for each doc this theme writes to.
