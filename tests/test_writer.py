"""The shared-log writer: path rule, modes, one append per line, no-op on Windows."""
from __future__ import annotations

import json
import re
import os
import stat
import sys
from datetime import datetime, timezone, timedelta

import pytest

from commit_garden.sources.events import EventLogReader
from commit_garden.sources import writer
from commit_garden.state import load_state  # noqa: F401  (keeps import surface honest)

DATA = {"stage": 7, "health": 0.75, "change": "grow", "x": 1, "y": 2, "screen": "S"}

posix_writer = pytest.mark.skipif(sys.platform == "win32", reason="the shared-log writer is a no-op on Windows")


@posix_writer
def test_line_format_and_json_shape(tmp_path):
    log = tmp_path / "d" / "events.jsonl"
    now = datetime(2026, 12, 11, 10, 2, 0, tzinfo=timezone(timedelta(hours=1)))
    assert writer.append_event("garden", DATA, env={"USELESS_FRIENDS_EVENTS": str(log)}, now=now)
    raw = log.read_text(encoding="utf-8")
    assert raw.endswith("\n") and raw.count("\n") == 1
    obj = json.loads(raw)
    ts = obj.pop("ts")
    assert obj == {"v": 1, "source": "commit-garden", "event": "garden", "data": DATA}
    # The writer renders local time with offset; which offset depends on the
    # machine, so assert the format and that it is the same instant.
    assert re.fullmatch(r"2026-12-1\d{1}T\d\d:\d\d:\d\d[+-]\d\d:\d\d", ts)
    assert datetime.fromisoformat(ts) == now
    assert list(json.loads(raw)) == ["v", "ts", "source", "event", "data"]


@posix_writer
def test_ts_is_local_with_offset_seconds(tmp_path):
    log = tmp_path / "e.jsonl"
    writer.append_event("garden", DATA, env={"USELESS_FRIENDS_EVENTS": str(log)})
    ts = json.loads(log.read_text())["ts"]
    assert datetime.fromisoformat(ts).utcoffset() is not None and "." not in ts


@posix_writer
def test_path_rule_env_then_xdg_then_home(tmp_path):
    a = tmp_path / "a.jsonl"
    assert writer.append_event("garden", DATA, env={"USELESS_FRIENDS_EVENTS": str(a)})
    assert a.exists()
    xdg = tmp_path / "xdg"
    assert writer.append_event("garden", DATA, env={"XDG_DATA_HOME": str(xdg)})
    assert (xdg / "useless-friends" / "events.jsonl").exists()


@posix_writer
def test_modes_folder_0700_file_0600(tmp_path):
    old = os.umask(0)
    try:
        log = tmp_path / "xdg" / "useless-friends" / "events.jsonl"
        assert writer.append_event("garden", DATA, env={"XDG_DATA_HOME": str(tmp_path / "xdg")})
    finally:
        os.umask(old)
    assert stat.S_IMODE(log.parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(log.stat().st_mode) == 0o600


@posix_writer
def test_appends_without_trim_or_rewrite(tmp_path):
    log = tmp_path / "e.jsonl"
    log.write_text('{"keep":1}\n')
    env = {"USELESS_FRIENDS_EVENTS": str(log)}
    ino = log.stat().st_ino
    for _ in range(3):
        writer.append_event("garden", DATA, env=env)
    lines = log.read_text().splitlines()
    assert lines[0] == '{"keep":1}' and len(lines) == 4 and log.stat().st_ino == ino


@posix_writer
def test_single_write_call(tmp_path, monkeypatch):
    calls = []
    real = os.write
    monkeypatch.setattr(os, "write", lambda fd, b: calls.append(b) or real(fd, b))
    writer.append_event("garden", DATA, env={"USELESS_FRIENDS_EVENTS": str(tmp_path / "e.jsonl")})
    assert len(calls) == 1 and calls[0].endswith(b"\n")


def test_windows_noop(tmp_path):
    log = tmp_path / "e.jsonl"
    assert writer.append_event("garden", DATA, env={"USELESS_FRIENDS_EVENTS": str(log)},
                               platform="win32") is False
    assert not log.exists()


def test_oversized_line_not_written(tmp_path):
    log = tmp_path / "e.jsonl"
    big = dict(DATA, screen="x" * 5000)
    assert writer.append_event("garden", big, env={"USELESS_FRIENDS_EVENTS": str(log)}) is False
    assert not log.exists()


def test_never_raises(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    assert writer.append_event("garden", DATA,
                               env={"USELESS_FRIENDS_EVENTS": str(blocker / "sub" / "e.jsonl")}) is False
    assert writer.append_event("garden", {"bad": object()},
                               env={"USELESS_FRIENDS_EVENTS": str(tmp_path / "e.jsonl")}) is False


@posix_writer
def test_reader_ignores_garden(tmp_path):
    from commit_garden.core import LogCursor
    log = tmp_path / "e.jsonl"
    writer.append_event("garden", DATA, env={"USELESS_FRIENDS_EVENTS": str(log)})
    assert writer.SOURCE == "commit-garden"
    from commit_garden.sources import events
    assert events.KNOWN_EVENTS == ("commit", "mood")
    reader = EventLogReader(log, LogCursor())
    assert reader.poll() == []


@posix_writer
def test_explicit_path_overrides_env(tmp_path):
    p = tmp_path / "x" / "e.jsonl"
    assert writer.append_event("garden", DATA, env={"USELESS_FRIENDS_EVENTS": str(tmp_path / "no")}, path=p)
    assert p.exists() and not (tmp_path / "no").exists()
