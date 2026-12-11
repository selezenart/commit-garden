"""Qt adapters: event log watcher and the git scan thread (offscreen)."""
from __future__ import annotations

import json
import time

from PySide6.QtCore import QCoreApplication

from commit_garden.sources.events import EventLogReader
from commit_garden.sources.gitscan import ScanResult
from commit_garden.sources.qt_adapters import EventLogWatcher, GitScanWorker


def spin(app, cond, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end and not cond():
        app.processEvents()
        time.sleep(0.01)
    return cond()


def line(h="abcdef1"):
    return json.dumps({"v": 1, "event": "commit", "ts": "2026-12-11T10:00:00+00:00",
                       "data": {"hash": h, "message": "m", "repo": "r"}}) + "\n"


def test_watcher_emits_after_append(qapp, tmp_path):
    p = tmp_path / "ev" / "events.jsonl"
    p.parent.mkdir()
    p.write_text("")
    w = EventLogWatcher(EventLogReader(p), poll_ms=500)
    got = []
    w.events_ready.connect(got.extend)
    w.start()
    t0 = time.monotonic()
    with open(p, "a") as f:
        f.write(line())
    assert spin(qapp, lambda: len(got) == 1, 2.5)
    assert time.monotonic() - t0 < 2.5
    assert got[0].data["hash"] == "abcdef1"
    w.stop()


def test_watcher_file_created_later(qapp, tmp_path):
    p = tmp_path / "events.jsonl"
    w = EventLogWatcher(EventLogReader(p), poll_ms=200)
    got = []
    w.events_ready.connect(got.extend)
    w.start()
    p.write_text(line("1234567"))
    assert spin(qapp, lambda: len(got) == 1, 2.5)
    w.stop()


def test_watcher_survives_rotation(qapp, tmp_path):
    p = tmp_path / "events.jsonl"
    p.write_text(line("1111111"))
    w = EventLogWatcher(EventLogReader(p), poll_ms=200)
    got = []
    w.events_ready.connect(got.extend)
    w.start()
    assert len(got) == 1
    p.unlink()
    p.write_text(line("2222222"))
    assert spin(qapp, lambda: len(got) == 2, 2.5)
    w.stop()


def test_scan_worker_delivers_on_gui_thread(qapp):
    import threading
    seen = {}
    res = ScanResult(commits=[], errors=["x"], finished_ts=5)

    def fn():
        seen["worker"] = threading.get_ident()
        return res

    wk = GitScanWorker(fn)
    got = []

    def recv(r):
        seen["slot"] = threading.get_ident()
        got.append(r)

    wk.finished_scan.connect(recv)
    wk.start()
    assert spin(qapp, lambda: bool(got))
    wk.wait(2000)
    assert got[0] is res
    assert seen["slot"] == threading.main_thread().ident
    assert seen["worker"] != seen["slot"]


def test_scan_worker_exception_becomes_error(qapp):
    def boom():
        raise RuntimeError("no")

    wk = GitScanWorker(boom)
    got = []
    wk.finished_scan.connect(got.append)
    wk.start()
    assert spin(qapp, lambda: bool(got))
    wk.wait(2000)
    assert got[0].errors and got[0].commits == []
