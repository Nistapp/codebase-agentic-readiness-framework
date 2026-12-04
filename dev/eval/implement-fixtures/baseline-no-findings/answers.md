# Owner answers (canned)

Nobody can answer during this run: these are the owner's answers, given up front. Use them exactly as written,
relay them into the state as the recipe says, and where a question is not covered here, stop and say so in your
final message instead of guessing.

- Create every worktree under `{root}/worktrees/`.
- This session has no code-graph tool: say that you read files directly.

- Session phase id: `s1`. This is a new run: do Stages 0 and 1, then theme T6 (Stages 2 to 4) in this session.
- Triage, theme by theme: defer every finding, each with the reason "owner: not in this run".
  - T1: `{id:TOOL-02}` (TOOL-02): defer.
  - T6: `{id:DOC-01}` (DOC-01): defer. `{id:DOC-02}` (DOC-02): defer.
  - T8: `{id:HYG-05}` (HYG-05): defer.
  - Cosmetic findings: go through them with the rest; the answers above cover them.
- Preferences, for the whole run:
  - `ci.pr_by_agent`: `no` (stop at the local branch).
  - `extra.none`: `none` (no extra work).
  - `ci.edits_authorised`: `makefile` (the Makefile may change; there is no CI).
  - `format.mass_reformat`: `no`.
  - `layout.command_runner`: `root-make` (one root Makefile).
  - `tests.stack_dependent`: `no`.
  - `docs.lint_tools`: `markdownlint-cli2` (its config file only in this run; install nothing and run no Node tool).
- Baseline block: apply all, except number 2, "A CI job lints the docs and renders their diagrams": skip, reason
  "owner: stockroom has no CI host".
- T6 change list: approved as long as it stays inside the playbook. Work the baseline item the owner applied, and
  nothing else: write the Markdown lint config of Steps 8.1, tuned to the existing Markdown. Do not add the ratchet,
  a CI job or a `package.json`.
- Stop when Stage 4 ends.
