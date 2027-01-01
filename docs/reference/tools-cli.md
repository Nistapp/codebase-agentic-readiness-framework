# Tools CLI Reference

> **Audience:** Everyone
> **Source of truth:** each tool's `--describe` output; generated [`tools/CATALOGUE.md`](../../audit/tools/CATALOGUE.md)
> **Status:** Live for `engine.py`, `validate_report.py`, `report.py`, `render_report.py`, `facts.py`, `recipe_lint.py` (all ten rules, including the generated catalogue) `build_skills.py`, `publish_dist.py` (it skips in `release.yml` until the distribution repository is set up), `progress.py` (all commands), `check_drift.py`, `compare_reports.py`, `check_regressions.py`, `check_gates.py`, and `render_template.py`.

---

## Summary

| Item | Description | Status |
|---|---|---|
| [`engine.py`](#enginepy) | Runs the deterministic engine from any directory | Live |
| [`validate_report.py`](#validate_reportpy) | Validates a report against schema and semantic rules | Live |
| [`report.py`](#reportpy) | Builds and updates the audit report; the only writer | Live |
| [`render_report.py`](#render_reportpy) | Renders a report to Markdown | Live |
| [`facts.py`](#factspy) | Emits inventory, stack, instruction-file and component facts, no verdicts | Live |
| [`recipe_lint.py`](#recipe_lintpy) | Checks recipe Markdown for broken links, bad SKILL.md frontmatter, oversize files, missing tools, unknown check, requirement or playbook IDs, a playbook without its Commits table, and a stale tool catalogue | Live |
| [`build_skills.py`](#build_skillspy) | Builds the agentic-readiness-audit and agentic-readiness-implement skill bundles under `dist/skills/` | Live |
| [`publish_dist.py`](#publish_distpy) | Publishes the distribution tree to the distribution repository: one commit and one tag per release | Live in `release.yml`; skips until the distribution repository is set up |
| [`progress.py`](#progresspy) | Creates, shows and renders the implement recipe's per-repository state, in the workspace beside the audit report | Live |
| [`check_drift.py`](#check_driftpy) | Lists the audit findings whose cited files changed between the audited commit and `HEAD` | Live |
| [`compare_reports.py`](#compare_reportspy) | Compares two audit reports: which checks and findings moved, and which moves the readiness state explains | Live |
| [`check_regressions.py`](#check_regressionspy) | Compares two engine reports of one theme worktree: lost passes, regressions, other moves and evidence changes | Live |
| [`check_gates.py`](#check_gatespy) | Reads a theme's diff for a weakened gate or a dependency the owner did not approve | Live |
| [`render_template.py`](#render_templatepy) | Fills the slots of a greenfield template, such as the communication rules or a hygiene page, with the owner's values | Live |

## Every tool

Every tool follows the [tool contract](../../audit/tools/README.md#the-contract). It prints one JSON envelope on
stdout, uses the exit codes below and answers `--describe`. Its output is bounded, it uses no network, and it checks
for Python 3.11 first. It writes nothing inside the target, with no exception. The explanation is in [Tool Contract](../explanation/contributor-deep-dive/01-tool-contract.md).

| Exit code | Meaning |
|---|---|
| `0` | OK |
| `1` | Usage or input error, including a Python older than 3.11 |
| `2` | The input was read and failed validation |
| `3` | Internal error |

Run a tool as `python3 audit/tools/<tool>.py`: the path depends on where you run it, the tool does not. Below Python 3.11 a tool prints how to run itself with `uv run --python 3.12`.

---

## engine.py

Runs the [deterministic engine](../../audit/engine/README.md) from any directory, writes its JSON report under a name that carries the repository's name, and never replaces a file. The decision to import the engine is [ADR 0001](../../audit/docs/architecture/adrs/0001-tools-import-engine.md); the source is [`engine.py`](../../audit/tools/engine.py).

**Synopsis**

```text
python3 audit/tools/engine.py <target> [--out-dir DIR] [--repo-label LABEL] [--phase N]
                                           [--exclude GLOB]... [--max-files N]
                                           [--run-gates --allow-probe VERB... [--timeout SECONDS]]
                                           [--emit-baseline] [--no-user-config]
python3 audit/tools/engine.py --list-checks
python3 audit/tools/engine.py --describe
```

**Inputs**

| Argument | Meaning |
|---|---|
| `<target>` | The repository to scan. It must exist and be a directory. The engine only reads it. |
| `--out-dir DIR` | Where the report goes. It is created if it does not exist, and it must be outside the target. Default: the current directory, which is refused when it is inside the target. |
| `--repo-label LABEL` | The label in the file name: up to 32 of `a` to `z`, `0` to `9`, dot, underscore and hyphen, starting with a letter or digit. Default: derived from the target's directory name, as in [Output files](../../audit/schema/SCHEMA.md#output-files). The audit recipe passes the label `report.py init` chose, so the engine report and the draft share one label. |
| `--phase N` | The phase recorded in the report's provenance. The engine implements phase 1 only, so a higher value changes nothing else; the engine's default is 1. |
| `--exclude GLOB` | An extra path pattern to leave out of the audit, matched against the whole path from the target's root, so `vendor-samples/*` covers every file under that directory. It applies to the checks that read git's tracked files as well as to the walk. May be repeated. |
| `--max-files N` | A hard cap on the files the engine inspects. |
| `--run-gates`, `--allow-probe VERB`, `--timeout SECONDS` | Let the engine run the target's own commands. Nothing runs unless `--run-gates` is given and every verb is named in an `--allow-probe`. `--timeout` is the limit per command. |
| `--emit-baseline` | Forwarded to the engine's own `--emit-baseline` (why: the [`CON-04` Pitfalls](../../audit/checks/08-constraints.md#con-04--draft-allowdeny-emitted)): also writes `do-not-do.draft.md` beside the report, the CON-04 remediation draft. |
| `--no-user-config` | Forwarded to the engine: read no user-level configuration (`$HOME`, XDG), so the `IDX` verdicts do not depend on the machine. The report's `provenance.user_config` says what was read. |
| `--list-checks` | Print the engine's checks and exit. It takes no other argument. |

The engine's `--force`, `--out`, `--format`, `--fail-on` and `--baseline` are not offered, and abbreviations of the options above are refused.

**Outputs**

A scan writes one file, `<label>.engine-report.<stamp>.json`, in the output directory, and, with `--emit-baseline`, `do-not-do.draft.md` beside it. Both are the engine's own output, untouched. The envelope's `data` is:

| Key | Meaning |
|---|---|
| `report` | The path of the file written. |
| `label`, `stamp` | The two parts of the name. The stamp is the UTC launch time as `YYYYMMDDTHHMMSSZ`. |
| `target` | The target's resolved path. |
| `baseline_draft` | The draft's path, when `--emit-baseline` was given; `null` otherwise. |
| `engine` | `version` and `ruleset_revision` of the engine that ran. |

`--list-checks` writes nothing. Its `data` holds `engine` (name, version, ruleset revision and hash), `checks` (the engine's list, one entry per check) and `omitted`, the number of checks left out to stay within the output budget, which is `0` today.

**Exit codes**

| Code | When |
|---|---|
| `0` | The report was written, or the checks were listed. |
| `1` | A bad argument, a missing target, an output directory inside the target, a bad label, or a refusal by the engine, whose reason is in `data.error`. |
| `3` | The engine exited with any other code, raised, or reported success without writing the report or (with `--emit-baseline`) the draft. |

**Errors**

| Message | Fix |
|---|---|
| `refusing to write inside the target` | Pass `--out-dir` with a directory outside the repository, or run from outside it. |
| `the engine refused the run: --run-gates requires at least one --allow-probe VERB` | Name each verb the engine may run with `--allow-probe`. |
| `the engine refused the run: ... exists; nothing was replaced, run the tool again` | Another run took the report's name in the same second, or `do-not-do.draft.md` already exists in `--out-dir` from an earlier `--emit-baseline` run. Run the tool again, or point `--out-dir` elsewhere. |
| `repo_label ... is not allowed` | Use a label that matches the pattern above. |
| `--list-checks takes no other argument` | Run `--list-checks` on its own. |

---

## validate_report.py

Checks an audit report against [its schema](../../audit/schema/audit-report.schema.json) and against the rules a schema cannot express, which are numbered in [`SCHEMA.md`](../../audit/schema/SCHEMA.md#rules-beyond-the-schema). It reads the report and writes nothing. The source is [`validate_report.py`](../../audit/tools/validate_report.py), and the schema checker it uses is [`_jsonschema_subset.py`](../../audit/tools/_jsonschema_subset.py).

**Synopsis**

```text
python3 audit/tools/validate_report.py <report> [--target <repo>]
python3 audit/tools/validate_report.py --describe
```

**Inputs**

| Argument | Meaning |
|---|---|
| `<report>` | The report to check: a JSON file of at most 32 MiB. |
| `--target <repo>` | The audited repository. With it the tool also looks for each cited `file` path and warns about the ones that are missing (rule 12). It asks git whether the commit in `provenance.target.git_sha` holds the path, or looks in the working tree when no commit is recorded. For each `lines` range the agent cited, it also warns when the range runs past the end of the file, or when the `quote` is not in those lines. It never writes to the target. |

**Outputs**

A valid report gives `data` with `valid` (`true`), `report` (the path as given), `schema_version`, `status`, the number of `checks` and `findings`, and `target_checked`. Warnings are in the envelope's `warnings`, bounded like every list; when some were left out, `truncated` is `true` and `data.warnings_omitted` says how many. Warnings come only once a report has no errors.

An invalid report gives `data.error`, which counts the errors and names the stage, and `data.errors`, one string for each error:

```text
rule 6: /checks/6: TOOL-03 overrides the engine's PARTIAL with PASS and gives no override_reason
schema: /checks/1/verdict: expected one of ["PASS", "PARTIAL", "FAIL", "UNKNOWN", "NOT_APPLICABLE"]
```

The tool checks in three stages. The first reads `schema_version`. A report with another version than the schema's gets one plain error that names both versions and what to do: run a new audit (an older report), or update the framework (a newer one). Then it applies the schema, and a report that fails it is returned with its schema errors alone, up to 500. The second applies the rules, only to a report that passed the first, because the rules read fields the schema guarantees. Errors come in rule order, then in the order of the document. An error names the place with a JSON Pointer and never repeats the value it found, so a credential in a quote does not travel into the list.

**Exit codes**

| Code | When |
|---|---|
| `0` | The report is valid. |
| `1` | A bad argument, a report that is missing, not a file or over the size limit, or a target that does not exist. |
| `2` | The report was read and is not valid: it fails the schema or a rule, or the file is not JSON, repeats a key, holds `NaN` or `Infinity`, is not UTF-8, or is nested too deeply. |
| `3` | Internal error. |

**Errors**

| Message | Fix |
|---|---|
| `rule 1: ...` to `rule 12: ...` | The rule is in [Rules beyond the schema](../../audit/schema/SCHEMA.md#rules-beyond-the-schema). The message says which item to change. |
| `rule 10: /summary/...: the report says X and its checks and findings give Y` | The summary is stale. It is never edited by hand: the report builder, [`report.py`](#reportpy), recomputes it on every change, so the report was changed outside the builder. Y is the correct number. |
| `rule 11: ... it looks like a credential` | Shorten the quote or the output tail, or leave it out. The patterns are the engine's, so a line such as `token: abc` is flagged even when it is not a secret. |
| `the report has schema 'X' (made by framework vY); these tools read schema 'Z'. ...` | The report and these tools come from releases with different report schemas. The message says what to do; there is no conversion. |
| `schema: /path: ...` | The pointer names the field. The schema is [`audit-report.schema.json`](../../audit/schema/audit-report.schema.json). |
| `the file is not a report: ...` | The file is not one JSON document that this tool accepts. |

---

## report.py

Builds the audit report. It is the only writer of the draft: the agent calls a subcommand and never edits the JSON by hand. The draft's path may be a link: the draft it points to is changed, and the link stays a link. Every file it writes is validated first with the checks of [`validate_report.py`](#validate_reportpy), and the readiness summary is computed by the tool, never taken from a caller. The source is [`report.py`](../../audit/tools/report.py).

The subcommands are `init`, `import-engine`, `run-engine`, `add-check`, `add-finding`, `set-disposition`, `set-stack-profile`, `status` and `finalise`.

Every subcommand but `init` and `status` changes the draft it is given, in place. A change is one step. The tool
reads and validates the draft, makes the change, recomputes the summary and validates the result. Only then does it
write the draft, atomically, so a crash or a refusal leaves the previous draft as it was. Commands that change
drafts in one folder take turns, through a lock on the folder that the system releases when the process ends. Run
them one at a time anyway: a command that cannot get the lock in 30 seconds exits with 1. A final report is never
changed.

**Synopsis**

```text
python3 audit/tools/report.py init <intake>
python3 audit/tools/report.py import-engine <draft> <engine report>
python3 audit/tools/report.py run-engine <draft> --out-dir DIR
python3 audit/tools/report.py add-check <draft> --from FILE|-
python3 audit/tools/report.py add-finding <draft> --from FILE|-
python3 audit/tools/report.py set-disposition <draft> --via VIA
        (--finding ID --disposition DISPOSITION [--note TEXT] | --from FILE|-)
python3 audit/tools/report.py set-stack-profile <draft> <id> [--derived] [--confirmed]
python3 audit/tools/report.py status <draft>
python3 audit/tools/report.py finalise <draft>
python3 audit/tools/report.py --describe
```

### init

Starts a draft from an intake file. It reads the intake (the answers to the audit's Stage 0 questions, [`audit-intake.schema.json`](../../audit/schema/audit-intake.schema.json)), captures the target's provenance, and creates `<label>.audit-draft.<stamp>.json` in the intake's `output_dir`. A second run on the same repository starts a second draft with a new stamp; the earlier draft stays as it was, and a name that is taken gets `-2`, `-3`. The names are defined in [Output files](../../audit/schema/SCHEMA.md#output-files).

**Inputs**

| Argument | Meaning |
|---|---|
| `<intake>` | The intake file, a JSON file of at most 32 MiB. Relative paths inside it, `target_path` and `output_dir`, are relative to the working directory. |

**What it records**

| Field | Source |
|---|---|
| `provenance.target.path` | The intake's `target_path`, resolved to an absolute path. |
| `provenance.target.git_sha`, `branch`, `dirty` | Read from git with read-only commands. The commit id is recorded as its first 12 hex digits, because a full id is what secret scanners read as an access token. Each is `null` when it cannot be known: the target is not a repository, the repository has no commit, `HEAD` is detached (no branch), or git is missing. A target that is a subfolder of a repository records nothing and gives a warning, because a commit id says nothing about a subfolder. |
| `provenance.target.label` | The intake's `repo_label`, or a label derived from the target directory's name. |
| `provenance.framework` | The release (`FRAMEWORK_RELEASE` in `report.py`), the framework checkout's commit (12 hex digits, or `null` outside a checkout) and the install: `checkout`, `bundle` or `copy`. |
| `provenance.catalogue_version` | The version of [`catalogue.json`](../../audit/catalogue.json). |
| `provenance.agent` | The intake's `harness` and `model`. |
| `provenance.started_at` | The UTC start time. Its `YYYYMMDDTHHMMSSZ` form is the stamp in the file name. |
| `run_context` | The intake's `eval_mode`, `confirmation_policy`, `provider_exposure_acknowledged`, `index` (without `allow_install`), `probes` (default: nothing allowed, 120 seconds), `excluded` and `known_components`. `allow_install` and `output_dir` are instructions to the run and are not in the report. |

The draft starts with no checks, no findings and a summary computed from them. The scan facts (`stack`, `components`) and the engine's checks arrive with [`import-engine`](#import-engine).

**Outputs**

`data` holds `draft` (the path written), `label`, `target` (`path`, `git_sha`, `branch`, `dirty`) and `status` (`draft`). Warnings are in the envelope.

**Exit codes**

| Code | When |
|---|---|
| `0` | The draft was written. |
| `1` | A bad argument, an intake that is missing or too large, a target that is missing or not a directory, or an `output_dir` inside the target, including through a symlink. Nothing is written. |
| `2` | The intake fails its schema or its rules, or is not valid JSON. `data.errors` lists every error. Nothing is written. |
| `3` | Internal error. |

**Errors**

| Message | Fix |
|---|---|
| `schema: /pointer: ...` | The pointer names the field of the intake that the schema refuses. |
| `intake rule: /confirmation_policy: 'accept-all' is allowed only with eval_mode set to true` | `accept-all` confirms every finding without a person, so it is for evaluation runs. Set `eval_mode` or choose another policy. |
| `intake rule: /confirmation_policy: an eval-mode run cannot be 'interactive'` | An evaluation run has no person to ask. Use `defer-all` or `accept-all`. |
| `intake rule: /index/name: ... the index needs a name` | Name the index tool, or set `index.kind` to `none`. |
| `target not found: ...` | Fix `target_path`. |
| `refusing to write inside the target: ...` | Choose an `output_dir` outside the repository. |

### import-engine

Brings the engine's report into a draft: its checks and findings, the stack and components it detected, its file counts, the probes it ran and its unattested items. The report is the JSON that [`engine.py`](#enginepy) wrote. The rules of the conversion are in [Engine schema v2 mapping](../../audit/schema/SCHEMA.md#engine-schema-v2-mapping). The conversion is [`convert`](../../audit/tools/_engine_adapter.py#L726-L739), a pure function of the engine's report, and [`apply_import`](../../audit/tools/_report_import.py#L77-L137) applies its result to the draft in one validated step, as every other change is applied.

```text
python3 audit/tools/report.py import-engine <draft> <engine report>
```

It runs once for a draft. A draft that already holds an engine report is refused, because a second import would replace the first one's checks and the decisions made on them: start a new draft with `init` to audit again. It also runs for the draft's own repository only: the engine report's `target` must be the draft's target, and its commit the draft's commit when both are known, otherwise the report is refused. The draft's own target facts are kept, because `init` read them from the directory.

**Inputs**

| Argument | Meaning |
|---|---|
| `<draft>` | The draft to change. A final report is refused. |
| `<engine report>` | The engine's JSON report, schema v2 and phase 1, as `engine.py` wrote it: a file of at most 32 MiB. It is only read. |

**What it records**

| In the draft | From the engine's report |
|---|---|
| `provenance.engine` | The engine's name, version, ruleset revision and hash, and the scan time. |
| `checks[]` | Each engine check with `method: automated` and the engine's verdict in both `verdict` and `engine_verdict`, after any check the agent has already recorded. A check the engine left out as not applicable has the verdict `NOT_APPLICABLE`. |
| `checks[].scored` | The catalogue's flag for each check, not the engine's. An engine of an older ruleset can say a check is not scored that the catalogue now scores, and the draft follows the catalogue. |
| `checks[].evidence` | The evidence of the check's findings, gathered, then the probes the engine ran for it, as `command` evidence. |
| `findings[]` | Each engine finding, with a `key` (the engine's id, and `:2`, `:3` after a repeat) and an `id` one past the highest in use. It is `pending`, or `confirmed` by policy under `accept-all`. |
| `unattested[]` | The engine's five fixed items as the requirements they stand for, in the engine's words, and each requirement of a check the engine marks `ATTEST`. |
| `stack`, `components`, `coverage.inventory` | The engine's own. A path that looks like a component and that nothing declares is a component with `declared: false`. |

An engine evidence path is not always a path. A placeholder (`(no example file)`, `<repository>`) names no file and is dropped. A path outside the repository (the index store that `IDX-02` cites) is dropped with a warning. `package.json:lint` becomes the file `package.json` with the note `lint`, and the note does not say what it means, because the engine writes that form for a key that is set and for one that is not. [`locate`](../../audit/tools/_engine_adapter.py#L249-L274) holds the rules.

**Outputs**

`data` holds these keys:

- `draft`, and `engine_report` (the path read);
- `engine`: what was recorded in `provenance.engine`;
- `checks_imported`, and `by_verdict`: a count for each verdict, including `NOT_APPLICABLE`;
- `findings_imported`, `unattested_listed` and `probes_carried`;
- `evidence_not_carried`: the evidence items dropped with a warning;
- `checks_recorded`, `checks_expected`, `findings` and `findings_pending`: the counts of the draft as it now is.

When the warnings are too many for the envelope, `warnings_omitted` says how many were left out, and `truncated` is
true.

Nothing the engine said is dropped without a warning, except a placeholder and a probe the engine refused to run (the check's own summary says why).

| Warning | Meaning |
|---|---|
| `<ID>: the evidence path 'P' is not carried: the path is absolute, so it is outside the repository` | The engine cited a place outside the repository. The finding's statement says where the engine looked. |
| `<ID>: the <field> is N characters and the report allows M, so it was cut` | A text over the report schema's limit was cut, and ends in `…`. |
| `<ID>: N evidence items, and the report allows M, so the rest are left out` | A list over its limit kept its first items. |
| `probe <verb>: ...` | A probe that ran has no known check, no command, or output over the limit. A probe whose check the report does not hold says `probe: <ID> ran it, and the report holds no such check`. |
| `the engine's scan was cut short, so what it did not reach is not in the report` | The engine's `inventory.truncated` is true. |
| `the engine's phase-1 score is X and the report's is Y; ...` | The score the engine computed and the score the report computes from its checks differ. The report's is kept. |
| `only the engine knows the target's commit, so the draft's cannot be compared` | One side recorded no commit, so the two could not be compared. The message says which side has one. |
| `the engine lists the unattested item 'X', which maps to no requirement, so it is not carried` | The engine lists an item the adapter has no requirement for. |
| `/checks/N/evidence/M: the file P is not in the target at C` | The validator's rule 12, for the imported checks, when the target is on this machine. |

**Exit codes**

| Code | When |
|---|---|
| `0` | The engine's report was imported. |
| `1` | A bad argument; the draft or the engine report is missing, a directory or too large; the draft is a final report; the draft's folder is inside the target; the lock could not be taken; the file could not be written. |
| `2` | The engine report is not valid JSON, is not schema v2 for phase 1, lacks a field the mapping reads, holds a check the catalogue lacks or only an agent can judge, or is of another repository or commit than the draft's; the draft already holds an engine report; the draft was already invalid; or the change would leave it invalid (`data.errors` has the rule). Nothing is written. |
| `3` | Internal error. |

**Errors**

| Message | Fix |
|---|---|
| `the engine report has schema_version X, and the adapter reads only '2'` | Scan again with [`engine.py`](#enginepy). |
| `the engine report is for phase N, and an audit report covers phase 1` | Scan again without `--phase`. |
| `the engine report has the wrong shape: N errors` | Each error starts `engine report: /pointer:` and names the field. The file is not an engine report, or was edited. |
| `the engine report cannot be imported: N problems` | A check is not in [`catalogue.json`](../../audit/catalogue.json), or only an agent can judge it, or appears twice, or a finding names a check the report does not hold. The engine and the catalogue are from different revisions of the framework. |
| `the engine report is not of this draft's target` | `data.errors` names both directories, or both commits. Scan the draft's own repository at its commit, or start a new draft with `init`. |
| `this draft already holds an engine report (ruleset H)` | Start a new draft with `init`. |
| `the draft already records X` | The draft holds a check the engine reports. Start a new draft. |
| `the change would leave the draft invalid, so nothing was written` | `data.errors` names the rule and the place, for example an engine finding more severe than its check (rule 7). |

### run-engine

Runs [`engine.py`](#enginepy) with the flags the draft's intake recorded, then imports the report it wrote, as
[`import-engine`](#import-engine) does. It is Stage 2, steps 1 and 2 of the [audit recipe](../../audit/SKILL.md) in
one call.

```text
python3 audit/tools/report.py run-engine <draft> --out-dir DIR
```

| Argument | Meaning |
|---|---|
| `<draft>` | The draft to change. It must not hold an engine report yet. |
| `--out-dir DIR` | Where the engine's report and `do-not-do.draft.md` go. Required. It must be outside the target; `engine.py` refuses one inside. |

The engine gets the draft's target and label, and these flags:

- `--no-user-config` and `--emit-baseline`, always;
- `--exclude` for each path in `run_context.excluded`;
- `--run-gates`, `--allow-probe` for each verb in `run_context.probes.allowed`, and `--timeout` with
  `run_context.probes.timeout_s`, only when at least one verb is allowed.

A final report, or a draft that already holds an engine report, is refused before the engine runs. So no engine
report is written for nothing.

**Outputs.** `data` is the `data` of `import-engine`, with `engine_run` first: the `data` of `engine.py` (`report`,
`label`, `stamp`, `target`, `baseline_draft` and `engine`). The warnings of both come in that order.

**Exit codes.** Each code means:

| Code | When |
|---|---|
| `0` | The engine ran, and its report was imported. |
| `1` | A bad argument, a missing `--out-dir`, or a missing or final draft. Or `--out-dir` is inside the target, the engine refused the run, or `import-engine` gives exit 1. |
| `2` | The draft is not valid, already holds an engine report, or the import failed validation, as for `import-engine`. The engine's report stays in `--out-dir`. |
| `3` | The engine failed, or an internal error. The draft is not changed. |

### Fragments

`add-check` and the subcommands after it take a **fragment**: a JSON object with the fields the agent decides, from a file (`--from FILE`) or from stdin (`--from -`, for example with a here-document). The tool fills in everything it can compute, so a fragment holds nothing it could get wrong.

- A field that the tool computes is refused as an unknown field, with its place: `fragment: /: unexpected property: 'title'`.
- Evidence is the agent's. Leave out `captured_by`, `tool` and `tool_version`; the tool writes `captured_by: agent`. A fragment that claims a tool captured something is refused, because the report must never show a deterministic source for text a model wrote.
- A fragment fails as a whole: every problem is listed in `data.errors`, each starting with `fragment:` and a JSON Pointer into the fragment.

A fragment that is valid on its own can still leave the draft invalid, for example by citing a path that leaves the target. The tool then refuses it with the rule that fails (`rule 3: ...`) and writes nothing.

### add-check

Records the result for one check.

```text
python3 audit/tools/report.py add-check <draft> --from -
```

```json
{
  "id": "AGT-11",
  "verdict": "PASS",
  "confidence": "high",
  "summary": "AGENTS.md states a release rule that the code does not reveal.",
  "evidence": [{ "kind": "file", "path": "AGENTS.md", "lines": "14-15", "quote": "Never run npm publish by hand." }],
  "searches": []
}
```

| Fragment field | Meaning |
|---|---|
| `id`, `verdict`, `summary` | Required. The check's ID in [`catalogue.json`](../../audit/catalogue.json), the verdict, and one short sentence. |
| `confidence`, `evidence`, `searches` | Optional. As in the [report schema](../../audit/schema/SCHEMA.md#evidence). |
| `override_reason` | Only when disputing a verdict the engine gave; see below. |

The tool adds the check's `title`, `phase`, `severity`, `scored` and `method` from the catalogue, so the agent cannot misstate them. The check is added at the end of `checks`; recording a check again replaces its verdict, summary, confidence, evidence and searches in place.

**A check only the engine can run.** `add-check` cannot add an `automated` check, whose verdict comes from the engine (the checks arrive with [`import-engine`](#import-engine)). It can dispute one the engine already ran: the engine's verdict stays in `engine_verdict`, with the engine's evidence and `data`, and the agent's `verdict`, `summary`, `override_reason` and agent-captured evidence are recorded beside them. A dispute needs an `override_reason` and at least one evidence item (rule 6). Disputing the same check again replaces the agent's earlier evidence. A fragment whose verdict equals the engine's clears an earlier dispute (and has no `override_reason`). A check whose finding is still `pending` cannot be disputed to `PASS`: reject the finding first (rule 7).

**Outputs.** `data` holds `draft`, `check`, `action` (`added`, `replaced`, `overridden` or `agreed`), `verdict`, `engine_verdict` (for an engine check), `checks_recorded` and `checks_expected` (the phase-1 checks of the catalogue). Warnings list each cited file that is not in the target at the recorded commit, for this check only (rule 12).

**Exit codes**

| Code | When |
|---|---|
| `0` | The check was recorded. |
| `1` | A bad argument; the draft or the fragment file is missing or too large; the draft is a final report; the draft's folder is inside the target; the lock could not be taken; the file could not be written. |
| `2` | The fragment is not valid JSON or fails its schema; the check is unknown, or automated and not yet in the draft; the draft was already invalid; or the change would leave it invalid (`data.errors` has the rule). Nothing is written. |
| `3` | Internal error. |

**Errors**

| Message | Fix |
|---|---|
| `fragment: /pointer: ...` | Fix the field the pointer names. |
| `fragment: /evidence/N: the agent cannot record tool-captured evidence ...` | Leave out `captured_by`, `tool` and `tool_version`. |
| `<ID> is an automated check, so its verdict comes from the engine ...` | Import the engine's report first; then dispute the verdict if the evidence says it is wrong. |
| `the draft is not valid before the change` | The draft was edited by hand or by another tool. Fix it, or start a new draft with `init`. |
| `the change would leave the draft invalid, so nothing was written` | `data.errors` names the rule and the place. Change the fragment. |
| `rule 5: ... is an agent check with the verdict PASS and has no evidence` | Cite what shows the check passes, or record `FAIL` or `UNKNOWN` and say what was missing. |
| `another report command has held the lock on ...` | Another `report.py` command is still running on a draft in the same folder. Wait for it, and run commands one at a time. |

### add-finding

Records an issue that a check raised.

```text
python3 audit/tools/report.py add-finding <draft> --from -
```

```json
{
  "check": "SEC-02",
  "scope": "src/config/constants.ts",
  "statement": "An agent cannot tell a credential from a placeholder because a live-looking key sits in constants.ts.",
  "evidence": [{ "kind": "file", "path": "src/config/constants.ts", "lines": "12" }],
  "remediation": { "summary": "Move the key to the environment and rotate it.", "playbook": "env-inventory-and-secrets", "effort": "S" }
}
```

| Fragment field | Meaning |
|---|---|
| `check`, `statement`, `remediation` | Required. The check the finding belongs to, which must already be in the draft; the statement, always "An agent cannot X because Y."; and the remediation (`summary`, and optionally `playbook`, `effort`, `depends_on` and `touches`). A playbook must be one the catalogue names. |
| `scope` | Optional. A path or component that tells two findings of one check apart. |
| `severity` | Optional. The check's severity by default. It may be lower, never higher. |
| `evidence`, `searches` | Optional. As for `add-check`. |

The tool computes what the agent must not write:

- **`key`** is the check ID, then `:` and the scope when there is one: `SEC-02:src/config/constants.ts`. A re-audit matches findings by key, so the tool writes the scope in one spelling: backslashes become `/`, `./` and `//` and `..` segments are resolved, and a scope of `.` means the whole check. A scope that is absolute, climbs out of the target, is empty or holds whitespace is refused.
- **`id`** is the next `F-nnn` after the highest in the draft. It is for display, and it is never reused.
- **`disposition`** is `pending` until a person decides. Under the `accept-all` policy (evaluation runs only) it is `confirmed`, with `confirmed_via: policy`.

Recording a finding again with the same key replaces it in place and keeps its `id`, as long as it is `pending`. A finding that has a decision is not the agent's to rewrite: the command exits 2 and names it. A finding on a check whose verdict is `PASS` is refused, because a passing check has no issue to raise (rule 7).

**Outputs.** `data` holds `draft`, `finding` (the id), `key`, `action` (`added` or `replaced`), `check`, `severity`, `disposition`, `findings` and `findings_pending`. Warnings list each cited file that is not in the target at the recorded commit, for this finding only.

**Exit codes** are those of `add-check`. A check that is not in the draft, a scope that is not usable and a finding that already has a decision are exit 2.

**Errors**

| Message | Fix |
|---|---|
| `<ID> is not a check in this draft` | Record the check first with `add-check`, or import the engine's report. |
| `fragment: /scope: ...` | Use a path inside the target, or a component name without whitespace; or leave `scope` out. |
| `<F-id> (<key>) already has a decision, so the agent cannot rewrite it` | A person decided. Set the finding back to `pending` with `set-disposition` to record it again, or give the new finding another scope. |
| `rule 7: ... is higher than <ID>'s <severity>` | A finding is never more severe than its check. |
| `rule 7: ... is PASS, so its finding must be rejected` | The check passes, so it raises no finding. Record the check as failing first, if it fails. |
| `rule 2: ... the catalogue names no playbook ...` | Use a playbook named in [`catalogue.json`](../../audit/catalogue.json), or leave `playbook` out. |
| `rule 1: ... is not a finding in this report` | A `depends_on` entry must be the id of a finding already recorded. |

### set-disposition

Records what a person decided about findings, and how the decision was made. The agent asks the person and then calls this command; the tool never decides. It changes one finding or a list in a single write: if any decision in a list is refused, none is applied.

```text
python3 audit/tools/report.py set-disposition <draft> --via interactive \
    --finding F-003 --disposition rejected --note "Placeholders in a unit test."
python3 audit/tools/report.py set-disposition <draft> --via batch --from -
```

A list is a JSON array, each item with `finding` and `disposition` and, optionally, a `note`:

```json
[
  { "finding": "F-004", "disposition": "confirmed" },
  { "finding": "F-005", "disposition": "rejected", "note": "Not an issue here." }
]
```

| Argument | Meaning |
|---|---|
| `--via` | How the decision was made: `interactive` (the person answered for this finding), `batch` (the person answered for a group, which cannot include a `BLOCKER`) or `policy` (the run's `accept-all` policy decided; evaluation runs only). It is recorded as `confirmed_via`. Not needed to take a decision back. |
| `--finding`, `--disposition`, `--note` | One decision: the finding's id, `pending`, `confirmed`, `rejected`, `deferred` or `edited`, and the person's reason. |
| `--from FILE`, or `--from -` for stdin | A list of decisions, instead of `--finding`, `--disposition` and `--note`. |

`pending` takes a decision back: the finding loses its `confirmed_via` and its note. Setting any other disposition replaces the old note with the new one, or with none. The tool does not edit a finding's text. To change what a decided finding says, set it back to `pending`, record it again with `add-finding`, and ask the person again.

The tool refuses a decision that would claim something false about who made it:

| Refused | Because |
|---|---|
| `--via batch` for a finding of severity `BLOCKER` | A person decides on a blocker alone; a final report needs `confirmed_via: interactive` for each (rule 8). |
| `--via interactive` or `batch` in an eval-mode run | An evaluation run has no person. |
| `--via policy` unless the policy is `accept-all` | Only that policy decides anything. Under `defer-all` every finding stays `pending` until a person decides later, with `--via interactive`. |
| A decision on a finding of a passing check that is not `rejected` | A passing check has no standing finding (rule 7). |

**Outputs.** `data` holds `draft`, `updated` (the number of decisions), `by_disposition` (a count for each), `findings`, `findings_pending` and `blockers_pending`.

**Exit codes**

| Code | When |
|---|---|
| `0` | The decisions were recorded. |
| `1` | A bad argument: no decision given, both `--from` and `--finding`, a missing `--via`, a value outside the choices; or the draft or file is missing, the draft is final, or the file could not be written. |
| `2` | A list that fails its schema; a finding that is not in the draft or appears twice; a refused decision; a draft that was invalid or would be. Nothing is written. |
| `3` | Internal error. |

**Errors**

| Message | Fix |
|---|---|
| `--via is required when a finding gets a decision` | Say how the decision was made. |
| `<F-id> is a BLOCKER, so a person decides on it alone: use --via interactive` | Ask the person about the blocker, and call the command for it on its own. |
| `this is an eval-mode run, which has no person to decide: only --via policy is allowed` | An evaluation run's findings are decided by the policy, or stay pending. |
| `--via policy needs the 'accept-all' confirmation policy ...` | Use `--via interactive` or `batch`, for a person's decision. |
| `<F-id> is not a finding in this draft` | Use an id from `status`. |
| `fragment: /N/...` | Fix the item the pointer names. |

### set-stack-profile

Records `run_context.stack_profile` in a draft: which stack profile the audit used, whether it shipped or was
derived, and whether the user confirmed the choice ([`stacks/README.md`](../../audit/stacks/README.md#4-shipped-versus-derived)).
Audit Stage 1 calls it once the user has agreed the stack. A second call replaces the first. The eval scorer
(`tools/eval/score.py`) reports the field as `stack_profile` beside its metrics, informational and never scored; an
eval-mode run records it the same way.

| Argument | Meaning |
|---|---|
| `<id>` | A shipped profile id, one of `java`, `python`, `typescript-node` (the files in `stacks/`; a test holds the list and the folder together). With `--derived`, any id of lower-case letters, digits and hyphens, up to 41 characters. |
| `--derived` | No profile ships for this stack, so guidance was derived from the check files. Refused for a shipped id. |
| `--confirmed` | The user confirmed the choice. Without it `confirmed_by_user` is `false`. |

**Outputs.** `data` holds the recorded `id`, `source` (`shipped` or `derived`) and `confirmed_by_user`, and the draft's path.

| Error | What to do |
|---|---|
| `no shipped stack profile 'X'; the shipped ones are ...` | Use a shipped id, or pass `--derived` to name a stack with no profile. |
| `X is a shipped profile; drop --derived` | A shipped profile is never "derived". |

### status

Says where an audit stands: which families of checks are done, which are not, and which findings still wait for a decision. It is what to run first when a session resumes after a crash or after the agent's context ran out, because the draft holds everything and the tool reads it. It reads the draft and writes nothing, and it does not wait for the lock.

```text
python3 audit/tools/report.py status <draft> [--all] [--severity BLOCKER|DEGRADER|COSMETIC]
```

| Option | Meaning |
|---|---|
| `--all` | List every pending finding, not the first 8. The 40-line limit then does not hold. The list is still cut at the byte budget of every tool's output, and `pending_omitted` says how many were left out. |
| `--severity S` | List only the pending findings of severity `S`. The counts still cover every finding. |

The output is a JSON envelope already, so there is no `--json` option.

The draft may be final: `status` then reports it and says it is already final. A draft that fails validation is exit 2, with the errors.

**Outputs.** Without `--all`, the envelope has at most **40 lines**, so a report of 70 checks costs a few hundred tokens and not a page. `data` holds:

| Key | Meaning |
|---|---|
| `draft`, `status` | The path as given, and `draft` or `final`. |
| `eval_mode`, `confirmation_policy` | The run's answers, which say who may decide. |
| `checks_recorded`, `checks_expected` | The checks in the draft, and the phase-1 checks of the catalogue. |
| `families_done` | The families whose checks are all recorded, in the order the audit works through them (the catalogue's). |
| `families_remaining` | For each family with a check not yet recorded, the IDs of those checks. |
| `findings`, `findings_pending`, `blockers_pending` | The findings, those waiting for a decision, and the `BLOCKER` ones among them. |
| `ready_to_finalise`, `blocking` | Whether `finalise` has nothing to stop it, and if not, why in a sentence: an eval-mode run, checks not recorded, findings pending, a `BLOCKER` not decided interactively, or a report that is already final. `finalise` has the last word: it validates the final report. |
| `next` | What the audit recipe does next, in one sentence that starts with the stage and the step of [`audit/SKILL.md`](../../audit/SKILL.md), for example `Stage 2, step 3: ...`. The rule is the recipe's "Resuming" section; the table below gives it. |
| `next_command` | The command that does it, with absolute paths, or `null` when there is none; `next` then says why. A part only the person can give stays a placeholder, such as `<disposition>`. |
| `pending` | The findings waiting for a decision, one line each as `<id> <severity> <key>`, blockers first, as many as fit in the line budget (at most 8). With `--all`, every one that fits the byte budget. |
| `pending_severity` | The severity given with `--severity`, when one was given. |
| `pending_omitted` | How many pending findings are not listed, when some are left out. The envelope then has `truncated: true`. |

`next` and `next_command` follow the first row that holds, from the top:

| The draft | `next` starts with | `next_command` |
|---|---|---|
| Is final | `Nothing: the report is final.` | `null` |
| Holds no engine report yet | `Stage 2, steps 1 and 2:` | `report.py run-engine <draft> --out-dir <the draft's folder>` |
| Has a family with a check not recorded | `Stage 2, step 3:`, naming the first such family in the catalogue's order | `report.py add-check <draft> --from -` |
| Is an eval-mode run | `Stage 5, step 1:`: stop at the draft (the eval-mode lines of Stages 4 and 5) | `null` |
| Has a pending `BLOCKER` finding | `Stage 4, step 2:`, naming it | `report.py set-disposition <draft> --via interactive --finding <id> --disposition <disposition>` |
| Has other pending findings | `Stage 4, step 3:` | `report.py set-disposition <draft> --via batch --from -` |
| Has a `BLOCKER` finding no person decided alone | `Stage 4, step 2:`, naming it | as for a pending `BLOCKER` |
| Is ready to finalise | `Stage 5, step 3:` | `report.py finalise <draft>` |

The two keys take two lines of the 40, so the `pending` list fits in what is left.

**Exit codes**

| Code | When |
|---|---|
| `0` | The state was reported. |
| `1` | A bad argument, or the draft is missing or too large. |
| `2` | The draft is not valid JSON, or fails its schema or a rule: it was edited by hand or by another tool. |
| `3` | Internal error. |

### finalise

Writes the final report from a finished draft. It checks that nothing stands in the way, validates the result, renders its Markdown with [`render_report.py`](#render_reportpy), and creates `<label>.audit-report.<stamp>.json` and `<label>.audit-report.<stamp>.md` beside the draft. The two files share one name apart from the extension: if either name is taken, both take `-2` after the stamp. The draft is left exactly as it was, and no earlier file is touched: a second `finalise` writes a second pair.

```text
python3 audit/tools/report.py finalise <draft>
```

The final report is the draft with `status: final` and `provenance.finalised_at`, and nothing else. The stamp in the name is the `finalised_at` time. The Markdown is the rendering of that report, made before anything is written, so a failure leaves no file of either kind. A final report is never changed afterwards: every other subcommand refuses it.

A draft can be finalised only when all of this holds, and each problem that does not is one line in `data.errors`:

| Condition | Why |
|---|---|
| The run is not an eval-mode run. | An evaluation run has no person to decide, so its report is never final. |
| Every phase-1 check of the catalogue is recorded, in every family. | A final report that leaves checks out would show a score over fewer checks than the audit has, with nothing to say so. A check that could not be evaluated is recorded as `UNKNOWN` with a summary that says why. |
| No finding is `pending`. | Each finding has been confirmed, rejected, deferred or edited by a person. |
| Every `BLOCKER` finding was decided with `--via interactive`. | A person decides on a blocker alone (rule 8). |
| The final report passes [`validate_report.py`](#validate_reportpy). | The same schema and rules, applied to the file before it is written. |

`status` reports the same conditions as `ready_to_finalise` and `blocking`, without writing anything.

**Outputs.** `data` holds `report` (the path of the new JSON file), `markdown` (the path of the Markdown file beside it), `draft`, `status` (`final`), `finalised_at`, `checks`, `findings` and `summary` (the readiness summary: score, scored checks, blockers remaining and the two qualifiers). Warnings list each cited file that is not in the target at the recorded commit, for the whole report, bounded.

**Exit codes**

| Code | When |
|---|---|
| `0` | The final report and its Markdown were written. |
| `1` | A bad argument; the draft is missing or too large, or is already a final report; its folder is inside the target; the lock could not be taken; the file could not be written. Nothing is written, and no partial file of either kind is left. |
| `2` | The draft cannot be finalised (`data.errors` lists every problem), the draft was already invalid, or the final report would be. Nothing is written. |
| `3` | Internal error. |

**Errors**

| Message | Fix |
|---|---|
| `the draft cannot be finalised: N problems` | Read `data.errors`: record the checks it lists, ask the person about the findings it lists, then run `status` and `finalise` again. |
| `checks not recorded in <FAMILY>: ...` | Record each check: `add-check` for an agent check, [`import-engine`](#import-engine) for the engine's. |
| `N findings still pending: F-001 ...` | Ask the person, and record the answers with `set-disposition`. The list shows the first 20. |
| `BLOCKER findings not decided interactively: ...` | Ask the person about each blocker, and record it with `--via interactive`. |
| `this is an eval-mode run, and its report is never final` | An evaluation run writes drafts only. |
| `the final report would not be valid, so nothing was written` | `data.errors` names the rule. This is a defect in the draft's state that `status` could not see, or a bug in the tool: report it. |

---

## render_report.py

Renders an audit report to Markdown. The Markdown is a pure function of the JSON report: one report gives the same
bytes every time, whatever order its keys come in. Nothing in the Markdown is absent from the JSON, apart from the
words that explain a verdict, a severity or a decision, and the fixed order of the first actions. The readiness
summary is computed with [`_summary.py`](../../audit/tools/_summary.py), the code that the validator and the report
builder use, and never taken from the file. The source is [`render_report.py`](../../audit/tools/render_report.py).
[`report.py finalise`](#finalise) calls it to write the Markdown beside the final report, and it is a command of its
own for a draft, or for a report written earlier.

**Synopsis**

```text
python3 audit/tools/render_report.py <report> --out <md>
python3 audit/tools/render_report.py --describe
```

**Inputs**

| Argument | Meaning |
|---|---|
| `<report>` | An audit report, draft or final: a JSON file of at most 32 MiB. It must be valid. The tool applies the checks of [`validate_report.py`](#validate_reportpy) and renders nothing when one fails, because it reads fields that only a valid report guarantees. |
| `--out <md>` | The Markdown file to create. It must not exist, its folder must, and the folder must be outside the audited target. The tool never replaces a file. |

**What the Markdown holds**

| Section | What it shows |
|---|---|
| Title and banners | The repository's name. A warning banner for an evaluation run, a note banner for a draft that counts the findings awaiting a decision, and a note that the audit reports and does not gate. |
| Bottom line | The answer first, after the title and banners. The blockers remaining, from the readiness summary, worded as in the readiness summary row. The checks that are `UNKNOWN` (up to five IDs, then a count) and the number of unattested requirements. Then the first three actions, in a table: open findings (not `rejected` or `deferred`) ranked by severity, then a finding that waits on an open `depends_on` finding after one that does not, then `effort` (`S`, `M`, `L`, none), then the check and finding IDs. Each action gives the check, the statement and the fix, and says when it awaits a decision. |
| Provenance | A field and value table, straight after the bottom line: the target, the commit (a bold flag for a dirty working tree), the status, when the audit started and finished, the recipe and catalogue, the engine and ruleset, the framework revision, the agent (self-reported) and the probes. |
| Readiness summary | The headline of [`spec/readiness-summary.md`](../../spec/readiness-summary.md) and no other number: the phase-1 score to two places, the blockers remaining by state, and the unattested requirements, then the two qualifiers. The blockers remaining count checks. When the BLOCKER findings that are not `rejected` number differently, the line names both: "7 BLOCKER checks unmet: 5 FAIL, 1 PARTIAL, 1 UNKNOWN (6 BLOCKER findings)". |
| Checks by verdict and severity | How many checks have each verdict and what each earns, and for each severity its weight, its scored checks and how many are not met. |
| Checks that need attention | A table for each severity, with the columns Check, Verdict, What we found, Evidence, Fix and Decision. A row is a finding, or a check that has none. A check is listed when it is not met, was overridden, was judged by the agent, or raised a finding. |
| Overrides of the engine's verdicts | Each check whose verdict differs from the engine's, with both verdicts and the reason. |
| Evidence in full | Each quote and each command's output, in a fenced block, under the check that cites it. Left out when nothing is quoted. |
| Coverage, Stack and components, Run context | What the audit examined and skipped, what was detected, and the intake answers the run used. |
| Appendix — all checks | Every check, grouped by family: its severity, method, whether it is scored, its verdict, the engine's verdict and its summary. |
| Terms | What each verdict, each severity and each decision on a finding means, in the words the sections above use. |

In the tables of checks that need attention, evidence is grouped by who captured it, so each item says whether a
tool or the agent recorded it. A tool is named only when it is not the engine that the provenance names. A cell
shows at most eight items for each group and counts the rest, which are in the JSON report. A quote or output is not
in a cell: the cell says where it is. A check that is `FAIL` or `UNKNOWN` and shows no evidence and no search, on
the check or on any of its findings, has "We did not find any evidence." in its Evidence cell. A later finding of a
check whose fix is the same as an earlier one's says "Same as" and the finding, instead of printing it again. A
passing check that a tool settled is in the appendix and nowhere else, and the engine's structured payloads are in
the JSON report.

The words of a report come from the audited repository, through a model, so the tool treats them as untrusted. Free text has every Markdown special character escaped, so that it cannot become a link, an image, a tag or a heading. A path or a command is in a code span, and a quote or an output tail in a fenced block, each with a delimiter longer than any run of backticks inside it. A control character, and a character that reorders or hides text, is written out as `{U+XXXX}`. A `|` cannot add a column to a table.

**Outputs**

`data` holds `markdown` (the path written), `report` (the path as given), `status` (`draft` or `final`), `lines` and `bytes`. Warnings are the validator's, bounded like every list.

**Exit codes**

| Code | When |
|---|---|
| `0` | The Markdown was written. |
| `1` | A bad argument, a report that is missing, not a file or over the size limit, an `--out` that exists or has no folder, a folder inside the target, or a file that could not be written. Nothing is written, and no partial file is left. |
| `2` | The report was read and is not valid: it fails the schema or a rule, or the file is not JSON. `data.errors` lists every error. Nothing is written. |
| `3` | Internal error. |

**Errors**

| Message | Fix |
|---|---|
| `the report is not valid, so it was not rendered: N errors in the S stage` | Run [`validate_report.py`](#validate_reportpy) on the report and fix what it names. A report that `report.py` wrote is valid, so this means it was edited by hand. |
| `<path> already exists, and a tool never replaces a file` | Choose another `--out`. To refresh a golden file on purpose, delete it first and read the diff. |
| `the folder for --out does not exist: <folder>` | Create the folder, or choose one that exists. The tool creates files and never folders. |
| `refusing to write inside the target: <folder>` | Choose a folder outside the audited repository. The tools never write inside it. |
| `cannot write <path>: <reason>` | The system's reason, such as a full disk or a missing permission. No partial file is left. |

---

## facts.py

Describes a repository with counts and names and no verdicts, in a file the audit recipe reads before its assessment
stage. The file holds the inventory, the stack, the instruction files, the components and a size class. The tool
takes them with the engine's own `scan`, `stack`, `components`, `target` and `rules/variants` modules ([ADR
0001](../../audit/docs/architecture/adrs/0001-tools-import-engine.md)). It gives no verdict, and nothing in it says
that a file is good, that a stack is right or that a repository is ready. The source is
[`facts.py`](../../audit/tools/facts.py); the format is [`facts.schema.json`](../../audit/schema/facts.schema.json),
described in [Facts file](../../audit/schema/SCHEMA.md#facts-file).

**Synopsis**

```text
python3 audit/tools/facts.py <target> --out FILE [--repo-label LABEL] [--exclude GLOB]... [--max-files N]
python3 audit/tools/facts.py --describe
```

**Inputs**

| Argument | Meaning |
|---|---|
| `<target>` | The repository to describe. It must exist and be a directory. The tool only reads it. |
| `--out FILE` | The file to create. It must not exist, its folder must, and the folder must be outside the target. The tool never replaces a file. |
| `--repo-label LABEL` | The label in the file: up to 32 of `a` to `z`, `0` to `9`, dot, underscore and hyphen, starting with a letter or digit. Default: derived from the target's directory name, as in [Output files](../../audit/schema/SCHEMA.md#output-files). The audit recipe passes the label `report.py init` chose. |
| `--exclude GLOB` | An extra path pattern to leave out of the inventory, spelled as `engine.py`'s is, so the facts describe the inventory the engine sees. Up to 10 are named in the file; the rest still apply. May be repeated. |
| `--max-files N` | A cap on the files the walk inspects. Default: the engine's own cap. A walk the cap stops is `truncated`, which pushes the size class to `huge` whatever the count. |

**Outputs**

A run writes one file, the one `--out` names, in `facts.schema.json`'s format: `facts_version`, `label`, `git` (`sha`, `dirty`), `inventory`, `stack`, `instruction_files`, `components`, `size` and `caps`, every section required. The file holds no time, no absolute path and no machine or user name, so one repository state gives one file. `data` holds `file` (the path written), `bytes` and `facts_version`. A walk `--max-files` cut short gives a warning, and every count in the file is then a lower bound.

**Exit codes**

| Code | When |
|---|---|
| `0` | The file was written. |
| `1` | A bad argument, a missing or non-directory target, a filesystem root, a bad `--out` or label, or a write the system refused. |
| `3` | The facts do not fit `facts.schema.json`, or are over the 30 KB bound: a bug in this tool. Nothing is written. |

**Errors**

| Message | Fix |
|---|---|
| `target not found: ...`, `target is not a directory: ...`, `refusing to scan a filesystem root` | Point `<target>` at an existing repository directory. |
| `the folder for --out does not exist: ...` | Create the folder, or choose one that exists. |
| `refusing to write inside the target: ...` | Choose a folder outside the audited repository. |
| `<path> already exists, and a tool never replaces a file` | Choose another `--out`. To refresh a golden file on purpose, delete it first and read the diff. |
| `cannot write <path>: <reason>` | The system's reason, such as a full disk or a missing permission. |
| `repo_label ... is not allowed` | Use a label that matches the pattern above. |
| `--max-files must be at least 1, not ...` | Pass a whole number of at least 1. |
| `the facts do not fit facts.schema.json, which is a bug in the tool` | Report it; `data.errors` names each place. Nothing written. |

## recipe_lint.py

Checks the Markdown under `audit/`, `implement/` and `docs/`, so that a recipe does not silently rot:

- every relative link and anchor resolves;
- a `SKILL.md`'s frontmatter is valid;
- each recipe's `SKILL.md` links the shared prompt
  [`audit/prompts/talking-to-the-user.md`](../../audit/prompts/talking-to-the-user.md);
- a `SKILL.md` or a check-family file (`audit/checks/NN-*.md`) stays inside its 500-line budget (R-10);
- every `audit/tools/<name>.py` or `implement/tools/<name>.py` the Markdown names exists and answers `--describe`;
- every check, requirement and playbook ID named is one that `catalogue.json` or `spec/readiness-requirements.md` has;
- every playbook (`implement/playbooks/<name>.md`) has a `## Commits` section between Steps and Continue on error. Its
  table has the header `| # | Commit | Checks | Kind |`, rows numbered from 1, a kind of `hand`, `bulk`, `config`
  or `wiring`, and only checks that its Checks resolved section lists;
- the generated [`tools/CATALOGUE.md`](../../audit/tools/CATALOGUE.md) matches what every tool's own `--describe`
  would produce today.

The link rule also covers the framework pages outside those folders: the root `README.md`, `spec/` and
`greenfield/`. The framework pages under `docs/framework/` are already recipe Markdown. No other rule reads those
pages. The `greenfield/templates/` links are examples relative to the destination, and are skipped. The tool only
reads, apart from running each tool's own `--describe`, which the contract guarantees does no work. It writes
nothing unless `--write-catalogue` is given. The source is [`recipe_lint.py`](../../dev/recipe_lint.py).

**Synopsis**

```text
python3 dev/recipe_lint.py <root>
python3 dev/recipe_lint.py <root> --write-catalogue
```

**Inputs**

| Argument | Meaning |
|---|---|
| `<root>` | The repository that holds `audit/` (and, beside it, `implement/` and `docs/`). It must exist and be a directory. A link may resolve anywhere under it, even outside those folders (a check file citing `docs/framework/phased-approach.md` does); a link that resolves outside `<root>` is an error. |
| `--write-catalogue` | Regenerate `audit/tools/CATALOGUE.md` from every tool's own `--describe` output and exit; none of the other rules run in this mode. |

**Outputs**

Nothing is written by a plain `recipe_lint.py <root>`; a clean run's `data` holds `root` and `files`, the count of Markdown files checked. `--write-catalogue` atomically replaces `audit/tools/CATALOGUE.md` (the second documented exception to "a tool never replaces a file", alongside the draft report; `tools/README.md` rule 7) and its `data` holds `file`, `bytes` and `tools`, the count of tools described.

**Exit codes**

| Code | When |
|---|---|
| `0` | Every file is clean, or (with `--write-catalogue`) the catalogue was written. |
| `1` | A bad argument, or `<root>` has no `audit/` directory. |
| `2` | A link does not resolve, an anchor matches nothing, a `SKILL.md`'s frontmatter is invalid, a file is over its line budget, a named tool is missing or fails `--describe`, a named check, requirement or playbook ID does not exist, a playbook's Commits section is missing or malformed, or `tools/CATALOGUE.md` is missing, stale or could not be generated. `data.errors` lists every one; the markdown rules give `path:line: message`. |

**Errors**

| Message | Fix |
|---|---|
| `<root> has no audit/ directory` | Point `<root>` at the repository root, not at `audit/` itself. |
| `the link '...' does not resolve: no such file or directory` | Fix the path, or remove the link. A placeholder link under `docs/templates/` is exempt. |
| `the link '...' leaves <root>` | A relative link climbed out of the repository; point it at a path inside `<root>`. |
| `the anchor #... in '...' matches no heading` | The target file's heading changed, or the anchor was typed wrong; GitHub's slug is lower case with one hyphen per removed space. |
| `'...': the anchor #... is out of range` | A `#L<n>-L<n>` line-range anchor outgrew the file it points at; update the range. |
| `a SKILL.md must open with '---' frontmatter and a closing '---'` | Add the frontmatter block. |
| `name '...' must be lowercase letters, digits and hyphens, at most 64 characters` | Fix `name` to match the pattern. |
| `name '...' must match its folder, '...'` | Rename `name` or the folder so they agree. |
| `description is N characters; at most 1024 are allowed` | Shorten `description`. |
| `<file> has N lines; the budget is 500` | Split the file, or move content on demand into a file it links to. |
| `the tool audit/tools/<name>.py does not exist` | Fix the name, or write the tool; mark the line `TBD:` if it is only planned. |
| `audit/tools/<name>.py --describe exited N: ...` | `--describe` must not run any work; fix the tool so it only prints its manifest. |
| `audit/tools/<name>.py --describe did not finish within Ns` | The tool hung or is slow; fix it, or raise the budget in `recipe_lint.py`. |
| `audit/tools/<name>.py --describe printed no valid JSON envelope on stdout` | The tool wrote something other than the envelope to stdout. |
| `audit/tools/<name>.py --describe printed ok: False` | `--describe` must always succeed; fix the tool. |
| `the check '...' is not in catalogue.json` | Fix the ID, or add the check to `catalogue.json`. Never checked inside `audit/engine/`, which has its own registry. |
| `the requirement '...' is not in spec/readiness-requirements.md` | Fix the ID, or add the requirement to the spec. |
| `the catalogue names no playbook '...'` | Fix the name, or add it to a check's `playbooks` in `catalogue.json`; the file under `implement/playbooks/` may not exist yet (`schema/SCHEMA.md`, rule 2). |
| `audit/tools/CATALOGUE.md is missing; regenerate it with 'recipe_lint.py <root> --write-catalogue'` | Run `--write-catalogue` and commit the result. |
| `audit/tools/CATALOGUE.md is stale; regenerate it with 'recipe_lint.py <root> --write-catalogue'` | A tool's manifest changed since the file was last generated; run `--write-catalogue` and commit the result. |
| `N tool(s) could not be described` (with `--write-catalogue`) | Fix the tool named in each error so `--describe` succeeds, then try again; nothing is written while any tool fails. |

---

## build_skills.py

Builds the two skill bundles under `dev/dist/skills/` (gitignored), self-contained copies that a harness installs and
runs with no checkout of this repository. The source is [`build_skills.py`](../../dev/build_skills.py). The list of
shipped files is data in [`skill-bundles.json`](../../dev/skill-bundles.json): to ship or drop a file, change that file.
A test fails when a source folder holds a file the manifest neither names nor lists under `excluded`. Each
bundle is replaced whole on every run, so a stale file from an earlier build can never survive. Each has three parts:

- `SKILL.md`: the recipe's own file, with its frontmatter `name` rewritten from the source folder's name to the
  bundle's own name;
- `references/`: read by the model;
- `scripts/`: run by it.

- **`agentic-readiness-audit`**: `references/` holds the check files, the stack profiles and the schema docs. It
  also holds the shared prompt on how to talk to the user and the sections of this page for the tools it carries.
  `scripts/` holds the tools the recipe calls. Beside them are the schema files and the `catalogue.json` they read
  at a fixed path. The engine's `audit` package sits one folder level up, as `engine.py` expects. The bundle
  carries no `audit.pyz`: the release attaches it as a file of its own. Its Markdown files are rewritten the same
  way as the implement bundle's, below.
- **`agentic-readiness-implement`**: `references/` holds the state contract, the tool-choice procedures, the
  playbooks, the kickoff prompt and the shared prompt on how to talk to the user. It also holds the check files,
  the stack profiles, ADR 0003, `spec/command-surface.md` and the spec decisions, the schema docs, and the
  sections of this page for the tools it carries, `engine.py` among them. `scripts/` holds `progress.py`,
  `check_drift.py`, `compare_reports.py`, `check_regressions.py`, `check_gates.py`, `render_template.py`,
  `validate_report.py` and `engine.py` with their private modules, the schema files and `catalogue.json`.
  `scripts/templates/` holds the greenfield templates that a tool fills, such as
  `docs/COMMUNICATION_RULES.md.tmpl`. Each is a byte copy with the suffix `.tmpl` added. Its links are written for
  the target's copy, so the build does not rewrite them.
  The bundle also holds its own copy of the engine's `audit` package in `scripts/engine/audit/`, the same files as
  the audit bundle's. So the implement skill runs alone, with no other skill installed.

  Each bundle carries one copy of each file. The schema files sit in `scripts/schema/` and the schema docs in
  `references/schema/`, which link to them. A schema that no carried tool reads and no carried file links stays
  out, such as `eval-expected.schema.json`. In both bundles, every carried Markdown file is rewritten in three ways:
  - a `python3 audit/tools/<tool>.py` or `python3 implement/tools/<tool>.py` command becomes the path from the
    skill's own folder, `python3 scripts/tools/<tool>.py`, for `engine.py` too;
  - a link to a carried file points at its place in the bundle;
  - any other relative link becomes plain text that names the framework path. No link leaves the bundle.

`make validate-skills` validates what users install: the distribution tree. It runs three steps in order:

1. `python3 dev/build_skills.py --dist dev/dist/skill-dist` builds both bundles into `dev/dist/skills/` and the
   distribution tree into `dev/dist/skill-dist/`.
2. It validates both skills inside the tree, `skills/agentic-readiness-audit` and
   `skills/agentic-readiness-implement`, with [`skills-ref`](https://agentskills.io/specification#validation). The
   tree's skills equal the bundles file for file, so the bundles are not validated a second time.
3. If the `claude` command exists, it runs `claude plugin validate --strict dev/dist/skill-dist` on the tree's
   Claude Code manifests. A failure fails the target. Without `claude`, it prints one line that says the step was
   skipped, and passes. CI and `release.yml` have no `claude`, so there the step always skips.

`skills-ref` is the Agent Skills specification's own reference validator: the PyPI package `skills-ref`, with the
CLI entry point `agentskills`. It is a dev-only tool, run through `uvx` with a pinned version, and never imported
by the tools or the engine. An install smoke-run (S4.5.3) acts on the audit bundle.

`--archive DIR --tag TAG` also zips both bundles into one `DIR/agentic-readiness-skills-<TAG>.zip`, the file that
`release.yml` attaches to a release. The zip holds each bundle's folder at its root. It is byte-reproducible, like
`audit.pyz`:

- the entries are in sorted path order;
- every entry has the timestamp 1980-01-01 00:00:00;
- a file is mode `0644` (`0755` if executable) and a folder is `0755`, whatever the host's umask;
- every file is compressed with Deflate at level 9;
- no entry carries an extra field, an owner or a user ID.

Two builds of the same commit with the same Python and zlib give the same bytes, so the same `SHA256SUMS`.

`--dist DIR` also writes the distribution tree into `DIR`, after the bundles are built, with or without `--archive`.
The tree is the content of the distribution repository `Nistapp/agentic-readiness-skills`, which the release workflow
fills. [`skill_dist.py`](../../dev/skill_dist.py) writes it:

```text
README.md                           the front page: a copy of docs/published-skills/README.md
docs/<page>.md                      a copy of each other page of docs/published-skills/, at the same path
docs/install.md                     generated: the source, what each skill does, the install command per harness
LICENSE                             the bytes of LICENSE-CODE
.claude-plugin/marketplace.json     a marketplace of one plugin, whose source is "./"
.claude-plugin/plugin.json          the plugin manifest; version = the release version; displayName = display_name
plugin.json                         the Agent Plugins 1.0 manifest: GitHub Copilot CLI, Codex, Cursor
gemini-extension.json               the Gemini CLI extension manifest
.cursor-plugin/plugin.json          the Cursor plugin manifest; its logo is assets/icon.png
assets/icon.png                     the plugin icon, the bytes of distribution.icon; Claude Code's icon too
skills/agentic-readiness-audit/     the audit bundle, file for file
skills/agentic-readiness-implement/ the implement bundle, file for file
```

One data file drives every manifest. The `distribution` key of `skill-bundles.json` holds the plugin metadata once:
the plugin and marketplace names, the description, the owner, the licence, the homepage, the keywords, the source
and distribution repositories, and the path of the plugin icon (`dev/distribution/icon.png`,
exported from `icon.svg` beside it, which is not shipped). Each generated file
reads its values there; the version comes from `.release-please-manifest.json`. A missing or wrongly typed value
stops the build. So does an icon that Anthropic's directory would refuse: it must be a square PNG, 512 to 2048
pixels a side, under 2 MiB. So does a plugin name that is not lowercase kebab-case: Cursor requires that form, and
Gemini CLI allows only letters, digits and dashes. Each generated manifest is an adapter in `skill_dist.ADAPTERS`:
its path in the tree and a function that returns its text. To serve one more harness, add one function and one
entry.

The pages come from `docs/published-skills/`, which has the layout of the tree. The build stops when the folder holds no
`README.md`, a file other than `README.md` and `docs/**/*.md`, or a page named `docs/install.md`. It also stops when a
relative link leads to no published page.

`DIR` is replaced whole, so no stale file survives. An existing `DIR` must be empty or an earlier tree, one that
holds `.claude-plugin/plugin.json`; any other folder is refused, so a mistyped path cannot wipe other work. Two
builds of the same commit give the same bytes: no time, user or absolute path of the host reaches a file. A copied
file keeps the bundle file's mode, and a generated file is `0644`. The tree holds no `.claude/skills/` folder, so it
never carries the source repository's pointer skills.

**Synopsis**

```text
python3 dev/build_skills.py [--out-dir DIR] [--archive DIR --tag TAG] [--dist DIR]
```

**Inputs**

| Argument | Meaning |
|---|---|
| `--out-dir` | Where to build `skills/` itself (default: `dev/dist/skills`). The bundles always land at `<out-dir>/agentic-readiness-audit/` and `<out-dir>/agentic-readiness-implement/`. |
| `--archive` | Also zip both bundles into one file in this folder. Needs `--tag`. |
| `--tag` | The release tag in the zip name, for example `v0.4.0`: `agentic-readiness-skills-v0.4.0.zip`. Needs `--archive`. Letters, digits, `.`, `_` and `-` only. |
| `--dist` | Also write the distribution tree into this folder, replacing it whole. It may not hold this repository or a bundle, lie inside a bundle, or be a file. An existing folder must be empty or an earlier tree, one that holds `.claude-plugin/plugin.json`. |

**Outputs**

`data.bundles` lists both bundles, each with `name`, `bundle` (its path) and `files` (how many files it has).
With `--archive`, `data.archive` is the path of the one zip that holds both.
`data.bundle` and `data.files` repeat the audit bundle's path and count.
With `--dist`, `data.dist` holds `path` (the tree's folder) and `files` (how many files the tree has).

**Exit codes**

| Code | When |
|---|---|
| `0` | The bundle was built. |
| `1` | A source file lacks the frontmatter `name` line or a Tools CLI section the builder rewrites, or its frontmatter already has a `metadata` key. Or `--archive` and `--tag` were not given together, or the tag is not a plain file-name part. Or the `--dist` folder holds this repository or a bundle, lies inside a bundle, or is a file. Or it is not empty and holds no `.claude-plugin/plugin.json`. |

## publish_dist.py

Publishes the distribution tree that `build_skills.py --dist` writes to the distribution repository
`Nistapp/agentic-readiness-skills`: one commit and one annotated tag per release. The `publish` job
of `release.yml` runs it
([Set up the distribution repository](../../RELEASE_PROCESS.md#set-up-the-distribution-repository-one-time-the-maintainer)).
The source is [`publish_dist.py`](../../dev/publish_dist.py). It is a dev tool. Unlike the skill tools, it uses the
network, and its `--describe` says `"network": true`.

It does these steps in order:

1. It checks the inputs. The tree must hold `skills/` and `.claude-plugin/plugin.json`. The tag must have the form
   `vX.Y.Z`, and the `version` in `plugin.json` must equal the tag without the `v`. So a tree is never published
   under another tag.
2. It clones the remote into a temporary folder. An empty remote, with no commit yet, is valid: the branch starts
   there.
3. If the tag already exists on the remote, it compares the tag's git tree with the new tree, modes included. The
   same tree: it prints that the tag is already published and exits 0 with `published` false. Another tree: it
   exits 2 and changes nothing. A published tag never moves.
4. Otherwise it replaces the whole content of the branch with the tree. A file that the new tree lacks disappears.
   A file keeps its executable bit. No ignore file drops a file of the tree (`git add --all --force`). It refuses a
   symlink, a special file or a `.git` entry in the tree.
5. It commits, also when nothing changed, so every tag has its own commit. The subject is `release: <tag>`. The
   body names the source repository (`distribution.source_repository` in `skill-bundles.json`), the tag and
   `--source-commit`. It also says how to rebuild the tree: `python3 dev/build_skills.py --dist DIR` at that tag.
6. It makes the annotated tag and pushes the branch and the tag in one `git push --atomic`. With `--dry-run` it
   does everything except the push.

It runs `git` with argument lists, never through a shell. The author, committer and tagger are
`github-actions[bot]`, set in the environment of each git call, so the tool needs no git config and works with an
empty `HOME`. No hook and no signing setting of the host applies. The tool reads no secret: the workflow gives git
the release app's token as an HTTP header, through git's configuration environment (`GIT_CONFIG_COUNT`). It never
prints the remote's address or an environment value; a git error is shown with the remote replaced by `<remote>`.

### Synopsis

```text
python3 dev/publish_dist.py --tree DIR --tag TAG --source-commit SHA [--remote URL] [--branch main] [--dry-run]
```

### Inputs

| Argument | Meaning |
|---|---|
| `--tree` | The distribution tree, as `build_skills.py --dist DIR` writes it. |
| `--tag` | The release tag, `vX.Y.Z`. It must match the tree's version. |
| `--source-commit` | The commit of this repository that the tree was built from, in lowercase hexadecimal. The workflow passes `$GITHUB_SHA`. |
| `--remote` | The git remote (default: `https://github.com/<distribution.repository>.git`, from `skill-bundles.json`, so the repository name is written once). The tests pass a local bare repository. |
| `--branch` | The branch to publish to (default: `main`). |
| `--dry-run` | Do everything except the push: clone, compare, commit and tag in the temporary folder only. |

### Outputs

`data.published` is true only when the push happened: false for a dry run and for a tag that is already published.
`data.commit` is the release commit (for an already published tag, the tag's commit). `data.tag`, `data.branch` and
`data.dry_run` repeat the inputs. `data.files` is how many files the tree has.

### Exit codes

| Code | When |
|---|---|
| `0` | The tree was published, the tag was already published with the same tree, or a dry run passed. |
| `1` | A bad argument: no `skills/` or `.claude-plugin/plugin.json` in the tree, a tag not of the form `vX.Y.Z`, a malformed commit or branch name. Or a git command failed: the remote cannot be reached, is not a repository, or refuses the push. |
| `2` | The tree's version does not match the tag. Or the tag is already published with another tree; `data.errors` lists the changed paths. Or the tree holds a symlink, a special file or a `.git` entry. |

## progress.py

`progress.py` and `check_drift.py` import their sibling modules (`_common`, `validate_report`, `_jsonschema_subset`),
so run them as `python3 audit/tools/<tool>.py`, **without** `python3 -I` (isolated mode drops the script's
folder from the import path and the import of `_common` fails).

Creates the implement recipe's state for a target from a final audit report. It records the SHA-256 of the report
file in `source_reports[].sha256`. It summarises the state, renders its Markdown view, and applies the validated
changes to it: status transitions, skip and defer, preferences and theme progress. It also records the baseline
items. It writes only in the **workspace**: the folder of the report given to `init`, which must be outside the
target. It writes nothing inside
the target ([ADR 0004](../../implement/docs/architecture/adrs/0004-implement-state-lives-in-the-audit-workspace.md)).
`adopt` moves a state that an earlier release kept in the target into a workspace. The source is
[`progress.py`](../../implement/tools/progress.py); the format is
[`readiness-state.schema.json`](../../audit/schema/readiness-state.schema.json), described in [Readiness
state](../../audit/schema/SCHEMA.md#readiness-state); the rules are the [state contract](../../implement/state.md).

**Synopsis**

```text
python3 implement/tools/progress.py init --report REPORT --target REPO [--default-branch BRANCH] [--phase PHASE] [--date YYYY-MM-DD] [--framework-rev SHA]
python3 implement/tools/progress.py adopt --target REPO --workspace DIR --phase PHASE [--label LABEL] [--date YYYY-MM-DD]
python3 implement/tools/progress.py show --workspace DIR [--label LABEL] [--json]
python3 implement/tools/progress.py render --workspace DIR [--label LABEL]
python3 implement/tools/progress.py set-status FINDING|baseline.KEY STATUS --workspace DIR --phase PHASE [--commit SHA] [--verification-command CMD --verification-result TEXT] [--debt what=TEXT,count=N[,baseline=FILE]] [--clear-debt] [--reason TEXT] [--note TEXT] [--by owner|agent] [--date YYYY-MM-DD] [--label LABEL] [--render]
python3 implement/tools/progress.py skip|defer FINDING --reason TEXT --by owner --workspace DIR --phase PHASE [--render]
python3 implement/tools/progress.py unskip|undefer FINDING --by owner --workspace DIR --phase PHASE [--reason TEXT] [--render]
python3 implement/tools/progress.py pref set KEY VALUE --reason TEXT --by owner --workspace DIR --phase PHASE [--render]
python3 implement/tools/progress.py pref set baseline.KEY apply|skip --reason TEXT --by owner --workspace DIR --phase PHASE [--render]
python3 implement/tools/progress.py pref unset KEY --reason TEXT --by owner --workspace DIR --phase PHASE [--render]
python3 implement/tools/progress.py theme THEME --status branch_open|pr_open|merged [--branch B] [--pr N] [--merged-sha SHA] --workspace DIR --phase PHASE [--render]
python3 implement/tools/progress.py accept-lost THEME --reason TEXT --by owner --workspace DIR --phase PHASE [--render]
python3 implement/tools/progress.py record-refs --target REPO --workspace DIR --phase PHASE [--label LABEL] [--render]
python3 implement/tools/progress.py verify-refs --target REPO --workspace DIR [--label LABEL]
python3 implement/tools/progress.py accept-ref REF --target REPO --reason TEXT --by owner --workspace DIR --phase PHASE [--render]
python3 implement/tools/progress.py --describe
```

**Inputs**

| Argument | Meaning |
|---|---|
| `--report` | `init`: the final audit report (JSON). Its folder becomes the workspace, so it must be outside the target, and `validate_report.py` must accept it. |
| `--target` | `init`: the audited repository. `adopt`: the checkout whose `docs/agentic-readiness/` holds a state an earlier release wrote; read only. `record-refs`, `verify-refs` and `accept-ref`: the repository whose refs are read, with read-only git. No other command takes it. |
| `--workspace` | Every command but `init`: the folder that holds the state, `<label>-agentic-readiness-state.json`, and its view `<label>-agentic-readiness-STATE.md`. It must be outside the target. `adopt` creates it when it is missing. |
| `--default-branch` | `init`: the branch the theme PRs go into. Default: the report's `provenance.target.branch`, else `main`. |
| `--phase` | `init`: the step recorded in the first log entry. Default: `init`. `adopt` requires it. |
| `--date` | `init`, `adopt` and every write: the date recorded on the items and the log, `YYYY-MM-DD`. Default: today, UTC. |
| `--framework-rev` | `init`: the framework commit to record, cut to 12 digits. Default: the framework checkout's `HEAD`, or null outside one. |
| `--label` | Every command but `init`: which state to use when the folder holds more than one. For `adopt`, the folder is the target's `docs/agentic-readiness/`. |
| `FINDING STATUS` | `set-status`: the item and the status to move it to. The move must be in the state diagram of the [state contract](../../implement/state.md#item-statuses). `skipped`, `deferred` and the moves back out of them have their own commands. `baseline.KEY` names a [baseline item](../../implement/state.md#baseline-items) in place of a finding. Its `done` needs the result of its own verification command; `--verification-result` alone records that command. The owner skips it or brings it back with its preference, never with `skip` or `unskip`. |
| `--commit` | `set-status`: a commit SHA to add to the item (repeatable), 7 to 40 digits, stored cut to 12. |
| `--verification-command`, `--verification-result` | `set-status`: the verification and what it gave; given together. `done` needs one. |
| `--debt`, `--clear-debt` | `set-status`: record debt (repeatable; same `what` replaces) or drop it. `partial` needs debt; `done` needs none. |
| `--reason` | The reason. Required by `failed`, `blocked`, `skip`, `defer`, `pref`, `accept-lost` and `accept-ref`. |
| `KEY VALUE` | `pref set`: a lower-case key (letters, digits, dot, underscore, hyphen; at most 64) and its value. The value `none` records that the owner was asked and has no preference. `baseline.KEY` answers a practice of the baseline list (`implement/baseline.json`, [ADR 0009](../../implement/docs/architecture/adrs/0009-baseline-practices.md)) with `apply` or `skip`; the tool refuses a key that is not on the list. `apply` queues a baseline item and `skip` records it as skipped, with the reason. `pref unset` drops an item that is `queued` or `skipped`; once its work has started, the answer stays. `baseline.form` and `baseline.exception.<what>` stay ordinary preferences. |
| `--note` | `set-status`: text appended to the item's notes. When the item already has the given status, this is the only effect (the note and any `--commit` are added and the log says "note added"); without `--note` that case is refused. |
| `--by` | Who decided, `owner` or `agent` (default `agent`). `skip`, `unskip`, `defer`, `undefer`, `pref`, `accept-lost` and `accept-ref` refuse anything but `owner`: the agent relays the owner's answer; the tool cannot see who is typing. |
| `--phase` | Every write: the step recorded in the log entry and on the item or preference. |
| `--render` | Every write: also replace the Markdown view. Without it the tool warns that the view is out of date. |
| `--status`, `--branch`, `--pr`, `--merged-sha` | `theme`: the theme's new status (it only moves forward) and the data that status needs: a branch, then a PR, then the merge SHA (stored cut to 12 digits). |
| `THEME` | `accept-lost`: the theme whose latest `lost` verdict the owner accepts, `T1` to `T8`. |
| `REF` | `accept-ref`: the full ref name `verify-refs` printed, for example `refs/heads/main`. |
| `--json` | `show`: print the state itself instead of the summary. Long lists are cut to fit the output and `truncated` is set; the log keeps its newest entries. |

**Outputs**

`init` writes the JSON and the Markdown beside the report. Its `data` holds their paths, the label, the item count,
the count per status and the `not_queued` count, with `versions` as [`check_drift.py`](#check_driftpy) gives it.
`show` puts the summary in `data`:

- the counts per status and per theme (`items`, and `open`: neither `done` nor `skipped`);
- the skipped finding ids, and the number of preferences, debt entries and log entries;
- `baseline`: the number of baseline items, their count per status, the skipped ones, and `unanswered`, the keys
  `baseline.<key>` of the practices on the list that the owner has not answered yet;
- `versions`: the framework that created the state (`created`), the one that last wrote it (`last`) and these
  tools (`tools`);
- `next`: where a session goes on, worked out from the state alone. `stage` and `step` name a step of
  [`implement/SKILL.md`](../../implement/SKILL.md), and `text` says it in one sentence. `theme` is the theme the
  step works on, or `null`. `check_first` lists the themes shown as `branch_open` or `pr_open`; Stage 2, step 1
  checks each for a merge. The first rule that holds decides:

  | The state | `stage`, `step` |
  |---|---|
  | An item is `in_progress` (the lowest finding id is named, then a baseline item) | 3, 4: resume it on its theme's branch |
  | No theme has started and no `ci.pr_by_agent` preference is recorded | 1, 1: triage |
  | No theme has started and a practice of the baseline list has no answer | 1, 1: triage the baseline block |
  | A `branch_open` theme has `queued` items of its own | 3, 4: go on with them |
  | A theme is `branch_open` or `pr_open` | 2, 1: check whether it merged; `theme` is the theme after that |
  | The rule below picks a theme | 2, 2: plan it |
  | Anything else | 5, 1: close out, naming any `queued` item no theme works |

  The next theme is the first `not_started` theme, from T1 to T8, with `queued` items for its own playbooks.
  The themes before it in the recipe's Themes diagram, directly or through another, must each be `merged`. A
  `not_started` one with no item `queued` or `in_progress` counts too. A theme shown as `branch_open` or
  `pr_open` holds back the themes after it. Some items are worked by a playbook of another theme. Today T1 works
  "`EXEC-03` Non-interactive setup path" and "`TST-01` Test verb exists, suite non-empty". T7 works "`EXEC-06`
  Documented commands resolve". Such an item counts for neither test, and is resumed in that playbook's theme. The
  list comes from the catalogue's `playbooks` and `THEMES` in `progress.py`. A playbook belongs to the theme that
  owns most of its checks. A baseline item counts in the theme of its playbook, like an item of that theme.

`adopt` writes both state files into the workspace, and copies each source report and the `.md` beside it there.
It rewrites each `source_reports[].path` to the file name and appends the log entry `State adopted from <path>.`
Its `data` holds `state`, `markdown`, `label`, `adopted_from`, `copied` and `may_remove`. `may_remove` lists the
in-repo files the owner may now remove: the state folder, the report folder and an `AGENTS.md` that names the
state folder. `adopt` writes and deletes nothing in the target.

`show --json` puts the state under `data.state`, with the same `versions` and `next`. `render` writes the Markdown
and puts its path and size in `data`. Every other command checks the changed state whole and appends one log entry. It appends
two when the framework changed since the last write (see `last_framework`). Then it replaces the JSON and puts the
path and the count per status in `data`. A refused command changes nothing, and a refused move says which states
the item may go to. The Markdown view keeps prose lines under 110 columns, so it passes MD013: the item details, and
the full text of a cut preference cell. A preference's value or reason longer than 100 characters is cut in its
table row, and given in full in a list below the table. Each write is atomic. A temporary file that a killed write
left behind is removed, with a warning.

**A lost pass stops the theme**
([ADR 0005](../../implement/docs/architecture/adrs/0005-a-lost-pass-stops-the-theme.md)).
`check_regressions.py --workspace DIR --theme THEME` writes the theme's verdict,
`<label>-regressions-<theme>.json`, beside the state. While that verdict reads `lost`, two commands are refused
(exit 1): `set-status FINDING done` for an item of that theme, and `theme THEME --status merged`. The owner's
acceptance lifts the refusal: `accept-lost THEME --reason TEXT --by owner` appends the log entry
`theme Tn lost verdict <sha> accepted by owner (<checks>): <reason>`. `<sha>` is the first 12 digits of the
verdict file's SHA-256, so a new `lost` verdict needs a new acceptance. A `clean` verdict passes. So does a theme
with no verdict file: a run that took no base report, or older tools, wrote none. `progress.py` reads the verdict
and never writes it.

**The target's history is guarded**
([ADR 0007](../../implement/docs/architecture/adrs/0007-recorded-ref-tips-guard-the-target-history.md)).
`init` and `adopt` record the target's ref tips in `<label>-ref-tips.json` beside the state, and give its path in
`data.ref_tips`. They read `git for-each-ref` over `refs/heads`, `refs/tags` and `refs/remotes/origin`, leave out a
symbolic ref such as `origin/HEAD`, and keep 12 digits of each tip. A target that is not the top folder of a git
work tree gets no record: `data.ref_tips` is null and a warning says so. `record-refs` records the tips for a state
that has none, and logs `ref tips recorded for N refs of the target`. No command replaces a record.

`verify-refs` runs at each theme close and writes nothing. It exits 2 when a recorded ref lost history, with one
line per ref in `data.errors` and on stderr:

- `<ref> is gone; it pointed at <tip>`: a deleted branch or tag, or a pruned `origin/*` branch;
- `<ref> no longer contains its recorded tip <tip>; it is now <tip>: ...`: a rebase, an amend, a reset or a forced
  push of a branch (`git merge-base --is-ancestor` fails);
- `<ref> pointed at <tip> and now points at <tip>`: a tag that moved, even forward.

A branch that moved forward passes, and so does a ref the run created, since it was never recorded. Exit 0 gives
`data.status` `clean`, `data.checked` (the recorded refs) and `data.new` (the refs not recorded). With no record,
`verify-refs` exits 1: the history check did not run.

`accept-ref REF --reason TEXT --by owner` takes the ref's current tip as its recorded tip, or drops a ref that is
gone. It appends the log entry `ref <ref> <gone|rewritten|moved> accepted by owner (recorded <tip>, now <tip>):
<reason>`. A later rewrite of the same ref is reported again. It refuses a ref that is not recorded, and one that
still holds its recorded tip.

The check sees refs only. It does not see an `rm -rf` of untracked data, a `git stash drop`, a `docker` stack wipe,
or a remote that was not fetched. It cannot tell a command the person asked for from one they did not; the owner
says so with `accept-ref`.

**Exit codes**

| Code | When |
|---|---|
| `0` | Done. |
| `1` | A bad argument, a missing report or target, a workspace inside the target, a missing workspace, an existing state or ref record for `init` or `adopt`, no state for `show` or `render`, a state file that is a symlink, or, for `adopt`, a listed report missing from the target. For `verify-refs`, `record-refs` and `accept-ref`: no ref record (the history check did not run), an existing one for `record-refs`, or a target that is not the top folder of a git work tree. |
| `2` | The report is invalid, not final, from a newer framework release, or has a finding on a check with no theme; or the state fails the schema or its rules; or, for `adopt`, a report no longer matches its recorded SHA-256; or a theme's verdict file is not one `check_regressions.py` wrote; or the ref record is not one `progress.py` wrote; or, for `verify-refs`, a recorded ref lost history. `data.errors` lists what to fix. |
| `3` | Internal error, including a write the system refused. The old file is left whole. |

**Errors**

| Message | Fix |
|---|---|
| `the report is a draft, not final` | Finalise it with `report.py finalise` and pass the final report. |
| `the report was made by framework vX; these tools are vY. Update the framework ...` | The report is newer than these tools. Install release vX or later of both skills, or run a new audit with vY. |
| `the report's folder is inside the target, and the state is written beside the report: ...` | Keep the report in the audit's output folder, outside the target, and pass that path to `--report`. |
| `a state already exists: ...; init never replaces one` | Use `show`, `render` and the transition commands. |
| `the workspace is inside the target: ...` | `adopt`: pick a folder outside the repository, for example the audit run's output folder. |
| `the workspace already holds a state for L: ...; adopt never replaces one` | Resume from that workspace with `show --workspace`, or adopt into another folder. |
| `the report was edited after init: ... no longer matches the SHA-256 the state recorded` | Restore the report the state was made from (`git log -- <report>`), then run `adopt` again. |
| `the state lists a report that is not in the target: ...` | Adopt from a checkout of the branch that holds the report. |
| `workspace not found: ...` | Pass the folder that holds the final report and its state. |
| `F-nnn is done and done is final` | A regression is a new finding in the next audit. |
| `F-nnn is skipped and only the owner can bring it back` | Ask the owner, then `unskip --by owner`. |
| `F-nnn is queued and must be in_progress before it can be ...` | Move it to `in_progress` first. |
| `F-nnn: ... has its own command` | Use `skip`, `defer`, `unskip` or `undefer` with `--by owner`. |
| `... is an owner decision` | Ask the owner and pass `--by owner`. |
| `F-nnn cannot be done without a verification` / `... still has N debt entries` / `... cannot be partial without debt` | Give the verification, use `partial`, or record the debt. |
| `theme Tn is ... and a theme only moves forward` | Themes go `not_started`, `branch_open`, `pr_open`, `merged`. |
| `... is refused: theme Tn lost a pass (...) and the owner has not decided` | Ask the owner: fix it and compare again, accept it with `accept-lost Tn --reason TEXT --by owner`, or stop the theme. |
| `theme Tn has no verdict to accept` / `... there is no lost pass to accept` | Nothing waits for the owner; go on. |
| `<label>-regressions-Tn.json is not a check_regressions.py verdict for theme Tn` | The file was edited by hand. Run `check_regressions.py` again with `--workspace` and `--theme`. |
| `N recorded refs lost history since <date>: ...` | Stop and ask the owner: restore the ref, accept it with `accept-ref REF --reason TEXT --by owner`, or stop the theme. |
| `no ref tips are recorded for L in ..., so the history check did not run` | Say so. Record them now with `record-refs`; refs are checked from then on. |
| `a ref record already exists: ...; it is never replaced` | Use `verify-refs`. To start a new run, move it aside with the old state files. |
| `REF is not a recorded ref; ...` / `REF still holds its recorded tip ...` | Nothing waits for the owner; go on. |
| `the target is not the top folder of a git work tree: ...` | Pass the repository's root folder to `--target`. |
| `the report has findings on checks with no theme: ...` | Add the checks to `THEMES` in `progress.py`. |
| `baseline.KEY is not on the baseline list` / `baseline.KEY takes apply or skip, not ...` | Answer a practice the list holds; the hint names each key. |
| `no baseline item for baseline.KEY` | The owner answers the practice first: `pref set baseline.KEY apply --by owner`. |
| `baseline.KEY is verified by its own command, not ...` | Run the item's own command and give its result with `--verification-result`. |
| `baseline.KEY is ...: its work has started, so the owner's answer stays` | Finish the item, or end it `failed` or `blocked` with a reason. |
| `... takes a finding; the owner answers the baseline item ... with its preference` | Use `pref set baseline.KEY skip` or `apply` with `--by owner`. |
| `no state in ...` | Run `init` first. |
| `N states in ...; pick one with --label` | Pass `--label`. |
| `the state is not valid: N errors` | Fix each entry in `data.errors`; `schema:` errors come from the schema, `rule:` errors from the rules of the [state contract](../../implement/state.md). |
| `refusing a state file that is a symlink` | Replace the link with the real file. |

## check_drift.py

Tells which audit findings the target has moved under since the audit. It reads the report's
`provenance.target.git_sha`, compares it with `HEAD` of the target using read-only git, and lists the paths that
changed and the findings whose cited `file` evidence or `remediation.touches` intersect them. A changed path
matches a cited path when they are equal or the changed path is below a cited directory. It judges nothing: a
listed finding is one to re-check before acting on the report's text. It writes nothing. The source is
[`check_drift.py`](../../implement/tools/check_drift.py).

**Synopsis**

```text
python3 implement/tools/check_drift.py REPORT REPO [--json]
python3 implement/tools/check_drift.py --describe
```

`--json` is accepted for symmetry; the output is always the JSON envelope.

**Output**

`data.status` is one of:

| Status | Meaning |
|---|---|
| `current` | `HEAD` is the audited commit. |
| `drifted` | `HEAD` differs. `changed_count`, `changed_paths` and `findings` (each with `id`, `check`, `changed_paths`) are set, and `drifted` is `true`. |
| `sha_missing` | The audited commit is not in the target's history (rewritten or not fetched). Nothing is compared; a warning says to re-check every finding. |
| `no_sha` | The report recorded no `git_sha`. A warning says to re-check every finding. |

`audited_sha` and `head_sha` are always present. `audited_sha` is the id as the report records it, usually 12
digits; `head_sha` is the full id. The status compares the full id the short one resolves to. Two more fields never
change the status or the exit code:

- `dirty` is `true` when the target's working tree has uncommitted or untracked changes (`git status --porcelain` is
  not empty), `false` when it is clean, `null` when git could not say. A warning and a line in the text output say so
  when it is `true`, so the recipe does not ask the agent to run `git status` by hand.
- `report_changed` compares the report file's SHA-256 with `source_reports[].sha256` in the state beside the
  report, in the workspace (`progress.py init` records it). `true` means the report was edited since the state was
  created: a warning says not to trust its text until the owner confirms the change. `false` means it matches.
  `null` means there is nothing to compare: the report's folder holds no state, or the state does not list this
  report.

- `versions` compares the framework release and commit that made the report with these tools'. It holds
  `report` and `tools`, each with `release` and `revision` (12 digits, or `null` outside a checkout), and
  `relation`: `same`, `older` or `newer`. `older` gives a warning that verdicts can differ between releases, and a
  note in the text output. With the same release at two known commits, a warning names both. A `newer` report stops
  the tool with exit 2: these tools may not know its checks.

When the audited commit is not an ancestor of `HEAD`, the diff is
between the two trees and a warning says so. Long lists are bounded: `changed_paths_omitted` and
`findings_omitted` count what was left out, and `truncated` is `true`.

**Exit codes**

| Code | When |
|---|---|
| `0` | Done, whatever the status. Read `data.status`. |
| `1` | A bad argument, a missing report or target, or a target that is not a git repository. |
| `2` | The report is not valid, or it comes from a newer framework release than these tools; `data.error` says what to do. |
| `3` | Internal error. |

## compare_reports.py

Compares two audit reports of one repository, normally the report the implementation started from and the
re-audit after it. It writes nothing. Both reports must validate (exit 2 otherwise). The source is
[`compare_reports.py`](../../implement/tools/compare_reports.py).

**Synopsis**

```text
python3 implement/tools/compare_reports.py BEFORE AFTER [--state STATE] [--json]
python3 implement/tools/compare_reports.py --describe
```

**How it compares**

- A check is matched by id. `improved` and `regressed` follow FAIL < PARTIAL < PASS. A move to or from `UNKNOWN`
  or `NOT_APPLICABLE` is `changed`, because no order exists. A check in one report only is `added` or `removed`.
- A finding is matched by its `key`. A key only in `BEFORE` is `closed`, only in `AFTER` is `new`, in both is
  `moved` when the severity differs and `unchanged` otherwise. Findings with disposition `rejected` were never
  confirmed gaps and are left out on both sides; their number is `summary.rejected_ignored`.
- With `--state`, every move gets a `label`. The state's items name findings of the `BEFORE` report; an item whose
  check disagrees with that report is ignored with a warning. A closed finding, or an improved check, is
  `explained:done` or `explained:partial` when an item reached that status. Everything else is `unexplained`
  (a closed finding adds the item's status, for example `unexplained:in_progress`, or none when no item exists).
  A regression and a new finding are always `unexplained`. Without `--state` the label is `-`.
- A real run to read: the [worked example](../../audit/schema/examples/server-worked-example/README.md) holds a
  comparison this tool wrote for the Server (draft, annotated by hand).
- It does not know which audit-engine defects distorted a verdict. The caller annotates a result that an open
  `audit-engine` issue explains.

**Output**

By default `data` holds `summary` and `markdown`. The Markdown is the deterministic report: summary lines, checks
that moved, findings that moved, and findings still open. With `--json` it holds `summary`, `checks` and `findings`
as rows instead. `summary` has the two reports' file names, commits and scores, the counts per move, `rejected_ignored`,
and `unexplained`. `before` and `after` also hold each report's `framework` (`release`, `revision`) and
`catalogue_version`. A warning is raised when the reports name different repositories. `version_warnings` holds one
when they come from different releases, from the same release at two commits, or from different catalogues: a
verdict can move for that reason alone. Each is also a warning and a line in the Markdown. Long lists are bounded:
`truncated` is `true`, and the Markdown (or `data.omitted`) says how many rows were left out.

**Exit codes**

| Code | When |
|---|---|
| `0` | Done. A comparison with moves is not an error. |
| `1` | A bad argument, or a missing report or state file. |
| `2` | A report or the state is not valid; `data.errors` lists what to fix. |
| `3` | Internal error. |

## check_regressions.py

Compares two engine reports of one theme worktree. The base report is taken before the theme's first change, the
close report at theme close. It names each check that was `PASS` at the base and is not at close, so the
implement recipe can stop the theme and ask the owner. It writes nothing, unless `--workspace` is given (see
[The verdict file](#the-verdict-file)). Both files are the engine's own JSON reports from `engine.py`, not audit
reports. The source is
[`check_regressions.py`](../../implement/tools/check_regressions.py).

### Synopsis

```text
python3 implement/tools/check_regressions.py BASE CLOSE [--changed-from WORKTREE [--base SHA] [--base-target DIR]] [--workspace DIR --theme THEME [--label LABEL]]
python3 implement/tools/check_regressions.py --describe
```

### How it compares

Checks are matched by id. A check in the report's `not_applicable` list has the verdict `NOT_APPLICABLE`. Each check
gets one class:

| Class | When | Effect |
|---|---|---|
| `lost_pass` | `PASS` at the base, anything else at close, or missing at close | Stops the theme |
| `regressed` | `PARTIAL` at the base, `FAIL` at close | Stops the theme |
| `improved` | A move up along FAIL < PARTIAL < PASS | Reported |
| `changed` | Any other verdict move, for example `UNKNOWN` to `FAIL` | Reported |
| `added`, `removed` | The check is missing at the base, or missing at close and was not `PASS` | Reported |
| `evidence` | The same verdict, but the evidence differs | Reported |
| `unchanged` | The same verdict and the same evidence | Counted only |

The evidence of a check is its `summary`, its `data` payload and its findings. A changed part is named `summary`,
`data.<key>` (`data` when the payload is not an object), or `finding <id> added`, `removed` or `changed`. The
comparison is the one `dev/docindex/evidence.py` makes; a parity test in `dev/tests/` holds the two in step.

### Read attribution

`--changed-from` names the theme worktree, which must be the reports' target. The tool lists the paths changed
since `--base` with read-only git. The default base is the base report's `git_sha`. The list holds the tracked
changes up to the working tree, and the untracked files that git does not ignore. Each listed row then gets
`reads_hit`: the places of the check's read declaration that a changed path meets. The declarations come from the
engine's `audit.rules.reads`, which the tool loads through `engine.py`. A place read by an upstream step carries
`via`. A row with no hit has `unattributed: true`. That is reported, never a stop: it may show a gap in the
declarations. `declared` is `false` for a check with no declaration. `named_by_text` is `true` when the check also
reads paths that the target's own text names.

`--base-target DIR` (with `--changed-from`) accepts a base report taken on another checkout of the theme's base
commit. The implement recipe makes one, a temporary detached worktree, when a resumed theme has no base report
([Resume without a base report](../../implement/theme-checks.md#resume-without-a-base-report)). The base report's
target must then be `DIR`, and the folder may be gone. The base report must record its commit, and the changed
paths are listed from it; a `--base` that names another commit is a usage error.

A place matches a changed path as the consistency map's schema states its scope:

| Scope | Matches |
|---|---|
| `root` | The exact path from the root; a wildcard stays inside one folder |
| `any-depth` | The base name, in any folder |
| `repository-level` | The base name at the root, or directly in `.github/`, `.gitlab/` or `docs/` |
| `glob` | A glob from the root: `*`, `?` and `[...]` stay inside one folder; `**` matches any number of folders, none included |

So `docs/**/*.md` matches `docs/a.md`. A place with case `fold` is matched in lower case.

### The verdict file

`--workspace DIR --theme THEME` (always together) also writes the verdict to `<label>-regressions-<theme>.json` in
`DIR`. `DIR` is the implement workspace: the folder that holds the state `progress.py` keeps
([ADR 0004](../../implement/docs/architecture/adrs/0004-implement-state-lives-in-the-audit-workspace.md)). It
must hold that state, and lie outside the reports' target. `--label` picks the state when `DIR` holds more than one.
The file holds `tool`, `theme`, `status`, `base`, `close`, `counts` and every row of `stops`, unbounded. It replaces
the theme's earlier verdict atomically, and `data.verdict` gives its path. A refused pair (exit 2) writes nothing
and leaves the earlier verdict. [`progress.py`](#progresspy) reads the file: it refuses `done` and `merged` for the
theme while the verdict reads `lost` and the owner has not accepted it.

### Output

`data.status` is `lost` when at least one check is `lost_pass` or `regressed`, and `clean` otherwise. `data.base`
and `data.close` hold each report's file name, commit, dirty flag, scan time and engine version. `data.counts` has
one count per class. `data.stops`, `data.moves` and `data.evidence_changes` list the rows; each row has `check`,
`class`, `base`, `close` and `evidence`. With `--changed-from`, `data.changes` holds `base_sha`, `changed_count`,
`changed_paths` and the number of `unattributed` rows. A warning is raised when the engine versions differ, when the
close report was taken on a dirty tree, and when a row is unattributed. A warning is also raised when this engine's
ruleset hash is not the reports' hash. Long lists are bounded: `data.omitted` counts what was left out, and
`truncated` is `true`.

### Exit codes

| Code | When |
|---|---|
| `0` | Done, whatever the status. Read `data.status`. |
| `1` | A bad argument or a missing file. With `--workspace`: no `--theme`, a missing workspace, a workspace with no state, or a workspace inside the target. With `--changed-from`: a worktree that is not the reports' target, a close report whose target is a label (the engine's `--target-label`) and not a path, a base commit not in its history, or git that cannot list the changes. With `--base-target`: no `--changed-from`, a base report with no commit, or a `--base` that is not that commit. |
| `2` | Refused. A file is not an engine report, or the two reports differ in ruleset hash, target, phase, user-config setting, probes or allowed probe verbs. With `--base-target`, the base report's target must be `DIR` instead. The close report may also be no newer than the base. `data.errors` has one line per reason. |
| `3` | Internal error. |

## check_gates.py

Reads the diff of a theme branch and names each weakened gate and each dependency the owner did not approve. It
checks two hard rules of the implement recipe at theme close. One is "Never weaken a gate" (boundary B-03). The
other is "Never install a dependency the owner did not approve" (boundary B-11). It reads the worktree with
read-only git and writes nothing. The source is [`check_gates.py`](../../implement/tools/check_gates.py); the
decision is [ADR 0006](../../implement/docs/architecture/adrs/0006-a-weakened-gate-stops-the-theme.md).

### Synopsis

```text
python3 implement/tools/check_gates.py WORKTREE --base SHA [--theme REF] [--state FILE]
python3 implement/tools/check_gates.py --describe
```

`--base` is the commit the theme started from. `--theme` is its last commit, `HEAD` by default; uncommitted changes
are not read, and a dirty worktree gets a warning. `--state` is the implement state, the
`<label>-agentic-readiness-state.json` file in the workspace.

### What it reports

The tool lists the changed paths with `git diff --name-status -M <base> <theme>`, so a renamed file is one change.
It reads both sides of each changed file with `git cat-file`. A binary file, or one over 2 MiB, is not read.

| Finding | Boundary | When |
|---|---|---|
| `test-deleted` | B-03 gates | A test file is deleted, or renamed to a path that is not a test file. A test file is one the engine's `TST-03` census counts. |
| `skip-added` | B-03 gates | A test file holds more skip, ignore or expected-failure markers than at the base. The markers are the engine's `TST-03` table, loaded through `engine.py`. A JavaScript file is counted with each runner's table, and the largest count is used. |
| `suppression-added` | B-03 gates | A source file holds more inline suppressions than at the base: `# noqa`, `# type: ignore`, `# pragma: no cover`, `eslint-disable`, `@ts-ignore`, `//nolint`, `#[allow(`, `@SuppressWarnings` and the like. Markdown is not read. |
| `floor-lowered`, `floor-removed` | B-03 gates | A coverage floor (`fail_under`, `--cov-fail-under`, a Jest, Vitest, nyc or c8 threshold) is lower than at the base, or gone. Floors are pooled over the changed files, so a floor moved to another file is still compared. |
| `limit-raised` | B-03 gates | A `--max-warnings` number, or a number in a `*baseline*.json` or `*ratchet*.json` file, is higher than at the base. |
| `gate-removed` | B-03 gates | A gate command (`pytest`, `mypy`, `ruff`, `eslint`, `go test` and others) that a gate file ran at the base is in no gate file now. Or a gate target of a Makefile (`check`, `test`, `lint`...) or a gate script of a `package.json` is gone. |
| `gate-loosened` | B-03 gates | More lines of a gate file run a gate command and then `\|\| true`, `\|\| :` or `\|\| exit 0`. |
| `dependency-added` | B-11 installs | A dependency name is declared at the theme and not at the base, and `dependencies.approved` does not list it. |
| `lockfile-changed` | B-11 installs | A lockfile changed, and no approved dependency was added in its ecosystem. |

A gate file is one of these:

- a command runner (`Makefile`, `justfile`, `Taskfile.yml`, `*.mk`) or a shell script;
- a `package.json`, of which only the scripts are read;
- a hook (`.husky/`, `.githooks/`, `lefthook.yml`, `.pre-commit-config.yaml`);
- a CI file (`.github/workflows/`, `.gitlab-ci.yml` and the like).

The manifests read are `package.json`, `pyproject.toml` (PEP 621, dependency groups, Poetry, uv and PDM),
`requirements*.txt`, `Pipfile`, `go.mod`, `Cargo.toml`, `Gemfile` and `composer.json`. Names are compared in
lower case, with each run of `-`, `_` and `.` as one `-`.

### The owner's choices

Two preferences in the state record what the owner chose. Their values are lists, separated by commas or white
space; the value `none` is an empty list.

| Key | Holds | Effect |
|---|---|---|
| `dependencies.approved` | Dependency names | An added name on the list passes, and so does a lockfile change in its ecosystem. |
| `gates.accepted` | Path globs (`fnmatch`; `*` crosses `/`) | A gate finding (B-03) on a matching path moves to `data.accepted` and does not stop the theme. It never approves a dependency. |

Without `--state`, no name is approved and no finding is accepted; a warning says so.

### Output

With no finding left, `data.status` is `clean`. `data.base` and `data.theme` are the two commits, and
`data.changed_count` is the number of changed paths. `data.accepted` lists the findings the owner accepted, each
with `boundary`, `kind`, `path` and `detail`. `data.approved_added` lists the approved names the theme added.
A manifest that does not parse gets a warning, and its dependencies are not compared.

On a finding the tool exits 2, and `data.errors` has one line per finding: `<boundary> <kind>: <path>: <detail>`.

### What it does not see

A weakened assertion inside a kept test, or a test removed from a kept file. A rule turned off in a config file, and
a config format it does not parse. A gate command removed from one file but still run in another, and a step made
report-only with `continue-on-error`. A version bump of a declared dependency. A global or one-off install (`npm -g`,
`npx`, `uvx`) that leaves no trace in the branch.

### Exit codes

| Code | When |
|---|---|
| `0` | No finding, or only findings the owner accepted. |
| `1` | A bad argument: a worktree that is not a folder, a base or theme that is not a commit, git that cannot list the changes, or a missing state file. |
| `2` | One finding or more; `data.errors` has one line each. The state may also be invalid. |
| `3` | Internal error. |

## render_template.py

Fills the slots of a greenfield template with the owner's values, so an agent copies the text and never rewrites
it. The implement recipe uses it for the communication rules: the
[`adapt-agents-md`](../../implement/playbooks/adapt-agents-md.md) playbook renders the file into the workspace
and copies it into the target. The [`add-repo-hygiene`](../../implement/playbooks/add-repo-hygiene.md) playbook
uses it the same way for the release-process page and the pull request template. The source is
[`render_template.py`](../../implement/tools/render_template.py).

### Synopsis

```text
python3 implement/tools/render_template.py TEMPLATE [--set NAME=VALUE ...] [--drop-section HEADING ...]
    [--drop-item TEXT ...] [--out PATH --target REPO]
python3 implement/tools/render_template.py --describe
```

`TEMPLATE` is a template name. There are three:

| Template | File in `greenfield/templates/` |
|---|---|
| `communication-rules` | `docs/COMMUNICATION_RULES.md`, which `dev/build_templates.py` writes from [`docs/COMMUNICATION_RULES.md`](../COMMUNICATION_RULES.md) |
| `release-process` | `RELEASE_PROCESS.md` |
| `pull-request-template` | `github/PULL_REQUEST_TEMPLATE.md` |

In the implement skill bundle the tool reads the copy in `scripts/templates/`.

Each `--set NAME=VALUE` fills the slot `NAME`. The communication rules have seven slots the owner fills, each a
token `<NAME>`:

| Slot | What it holds |
|---|---|
| `reader_persona` | The default reader, for example "a new engineer who knows Go, but not this repository or its terms" |
| `check_command` | The command that runs the gate, for example `make check` |
| `glossary_links` | A Markdown link to the glossary, relative to the file's folder, or a plain phrase |
| `example_codes` | Two short codes a new reader would not know, each in a code span |
| `example_code_names` | The same codes with their names, each in quotes |
| `mermaid_check` | How to validate a Mermaid block |
| `scratch_folder` | The folder for temporary notes and plans |

The tool fills `<framework_version>` itself with the release of the tools, so the file's source stamp names the
framework release that wrote it. A value is written as given and never read again.

A slot of the two hygiene templates is a piece of the template's text. The value replaces that text:

| Template | Slot | The text it replaces |
|---|---|---|
| `release-process` | `github_owner` | `<org>` |
| `release-process` | `repository_name` | `<project>` |
| `release-process` | `package_name` | `<package-name>` |
| `pull-request-template` | `check_command` | `npm run check`, inside its code span |
| `pull-request-template` | `security_command` | `npm run security`, inside its code span |
| `pull-request-template` | `style_guide_path` | `docs/STYLE_GUIDE.md`, inside its code span |
| `pull-request-template` | `adr_policy_path` | `docs/ADR_POLICY.md`, inside its code span |
| `pull-request-template` | `adr_index_path` | `docs/architecture/README.md`, inside its code span |

A value for a slot inside a code span may not hold a backtick. The release-process page names other values of its
own stack, such as a workflow name; the tool does not fill them.

A hygiene template keeps only the parts that apply. Both options repeat, and the tool never rewords the text that
stays. The communication rules are rendered whole and refuse both options.

- `--drop-section HEADING` removes the section under the heading with exactly that text, with its subsections, up
  to the next heading of its level or higher. A line in a fenced code block is never a heading.
- `--drop-item TEXT` removes the one list item whose text, after its bullet and any checkbox, starts with `TEXT`,
  with its continuation lines.

A slot inside a removed part needs no value.

### Output

Without `--out`, `data.text` holds the rendered text and the tool writes nothing. With `--out PATH --target REPO`,
the tool writes the text to `PATH`, a new file, and `data.out` names it. It refuses a `PATH` inside `REPO`, also
through a symlink, and a `PATH` that exists. Render into the workspace, the folder of the audit report, then copy the
file. `data` also holds `template`, `source` (the template file read), `framework_version`, `filled` (the slots
given with `--set`), `dropped_sections` and `dropped_items`.

### Exit codes

| Code | When |
|---|---|
| `0` | Every slot is filled. |
| `1` | A bad argument: an unknown template, a `--set` that is not `NAME=VALUE`, an unknown or repeated slot, an empty value or one that holds a slot token (or a backtick, for a slot in a code span), `--set framework_version`, a `--drop-section` or `--drop-item` that matches no part or more than one, is empty or is given twice, a drop on the communication rules, `--out` without `--target`, or an `--out` path inside the target, in a missing folder or already there. |
| `2` | A slot has no value. `data.errors` names each one, and nothing is written. |
| `3` | Internal error. |
