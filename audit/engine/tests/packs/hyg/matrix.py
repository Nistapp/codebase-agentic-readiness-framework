# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The fixture matrix rows of the HYG family: repository hygiene (scored, COSMETIC, since ruleset 2026-12-04.6).

``test_fixture_matrix.MATRIX`` joins the tables of all families. A fixture name appears in one table only.
"""

from __future__ import annotations

#: Every engine HYG check; HYG-12 is reserved for a planned release-provenance check.
HYG_IDS = tuple(f"HYG-{n:02d}" for n in range(1, 14) if n != 12)

#: fixture directory -> {check id: expected verdict}
ROWS: dict[str, dict[str, str]] = {
    "hyg-01-placeholder-readme": {"HYG-01": "FAIL", "HYG-10": "FAIL"},
    "hyg-06-placeholder-security": {"HYG-06": "FAIL"},
    "hyg-08-release-notes-only": {"HYG-08": "FAIL"},
    "hyg-09-uncovered-ecosystem": {"HYG-09": "PARTIAL"},
    "hyg-09-target-branch-trap": {"HYG-09": "PARTIAL"},
    "hyg-10-no-license": {"HYG-01": "PASS", "HYG-10": "FAIL"},
    "hyg-10-licence-pending": {"HYG-01": "PASS", "HYG-10": "UNKNOWN"},
    "hyg-11-no-source-branch-check": {"HYG-11": "PARTIAL"},
    "hyg-13-thin-contributing": {"HYG-05": "PASS", "HYG-13": "FAIL"},
    "hyg-minimal": {f"HYG-{n:02d}": "FAIL" for n in range(1, 11)} | {"HYG-11": "UNKNOWN", "HYG-13": "UNKNOWN"},
    # The positive fixture of the family: every HYG check passes. HYG-07 dates the changelog from git, so the matrix
    # commits this fixture first (``test_fixture_matrix.NEEDS_COMMIT``).
    "hyg-ok": {check: "PASS" for check in HYG_IDS},
}
