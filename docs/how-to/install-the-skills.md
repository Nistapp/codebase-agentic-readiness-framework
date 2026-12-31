# How to install the skills from a release

> **Goal:** Use the audit and implement skills in your own project without a clone of this repository.
> **Audience:** Users of Claude Code, GitHub Copilot CLI, Codex, Gemini CLI, Cursor, opencode, or an agent that reads
> `AGENTS.md`
> **Status:** Live. Only Claude Code and opencode have run an installed bundle, both from the release zips; see
> [harness notes](../reference/harness-notes.md). Of the one-command installs, only Claude Code's has been run.

---

## Prerequisites

- [ ] Python 3.11 or newer on `PATH`
- [ ] For a one-command install: the installer your harness uses, named in its section below
- [ ] For the release zips: the tools named in [their prerequisites](#zip-prerequisites)

The quicker path is a clone: see the quick start in the root [`README.md`](../../README.md). Use this page when you
want the skills inside another project instead.

> [!NOTE]
> Native Windows is not tested. A stock Windows has no `unzip` or `sha256sum`, and `python3` may be `py` there.
> To run the tools there, see [Run the tools where python3 is missing](#run-the-tools-where-python3-is-missing).

---

## Install with one command

Each command installs both skills from the distribution repository, `Nistapp/agentic-readiness-skills`. This project's
release workflow writes that repository at each release, with the same tag. It holds the built skills and their
manifests, and no unreleased work. Replace `vX.Y.Z` with the release tag you want to install.

Each command carries one of three marks. The harness docs were read on 2026-12-02
([harness notes](../reference/harness-notes.md#install-commands)):

- **Run:** it installed both skills from release v0.5.3 on 2026-12-31, on Linux with Claude Code 2.1.358.
- **Checked in the docs:** the harness's own docs show this command, but nobody has run it with these skills.
- **Inferred, not yet run:** each flag is documented, but nobody has run this combination.

Only Claude Code commands carry the mark **Run**. It covers the install, not an audit started from it.

### Pick a plugin or a user-scope install

Install the skills as a plugin or for your user, not into a project. Reason: the skills are AGPL-3.0-or-later
([the licence note](../../README.md#is-it-safe)). A project-scope install copies them into the repository, where
someone may commit them by mistake.

| Installer | User-scope flag | Default scope |
| --- | --- | --- |
| `claude plugin install` | `--scope user` | User |
| `gh skill install` | `--scope user` | Project |
| `npx skills add` | `-g` (`--global`) | Not recorded here |
| `gemini skills install` | `--scope user` | Not recorded here |

### Claude Code

One step, with Claude Code 2.1.292 or newer (run):

```bash
claude plugin install agentic-readiness --marketplace Nistapp/agentic-readiness-skills
```

Two steps, with any version (run):

```bash
claude plugin marketplace add Nistapp/agentic-readiness-skills
claude plugin install agentic-readiness@nistapp
```

In a running session, type the same two steps (checked in the docs):

```text
/plugin marketplace add Nistapp/agentic-readiness-skills
/plugin install agentic-readiness@nistapp
```

To pin a release, add the marketplace with the tag, then install as in the two steps (run; the CLI help does not
show it):

```bash
claude plugin marketplace add Nistapp/agentic-readiness-skills#vX.Y.Z
```

- **Invoke:** a plugin skill has the plugin's name in front, for example `/agentic-readiness:agentic-readiness-audit`.
  A plain request, such as "Audit /path/to/repo", still starts the skill through its description.
- **Update:** auto-update is off for a third-party marketplace such as this one.
- **Remove:** run `claude plugin uninstall agentic-readiness@nistapp`, then
  `claude plugin marketplace remove nistapp`.

### GitHub CLI (`gh skill`)

`gh skill` needs GitHub CLI 2.90.0 or newer. It is a public preview, so its flags may change. Inferred, not yet run:

```bash
gh skill install Nistapp/agentic-readiness-skills --all --pin vX.Y.Z --agent claude-code --scope user
```

Give one `--agent` per call. Without `--agent`, and outside a terminal, it installs for GitHub Copilot.

| Harness | `--agent` | User folder it writes |
| --- | --- | --- |
| Claude Code | `claude-code` | `~/.claude/skills` |
| GitHub Copilot | `github-copilot` | `~/.copilot/skills` |
| Codex | `codex` | `~/.agents/skills` |
| Cursor | `cursor` | `~/.cursor/skills` |
| Gemini CLI | `gemini-cli` | `~/.gemini/skills` |
| opencode | `opencode` | `~/.config/opencode/skills` |

**Update:** `gh skill update` skips a pinned skill. Give it `--unpin` to update one.

### `npx skills`

`npx skills` needs Node 22.20 or newer. Inferred, not yet run:

```bash
npx skills add Nistapp/agentic-readiness-skills@vX.Y.Z --skill '*' -g -a claude-code -y
```

`-a` takes the same agent names as `gh skill --agent` in the table above. `-g` installs into your user folder.

### GitHub Copilot CLI

As a plugin, in one step (checked in the docs):

```bash
copilot plugin install Nistapp/agentic-readiness-skills
```

Or in two steps, through the marketplace (checked in the docs):

```bash
copilot plugin marketplace add Nistapp/agentic-readiness-skills
copilot plugin install agentic-readiness@nistapp
```

As plain skills, use `gh skill` with `--agent github-copilot`.

### Gemini CLI

As skills (checked in the docs). Add `--scope user` for a user install (inferred, not yet run):

```bash
gemini skills install https://github.com/Nistapp/agentic-readiness-skills.git --path skills
```

This form cannot pin a release: it installs from the default branch. To pin one, install the skills as an extension
(checked in the docs):

```bash
gemini extensions install https://github.com/Nistapp/agentic-readiness-skills --ref vX.Y.Z
```

### Codex

Install the skills with `gh skill` or `npx skills` (inferred, not yet run). Both write to `~/.agents/skills`:

```bash
gh skill install Nistapp/agentic-readiness-skills --all --pin vX.Y.Z --agent codex --scope user
npx skills add Nistapp/agentic-readiness-skills@vX.Y.Z --skill '*' -g -a codex -y
```

Codex also has a plugin install (inferred, not yet run). Nobody has confirmed that it works end to end with this
repository:

```bash
codex plugin marketplace add Nistapp/agentic-readiness-skills --ref vX.Y.Z
codex plugin add agentic-readiness@nistapp
```

### Cursor

Install the skills with `gh skill` or `npx skills` (inferred, not yet run). Cursor has no confirmed one-line install
of its own:

```bash
gh skill install Nistapp/agentic-readiness-skills --all --pin vX.Y.Z --agent cursor --scope user
npx skills add Nistapp/agentic-readiness-skills@vX.Y.Z --skill '*' -g -a cursor -y
```

### opencode

Install the skills with `gh skill` or `npx skills` (inferred, not yet run). opencode has no install-from-git command
for skills:

```bash
gh skill install Nistapp/agentic-readiness-skills --all --pin vX.Y.Z --agent opencode --scope user
npx skills add Nistapp/agentic-readiness-skills@vX.Y.Z --skill '*' -g -a opencode -y
```

### Do not install from the source repository

Point every installer at `Nistapp/agentic-readiness-skills`, never at this repository. Two reasons:

- This repository's default branch, `dev`, holds unreleased work.
- Its `.claude/skills/` folder holds pointer skills. They work only inside a clone of this repository. A git
  installer pointed here may copy a pointer instead of a skill.

---

## Install from the release zips (verified and offline)

This path needs no installer. You check the zip with its checksum and, if you like, with its signed build
provenance. After the download, it needs no network.

### Zip prerequisites

- [ ] `curl` (or a browser), `unzip` and `sha256sum` (on macOS: `shasum -a 256`)
- [ ] Optional, for Step 2b: the [GitHub CLI](https://cli.github.com/) (`gh`). This page was checked with 2.102.0

### Step 1: Download the release files

Open the [releases page](https://github.com/Nistapp/codebase-agentic-readiness-framework/releases) and pick a tag,
for example `v0.5.2`. Download into an empty folder:

- For unzipping into a skills folder: `agentic-readiness-skills-<tag>.zip` (holds both skills) and `SHA256SUMS`.
- For uploading one skill at a time in claude.ai: `agentic-readiness-audit-<tag>.zip`,
  `agentic-readiness-implement-<tag>.zip` and `SHA256SUMS`.

### Upload one skill at a time in claude.ai

Claude's web and desktop skill uploader accepts one skill per zip and enforces a 200-file limit per zip.

1. Download `agentic-readiness-audit-<tag>.zip` and `agentic-readiness-implement-<tag>.zip` from the release page.
2. Verify both with `SHA256SUMS` (Step 2 below).
3. In Claude's skill settings, upload `agentic-readiness-audit-<tag>.zip` first, then upload
   `agentic-readiness-implement-<tag>.zip` separately. Do not upload the combined `agentic-readiness-skills-<tag>.zip`.

### Step 2: Check the files

```bash
sha256sum --ignore-missing -c SHA256SUMS
```

Expect `OK` for the zip. On macOS, use `shasum -a 256 --ignore-missing -c SHA256SUMS`. Do not use a zip that fails
this check.

### Step 2b (optional): Check the build provenance

The checksums prove that a file was not damaged. The build provenance also proves that the file was built by this
repository's release workflow, from the tag you picked.

1. Also download `<tag>.sigstore.json` from the release page.
2. Run this command. Replace `<tag>` with the tag you downloaded:

   ```bash
   gh attestation verify agentic-readiness-skills-<tag>.zip \
     --repo Nistapp/codebase-agentic-readiness-framework \
     --source-ref refs/tags/<tag> \
     --bundle <tag>.sigstore.json
   ```

The command exits with 0 when the file passes. Do not use a file that fails. With `--bundle`, you do not need a
GitHub login. Without it, `gh` fetches the attestation from GitHub and asks you to run `gh auth login` first.
Releases up to v0.3.2 have no provenance.

### Step 3: Pick the skills folder

Each harness looks for skills in its own folders. Two folders reach every harness named here:

- `.claude/skills/` for Claude Code. opencode and Cursor read it too.
- `.agents/skills/`, the shared folder. Codex, Gemini CLI, Cursor and opencode read it. Claude Code does not.

Pick the scope too. A **project** folder sits in the project root and serves that project only. A **user** folder
sits in your home folder and serves every project on the machine. Prefer the user folder, for the
[licence reason above](#pick-a-plugin-or-a-user-scope-install).

| Harness | Project folder | User folder | Tested with this bundle |
| --- | --- | --- | --- |
| Claude Code | `.claude/skills/` | `~/.claude/skills/` | Yes: project folder, audit skill |
| Codex | `.agents/skills/` | `~/.agents/skills/` | No |
| Gemini CLI | `.agents/skills/` (or `.gemini/skills/`) | `~/.agents/skills/` (or `~/.gemini/skills/`) | No |
| Cursor | `.agents/skills/` or `.claude/skills/` | `~/.agents/skills/` or `~/.claude/skills/` | No |
| opencode | `.claude/skills/` or `.agents/skills/` | `~/.claude/skills/` or `~/.agents/skills/` | Yes: `.claude/skills/`, audit skill |

The folder lists come from each vendor's docs, linked with the date checked in
[harness notes](../reference/harness-notes.md#vendor-docs). The sections below give the details per harness.

```mermaid
flowchart TD
    A[Which harness?] -->|Claude Code| C[.claude/skills/]
    A -->|Codex or Gemini CLI| G[.agents/skills/]
    A -->|Cursor or opencode| E[Either folder]
    A -->|No skill support| P[Any folder, plus an AGENTS.md pointer]
    C --> S{Project or user scope?}
    G --> S
    E --> S
    P --> S
    S -->|One project| PR[Folder in the project root]
    S -->|Every project| U[Folder in your home folder]
```

Install the skills into one folder only. Cursor and opencode read both folders, so a second copy may list each skill
twice. This is inferred from their docs, not tested.

### Step 4: Unzip the skills

Unzip the zip into the skills folder you picked. It holds both skill folders, `agentic-readiness-audit/` and
`agentic-readiness-implement/`. This example uses the `.claude/skills/` folder of a project:

```bash
mkdir -p /path/to/project/.claude/skills
unzip agentic-readiness-skills-<tag>.zip -d /path/to/project/.claude/skills
```

For another folder, change the path only:

| Folder | Path to give `mkdir -p` and `unzip -d` |
| --- | --- |
| Project, shared folder | `/path/to/project/.agents/skills` |
| User, Claude Code | `~/.claude/skills` |
| User, shared folder | `~/.agents/skills` |

> [!NOTE]
> Each skill works alone: each bundle carries its own copy of the audit engine. Install only the one you need, if
> you like. When you install both, take them from one release (the same version), so they give consistent results.

To upgrade, unzip a newer release over the old folders. To remove a skill, delete its folder.

### Claude Code

Claude Code reads `.claude/skills/` in the folder where you start it, and in each parent folder up to the
repository root. The user folder is `~/.claude/skills/`. It does not read `.agents/skills/`.

The audit bundle was run from a project's `.claude/skills/` folder. The `Skill` tool found it with no restart. The
implement bundle and the user folder are not yet tested as installed skills.

### Codex

Codex reads `.agents/skills/` in the folder where you start it, in its parent folder, and in the repository root.
The user folder is `~/.agents/skills/`. Codex does not read `.claude/skills/`. Untested with this bundle.

### Gemini CLI

Gemini CLI reads `.gemini/skills/` and `.agents/skills/` in the workspace, and `~/.gemini/skills/` and
`~/.agents/skills/` for the user. When both folders of one scope hold a skill, `.agents/skills/` wins. Untested with
this bundle.

Its docs say that Antigravity CLI replaced Gemini CLI on 2026-06-18. This page does not cover Antigravity CLI.

### Cursor

Cursor reads `.agents/skills/` and `.cursor/skills/` in the project, and the same folders under your home folder.
For compatibility it also reads `.claude/skills/` and `.codex/skills/`, in both scopes. Untested with this bundle.

### opencode

opencode reads `.opencode/skills/`, `.claude/skills/` and `.agents/skills/`, from the current folder up to the
project root. The user folders are `~/.config/opencode/skills/`, `~/.claude/skills/` and `~/.agents/skills/`.

The audit bundle was run from a project's `.claude/skills/` folder. The other folders and the implement bundle are
untested.

### A harness with no skill support

Some agents read `AGENTS.md` but do not discover skills. Unzip both bundles into any one folder, for example
`.agents/skills/`. Then add this section to the project's `AGENTS.md`, with your folder in the paths:

```markdown
## Agentic-readiness skills

- To audit a repository for agentic readiness, read `.agents/skills/agentic-readiness-audit/SKILL.md` and follow it.
- To implement the fixes from an audit report, read `.agents/skills/agentic-readiness-implement/SKILL.md` and
  follow it.
- Run each tool command from the folder of the skill you follow.
```

This pointer is untested in every harness.

---

## Use the skills

Start the harness in that project and say, for example, "Audit /path/to/repo and write the output to /path/to/out".
Later, say "Start implementing the fixes on /path/to/repo based on /path/to/out/\<report\>.json".

Each `SKILL.md` names its tools by a path from the skill's own folder, for example `python3 scripts/tools/report.py`.
The agent runs each tool command from that folder.

## Check the result

Ask the agent which skills it has. Expect `agentic-readiness-audit` and `agentic-readiness-implement`. Then run
the audit engine's self-description from the folder of each skill:

```bash
python3 scripts/tools/engine.py --describe
```

Expect exit 0 and one JSON envelope with `"ok": true`.

## Run the tools where python3 is missing

The tools need Python 3.11 or newer. Every tool command is written as `python3 scripts/tools/<tool>.py`. Where
`python3` is not a command, for example on native Windows, run the same command with another launcher:

```text
py -3 scripts/tools/<tool>.py
python scripts/tools/<tool>.py
```

Use `python` only when it runs Python 3.11 or newer. Tell the agent once, at the start of a session, for example:
"Run every `python3` command of the skill as `py -3`."

Reason: this gives one way to run a tool on every system, and a skill needs no extra launcher file.

This is assumed from the documented behaviour of the Python launcher for Windows (`py`), not tested on Windows.
Native Windows stays untested.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| The skill does not start | Check that `<skills folder>/agentic-readiness-audit/SKILL.md` exists, and that your harness reads that folder (Step 3). |
| The plugin's skills do not appear in Claude Code | Check that `~/.claude/plugins/cache/nistapp/agentic-readiness/<version>/skills/` holds both skills. Call a skill with the plugin's name in front: `/agentic-readiness:agentic-readiness-audit`. |
| A tool says Python is too old | Install Python 3.11 or newer and make sure `python3` runs it. |
| A tool cannot find its file | Run the command from the skill's own folder, the one that holds its `SKILL.md`. |
