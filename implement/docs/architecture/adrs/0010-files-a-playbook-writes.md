# 0010. A Playbook Creates a File, Completes It in Place, or Rewrites It Only With the Owner's Yes

## Context

A playbook writes files into a target: a contributing guide, a style guide, a security policy, an instruction file.
Many targets already have some of them. Such a file holds the owner's own text, and often the owner's reasons.

A playbook that only adds lines protects that text. But an existing file then reaches the best-practice shape only as
far as the added lines can take it. An owner who wants a fuller rewrite needs a way to accept one.

The owner wants a new target to get the full practice by default. The owner also wants to keep control of their own
text, and a run with no owner present must not change it.

## Decision

1. **One shared rule.** [`implement/SKILL.md`](../../../SKILL.md#files-a-playbook-writes) states it once, for each
   file a playbook writes. A playbook may name its own rule for a file. Its rule then wins.
2. **Missing: create.** A missing file is created from the best-practice template and the project's facts.
3. **Existing: complete in place.** An existing file is checked against the template and the project. By default,
   the missing content is added in place, and every owner line is kept.
4. **A fuller rewrite needs the owner's yes.** A rewrite reorders, rewords or merges sections. It is shown as one
   whole diff and made only when the owner accepts it.
5. **No meaning is lost unasked.** A section, or text whose meaning would be lost, is deleted only with the owner's
   explicit yes for that section. Its text is kept in the note of the item the file serves.
6. **One item per file.** Stage 2 asks one item per file in the playbook's "Inputs to ask" batch: `create`,
   `complete in place` or `rewrite (diff attached)`. The owner accepts, edits, refuses or guides it. The answer is
   the preference `file.<path>`, recorded with `--by owner` and the owner's words as the reason
   ([state contract](../../../state.md#files-a-playbook-writes)).
7. **No owner, no rewrite.** With no owner present, only `create` and `complete in place` run. A rewrite waits for
   the owner.

```mermaid
flowchart TD
    F["A file the playbook writes"] --> E{"Exists in<br/>the target?"}
    E -->|no| C["Create it from the template<br/>and the project's facts"]
    E -->|yes| P["Complete it in place:<br/>add what is missing, keep every owner line"]
    P --> R{"Owner accepts the<br/>whole rewrite diff?"}
    R -->|"yes"| W["Rewrite it. A deleted section<br/>needs its own yes, and its text goes in the note"]
    R -->|"no, or no owner present"| K["Keep the completed file"]
```

## Alternatives Considered

| Alternative | Why it is rejected |
| --- | --- |
| Never rewrite an owner's text; each playbook only adds lines | An existing file never reaches the best-practice shape, even when its owner wants it to. |
| Rewrite an existing file to the template by default | It moves or drops the owner's text without a yes, and an unattended run would change text nobody approved. |
| One rule per playbook, each in its own words | The playbooks drift apart, and the owner meets a different rule in each theme. |

## Consequences

### Positive

- A missing file is created and an existing one is completed by default, so a target gets the full practice.
- The owner sees one item per file, and each rewrite as a whole diff before it is made.
- No section and no meaning is lost without the owner's explicit yes, and its text stays in the state.

### Negative / Trade-offs

- Stage 2 asks one more item per file a theme writes.
- A rewrite needs an owner in the session. An unattended run leaves it for later.
- Each playbook must say which files follow the shared rule and which keep their own.
