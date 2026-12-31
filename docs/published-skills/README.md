# Agentic Readiness

**Prepare your codebase once, so every AI coding agent that works in it starts with what it needs.**

An agent new to your repository has to find the right code, learn your rules and work out how to run the tests.
When the repository does not say, the agent guesses. You pay for the guess in tokens, rework and review time.

Two skills find and close those gaps:

- **Audit** reads your repository and reports what an agent is missing. It changes nothing.
- **Implement** closes the gaps you choose, on branches that you review and merge.

You bring the task. The skills prepare the place where the work happens.

## The idea: enough context, and nothing extra

An agent works only with what is in its context window, the text it can see at one time. Too little, and it guesses.
Too much, and the important parts get lost. A prepared repository gives the agent the right thing at the right time.

| How it reaches the agent | What belongs there |
| --- | --- |
| **Always loaded** | One short file of rules and pointers |
| **Opened when needed** | Architecture, decisions, conventions |
| **Looked up** | A code index that answers "where is this used?" |
| **Enforced by tools** | Every rule that a linter, a hook or CI can check |

The last row matters most. A rule that a tool checks takes no space in the context window until someone breaks it.

## What a prepared repository gives an agent

Follow one task from left to right. At each step the agent has a question, and the repository has the answer.
Guardrails surround every step.

```mermaid
flowchart LR
    T(["Your task"]) --> I
    subgraph G["6. Guardrails: what must I not touch?"]
        direction LR
        I["<b>1. Information</b><br/>Where is it,<br/>and why?"] --> N["<b>2. Instructions</b><br/>How do we do<br/>things here?"]
        N --> C["<b>3. Commands</b><br/>How do I build<br/>and test it?"]
        C --> F["<b>4. Feedback</b><br/>Did I break<br/>anything?"]
        F -->|"yes: fix it"| N
        F -->|no| R["<b>5. Communication</b><br/>How do I<br/>report it?"]
    end
    R --> P(["You review"])
    style G fill:none,stroke-width:3px,stroke-dasharray:8 5
```

| | The agent asks | The repository answers with |
| --- | --- | --- |
| **1. Information** | Where is it, and why is it like this? | Code index, architecture overview, decision records |
| **2. Instructions** | How do we do things here? | `AGENTS.md`, coding conventions, style guide |
| **3. Commands** | How do I build, test and check it? | One set of commands, with pinned tool versions |
| **4. Feedback** | Did I break anything? | Linter, type checker, tests, hooks and CI that agree |
| **5. Communication** | How do I report to people? | Writing rules, pull request and issue templates |
| **6. Guardrails** | What must I not touch? | Written limits, secret scanning, branch rules |

Most of this is good engineering anyway, so your team benefits too.

**[See what changes in your repository](docs/what-changes-in-your-repository.md)**, file by file.

## How a run goes

You decide at every step that changes something.

```mermaid
flowchart LR
    A["Audit"] --> B["You confirm<br/>the findings"]
    B --> C["You approve one<br/>area's change list"]
    C --> D["The agent fixes it<br/>on a branch"]
    D --> E["You review<br/>and merge"]
    E -->|next area| C
    E -->|last area| F["Audit again<br/>and compare"]
```

## What it does not do

- It does not refactor your code or write your missing tests. It lists oversized files and measures coverage.
- It does not merge. It pushes a branch only if you allow it.
- It does not replace a clear task or a human review.
- It does not promise correct code. It prepares the foundation that agents and people work on.

## Install

The skills work with any coding agent that supports agent skills. They are not in the agents' public marketplaces yet, so
you copy them from this repository. You need git and Python 3.11 or newer.

1. Get the skills:

   ```bash
   git clone https://github.com/Nistapp/agentic-readiness-skills.git
   ```

2. Copy both skills into your agent's skills folder. For Codex, Cursor, Gemini CLI, GitHub Copilot or opencode:

   ```bash
   mkdir -p ~/.agents/skills && cp -R agentic-readiness-skills/skills/. ~/.agents/skills/
   ```

   For Claude Code:

   ```bash
   mkdir -p ~/.claude/skills && cp -R agentic-readiness-skills/skills/. ~/.claude/skills/
   ```

3. Restart your agent and ask: **"Which skills do you have?"** Look for `agentic-readiness-audit` and
   `agentic-readiness-implement`.

If your agent has no skills folder, ask it to read `skills/agentic-readiness-audit/SKILL.md` in the clone and follow it.

To update, run `git pull` in the clone, delete the two `agentic-readiness-*` folders from your skills folder, and copy
them again.

Full runs are tested on Claude Code on Linux, with one audit on opencode. Other agents are not tested yet.

These skills will be added to public skills marketplaces by end of January 2027.

## Use

1. Ask your agent: **"Audit /path/to/repo and write the output to /path/to/output"**.
2. Read the report in the output folder.
3. To close the gaps, start a new session and ask: **"Start implementing the fixes on /path/to/repo based on
   /path/to/output/report.json"**. Use the name of your own report file.

Your agent sends what it reads to its model provider, as it does today. The audit asks for your yes first.

## Implemented in live projects

We dog-fooded this on our other open source projects:

1. <https://github.com/Digital-Assistant/Digital-Assistant-Server>
2. <https://github.com/Digital-Assistant/Digital-Assistant-SDK>
3. <https://github.com/Digital-Assistant/Digital_Assistant_Client>
4. This skill itself: <https://github.com/Nistapp/codebase-agentic-readiness-framework>

## Work with us

Nistapp builds and maintains this project in the open, so you can judge our work before you talk to us. If you'd like
help building or optimising agents, write to <agentic-ready@nistapp.com>.

## More

| You want to know | Read |
| --- | --- |
| Other ways to install, for each agent | [Install][install] |
| How to install a signed release offline | [Install the skills from a release][zips] |
| What each audit check looks for | [Audit master list][audit-list] |
| How the method works, step by step | [How it works][how] |
| What the evidence shows, and what it does not | [The evidence][evidence] |
| How your data and permissions are handled | [Security and data][security] |

This repository is generated from the [source repository][source] at each release. Send issues and changes there.

**Licence:** the skills and these pages are AGPL-3.0-or-later (see `LICENSE`). Keep the skills in your own skills
folder, and do not commit them into a proprietary repository. What they write into your repository takes your
repository's own licence.
[Licence in plain words][licence]

[install]: https://github.com/Nistapp/agentic-readiness-skills/blob/main/docs/install.md
[zips]: https://github.com/Nistapp/codebase-agentic-readiness-framework/blob/main/docs/how-to/install-the-skills.md
[audit-list]: https://github.com/Nistapp/codebase-agentic-readiness-framework/blob/main/docs/reference/audit-master.md
[how]: https://github.com/Nistapp/codebase-agentic-readiness-framework/blob/main/docs/start/how-it-works.md
[evidence]: https://github.com/Nistapp/codebase-agentic-readiness-framework/blob/main/docs/start/evidence.md
[security]: https://github.com/Nistapp/codebase-agentic-readiness-framework/blob/main/docs/start/security-and-data.md
[licence]: https://github.com/Nistapp/codebase-agentic-readiness-framework/blob/main/docs/start/licence-in-plain-words.md
[source]: https://github.com/Nistapp/codebase-agentic-readiness-framework
