# Implement

The implement recipe closes the confirmed findings of a final audit report in the audited repository. It works one
theme at a time, on one branch per theme. It respects each finding the owner skipped, and it records existing debt
instead of mass-fixing it. It never merges. It pushes and opens a pull request only when the owner opted in
([ADR 0003](docs/architecture/adrs/0003-push-and-pr-policy.md)). A state file beside the audit report, outside
the target, lets a run stop after any theme and resume later
([ADR 0004](docs/architecture/adrs/0004-implement-state-lives-in-the-audit-workspace.md)). The report comes from
the [audit recipe](../audit/README.md).

## Start implementing

1. Have a final, owner-confirmed audit report for the repository.
2. Open Claude Code at the root of this repository.
3. Say: "Start implementing the fixes on `<repo-path>` based on `<audit-json-path>`".
4. Answer the triage questions, one theme at a time. Say the same sentence again to resume; the state file tells the
   agent where it stopped.

The skill is [`SKILL.md`](SKILL.md) (`agentic-readiness-implement`). Another agent with shell access can run it from
[`prompts/kickoff.md`](prompts/kickoff.md). Full walkthrough:
[Implement an audit report](../docs/how-to/implement-an-audit-report.md).

To install the skill in another project, build the bundles with `python3 dev/build_skills.py` and copy
`dev/dist/skills/agentic-readiness-implement/` to `.claude/skills/agentic-readiness-implement/` in that project. The
bundle carries its own engine copy, so it needs no other skill and no checkout of this repository.

## What is here

| Path | Contents |
| --- | --- |
| [`SKILL.md`](SKILL.md) | The recipe: hard rules, Stages 0 to 5, themes, and the rule for the files a playbook writes |
| [`prompts/`](prompts/kickoff.md) | The kickoff prompt, also used to resume |
| [`playbooks/`](playbooks/README.md) | Thirteen playbooks, one per class of finding, and their anatomy |
| [`state.md`](state.md) | The per-repository state contract: files, statuses, skip, preferences, the answer for each file a playbook writes |
| [`baseline.json`](baseline.json) | The baseline list: practices a run applies with no finding unless the owner opts out ([ADR 0009](docs/architecture/adrs/0009-baseline-practices.md)). Its schema is [`baseline.schema.json`](baseline.schema.json); `dev/baseline_check.py` proves each entry names a real playbook step and a verification command |
| [`tool-choice.md`](tool-choice.md) | What a step does when a tool it needs is missing, or older than the repository's pin |
| [`theme-checks.md`](theme-checks.md) | The integration-branch check and the lost-pass check that Stages 3 and 4 run |
| [`tools/`](tools/) | The implement tools and their tests |
| [`docs/architecture/adrs/`](docs/architecture/adrs/0004-implement-state-lives-in-the-audit-workspace.md) | This recipe's decisions |

## Tools

Each tool is standard-library Python: `python3 implement/tools/<tool>.py <arguments>`. The tools import the shared
helpers from `audit/tools/`.

| Tool | Does |
| --- | --- |
| `progress.py` | Creates, shows and renders the state beside the audit report, outside the target ([ADR 0004](docs/architecture/adrs/0004-implement-state-lives-in-the-audit-workspace.md)) |
| `check_drift.py` | Tells which findings the repository has moved under since the audit |
| `compare_reports.py` | Compares two audit reports of the same repository |
| `check_regressions.py` | Compares the engine reports taken before and after a theme, and names each passing check the theme lost |
| `check_gates.py` | Reads a theme's diff and names each weakened gate and each dependency the owner did not approve ([ADR 0006](docs/architecture/adrs/0006-a-weakened-gate-stops-the-theme.md)) |

The full synopsis of each tool is in the [Tools CLI reference](../docs/reference/tools-cli.md).

## Documentation

Start at the root router, [`docs/README.md`](../docs/README.md). What the recipe may and never does to a repository is
in [Trust and safety](../docs/explanation/user-overview/03-trust-and-safety.md). A real run, before and after this
recipe, is in the [worked example](../audit/schema/examples/server-worked-example/README.md).
