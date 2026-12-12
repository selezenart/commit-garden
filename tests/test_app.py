"""App wiring: CLI dispatch, single instance, controller (offscreen, no dialogs, no real tray)."""
from __future__ import annotations

import json
import os
import sys
import time
import types
import uuid
from datetime import date, datetime, timedelta

import pytest

from commit_garden import app as appmod
from notify_helper import notify_from_process
from commit_garden.config import Config
from commit_garden.core import CommitEvent, GardenState
from commit_garden.sources.events import Event
from commit_garden.sources.gitscan import ScanResult
from commit_garden.state import load_state

NOW = datetime(2026, 12, 11, 12, 0, 0)
H1 = "a" * 40



def spin(app, cond, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end and not cond():
        app.processEvents()
        time.sleep(0.01)
    return cond()


def commit_event(h, day=NOW.date()):
    return Event("commit", datetime(day.year, day.month, day.day, 9, 0), {"hash": h, "message": "msg", "repo": "r"})


class Clock:
    def __init__(self, now=NOW):
        self.now = now

    def __call__(self):
        return self.now


@pytest.fixture
def make(qapp, tmp_path):
    made = []

    def _make(cfg=None, state=None, hints=(), state_hint=None, clock=None):
        cfg = cfg or Config()
        ctrl = appmod.GardenController(
            cfg, list(hints), state or GardenState(), state_hint,
            tmp_path / "state.json", tmp_path / "config.toml", clock or Clock())
        ctrl.start()
        made.append(ctrl)
        return ctrl

    yield _make
    for c in made:
        if c.widget is not None:
            c.widget.close()


# --- CLI ---------------------------------------------------------------
def test_parse_args_variants():
    assert appmod.parse_args([]).command is None
    assert appmod.parse_args(["doctor"]).command == "doctor"
    assert appmod.parse_args(["--install-autostart"]).install_autostart
    assert appmod.parse_args(["--uninstall-autostart"]).uninstall_autostart
    with pytest.raises(SystemExit):
        appmod.parse_args(["--install-autostart", "--uninstall-autostart"])
    with pytest.raises(SystemExit):
        appmod.parse_args(["bogus"])


def _fake(monkeypatch, name, **attrs):
    mod = types.ModuleType("commit_garden." + name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    monkeypatch.setitem(sys.modules, "commit_garden." + name, mod)
    monkeypatch.setattr(appmod.__package__ and sys.modules["commit_garden"], name, mod, raising=False)


def test_dispatch_doctor(monkeypatch):
    _fake(monkeypatch, "doctor", main=lambda out=None: 7)
    assert appmod.main(["doctor"]) == 7


def test_dispatch_autostart(monkeypatch, capsys):
    from pathlib import Path
    _fake(monkeypatch, "autostart", install=lambda: Path("/x/y"), uninstall=lambda: True)
    assert appmod.main(["--install-autostart"]) == 0
    assert str(Path("/x/y")) in capsys.readouterr().out
    assert appmod.main(["--uninstall-autostart"]) == 0
    _fake(monkeypatch, "autostart", install=lambda: Path("/x"), uninstall=lambda: False)
    assert appmod.main(["--uninstall-autostart"]) == 1


def test_main_runs_app(monkeypatch):
    monkeypatch.setattr(appmod, "run", lambda: 42)
    assert appmod.main([]) == 42


# --- single instance -------------------------------------------------------
def test_instance_name_per_user_and_dir(monkeypatch, tmp_path):
    a = appmod.instance_name()
    assert a.startswith("commit-garden-") and len(a) == len("commit-garden-") + 10
    monkeypatch.setenv("COMMIT_GARDEN_HOME", str(tmp_path / "other"))
    assert appmod.instance_name() != a


def test_single_instance_notify(qapp, tmp_path):
    name = "cg-test-" + uuid.uuid4().hex
    assert appmod.try_notify_running(name, 100) is False
    si = appmod.SingleInstance(name, lock_dir=tmp_path)
    assert si.listen()
    fired = []
    si.show_requested.connect(lambda: fired.append(1))
    assert notify_from_process(qapp, name) is True  # acknowledged, so delivered
    assert fired == [1]
    si.close()


def test_second_instance_loses_the_lock_even_if_listen_would_succeed(qapp, tmp_path):
    name = "cg-test-" + uuid.uuid4().hex
    a = appmod.SingleInstance(name, lock_dir=tmp_path)
    b = appmod.SingleInstance(name, lock_dir=tmp_path)
    assert a.listen()
    assert b.listen() is False and b.other_running is True
    assert a._server.isListening()
    a.close()
    assert b.listen() is True  # lock released on close
    b.close()


def test_stale_lock_of_dead_owner_is_taken_over(qapp, tmp_path):
    import socket
    import subprocess
    name = "cg-test-" + uuid.uuid4().hex
    # a lock file written by a process that is gone: pid + hostname + appname lines
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    (tmp_path / (name + ".lock")).write_text("%d\n%s\n%s\n" % (dead.pid, "python", socket.gethostname()))
    si = appmod.SingleInstance(name, lock_dir=tmp_path)
    assert si.listen() is True
    si.close()


def test_corrupt_lock_without_answering_owner_is_replaced(qapp, tmp_path):
    name = "cg-test-" + uuid.uuid4().hex
    lock = tmp_path / (name + ".lock")
    lock.write_text("")  # empty: names no owner
    old = time.time() - 60  # old enough for Qt to call it stale
    os.utime(lock, (old, old))
    si = appmod.SingleInstance(name, lock_dir=tmp_path)
    assert si.listen() is True
    si.close()


def test_corrupt_lock_with_live_owner_is_respected(qapp, tmp_path, monkeypatch):
    name = "cg-test-" + uuid.uuid4().hex
    (tmp_path / (name + ".lock")).write_text("garbage")
    monkeypatch.setattr(appmod, "try_notify_running", lambda n, t=500: True)  # an owner answers
    si = appmod.SingleInstance(name, lock_dir=tmp_path)
    assert si.listen() is False and si.other_running is True
    assert (tmp_path / (name + ".lock")).exists()


def test_run_second_launch_without_ack_prints_one_line(qapp, monkeypatch, capsys):
    class Fake:
        other_running = True
        lock_path = "x.lock"

        def __init__(self, name): pass
        def listen(self): return False

    monkeypatch.setattr(appmod, "SingleInstance", Fake)
    monkeypatch.setattr(appmod, "try_notify_running", lambda n, t=500: False)
    assert appmod.run() == 0
    out = capsys.readouterr().out
    assert out.count("\n") == 1 and "did not answer" in out and "x.lock" in out


# --- controller ----------------------------------------------------------
def test_commit_event_counts_sways_and_saves(make, qapp, tmp_path):
    ctrl = make()
    swayed = []
    ctrl.widget.play_sway = lambda: swayed.append(1)
    ctrl.on_events([commit_event("abcdef1")])
    assert ctrl.state.commits == 1
    assert swayed == [1]
    saved, _ = load_state(tmp_path / "state.json")
    assert saved.commits == 1


def test_one_sway_per_batch_and_dupe_no_sway(make):
    ctrl = make()
    swayed = []
    ctrl.widget.play_sway = lambda: swayed.append(1)
    ctrl.on_events([commit_event("abcdef1"), commit_event("abcdef2")])
    assert ctrl.state.commits == 2 and swayed == [1]
    ctrl.on_events([commit_event("abcdef1")])
    assert ctrl.state.commits == 2 and swayed == [1]


def test_same_commit_from_git_full_hash_not_counted_again(make):
    ctrl = make()
    ctrl.on_events([commit_event(H1[:7])])
    res = ScanResult([CommitEvent(H1, NOW.date(), "msg", "r", "git")], [], 100)
    ctrl.on_scan(res)
    assert ctrl.state.commits == 1
    assert ctrl.state.last_scan_ts == 100


def test_scan_errors_show_in_tooltip(make):
    ctrl = make()
    ctrl.on_scan(ScanResult([], ["repo: directory not found", "b: x"], 5))
    tip = ctrl.widget.toolTip()
    assert "repo: directory not found" in tip and "b: x" not in tip


def test_start_after_three_days_closed(make):
    st = GardenState(last_day_evaluated=NOW.date() - timedelta(days=4), wilt=0.0)
    ctrl = make(state=st)
    assert ctrl.state.wilt == pytest.approx(0.75)
    assert ctrl.widget._view.wilt == pytest.approx(0.75)


def test_broken_everything_still_starts_with_hints(make, tmp_path):
    bad_state = tmp_path / "state.json"
    bad_state.write_text("{nope")
    st, hint = load_state(bad_state)
    cfg_dir = tmp_path / "c"
    cfg_dir.mkdir()
    (cfg_dir / "config.toml").write_text("plant = [")
    from commit_garden.config import load_config
    cfg, cfg_hints = load_config(cfg_dir / "config.toml")
    ctrl = make(cfg=cfg, state=st, hints=cfg_hints, state_hint=hint)  # events file is missing
    tip = ctrl.widget.toolTip()
    assert "config.toml has an error" in tip
    assert "state was unreadable" in tip
    assert "No commits found yet" in tip


def test_day_change_on_tick(make):
    clock = Clock()
    ctrl = make(clock=clock)
    assert ctrl.state.wilt == 0.0
    ctrl.on_tick()
    assert ctrl.state.wilt == 0.0
    clock.now = NOW + timedelta(days=1)  # one empty day passes (yesterday = today)
    ctrl.on_tick()
    assert ctrl.state.wilt == pytest.approx(0.25)
    assert ctrl.state.last_day_evaluated == date(2026, 12, 11)
    ctrl.on_tick()  # same day again: nothing
    assert ctrl.state.wilt == pytest.approx(0.25)


def test_plant_change_resets_and_persists(make, tmp_path):
    ctrl = make()
    ctrl.on_events([commit_event("abcdef1")])
    ctrl.on_plant_chosen("cactus")
    assert ctrl.state.plant == "cactus" and ctrl.state.commits == 0
    assert ctrl.widget._view.plant == "cactus"
    saved, _ = load_state(tmp_path / "state.json")
    assert saved.plant == "cactus" and saved.seen_hashes
    ctrl.on_events([commit_event("abcdef1")])  # seen: never counted again
    assert ctrl.state.commits == 0


def test_plant_seeded_from_config(make):
    ctrl = make(cfg=Config(plant="fern"))
    assert ctrl.state.plant == "fern"


def test_replant(make):
    ctrl = make()
    ctrl.on_events([commit_event("abcdef1")])
    ctrl.on_replant()
    assert ctrl.state.commits == 0


def test_position_saved_on_moved(make, tmp_path):
    ctrl = make()
    ctrl.widget.moved.emit("scr@0,0,10x10", 5, 6)
    saved, _ = load_state(tmp_path / "state.json")
    assert saved.ui.positions["scr@0,0,10x10"] == [5, 6]


def test_scale_and_top_saved(make, tmp_path):
    ctrl = make()
    ctrl.widget.scale_chosen.emit(6)
    ctrl.widget.always_on_top_toggled.emit(False)
    saved, _ = load_state(tmp_path / "state.json")
    assert saved.ui.scale == 6 and saved.ui.always_on_top is False
    assert ctrl.widget.width() == 48 * 6


def test_events_file_read_at_start_and_cursor_saved(qapp, tmp_path, monkeypatch):
    ev = tmp_path / "events.jsonl"  # USELESS_FRIENDS_EVENTS from conftest
    ev.write_text(json.dumps({"v": 1, "event": "commit", "ts": "2026-12-11T09:00:00",
                              "data": {"hash": "abcdef1", "message": "m", "repo": "r"}}) + "\n")
    ctrl = appmod.GardenController(Config(), [], GardenState(), None, tmp_path / "s.json",
                                   tmp_path / "c.toml", Clock())
    ctrl.start()
    try:
        assert ctrl.state.commits == 1
        saved, _ = load_state(tmp_path / "s.json")
        assert saved.log.offset == ev.stat().st_size
    finally:
        ctrl.widget.close()


def test_watcher_drives_controller(qapp, tmp_path):
    ev = tmp_path / "events.jsonl"
    ev.write_text("")
    ctrl = appmod.GardenController(Config(), [], GardenState(), None, tmp_path / "s.json",
                                   tmp_path / "c.toml", Clock())
    ctrl.start()
    ctrl.start_sources(poll_ms=300)
    try:
        with open(ev, "a") as f:
            f.write(json.dumps({"v": 1, "event": "commit", "ts": "2026-12-11T09:00:00",
                                "data": {"hash": "abcdef9", "message": "m", "repo": "r"}}) + "\n")
        assert spin(qapp, lambda: ctrl.state.commits == 1, 2.5)
    finally:
        ctrl.watcher.stop()
        ctrl._day_timer.stop()
        ctrl.widget.close()


def test_no_author_hint(make, monkeypatch, tmp_path):
    monkeypatch.setattr(appmod, "resolve_author", lambda email: None)
    ctrl = make(cfg=Config(repos=[str(tmp_path)]))
    ctrl.start_scan()
    assert "set author_email in config" in ctrl.widget.toolTip()


def test_start_scan_runs_worker(make, qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(appmod, "resolve_author", lambda email: "me@x")
    seen = {}

    def fake_scan(repos, since, author, now_ts, cancel=None):
        seen.update(since=since, author=author)
        return ScanResult([CommitEvent(H1, NOW.date(), "m", "r", "git")], [], now_ts)

    monkeypatch.setattr(appmod, "scan", fake_scan)
    ctrl = make(cfg=Config(repos=[str(tmp_path)]))
    ctrl.start_scan()
    assert spin(qapp, lambda: ctrl.state.commits == 1)
    assert seen["author"] == "me@x"
    assert seen["since"] == int(datetime(2026, 12, 11).timestamp())
    assert spin(qapp, lambda: ctrl._worker is None)


def test_toggle_hidden_and_front(make):
    ctrl = make()
    ctrl.show_widget()
    assert ctrl.widget.isVisible()
    ctrl.toggle_hidden()
    assert not ctrl.widget.isVisible() and ctrl.state.ui.hidden
    ctrl.bring_to_front()
    assert ctrl.widget.isVisible() and not ctrl.state.ui.hidden


def test_hidden_state_not_shown(make):
    st = GardenState()
    st.ui.hidden = True
    ctrl = make(state=st)
    ctrl.show_widget()
    assert not ctrl.widget.isVisible()


def test_tray_guarded(make):
    ctrl = make()
    ctrl.setup_tray()  # offscreen: either no tray (returns) or a tray; never raises
    if ctrl.tray is not None:
        ctrl.tray.hide()


def test_open_config_creates_file(make, monkeypatch, tmp_path):
    opened = []
    monkeypatch.setattr(appmod.QDesktopServices, "openUrl", lambda u: opened.append(u) or True)
    ctrl = make()
    ctrl.open_config()
    assert (tmp_path / "config.toml").exists() and opened
