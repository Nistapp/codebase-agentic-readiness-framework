# Playbook: `register-index`

> Theme T8 (hygiene and index freshness). Follows the anatomy in [`README.md`](README.md). Written in IR11.1;
> applied and corrected on a Gradle repository (IR11.2) and a multi-component Node repository (IR11.3). Its sibling
> [`add-repo-hygiene`](add-repo-hygiene.md) owns the hygiene files of the same theme.

## Goal

An agent that opens the repository can reach the code index without being told how: the index server is registered
where the harness the team uses reads it, an index exists for this checkout, and the repository says when to refresh
it. An audit run on any machine reaches the same verdict, because the registration an audit relies on is committed,
not left in one developer's home directory.

**The rule this playbook enforces: user-level configuration needs consent.** The playbook never edits a file under
`$HOME` or an XDG directory unless the owner said so and the state records it. A committed project-level `.mcp.json`
is the default, whatever a user-level config says: the baseline item `baseline.mcp-json` writes it. It makes every
contributor's agent start a local tool, so the owner may opt out at triage.

## Checks resolved

| Check | Rubric | What this playbook does for it |
|---|---|---|
| IDX-01 | [01-discovery-and-index.md](../../audit/checks/01-discovery-and-index.md#idx-01--codebase-memory-mcp-registered-for-this-repository) | A project-level MCP config that names the index server for the harness the team uses, or a documented user-level registration with the gap recorded. Trigger: a confirmed finding, or the baseline item `baseline.mcp-json`, applied by default (Preconditions) |
| IDX-02 | [01-discovery-and-index.md](../../audit/checks/01-discovery-and-index.md#idx-02--an-index-exists-for-this-checkout) | The index is built for this checkout (`index_repository`) and answers a structural query |
| IDX-03 | [01-discovery-and-index.md](../../audit/checks/01-discovery-and-index.md#idx-03--index-freshness-vs-head) | A freshness rule in the instruction file and a freshness query (`detect_changes`) as the evidence |

**IDX-01 and IDX-02 are blockers; IDX-03 is a degrader.** Work in the order listed: nothing can be indexed before the
server is reachable, and freshness means nothing before an index exists.

**What the engine can and cannot see.**

- IDX-01 reads project-level files in the target (`opencode.json`, `.mcp.json`, `.cursor/mcp.json`,
  `.vscode/mcp.json`, `.gemini/settings.json`, `.codex/config.toml`) and, unless `--no-user-config` is given, user-level
  files under `$HOME`. A harness whose file is not in that list reads `UNKNOWN` or `FAIL` although it works; ask which
  harness the team uses and look there directly.
- IDX-02 reads a machine-local store. The store is not part of the repository, so the result depends on the machine.
- IDX-03 compares the store's recorded revision with `HEAD`. The store schema records the project root and index time
  but no revision, so the engine's own verdict is `UNKNOWN` by construction. A tool freshness query is the stronger
  evidence. Do not describe that `UNKNOWN` as a soft failure, and do not claim the playbook makes the engine verdict
  `PASS`.
- `--no-user-config` makes an audit independent of the machine: the engine reads no user-level file, and IDX-01 then
  says "no project-level config" when none is committed. A committed project-level file is the only way an
  `--no-user-config` audit finds the registration.
- An audit without `--no-user-config` reports IDX-01 `PARTIAL` on a user-level config alone, never `PASS`. Its
  finding asks for the project file, which the baseline item `baseline.mcp-json` also writes (Preconditions).

## Preconditions

- The shared procedure in `SKILL.md` applies: [Stage 3](../SKILL.md#stage-3-apply) (state read first, drift first,
  worktree, one item at a time) and [Stage 4](../SKILL.md#stage-4-close-the-theme) (engine re-check, gate, ending).
- A skipped IDX-03 (moment in time, remedy is re-indexing) is not re-proposed.
- The IDX-01 step (Steps 2, `project-file`) runs on a confirmed IDX-01 finding. With no finding, it runs for the
  baseline item `baseline.mcp-json`, also when a user-level config registers the server
  ([Work a baseline item](../state.md#work-a-baseline-item)). The item is `apply`, asked once in the triage baseline
  block; `skip` only when the owner opts out. Its own command in [`baseline.json`](../baseline.json) shows that
  `.mcp.json` is tracked and names the server.
- **Drift** ([Stage 3](../SKILL.md#stage-3-apply), step 2): a finding that says "the index predates `HEAD`" is true only
  for the moment it was measured; re-measure instead of repeating it.
- **T7 done or `partial`.** The freshness rule is a line in the instruction file
  ([`adapt-agents-md`](adapt-agents-md.md) owns that file; this playbook adds one line, in the section the T7 work
  chose).
- **The prose files it writes.** Lines in the instruction file (Steps 2, 5 and 7) and a section in a docs page
  (Steps 2 and 7). Each follows the [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes).
  This playbook adds lines to files other playbooks own, so it
  [completes them in place](README.md#lines-in-a-file-another-playbook-owns) by default and offers no rewrite
  (Inputs 6). `.mcp.json`, a harness copy and the ignore file are config: they keep this playbook's own rules.
- The index tool is installed on the machine that runs the playbook, or the person installs it after Step 3's offer.
  This playbook installs nothing.
- Preferences this playbook reads, when present:

| Key | Effect |
|---|---|
| `index.registration` | `project-file`, `document-only` or `none`: what the owner chose for this repository (Inputs 2) |
| `baseline.mcp-json` | `apply` (default, asked once in the triage baseline block): Step 2 writes or extends the project `.mcp.json`, also with no IDX-01 finding. `skip` only when the owner opts out. With no finding, the item's own command in [`baseline.json`](../baseline.json) proves it ([Work a baseline item](../state.md#work-a-baseline-item)) |
| `index.user_config_consent` | `yes`: the owner allowed one named user-level edit. Absent or `no`: never edit a user-level file |
| `index.freshness` | `agents-md-rule` (default), `hook` or `auto-refresh-documented` (Inputs 3) |
| `index.first_run_offer` | `yes` (default) or `no`: whether the target's instruction file makes the first-run setup offer (Inputs 5) |
| `agents_md.harness_deny` | Independent; a committed MCP config is not a permission file, but check both are consistent |

## Inputs to ask

No dependency is installed. Ask:

1. **Which harness, and what is already registered.** Detect from `AGENTS.md`, the vendor pointer files, and the project
   directories (`.vscode/`, `.cursor/`, `.claude/`, `.gemini/`, `.codex/`). List every config file found, project-level
   first, then user-level (read-only: report the path and whether it names the server, never print the file).
2. **Registration form.** The playbook offers both forms; the owner picks one per repository,
   and the answer is recorded as `index.registration`:

   | Form | What the repository gets | Pros | Cons |
   |---|---|---|---|
   | `project-file`: a committed project-level config for the harness the team uses (detected, not assumed) | One small file, for example `.mcp.json` for Claude Code | A `--no-user-config` audit passes; contributors get the registration for free | The file names a command that may be installed at a different path on each machine; every contributor's agent starts a local tool without asking, so it is a team decision |
   | `document-only`: a section in `AGENTS.md` or a docs page saying how to register the server at user level | Text only | No committed config, no consent question | IDX-01 (a blocker) stays `FAIL` under `--no-user-config`; the item is `partial` |

   If the server command differs between machines, the project file uses the bare command name so each machine's `PATH`
   resolves it, and the page says which one to install. Offer one file per harness the team uses, not one for every
   harness.

   **Default: `project-file`, as one `.mcp.json` at the repository root** (owner decisions, 2026-11-07 and
   2026-11-09). It is the most
   widely known name and uses the common `mcpServers` format. No single file is read by every harness: Cursor reads
   `.cursor/mcp.json`, VS Code `.vscode/mcp.json`, opencode `opencode.json`, Gemini CLI `.gemini/settings.json`. So
   make `.mcp.json` the one source of truth, and have the instruction file say: "Tools that read another file copy
   the `codebase-memory-mcp` entry from `.mcp.json`." That line names `.mcp.json` as a source, not as a file to
   read first, so "`AGT-10` Instruction indirection resolved" passes it. Add a second file only when the team asks
   for it. A user-level registration does not change this default. With no IDX-01 finding, do not ask the form
   again: the triage answer `baseline.mcp-json=apply` stands for `project-file`. The entry is
   the bare command, so it works on any stack and any system where the binary is on `PATH`:

   ```json
   {
     "mcpServers": {
       "codebase-memory-mcp": {
         "command": "codebase-memory-mcp"
       }
     }
   }
   ```

3. **Freshness.** Default `agents-md-rule`: one line in the instruction file. Alternatives,
   offered only if the owner asks: a git hook that calls the refresh (machine-specific command, skipped by
   `--no-verify`), or a statement that the tool refreshes itself (an unverifiable claim; document it only with the
   freshness query beside it).
4. **User-level edit.** Ask only if the owner wants the playbook to edit a file under `$HOME`. Show the exact file and
   the exact change first. Without a recorded `index.user_config_consent=yes`, do not touch it; give the owner the text
   to add.
5. **First-run offer in the target.** The target gets the offer this framework makes in its own repository
   ([Set up the agent tools](../../docs/how-to/set-up-agent-tools.md#for-agents-the-first-run-offer)).
   The first agent that changes the repository asks the person once to set up the index server. It costs one line
   in the instruction file and one docs section. The offer still asks before it writes anything, and it never edits
   a user-level config.
   - a. **Add the offer (default).** Record `index.first_run_offer=yes`. Step 7 adds the section and the line.
   - b. **No.** Only when the owner asks for it. Record `index.first_run_offer=no`, with the owner's words as the
     reason, and skip Step 7.
6. **The instruction file and the docs page** (`file.agents.md`, `file.<docs page>`). One item per file in the
   batch, as the [rule for the files a playbook writes](../SKILL.md#files-a-playbook-writes) says:
   - `complete in place`, the default: add this playbook's lines or section where the file's own sections put
     them, and keep every owner line.
   - `create`: no instruction file exists. Write the skeleton of [Stage 3, step 11](../SKILL.md#stage-3-apply)
     first. This playbook creates no docs page: its section goes in a page that exists.

   A rewrite of the whole file is its owning playbook's item
   ([table](README.md#lines-in-a-file-another-playbook-owns)). Record each answer with
   `pref set file.<path> <value>`, the owner's words as `--reason` and `--by owner`. With no owner present,
   `complete in place` runs and no answer is recorded.

## Steps

### Generic

1. **Baseline.** Run the audit launcher with `--no-user-config` for IDX-01 to IDX-03, and once without it. Record both
   verdicts: the difference shows how much depends on the developer's home directory.
2. **Register (IDX-01).** Per Inputs 2:
   - `project-file`: create the harness's project config with one server entry named `codebase-memory-mcp`. Use the file
     name and key the harness's current documentation names (formats change; check the vendor's page and cite the date).
     Keep the entry minimal (a command, no secrets, no machine-specific absolute path). Do not edit an existing project
     config's other entries.
   - **`.mcp.json` by default (`baseline.mcp-json`).** With no IDX-01 finding, this step runs for the baseline item.
     Set the item `in_progress` and run its own command first. When it shows the entry, end the item `done` with no
     commit. Write the file whatever the user-level config says: a user-level registration is not a reason to skip.
     Never edit a user-level file for it ([Inputs](#inputs-to-ask) 4).
     - **No `.mcp.json`.** Create it with the entry of Inputs 2.
     - **An `.mcp.json` without the entry.** Add the `codebase-memory-mcp` entry as the last key of its `mcpServers`
       object. With no `mcpServers` key, add one with the entry as the file's last key. Keep every other server and
       key, their order and the file's indent. Check that the file still parses, for example with
       `python3 -m json.tool .mcp.json`.
     - **An entry named `codebase-memory-mcp` already.** Keep it as written, also when its command differs. Tell the
       owner when it holds an absolute path.
     - **A file that is not a JSON object, or an `mcpServers` that is not an object.** Stop: the entry cannot be added
       without rewriting the owner's file. The item does not apply (its `not_applicable_when`). Tell the owner.
   - `document-only`: add a short section to the docs page or `AGENTS.md` that says how to register the server for each
     harness the team uses. Mark IDX-01 `partial` (see Continue on error). Put a registration command in a fenced
     block of `AGENTS.md` only when its first word resolves. A harness CLI such as `agy` does not, and "`EXEC-06`
     Documented commands resolve" reads every fenced command there. Write such a command as inline code in prose.
3. **Offer the setup to the person running this playbook.** The index server must run in the person's own harness
   before Step 4 can build the index. Ask once, and do nothing without a yes:
   - Name the harness from your own knowledge. If you are not sure, ask. Explain the server in two sentences: what it
     gives the agent, and that it needs the `codebase-memory-mcp` binary on `PATH`.
   - When the binary is missing, give the install routes from the server's own documentation. Choose by the
     target's stack. Where Node is the toolchain: `npm install -g codebase-memory-mcp`. Otherwise: the install script
     with `--skip-config` (macOS, Linux), or the quick start (Windows). Never run an installer yourself.
   - With a yes, write the entry for that harness at project scope, from `.mcp.json`, in the harness's own format
     (table below). Do not commit a harness copy: add its path to the target's ignore file, in the file's own style.
     Then tell the person to restart the harness and approve or trust the server.
   - With a no, record nothing in the target, say that Steps 4 and 5 need the server, and mark IDX-02 `blocked`
     with the reason.

   | Harness | Where the project entry goes | Shape of the entry |
   |---|---|---|
   | Claude Code | `.mcp.json` itself | Nothing to write; the person approves the server on the next start |
   | VS Code with Copilot | `.mcp.json` itself | Nothing to write; the person trusts the folder |
   | Cursor | `.cursor/mcp.json` | `mcpServers.<name>`: `{"type": "stdio", "command": "codebase-memory-mcp"}` |
   | Gemini CLI | `.gemini/settings.json` | `mcpServers.<name>`: `{"command": "codebase-memory-mcp"}` |
   | opencode | `opencode.json` | `mcp.servers.<name>`: `{"type": "local", "command": ["codebase-memory-mcp"]}` |
   | Codex CLI | `.codex/config.toml` (trusted projects only) | `[mcp_servers.codebase-memory-mcp]` with `command = "codebase-memory-mcp"` |
   | Antigravity | User level only | Give the person `agy mcp add codebase-memory-mcp -- codebase-memory-mcp` to run |

   The formats were checked for this framework's own repository on 2026-11-09 (`dev/mcp_config.py`). They change:
   confirm the file and key on the vendor's current page before you write, and cite the date in the note.
4. **Build the index (IDX-02).** Run `index_repository` for this checkout (root path), then confirm it answers:
   `list_projects` shows the project and root, and `get_architecture` returns a summary whose file counts match the
   repository (`git ls-files | wc -l` within the engine's own filtering). An index of another checkout, or of a path
   under a different name, is not this checkout's. Do this on the integration branch's latest commit, or on the branch
   the playbook is working in, and say which.
5. **Freshness (IDX-03).** Add one line to the instruction file: the agent re-indexes at the start of a task and after
   the last commit, and checks freshness with `detect_changes`. Write the sentence in the file's own voice, in the
   section where the file already keeps tool guidance. Add it in place (Inputs 6), and keep it within the 400-line
   [budget](../../audit/checks/02-agent-governance.md#the-a14-rubric-r-16-score-content-not-presence).
   Run `detect_changes` and record the result as the evidence; if it names changed files, re-index and run it again.
6. **Language server (advisory).** Optional, and never a gate: the target's `typecheck` verb stays the source of
   truth. Never install a language server. How each harness reaches one is in
   [Language Servers Beside the Code Index](../../docs/framework/tool-ecosystem.md#language-servers-beside-the-code-index);
   link it, do not restate it. Check that the repository gives a server the inputs its stack needs:
   - Node: a `tsconfig.json` per package, or project references from the root one.
   - Python: a pyright or basedpyright config that mirrors the type-check gate's import paths.
   - Go: a `go.work` when the repository has several modules.
   - Rust: a root `[workspace]` when it has several crates.
   - .NET: a `.sln` when it has several projects.
   - Java: the Gradle or Maven build with its wrapper; nothing more.

   Report a missing input as a note, not a finding. Add it only with the owner's yes, in its own commit. Read
   EXEC-07's rubric first: a pyright config beside mypy may count as a second type-checker config. A workspace
   file (`go.work`, a Cargo `[workspace]`) can change the components the engine sees. So run "`AGT-02` Component
   coverage by instruction files" and "`CMD-01` Seven verbs resolvable on one runner" after the commit. If either
   verdict falls, revert the commit and tell the owner.
7. **First-run offer ([Inputs](#inputs-to-ask) 5).** By default (`index.first_run_offer=yes`); skip this step only
   with `no`. Add a short section with the offer's steps to the docs home that T6 Docs and navigation chose:
   1. Name your harness.
   2. If the record file says this harness was asked, stop.
   3. Check that the binary is on `PATH`.
   4. Explain the server and ask once.
   5. With a yes, write the entry from the table in Step 3. Never edit a user-level file. A harness that reads
      only a user-level config gets the command for the person to run.
   6. Record the answer.

   The record is one git-ignored file (`.agentic-readiness/setup.json`, one key per harness). Add its folder to the
   target's ignore file. Then add one line at the top of the instruction file: "Setup offer, once per harness: follow
   `<docs page>#<section>` before the first change." Keep the line within the 400-line
   [budget](../../audit/checks/02-agent-governance.md#the-a14-rubric-r-16-score-content-not-presence). The line names a
   one-time step, not a file to read before every change. "`AGT-10` Instruction indirection resolved" reads a line such
   as "read X first" or "before you change anything, read X" as a deferral. The target has no helper script: the agent
   follows the section by hand. Add the section and the line in place (Inputs 6), and keep every owner line of both
   files.

### Gradle and Quarkus

Profile: [`stacks/java.md`](../../audit/stacks/java.md). Generated sources under `build/` and `.gradle/` are not part
of the index; confirm `get_architecture` does not list them. If the repository's tool-state directory (`.codebase-memory/`)
exists, check it is ignored and untracked (CON-03, owned by [`add-deny-rules`](add-deny-rules.md)).

### Node (npm, NestJS, React)

Profile: [`stacks/typescript-node.md`](../../audit/stacks/typescript-node.md). `node_modules/`, `dist/` and `build/` are
not indexed. In a repository with several apps, one index covers the root; the freshness check names the root, not an app.

## Commits

One commit per concern. Building the index (Step 4) commits nothing: the index is machine-local.

| # | Commit | Checks | Kind |
|---|---|---|---|
| 1 | Project config, `.mcp.json`: created, or the `codebase-memory-mcp` entry added to an existing one with its other servers kept (default: an IDX-01 finding or `baseline.mcp-json`; not with `document-only`; none when the entry exists) | `IDX-01` | config |
| 2 | Instruction-file line, added in place: other harnesses copy the entry from `.mcp.json` (same condition as 1) | `IDX-01` | hand |
| 3 | Registration section in the docs or `AGENTS.md`, added in place (only with `document-only`) | `IDX-01` | hand |
| 4 | Ignore rule for the harness copy (only on a yes, for a harness that needs a copy) | `IDX-02` | config |
| 5 | Freshness line in the instruction file, added in place, every owner line kept | `IDX-03` | hand |
| 6 | Language-server input (one per input the owner accepted) | - | config |
| 7 | First-run offer section in the docs, added in place, every owner line kept (default; not with `index.first_run_offer=no`) | - | hand |
| 8 | Ignore rule for `.agentic-readiness/` (same condition as 7) | - | config |
| 9 | Instruction-file line pointing at the offer section, added in place (same condition as 7) | - | hand |

## Continue on error

- **IDX-01 under `--no-user-config` with the `document-only` form:** `partial`, `--debt "what=no project-level
  registration,count=1"`. This is the owner's choice, not an error; the note says so.
- **IDX-03 engine verdict `UNKNOWN`:** the store records no revision. The item is `partial` when the freshness rule is
  written and `detect_changes` is clean, with
  `--debt "what=engine cannot verify freshness (store records no revision),count=1"`. The note quotes the tool result
  and the engine limitation. It is never `done` on the engine's word alone. This is not a bug of the repository.
- **An index that cannot be built** (tool error, out of memory): `blocked` with the error quoted; do not work around it.
- None of this is a count of violations, so no ratchet or baseline file applies: report-only is the wiring.

## Verification

The engine re-check ([Stage 4](../SKILL.md#stage-4-close-the-theme), step 1) runs with and without `--no-user-config`.

| Check | Command or file | Expected |
|---|---|---|
| IDX-01 | Launcher with `--no-user-config`; read the project config; the own command of `baseline.mcp-json` in [`baseline.json`](../baseline.json); `git diff <base> -- .mcp.json` | `project-file` (default): `.mcp.json` is tracked and names `codebase-memory-mcp`, `PASS` also under the flag, and an existing file shows only added lines. `document-only`: `FAIL` under the flag, item `partial`. With `baseline.mcp-json=skip` and no finding: no change to `.mcp.json` |
| IDX-02 | `list_projects` and `get_architecture` | The project is listed with this root; counts match; `PASS` |
| IDX-03 | `detect_changes` against `HEAD`; the instruction file's line; `git diff <base> -- AGENTS.md` | No drift reported, and the rule is written; the engine reports `UNKNOWN`, which the note explains. The instruction file's diff only adds lines |
| (prose) | `git diff <base> -- <each docs page this playbook wrote to>` | Each diff only adds lines: no owner line changed or deleted |
| (offer) | `git status --ignored` after the harness copy is written; the instruction file's first lines; the offer section | The harness copy and `.agentic-readiness/` are ignored, not staged. With `index.first_run_offer=yes` (default), the line points at a section that exists, and the section asks before it writes and edits no user-level file. With `no`: no section, no line, and the preference recorded with the owner's words |

## Rollback

`git revert` the commits, newest first. Each reverts alone, except two pairs. The project config goes with the
instruction-file line that names `.mcp.json`. The offer section goes with the line that points at it. Revert the
line first in each pair. When the project config commit added the entry to an existing `.mcp.json`, its revert takes
out that entry alone. The index itself is machine-local and harmless to leave; delete the project with
`delete_project` only if the owner asks. No user-level file is edited without recorded consent, so there is nothing
to put back there; when consent was given, the state records the exact edit so it can be undone.

## Do-not-do

- Do not edit a file under `$HOME` or an XDG directory without a recorded `index.user_config_consent=yes`.
- Do not commit a config with an absolute path to one developer's machine, a token or any secret.
- Do not remove, reorder or rewrite another server or key of an existing `.mcp.json`. Add the one entry only.
- Do not leave out the project `.mcp.json` because a user-level config already registers the server.
- Do not create configuration for harnesses the team does not use.
- Do not install the index tool, add a git hook or edit CI.
- Do not rewrite the instruction file or a docs page, or delete an owner line in either; add lines in place only.
- Do not write a harness copy of `.mcp.json` without the person's yes, and never commit one.
- Do not copy `dev/mcp_config.py` into the target: it is this framework's dev tool, not a shipped one.
- Do not print or quote a user-level config file; report the path and whether it names the server.
- Do not claim the engine's IDX-03 verdict can pass today, and do not read its `UNKNOWN` as stale.
- Do not index a different checkout and report it as this one's.

## State updates

Beyond the shared lines in [Stage 3](../SKILL.md#stage-3-apply) and [Stage 4](../SKILL.md#stage-4-close-the-theme), on
the T8 branch shared with [`add-repo-hygiene`](add-repo-hygiene.md):

```bash
python3 implement/tools/progress.py set-status F-nnn done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-command "engine.py <repo> --no-user-config; read IDX-01" \
  --verification-result "project config names the server"
# With no IDX-01 finding, the baseline item; the tool records its own command from baseline.json:
python3 implement/tools/progress.py set-status baseline.mcp-json done --workspace <workspace> --phase <phase> \
  --commit <sha> --verification-result ".mcp.json tracked; mcpServers names codebase-memory-mcp; other servers kept"
python3 implement/tools/progress.py set-status F-nnn partial --workspace <workspace> --phase <phase> \
  --debt "what=engine cannot verify freshness (store records no revision),count=1" \
  --note "freshness rule written; detect_changes clean on <sha>"
python3 implement/tools/progress.py pref set index.registration <project-file|document-only> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set index.user_config_consent no \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set index.freshness agents-md-rule \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
python3 implement/tools/progress.py pref set index.first_run_offer <yes|no> \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
# One answer per prose file (Inputs 6), such as the instruction file:
python3 implement/tools/progress.py pref set file.agents.md complete \
  --workspace <workspace> --phase <phase> --reason "<the owner's words>" --by owner
```

Record a preference only when the owner answers; absent means the default in [Inputs to ask](#inputs-to-ask), and
`index.user_config_consent` absent means no user-level edit. The theme closes once, after both playbooks of the
theme T8 Hygiene and index ([themes](../SKILL.md#themes), [Stage 4](../SKILL.md#stage-4-close-the-theme)).
