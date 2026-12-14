# Python

> Follows the anatomy in [`README.md`](README.md). Covers pip, uv and poetry. `shipped`, per
> `run_context.stack_profile` ([§4 Shipped versus derived](README.md#4-shipped-versus-derived)).

---

## Detection signals

`facts.json`'s `stack` section reads `ecosystems: ["python"]` from `pyproject.toml`, `setup.py`,
`requirements*.txt` or `Pipfile` anywhere in the tree. With none of those present, it reads it from a
bare `.py` source file alone (the engine's
[stack detection](../engine/docs/architecture/contributor-deep-dive/01-scan-engine-and-tiering.md#4-stack--layout-detection)
table). That case is `source_only`, and several checks below treat it differently from a manifest-bearing
project, never as a false `PASS`. `package_managers` reads each tool's own file anywhere in the tree:
`requirements*.txt` (the same glob that names the ecosystem) → pip, `poetry.lock` → poetry, `uv.lock` → uv,
`Pipfile.lock` → pipenv, `pdm.lock` → pdm. A lockfile alone does not name the ecosystem. A plain `pip`
project pinned only by `requirements.txt` still has no lockfile (`requirements.txt` is a manifest, not a lock,
by the engine's own "manifest-as-lock" exclusion — see Pitfalls).

## Command-surface map

No `pyproject.toml` section plays npm's `scripts` role generically: the engine's own reader understands
only `[tool.poe.tasks]` (poethepoet) or `[tool.taskipy.tasks]` (taskipy) — a project on either tool
defines the seven verbs there directly; every other pip/uv/poetry project needs a `Makefile` or
`Taskfile` as the actual runner, with `uv run <verb>`/`poetry run <verb>` only invoking what that file
defines. Typical realisation: `format` → `ruff format`/`black .`, `format:check` → `ruff format --check`/
`black --check .`, `lint` → `ruff check`, `typecheck` → `mypy`/`pyright`, `test` → `pytest`, `check` →
the four above in sequence, `security` → `pip-audit`/`safety check`.

## Tooling options

Formatter: Ruff's own formatter, or Black. Linter: Ruff (replacing Flake8/Pylint in new projects) or
Flake8/Pylint on an older one; config in `pyproject.toml`'s `[tool.ruff]`/`[tool.black]` or standalone
`ruff.toml`/`.flake8`/`.pylintrc`. Type checker: mypy or Pyright, `[tool.mypy]`/`[tool.pyright]` or
`mypy.ini`'s `strict = true`. Test runner: pytest. Dependency scanner: `pip-audit` (works against any of
pip/uv/poetry's resolved environment) or `safety check`. Hook manager: pre-commit
(`.pre-commit-config.yaml`); lefthook in a mixed repository. Commit rule: a pre-commit `commit-msg` hook
(conventional-pre-commit, commitizen or gitlint), and the same rule in CI (`TOOL-06`):
`cz check --rev-range` or `gitlint --commits` over the pull request's commits (conventional-pre-commit has no
range form). gitlint has had no stable release since 2023-03-10: keep it where it runs, and do not offer it
for a new setup ([tool currency](../../implement/tool-choice.md#tool-currency)). Branch guard (`TOOL-07`):
pre-commit-hooks' `no-commit-to-branch` with a `--branch` per protected branch. pre-commit-hooks has had no
stable release since 2025-08-09, so the same rule applies. A repository that runs it keeps it. A new setup
offers it only with the owner's recorded reason. Dependency updates: Dependabot `package-ecosystem: pip`
(pip, pipenv, poetry, pip-compile) or `uv` (a `uv.lock`); Renovate's `pep621`, `pip_requirements`,
`poetry` and `pipenv` managers. Language-server inputs (`register-index`, advisory): a pyright or basedpyright config
that mirrors the type-check gate's import paths.

## Execution determinism

`.python-version` or `pyproject.toml`'s `requires-python` pins the interpreter (`EXEC-01`); uv and
poetry both honour `.python-version` directly, pip does not read it at all — say which the project
actually acts on, not just which file exists. The matching lockfile (`poetry.lock`/`uv.lock`/
`Pipfile.lock`/`pdm.lock`) must be git-tracked at the root. The non-interactive install path is
`uv sync --frozen`/`poetry install --no-update`/`pipenv sync`/`pdm sync`. Never accept a bare `install`, which
can resolve new versions.
Tool versions (`EXEC-08`) go in a dependency group of a `pyproject.toml`, locked in `uv.lock`, never inline in
`uvx ruff@0.5.0` or `pip install black==24.1.0`; the runner reads the pin or runs `uv run`.

## CI idiom

GitHub Actions is the common provider: `actions/checkout`, `actions/setup-python` with `python-version`
pinned to `requires-python`/`.python-version`, the matching manager's own cache (`setup-python`'s
`cache: pip`, or `astral-sh/setup-uv`/`cache: poetry` for the others), then the project's `check` target.
Workflow lint (`CI-05`): actionlint and zizmor together as pre-commit hooks (or `uvx zizmor` in a target), run
in CI too.
Dependency audit (`TOOL-04`): a `security` job that runs the runner's `security` target (`pip-audit`), beside `check`.
Release provenance (optional, `add-repo-hygiene` step 6): PyPI Trusted Publishing with attestations on.

## Baseline / ratchet

Ruff and mypy both support an incremental-only invocation (changed files alone in CI) as the common
"no new violations" pattern; Ruff also reads a `[tool.ruff.lint]` `per-file-ignores` table to grandfather
existing files while a stricter rule set is phased in. Not verified against a real repository in this
leaf.

Prose (`DOC-05`): the `establish-docs-contract` prose check is a stdlib Python script, copied under the
repository's own licence. It runs with the project's own Python; add it to the runner beside the lint
(`make docs-prose`, a `nox` session or a `tox` environment).

## Boundaries

A `src/<package>/` layout with internal-only modules under a leading underscore is the idiom; nothing in
pip/uv/poetry enforces an import boundary on its own — `import-linter` (a `[tool.importlinter]` contract)
is the closest analogue to `eslint-plugin-boundaries`. Not seen in the one repository checked (a single
flat `audit/` package, no sub-boundaries).

## Engine coverage

Reliable as the engine reads it: `EXEC-01` for `.python-version`/`requires-python`; `TOOL-01`–`TOOL-03`
for Ruff/Black/mypy/Pyright's fixed filename and `pyproject.toml` key lists. Needs independent agent
verification: `CMD-01` on a Makefile-less, poe/taskipy-less pip/uv/poetry project, where every verb reads
`UNKNOWN` rather than `FAIL` for lack of a recognised runner — confirm by reading whether the project
documents its commands in prose (a README) instead, which the engine cannot credit; `EXEC-02`, whose
`python` lockfile table omits `pip` entirely (the same "manifest-as-lock" exclusion as Detection signals)
— a plain `requirements.txt` project reads `FAIL` naming `poetry.lock`/`uv.lock`/`Pipfile.lock`/`pdm.lock` as the
missing file, accurate ("no lockfile exists") but worth explaining to a user expecting its own manifest
to count. A tracked `pdm.lock` counts, and its package names are compared with the manifest, as for
`poetry.lock` and `uv.lock`. A `source_only` repository
(Python recognised from a bare `.py` file, no manifest at all) reads `EXEC-02` `UNKNOWN`, correctly, since no
dependency is declared to lock.

## Pitfalls

The one repository checked, the engine's own pre-migration tree, is `source_only`: no `pyproject.toml`,
`setup.py`, `requirements.txt`, `Pipfile` or `Makefile` anywhere, and no CI workflow at all — every
`CMD-01` verb and `EXEC-02` reads `UNKNOWN`, not `FAIL`, by the engine's own documented rule for a
manifest-less ecosystem, and genuinely so: the project's own README states "no install step, no
dependencies" as a deliberate design choice (stdlib-only, so the tool runs on a machine with nothing
installed), not an omission to flag. A local, untracked `.env` exists in the same checkout — confirmed
via `git ls-files` only, never opened, per the root `AGENTS.md` rule — and is correctly untracked, so
`SEC-01` reads `PASS`.

## Verified

2026-10-13, against the engine repo itself, pre-migration
(`/home/kc/Projects/Nistapp-agentic-frameworks/agentic-readiness-audit`, `dev` at `b8235a8`, matching the
§10 pin): no `pyproject.toml`/`setup.py`/`requirements*.txt`/`Pipfile`/`Makefile`/CI workflow anywhere in
the tree — a genuine `source_only` Python project, not a pip/uv/poetry one, so the pip/uv/poetry
conventions above are read from the engine's own source (`audit/rules/checks/tool.py`, `execution.py`,
`_common.py`) and its rule for a bare `.py` file, not exercised against a manifest-bearing repository —
that remains to do once one joins the corpus. Read via direct inspection of the checkout (`git ls-files`,
the root listing, `README.md`); no target command was run and `.env` was not opened.
