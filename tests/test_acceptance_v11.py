"""v1.1 (T11) end to end, offscreen: running controller + watcher, tmp events file only."""
from __future__ import annotations

import json
import sys
import time

import pytest

from test_acceptance import controller, goblin_line, spin, stop

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the shared-log writer is a no-op on Windows (POSIX modes, O_APPEND)")


def garden_lines(p):
    out = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
    return [e for e in out if e["event"] == "garden"]


def settle(qapp, secs):
    spin(qapp, lambda: False, secs)


def test_goblin_commit_appends_one_garden_grow_line_no_loop(qapp, tmp_path):
    ev = tmp_path / "events.jsonl"
    ev.write_text("")
    c = controller(tmp_path)
    c.start_sources(poll_ms=100)
    try:
        with open(ev, "a") as f:
            f.write(goblin_line("aa11bb2"))
        assert spin(qapp, lambda: len(garden_lines(ev)) >= 1, 2.5)
        settle(qapp, 1.0)  # the writer's own line must not be read as a commit or re-trigger
        g = garden_lines(ev)
        assert len(g) == 1
        d = g[0]["data"]
        assert g[0]["source"] == "commit-garden" and d["change"] == "grow"
        assert d["stage"] == 1 and d["health"] == 1.0
        assert c.state.commits == 1
        assert len(ev.read_text().splitlines()) == 2
        # a second distinct commit: exactly one more, stage 2
        with open(ev, "a") as f:
            f.write(goblin_line("cc33dd4"))
        assert spin(qapp, lambda: len(garden_lines(ev)) >= 2, 2.5)
        settle(qapp, 0.6)
        g = garden_lines(ev)
        assert [e["data"]["stage"] for e in g] == [1, 2] and c.state.commits == 2
        assert len(ev.read_text().splitlines()) == 4
    finally:
        stop(c)


def test_duplicate_hash_appends_nothing(qapp, tmp_path):
    ev = tmp_path / "events.jsonl"
    ev.write_text("")
    c = controller(tmp_path)
    c.start_sources(poll_ms=100)
    try:
        with open(ev, "a") as f:
            f.write(goblin_line("ee55ff6"))
        assert spin(qapp, lambda: len(garden_lines(ev)) >= 1, 2.5)
        before = ev.read_text()
        with open(ev, "a") as f:
            f.write(goblin_line("ee55ff6"))
        after = before + goblin_line("ee55ff6")
        settle(qapp, 0.8)
        assert ev.read_text().count('"event":"garden"') == 1
        assert len(garden_lines(ev)) == 1 and c.state.commits == 1
        assert ev.read_text().startswith(before) and len(ev.read_text().splitlines()) == 3
    finally:
        stop(c)


def test_replant_appends_exactly_one(qapp, tmp_path):
    ev = tmp_path / "events.jsonl"
    ev.write_text("")
    c = controller(tmp_path)
    c.start_sources(poll_ms=100)
    try:
        c.on_replant()
        settle(qapp, 0.6)
        g = garden_lines(ev)
        assert len(g) == 1 and g[0]["data"]["change"] == "replant"
        assert g[0]["data"]["stage"] == 0 and g[0]["data"]["health"] == 1.0
        assert c.state.commits == 0
    finally:
        stop(c)
