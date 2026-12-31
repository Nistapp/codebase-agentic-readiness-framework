# What changes in your repository

This page is for the engineer who will review the changes. It lists what the implement skill can add or complete, in
the six groups of the [README](../README.md).

**In short:** you get configuration, documentation and small scripts. Your application code stays as it is, unless you
ask for a reformat. The skill proposes only what your audit found missing, plus a short list of standard practices you
can decline. File names follow your stack, so a Java repository gets different tools from a TypeScript one.

## Before and after

The diagram shows the same task in both repositories.

```mermaid
flowchart TB
    subgraph before["Before: the agent guesses"]
        direction LR
        B1["Searches many files<br/>to find the right one"] --> B2["Tries commands<br/>until one works"]
        B2 --> B3["Cannot tell old failures<br/>from new ones"]
        B3 --> B4["You find the<br/>problems in review"]
    end
    subgraph after["After: the repository answers"]
        direction LR
        A1["Looks up the code<br/>and the reason for it"] --> A2["Runs the one<br/>documented command"]
        A2 --> A3["Sees its own mistake<br/>and fixes it"]
        A3 --> A4["You review a change<br/>that passed the checks"]
    end
    before ~~~ after
```

## 1. Information: where it is, and why

| You get | What it does for an agent |
| --- | --- |
| Code index entry (`.mcp.json`) | Finds definitions and callers without reading whole files |
| `docs/architecture/overview.md` | Shows the main parts and entry points, with a diagram |
| Decision records (`docs/architecture/adrs/`) | Explain why the code is as it is, so an agent does not undo a choice |
| `docs/README.md` and a glossary | Lead to the right page, and give each term one meaning |

The index is a separate open-source tool, `codebase-memory-mcp`. The skill registers it but does not install it. You
can decline it.

## 2. Instructions: how you do things here

| You get | What it does for an agent |
| --- | --- |
| `AGENTS.md` | The short file an agent reads first: commands, limits, what "done" means, and where the rest is |
| `CONVENTIONS.md` | The coding rules your code already follows and no tool checks |
| `CONTRIBUTING.md` | Branches, commits and pull requests, for people and agents |
| `docs/STYLE_GUIDE.md`, page templates | Keep new documentation in one shape |

`AGENTS.md` holds facts about your repository, not general advice. If you use a file such as `CLAUDE.md`, it stays and
can point to `AGENTS.md`.

## 3. Commands: how to build, test and check

| You get | What it does for an agent |
| --- | --- |
| One set of commands, such as `format`, `lint`, `typecheck`, `test` and `check` | No guessing. `check` is the one to run before a change is proposed |
| Pinned tool versions and lockfiles | The same tool versions on every machine and in CI |
| `.env.example` | Names the variables the code needs, and never shows a value |

The commands live in the runner you already use, such as `package.json`, a `Makefile` or Gradle.

## 4. Feedback: did I break anything?

| You get | What it does for an agent |
| --- | --- |
| Formatter, linter, type checker, spelling check | Point to a mistake while the agent is still working on it |
| Git hooks, which each developer installs once | Catch quick problems before a commit |
| CI that runs the same commands | "Passes here" means "passes there" |
| A baseline of existing problems | Separates old debt from new, and blocks new debt |
| A coverage floor | Stops test coverage from falling |

The feedback is only as good as your tests. The skill sets up the test command, measures coverage and lists skipped
tests. It does not write the tests you lack.

## 5. Communication: how to report to people

| You get | What it does for you |
| --- | --- |
| `docs/COMMUNICATION_RULES.md` | Tells agents to put the result first, say what they did not do, and ask for decisions clearly |
| Pull request and issue templates | Ask every change to say what it does and how it was checked |
| Commit message rule | A history that people and tools can read |
| `CHANGELOG.md`, and a release page if you release | Show what changed, and how it ships |

## 6. Guardrails: what not to touch

| You get | Kind of limit |
| --- | --- |
| "Do not" rules in `AGENTS.md` for tests, generated files, secrets and the main branch | Written |
| Secret scan in the hooks and in CI | Enforced by a tool |
| Hook that refuses a commit on a protected branch | Enforced by a tool, on machines with the hooks installed |
| Branch rules as a file, and `CODEOWNERS` | Enforced by your Git host, after you switch them on |
| `SECURITY.md` | Written |

An agent can ignore a written rule. That is why the skill turns a rule into a check where it can.

## What happens to files you already have

| Your file | What the skill does |
| --- | --- |
| Missing | Creates it from a template and your repository's own facts |
| Exists | Adds what is missing and keeps your lines |
| Needs a larger rewrite | Shows you the whole diff, and changes it only if you accept |

It does not fix all old warnings at once, and it never deletes a failing test. If build output is tracked in Git, it
asks before it stops tracking it. Each area of work arrives as one branch of small commits, so you can review it,
decline part of it or revert it.

## How big is the change?

Expect many new files, most of them short. A lockfile, if you have none, can be the largest part of the diff. It is
generated, so you do not review it line by line.

Start with the parts that need your judgement:

1. `AGENTS.md`: is every line true?
2. The decision records: is the reason right?
3. The "do not" rules: do they match how your team works?
4. The CI changes: what now blocks a merge?

## Keeping it useful

A stale instruction misleads an agent. Update the documentation in the same change as the code, and run the audit again
after a major change.
