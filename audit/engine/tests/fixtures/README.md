# Test fixtures

One directory per check id, each a **minimal repository that fails exactly that check and nothing else**.
The catalogue's § Adding a Check makes this a merge requirement: no fixture, no check.

Current state: the fixture matrix is complete and consolidated by `../test_fixture_matrix.py`, which
carries one explicit expected verdict per fixture and asserts the positive fixtures collectively pass
every scoreable check. The `AGT` content-contract checks (`AGT-03`, `04`, `06`, `07`, `09`, `12`, `13`) and
`AGT-05` are exercised by `../packs/agt/test_agt_pack.py` and `../packs/cmd/test_cmd_pack.py`, and `AGT-13`'s other
verdicts by `../packs/agt/test_agt13_conventions.py`. Each fixture that `test_agt_pack.py` runs, and
`governed-minimal`, holds a short `CONVENTIONS.md`, so that it does not also fail `AGT-13`; the earlier `AGT` checks
(`01`, `02`, `08`, `10`) now have their own fixtures below. The `EXEC` checks (`EXEC-01`…`08`) are
exercised by `../packs/exec/test_exec_pack.py` (and `EXEC-08` by `../packs/exec/test_exec08_inline_versions.py`); the `CMD` checks (`CMD-01`…`04`) by `../packs/cmd/test_cmd_pack.py`; and
the `SEC` checks (`SEC-01`…`03`) by `../packs/sec/test_sec_pack.py`, against the fixtures below. The `DOC` and
`NAV` checks (`DOC-01`…`05`, `NAV-01`…`05`) are exercised by `../packs/doc_nav/test_doc_nav_pack.py`. The `TOOL`
checks (`TOOL-01`…`06`) are exercised by `../packs/tool/test_tool_pack.py`; the `CI` checks (`CI-01`…`03`) by
`../packs/ci/test_ci_pack.py`; the `TST` checks (`TST-01`…`05`) by `../packs/tst/test_tst_pack.py`; the `BASE` checks
(`BASE-01`…`04`) by `../packs/base/test_base_pack.py`, with the ratchet exercised end to end by
`../test_ratchet.py`; the `CON` checks (`CON-02`, `CON-03`) plus the `CON-04` emitter by
`../packs/con/test_con_pack.py`; and the `HYG` checks (`HYG-01`…`11`, `13`, scored since ruleset `2026-12-04.6`) by
`../packs/hyg/test_hyg_pack.py`, with `HYG-13`'s other verdicts in `../packs/hyg/test_hyg13_contributing.py`.

A fixture is correct for the runner it names, not only for the engine. `../packs/cmd/test_make_fixtures.py` runs
`make -n -f <fixture>/Makefile check` on every fixture that has a `Makefile`, when `make` is installed, and requires
success for all but `cmd-01-make-parse-error`, which it requires Make to refuse with the message the engine reports.

## Convention

```
fixtures/
  agt-01-missing/            no instruction file at all           -> AGT-01 FAIL
  agt-01-stub/               AGENTS.md present, 80 characters     -> AGT-01 FAIL (stub)
  agt-01-mis-cased/          agents.md only                       -> AGT-01 PARTIAL (case)
  agt-01-shadowed/           AGENTS.md + AGENTS.override.md       -> AGT-01 PARTIAL (override)
  agt-01-nested-only/        .junie/AGENTS.md only, no root AGENTS.md -> AGT-01 PARTIAL (nested only)
  agt-01-marker-words-in-prose/ a finished AGENTS.md that says "placeholder", "TODO" and "TBD" in sentences -> AGT-01 PASS
  agt-02-uncovered/          two declared workspaces, one AGENTS.md -> AGT-02 PARTIAL
  agt-03-incomplete/         docs/ named, no style guide or scratch contract -> AGT-03 PARTIAL
  agt-04-missing/            no definition-of-done section        -> AGT-04 FAIL
  agt-06-thin/               one boundary rule naming a real path -> AGT-06 PARTIAL
  agt-07-missing-deny/       prohibitions cover tests only        -> AGT-07 PARTIAL
  agt-08-competitor/         AGENTS.md + CLAUDE.md                -> AGT-08 FAIL
  agt-08-copilot-instructions/ AGENTS.md + .github/copilot-instructions.md -> AGT-08 FAIL
  agt-08-cursor-rule-flat/   AGENTS.md + .cursor/rules/project.mdc -> AGT-08 FAIL
  agt-09-no-release/         branches stated, no release boundary -> AGT-09 PARTIAL
  agt-09-ruleset-branch-unnamed/ a ruleset protects staging, AGENTS.md does not name it -> AGT-09 PARTIAL
  agt-12-no-rules/           no rules for writing to people       -> AGT-12 FAIL
  agt-12-three-elements/     reader, report and decision only     -> AGT-12 PARTIAL
  agt-13-no-conventions/     no conventions file or section       -> AGT-13 FAIL
  agt-10-deferred/           AGENTS.md defers to CONVENTIONS.md   -> AGT-10 FAIL
  agt-10-deferred-dot-folder/ AGENTS.md defers to `.agents/rules.md`, which no config names -> AGT-10 FAIL
  agt-10-pointer-dot-folder/ opencode.json points at `./.rules/agent-rules.md`, which exists -> AGT-10 PASS
  agt-10-pointer-glob-top-level/ opencode.json points at `guides/**/*.md`; the only match is `guides/agent-rules.md` -> AGT-10 PASS
  agt-05-verbs-named-not-resolved/ AGENTS.md names all verbs, no runner -> AGT-05 PARTIAL
  agt-05-ok/                 all verbs named and resolved on a runner -> AGT-05 PASS
  cmd-01-missing-verb/       six of seven verbs, security missing -> CMD-01 FAIL
  cmd-02-weak-check/         check runs only lint, not the gate   -> CMD-02 FAIL
  cmd-03-divergent/          Makefile composes its own check      -> CMD-03 FAIL
  cmd-04-write-in-check/     check invokes the writing format verb -> CMD-04 FAIL
  cmd-ok-npm/                all seven verbs as npm scripts        -> CMD-01…04 PASS
  cmd-ok-make/               all seven verbs as Makefile targets, `format\:check` escaped -> CMD-01…04 PASS
  cmd-ok-make-prereqs/       `check` composes the verbs through its prerequisites -> CMD-01…04 PASS
  cmd-ok-make-alias/         `format-check`, the alias, in place of `format\:check` -> CMD-01…04 PASS
  cmd-ok-root-make-nested-template/ root Makefile with all seven verbs, `templates/package.json` beside it -> CMD-01…04 PASS; the templates are set aside (ADR-0008)
  carried-jvm-example-package/ a Gradle application in package `com.example.demo`, a JUnit test, `examples/` and `src/main/resources/templates/` -> NAV-02, TST-01, TST-03 PASS; only `examples` and the resources `templates` are set aside (ADR-0008)
  layout-app-per-folder/     two apps (`web/`, `api/`), each with its own manifest, lockfile, Jest coverage floor and `.env.example`, no root manifest; a CI script beside `scripts/ci/env.example`; `api/docker/Dockerfile.dev` (needs git) -> NAV-01 PARTIAL (two candidate components), AGT-02, BASE-04, EXEC-02, EXEC-03, EXEC-04 PASS
  cmd-01-make-parse-error/   unescaped `format:check:`, which GNU Make refuses -> CMD-01 FAIL, CMD-02…04 UNKNOWN
  cmd-01-nested-makefile-only/ the only Makefile is `tools/Makefile`, which is no runner (root only) -> CMD-01…04 UNKNOWN, no finding cites it
  cmd-01-nested-gradle-only/ the only Gradle build and wrapper are under `tools/app/`, which is no runner (root only) -> CMD-01…04 UNKNOWN, no finding cites it
  cmd-01-nested-maven-only/  the only Maven build and wrapper are under `tools/app/`, which is no runner (root only) -> CMD-01…04 UNKNOWN, no finding cites it
  cmd-ok-pyproject-poe/      `format-check`, the pyproject task runners' spelling -> CMD-01…04 PASS
  cmd-ok-gradle/             `formatCheck` registered and wired into the built-in `check` -> CMD-01 PASS, CMD-02 PASS
  cmd-ok-maven/              Spotless, Checkstyle and dependency-check declared, the lifecycle phases -> CMD-01 PASS, CMD-02 UNKNOWN
  cmd-01-maven-no-formatter/ a plugin goal named `check`, and no formatter plugin -> CMD-01 FAIL, CMD-02 UNKNOWN
  sec-01-tracked-env/        tracked .env, comprehensive ignore (needs git) -> SEC-01 FAIL
  sec-01-excluded-env/       tracked `vendor-samples/.env`, ignored by rule (needs git) -> SEC-01 FAIL; `--exclude 'vendor-samples/*'` -> PASS
  sec-01-tracked-ignored-env/ `config/prod.env` force-added past a `*.env` rule (needs git) -> SEC-01 FAIL, SEC-03 PASS
  sec-03-tracked-ignored-key/ `server.key` force-added past a `*.key` rule (needs git) -> SEC-03 FAIL, SEC-01 PASS
  sec-02-key-shaped/         synthetic sk- value in a source file (needs git) -> SEC-02 FAIL
  sec-03-thin-ignore/        ignore rules cover no secret shapes   -> SEC-03 FAIL
  sec-03-ok-negated-exception/ every shape ignored, `!public.crt` re-includes one certificate -> SEC-03 PASS (ADR-0009)
  sec-02-expression-assignment/ names and lookups assigned to token, password and the like, in source -> SEC-02 PASS
  sec-02-env-reference/      api_key, password and token that name an environment variable or a secret store -> SEC-02 PASS
  sec-01-ok/                 .env present but untracked + ignored (needs git) -> SEC-01…03 PASS
  sec-04-no-scanner/         a CI workflow and npm scripts, but no secret scanner runs anywhere -> SEC-04 FAIL
  sec-04-ok-ci-script/       the same, plus a CI step `npm run secrets` that runs secretlint -> SEC-04 PASS
  exec-01-unpinned/          node project, no toolchain pin       -> EXEC-01 FAIL
  exec-01-nested-go-unpinned/ a nested go.mod with no go directive -> EXEC-01 FAIL
  exec-01-sibling-module-unpinned/ one go.mod pins Go, its sibling does not -> EXEC-01 PARTIAL
  exec-01-python-source-only/ a standard-library-only Python tool, no manifest, no pin -> EXEC-01 FAIL, EXEC-02 UNKNOWN
  exec-01-php-version-file/  a composer.json with no php key, pinned by .php-version -> EXEC-01 PASS
  exec-01-php-unpinned/      a composer.json with no php key, no .php-version -> EXEC-01 FAIL
  exec-01-nested-composer-unpinned/ the root composer.json pins PHP, a nested one does not -> EXEC-01 PARTIAL
  exec-01-tool-versions-only/ ruby, dotnet and jvm pinned only by .tool-versions lines -> EXEC-01 PASS
  exec-01-tool-versions-go/  a go.mod with no go directive, pinned by a .tool-versions go line (mise) -> EXEC-01 PASS
  exec-02-no-lockfile/       node project, no lockfile (needs git) -> EXEC-02 FAIL
  exec-02-nested-lockfile/   a tracked lockfile in `packages/app` out of step with the manifest beside it (needs git) -> EXEC-02 FAIL
  exec-02-lockfile-no-manifest/ a tracked lockfile in `apps/web` with no manifest beside it (needs git) -> EXEC-02 PARTIAL, one finding
  exec-03-no-setup/          node project, no setup path          -> EXEC-03 FAIL
  exec-03-readme-no-extension/ the root README is `README`, no extension, and fences the install -> EXEC-03, HYG-01 PASS
  exec-03-devcontainer-subfolder/ the only setup path is `.devcontainer/node/devcontainer.json`, a layout the dev container spec reads -> EXEC-03 PASS
  exec-04-missing-env/       source reads an undeclared env var    -> EXEC-04 FAIL
  exec-04-reincluded-example/ `.env.*` ignored, `!.env.example` re-includes the template -> EXEC-04 PASS
  exec-04-anchored-ignored-dir/ `/scratch/` ignored; its untracked file reads an undeclared key (needs git) -> EXEC-04 PASS
  exec-04-nested-ignored-dir/ `tools/.gitignore` ignores `cache/`; its untracked file reads an undeclared key (needs git) -> EXEC-04 PASS
  exec-05-generated/         tracked generated file, no header (needs git) -> EXEC-05 FAIL
  exec-05-committed-dist/    tracked `dist/app.min.js`, and `build/x.class` force-added past the fixture's `build/` ignore rule (needs git) -> EXEC-05 FAIL
  exec-05-build-script/      a hand-written `build/release.sh`, tracked, not ignored (needs git) -> EXEC-05 PASS
  exec-06-broken-command/    README runs an npm script that is not declared -> EXEC-06 FAIL
  exec-07-dual-lint/         .eslintrc.json + biome.json compete  -> EXEC-07 FAIL
  exec-07-dual-python-types/ mypy.ini + pyrightconfig.json, typecheck runs pyright -> EXEC-07 FAIL
  exec-08-inline-version/    an npm script runs `npx eslint@9.0.0`, no manifest holds it -> EXEC-08 FAIL
  exec-08-duplicate-pin/     the same script, eslint 9.0.0 also in devDependencies -> EXEC-08 PARTIAL
  exec-ok/                   the smallest node repository passing every EXEC check (needs git)
  doc-01-empty/              docs/ present, no markdown page      -> DOC-01 PARTIAL
  doc-02-no-style-guide/     docs/ present, no STYLE_GUIDE.md     -> DOC-02 FAIL
  doc-02-no-plain-language-or-form/ doc-nav-ok with a named STYLE_GUIDE.md that has no plain-language or form section -> DOC-02 PARTIAL
  doc-02-ok-claude-md-fallback/ no AGENTS.md; CLAUDE.md names docs/STYLE_GUIDE.md -> DOC-02 PASS
  doc-03-tracked-artefacts/  artefacts/ ignored but force-added (needs git) -> DOC-03 FAIL
  ignore-ok-nested-gitignore/ `artefacts/.gitignore` holds `*` and re-includes itself and its README (needs git) -> DOC-03, CON-03 PASS (ADR-0009)
  doc-04-adr-unindexed/      an ADR with no index                 -> DOC-04 PARTIAL
  doc-04-adr-tombstone/      an indexed ADR marked superseded      -> DOC-04 PARTIAL
  doc-04-ok-parent-index/    docs/adr/ has no index; the parent docs/index.md lists the ADR -> DOC-04 PASS
  doc-05-long-sentences/     two thirds of the docs' sentences over 25 words -> DOC-05 FAIL
  nav-01-no-manifest/        source but no build manifest         -> NAV-01 UNKNOWN
  nav-01-nested-manifest-only/ no root manifest, only `tools/lint/package.json` -> NAV-01 UNKNOWN
  nav-02-no-entry/           node manifest with no entry point    -> NAV-02 FAIL
  nav-02-main-guard-only/    python library, only a guarded helper script -> NAV-02 FAIL
  nav-03-red-flags/          a checked-in binary and a minified asset -> NAV-03 PARTIAL
  nav-05-methods/            python methods, a multi-line signature, a file that does not parse, a test file -> NAV-05 PARTIAL (6 of 8)
  doc-nav-ok/                the smallest repository passing every scored DOC/NAV check
  tool-01-no-formatter/      node project, no formatter config or verb -> TOOL-01 FAIL
  tool-02-no-linter/         node project, no linter config or verb  -> TOOL-02 FAIL
  tool-03-nonstrict-ts/      tsconfig.json strict: false             -> TOOL-03 PARTIAL
  tool-04-no-audit-verb/     node project, no dependency-audit verb -> TOOL-04 FAIL
  tool-04-local-only-audit/  npm run security runs npm audit, no CI step runs it -> TOOL-04 PARTIAL
  tool-04-make-security-no-audit/ make security runs a prerequisite that expands to a secrets scan, no dependency audit -> TOOL-04 PARTIAL
  tool-05-unwired-hooks/     .husky/ present but never referenced   -> TOOL-05 PARTIAL
  tool-05-husky-helpers-only/ only husky's own `.husky/_/husky.sh`, no hook -> TOOL-05 FAIL
  tool-05-githooks-helpers-only/ only `.githooks/lib/common.sh`, which git never runs as a hook -> TOOL-05 FAIL
  tool-05-noop-hooks/        `core.hooksPath hooks` wired, its pre-commit only guards the branch and prints -> TOOL-05 FAIL
  tool-06-no-commit-rule/    wired hooks, no commit-message rule    -> TOOL-06 FAIL
  tool-06-local-only-commit-rule/  commit-msg hook, no CI step     -> TOOL-06 PARTIAL
  tool-06-ci-only-commit-rule/     PR-title check in CI, no hook   -> TOOL-06 PARTIAL
  tool-07-no-branch-guard/   wired lefthook, no protected-branch guard -> TOOL-07 FAIL
  tool-07-guard-no-exit/     wired lefthook guard reads the branch but only warns, no non-zero exit -> TOOL-07 PARTIAL
  tool-ok-node/              the smallest node repository passing every TOOL check (hook and CI step)
  ci-01-no-pr-trigger/       workflow without a pull-request trigger -> CI-01 PARTIAL
  ci-01-nested-workflow-only/ the only workflow is `.github/workflows/reusable/ci.yml`, which GitHub never runs -> CI-01 FAIL
  ci-02-parity-break/        CI runs a framework verb with no local script -> CI-02 FAIL
  ci-03-ci-only-step/        CI runs `npm run deploy` with no local script -> CI-03 FAIL
  ci-05-no-workflow-lint/    workflows exist and no linter checks them -> CI-05 FAIL
  ci-05-ci-only-lint/        actionlint runs only as a CI action -> CI-05 PARTIAL
  ci-ok-gh/                  a PR-triggered GitHub workflow calling the local verbs, actionlint local
  tst-01-no-suite/           test files but no resolvable test verb -> TST-01 PARTIAL
  tst-03-skip-markers/       a suite with skip/todo markers -> TST-03 PASS (non-zero census)
  tst-04-no-fastpath/        docs show the full suite only -> TST-04 FAIL
  tst-05-no-coverage/        suite and fast path, no coverage config -> TST-05 FAIL
  base-01-no-baseline/       tooling but no committed baseline       -> BASE-01 FAIL
  base-02-no-count/          baseline + tooling, no numeric budget    -> BASE-02 PARTIAL
  base-03-no-ratchet/        baseline committed but never compared    -> BASE-03 FAIL
  base-04-no-coverage-floor/ ratchet present, no coverage threshold   -> BASE-04 FAIL
  base-04-zero-floor/        vitest thresholds all zero, an 80 commented out -> BASE-04 FAIL
  base-ok/                   baseline + budget + ratchet + floor      -> BASE-01…04 PASS
  con-01-names-existing-paths/ the "Do Not Do" section names `docs/`, which exists -> CON-01 PASS
  con-01-names-missing-paths/  it names `legacy/` and `*.bak`, which match nothing    -> CON-01 PARTIAL
  con-01-names-no-path/        it names no path in a code span                        -> CON-01 FAIL
  con-02-unprotected-tests/  the "Do Not Do" section names `docs/`, not `tests/`  -> CON-02 FAIL
  con-02-protected/          the "Do Not Do" section names `tests/`                -> CON-02 PASS
  con-02-partly-protected/   it names `tests/` but not `e2e/test/`                 -> CON-02 PARTIAL
  con-02-no-test-directory/  it names `docs/`; the repository has no test directory -> CON-02 UNKNOWN
  con-02-no-prohibitions-section/ AGENTS.md has no such section; `tests/` exists   -> CON-02 UNKNOWN
  con-02-specs-are-not-tests/ `specs/` holds feature specifications, `tests/` is named -> CON-02 PASS
  con-03-artefacts-not-ignored/ artefacts/ present, no ignore rule      -> CON-03 FAIL
  hyg-01-placeholder-readme/ README is a TODO stub                      -> HYG-01 FAIL
  hyg-06-placeholder-security/ SECURITY.md still holds TODO(owner) for the mailbox and the response time -> HYG-06 FAIL
  hyg-08-release-notes-only/ RELEASE_NOTES.md lists versions only: no steps, no versioning rule, no releaser -> HYG-08 FAIL
  hyg-09-uncovered-ecosystem/ package.json, a Dependabot file with only a pip entry -> HYG-09 PARTIAL
  hyg-09-target-branch-trap/ the npm entry sets target-branch and ignore -> HYG-09 PARTIAL
  hyg-10-no-license/         real README, no LICENSE at the root         -> HYG-10 FAIL
  hyg-10-licence-pending/    no LICENSE; the README says "Choose a license" as a step -> HYG-10 UNKNOWN
  hyg-11-no-source-branch-check/ rulesets for dev and main, no workflow reads the source branch -> HYG-11 PARTIAL
  hyg-13-thin-contributing/  CONTRIBUTING.md with no setup pointer, gate or workflow rules -> HYG-05 PASS, HYG-13 FAIL
  hyg-minimal/               no hygiene artifacts at all                 -> HYG-01…10 FAIL, HYG-11 and HYG-13 UNKNOWN
  hyg-ok/                    every hygiene artifact, committed once      -> HYG-01…11, HYG-13 PASS
  idx-01-no-mcp-config/      package.json, no code-index server registered in any harness config -> IDX-01 FAIL
  idx-01-user-level-only/    package.json, no project config; its test seeds a user-level opencode.json naming the server -> IDX-01 PARTIAL (FAIL without the seeded HOME)
  idx-02-no-index/           opencode.json registers the server; the isolated HOME holds no index store -> IDX-02, IDX-03 UNKNOWN (machine-local)
  stack-dotnet/              a .csproj with nullable on, global.json pinning the SDK, Program.cs, no packages.lock.json (needs git) -> EXEC-01, NAV-01, NAV-02, TOOL-03 PASS; EXEC-02 FAIL
  stack-dotnet-locked/       stack-dotnet plus one PackageReference and the tracked root packages.lock.json that records it (needs git) -> EXEC-01, EXEC-02, NAV-01, NAV-02, TOOL-03 PASS
  stack-gradle-wrapper-readme/ a Gradle application with gradlew; its README runs `./gradlew build` and `./gradlew test` (needs git) -> EXEC-01, EXEC-06, NAV-02 PASS; EXEC-02 FAIL (no gradle.lockfile)
  stack-just-inline-version/ a pinned and locked Cargo project whose justfile runs `cargo install cargo-deny@0.16.1`, which no manifest holds (needs git) -> EXEC-08 FAIL; EXEC-01, EXEC-02 PASS
  stack-maven-wrapper-readme/ a Maven application with mvnw; its README runs `./mvnw package` and `./mvnw test` (needs git) -> EXEC-01, EXEC-06, NAV-02 PASS; EXEC-02 FAIL (Maven has no lockfile)
  stack-php-composer/        composer.json, a tracked composer.lock, public/index.php (needs git) -> NAV-01, NAV-02 PASS; EXEC-02 PARTIAL (the lock is not compared); EXEC-01 PASS (composer.json require.php)
  stack-python-uv-inline-version/ a uv project with a tracked root uv.lock; its Makefile runs `uvx ruff@0.6.9`, which no manifest holds (needs git) -> EXEC-08 FAIL; EXEC-01, EXEC-02, NAV-02 PASS
  stack-ruby-bundler/        Gemfile, a tracked Gemfile.lock, .ruby-version, a Rack config.ru (needs git) -> EXEC-01, NAV-01, NAV-02 PASS; EXEC-02 PARTIAL (the engine does not compare a Gemfile.lock with its Gemfile)
  stack-rust-cargo/          Cargo.toml, a tracked Cargo.lock, rust-toolchain.toml, src/main.rs (needs git) -> EXEC-01, EXEC-02, NAV-02 PASS
  governed-minimal/          the smallest repository that passes every implemented AGT content check, plus its cross-pack neighbours exercised by the matrix test
```

An empty directory cannot be checked in — git does not track them — so the empty-repository case is
built at runtime by `test_empty_directory_reports_nothing_and_does_not_crash`.

Two rules for a fixture:

1. **One defect per fixture.** A fixture that fails three checks cannot tell you which rule broke.
2. **Checked in, not generated** — except the positive fixture below, which must not be a copy.

## The positive fixture

`python-agentic-bootstrap` (`greenfield/bootstrap/bootstrap.py` in this repository) is the positive fixture: the
test runs it in every run, CI included. A freshly scaffolded project is Phase-1-complete by
construction, so it must score 1.0 with zero blockers. Generate it in the test run rather than vendoring a copy —
a vendored copy stops being evidence the moment the scaffolder changes.

> [!IMPORTANT]
> If a scaffolded project ever fails this audit, one of the two tools is wrong. That is a defect worth catching
> immediately, not a false positive to be tuned away. See
> [Scan Engine & Tiering](../../docs/architecture/contributor-deep-dive/01-scan-engine-and-tiering.md) § 9.
