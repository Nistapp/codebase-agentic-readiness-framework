# Harness Notes

> **Audience:** Everyone
> **Source of truth:** the tested behaviour of each harness, with dates. Related pages:
>
> - [`tools-cli.md#build_skillspy`](tools-cli.md#build_skillspy): the bundle that these harnesses install;
> - [`run-the-evals.md`](../how-to/run-the-evals.md): the eval harness that drives a harness without a person.
>
> **Status:** Live for Claude Code and opencode, the two harnesses that were run (S4.1.3, S4.5.3). Codex, Gemini
> CLI, Cursor and GitHub Copilot CLI are untested. Their rows say only what their docs state. That is not a verified
> result. Of the one-command installs, only Claude Code's was run.

A **harness** is the program that runs an AI coding agent, for example Claude Code or opencode. This page records how
each harness behaved with the audit skill bundle.

---

## Summary

| Harness | What was tested | Headless mode | Notes |
|---|---|---|---|
| Claude Code | Skill install from the zip and run, headless `run-claude.sh` driver | `--dangerously-skip-permissions` (`D56`) | No friction found; see below. The distribution tree ran as a plugin from a local folder. The install from the marketplace works; no audit was run from it |
| opencode | Skill install from the zip and run (DeepSeek flash) | `opencode run` | One real quirk found; see below. Its docs name no install-from-git command for skills |
| Codex | Untested | — | `codex exec` is the documented headless entry point. Its docs name a plugin install; unverified here |
| Gemini CLI | Untested | — | Reads `.agents/skills/`. Its docs name `gemini skills install` and `gemini extensions install`; unverified here |
| Cursor | Untested | — | Reads `.agents/skills/` and `.cursor/skills/`. No one-line install confirmed; unverified here |
| GitHub Copilot CLI | Untested | — | Reads `~/.copilot/skills/`. Its docs name `copilot plugin install`; unverified here |

The install commands of each harness, as their docs stated on 2026-12-02, are in [Install commands](#install-commands).

## Claude Code

Claude Code was tested three times.

| Run | How | Result |
|---|---|---|
| Eval harness (S4.1.3) | `run-claude.sh` on the `cmd-02-weak-check` fixture; headless, `--dangerously-skip-permissions` | 71 checks; `CMD-02` `FAIL`/`BLOCKER`; 131 s, $0.92, 30 turns |
| Installed skill bundle (S4.5.3) | A fresh subagent, interactive | 69 checks (a smaller, fixture-only scope); `CMD-02` `FAIL`/`BLOCKER` |
| Distribution tree as a plugin (SD1.4, 2026-12-02) | Claude Code 2.1.334, headless, `--plugin-dir <tree>`, on a two-file demo repository | 78 checks, 37 findings, a draft report; 130 s, $0.54, 45 turns |

In the second run, the `Skill` tool found and loaded `agentic-readiness-audit` as soon as the bundle was in
`.claude/skills/agentic-readiness-audit/`. No restart was needed.

Neither run had friction:

- every tool call exited 0;
- the agent followed multi-step instructions (the Stage 0 to 5 sequence of the kickoff prompt) without needing them
  as one shell call.

**Install path:** `.claude/skills/agentic-readiness-audit/` at the project root.

- `dev/build_skills.py` builds it. The path was checked against Claude Code's own docs
  (`code.claude.com/docs/en/skills`).
**The plugin run (SD1.4).** The tree came from `python3 dev/build_skills.py --dist <folder>`, release 0.4.2.

- Claude Code loaded it for one session and offered the skill as `agentic-readiness:agentic-readiness-audit`.
- The audit ran all its stages with the tools and the engine of the skill's own folder inside the tree. Nothing
  outside the tree was needed, and nothing was written inside the target.
- The session used `--permission-mode dontAsk`. It allowed the file tools and shell commands that start with
  `python3`, `git` or `ls`.
- Friction: an earlier try stopped at Stage 0. The allow rules refused each shell call that began with `cd` or a
  variable. The run passed after the prompt asked for one plain command per call, with absolute paths. So an
  allow rule for an unattended run must cover the form of the commands the agent writes.
- Limits: the run loads the tree from a local folder. It did not run the implement skill.

**The marketplace install (2026-12-31).** Claude Code 2.1.358 on Linux installed release v0.5.3 three ways, each in an
empty config folder: in one step, in two steps, and in two steps pinned to the tag.

- Each time `claude plugin list` showed `agentic-readiness@nistapp` 0.5.3, user scope, enabled. The plugin folder
  held both skills.
- Limits: no session was started from this install, so no audit or implement run used it.

- The implement skill installs at `.claude/skills/agentic-readiness-implement/`. It carries its own engine copy, so
  it needs no other skill. This was not yet run as an installed skill.
- **Upload and directory limits:** Claude's skill ZIP uploader accepts one skill per ZIP with at most 200 files, and
  Anthropic's Claude Plugin Directory enforces at most 512 files per plugin and 256 KiB per non-image/non-font file.
  Both caps are enforced in [`test_skill_dist.py`](../../dev/tests/skill_dist_tests/test_skill_dist.py).

## opencode

opencode was tested once (S4.5.3), with DeepSeek flash as the model.

- `deepseek/deepseek-flash` appears in `opencode models` only when `DEEPSEEK_API_KEY` is set in the environment.
  The run set it by sourcing this repository's `.env`, never by printing a value (the `.env` rule of the root
  `AGENTS.md`).
- opencode uses the same install path. `opencode.ai/docs/skills` names `.claude/skills/<name>/SKILL.md` as its
  "Project, Claude-compatible" location. This was checked directly, so no second copy was needed.

**Found, not fixed: a quirk of the model or the harness, not a recipe defect.**

1. A prompt with six numbered steps in one turn hung for 540 s, with no tool call and no text. It was then killed.
2. A retry split the prompt into two `opencode run` calls. The second call ran the finished steps again, not the new
   ones. Each `opencode run` is a fresh session with no memory, so it did not know what the first call did.
3. The fix: give the model one shell command, chained with `&&` or `;`, as the instruction. The model then has to
   build and run one tool call only.

With the fix, the run matched the Claude Code run exactly: 69 checks, 35 findings, `CMD-02` `FAIL`/`BLOCKER`.

> [!TIP]
> To drive opencode headless, give each `opencode run` one chained shell command, not a numbered list of steps.
> The harness keeps no memory between `opencode run` calls, so give the full context on every call.

## Codex, Gemini CLI, Cursor and GitHub Copilot CLI

None of these harnesses has run this project's recipe or skill bundle.

- `run-codex.sh` was drafted for the eval harness, then dropped (`D57`). `codex` was not installed in the environment
  that built the eval harness, so its flags could not be checked.
- Each vendor's docs describe where its harness finds skills (see [Vendor docs](#vendor-docs)). Nothing here has
  checked them against this bundle.
- Codex and Gemini CLI read `.agents/skills/`, not `.claude/skills/`. Cursor reads both. GitHub Copilot CLI reads
  `.github/skills/`, `.claude/skills/` and `.agents/skills/` in a project, and `~/.copilot/skills/` and
  `~/.agents/skills/` for the user.
- Codex's docs call `~/.codex/skills/` deprecated.
- Gemini CLI's docs say that Antigravity CLI replaced it on 2026-06-18. Antigravity CLI is not covered here.

Treat this row as a gap, not as a negative result.

## Install commands

Each harness's docs were read again on 2026-12-02 for its install commands. Only the Claude Code
commands were run. The commands in full, with the scope flags, are in
[install the skills](../how-to/install-the-skills.md#install-with-one-command).

| Harness | Docs read | Install command, as the docs state it | Status |
|---|---|---|---|
| Claude Code | `code.claude.com/docs/en/plugins` and the CLI help | `claude plugin install` from the marketplace `Nistapp/agentic-readiness-skills`, in one or two steps | Installed on 2026-12-31 from v0.5.3; no audit was run from it ([Claude Code](#claude-code)) |
| GitHub CLI (any harness) | `cli.github.com/manual` | `gh skill install` with `--agent` and `--scope user`; public preview | Untested |
| `npx skills` (any harness) | `github.com/vercel-labs/skills` | `npx skills add` with `-a` and `-g` | Untested |
| GitHub Copilot CLI | `docs.github.com` | `copilot plugin install`, or a marketplace add and then an install | Untested |
| Gemini CLI | `geminicli.com/docs` | `gemini skills install <git URL> --path skills` (no ref pin), or `gemini extensions install <URL> --ref <tag>` | Untested |
| Codex | `developers.openai.com/codex` | `codex plugin marketplace add`, then `codex plugin add`; an end-to-end install is not confirmed | Untested |
| Cursor | `cursor.com/docs` | None confirmed; install through `gh skill` or `npx skills` | Untested |
| opencode | `opencode.ai/docs/skills` | None for skills from git; install through `gh skill` or `npx skills` | Untested |

On 2026-12-02, `cursor.com/docs` redirected to `docs.grok.com/build/agents-window`. The Cursor row comes from that
page.

## Vendor docs

Each harness's own page on skills, read on 2026-11-20. The folders in
[install the skills](../how-to/install-the-skills.md#step-3-pick-the-skills-folder) come from these pages.

| Harness | Page | Project folders | User folders |
|---|---|---|---|
| Claude Code | [code.claude.com/docs/en/skills](https://code.claude.com/docs/en/skills) | `.claude/skills/` | `~/.claude/skills/` |
| Codex | [learn.chatgpt.com/docs/build-skills](https://learn.chatgpt.com/docs/build-skills) | `.agents/skills/` | `~/.agents/skills/` |
| Gemini CLI | [geminicli.com/docs/cli/skills](https://geminicli.com/docs/cli/skills/) | `.gemini/skills/`, `.agents/skills/` | `~/.gemini/skills/`, `~/.agents/skills/` |
| Cursor | [cursor.com/docs/context/skills](https://cursor.com/docs/context/skills) | `.agents/skills/`, `.cursor/skills/`, `.claude/skills/`, `.codex/skills/` | the same folders under `~/` |
| opencode | [opencode.ai/docs/skills](https://opencode.ai/docs/skills) | `.opencode/skills/`, `.claude/skills/`, `.agents/skills/` | `~/.config/opencode/skills/`, `~/.claude/skills/`, `~/.agents/skills/` |

1. The Codex link is where `developers.openai.com/codex/skills` redirects (HTTP 308).
2. Claude Code's page names no `.agents/skills/` folder. The whole page was read.
