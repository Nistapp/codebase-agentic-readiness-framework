# 0013. Skills Ship Through a Distribution Repository That Only the Release Workflow Writes

## Context

The two skills, `agentic-readiness-audit` and `agentic-readiness-implement`, must install with one command in each
popular agentic harness. Each installer reads a git repository, not a release zip. Claude Code and GitHub Copilot CLI
add a marketplace from `owner/repo`. `gh skill install` and `npx skills add` copy `skills/<name>/`. Gemini CLI
installs from a git URL.

This source repository is a poor install source. Its default branch, `dev`, holds unreleased work
([ADR 0002](0002-dev-integrates-main-releases.md)). `gemini skills install` cannot pin a ref (only
`gemini extensions install` can, with `--ref`), and `gh skill` takes the default branch when the repository has no
release. `npx skills` also searches `.claude/skills/`, so it would offer the
pointer skills there. The skills are built output: [`build_skills.py`](../../../dev/build_skills.py) rewrites each
recipe into a bundle.

An installer also copies one skill on its own, into a folder of its choice: `~/.claude/skills/`, `~/.agents/skills/`
or a plugin cache path. A skill cannot count on its sibling being beside it.

## Decision

1. **A separate distribution repository.** The built skills are published to `Nistapp/agentic-readiness-skills`.
   Only the release workflow, [`release.yml`](../../../.github/workflows/release.yml), writes it. Each publish
   replaces the whole tree and tags it `vX.Y.Z`, the tag of the source release. The repository is output only:
   nobody edits it by hand, and every change starts in this repository.
2. **One neutral tree plus generated adapters.** `python3 dev/build_skills.py --dist DIR` writes the tree:
   the pages, `LICENSE`, the plugin icon, `skills/<name>/` for each skill, and one small manifest per harness
   that needs one. The pages are written by hand in [`docs/published-skills/`](../../published-skills/README.md), in the
   layout of the tree, and copied byte for byte. Only `docs/install.md` is generated, because its commands hold the
   release version. No skill holds a harness-specific path or key. The layout and the adapter list are in
   [`tools-cli.md`](../../reference/tools-cli.md#build_skillspy).
3. **One data file drives every manifest.** The `distribution` key of
   [`dev/skill-bundles.json`](../../../dev/skill-bundles.json) holds the plugin metadata once. The version comes
   from the release manifest ([ADR 0008](0008-one-release-version-and-current-schemas-only.md)). The tree is
   byte-reproducible from the tag.
4. **Each skill stands alone.** The implement skill carries its own copy of the engine, so it runs when installed
   without the audit skill. Each engine check pack is one plain-text `.py` module (`audit/rules/checks/<pack>.py`),
   which keeps every file under Anthropic's 256 KiB per-file plugin directory limit and every skill well under
   Claude's 200-file ZIP upload limit.
5. **Names.** The plugin is `agentic-readiness` and the marketplace is `nistapp`, so Claude Code installs
   `agentic-readiness@nistapp`. The skill names stay `agentic-readiness-audit` and `agentic-readiness-implement` in
   every installer and every doc.
6. **Credentials.** The workflow pushes with a token of the release app, the GitHub App that release-please already
   uses. The token lasts one hour and can write to the distribution repository only. The organisation has deploy
   keys switched off, and the app adds no new secret. The repository variable `DIST_PUBLISH` turns publishing on:
   until it is `required`, the publish job is skipped and the release still succeeds. Once it is `required`, any
   failure fails the job, so a broken set-up is never skipped in silence.
7. **Provenance.** The published commit carries no signed provenance of its own. Its message names the source
   repository, the tag and the source commit. Anyone can rebuild the tree from that tag and compare. The release
   zips keep the signed provenance and stay the verified, offline install path
   ([`install-the-skills.md`](../../how-to/install-the-skills.md)).
8. **Pointer skills stay in the source repository.** The two skills in `.claude/skills/` serve a clone of this
   repository. They never reach the distribution tree;
   [`test_skill_dist.py`](../../../dev/tests/skill_dist_tests/test_skill_dist.py) proves it. Point a git installer
   at the distribution repository, never at this one.

The diagram shows what each release produces and where the installers read from.

```mermaid
flowchart LR
    S["Source repository, tag vX.Y.Z on main"] --> R["release.yml"]
    R --> Z["Release zips, checksums, provenance"]
    R --> T["build_skills.py --dist: the distribution tree"]
    T --> D["Distribution repository Nistapp/agentic-readiness-skills, same tag"]
    D --> H["One-command installers of each harness"]
```

What exists now: the build of the tree, `build_skills.py --dist`, the publish job and their tests. The distribution
repository `Nistapp/agentic-readiness-skills` is live with its tag and branch rulesets, the release app can write to
it, and `DIST_PUBLISH` is set to `required` so each release publishes the tree.

## Alternatives Considered

| Alternative | Why it is rejected |
| --- | --- |
| Commit the built bundles in this repository under `skills/` | Installers would read `dev`, which holds unreleased work, and `npx skills` would also offer the pointer skills. |
| A marketplace file whose plugin source is an `archive` pointing at a release zip | It serves a marketplace only; `gh skill`, `npx skills` and Gemini CLI install from a git tree, not a zip. |
| The implement skill loads the engine from the audit skill beside it | An installer may place one skill alone, or the two in different folders. |
| Push with `GITHUB_TOKEN` | It can write only to the repository that runs the workflow. |
| Sign the published commit or attach provenance to it | It needs a new permission. The byte-reproducible tree and the signed zips already let anyone check it. |

## Consequences

### Positive

- One command installs both skills in each harness that has an installer, pinned to a release tag.
- A harness is added by one small generator in [`skill_dist.py`](../../../dev/skill_dist.py) and one test.
- Users never install unreleased work or the pointer skills.

### Negative / Trade-offs

- The release app gets write access to a second repository. Its private key now serves two workflows.
- The engine ships twice. The implement skill is about 1.2 MB larger.
- The published commit is checked by a rebuild, not by a signature.
- Two repositories carry the same tag, and each release writes both.
