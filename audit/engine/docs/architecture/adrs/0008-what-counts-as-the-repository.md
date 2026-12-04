# 0008. What Counts as the Repository

## Context

Every check answers one of two questions about files: "which runner owns the verbs?" and "is file X present?".
A flat list of every file the walk finds, at any depth, has no notion of which files are the project and which
are data the project carries (templates it generates, fixtures its tests read, examples its documentation shows).

This repository, the framework itself, shows the cost. With a flat list, the nested
`greenfield/templates/package.json` outranks the root `Makefile`, so `CMD-01` resolves all seven verbs against a
template and `CMD-03` reports a second gate. Hygiene files such as `CODEOWNERS` and `SECURITY` are credited from
the templates, and `EXEC-02`, `EXEC-03`, `BASE-01/02`, `TST-05` and `NAV-03` each read a fixture or a template as
if it were the repository. The operator's only remedy is `--exclude`, which the operator has to know to use, and
which leaves no trace in the verdict.

A flat list causes three defects:

1. **A runner at any depth.** A manifest at any depth counts as a runner. A kind order puts `package.json`
   above `Makefile` whatever their paths, so a nested `package.json` outranks a root `Makefile`.
2. **Presence at any depth.** A name matched at any depth credits a misplaced hygiene file
   (`HYG-02/03/05/06/08/09`). `HYG-02`'s own text places the file at the root, under `.github/` or under `docs/`.
3. **Carried data is indistinguishable from the project.** Nothing records that `tests/fixtures/`,
   `schema/examples/` or `templates/` hold files meant to be read, not run.

Component discovery is a different problem and stays out of scope (ADR-0003: components are declared, depth 1;
GitHub issue #20 covers nested components). This ADR decides which files are the repository at all; it does not
decide how a monorepo's components are scoped.

## Decision

**Three rules, applied once, in the inventory and the runner resolver, so that every check gets the same answer.**

1. **Only a root manifest is a runner.** A `package.json`, `Makefile`, Taskfile, `pyproject.toml`, Gradle or
   Maven build counts only at the repository root. Its tool reads it there (`_at_root` in
   `audit/rules/checks/_common.py`). Only a root `gradlew` or `mvnw` launches that build. A nested manifest, such
   as `tools/Makefile` or `packages/web/package.json`, is not a runner: no check reads its verbs or cites it.
   Among the root runners, `RUNNER_PRECEDENCE` (kind) decides. One sort key, `runner_rank`, holds this order.
   The resolver (`resolve_all_verbs`), `runner_commands` and `CMD-03`'s choice of a primary runner all use it.
   Precedence is applied per verb: a root `Makefile` that does not define `lint` does not hide another runner
   that does.
2. **Carried data is set aside.** A file whose path has a directory component named `templates`, `template`,
   `examples`, `example`, `fixtures`, `samples`, `testdata` or `scaffold` (compared whole and case-insensitively; the
   target's own root name is never part of the comparison) is *carried data*. It is not a runner, not a source of
   hygiene, tooling, baseline or coverage evidence, not part of a directory census, and no check can read it. The
   list is one constant, `CARRIED_DATA_DIRS` in `audit/scan.py`. Two exceptions:
   * **Below a JVM source root, a folder is a package.** A JVM source root is `src/<source set>/<language>/`.
     The language is `java`, `kotlin`, `scala` or `groovy`; the source set has any name (`main`, `test`,
     `androidTest`). A carried name below such a root is never carried data. So `src/main/java/com/example/` is
     code. `src/main/resources/templates/`, `src/test/resources/fixtures/` and an `examples/` folder above the
     root are still carried data. The root is matched at any depth (`app/src/main/kotlin/`), by exact name, in
     `_carried_directory`.
   * **A carried directory can be the project.** Sometimes no manifest remains outside the carried directories,
     and a carried directory holds one. Then nothing is set aside: that directory holds the only manifest in the
     repository and is the project.
3. **The report says what it set aside.** `inventory.set_aside` in the report lists each outermost carried
   directory with its file count; `inventory.files_set_aside` totals them. The Markdown report shows both in
   "Scan coverage". A reader can therefore explain a verdict that surprises them, and see when a real directory
   was set aside by its name.

Set-aside is applied after the walk (the exception needs the whole tree). It reaches git-backed checks as well:
`tracked_in_scope` drops tracked paths under a set-aside directory, as it drops `--exclude`d paths.

**Hygiene presence is bounded.** `HYG-02/03/05/06/08/09` count a file only at the repository root or under
`.github/`, `.gitlab/` or `docs/`, which is where `HYG-02`'s text says the file lives. A hygiene file in
`packages/web/` is a component's file, not the repository's.

`--exclude` stays: it is the operator's tool for anything the list does not cover (`artefacts/**`, `dist/**`,
vendored trees). Template, example and fixture directories do not need it.

## Alternatives Considered

| Alternative | Why it is rejected |
|---|---|
| Each check filters out template-like paths itself | The pattern that caused the defect: thirty call sites, and one missed site reintroduces the bug. The engine's invariant (ADR-0006) is that a question asked by many packs has one answer. |
| Keep carried files in `Inventory.files` with a flag, and filter in the accessors | Direct iteration over `inventory.files` is used by more than a dozen checks; every one would need the filter, and a missed one is silent. Removing the files from `files` and recording them beside it fails closed. |
| Rely on `--exclude` | The operator must know the repository's layout and the flag. The verdict then carries no trace of what was left out. |
| Detect "a nested project" structurally (a directory with its own manifest and no parent link is not the project) | In a monorepo that directory is a component. The rule would set aside exactly the directories ADR-0003 and issue #20 want scoped, not hidden. |
| Consider only the repository root for every presence check | `docs/`, `.github/` and `.gitlab/` are conventional homes for repository-level files, and monorepo tooling lives in subdirectories. |
| Read `.gitattributes` (`linguist-vendored`, `export-ignore`) to find carried data | Needs git and an attribute almost no repository sets; the engine must work on a bare directory (ADR-0006: `None`, never an inference, when git cannot answer). |
| Count nested manifests as runners, ranked below the root ones by depth | A nested manifest's tool does not read it from the root: `make` at the root ignores `tools/Makefile`. Ranking it still lets it supply a verb the root lacks, or count as a second gate for `CMD-03`, and a finding then cites a file the repository's commands never run. |
| Let nested manifests outrank the root when they declare more verbs | Rewards the wrong file: the repository's gate is the one at its root, and a template generated into a new project will always declare more than the framework that generates it. |
| Apply the names everywhere, with no JVM exception | Spring Initializr's default group is `com.example`, so a generated project's code and tests under `src/main/java/com/example/` would vanish from every check, and `NAV-02` and the `TST` checks would report a repository with no entry point and no tests. |
| Drop the singular names `example` and `template` from the list | Fixes `com.example` but lets a real `example/` sample folder with its own manifest rejoin the project, where it becomes a second runner for `CMD-03`. It leaves a package such as `com.acme.samples` set aside. |
| Exempt every source folder of every language (`src/example/` in Python, too) | Outside the JVM layout, nothing in the path tells a package from a folder of samples. Below `src/<set>/<language>/` every folder is a package by the build tool's convention. |
| A flag to turn set-aside off | Cheap, but no repository needs it. The report lists every set-aside directory, so a misfire is visible. |

## Consequences

### Positive

* On the framework's own repository, `CMD-01` reads the root `Makefile`, `CMD-03` finds one gate, and no hygiene,
  tooling, baseline or coverage evidence comes from a template or a fixture, with no `--exclude` for the
  fixtures.
* `inventory.set_aside` makes a surprising verdict explainable without reading the engine.
* One rank function, one list and one filter: a check added later inherits all three.

### Negative / Trade-offs

* **A real directory with a carried name is set aside outside a JVM source root.** A Python package named
  `scaffold`, or `src/example/`, disappears from every check. So does a JVM package kept outside the standard
  layout. The report names it; there is no flag to bring it back (see Alternatives). The risk is judged smaller
  than the one it removes. Outside the JVM layout, `templates`, `fixtures` and `examples` rarely name source
  packages, and they are the names that matter most for repositories that carry data.
* **The JVM exception trusts the layout.** A folder of real fixtures placed below `src/test/java/` is read as code,
  because the build tool compiles it as code.
* **Hazard checks lose the carried files too.** A real secret committed under `examples/` is not scanned by
  `SEC-02`. The alternative (hazards read carried data, credits do not) would make the engine flag every fixture
  that holds a fake credential on purpose, including its own. `inventory.set_aside` shows that the directory was
  not read.
* **Monorepo scoping is not covered.** A nested `package.json` is not a runner (rule 1). A package's own
  scripts give the repository no verb, and `CMD-03` sees no second runner in them. Declaring components for
  `DOC-01/02`, `EXEC-04/07` and `NAV-01` is GitHub issue #20.
* **Hygiene presence is stricter.** A repository that keeps its only `CONTRIBUTING.md` in `packages/web/` fails
  `HYG-05`. These checks are scored at severity COSMETIC, so such a repository loses a little score.
