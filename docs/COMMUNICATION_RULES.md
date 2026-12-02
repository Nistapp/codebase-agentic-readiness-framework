<!-- portable:start -->

# Communications

This page says how to write for people in this repository. It applies to people and AI agents. It covers chat
replies, plans, reports, commit messages, pull request descriptions and documentation.
[`AGENTS.md`](../AGENTS.md) holds the short version. [`docs/STYLE_GUIDE.md`](STYLE_GUIDE.md) adds the rules that
apply only to documentation pages.

## 1. Who you write for

By default, write for **a new engineer who knows Git, Python and Markdown, but not this repository or its terms**.

- Do not assume they know a term from this repository. Define it the first time, or link to the glossary.
- Do not talk down to them. They are a skilled engineer. They only lack the context.
- When you are not sure if a sentence is clear, ask: "Can this engineer act on it without asking me?"
- Pick the reader before you write. If a page is for someone other than the default reader, name them in its
  first line.

<!-- portable:end -->

### 1.1 The reader ladder

Not every reader goes deep. A CTO who gets a link to this repository reads for a few minutes and then decides.
Pick the reader of a page before you write it. Each page serves one rung of this ladder.

| Rung | Reader | Their question | Time they give | Example pages |
|---|---|---|---|---|
| 0. Decide | A CTO, CIO or head of engineering | Is this worth a look? Is it safe? What does it cost? | 2 to 5 minutes | `README.md` (first screen) |
| 1. Evaluate | The staff engineer, security reviewer or lawyer they delegate to | How does it work? What does it change? Can we pilot it? | 15 to 60 minutes | The tutorial, user how-to guides, trust and safety |
| 2. Go deep | An evaluator who checks the method | Is the score meaningful? How was it tested? | Hours | Reference pages (licensing included), contributor deep dives, the framework |
| 3. Contribute | A person or an agent who changes this repository | How do I change it safely? | As long as it takes | `CONTRIBUTING.md`, `AGENTS.md`, contributor how-to guides, ADRs |

- The reader sets the rung. The kind of page ([`STYLE_GUIDE.md`](STYLE_GUIDE.md) section 2) gives only the default.
- The default reader above is the reader of rungs 2 and 3.
- An existing page follows the rules for its rung when it is next rewritten.
- A rung 0 or rung 1 reader may not read Python or know this repository's commands. Lead with the outcome,
  not the mechanism.
- A page links one rung down for the reader who wants more. It does not make a reader climb two rungs at once.

<!-- portable:start -->

## 2. Plain-language rules

These rules come from the writing rules of ASD-STE100 (Simplified Technical English). We use only the rules
that help us. We do not use its fixed word list: technical names are fine.

<!-- portable:end -->

`dev/prose_check.py` checks the rules marked *checked*. A person or an agent applies the others.
The rules are guidelines. The check reports warnings and notices, and it never blocks a change
([ADR 0004](architecture/adrs/0004-plain-language-rules-and-a-prose-check.md)).
Fix a warning in the change that touches the text. Treat a notice as a hint.

<!-- portable:start -->

1. **Bottom line first.** Put the answer, the result or the decision you need in the first two lines. Put the
   detail after it.
2. **Short sentences.** (*checked*) At most 20 words in a step of a procedure. At most 25 words in other text.
3. **One instruction per sentence.** Write steps in the imperative: "Run `make check`", not "You should run it".
4. **Active voice.** Say who does what: "The engine reads the file", not "The file is read".
5. **One word, one meaning.** Use the term from the glossary every time. Do not change words for variety.
   Terms are defined in [`docs/glossary.md`](glossary.md) and
   [`docs/framework/glossary.md`](framework/glossary.md).
6. **No vague or padded words.** (*checked*) Do not write `simply`, `just`, `obviously`, `clearly`,
   `basically`, `easily`, `utilize`, `utilise`, `leverage`, `in order to`, `and/or` or `etc.`. Name the real
   items instead of `etc.`.
7. **An example before the rule.** Show one concrete case first. Then state the general rule.
8. **Exact facts.** Give the file path, the command, the number and the unit. Write "3 of 11 checks", not
   "some checks".
9. **Code names in code spans.** Write file names, commands, check IDs and keys as `code`.
10. **Name every code.** A reader who is new here does not know what `T7`, `IDX`, `F-020` or `S4.6` means.
    Put the name next to the code each time, in the same sentence or table cell. Examples:
    "T7 AGENTS.md and governance", "`IDX-01` codebase-memory-mcp registered", "Discovery and Index (`IDX`)",
    "F-020 style guide" and "issue #121 (probe `PATH`)".
    Write other short forms out in full ("environment", not "env").
    Keep a short form that every engineer knows, such as CI, PR or URL.

### Example

The "before" text breaks rules 2, 3, 4 and 6 on purpose, so the check skips it.

<!-- prose-check off -->

> Before: In order to ensure that the gate is green, it is recommended that `make check` is run by the
> contributor prior to the proposal of a change, as CI will also run it.
>
> After: Run `make check` before you propose a change. CI runs the same command.

<!-- prose-check on -->

<!-- portable:end -->

### 2.1 Extra rules for rung 0 and rung 1 pages

Rung 0 and rung 1 readers (section 1.1) decide fast and stop early. These rules apply on top of the ten above.

1. **Outcome first.** The first screen says the problem, what the reader gets, and one fact that backs it.
   The mechanism comes later, or one rung down.
2. **No internal codes.** Do not write a check ID, a step ID, a decision ID or a stage number. Rule 10 names a
   code; on these pages, leave it out and link the page that holds it.
3. **A clean first screen.** No file path, no command and no code span before the reader knows why they should
   care. A "Try it" block may hold commands after that.
4. **Word budgets.** The first screen of `README.md`: at most 150 words. A rung 0 page: at most 600 words.
   A rung 1 page: at most 1,500 words. Move the rest one rung down.
5. **The on-ramp words.** Use these freely: audit, report, finding, fix, check, score. Define other terms on
   first use. Examples: skill, recipe, playbook, theme, harness, engine, stage and phase.
   If a definition needs more than one sentence, move it one rung down.
6. **Claims follow the evidence.** Say what is measured, and link the measurement. Say once, calmly, what is not
   yet known. Do not hedge every sentence.
7. **A short story is allowed.** One short paragraph may explain the "why" as a narrative. A list of facts can
   read as cold to a reader who has not yet decided to care.
8. **The project speaks, not a person.** Name the project as the source of a decision, not a maintainer. A
   person's name in a source line reads as a one-person project.

Example: the first line of a front page.

<!-- prose-check off -->

> Before: This framework 'prepares' a codebase or repo to enable higher quality of work from AI coding agents and
> to prevent spaghettification of code.
>
> After: Your AI coding agents work inside your repositories. This framework checks what a repository gives an
> agent: commands it can find, tests it can trust, rules it can follow. Then it fixes the gaps on branches you
> review.

<!-- prose-check on -->

The "before" line breaks rules 1 and 6: it claims an outcome that nobody has measured. It also uses a term the
reader must guess ("spaghettification").

<!-- portable:start -->

## 3. Diagrams

A diagram often explains a flow faster than text. Use Mermaid. Pick the type by what you show:

| You show | Mermaid type |
|---|---|
| Steps and choices in a process | `flowchart` |
| Who calls whom, in order | `sequenceDiagram` |
| The states of one thing and how it moves between them | `stateDiagram-v2` |
| Data shapes and how they relate | `classDiagram` or `erDiagram` |

- Keep a diagram to about 12 nodes. Split a larger one.
- Write one sentence before the diagram that says what it shows.
- Validate every block you add: `make docs-mermaid FILES=<file.md>`.

Example:

```mermaid
flowchart LR
    Q[Question from a person] --> B[Bottom line first]
    B --> D{Decision needed?}
    D -->|yes| R[Decision request, section 5]
    D -->|no| S[Status or done report, section 4]
```

## 4. Messages to people

Use the same layout each time. Then the reader knows where to look.

### 4.1 Status report

- **Done:** what is finished.
- **Not done:** what is left.
- **Blocked:** what stops you, and what you need.
- **Next:** what you do next.

### 4.2 Done report

- **What changed:** files, commits or pages.
- **How it was checked:** the command and its result, for example "`make check`: passed".
- **What was not done:** skipped steps and known gaps. Say so plainly.

### 4.3 Evidence labels

Mark each claim that matters:

- *checked*: you ran a command or read the file;
- *inferred*: you concluded it from other facts;
- *assumed*: you did not check it.

### 4.4 Length and layers

- Keep a chat reply short. Put long material in a file, and give its full path in the reply.
- Temporary notes and plans go in `artefacts/`. Permanent knowledge goes in `docs/`.
- In Markdown, put optional detail in a `<details>` block.

### 4.5 Changes

For a change, show the old and the new side by side, or as a short diff.

## 5. Decision requests

When the reader must decide, give them what they need to decide quickly.

1. **Context:** what the problem is and why a decision is needed now. Two to four sentences.
2. **Options:** a table, two to four rows.

   | Option | Pros | Cons | Cost | How hard to undo |
   |---|---|---|---|---|
   | A. ... | ... | ... | ... | ... |

3. **Recommendation:** the option you pick, and why, in one or two sentences.
4. **Default:** what you do if no answer comes.

When you ask several questions, number them and letter the options. Then the reader can answer "1b, 2a".

## 6. Where these rules apply

| Text | Rules |
|---|---|
| Chat replies, plans, reports | Sections 1 to 5 |
| Commit messages and pull request descriptions | Sections 1 and 2; Conventional Commits from [`AGENTS.md`](../AGENTS.md) |
| Documentation pages | Sections 1 to 3, plus [`docs/STYLE_GUIDE.md`](STYLE_GUIDE.md) |
| Recipe files (`SKILL.md`, playbooks, checks) | Section 2 |
| The recipes' messages to their users | [`audit/prompts/talking-to-the-user.md`](../audit/prompts/talking-to-the-user.md), the recipe copy of sections 1, 2, 4 and 5 |

<!-- portable:end -->
