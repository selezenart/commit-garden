"""Controller writes exactly one `garden` event per visible change (offscreen, tmp log only)."""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta

import pytest

from commit_garden import app as appmod
from commit_garden import widget as widgetmod
from commit_garden.core import GardenState
from commit_garden.sources.events import Event
from test_app import NOW, Clock, commit_event, spin  # noqa: F401  (make fixture below)

posix_writer = pytest.mark.skipif(sys.platform == "win32", reason="the shared-log writer is a no-op on Windows")

H = ["%07x" % i for i in range(0xabc1, 0xabc6)]


@pytest.fixture
def log(tmp_path):
    return tmp_path / "events.jsonl"  # == USELESS_FRIENDS_EVENTS from conftest


@pytest.fixture
def make(qapp, tmp_path):
    made = []

    def _make(state=None, clock=None, cfg=None):
        from commit_garden.config import Config
        ctrl = appmod.GardenController(cfg or Config(), [], state or GardenState(), None,
                                       tmp_path / "state.json", tmp_path / "config.toml",
                                       clock or Clock())
        ctrl.start()
        made.append(ctrl)
        return ctrl

    yield _make
    for c in made:
        if c.widget is not None:
            c.widget.close()


def lines(log):
    return [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []


@posix_writer
def test_new_commit_writes_one_grow(make, log):
    ctrl = make()
    ctrl.on_events([commit_event(H[0])])
    [ev] = lines(log)
    assert ev["source"] == "commit-garden" and ev["event"] == "garden" and ev["v"] == 1
    d = ev["data"]
    assert d["change"] == "grow" and d["stage"] == 1 and d["health"] == 1.0
    assert set(d) == {"stage", "health", "change", "x", "y", "screen"}


@posix_writer
def test_duplicate_hash_writes_nothing(make, log):
    ctrl = make()
    ctrl.on_events([commit_event(H[0])])
    ctrl.on_events([commit_event(H[0])])
    assert len(lines(log)) == 1


@posix_writer
def test_several_commits_one_event_each_with_growing_stage(make, log):
    ctrl = make()
    ctrl.on_events([commit_event(H[0]), commit_event(H[1]), commit_event(H[0]), commit_event(H[2])])
    assert [e["data"]["stage"] for e in lines(log)] == [1, 2, 3]


def test_startup_writes_nothing(make, log, tmp_path, monkeypatch):
    # commits already in the log and gap days to evaluate: still silent at start-up
    s = GardenState(last_day_evaluated=NOW.date() - timedelta(days=5))
    src = tmp_path / "src.jsonl"
    src.write_text(json.dumps({"v": 1, "ts": "2026-12-11T09:00:00+00:00", "source": "prompt-goblin",
                               "event": "commit", "data": {"hash": H[0], "message": "m", "repo": "r"}}) + "\n")
    monkeypatch.setenv("USELESS_FRIENDS_EVENTS", str(src))
    ctrl = make(state=s)
    assert ctrl.state.commits == 1 and ctrl.state.wilt > 0
    assert lines(src) == [json.loads(src.read_text().splitlines()[0])]  # nothing appended


@posix_writer
def test_day_evaluation_raising_wilt_writes_one_wilt(make, log):
    clock = Clock()
    ctrl = make(state=GardenState(last_day_evaluated=NOW.date() - timedelta(days=1)), clock=clock)
    assert lines(log) == []
    clock.now = clock.now + timedelta(days=3)
    ctrl.on_tick()
    [ev] = lines(log)
    assert ev["data"]["change"] == "wilt" and ev["data"]["health"] < 1.0
    ctrl.on_tick()  # same day again
    assert len(lines(log)) == 1


def test_day_change_without_wilt_writes_nothing(make, log):
    clock = Clock()
    ctrl = make(clock=clock)
    ctrl.on_events([commit_event(H[0])])
    log.unlink(missing_ok=True)
    clock.now = clock.now + timedelta(days=1)
    ctrl.on_tick()  # the day just ended had a commit: no wilt
    assert lines(log) == []


@posix_writer
def test_replant_and_species_change_write_replant(make, log):
    ctrl = make()
    ctrl.on_events([commit_event(H[0])])
    log.unlink()
    ctrl.on_replant()
    [ev] = lines(log)
    assert ev["data"] == dict(ev["data"], change="replant", stage=0, health=1.0)
    ctrl.on_plant_chosen("cactus")
    assert [e["data"]["change"] for e in lines(log)] == ["replant", "replant"]
    ctrl.on_plant_chosen("no-such-plant")
    assert len(lines(log)) == 2


def test_drag_resize_hide_show_write_nothing(make, log):
    ctrl = make()
    ctrl.show_widget()
    ctrl.on_moved("k", 10, 20)
    ctrl.on_scale(2)
    ctrl.on_always_on_top(False)
    ctrl.widget.hide()
    ctrl.toggle_hidden()
    ctrl.toggle_hidden()
    assert lines(log) == []
    assert not log.exists()


@posix_writer
def test_visible_gives_ints_hidden_gives_null(make, log):
    ctrl = make()
    ctrl.on_events([commit_event(H[0])])
    d = lines(log)[0]["data"]
    assert d["x"] is None and d["y"] is None  # never shown
    ctrl.widget.show()
    ctrl.on_events([commit_event(H[1])])
    d = lines(log)[1]["data"]
    assert isinstance(d["x"], int) and isinstance(d["y"], int)
    assert d["screen"] is None or isinstance(d["screen"], str)


@posix_writer
def test_wayland_gives_null(make, log, monkeypatch):
    monkeypatch.setattr(appmod, "is_wayland", lambda: True)
    ctrl = make()
    ctrl.widget.show()
    ctrl.on_events([commit_event(H[0])])
    d = lines(log)[0]["data"]
    assert d["x"] is None and d["y"] is None


def test_widget_center_matches_frame_geometry(make):
    ctrl = make()
    ctrl.widget.show()
    c = ctrl.widget.frameGeometry().center()
    x, y, name = widgetmod.widget_center(ctrl.widget)
    assert (x, y) == (c.x(), c.y())
    assert name == (ctrl.widget.screen().name() or None)


def test_widget_center_scales_by_ratio_on_x11(make, monkeypatch):
    ctrl = make()
    ctrl.widget.show()
    c = ctrl.widget.frameGeometry().center()
    monkeypatch.setattr(widgetmod.QGuiApplication, "platformName", staticmethod(lambda: "xcb"))
    monkeypatch.setattr(type(ctrl.widget.screen()), "devicePixelRatio", lambda self: 2.0)
    x, y, _ = widgetmod.widget_center(ctrl.widget)
    assert (x, y) == (c.x() * 2, c.y() * 2)


def test_write_failure_never_breaks_the_app(make, tmp_path, monkeypatch):
    blocker = tmp_path / "f"
    blocker.write_text("x")
    monkeypatch.setenv("USELESS_FRIENDS_EVENTS", str(blocker / "x" / "e.jsonl"))
    ctrl = make()
    ctrl.on_events([commit_event(H[0])])
    assert ctrl.state.commits == 1


def test_windows_writes_nothing(make, log, monkeypatch):
    from commit_garden.sources import writer
    monkeypatch.setattr(writer.sys, "platform", "win32")
    ctrl = make()
    ctrl.on_events([commit_event(H[0])])
    assert not log.exists()


def test_startup_catchup_silent_with_repos_deferred_to_first_scan(make, log, tmp_path):
    from commit_garden.config import Config
    from commit_garden.sources.gitscan import ScanResult
    repo = tmp_path / "repo"
    repo.mkdir()
    s = GardenState(last_day_evaluated=NOW.date() - timedelta(days=5))
    ctrl = make(state=s, cfg=Config(repos=[str(repo)]))
    assert ctrl._eval_pending and ctrl.state.wilt == 0
    ctrl.on_scan(ScanResult(commits=[], errors=[], finished_ts=1))
    assert ctrl.state.wilt > 0  # the catch-up did happen ...
    assert not log.exists()     # ... without an event


def test_startup_catchup_silent_without_repos(make, log):
    ctrl = make(state=GardenState(last_day_evaluated=NOW.date() - timedelta(days=5)))
    assert ctrl.state.wilt > 0 and not log.exists()


@posix_writer
def test_midnight_wilt_with_repos_writes_one(make, log, tmp_path):
    from commit_garden.config import Config
    repo = tmp_path / "repo"
    repo.mkdir()
    clock = Clock()
    ctrl = make(state=GardenState(last_day_evaluated=NOW.date() - timedelta(days=1)), clock=clock,
                cfg=Config(repos=[str(repo)]))
    clock.now = clock.now + timedelta(days=2)
    ctrl.on_tick()
    assert [e["data"]["change"] for e in lines(log)] == ["wilt"]


@posix_writer
def test_writer_uses_the_readers_path(make, tmp_path):
    from commit_garden.config import Config, resolve_events_path
    custom = tmp_path / "custom" / "ev.jsonl"
    ctrl = make(cfg=Config(events_path=str(custom)))
    assert resolve_events_path(ctrl.cfg) == custom
    ctrl.on_events([commit_event(H[0])])
    assert [e["data"]["change"] for e in lines(custom)] == ["grow"]
    assert not (tmp_path / "events.jsonl").exists()
    assert str(ctrl.reader._path) == str(custom)


def _scan_ctrl(make, tmp_path, **kw):
    from commit_garden.config import Config
    repo = tmp_path / "repo"
    repo.mkdir()
    return make(cfg=Config(repos=[str(repo)]), **kw)


@posix_writer
def test_first_scan_quiet_later_scans_emit_grow(make, log, tmp_path):
    from commit_garden.sources.gitscan import ScanResult
    ctrl = _scan_ctrl(make, tmp_path)
    from commit_garden.core import CommitEvent

    def c(h):
        return CommitEvent(hash=h, day=NOW.date(), message="m", repo="r", source="git")
    ctrl.on_scan(ScanResult(commits=[c(H[0]), c(H[1])], errors=[], finished_ts=1))
    assert ctrl.state.commits == 2 and not log.exists()
    ctrl.on_scan(ScanResult(commits=[c(H[2])], errors=[], finished_ts=2))
    assert [e["data"]["change"] for e in lines(log)] == ["grow"]
    assert lines(log)[0]["data"]["stage"] == 3


@posix_writer
def test_midnight_during_first_scan_reported_after_scan(make, log, tmp_path):
    from commit_garden.sources.gitscan import ScanResult
    clock = Clock()
    s = GardenState(last_day_evaluated=NOW.date() - timedelta(days=4))  # catch-up days at start
    ctrl = _scan_ctrl(make, tmp_path, state=s, clock=clock)
    assert ctrl._eval_pending

    class Running:
        def isRunning(self):
            return True
    ctrl._worker = Running()
    clock.now = clock.now + timedelta(days=1)
    ctrl.on_tick()
    assert not log.exists()  # deferred while the scan runs
    ctrl._worker = None
    ctrl.on_scan(ScanResult(commits=[], errors=[], finished_ts=1))
    assert [e["data"]["change"] for e in lines(log)] == ["wilt"]  # one event, not one per catch-up day


def test_x11_scaling_keeps_screen_origin(make, monkeypatch):
    from PySide6.QtCore import QRect

    class FakeScreen:
        def name(self): return "DP-2"
        def devicePixelRatio(self): return 2.0
        def geometry(self): return QRect(1920, 0, 1920, 1080)

    ctrl = make()
    ctrl.widget.show()
    ctrl.widget.move(2000 - ctrl.widget.frameGeometry().width() // 2,
                     500 - ctrl.widget.frameGeometry().height() // 2)
    c = ctrl.widget.frameGeometry().center()
    monkeypatch.setattr(ctrl.widget, "screen", lambda: FakeScreen())
    monkeypatch.setattr(widgetmod.QGuiApplication, "platformName", staticmethod(lambda: "xcb"))
    x, y, name = widgetmod.widget_center(ctrl.widget)
    assert (x, y) == (1920 + (c.x() - 1920) * 2, c.y() * 2) and name == "DP-2"
