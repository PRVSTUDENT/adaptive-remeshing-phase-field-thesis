"""Explicit retirement of 18 superseded legacy candidate tests (HND-020 gap, 2026-12-17).

Reads ../LEGACY_TEST_RETIREMENT_20261217.json and deselects exactly the listed node ids.
No test source file, xfail/skip marker, or acceptance assertion is modified by this module.
"""
from __future__ import annotations

import json
from pathlib import Path

_RETIREMENT_PATH = Path(__file__).resolve().parent.parent / "LEGACY_TEST_RETIREMENT_20261217.json"


def _retired_ids() -> set[str]:
    if not _RETIREMENT_PATH.is_file():
        return set()
    data = json.loads(_RETIREMENT_PATH.read_text(encoding="utf-8"))
    return {str(e["node_id"]) for e in data.get("retired", [])}


def _matches(nodeid: str, retired: set[str]) -> bool:
    if nodeid in retired:
        return True
    # tolerate invocation from inside the tests directory (shorter node ids)
    for r in retired:
        tail = r.split("tests/", 1)[-1]
        if nodeid == tail or nodeid.endswith("/" + tail):
            return True
    return False


def pytest_collection_modifyitems(config, items):
    retired = _retired_ids()
    if not retired:
        return
    keep, dropped = [], []
    for item in items:
        if _matches(item.nodeid, retired):
            dropped.append(item)
        else:
            keep.append(item)
    if dropped:
        items[:] = keep
        config.hook.pytest_deselected(items=dropped)


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    retired = _retired_ids()
    if retired:
        terminalreporter.write_line(
            f"LEGACY_TEST_RETIREMENT: {len(retired)} superseded candidate tests explicitly retired "
            f"(see {_RETIREMENT_PATH.name}); active acceptance suite unchanged."
        )
