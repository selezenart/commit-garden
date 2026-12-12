import json
import os

import pytest
from datetime import date, datetime, timedelta, timezone

from commit_garden.core import LogCursor
from commit_garden.sources.events import Event, EventLogReader, parse_line, to_commit

GOBLIN = (
    '{"v":1,"ts":"2026-12-09T21:40:00+01:00","source":"prompt-goblin","event":"commit",'
    '"data":{"repo":"libft","branch":"main","hash":"3f2a9c1","message":"fix: leak in ft_split"}}'
)


def line(**kw):
    d = {"v": 1, "ts": "2026-12-09T21:40:00+01:00", "event": "commit", "data": {"hash": "abcdef1"}}
    d.update(kw)
    return json.dumps(d) + "\n"


def test_missing_then_created(tmp_path):
    p = tmp_path / "e.jsonl"
    r = EventLogReader(p)
    assert r.poll() == [] and r.exists is False
    p.write_text(line())
    assert len(r.poll()) == 1 and r.exists is True


def test_first_run_reads_all_and_appends_once(tmp_path):
    p = tmp_path / "e.jsonl"
    p.write_text(line() + line(event="mood", data={"mood": "happy"}))
    r = EventLogReader(p)
    assert [e.event for e in r.poll()] == ["commit", "mood"]
    assert r.poll() == []
    with open(p, "a") as f:
        f.write(line())
    assert len(r.poll()) == 1
    assert r.poll() == []
    assert r.cursor.path == str(p) and r.cursor.offset == p.stat().st_size


def test_partial_line_not_consumed(tmp_path):
    p = tmp_path / "e.jsonl"
    full = line()
    p.write_bytes(full.encode() + full.encode()[:10])
    r = EventLogReader(p)
    assert len(r.poll()) == 1
    assert r.cursor.offset == len(full.encode())
    with open(p, "ab") as f:
        f.write(full.encode()[10:])
    assert len(r.poll()) == 1
    assert r.poll() == []


def test_truncation_restarts(tmp_path):
    p = tmp_path / "e.jsonl"
    p.write_text(line() + line())
    r = EventLogReader(p)
    assert len(r.poll()) == 2
    p.write_text(line())
    assert len(r.poll()) == 1


def test_rotation_new_inode(tmp_path):
    p = tmp_path / "e.jsonl"
    p.write_text(line())
    r = EventLogReader(p)
    r.poll()
    old = r.cursor.inode
    new = tmp_path / "new"
    new.write_text(line() + line() + line())
    os.replace(new, p)
    if os.stat(p).st_ino == old:  # pragma: no cover - inode reuse
        return
    assert len(r.poll()) == 3
    assert r.cursor.inode == os.stat(p).st_ino


@pytest.mark.parametrize("mtime_step_ns", [5_000_000_000, 0])  # 0: coarse file times, as on Ubuntu 22.04
def test_same_inode_same_size_rewrite_is_detected(tmp_path, mtime_step_ns):
    """Inode reuse (delete + recreate) simulated deterministically: rewrite in place."""
    p = tmp_path / "e.jsonl"
    p.write_text(line(data={"hash": "1111111"}))
    r = EventLogReader(p)
    assert len(r.poll()) == 1
    ino, size = os.stat(p).st_ino, os.stat(p).st_size
    st = os.stat(p)
    with open(p, "r+b") as f:  # same inode, same size, different bytes
        f.write(line(data={"hash": "2222222"}).encode())
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + mtime_step_ns))
    assert (os.stat(p).st_ino, os.stat(p).st_size) == (ino, size)
    got = r.poll()
    assert [e.data["hash"] for e in got] == ["2222222"]
    assert r.poll() == []  # idle afterwards


def test_append_after_unchanged_prefix_not_reread(tmp_path):
    p = tmp_path / "e.jsonl"
    p.write_text(line(data={"hash": "1111111"}))
    r = EventLogReader(p)
    r.poll()
    with open(p, "a") as f:
        f.write(line(data={"hash": "2222222"}))
    assert [e.data["hash"] for e in r.poll()] == ["2222222"]


def test_restart_with_saved_cursor_does_not_reread(tmp_path):
    p = tmp_path / "e.jsonl"
    p.write_text(line(data={"hash": "1111111"}))
    r = EventLogReader(p)
    r.poll()
    r2 = EventLogReader(p, r.cursor)
    assert r2.poll() == []


def test_inode_zero_or_none_skips_check(tmp_path):
    p = tmp_path / "e.jsonl"
    p.write_text(line())
    size = p.stat().st_size
    for ino in (0, None):
        r = EventLogReader(p, LogCursor(path=str(p), offset=size, inode=ino))
        assert r.poll() == []
    r = EventLogReader(p, LogCursor(path=str(p), offset=size, inode=p.stat().st_ino + 1))
    assert len(r.poll()) == 1


def test_cursor_other_path_resets(tmp_path):
    p = tmp_path / "e.jsonl"
    p.write_text(line() + line())
    r = EventLogReader(p, LogCursor(path="/elsewhere", offset=p.stat().st_size, inode=None))
    assert len(r.poll()) == 2


def test_bad_lines_skipped_later_lines_read(tmp_path):
    p = tmp_path / "e.jsonl"
    bad = [
        b"not json\n",
        b"[1,2]\n",
        b'"str"\n',
        b"\n",
        line(v=2).encode(),
        line(v=True).encode(),
        line(v="1").encode(),
        line(event="command").encode(),
        line(data=[1]).encode(),
        b'{"v":1,"event":"commit","data":{"hash":"\xff\xfe"}}\n',
    ]
    p.write_bytes(b"".join(bad) + line().encode())
    evs = EventLogReader(p).poll()
    assert len(evs) == 1 and evs[0].data["hash"] == "abcdef1"


def test_read_error_sets_last_error(tmp_path):
    d = tmp_path / "dir"
    d.mkdir()
    r = EventLogReader(d)
    assert r.poll() == []
    assert r.last_error is not None


def test_parse_line_timestamps():
    z = parse_line(line(ts="2026-12-09T20:40:00Z").encode())
    assert z.ts.utcoffset() == timedelta(0)
    o = parse_line(line(ts="2026-12-09T21:40:00+01:00").encode())
    assert o.ts.utcoffset() == timedelta(hours=1)
    assert parse_line(line(ts="garbage").encode()).ts is None
    assert parse_line(line(ts=5).encode()).ts is None
    j = json.loads(line())
    del j["ts"]
    assert parse_line(json.dumps(j).encode()).ts is None


def test_unknown_fields_ignored_and_mood():
    ev = parse_line(line(extra=1, event="mood", data={"mood": "x", "z": 1}).encode())
    assert ev.event == "mood" and ev.data == {"mood": "x", "z": 1}


def test_goblin_line_parses():
    ev = parse_line(GOBLIN.encode())
    now = datetime(2026, 12, 10, tzinfo=timezone.utc)
    c = to_commit(ev, now)
    assert c.hash == "3f2a9c1" and c.repo == "libft" and c.message == "fix: leak in ft_split"
    assert c.source == "events" and c.day == datetime(2026, 12, 9, 21, 40, tzinfo=timezone(timedelta(hours=1))).astimezone().date()


NOW = datetime(2026, 12, 10, 12, 0)


def ev(data, ts=None, event="commit"):
    return Event(event, ts, data)


def test_to_commit_hash_rules():
    assert to_commit(ev({"hash": "ABCDEF1"}), NOW).hash == "abcdef1"
    for h in (None, "abc", "abcdefg", "", 123, "zzzzzzzz"):
        assert to_commit(ev({"hash": h}), NOW) is None
    assert to_commit(ev({}), NOW) is None
    assert to_commit(ev({"hash": "abcdef1"}, event="mood") if False else Event("mood", None, {"hash": "abcdef1"}), NOW) is None


def test_to_commit_days():
    assert to_commit(ev({"hash": "abcdef1"}), NOW).day == date(2026, 12, 10)
    assert to_commit(ev({"hash": "abcdef1"}, datetime(2026, 12, 1, 23, 59)), NOW).day == date(2026, 12, 1)
    aware = datetime(2026, 12, 1, 23, 30, tzinfo=timezone(timedelta(hours=1)))
    assert to_commit(ev({"hash": "abcdef1"}, aware), NOW).day == aware.astimezone().date()


def test_to_commit_defaults():
    c = to_commit(ev({"hash": "abcdef1", "message": 5, "repo": None}), NOW)
    assert c.message == "" and c.repo == ""
