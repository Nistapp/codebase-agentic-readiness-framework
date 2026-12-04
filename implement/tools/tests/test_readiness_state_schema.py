# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The readiness-state schema accepts its examples and refuses each planted breakage with a known message.

`schema/readiness-state.schema.json` is the format of the state `tools/progress.py` writes. A breakage the schema can
express (a bad status, an unknown theme, an extra key, a bad SHA, a missing field) is refused by the schema; one it
cannot (a missing reason, a repeated finding, a theme list out of order) is refused by `progress.state_rule_errors`.
Standard library only.
"""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path
from typing import Any, Callable

import _implement_paths
import _common
import _jsonschema_subset as subset
import progress

SCHEMA_DIR = _implement_paths.AUDIT / "schema"
SCHEMA_PATH = SCHEMA_DIR / "readiness-state.schema.json"
EXAMPLES = (
    SCHEMA_DIR / "examples" / "readiness-state.example-service.json",
    SCHEMA_DIR / "examples" / "readiness-state.example-service.in-progress.json",
)


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def item(state: dict[str, Any], finding: str) -> dict[str, Any]:
    found: dict[str, Any] = next(entry for entry in state["items"] if entry["finding"] == finding)
    return found


class ReadinessStateSchemaCase(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = load(SCHEMA_PATH)
        self.example = load(EXAMPLES[1])

    def schema_messages(self, document: Any) -> list[str]:
        return [str(found) for found in subset.SubsetValidator(self.schema).validate(document)]

    def broken(self, change: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
        document: dict[str, Any] = copy.deepcopy(self.example)
        change(document)
        return document

    def test_the_schema_is_in_the_subset_and_names_its_version(self) -> None:
        self.assertEqual(subset.lint_schema(self.schema), [])
        self.assertEqual(self.schema["$id"], "urn:codebase-agentic-readiness-framework:readiness-state:0.3")
        self.assertEqual(self.schema["properties"]["schema_version"]["const"], progress.SCHEMA_VERSION)
        self.assertEqual(progress.SCHEMA_VERSION, "0.3")

    def test_a_state_without_a_digest_is_not_valid(self) -> None:
        older = copy.deepcopy(self.example)
        del older["source_reports"][0]["sha256"]
        self.assertTrue(any("sha256" in error for error in progress.state_errors(older)))

    def test_an_older_state_schema_is_refused_with_a_plain_message(self) -> None:
        older = copy.deepcopy(self.example)
        older["schema_version"] = "0.2"
        with self.assertRaises(_common.ValidationFailed) as caught:
            progress.refuse_unknown_state_schema(older)
        self.assertEqual(
            str(caught.exception),
            "the state has schema '0.2' (made by framework v0.3.2); these tools read schema '0.3'. Move the old "
            "state files aside and run init again from a final report (recommended), or use framework v0.3.2 to "
            "resume it.",
        )

    def test_a_full_commit_id_is_refused_where_the_state_keeps_12_digits(self) -> None:
        for where in ("framework", "last_framework"):
            with self.subTest(where=where):
                broken = copy.deepcopy(self.example)
                broken[where]["revision"] = "ab" * 20
                self.assertTrue(any(f"/{where}/revision" in error for error in progress.state_errors(broken)))
        broken = copy.deepcopy(self.example)
        broken["source_reports"][0]["git_sha"] = "ab" * 20
        self.assertTrue(any("/source_reports/0/git_sha" in error for error in progress.state_errors(broken)))

    def test_every_example_is_valid(self) -> None:
        for path in EXAMPLES:
            with self.subTest(path.name):
                self.assertEqual(progress.state_errors(load(path)), [])

    def test_the_status_lists_match_the_tool(self) -> None:
        item_schema = self.schema["$defs"]["item"]["properties"]
        self.assertEqual(tuple(item_schema["status"]["enum"]), progress.ITEM_STATUSES)
        self.assertEqual(tuple(self.schema["$defs"]["themeId"]["enum"]), progress.THEME_IDS)

    def test_the_schema_refuses_each_planted_breakage(self) -> None:
        cases: list[tuple[str, Callable[[dict[str, Any]], None], str]] = [
            ("bad status", lambda d: item(d, "F-001").update(status="finished"), "/items/0/status: expected one of"),
            ("unknown theme", lambda d: item(d, "F-001").update(theme="T9"), "/items/0/theme: expected one of"),
            ("extra key", lambda d: d.update(extra=1), "/: unexpected property: 'extra'"),
            ("extra item key", lambda d: item(d, "F-001").update(owner="x"), "/items/0: unexpected property: 'owner'"),
            (
                "short sha",
                lambda d: item(d, "F-001").update(commits=["abc"]),
                "/items/0/commits/0: does not match the pattern",
            ),
            ("upper-case sha", lambda d: d["source_reports"][0].update(git_sha="A" * 40), "/source_reports/0/git_sha"),
            (
                "missing reason key",
                lambda d: item(d, "F-001").pop("reason"),
                "/items/0: missing the required property 'reason'",
            ),
            ("bad date", lambda d: d["log"][0].update(date="29/10/2026"), "/log/0/date: does not match the pattern"),
            ("wrong version", lambda d: d.update(schema_version="0.2"), "/schema_version:"),
            ("short digest", lambda d: d["source_reports"][0].update(sha256="ab"), "/source_reports/0/sha256"),
            ("upper-case digest", lambda d: d["source_reports"][0].update(sha256="A" * 64), "/source_reports/0/sha256"),
            ("negative debt", lambda d: item(d, "F-001")["debt"][0].update(count=-1), "/items/0/debt/0/count"),
            (
                "agent preference",
                lambda d: d["preferences"][0].update(by="agent"),
                '/preferences/0/by: expected "owner"',
            ),
            ("no report", lambda d: d.update(source_reports=[]), "/source_reports: 0 items is below the minimum"),
            ("seven themes", lambda d: d["themes"].pop(), "/themes: 7 items is below the minimum"),
            ("absolute path", lambda d: d["source_reports"][0].update(path="/abs"), "/source_reports/0/path"),
        ]
        for name, change, expected in cases:
            with self.subTest(name):
                found = self.schema_messages(self.broken(change))
                self.assertTrue(any(message.startswith(expected) for message in found), found)

    def test_the_tool_refuses_what_the_schema_cannot_express(self) -> None:
        cases: list[tuple[str, Callable[[dict[str, Any]], None], str]] = [
            ("skipped without reason", lambda d: item(d, "F-004").update(reason=None), "status skipped needs a reason"),
            ("blocked without reason", lambda d: item(d, "F-003").update(status="blocked"), "status blocked needs"),
            ("agent skip", lambda d: item(d, "F-004").update(by="agent"), "only the owner sets status skipped"),
            ("done with debt", lambda d: item(d, "F-001").update(status="done"), "partial, never done"),
            ("repeated finding", lambda d: d["items"].append(copy.deepcopy(d["items"][0])), "already at /items/0"),
            ("rejected and queued", lambda d: d["not_queued"][0].update(finding="F-001"), "already at /items/0"),
            ("themes out of order", lambda d: d["themes"].reverse(), "/themes: must be T1"),
            (
                "repeated preference",
                lambda d: d["preferences"].append(copy.deepcopy(d["preferences"][0])),
                "already set",
            ),
        ]
        for name, change, expected in cases:
            with self.subTest(name):
                document = self.broken(change)
                self.assertEqual(self.schema_messages(document), [])
                errors = progress.state_errors(document)
                self.assertTrue(any(expected in error for error in errors), errors)

    def test_the_optional_baseline_list_holds_baseline_items_with_no_finding(self) -> None:
        document = copy.deepcopy(self.example)
        self.assertNotIn("baseline", document, "a state with no answered practice has no baseline list")
        document["preferences"].append(
            {"key": "baseline.ci", "value": "apply", "reason": "r", "by": "owner", "date": "2026-11-01", "phase": "s1"}
        )
        document["baseline"] = [
            {
                "key": "ci",
                "title": "A CI workflow runs the gate",
                "playbook": "add-ci-parity",
                "step": "2",
                "verify": "test -f ci.yml",
                "theme": "T4",
                "status": "done",
                "by": "agent",
                "date": "2026-11-01",
                "reason": None,
                "commits": ["aaaabbbbcccc"],
                "verification": {"command": "test -f ci.yml", "result": "exit 0"},
                "debt": [],
                "notes": "",
            }
        ]
        self.assertEqual(self.schema_messages(document), [])
        self.assertEqual(progress.state_errors(document), [])
        document["baseline"][0]["finding"] = "F-001"
        self.assertTrue(any(m.startswith("/baseline/0: unexpected property") for m in self.schema_messages(document)))


if __name__ == "__main__":
    unittest.main()
