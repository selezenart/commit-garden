"""Regressions for the macOS 'Python quit unexpectedly' crashes and review fixes (offscreen).

The risky ones run in a subprocess so a crash fails the test instead of killing pytest.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
import time
import uuid
from datetime import datetime, timedelta

import pytest
from PySide6.QtCore import QEvent, QCoreApplication

from commit_garden import app as appmod
from notify_helper import NOTIFY_PRELUDE, notify_from_process
from commit_garden import macos, widget
from commit_garden.config import Config
from commit_garden.core import GardenState, PlantView
from commit_garden.sources.gitscan import ScanResult
from commit_garden.state import load_state, save_state

NOW = datetime(2026, 12, 11, 12, 0, 0)
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")


def run_py(code, tmp_path, timeout=60):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=SRC,
               COMMIT_GARDEN_HOME=str(tmp_path / "h"), HOME=str(tmp_path))
    return subprocess.run([sys.executable, "-X", "faulthandler", "-c", NOTIFY_PRELUDE + textwrap.dedent(code)],
                          env=env, cwd=str(tmp_path), capture_output=True, text=True, timeout=timeout)


def spin(app, cond, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end and not cond():
        app.processEvents()
        time.sleep(0.01)
    return cond()


# --- crash 1: ctypes / NSView ---------------------------------------------
def test_set_all_spaces_off_mac(monkeypatch):
    monkeypatch.setattr(macos.sys, "platform", "linux")
    assert macos.set_all_spaces(12345, True) is False


@pytest.mark.parametrize("bad", [0, -1, lambda: 0, lambda: 1 / 0])
def test_set_all_spaces_invalid_id_no_call(monkeypatch, bad):
    monkeypatch.setattr(macos.sys, "platform", "darwin")
    monkeypatch.setattr(macos, "_native_view_ok", lambda: True)
    import ctypes
    called = []
    monkeypatch.setattr(ctypes, "CFUNCTYPE", lambda *a, **k: called.append(1))
    assert macos.set_all_spaces(bad, True) is False
    assert not called


def test_set_all_spaces_fake_id_on_non_cocoa(qapp, monkeypatch):
    """Offscreen winIds are not NSViews: a fake id must never reach objc_msgSend."""
    monkeypatch.setattr(macos.sys, "platform", "darwin")
    import ctypes
    monkeypatch.setattr(ctypes.cdll, "LoadLibrary", lambda *_: pytest.fail("objc loaded"))
    assert macos.set_all_spaces(12345, True) is False


def test_widget_all_spaces_offscreen_is_safe(qapp, monkeypatch):
    monkeypatch.setattr(macos.sys, "platform", "darwin")
    view = PlantView("sprout", 5, 0.0)
    w = widget.PlantWidget(view, 3, True, True)
    w.show()
    w.set_always_on_top(False)  # recreates the native window; winId re-read fresh
    w.set_all_spaces(True)
    w.close()


def test_widget_passes_winid_callable(qapp, monkeypatch):
    seen = []
    monkeypatch.setattr(macos, "set_all_spaces", lambda wid, on: seen.append((wid, on)))
    view = PlantView("sprout", 5, 0.0)
    w = widget.PlantWidget(view, 3, True, True)
    w.show()
    assert seen and callable(seen[-1][0])
    n = len(seen)
    w.set_always_on_top(False)
    assert len(seen) == n + 1  # exactly once for the recreated native window (via showEvent)
    w.close()


def test_winid_not_read_off_cocoa(qapp, monkeypatch):
    monkeypatch.setattr(macos.sys, "platform", "darwin")
    called = []
    assert macos.set_all_spaces(lambda: called.append(1) or 5, True) is False
    assert not called


# --- crash 2: single instance -----------------------------------------------
def test_single_instance_connect_cycles_subprocess(tmp_path):
    r = run_py("""
        import gc, time, uuid
        from PySide6.QtWidgets import QApplication
        from commit_garden import app as a
        app = QApplication([])
        for i in range(8):
            name = "cg-" + uuid.uuid4().hex
            si = a.SingleInstance(name)
            assert si.listen()
            got = []
            si.show_requested.connect(lambda: got.append(1))
            for _ in range(3):
                assert notify(app, name)
            assert len(got) == 3
            for _ in range(20):
                app.processEvents(); time.sleep(0.003)
            gc.collect()
            si.close()
            del si
            gc.collect()
            for _ in range(20):
                app.processEvents(); time.sleep(0.003)
        print("ok")
    """, tmp_path)
    assert r.returncode == 0, r.stderr[-800:]
    assert "ok" in r.stdout


def test_second_listener_does_not_steal_live_socket(qapp):
    name = "cg-test-" + uuid.uuid4().hex
    a = appmod.SingleInstance(name)
    assert a.listen()
    fired = []
    a.show_requested.connect(lambda: fired.append(1))
    b = appmod.SingleInstance(name)
    assert b.listen() is False and b.other_running is True
    # a's server answers only while the event loop runs; the client is its own process
    assert notify_from_process(qapp, name) is True  # a is alive and reachable
    assert fired == [1]
    a.close()


class _AlwaysListens:
    """Stands in for a Windows named pipe: a second listen() on a used name succeeds."""
    def listen(self, name):
        return True

    def close(self):
        pass


def test_no_usable_lock_dir_asks_the_owner_before_listening(qapp, tmp_path, monkeypatch):
    name = "cg-test-" + uuid.uuid4().hex
    blocker = tmp_path / "file"
    blocker.write_text("x")
    bad = blocker / "sub"  # cannot be created: its parent is a file
    b = appmod.SingleInstance(name, lock_dir=bad)
    b._server = _AlwaysListens()
    monkeypatch.setattr(appmod, "owner_alive", lambda n, t=500: True)  # live owner
    assert b.listen() is False and b.other_running is True


def test_no_usable_lock_dir_live_owner_keeps_its_socket(qapp, tmp_path, monkeypatch):
    name = "cg-test-" + uuid.uuid4().hex
    bad = tmp_path / "file" / "sub"
    (tmp_path / "file").write_text("x")
    a = appmod.SingleInstance(name, lock_dir=bad)
    assert a.listen() is True
    b = appmod.SingleInstance(name, lock_dir=bad)
    monkeypatch.setattr(appmod, "owner_alive", lambda n, t=500: True)
    assert b.listen() is False and b.other_running is True
    assert a._server.isListening()
    a.close()


def test_no_usable_lock_dir_busy_owner_that_never_acks_is_not_replaced(qapp, tmp_path):
    name = "cg-test-" + uuid.uuid4().hex
    bad = tmp_path / "file" / "sub"
    (tmp_path / "file").write_text("x")
    a = appmod.SingleInstance(name, lock_dir=bad)
    assert a.listen() is True  # its loop does not run below: it accepts but never answers
    b = appmod.SingleInstance(name, lock_dir=bad)
    assert b.listen() is False and b.other_running is True
    assert a._server.isListening()
    a.close()


@pytest.mark.skipif(sys.platform == "win32", reason="no socket file on Windows")
def test_no_usable_lock_dir_replaces_a_stale_socket(qapp, tmp_path):
    name = "cg-test-" + uuid.uuid4().hex
    bad = tmp_path / "file" / "sub"
    (tmp_path / "file").write_text("x")
    r = run_py("""
        import os
        from PySide6.QtWidgets import QApplication
        from commit_garden import app as a
        app = QApplication([])
        si = a.SingleInstance(%r, lock_dir=%r)
        assert si.listen()
        os._exit(0)  # dies without cleaning up: the socket file stays
    """ % (name, str(bad)), tmp_path)
    assert r.returncode == 0, r.stderr[-500:]
    from PySide6.QtNetwork import QLocalServer
    probe = QLocalServer()
    assert not probe.listen(name)
    c = appmod.SingleInstance(name, lock_dir=bad)  # nobody answers: the stale socket goes
    assert c.listen() is True
    c.close()


def test_listen_fails_when_live_owner(qapp, tmp_path):
    name = "cg-test-" + uuid.uuid4().hex
    a = appmod.SingleInstance(name, lock_dir=tmp_path)
    assert a.listen()
    b = appmod.SingleInstance(name, lock_dir=tmp_path)
    assert b.listen() is False and b.other_running is True
    # a's socket still exists and was not removed
    assert a._server.isListening()
    a.close()


# --- crash 3: scan worker -------------------------------------------------------
def make_ctrl(qapp, tmp_path, cfg=None, state=None, clock=None):
    now = clock or (lambda: NOW)
    c = appmod.GardenController(cfg or Config(), [], state or GardenState(), None,
                                tmp_path / "state.json", tmp_path / "config.toml", now)
    c.start()
    return c


def test_scan_skipped_while_running(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(appmod, "resolve_author", lambda e: "me@x")
    calls = []

    def slow(repos, since, author, now_ts, cancel=None):
        calls.append(1)
        time.sleep(0.4)
        return ScanResult([], [], now_ts)

    monkeypatch.setattr(appmod, "scan", slow)
    c = make_ctrl(qapp, tmp_path, Config(repos=[str(tmp_path)]))
    c.start_scan()
    first = c._worker
    c.start_scan()
    assert c._worker is first
    assert spin(qapp, lambda: c._worker is None, 5)  # ref dropped after finished
    assert len(calls) == 1
    c.stop_scan()  # twice-safe, nothing running
    c.widget.close()


def test_quit_mid_scan_subprocess(tmp_path):
    r = run_py("""
        import time
        from datetime import datetime
        from pathlib import Path
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
        from commit_garden import app as a
        from commit_garden.config import Config
        from commit_garden.core import GardenState
        from commit_garden.sources.gitscan import ScanResult
        tmp = Path(".").resolve()
        app = QApplication([])
        a.resolve_author = lambda e: "me@x"
        def slow(repos, since, author, now_ts, cancel=None):
            cancel.wait(10)
            return ScanResult([], [], now_ts)
        a.scan = slow
        c = a.GardenController(Config(repos=[str(tmp)]), [], GardenState(), None,
                               tmp / "s.json", tmp / "c.toml", lambda: datetime(2026, 12, 11, 12))
        c.start()
        c.start_scan()
        c.start_scan()
        QTimer.singleShot(100, c.quit)
        app.aboutToQuit.connect(c.stop_scan)
        rc = app.exec()
        print("done", rc, c._worker is None or not c._worker.isRunning())
    """, tmp_path)
    assert r.returncode == 0, r.stderr[-800:]
    assert "done 0" in r.stdout


def test_quit_mid_scan_is_fast_when_cancellable(tmp_path):
    t0 = time.monotonic()
    test_quit_mid_scan_subprocess(tmp_path)  # fake scan waits on the cancel event (up to 10 s)
    assert time.monotonic() - t0 < 8


def test_quit_with_stubborn_scan_exits_via_os_exit(tmp_path):
    r = run_py("""
        import time
        from datetime import datetime
        from pathlib import Path
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
        from commit_garden import app as a
        from commit_garden.config import Config
        from commit_garden.core import GardenState
        from commit_garden.sources.gitscan import ScanResult
        tmp = Path(".").resolve()
        app = QApplication([])
        a.SCAN_WAIT_MS = 300
        a.resolve_author = lambda e: "me@x"
        a.scan = lambda repos, since, author, now_ts, cancel=None: (time.sleep(15), ScanResult([], [], 1))[1]
        c = a.GardenController(Config(repos=[str(tmp)]), [], GardenState(), None,
                               tmp / "s.json", tmp / "c.toml", lambda: datetime(2026, 12, 11, 12))
        c.start()
        c.start_scan()
        QTimer.singleShot(100, c.quit)
        app.exec()
        print("not reached")
    """, tmp_path, timeout=12)
    assert r.returncode == 0, r.stderr[-800:]
    assert "not reached" not in r.stdout
    assert (tmp_path / "s.json").exists()  # state saved before os._exit


def test_run_cancellable_kills_child(tmp_path):
    import threading
    from commit_garden.sources.gitscan import ScanCancelled, run_cancellable
    ev = threading.Event()
    threading.Timer(0.3, ev.set).start()
    t0 = time.monotonic()
    with pytest.raises(ScanCancelled):
        run_cancellable(["sleep", "30"], ev, 20)
    assert time.monotonic() - t0 < 3


def test_scan_cancel_between_repos(tmp_path):
    import threading
    from commit_garden.sources.gitscan import scan
    ev = threading.Event()
    seen = []

    def run(args, **kw):
        seen.append(args[2])
        ev.set()
        return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    a = tmp_path / "a"; a.mkdir()
    b = tmp_path / "b"; b.mkdir()
    scan([a, b], 0, "me", 1, run=run, cancel=ev)
    assert len(seen) == 1


# --- review fixes -------------------------------------------------------------
def test_f3_start_defers_evaluation_until_first_scan(qapp, tmp_path):
    st = GardenState()
    st.last_day_evaluated = NOW.date() - timedelta(days=5)
    st.wilt = 0.2
    c = make_ctrl(qapp, tmp_path, Config(repos=[str(tmp_path)]), st)
    assert c.state.last_day_evaluated == NOW.date() - timedelta(days=5) and c.state.wilt == 0.2
    c.on_scan(ScanResult([], [], 5))
    assert c.state.last_day_evaluated == NOW.date() - timedelta(days=1)
    assert c.state.wilt > 0.2
    c.widget.close()


def test_f3_no_repos_evaluates_at_start(qapp, tmp_path):
    st = GardenState()
    st.last_day_evaluated = NOW.date() - timedelta(days=5)
    c = make_ctrl(qapp, tmp_path, Config(), st)
    assert c.state.last_day_evaluated == NOW.date() - timedelta(days=1)
    c.widget.close()


def test_f3_no_author_releases_evaluation(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(appmod, "resolve_author", lambda e: None)
    st = GardenState()
    st.last_day_evaluated = NOW.date() - timedelta(days=5)
    c = make_ctrl(qapp, tmp_path, Config(repos=[str(tmp_path)]), st)
    c.start_scan()
    assert c.state.last_day_evaluated == NOW.date() - timedelta(days=1)
    c.widget.close()


def test_f4_scale_validated(tmp_path):
    for bad, want in ((0, None), (5, None), (100, None), (6, 6)):
        p = tmp_path / "s.json"
        s = GardenState()
        save_state(p, s)
        data = json.loads(p.read_text())
        data.setdefault("ui", {})["scale"] = bad
        p.write_text(json.dumps(data))
        assert load_state(p)[0].ui.scale == want


def test_f5_context_menu_deleted(qapp, monkeypatch):
    from PySide6.QtWidgets import QMenu
    view = PlantView("sprout", 5, 0.0)
    w = widget.PlantWidget(view, 3, True, False)

    class FakeMenu(QMenu):
        def exec(self, *a):
            return None

    monkeypatch.setattr(widget, "QMenu", FakeMenu)

    class Ev:
        def globalPos(self):
            return w.pos()

    for _ in range(3):
        w.contextMenuEvent(Ev())
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    assert not w.findChildren(QMenu)


def test_f6_tooltip_is_escaped(qapp):
    view = PlantView("sprout", 5, 0.0)
    w = widget.PlantWidget(view, 3, True, False)
    w.set_tooltip_text("last: fix <b>x</b> <img src=a> & more\nline2")
    tip = w.toolTip()
    assert "<b>" not in tip and "<img" not in tip
    assert "&lt;b&gt;" in tip and "&amp;" in tip and "\nline2" in tip


def test_f7_midnight_reads_log_first(qapp, tmp_path):
    clock = {"now": NOW}
    c = make_ctrl(qapp, tmp_path, clock=lambda: clock["now"])
    with open(os.environ["USELESS_FRIENDS_EVENTS"], "w") as f:
        f.write(json.dumps({"v": 1, "event": "commit", "ts": "2026-12-11T23:59:59+00:00",
                            "data": {"hash": "abcdef1", "message": "m", "repo": "r"}}) + "\n")
    clock["now"] = NOW + timedelta(days=1)
    c.on_tick()
    assert c.state.commits == 1
    c.widget.close()


def test_f8_f12_attributes_and_no_client_list(qapp, tmp_path):
    c = make_ctrl(qapp, tmp_path)
    assert c._tray_menu is None
    assert not hasattr(appmod.SingleInstance("x"), "_clients")
    c.widget.close()


def test_f9_wayland_prefix(qapp, monkeypatch):
    from PySide6.QtGui import QGuiApplication
    for name, want in (("wayland", True), ("wayland-egl", True), ("xcb", False), ("cocoa", False)):
        monkeypatch.setattr(QGuiApplication, "platformName", staticmethod(lambda n=name: n))
        assert widget.is_wayland() is want


def test_f10_solid_bg():
    assert widget.SOLID_BG.name() == "#2b2236"


def test_r3_pending_evaluation_survives_midnight_while_scanning(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(appmod, "resolve_author", lambda e: "me@x")
    gate = []

    def slow(repos, since, author, now_ts, cancel=None):
        cancel.wait(5) if not gate else None
        return ScanResult([], [], now_ts)

    monkeypatch.setattr(appmod, "scan", slow)
    clock = {"now": NOW}
    st = GardenState()
    st.last_day_evaluated = NOW.date() - timedelta(days=5)
    c = make_ctrl(qapp, tmp_path, Config(repos=[str(tmp_path)]), st, lambda: clock["now"])
    c.start_scan()
    assert c._worker.isRunning()
    clock["now"] = NOW + timedelta(days=1)
    c.on_tick()
    assert c._eval_pending is True
    assert c.state.last_day_evaluated == NOW.date() - timedelta(days=5)
    c.stop_scan()
    c.widget.close()


def test_r3_disconnected_sockets_are_deleted_subprocess(tmp_path):
    r = run_py("""
        import time, uuid
        from PySide6.QtCore import QCoreApplication, QEvent
        from PySide6.QtNetwork import QLocalSocket
        from PySide6.QtWidgets import QApplication
        from commit_garden import app as a
        app = QApplication([])
        name = "cg-" + uuid.uuid4().hex
        si = a.SingleInstance(name)
        assert si.listen()
        for _ in range(5):
            assert notify(app, name)  # connects, writes, waits for the ack, disconnects
        # clients that give up (no ack) before the owner's loop ever runs: already gone when it does
        for _ in range(3):
            assert not notify(app, name, serve=False, wait_ms=300)
        end = time.time() + 2
        while time.time() < end:
            app.processEvents()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
            if not si.findChildren(QLocalSocket):
                break
            time.sleep(0.01)
        print("children", len(si.findChildren(QLocalSocket)))
    """, tmp_path)
    assert r.returncode == 0, r.stderr[-800:]
    assert "children 0" in r.stdout


def test_run_exception_after_scan_start_does_not_abort(tmp_path):
    """run() starts the git scan before the tray and widget exist; if one of them raises,
    the scan thread must be stopped before interpreter shutdown (Qt aborts on a running QThread)."""
    r = run_py("""
        from pathlib import Path
        from commit_garden import app as a
        tmp = Path(".").resolve()
        cfg = a.config_path()
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text('repos = ["%s"]\\n' % tmp.as_posix(), encoding="utf-8")
        a.resolve_author = lambda e: "me@x"
        def slow(repos, since, author, now_ts, cancel=None):
            cancel.wait(10)
            return a.ScanResult([], [], now_ts) if hasattr(a, "ScanResult") else None
        a.scan = slow
        def boom(self):
            w = self._worker
            print("scan-running", w is not None and w.isRunning(), flush=True)
            raise RuntimeError("boom in setup_tray")
        a.GardenController.setup_tray = boom
        a.run()
    """, tmp_path)
    assert r.returncode == 1, (r.returncode, r.stderr[-800:])
    assert "boom in setup_tray" in r.stderr
    assert "QThread: Destroyed" not in r.stderr
    assert "scan-running True" in r.stdout  # the exception really hit while a scan was running
