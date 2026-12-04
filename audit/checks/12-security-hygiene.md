# Security hygiene (`SEC`)

> Follows the anatomy in [`README.md`](README.md). Four checks, all `method: automated`. See
> [Why These Checks §13](../engine/docs/architecture/user-overview/03-why-these-checks.md#13-security-hygiene-sec)
> for the consequence behind this family: an agent's context is transmitted and logged by the tooling
> around it, so a secret an agent reads is a secret exposed through the very tool added for safety.
> Every check reads the engine's `SEC` pack (`audit/engine/audit/rules/checks/sec/__init__.py`), whose
> redaction happens at capture time, never at render time (`audit/engine/AGENTS.md` §9).
>
> **Never quote a secret value, in a finding, a summary, or anywhere else in the report.** `SEC-02`'s
> own evidence records a path and a line number only, with the note `"credential-shaped string"` — never
> the matched text. This file's checks, and the agent writing them up, follow the same rule the root
> `AGENTS.md` states for the recipe as a whole: never open, print or quote a `.env` file or any other
> secret store. A `.env`-like file is data you may not read at all, even to confirm a finding; cite its
> path and nothing from its contents.

---

## SEC-01 — `.env` untracked and ignored

Why it matters   An agent's context is transmitted and logged; a tracked `.env` file is a credential
                  exposed through the tool added for safety, not despite it
                  ([Phased-Approach.md § Phase 1: Agentic Bootstrap](../../docs/framework/phased-approach.md#phase-1-agentic-bootstrap-)).
Severity         BLOCKER
Engine           `SEC-01`. Two independent halves: whether `.env`/`.env.*` (excluding committed templates
                 such as `.env.example`, `.env.sample`, `.env.template`, `.env.dist`, `.env.defaults`,
                 `env.example`) is git-tracked, read from `tracked_files`; and whether the ignore rules
                 cover the `.env` shape, read from the ignore files directly (every nested `.gitignore` scoped to
                 its directory, `!` negation applied in git's order, [ADR-0009](../engine/docs/architecture/adrs/0009-nested-ignore-files-and-negation.md)) — so a tracked `.env` that
                 is *also* git-ignored is still caught, because tracked state and ignore coverage are
                 checked independently, not inferred from one another. A tracked `.env`/`.env.*` is the
                 blocker (`FAIL`) regardless of ignore coverage. A tracked file that an ignore rule also matches
                 has a wider name rule (issue #12). Its name starts with `.env`, ends with `.env` or starts with
                 `env.`, and it is not a committed template. So `config/prod.env`, force-added past `*.env`, is
                 also the blocker. The engine's own scoped matcher decides which tracked files are ignored, never
                 `git ls-files -ci`. The host's global excludes therefore do not change the list. A path that
                 `--exclude` takes out, or that is set aside as carried data, is not in it. No tracked
                 `.env`, but the ignore rules miss the shape, is `PARTIAL`. A rule anchored to the root
                 (`/.env`, `/.env.*`) covers the root and not a nested `a/.env`: the summary says
                 "root-anchored only", not "missing", and the verdict is the same `PARTIAL`, with that reason.
                 Git unable to report tracked files makes the blocker half `UNKNOWN` — never inferred as a
                 pass — whatever the ignore coverage reads as. Distrust a `PARTIAL`/`FAIL` on ignore
                 coverage when the repository uses an ignore mechanism beyond `.gitignore` that the engine's
                 loader does not yet read — verify by checking `audit.ignore.IGNORE_FILE_NAMES` before
                 treating the gap as real.
Method           automated
Look for         `tracked_files` for any path named `.env` or `.env.*` (excluding the committed-template
                 basenames), and for any env-like name (`.env*`, `*.env`, `env.*`) an ignore rule also
                 matches; the loaded ignore rules for coverage of the `.env` and `.env.*` shapes. Cite only the
                 path of any tracked `.env`-like file found — never open or quote it.
Rubric           PASS: no `.env`/`.env.*` file is tracked, and ignore rules cover both shapes.
                 PARTIAL: no `.env`/`.env.*` file is tracked, but ignore rules miss one or both shapes, or
                 cover them only from the root (`/.env`).
                 FAIL: a `.env`/`.env.*` file (not a committed template) is tracked, regardless of
                 ignore coverage; or a tracked file an ignore rule also matches has an env-like name
                 (`.env*`, `*.env`, `env.*`, not a committed template).
                 NOT_APPLICABLE: never.
                 UNKNOWN when: git could not report the repository's tracked files, so a tracked `.env`
                 cannot be ruled out.
Evidence to cite A `file` evidence item citing the tracked path only (never its contents) for FAIL; for
                 PARTIAL, the ignore rule(s) read (source file and pattern) as the coverage evidence; for
                 PASS, the same ignore rule(s) that do cover the shape.
Absence proof    A PARTIAL names exactly which shape (`.env` or `.env.*`, or both) no ignore rule covers,
                 and which one only a root-anchored rule covers;
                 a FAIL cites the tracked path directly as the proof, since the path's own existence in
                 `tracked_files` is the finding.
Remediation      `env-inventory-and-secrets`
Pitfalls         A tracked `.env.example`-style committed template is not a finding here — it is the
                 documented exemption (REQ-SH-054), not an oversight; do not flag a template file as a
                 tracked secret just because its name starts with `.env`.

## SEC-02 — No key-shaped strings in tracked files

Why it matters   A hardcoded credential is the same exposure as a tracked `.env` file, just inside source
                  or configuration instead of a dedicated file
                  ([Phased-Approach.md § Activities](../../docs/framework/phased-approach.md#activities)).
Severity         BLOCKER. The severity stays BLOCKER when a repository has a secret scanner and a baseline;
                 the way to remove false positives is the allowlist the check honours (below), not a lower
                 severity.
Engine           `SEC-02`. Scans tracked text files (falling back to the whole inventory, stated in
                 `detail`, when git cannot report tracked state) against `audit.probes.REDACTION_PATTERNS`:
                 unambiguous shape patterns (`sk-...`, `ghp_...`, `AKIA...`, a `Bearer` token, a Slack
                 token `xoxb-...`, `xoxp-...` or `xapp-...`, and the PEM private-key header
                 `BEGIN PRIVATE KEY`) <!-- pragma: allowlist secret -->
                 that always fire, plus one keyword-assignment pattern (`token`,
                 `password`, `api_key`, and the like) that fires only when a deterministic guard judges
                 the assigned value to actually look like a secret — a quoted literal that is not a
                 reference to the environment or a secret store (`${NAME}`, `os.environ/NAME`,
                 `{{ secrets.NAME }}`), or, outside source code, a single plain unquoted token at least 12
                 characters long with a mixed charset; in source code an unquoted value is a name or an
                 expression, never counted. The keyword may end a compound name (`DB_PASSWORD`,
                 `JWT_SECRET`, `SECRET_KEY`, `AWS_SECRET_ACCESS_KEY`), but it must be what is assigned:
                 `TOKEN_URL=` and `password.min-length=` do not count. In a properties file and an
                 env-style file (`.env`, `.env.*`, `*.env`) the length floor is 6 characters, because a
                 short password there is still a password. A commented-out assignment counts like any other
                 line. A `Bearer` token or a literal that names itself a sentinel (`invalid`, `dummy`,
                 `fake`, `sample`, `placeholder`) does not count. A badge or shield image URL
                 (`.../badge.svg?token=...`, `img.shields.io`) is removed from the line before the scan. Its
                 token is a public read token for the badge. Committed templates
                 (`*.example`/`*.sample`/`*.template`) and lines matching an obvious placeholder pattern
                 (`<...>`, `your-`, `changeme`, `xxx`, and similar) are skipped deterministically. Hits the
                 repository's own scanner allowlist accepts are subtracted: `.secrets.baseline`
                 (`results[<path>]` entries matched on path **and** line number, so a stale entry never hides
                 a new hit on another line), `.gitleaksignore`
                 (`<file>:<rule>:<line>` or `<commit>:<file>:<rule>:<line>`) and `.gitleaks.toml`
                 (`[allowlist]`/`[[allowlists]]` `paths` searched in the path, `regexes` searched in the line,
                 which is wider than the secret gitleaks matches). The summary then reads "N credential-shaped
                 line(s) ..., M allowlisted by `<file>`" and the suppressed lines are listed in the payload
                 (`suppressed`) and the report's credential table. `hashed_secret` is not re-checked: the
                 engine never holds the value. **No verdict ever names the matched value** — a
                 `Finding`'s evidence carries path, line number and the fixed note `"credential-shaped
                 string"` only. Distrust a `FAIL` on the keyword pattern specifically (never the
                 unambiguous shape patterns, which are unconditional) when the line is a CI permission
                 grant (`id-token: write`), or a short, descriptive mock literal assigned to a credential-
                 shaped keyword inside the target's own test code (confirmed twice in real audits: a test
                 suite's `token`/`apikey` assignments to hyphenated placeholder labels, none matching the
                 deterministic placeholder filter's fixed word list) — verify by reading the line's own
                 context (the file's role, the variable's name, a nearby comment), never its literal value
                 in the report. The unambiguous shape patterns stay unconditional even inside a test file:
                 a real credential pasted there by accident is exactly the case this check exists to
                 catch, and the engine's own test fixtures for this very detector are a known,
                 self-referential exception specific to auditing this engine's own repository, not a
                 reason to distrust a shape match anywhere else.
Method           automated
Look for         Every tracked text file (or the whole inventory, when tracked state is unavailable) for
                 a line matching `REDACTION_PATTERNS`; the matched line's path and line number only.
Rubric           PASS: no tracked text file (or, with tracked state unavailable, no file in the whole
                 inventory) contains a credential-shaped line outside the repository's own allowlist.
                 PARTIAL: not used by this check — any credential-shaped line fails the whole check.
                 FAIL: at least one tracked text file contains a credential-shaped line the allowlist does not accept.
                 NOT_APPLICABLE: never.
                 UNKNOWN when: never — the scan runs against tracked files when available and the whole
                 inventory otherwise, so there is always a defined scope to report against.
Evidence to cite A `file` evidence item per offending path (up to 25 files), each citing every matching
                 line number for that path and the note `"credential-shaped string"` — never the line's
                 own text or the matched substring.
Absence proof    A FAIL states the total hit count and the file count, and names every offending path
                 with its line numbers, so "contains a credential-shaped line" is a checkable location
                 list, not a claim about content nobody can re-verify without reopening the secret.
Remediation      `env-inventory-and-secrets`
Pitfalls         An allowlist entry is the repository's own acceptance, not proof the line is harmless:
                 report the suppressed count, and do not re-raise a suppressed line unless you can show the
                 value is live. Sentinel tokens and badge URLs that no allowlist covers are still reported
                 (issue #10 stays open for them). **Never add the matched value to a finding, an evidence note, or any other part of the
                 report, even to argue a false positive** — if a flagged line needs discussion, describe
                 its shape or context ("a 32-character hex string assigned to API_KEY"), not its literal
                 content; this applies whether the agent is confirming the engine's `FAIL` or arguing it
                 should be downgraded. Whether a flagged value is live or a placeholder is the owner's
                 call: ask them. Never print the value, its length or any part of it to judge it yourself.

## SEC-03 — Ignore patterns cover secret shapes

Why it matters   The guard must exist before the accident — ignore rules that do not cover a secret shape
                  let a single careless commit become permanent history
                  ([Phased-Approach.md § Phase 1: Agentic Bootstrap](../../docs/framework/phased-approach.md#phase-1-agentic-bootstrap-)).
Severity         DEGRADER
Engine           `SEC-03`. Checks ignore-rule coverage of eleven documented secret/certificate/credential
                 shapes (dotenv and its variants, SSH private keys, PEM, generic `.key`, PKCS#12, PFX,
                 keystore, `.crt`/`.cer` certificates, AWS credentials), each probed by a representative
                 sample path (`_SECRET_SHAPES`) against the loaded ignore rules. The rules are read as git reads them
                 ([ADR-0009](../engine/docs/architecture/adrs/0009-nested-ignore-files-and-negation.md)):
                 a `!` line re-includes, so `*.crt` with `!server.crt` leaves the certificate shape
                 uncovered while `!public.crt` does not, and a nested `.gitignore` covers its own directory,
                 not the root. No ignore file at all is
                 `FAIL` outright — there is no coverage to measure. Every shape covered is `PASS`; some
                 covered, or covered from the root only (`/.env`, reported as "root-anchored only"), is `PARTIAL`; an ignore file exists but covers none of the eleven is `FAIL`.
                 There is no `UNKNOWN` path — the presence and coverage of ignore rules is always
                 determinable. Tracked key material is a second half (issue #12). It is a tracked file that an
                 ignore rule also matches, named as one of the nine non-dotenv shapes. Each shape is matched by
                 its suggested entry at any depth (`*.key`, `*.pem`, `id_rsa*`, `.aws/*` and the rest). Such a
                 file is `FAIL`, with its own finding: the rule existed, and the key was committed past it.
                 The dotenv shapes are left to `SEC-01`. When git cannot report tracked files, this half is
                 skipped, and the verdict rests on coverage alone. Distrust a `PARTIAL`/`FAIL` for a shape
                 covered by a broader rule the engine's documented ignore-matching subset does not recognise
                 (`.git/info/exclude`, a global excludes file, escapes beyond `\#` and `\!`) — verify by
                 reading the ignore file's own rule directly before treating the gap as real.
Method           automated
Look for         The loaded ignore rules (`.gitignore` or equivalent) for coverage of each of the eleven
                 documented shapes' representative sample path.
Rubric           PASS: ignore rules cover every one of the eleven documented secret shapes.
                 PARTIAL: ignore rules cover some of the eleven shapes but not all, and at least one
                 ignore file exists.
                 FAIL: no ignore file exists at all, or one exists but covers none of the eleven shapes, or a
                 tracked file an ignore rule also matches is named as key material (a non-dotenv shape).
                 NOT_APPLICABLE: never.
                 UNKNOWN when: never — ignore-rule presence and coverage are always determinable.
Evidence to cite A `file` evidence item per covered shape (the ignore rule's source and pattern) for
                 PASS/PARTIAL; for a FAIL with no ignore file, cite the absence of any ignore file as the
                 evidence directly; for tracked key material, a `file` evidence item per path (up to 25) with
                 the shape label as its note, never the file's contents.
Absence proof    A FAIL or PARTIAL names every missing shape by its label (for example "PKCS#12",
                 "AWS credentials"), with the suggested `.gitignore` entry (`_SECRET_SHAPE_SUGGEST`)
                 ready to paste, so the gap is a checkable, fixable list rather than a general impression.
Remediation      `env-inventory-and-secrets`
Pitfalls         `SEC-01` and `SEC-03` share the dotenv shapes but read different scope — `SEC-01` is
                 `.env`/`.env.*` specifically (tracked state and ignore coverage both), `SEC-03` is eleven
                 shapes including dotenv, and reads tracked state only for key material past an ignore rule,
                 never for dotenv files — a `PASS` on one does not predict
                 the other, and the dotenv shape itself can read `PASS` on `SEC-03` while `SEC-01` is
                 `FAIL` (a tracked `.env` with an otherwise-correct ignore rule added too late).

## SEC-04 — Secret scanner wired in a hook or CI

Why it matters   Ignore rules only guard the files they name. An agent that writes a key into source code is stopped
                  only by a scanner that runs on every commit and every pull request
                  ([Phased-Approach.md § Phase 1: Agentic Bootstrap](../../docs/framework/phased-approach.md#phase-1-agentic-bootstrap-)).
Severity         DEGRADER
Engine           `SEC-04`. Reads each line of the root hook-manager files (`.pre-commit-config.yaml`,
                 `lefthook.yml`, `lefthook.yaml`), of each hook in `.husky/` and `.githooks/`, and of each CI file.
                 A line passes when it runs a known scanner: gitleaks, trufflehog, detect-secrets, secretlint,
                 ggshield, git-secrets, talisman, ripsecrets, nosey parker, or GitLab's `Secret-Detection`
                 template. It may run the scanner by name, or through lint-staged whose config runs one (the
                 `lint-staged` key of the root `package.json`, or a `.lintstagedrc*` or `lint-staged.config.*`
                 file). It may also run it through a runner target (`npm run secrets`, or `make security`
                 followed through the Makefile's targets and variables). A comment (also `//` or `/* */` in a
                 JavaScript lint-staged config), a YAML `name:` label, a scanner's config path and an install
                 command (`pip install detect-secrets`, `npm install -D lint-staged`) run nothing. The
                 engine does not judge whether the hook is installed (that is `TOOL-05`), whether the CI step
                 blocks, or whether the scanner is pinned. Verify a `PASS` by opening the line it names.
Method           automated
Look for         The pre-commit hook and the CI workflow that runs on pull requests, then the scripts and targets
                 they call. A scanner config (`.gitleaks.toml`, `.secrets.baseline`, `.secretlintrc*`) shows
                 which tool to look for.
Rubric           PASS: a hook or a CI step runs a known secret scanner, directly or through lint-staged or a
                 runner target.
                 PARTIAL: no hook or CI step runs one, but a scanner is set up: its config or baseline file
                 exists, or a runner target runs it and nothing calls that target from a hook or CI.
                 FAIL: no hook or CI step runs a secret scanner, and no scanner is set up.
                 NOT_APPLICABLE: never; any repository can take a committed secret.
                 UNKNOWN when: no scanner is seen and a GitHub workflow calls a reusable workflow of another
                 repository (`uses: owner/repo/.github/workflows/x.yml@ref`), which may run one the audit cannot
                 read.
Evidence to cite For a PASS, the hook or CI file and the scanner, as the summary names them. For a PARTIAL, each
                 scanner config file at the path where it sits, and each runner target that runs a scanner. For
                 a FAIL, each hook and CI file read, or `<repository>` when there is none.
Absence proof    A FAIL lists every hook and CI file it read, each with the note "runs no secret scanner".
Remediation      `env-inventory-and-secrets`, `add-hooks-and-commit-rules`, `add-ci-parity`
Pitfalls         A scanner that runs elsewhere is a false negative: a hosted check such as GitHub push protection
                 (a repository setting the engine cannot see), a script file the hook calls by path, or a hook
                 the developer installs outside the repository. Read those by hand before you act on a `FAIL`. A
                 hook file that git never runs (a `.githooks/` folder with no `core.hooksPath`) still counts
                 here; `TOOL-05` reports that gap.
