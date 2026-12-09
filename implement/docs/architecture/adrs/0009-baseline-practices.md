# 0009. The Implement Recipe Works a Fixed Baseline List Beside the Confirmed Findings

## Context

The implement recipe changes a target only for a reason the owner can see. A finding is such a reason: the audit
cites its evidence, the owner confirms it, and the re-audit at close-out shows whether it closed.

A practice reaches the target only through a confirmed finding. When the audit finds no gap, the practice stays out.
The owner can still ask for one by name with an `extra.*` preference. The playbooks name two such keys.
`extra.agt-12` asks for the section of "`AGT-12` Communication rules stated". `extra.doc-05` asks for the
plain-language sections of "`DOC-05` Docs are readable". The owner must know that the key exists. The change then
has no finding for the re-audit to confirm.

The owner wants a new target to get the full practice by default. An owner who does not want a practice must ask
to leave it out.

## Decision

1. **Two sources of work.** The recipe acts on the confirmed findings (disposition `confirmed` or `edited`) and on
   a fixed baseline list, `implement/baseline.json`. A finding the audit marked `rejected` is still never queued.
2. **A finding drives its own practice.** When a confirmed finding already covers a baseline practice, the finding
   drives the work, as for any finding. The baseline item adds only the cases with no finding, so no practice is
   worked twice.
3. **Each baseline item names its own verification command.** No finding exists for the re-audit to confirm. So
   the item carries the command that shows the practice is in place. Stage 3 runs it and records its result.
4. **The owner opts out per item, at triage.** Stage 1 asks the baseline block once. The owner keeps each item, the
   default, or leaves it out with a reason. The answer is the preference `baseline.<key>`, with the value `apply` or
   `skip`. A skipped item is final, as a skipped finding is.
5. **`extra.*` keys stay for other work.** The owner still asks for work beyond the findings and the baseline list
   with an `extra.*` key. Two baseline items replace two such keys. The item for "`AGT-12` Communication rules
   stated" replaces `extra.agt-12`. The item for "`DOC-05` Docs are readable" replaces `extra.doc-05`.
6. **The pull request names the baseline items.** Under "What changed", it lists each baseline item the theme
   applied. Each comes apart from the findings, with its verification command and result.

```mermaid
flowchart TD
    F["Confirmed finding"] --> FD["Finding-driven item:<br/>the playbook closes it, the re-audit confirms it"]
    B["Practice on the baseline list"] --> C{"A confirmed finding<br/>covers it?"}
    C -->|yes| FD
    C -->|no| O{"Owner opted out<br/>at triage?"}
    O -->|"yes: baseline.key=skip"| S["Not worked;<br/>the owner's reason is kept"]
    O -->|"no: baseline.key=apply"| BD["Baseline-driven item:<br/>the playbook applies it,<br/>its own command verifies it"]
```

## Alternatives Considered

| Alternative | Why it is rejected |
| --- | --- |
| No baseline: act only on confirmed findings, with `extra.*` keys for anything else | A practice reaches the target only when the owner knows to ask for it by name, so the full practice is never the default. |
| An audit check for every practice | Each new check changes the verdicts and the score of every audited repository and needs its own ruleset revision. |
| One `extra.*` key per practice, set to yes by default | An absent key would mean yes, against the rule that an absent preference is asked, never assumed. The owner would still see no list of what the run adds. |

## Consequences

### Positive

- A new target gets the full practice unless its owner asks to leave a part out.
- The owner sees every baseline item once, at triage, and each skip keeps a reason.
- Each baseline item is verified by its own command, so its pull request shows proof without a finding.

### Negative / Trade-offs

- Triage asks one more block of questions.
- A theme can change a target for a practice the audit did not flag. The pull request must say so, since the
  re-audit cannot confirm such a change.
- The list and each verification command must be kept in step with the playbooks.
