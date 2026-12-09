# State contract

The [implement recipe](SKILL.md) keeps one state per run, in the audit workspace, outside the target repository.
The state is what lets a run stop after any theme and resume another day, and it is where the owner's skips and
preferences live. This
page is an agent directive: MUST and MUST NOT are used in the RFC 2119 sense.

> [!NOTE]
> The rules on this page bind every session. The schema and every `progress.py` command are live. A session
> changes an existing state only with `set-status`, `skip`, `unskip`, `defer`, `undefer`, `pref` and `theme`,
> which check the whole state, append a log entry and refuse a move the diagram below does not allow.

## Files and paths

The state lives in the **workspace**: the folder that holds the final audit report, normally the audit run's
output folder. The workspace is outside the target. Nothing of the state goes into the target, and nothing of it is
committed or pushed ([ADR 0004](docs/architecture/adrs/0004-implement-state-lives-in-the-audit-workspace.md)).

| File | Role |
|---|---|
| The final report, `.json` and `.md` | Written by the audit and never edited; the state names it by file name |
| `<label>-agentic-readiness-state.json` | The source of truth |
| `<label>-agentic-readiness-STATE.md` | Rendered from the JSON; its header says it is generated and not to be edited |
| `engine/<theme>/` | The engine reports of one theme's worktree, written by `engine.py`: the base report before the first change and the close report at theme close ([theme checks](theme-checks.md#keep-passing-checks-passing)) |
| `<label>-regressions-<theme>.json` | The theme's latest lost-pass verdict, written by `check_regressions.py --workspace`; while it reads `lost`, `progress.py` refuses `done` and `merged` for the theme until the owner runs `accept-lost` ([theme checks](theme-checks.md#when-a-pass-is-lost)) |
| `<label>-ref-tips.json` | The tips of the target's branches, tags and `origin/*` branches when the run began, written by `init`, `adopt` or `record-refs`; `verify-refs` checks them at each theme close, and only `accept-ref --by owner` changes one ([theme checks](theme-checks.md#keep-the-targets-history)) |

`<label>` is the audit report's `provenance.target.label`.

- The JSON MUST be the only file a session changes by intent; the Markdown view MUST be re-rendered from it,
  never edited by hand.
- The workspace MUST be kept until the run ends. The skips, the deferrals and the preferences live only there, so a
  lost workspace loses the run.
- A session MUST NOT copy the state or the report into the target, and MUST NOT commit either of them.

[`progress.py`](tools/progress.py) is the only writer of the JSON and the renderer of the Markdown view. No tool
writes inside a target: `init` takes the workspace from the report's folder and refuses one inside the target.

```bash
python3 implement/tools/progress.py init --report <workspace>/<final report>.json --target <target>
python3 implement/tools/progress.py show --workspace <workspace> [--json]
python3 implement/tools/progress.py render --workspace <workspace>
```

The transitions (`set-status`, `skip`, `unskip`, `defer`, `undefer`, `pref`, `theme`) take `--workspace` too.
`init` records the report's file name in `source_reports[].path` and its SHA-256 in `source_reports[].sha256`.
`check_drift.py <workspace>/<final report>.json <target>` recomputes the digest and reports `report_changed` when
the file was edited since.

`init` records the framework that created the state in `framework`: the release, the commit and how it was
installed, in the shape of the report's `provenance.framework`. Every later write sets `last_framework` to the
framework that wrote it, and logs `Framework moved from v0.3.2 at <commit> to v0.3.3 at <commit>.` when that
changed. `progress.py show` gives all three in `data.versions`: `created`, `last` and `tools`. The commit is read
with `git` from the folder above the tools, but only when that folder is the top of a git working tree. From an
installed skill it is not, even when the skills folder sits inside another repository, so `init` records `null`.
Pass `--framework-rev <commit>` with the framework release's commit when you know it; `init` keeps its first 12
digits.

`init` refuses a report that is not final or that `validate_report.py` rejects, and a report from a newer framework
release than the tools. It also refuses a report whose folder is inside the target, an existing state and an
existing ref record. When the target is not the top folder of a git work tree, `init` records no ref tips and
warns; `verify-refs` then says the history check did not run
([ADR 0007](docs/architecture/adrs/0007-recorded-ref-tips-guard-the-target-history.md)). A report
from an older release gives a warning; `data.versions` holds both releases and commits. It queues confirmed and
edited findings (an edited finding's note goes into `notes`), imports a finding the owner deferred during the audit
as `deferred` with the owner's note as its reason, and lists rejected findings as `not_queued`. Each item gets the
theme of its check from the table in the tool.

### When `progress.py` refuses

Each `progress.py` command the [recipe](SKILL.md#tools) runs, its expected result and what to do when it fails:

| Command | Call | Expected result | Fallback |
|---|---|---|---|
| `progress.py init` | Stage 0, step 6 | Exit 0; two state files beside the report; `data.items`, `data.not_queued` | Exit 1: a bad path, a report inside the target, or a state that exists (resume). Exit 2: the report is invalid or not final (back to the audit recipe). Never write the JSON by hand |
| `progress.py adopt` | Stage 0, step 6 | Exit 0; the state and the reports copied into the workspace; `data.may_remove` | Exit 1: no state in the checkout, two states (pass `--label`), a missing report, or a workspace that holds the label. Exit 2: a report edited since `init`, or a state of another schema version; give the owner the message |
| `progress.py show` | `show --workspace <workspace> [--json]` | Exit 0; counts, skips, preferences, themes; a warning if the view is stale | Exit 1: no state (Stage 0) or two states (pass `--label`). Exit 2: the state fails its schema; it was edited by hand, so tell the owner |
| `progress.py set-status`, `skip`, `defer`, `pref`, `theme`, `accept-lost` | Stages 1-5 | Exit 0; one log entry; `--render` rewrites the view | Exit 1 names the refused move and the allowed ones: take an allowed path, never force it |
| `progress.py render` | `render --workspace <workspace>` | Exit 0; STATE.md rewritten from the JSON | Exit 2: the JSON is invalid; it was edited by hand, so tell the owner |

`progress.py` records a merge only with a pull request number. Ask the owner how to record any other merge.

## Move a state kept in the target

A run started with an earlier framework release keeps its state in the target's `docs/agentic-readiness/`
folder, with the report in `docs/agentic-readiness-report/`. `adopt` moves that state into a workspace:

```bash
python3 implement/tools/progress.py adopt --target <checkout> --workspace <workspace> --phase <step> [--label <label>]
```

- `adopt` reads the checkout and never writes or deletes anything in it. It copies each source report and the
  Markdown beside it into the workspace. It rewrites the report paths to the file names, appends one log entry and
  writes both state files.
- It refuses a state of another schema version and a report whose SHA-256 differs from the recorded one. It also
  refuses a missing report, a workspace inside the target, and a workspace that already holds the label.
- Theme branches can hold a newer state than the integration branch. A session MUST adopt from the checkout whose
  state has the newest log entry, and MUST tell the owner which branch it chose. The tool does not merge states.
  Read it from that branch's worktree. Without one, add a detached worktree:
  `git -C <repo> worktree add --detach <dir> <branch>`, and remove it afterwards.
- Its envelope lists the in-repo files the owner may now remove, in `data.may_remove`. They are the state folder,
  the report folder and the `AGENTS.md` line that points at the state. A session removes them only with the owner's
  consent, as a normal change in the next theme branch or a small `chore` branch. Offer that removal as a change
  in the next theme branch.

## Item statuses

Every confirmed finding is one item. An item has exactly one status:

| Status | Meaning |
|---|---|
| `queued` | Confirmed in the report and waiting for its theme |
| `in_progress` | A session is applying its playbook |
| `done` | The mechanism is in and the check's verification passes |
| `partial` | The mechanism is in, the repository does not pass it yet, and the debt is recorded |
| `failed` | The playbook could not be applied; the reason is recorded |
| `blocked` | Needs an owner decision or another theme first |
| `deferred` | The owner chose to leave it for later, with a reason |
| `skipped` | The owner chose not to do it, with a reason. Final until the owner unskips it |

A finding the audit marked `rejected` is never an item; the Markdown view lists it as `not_queued`.

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> in_progress
    queued --> skipped: owner, with reason
    queued --> deferred: owner, with reason
    deferred --> queued
    in_progress --> done: verified
    in_progress --> partial: mechanism in, debt recorded
    in_progress --> failed: could not apply
    in_progress --> blocked: needs owner or another theme
    partial --> in_progress
    failed --> in_progress
    blocked --> queued
    skipped --> queued: owner unskips
```

Allowed next states, from each status (`progress.py set-status` refuses anything else and its message names them):

| From | May go to | Notes |
|---|---|---|
| `queued` | `in_progress`; `skipped`, `deferred` (owner) | |
| `in_progress` | `done`, `partial`, `failed`, `blocked` | |
| `partial`, `failed` | `in_progress` | never straight to `done`: go back to `in_progress`, then end it again |
| `blocked` | `queued` | never straight to `in_progress`: unblock to `queued` first |
| `deferred`, `skipped` | `queued` (owner) | `undefer`, `unskip` |
| `done` | nothing | final |

`set-status` to the status an item already has is not a transition: with `--note` (and any `--commit`) it appends
the note and logs "note added"; without `--note` it is refused.

The owner may decide to skip or defer an item already `in_progress`. Set it `blocked` (reason: the owner's decision),
then `queued`, both with `--by owner`. Then record the owner's `skip` or `defer`. For a baseline item, the last step
is `pref set baseline.<key> skip`.

A `blocked` item, in any theme, whose reason is now resolved goes back at Stage 2 of the next theme: for example,
a lockfile the blocker named has merged, or an owner answer has come. Move it back with
`set-status F-nnn queued --note "..."`, and add `--by owner` when the owner's answer unblocked it. Work it in the
current theme's branch. When a playbook says the fix lands with its blocker (the T1 `security` verb with T2's
lockfile), work it in the blocker's branch instead.

- A transition not in the diagram MUST NOT be recorded.
- Every transition MUST record who made it (`owner` or `agent`), the date and, for `skipped`, `deferred`,
  `failed` and `blocked`, a reason.

## Baseline items

A baseline item is a work item with no finding ID. It comes from a practice of the baseline list, `baseline.json`,
not from the audit report ([ADR 0009](docs/architecture/adrs/0009-baseline-practices.md)). The state keeps it in its
own list, `baseline`, apart from `items`.

- **The owner's answer makes it.** At triage the owner answers each practice once, with the preference
  `baseline.<key>`: `apply` (the default) or `skip`. `progress.py pref set` refuses a key that is not on the list,
  and any other value. `apply` makes a `queued` item. `skip` makes a `skipped` item that keeps the owner's reason.
- **It carries its practice.** The item copies the key, the title, the playbook, the step and the verification
  command from the list. It works in the theme of its playbook. Its ID on the command line is `baseline.<key>`.
- **It moves like an item.** `set-status baseline.<key> <status>` follows the state diagram above, with the same
  rules for debt, a reason and `--note`. A baseline item is never `deferred`.
- **Its own command proves it.** No finding exists for the re-audit to confirm. So `done` needs a verification
  whose command is the item's own command. Give `--verification-result` alone and the tool records the item's
  command; another command is refused.
- **The owner changes the answer with the preference.** `pref set baseline.<key> skip` skips a `queued` item, and
  `apply` brings a skipped one back to `queued`. `pref unset` drops a `queued` or `skipped` item, so the next
  session asks again. Once the work has started, the answer stays: each change is refused. `skip`, `unskip`, `defer`
  and `undefer` take finding IDs only.
- **A resumed run asks only what is open.** `progress.py show` lists the practices with no answer in
  `data.baseline.unanswered`. A session asks those and never asks again a practice the owner answered.
- The Markdown view shows each baseline item in its theme's table, after the findings, marked as a baseline
  practice. A skipped one is also listed under "Skipped".

### Work a baseline item

Stage 3 of the [recipe](SKILL.md#stage-3-apply) works a `queued` baseline item in its playbook's theme, in the
playbook's order, with the same loop as a finding. Stage 2 counts it as an item of that theme when it picks the next
theme, and the change list names it.

1. **A finding comes first.** When a confirmed finding covers the same practice, the finding drives the work, as for
   any finding. Once the finding's commits are in, run the item's own command. When it shows the practice in place,
   end the item `done` with the finding's commits. No practice is worked twice.
2. **No finding.** Apply the item's playbook step (its `step` in `baseline.json`), also when no finding exists. Set
   the item `in_progress` first. Run its own command to see whether the practice is in place already: this is the
   re-verify. Then make the playbook's commits that serve this step, each tested and committed as for a finding.
3. **It does not apply.** When the target matches the practice's `not_applicable_when`, stop and tell the owner. The
   owner may skip it: `blocked` and `queued` with `--by owner`, then `pref set baseline.<key> skip`.
4. **End it.** Run its own command again, then `set-status baseline.<key> done --commit <sha> --verification-result
   "<what it showed>"`. The tool records the item's own command. A practice already in place ends `done` with that
   result and no commit. Debt makes it `partial`, as for a finding.
5. **Name it in the pull request.** Under "What changed", list each applied baseline item as a baseline practice,
   apart from the findings. Give its verification command and result. A skipped one goes under "What was not done",
   with the owner's reason.

## Skip, defer and preferences

- **Skip.** Only the owner skips. A session MUST NOT skip a finding on its own judgment, and MUST NOT propose
  a skipped finding again in any stage or session. The close-out re-audit lists skipped findings as
  owner-accepted, not as new gaps. A skipped baseline item is final too, until the owner sets its `baseline.<key>`
  to `apply`.
- **Defer.** Only the owner defers. A deferred item goes back to `queued` when the owner says so; a session
  MAY remind the owner of deferred items at the start of a theme.
- **Preferences.** Every owner choice (a tool, a style, a scope limit such as "no mass reformat") MUST be
  recorded as a preference with a key, a value, a reason, who decided, the date and the step. A session MUST
  read every preference before it plans a theme. A playbook step that conflicts with a preference MUST stop
  and ask; it MUST NOT override the preference. Keys are lower case (`node.version-file`: letters, digits, dot,
  underscore, hyphen). A key matches `^[a-z0-9][a-z0-9._-]{0,63}$` (lowercase: `extra.t3`, not `extra.T3`) and takes
  one value. When the owner was asked and has no preference, record the value `none` with the owner's
  words as the reason (`pref set tool.formatter none --reason "..." --by owner`), so the question is not asked
  again. When the owner chooses no extra work at triage, record the key `extra.none` with the value `none`, so the
  next session knows the question was asked. Keep each reason short: it becomes a table row in the generated file.
- **Baseline answers.** The key `baseline.<key>` answers a practice of the baseline list, with the value `apply` or
  `skip`, and makes its [baseline item](#baseline-items). Two keys under `baseline.` stay ordinary preferences of
  the `add-baselines-and-ratchet` playbook: `baseline.form` and `baseline.exception.<what>`.
- **Approved dependencies and accepted gate changes.** Two keys are lists that `check_gates.py` reads at theme
  close, separated by commas or white space. `dependencies.approved` names each dependency the owner approved.
  `gates.accepted` holds the path globs whose weakened-gate findings the owner chose. See
  [Keep every gate and approve every dependency](theme-checks.md#keep-every-gate-and-approve-every-dependency).

### Keys asked at triage

Stage 1 of the [recipe](SKILL.md#stage-1-triage) asks `ci.pr_by_agent`, then these keys, because most playbooks
read them:

- `ci.edits_authorised`: may build files and CI workflows change, and which.
- `format.mass_reformat`: `no` forbids reformatting the tree.
- `layout.command_runner`: one root runner, or one per component.
- `tests.stack_dependent`: does `test` need a live local stack.
- `agents_md.create` (`yes` or `no`), only when the finding of "`AGT-01` Instruction file present" says no
  instruction file exists: earlier themes write to that file ([Stage 3, step 11](SKILL.md#stage-3-apply)).

Every other key is listed, with its effect, in the Preconditions of the playbook that reads it, and is asked in that
theme's Stage 2.

## Files a playbook writes

The [recipe](SKILL.md#files-a-playbook-writes) states the rule for each file a playbook writes. It creates a missing
file and completes an existing one in place. It rewrites a file only with the owner's yes. This section says how a
session asks and records each answer.

- **One item per file.** Stage 2 asks one item for each file the theme writes, in the batch of the playbook's
  "Inputs to ask". The item offers `create` for a missing file. For an existing file it offers `complete in place`,
  the default, or `rewrite (diff attached)` with the whole diff of the rewrite. The owner accepts the item, edits it,
  refuses it or guides it in their own words.
- **Its key.** Record the answer at once: `pref set file.<path> <value> --reason "<owner's words>" --by owner`.
  `<path>` is the file's path from the repository root, in lower case, with each `/` written as `.` and each other
  character the [key format](#skip-defer-and-preferences) does not allow written as `-`. So `docs/STYLE_GUIDE.md`
  gives `file.docs.style_guide.md`. A path too long for the key keeps its file name and as many of its last folders
  as fit. The value is `create`, `complete`, `rewrite` or `none`, the last when the owner refused. An edit or a
  guide in the owner's words records the action that follows from it, with those words as the reason.
- **Deleted text stays in the note.** A section, or text whose meaning would be lost, is deleted only with the
  owner's explicit yes for that section. Copy its text into the note of the item the file serves:
  `set-status <item> <its status> --note "..."`.
- **The playbook's own rule wins.** A config file keeps the rule of its playbook. A playbook may also make a file
  complete-only, with no rewrite offered, such as a `CHANGELOG.md`.
- **No owner present.** When no owner answers, for example in an unattended run, only `create` and
  `complete in place` run. No rewrite is made, and no answer is recorded with `--by owner`. Note the rewrite you
  would offer on the item, and ask the owner in the next session.

## Continue on error

A theme's job is to install the mechanism: the formatter, the linter, the test verb, the coverage floor, the
CI step. When the repository does not pass it yet (unformatted code, lint debt, missing tests):

1. Count the debt and record it on the item: what, how many, and the baseline file if one exists.
2. Wire the check so the debt cannot grow: a ratchet, a baseline file, or a step marked report-only.
3. Mark the item `partial` and continue with the next item.

A session MUST NOT mass-fix, suppress rules or lower a gate unless the owner chooses that, and MUST NOT
record `done` for an item that is `partial`.

## JSON shape

The schema is [`schema/readiness-state.schema.json`](../audit/schema/readiness-state.schema.json), `schema_version`
`0.3`; the tools read no other, and refuse an older state with a message that names both versions. Field notes are in
[the schema reference](../audit/schema/SCHEMA.md#readiness-state). Two examples are in the framework repository, under
`audit/schema/examples/`:
`readiness-state.example-service.json`, which `init` writes for the framework's example report, and
`readiness-state.example-service.in-progress.json`, a state some themes later. Each has its rendered Markdown
beside it.

The schema subset cannot express these rules, so `progress.py` checks them on every read and write:

- `skipped`, `deferred`, `failed` and `blocked` need a `reason`; `skipped` and `deferred` need `by: owner`. This
  holds for a baseline item too.
- An item with `debt` is never `done`.
- A finding appears once, in `items` or in `not_queued`.
- `themes` holds T1 to T8, each once, in order; preference keys and source report paths are unique.
- The list `baseline` is there only once the owner answered a practice. A baseline item's key is unique there.
  Each item has its preference `baseline.<key>`: `skip` for a `skipped` item and `apply` for any other status.
  Each baseline preference has its item. A `done` baseline item holds a verification with its own command.

The tools write the framework commits (`framework.revision`, `last_framework.revision`) and each source report's
`git_sha` as 12 lower-case hex digits, as the report does: a full id has the shape secret scanners read as a token.
`progress.py` cuts `commits` and `merged_sha` to 12 digits too; a shorter id given (7 to 11 digits) is kept as it is.
