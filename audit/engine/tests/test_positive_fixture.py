# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The positive fixture: a freshly scaffolded project must not fail the implemented checks.

A scaffold from the greenfield scaffolder (``greenfield/bootstrap/bootstrap.py``) is Phase-1-complete by
construction, so it is the natural positive fixture for this audit. It is **generated in the test run, never vendored**: a vendored copy
stops being evidence the moment the scaffolder changes. If a scaffold ever fails a **scoreable**
check, one of the two tools is wrong — that is a defect, not a false positive to tune away. The
informational checks (`NAV-04`/`05`) are reported but never scored, so they are outside this contract. The
hygiene checks (`HYG`) are scored since ruleset 2026-12-04.6 and inside it. The scaffold leaves the licence to the
adopter (no tool picks one), and its README says so, which "`HYG-10` License present" reads as `UNKNOWN`, not `FAIL`.

The scaffolder lives in this repository, so the test runs everywhere, CI included, and never skips.
``AUDIT_BOOTSTRAP`` overrides its path (for example, to try another copy of the scaffolder). When the
file is absent the test **fails loudly** (AGENTS.md §10.13 forbids weakening a test to get green). The
scaffolder runs with ``--no-git`` and without ``--install``, so the test needs neither git nor npm.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import support  # noqa: E402
from audit.rules.registry import REGISTRY_BY_ID  # noqa: E402

SCAFFOLDER_ENV = "AUDIT_BOOTSTRAP"
REPO_ROOT = Path(__file__).resolve().parents[3]
IN_REPO_SCAFFOLDER = REPO_ROOT / "greenfield" / "bootstrap" / "bootstrap.py"

#: This checkout's greenfield templates. Passed explicitly, so a scaffolder named by ``AUDIT_BOOTSTRAP`` renders
#: this checkout's templates, not its own default.
TEMPLATES = REPO_ROOT / "greenfield" / "templates"

#: ``IDX-02`` and ``IDX-03`` assert properties of the operator's index store, not repository content:
#: a freshly generated scaffold in a temporary directory has no persistent index. They are exercised
#: against constructed stores in ``packs/idx/test_idx_pack.py``, so the content fixture does not
#: assert them. ``IDX-01`` is asserted: the scaffold commits a project-level ``.mcp.json``.
ENVIRONMENT_SCOPED = frozenset({"IDX-02", "IDX-03"})


def locate_scaffolder() -> Path:
    override = os.environ.get(SCAFFOLDER_ENV)
    return Path(override).expanduser() if override else IN_REPO_SCAFFOLDER


class PositiveFixtureTests(unittest.TestCase):
    def test_generated_scaffold_fails_no_implemented_check(self):
        scaffolder = locate_scaffolder()
        if not scaffolder.is_file():
            self.fail(
                f"scaffolder not found at {scaffolder}. The positive fixture is generated, never "
                f"vendored, and must not be skipped; set {SCAFFOLDER_ENV} to bootstrap.py."
            )

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "scaffold"
            target.mkdir()
            proc = subprocess.run(
                [sys.executable, str(scaffolder), str(target), "--no-git", "--templates", str(TEMPLATES)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(proc.returncode, 0, f"scaffolder failed:\n{proc.stderr}")

            # run_audit asserts exit 0 — a completed scan reports; it does not gate.
            report = support.run_audit(target)

        implemented = {c["id"] for c in report["checks"] if c["status"] == "implemented"}
        implemented -= ENVIRONMENT_SCOPED
        self.assertTrue(implemented, "no implemented checks ran; the harness is not exercising anything")

        # The positive-fixture contract is about readiness: a scaffold fails no scoreable check and has zero
        # blockers. Informational checks (NAV-04/05) are reported but never scored, so they are out of scope for
        # this assertion by construction. The HYG checks are scored since ruleset 2026-12-04.6, so they are in it.
        scoreable = {check for check in implemented if REGISTRY_BY_ID[check].scored}
        self.assertTrue(
            {"HYG-%02d" % n for n in range(1, 14) if n != 12} <= scoreable, "every HYG check is scored and implemented"
        )

        verdicts = support.verdicts(report)
        failing = sorted(check for check in scoreable if verdicts[check] == "FAIL")
        self.assertEqual(failing, [], f"a freshly scaffolded project fails {failing}")

        # Decision 0001: the scaffold's "Do Not Do" section names `docs/` and `artefacts/`, which it has, so the deny
        # list names paths that exist; and it has no test directory yet (`specs/` holds feature specifications), so
        # there is nothing to protect. If either differs, the engine is wrong, not this expectation.
        self.assertEqual((verdicts["CON-01"], verdicts["CON-02"]), ("PASS", "UNKNOWN"))

        # `AGT-12` needs all six elements of the communication rules for a PASS, not only no FAIL: section 5 of the
        # scaffold's `AGENTS.md` and its `docs/COMMUNICATION_RULES.md` together must name them.
        self.assertEqual(verdicts["AGT-12"], "PASS")

        # `SEC-04` needs a secret scanner in a hook or in CI: the scaffold runs secretlint through lint-staged in the
        # pre-commit hook and through `npm run secrets` in ci.yml, so a PARTIAL or UNKNOWN here is a defect too.
        self.assertEqual(verdicts["SEC-04"], "PASS")

        # `IDX-01` passes only on a project-level registration (ruleset 2026-12-03.2): the scaffold's committed
        # `.mcp.json` names codebase-memory-mcp, whatever the machine's user-level config says.
        self.assertEqual(verdicts["IDX-01"], "PASS")

        # `DOC-02` needs the plain-language and form sections of the style guide (ruleset 2026-12-04.1): the
        # scaffold's `docs/STYLE_GUIDE.md` holds "§ 8 Plain Language" and "§ 3.1 Form follows content".
        self.assertEqual(verdicts["DOC-02"], "PASS")

        # `HYG-06` fails a security policy that holds placeholder text (ruleset 2026-12-04.2). The scaffold's
        # `SECURITY.md` must pass: the scaffolder fills the owner's email, or drops the email line when it knows none,
        # and the private vulnerability reporting channel needs no value.
        self.assertEqual(verdicts["HYG-06"], "PASS")

        # `HYG-08` reads the release documents for numbered steps, a versioning rule and who releases (ruleset
        # 2026-12-04.3). The scaffold's `RELEASE_PROCESS.md` holds all three, so it must pass.
        self.assertEqual(verdicts["HYG-08"], "PASS")

        # The HYG checks are scored since ruleset 2026-12-04.6. Every one passes on the scaffold except two, and
        # neither is a FAIL. `HYG-07` dates the changelog from git, and the scaffold runs with --no-git, so git cannot
        # date it: UNKNOWN. `HYG-10` finds no licence file, because no tool picks a licence (a protective default);
        # the scaffold's README leaves the licence to the owner as a step, so the terms are an open decision: UNKNOWN.
        hygiene = {check: verdicts[check] for check in sorted(scoreable) if check.startswith("HYG-")}
        expected = {check: "PASS" for check in hygiene} | {"HYG-07": "UNKNOWN", "HYG-10": "UNKNOWN"}
        self.assertEqual(hygiene, expected)

        # `BASE-04` passes only on a threshold other than zero in active configuration (ruleset 2026-12-04.4): the
        # scaffold's `vitest.config.ts` holds thresholds of 80 and 75, on from the first commit.
        self.assertEqual(verdicts["BASE-04"], "PASS")

        # `TOOL-05` passes only when a wired hook runs a check (ruleset 2026-12-04.5): the scaffold's
        # `.husky/pre-commit` runs lint-staged, whose `package.json` block runs secretlint and Biome, and
        # `.husky/commit-msg` runs commitlint.
        self.assertEqual(verdicts["TOOL-05"], "PASS")

        blockers = [f for f in report["findings"] if f["check"] in scoreable and f["severity"] == "BLOCKER"]
        self.assertEqual(blockers, [], f"BLOCKER findings among scoreable checks: {blockers}")

        # Informational checks are still reported, not dropped from the report.
        reported = {c["id"] for c in report["checks"]}
        informational = {"NAV-04", "NAV-05"}
        self.assertTrue(informational <= reported, f"informational checks missing: {informational - reported}")


if __name__ == "__main__":
    unittest.main()
