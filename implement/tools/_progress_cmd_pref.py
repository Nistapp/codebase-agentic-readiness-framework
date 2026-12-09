# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 K. C. Ramakrishna

"""The `pref` command: the owner's preferences, and the baseline answers `baseline.<key>` with their items."""

from __future__ import annotations

import re
from typing import Any, Callable, Mapping

import _common
from _progress_next import playbook_themes
from _progress_state import BASELINE_PREFIX, BASELINE_VALUES
from _progress_transitions import (
    _refuse,
    baseline_answer,
    is_baseline_id,
    open_state,
    practice_for,
    record,
    require_owner,
    short,
)


PREF_KEY = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")


def _practice_theme(practice: Mapping[str, Any]) -> str:
    """The theme whose branch applies `practice`: the theme of its playbook."""
    theme = playbook_themes().get(practice["playbook"])
    if theme is None:
        raise _common.ValidationFailed(
            f"the baseline practice {practice['key']} names the playbook {practice['playbook']}, which no catalogue "
            "check lists, so it has no theme",
            hint="fix the practice's playbook in baseline.json",
        )
    return theme


def run_pref(args: Any, commit: Callable[..., _common.Result]) -> _common.Result:
    require_owner(args, f"pref {args.action}")
    if not PREF_KEY.match(args.key):
        raise _common.ValidationFailed(
            f"the change would make the state invalid: {args.key!r} is not a preference key",
            hint="keys are lower case letters, digits, dot, underscore and hyphen (at most 64, not starting with a "
            "symbol), for example node.version-file",
        )
    if args.action == "set" and args.value is None:
        raise _refuse("pref set needs a value: pref set KEY VALUE --reason TEXT")
    if args.action == "unset" and args.value is not None:
        raise _refuse("pref unset takes only the key")
    practice: Mapping[str, Any] | None = None
    if is_baseline_id(args.key):
        # An unset needs only the key: it still works for a practice a later list no longer holds.
        name = args.key[len(BASELINE_PREFIX) :]
        practice = practice_for(args.key) if args.action == "set" else {"key": name}
    if practice is not None and args.action == "set" and args.value not in BASELINE_VALUES:
        raise _refuse(
            f"{args.key} takes apply or skip, not {args.value!r}",
            f"pref set {args.key} apply (the default) or pref set {args.key} skip --reason TEXT",
        )
    label, path, state = open_state(args)
    existing = next((pref for pref in state["preferences"] if pref["key"] == args.key), None)
    if args.action == "unset":
        if existing is None:
            raise _refuse(f"there is no preference {args.key}")
        state["preferences"].remove(existing)
        then = f"; {baseline_answer(state, practice, '', args)}" if practice is not None else ""
        record(state, args, f"preference {args.key} unset: {short(args.reason)}{then}")
        return commit(args, label, path, state, f"unset preference {args.key}")
    if existing is not None and existing["value"] == args.value:
        raise _refuse(f"preference {args.key} already has that value")
    then = ""
    if practice is not None:
        then = f"; {baseline_answer(state, practice, _practice_theme(practice), args)}"
    entry = {
        "key": args.key,
        "value": args.value,
        "reason": args.reason,
        "by": "owner",
        "date": args.date,
        "phase": args.phase,
    }
    if existing is None:
        state["preferences"].append(entry)
        record(state, args, f"preference {args.key} set to {short(args.value)}: {short(args.reason)}{then}")
    else:
        state["preferences"][state["preferences"].index(existing)] = entry
        record(
            state,
            args,
            f"preference {args.key} changed from {short(existing['value'])} to {short(args.value)}: "
            f"{short(args.reason)}{then}",
        )
    return commit(args, label, path, state, f"set preference {args.key}")
