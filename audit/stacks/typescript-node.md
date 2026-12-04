# TypeScript and Node

> Follows the anatomy in [`README.md`](README.md). Covers npm, pnpm and Yarn on Node; a framework
> section (NestJS) is added under its own heading, not a separate file (the README's
> [scope note](README.md#stack-profiles)). `shipped`, per `run_context.stack_profile`
> ([§4 Shipped versus derived](README.md#4-shipped-versus-derived)).

---

## Detection signals

`facts.json`'s `stack` section already read this. `ecosystems: ["node"]` comes from a `package.json`
anywhere in the tree. `package_managers` comes from a lockfile anywhere in the tree. `package-lock.json`
or `npm-shrinkwrap.json` names npm, `pnpm-lock.yaml` pnpm and `yarn.lock` yarn. `bun.lock` (text, Bun's
default since 1.2) or `bun.lockb` (binary) names bun.
`test_frameworks` comes from `vitest.config.*` or `jest.config.*`, and `ci_providers` from
`.github/workflows/*.yml` at the repository root. A multi-component repository with a
`package.json` and a lockfile in each component but none at the root reads `ecosystems: ["node"]` and
its package managers correctly (neither signal has a folder depth). Its `package_managers` can then
list more than one manager, one per component — say which component uses which rather than reading
the list as one project's choice.

## Command-surface map

The authoritative runner is `package.json`'s `scripts` (`spec/command-surface.md`'s own table); every
verb keeps its own name, including `format:check` — the colon is a legal npm script name, so none of
the Make/Gradle/pyproject aliases apply here. Typical realisation on a repository that already uses the
seven verbs: `format` → `prettier --write .`, `format:check` → `prettier --check .`, `lint` → `eslint`
(a bare `tsc`/`tsc --noEmit` re-run under `lint` is not a linter, see TOOL-02), `typecheck` → `tsc
--noEmit`, `test` → the detected runner (`vitest run` / `jest`), `check` → `format:check && typecheck
&& test` in that order, `security` → `npm audit --audit-level=high` (`pnpm audit`/`yarn npm audit` for
the other managers). `npm run <verb>` invokes any of them (`npm test` for `test` alone); `pnpm run
<verb>`; `yarn <verb>`.

## Tooling options

Formatter: Prettier (`.prettierrc*`, or `package.json`'s `"prettier"` key). Linter: ESLint, flat config
(`eslint.config.*`) by default since ESLint 9, with the legacy `.eslintrc*` format (or `package.json`'s
`"eslintConfig"` key) still read on an older repository — all three forms are current engine signals
(§Verified) — alternatives you may find: Biome, as a combined formatter and linter, replacing both the
Prettier and ESLint rows; its ecosystem does not run ESLint's own plugins, so a repository with
plugin-dependent rules keeps a minimal ESLint config alongside it rather than switching outright. Type
checker: `tsc` reading `tsconfig.json`'s `compilerOptions.strict`. Test runner: Vitest or Jest, both
seen across the corpus (§Verified) — a third option, Node's own built-in test runner, is untested here.
Dependency scanner: the package manager's own `audit` command; Snyk is an alternative that pins a fixed
severity threshold in config rather than a CLI flag. `audit-ci` is not offered: it has had no stable release
since 2024-07-03 ([tool currency](../../implement/tool-choice.md#tool-currency)). Hook manager: Husky +
lint-staged (`prepare: husky`), or simple-git-hooks; lefthook when there is no root `package.json`. Husky has
had no stable release since 2024-11-18, so the tool currency rule applies. A repository that runs Husky keeps
it. A new setup offers it only with the owner's recorded reason. Commit rule:
commitlint in `.husky/commit-msg`, and `npx commitlint --from <base> --to <head>` in CI
(`TOOL-06`). Branch guard (`TOOL-07`): a `git branch --show-current` check at the top of
`.husky/pre-commit`. Dependency updates: Dependabot `package-ecosystem: npm` (npm, Yarn and
pnpm lockfiles) or `bun`; Renovate's `npm` manager. Language-server inputs (`register-index`, advisory): a
`tsconfig.json` per package, or project references from the root one.

## Execution determinism

Pin Node with `package.json`'s `engines.node` (the shallowest pin; a `>=` range is accepted by EXEC-01
but a `.nvmrc`/`.tool-versions` exact version is stronger and preferred for a freshly adopted
repository) — none of the three profile repos committed an `.nvmrc`, all three used `engines.node`
alone. The lockfile matching the declared package manager (`package-lock.json` for npm, etc.) must be
git-tracked at the repository root; `npm ci`/`pnpm install --frozen-lockfile`/`yarn install
--immutable` is the non-interactive setup path (EXEC-03), never a bare `install`. Tool versions (`EXEC-08`) go
in `devDependencies`, so `npx <tool>` resolves the locked one; `npx <tool>@1.2.3` in a script or workflow is
invisible to Dependabot.

## CI idiom

GitHub Actions is the provider seen in all three repositories: `actions/checkout`, then
`actions/setup-node` with `node-version` pinned to the same major as `engines.node` and `cache: npm`
(or the matching `pnpm`/`yarn` cache key), then `npm ci`, then `npm run check` (or the repository's own
`check` script) as the one gate job calls. A matrix across `ubuntu-latest`/`macos-latest`/
`windows-latest` was seen in one repository (§Verified) and is a strong signal, not a requirement. Workflow
lint (`CI-05`): a `lint:workflows` script running actionlint and zizmor together, called from the Husky
pre-commit hook and in CI.
Dependency audit (`TOOL-04`): a `security` job that runs `npm run security`, beside the `check` job.
Release provenance (optional, `add-repo-hygiene` step 6): `npm publish --provenance` from the CI job.

## Baseline / ratchet

None of the three repositories carries a formal baseline file for this stack (`BASE-01` reads `FAIL` or
`UNKNOWN` on all three, not verified further here — out of this leaf's scope). ESLint has no built-in
baseline format; the common no-new-violations pattern is a committed suppression file an incremental
run writes once (`eslint --max-warnings=0` on changed files only, enforced in CI, with a separate,
unenforced full-repo run) or an `overrides` block that lowers severity for files not yet migrated to a
stricter ruleset. A `tsconfig.json` migrating to `strict` can ratchet file by file through `exclude` or
per-file `// @ts-strict-ignore`-style comments as each file is proven strict, rather than flipping the
flag repository-wide at once.

Coverage: Jest's `coverageThreshold` (Vitest's `coverage.thresholds`) is the floor; Create React App passes it
through the `jest` key in `package.json`. `BASE-04` reads every `package.json` (a `jest` key in an app's own
manifest included) and `jest.config.*`/`vitest.config.*` at any depth. ESLint 9.24 and newer
have a native baseline, `eslint-suppressions.json`. The implement playbook
`add-baselines-and-ratchet` covers both.

Prose (`DOC-05`): the `establish-docs-contract` prose check is a stdlib Python script, copied under the
repository's own licence. It needs Python 3.11 or newer where it runs (GitHub's Ubuntu runners carry it); wire it as
an npm script (`"docs:prose": "python3 scripts/docs_prose_check.py ..."`) beside `markdownlint-cli2`.

## Boundaries

None of the three repositories uses npm/pnpm/yarn workspaces (each is a single package, or — in one
case — two unrelated packages composed only through Docker, not an npm workspace),
so workspace-boundary enforcement is untested here. Where workspaces are used, `eslint-plugin-import`'s
`no-restricted-paths`, or `eslint-plugin-boundaries`, encodes which workspace may import which; `tsconfig.json`'s `paths` aliases express the same boundary for the type checker, but alone enforce
nothing — an alias without a matching lint rule is not a boundary, only a convenience import path.

## Engine coverage

Reliable as the engine reads it: `CMD-01`/`CMD-02` (the npm-scripts runner resolver, `_common`, reads
`package.json` scripts directly and completely); `TOOL-01`–`TOOL-03` (Prettier/ESLint/`tsconfig.json`
strict are all in the engine's fixed filename and key lists); `EXEC-01`/`EXEC-02` (`engines.node` and
its lockfile names are read directly). A Bun lockfile is found but not compared with the manifest, so a Bun
project reads `EXEC-02` `PARTIAL` at best. Needs independent agent verification: `TOOL-02` when the
"linter" verb is actually a `tsc`/formatter re-run under another name (the engine credits only a real
linter config, but a human-readable script name can still mislead a quick read); `EXEC-02` on a
multi-component repository, where a lockfile that exists only inside one component reads correctly as
`PASS` for that component but the engine's own root-only manifest comparison leaves consistency
`PARTIAL` — confirm by reading which component the finding actually names, not the repository as a
whole.

## Pitfalls

A `package-lock.json` listed in a component's own `.gitignore` is a real, observed failure mode in this
corpus (two of four Node projects checked): `EXEC-02` correctly reads `FAIL` ("untracked"), not a false
positive — the project genuinely cannot reproduce an install deterministically from git alone. A
Create-React-App-based component (`react-scripts`) ships with only `start`/`build`/`test` in
`package.json` and no `format`, `lint`, `typecheck`, `check` or `security` script at all — `CMD-01`'s
`FAIL` here is accurate, not an engine gap, and the remediation is to add the missing scripts, not to
distrust the verdict. None of the four Node projects checked wires a local hook chain (`TOOL-05`
`FAIL`/`UNKNOWN` throughout) or defines a `security` verb beyond the two that call `npm audit` directly
(the CRA app and the NestJS service have none).

## NestJS

Detected by `@nestjs/core` in the manifest and `nest-cli.json`'s presence; neither is in the engine's
own `ecosystems` table, so a profile-aware agent names it, the engine still only ever says `node`.
Command-surface delta from `@nestjs/schematics`' own default scaffold: `build` → `nest build`
(typechecks as a side effect, so a separate `typecheck` script is often absent); `lint` → `eslint
"{src,apps,libs,test}/**/*.ts" --fix` — the `--fix` flag is a write invocation under a read-only verb
name, a direct `CMD-04` `FAIL` the engine correctly reports, not a false positive; `test` → Jest reading
`package.json`'s own `jest` key (`rootDir: src`); a separate `test:e2e` runs a second Jest config,
`test/jest-e2e.json`. `format:check`, `check` and `security` are not in the scaffold and must be added.
Tooling default: the schematic still generates legacy `.eslintrc.js`, not flat config. The scaffolded
`tsconfig.json` sets neither `strict` nor any of its component flags (`strictNullChecks`,
`noImplicitAny` default `false`) — `TOOL-03` reading `FAIL` on an untouched Nest scaffold is accurate,
not a gap. Boundaries: Nest's own module system is the idiom — a provider a `@Module` does not list in
`exports` is invisible outside it — enforced by Nest's DI container at run time, not by a lint rule;
`eslint-plugin-boundaries` is additional, not idiomatic, and was not seen in this corpus. Env files
often live under a non-root `environments/` directory (`local.env`, `local.env.example`) rather than a
root `.env.example`. `EXEC-04` reads the four example names (`.env.example`, `.env.sample`, `.env.template`,
`env.example`) at any depth, each covering its own folder and below, but not `local.env.example`; tell the user
where the real example file is.

## Verified

2026-10-13, against: `agentic-tdd` (npm, Prettier, `tsc --noEmit` under `lint`, no ESLint, Vitest,
GitHub Actions matrix across three OSes, `engines.node >=22.19.0`, no `.nvmrc`); the
Digital-Assistant-SDK (npm, Prettier, ESLint, Jest, `tsconfig.json` strict, GitHub Actions with
dependabot and a cross-OS workflow, `engines.node >=22`); and a private repository with two unrelated
Node packages composed only through Docker: a Create-React-App front end (no command surface beyond
`start`/`build`/`test`, gitignored lockfile) and a NestJS service (see its own section, ESLint, Jest,
gitignored lockfile), with no CI config in the repository at all. Read via `tools/facts.py` and direct inspection of
each repository's `package.json`, lockfile, `tsconfig.json` and `.github/workflows/`; no target command
was run. Tooling options checked against current docs the same day: flat config (`eslint.config.*`) is
the default since [ESLint 9](https://eslint.org/blog/2023/12/eslint-v9.0.0-alpha.0-released/), with
`.eslintrc*` removed in ESLint 10, so a repository on the legacy format reads correctly but is on a
deprecated path, worth a note to the user though not a check of its own; Biome's ecosystem still lacks
ESLint's own plugins, per a 2026 comparison ([reintech.io](https://reintech.io/blog/eslint-vs-biome-javascript-linting-comparison-2026)).
