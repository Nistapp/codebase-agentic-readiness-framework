# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""Unit tests for ``baseline_check.py``: this repository's baseline list, and each rule on a list in a temporary root.

Every run is in-process, through ``_common.run_tool``, so the exit code and the envelope are the tool contract's.
"""

from __future__ import annotations

import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any

import _dev_paths  # noqa: F401  (puts dev/ and audit/tools/ on sys.path)
import _common
import _jsonschema_subset as subset
import baseline_check as bc

PLAYBOOK = """# Sample playbook

## Goal

Text.

## Steps

1. Do the first thing.
2. Per tool:
   1. Add the config.
   2. Wire the verb.
3. **Scanner.** Add the scan.

```text
7. Not a step: it is inside a code fence.
```

### Java (Gradle)

1. A stack step.

## Verification

4. Not a step either: it is outside the Steps section.
"""


def practice(**changes: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "key": "secret-scan",
        "title": "Secrets are scanned before each commit",
        "playbook": "sample-playbook",
        "step": "3",
        "verify": "make security",
        "not_applicable_when": "no CI on this host",
    }
    entry.update(changes)
    return entry


class BaselineCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / bc.PLAYBOOKS).mkdir(parents=True)
        shutil.copy2(bc.REPO / bc.SCHEMA, self.root / bc.SCHEMA)
        (self.root / bc.PLAYBOOKS / "sample-playbook.md").write_text(PLAYBOOK, encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, practices: list[Any], **top: Any) -> None:
        document = {"schema_version": "0.1", "practices": practices, **top}
        (self.root / bc.BASELINE).write_text(json.dumps(document), encoding="utf-8")

    def run_check(self, *extra: str) -> tuple[int, dict[str, Any]]:
        out, err = io.StringIO(), io.StringIO()
        code = _common.run_tool(bc.INFO, bc.handler, ["--root", str(self.root), *extra], stdout=out, stderr=err)
        return code, json.loads(out.getvalue())

    def errors(self, practices: list[Any]) -> list[str]:
        self.write(practices)
        code, envelope = self.run_check()
        self.assertEqual(code, _common.EXIT_INVALID, envelope)
        self.assertFalse(envelope["ok"])
        errors: list[str] = envelope["data"]["errors"]
        return errors

    def test_an_empty_list_passes(self) -> None:
        self.write([])
        code, envelope = self.run_check()
        self.assertEqual(code, _common.EXIT_OK, envelope)
        self.assertEqual(envelope["data"], {"baseline": "implement/baseline.json", "practices": 0})

    def test_a_step_by_number_by_sub_step_and_by_heading_passes(self) -> None:
        self.write(
            [
                practice(key="a", step="1"),
                practice(key="b", step="2.2"),
                practice(key="c", step="3"),
                practice(key="d", step="Java (Gradle)"),
                practice(key="e", step="Verification"),
            ]
        )
        code, envelope = self.run_check()
        self.assertEqual(code, _common.EXIT_OK, envelope)
        self.assertEqual(envelope["data"]["practices"], 5)

    def test_a_missing_playbook_fails(self) -> None:
        errors = self.errors([practice(playbook="no-such-playbook")])
        self.assertEqual(errors, ["/practices/0 (secret-scan): no playbook implement/playbooks/no-such-playbook.md"])

    def test_a_missing_numbered_step_fails(self) -> None:
        errors = self.errors([practice(step="9")])
        self.assertEqual(
            errors, ["/practices/0 (secret-scan): the playbook sample-playbook has no step 9 in its Steps section"]
        )

    def test_a_number_outside_the_steps_section_or_in_a_fence_is_not_a_step(self) -> None:
        errors = self.errors([practice(key="a", step="4"), practice(key="b", step="7"), practice(key="c", step="2.3")])
        self.assertEqual(len(errors), 3, errors)
        self.assertTrue(all("has no step" in error for error in errors), errors)

    def test_a_missing_step_heading_fails(self) -> None:
        errors = self.errors([practice(step="Rollback")])
        self.assertEqual(errors, ["/practices/0 (secret-scan): the playbook sample-playbook has no heading 'Rollback'"])

    def test_a_blank_verify_command_fails(self) -> None:
        errors = self.errors([practice(verify="   ")])
        self.assertEqual(errors, ["/practices/0 (secret-scan): the verify command is blank"])

    def test_an_empty_verify_command_fails_the_schema(self) -> None:
        errors = self.errors([practice(verify="")])
        self.assertEqual(
            errors,
            [
                "/practices/0/verify: length 0 is below the minimum of 1",
                "/practices/0 (secret-scan): the verify command is blank",
            ],
        )

    def test_a_schema_violation_fails(self) -> None:
        entry = practice(key="Not_A_Slug", extra="x")
        del entry["not_applicable_when"]
        errors = self.errors([entry])
        places = sorted(error.split(": ", 1)[0] for error in errors)
        self.assertEqual(places, ["/practices/0", "/practices/0", "/practices/0/key"], errors)

    def test_an_unknown_top_level_field_or_version_fails_the_schema(self) -> None:
        self.write([], schema_version="9.9", notes="x")
        code, envelope = self.run_check()
        self.assertEqual(code, _common.EXIT_INVALID, envelope)
        self.assertEqual(len(envelope["data"]["errors"]), 2, envelope)

    def test_a_key_used_twice_fails(self) -> None:
        errors = self.errors([practice(), practice(step="1")])
        self.assertEqual(errors, ["/practices/1 (secret-scan): the key 'secret-scan' is already used by /practices/0"])

    def test_a_missing_list_is_a_usage_error(self) -> None:
        code, envelope = self.run_check()
        self.assertEqual(code, _common.EXIT_USAGE, envelope)
        self.assertIn("cannot read implement/baseline.json", envelope["data"]["error"])

    def test_a_list_that_is_not_json_is_a_usage_error(self) -> None:
        (self.root / bc.BASELINE).write_text("{not json", encoding="utf-8")
        code, envelope = self.run_check()
        self.assertEqual(code, _common.EXIT_USAGE, envelope)
        self.assertIn("implement/baseline.json is not JSON", envelope["data"]["error"])

    def test_a_schema_outside_the_subset_is_a_usage_error(self) -> None:
        (self.root / bc.SCHEMA).write_text('{"type": "object", "uniqueItems": true}', encoding="utf-8")
        self.write([])
        code, envelope = self.run_check()
        self.assertEqual(code, _common.EXIT_USAGE, envelope)
        self.assertIn("outside the JSON Schema subset", envelope["data"]["error"])

    def test_a_root_that_is_not_a_directory_is_a_usage_error(self) -> None:
        code, envelope = self.run_check("--root", str(self.root / "missing"))
        self.assertEqual(code, _common.EXIT_USAGE, envelope)


class RepositoryBaselineTests(unittest.TestCase):
    """This repository's own list and schema: the list `make check` guards."""

    def test_the_schema_is_inside_the_subset(self) -> None:
        schema = json.loads((bc.REPO / bc.SCHEMA).read_text(encoding="utf-8"))
        self.assertEqual(subset.lint_schema(schema), [])

    def test_the_repository_list_passes(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        code = _common.run_tool(bc.INFO, bc.handler, [], stdout=out, stderr=err)
        self.assertEqual(code, _common.EXIT_OK, out.getvalue())

    def test_step_numbers_reads_this_repositorys_playbook_steps(self) -> None:
        page = (bc.REPO / bc.PLAYBOOKS / "configure-quality-tools.md").read_text(encoding="utf-8")
        numbers = bc.step_numbers(page)
        self.assertTrue({"1", "2", "2.4", "6"} <= numbers, sorted(numbers))
        self.assertIn("Tool currency", bc.headings(page))


if __name__ == "__main__":
    unittest.main()
