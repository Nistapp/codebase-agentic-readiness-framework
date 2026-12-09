# 3. Check Catalogue & Rubrics

> **Audience:** Engineers, maintainers
> **Goal:** Explain how checks are defined once in `catalogue.json`, what keeps it true, and how a check is judged.
> **Status:** Live for the catalogue, the anatomy, and every check family: S3.1 (`IDX`, `AGT`, `DOC`,
> `CMD`), S3.2 (`TOOL`, `CI`, `BASE`, `CON`) and S3.3 (`EXEC`, `TST`, `NAV`, `SEC`, `HYG`). `S3.1`, `S3.2`
> and `S3.3` are all closed.

Every check family under [`audit/checks/`](../../../audit/checks/) is now written, 71 checks across
fourteen files:
[`01-discovery-and-index.md`](../../../audit/checks/01-discovery-and-index.md) (`IDX`),
[`02-agent-governance.md`](../../../audit/checks/02-agent-governance.md) (`AGT`, including `AGT-11`, the
first agent-only check whose rubric exists — its catalogue `status` is now `implemented`),
[`02-agent-governance-2.md`](../../../audit/checks/02-agent-governance-2.md) (the rest of `AGT`: `AGT-12`
communication rules stated and `AGT-13` coding conventions written),
[`03-documentation-contract.md`](../../../audit/checks/03-documentation-contract.md) (`DOC`),
[`04-command-surface.md`](../../../audit/checks/04-command-surface.md) (`CMD`),
[`05-tooling.md`](../../../audit/checks/05-tooling.md) (`TOOL`),
[`06-ci.md`](../../../audit/checks/06-ci.md) (`CI`, including `CI-04`, the second agent-only check whose
rubric exists — its catalogue `status` is now `implemented`),
[`07-baselines-and-ratchet.md`](../../../audit/checks/07-baselines-and-ratchet.md) (`BASE`),
[`08-constraints.md`](../../../audit/checks/08-constraints.md) (`CON`),
[`09-execution-determinism.md`](../../../audit/checks/09-execution-determinism.md) (`EXEC`),
[`10-tests.md`](../../../audit/checks/10-tests.md) (`TST`, including `TST-02`, the pack's one Tier-C
probe), [`11-navigation.md`](../../../audit/checks/11-navigation.md) (`NAV`, including `NAV-04` and
`NAV-05`, informational and unscored),
[`12-security-hygiene.md`](../../../audit/checks/12-security-hygiene.md) (`SEC`, with a header note that
no finding may quote a secret value) and
[`13-repository-hygiene.md`](../../../audit/checks/13-repository-hygiene.md) (`HYG`, twelve
checks, all scored at severity COSMETIC since ruleset `2026-12-04.6`). The catalogue itself,
[`catalogue.json`](../../../audit/catalogue.json), exists and is tested.

---

## 1. One ID namespace

[`catalogue.json`](../../../audit/catalogue.json) lists every check the audit can report, engine checks and agent-only checks together. A check has one ID, in the form of a family prefix and a number, and that ID is the only name the report, the spec's `Checks` fields, the playbooks and the rubrics use. Nothing translates between an "engine ID" and a "recipe ID". The schema is [`catalogue.schema.json`](../../../audit/schema/catalogue.schema.json), and the field list is there; this page does not repeat it.

Where the entries come from:

- **Engine checks** come from the engine's registry ([`registry.py`](../../../audit/engine/audit/rules/registry.py)). The file is generated, never edited by hand: `dev/build_catalogue.py` (`make update-catalogue`) joins the registry with the hand-kept [`catalogue-overlay.json`](../../../audit/catalogue-overlay.json), which holds the requirement IDs, the playbooks and the history. The engine's ID is the check's ID, and `engine_id` repeats it.
- **Agent-only checks** are the ones no deterministic rule can settle. Today there are two: `AGT-11` (instructions are specific and not inferable, for [REQ-SH-015](../../../spec/readiness-requirements.md#req-sh-015--instructions-are-specific-and-not-inferable)) and `CI-04` (CI enforces the same gate as the local check, for [REQ-SH-035](../../../spec/readiness-requirements.md#req-sh-035--ci-enforces-the-gate)). Each took the next free number in its family when it was added. An engine check added later takes the next free number after it (`CI-05` follows the agent-only `CI-04`), and the test fails only if an engine check takes an agent check's ID.
- **`status`** is the engine's own status for an engine check. An agent-only check is `planned` until its rubric exists. A check that is planned or blocked is reported `UNKNOWN`. `scored` is also the engine's: `CON-01` was `blocked` and unscored until catalogue 0.2.0, when the engine began to read the prohibitions section.

## 2. Methods

A check's `method` is one of the two that produce a verdict. The words are the spec's ([verification methods](../../../spec/README.md#verification-methods)).

| Method | Decided by | In the catalogue | In a report |
|---|---|---|---|
| `automated` | The engine | Every engine check | `engine_verdict` equals `verdict` unless an agent overrides it with counter-evidence and a reason |
| `agent` | A model reading the repository | `AGT-11`, `CI-04` | A verdict with cited evidence, or a `FAIL` that says no evidence was found |

The diagram shows where each kind of verdict comes from, and where a requirement with no check goes.

```mermaid
flowchart LR
    E["Engine registry"] -->|generates| C["catalogue.json"]
    H["Overlay: agent-only checks, requirements, playbooks"] -->|generates| C
    C -->|"method automated"| V1["Engine verdict, overridable with evidence and a reason"]
    C -->|"method agent"| V2["Agent verdict with cited evidence"]
    R["Requirement verified by human or attested"] --> U["unattested[] in the report: no check, no verdict"]
```

A requirement verified by a person (`human`) or by the owner's declaration (`attested`) has no check, so it has no row here. It appears in a report's `unattested[]`. The catalogue test requires that a check has the same method as every requirement it verifies, so the two vocabularies cannot drift.

## 3. Rubric anatomy

Every check file under [`audit/checks/`](../../../audit/checks/) follows one fixed shape, set out in that
folder's own [`README.md`](../../../audit/checks/README.md): `Why it matters`, `Severity`, `Engine`,
`Method`, `Look for`, `Rubric` (a verdict per outcome, including when it is `UNKNOWN`), `Evidence to cite`,
`Absence proof`, `Remediation` and `Pitfalls`. `Engine` and `Method` are this framework's additions: they say
which engine check backs this one (or `none` for an agent-only check) and repeat the catalogue's `method`,
so the file is readable without a second lookup. A rubric names observable thresholds, never adjectives;
a `FAIL` that claims an absence must record the `searches[]` entries that looked for it. See
[`01-discovery-and-index.md`](../../../audit/checks/01-discovery-and-index.md) for the pattern applied to
`IDX-01`–`IDX-03`.

## 4. Traceability and versions

A check reaches the framework in three hops, and three files say it:

1. The catalogue's `req_ids` name the requirements the check verifies.
2. Each requirement's `Checks` field in [`readiness-requirements.md`](../../../spec/readiness-requirements.md) names the checks back.
3. Each requirement's `Source` links the framework heading it comes from.

[`traceability.md`](../../../spec/traceability.md) lists the same relation for people to read. A test, [`test_catalogue.py`](../../../audit/tools/tests/test_catalogue.py), holds all of them to one another: the catalogue against the engine's JSON list, the requirements in both directions, the method against the requirement's, and the traceability table. The catalogue's `families` list gives each family's full name, and the report prints it beside the family code. The test holds each name to the heading of the family's file in `audit/checks/`. [How the Checks Map to the Framework](../../reference/how-the-checks-map-to-the-framework.md) shows how to follow one check.

A report records `catalogue_version`, which is `MAJOR.MINOR.PATCH`. The rules for a bump are in the schema's description of the field. A `fingerprint` in the catalogue covers the fields that decide a verdict: ID, phase, severity, scored flag, method, requirement IDs and engine ID. The test fails when the fingerprint is stale, and its message names the steps. The fingerprint does not cover titles, playbooks or rubric wording, so a change to one of those, which is a PATCH at most, depends on the person making it.

---

## 5. Invariants & Failure Modes

- **Invariant: the engine is the authority on its own checks.** The catalogue cannot hold an engine check the engine lacks, cannot omit one it has, and cannot disagree with it on title, phase, severity, scored flag or status. The engine's order is kept.
- **Invariant: agreement is checked in both directions.** A requirement names a check only if the check names the requirement, and the other way round.
- **Invariant: every scored BLOCKER names a playbook.** The implementation recipe covers every blocker class of the audit.
- **Failure mode: a change the fingerprint misses.** A rewritten rubric changes what a verdict means and leaves the fingerprint alone. The rule is that such a change bumps the version, and nothing enforces it.
