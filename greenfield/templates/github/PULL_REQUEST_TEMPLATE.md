## What changed

<!-- The files, commits or pages, and why. Link to the issue if there is one. -->

## How it was checked

<!-- The command and its result, for example "`npm run check`: passed". -->

## What was not done

<!-- Skipped steps and known gaps, said plainly. Write "Nothing" if nothing was left out. -->

## Type of Change

- [ ] `feat` — New feature
- [ ] `fix` — Bug fix
- [ ] `refactor` — Code restructuring (no behavior change)
- [ ] `test` — Adding or updating tests
- [ ] `docs` — Documentation only
- [ ] `chore` — Build, CI, dependencies, tooling

## Checklist

- [ ] `npm run check` passes (format:check → typecheck → test → docs:prose:ratchet)
- [ ] `npm run security` passes (no high-severity advisories)
- [ ] Tests added for new public methods/interfaces
- [ ] Docs updated in the same change set if a public interface, observable behaviour, architecture, or ADR changed (per `docs/STYLE_GUIDE.md`)
- [ ] ADR added, overwritten in place or deleted per `docs/ADR_POLICY.md`, and the index in `docs/architecture/README.md` updated
- [ ] No `any`, `@ts-ignore`, or `as any` introduced
- [ ] Conventional Commit message format used
