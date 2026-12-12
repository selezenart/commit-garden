"""SOW section 12 acceptance criteria 1-7 and addendum 2026-12-11, end to end (offscreen)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from commit_garden import app as appmod
from commit_garden.config import Config, load_config
from commit_garden.core import PLANTS, GardenState
from commit_garden.sources.gitscan import first_since, scan
from commit_garden.state import load_state
from commit_garden.widget import window_flags

ROOT = Path(__file__).resolve().parent.parent


def spin(app, cond, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end and not cond():
        app.processEvents()
        time.sleep(0.005)
    return cond()


def goblin_line(h, ts=None, msg="fix: leak in ft_split"):
    ts = ts or datetime.now().astimezone().isoformat(timespec="seconds")
    return json.dumps({"v": 1, "ts": ts, "source": "prompt-goblin", "event": "commit",
                       "data": {"repo": "libft", "branch": "main", "hash": h, "message": msg}}) + "\n"


def ev_of(h, ts=None):
    from commit_garden.sources.events import parse_line
    return parse_line(goblin_line(h, ts).encode())


def controller(tmp_path, cfg=None, state=None, hints=(), state_hint=None, clock=datetime.now):
    c = appmod.GardenController(cfg or Config(), list(hints), state or GardenState(), state_hint,
                                tmp_path / "state.json", tmp_path / "config.toml", clock)
    c.start()
    return c


def stop(c):
    if c.watcher is not None:
        c.watcher.stop()
    if c._day_timer is not None:
        c._day_timer.stop()
    c.widget.close()


# AC1 -----------------------------------------------------------------------
def test_ac1_entry_point_and_window_flags():
    text = (ROOT / "pyproject.toml").read_text()
    assert 'commit-garden = "commit_garden.app:main"' in text
    f = window_flags(True, wayland=False)
    assert f & Qt.WindowType.FramelessWindowHint
    assert f & Qt.WindowType.WindowStaysOnTopHint
    assert not window_flags(False, wayland=False) & Qt.WindowType.WindowStaysOnTopHint


def test_ac1_widget_is_frameless_on_top_and_shown(qapp, tmp_path):
    c = controller(tmp_path)
    try:
        c.show_widget()
        w = c.widget
        assert w.isVisible()
        assert w.windowFlags() & Qt.WindowType.FramelessWindowHint
        assert w.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
        assert w.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    finally:
        stop(c)


# AC2 -----------------------------------------------------------------------
def test_ac2_goblin_commit_counted_within_2s_with_default_poll(qapp, tmp_path):
    ev = tmp_path / "events.jsonl"  # = USELESS_FRIENDS_EVENTS from conftest
    ev.write_text(goblin_line("0123abc"))  # old line present before start
    c = controller(tmp_path)
    c.start_sources()  # default 2 s poll fallback
    try:
        assert c.state.commits == 1
        swayed = []
        c.widget.play_sway = lambda: swayed.append(1)
        t0 = time.monotonic()
        with open(ev, "a") as f:
            f.write(goblin_line("3f2a9c1"))
        assert spin(qapp, lambda: c.state.commits == 2, 2.0), "not counted within 2 s"
        assert time.monotonic() - t0 <= 2.0
        assert swayed
        assert c.state.last_message == "fix: leak in ft_split" and c.state.last_repo == "libft"
        saved, _ = load_state(tmp_path / "state.json")
        assert saved.commits == 2
    finally:
        stop(c)


def test_ac2_partial_line_waits_for_newline(qapp, tmp_path):
    ev = tmp_path / "events.jsonl"
    ev.write_text("")
    c = controller(tmp_path)
    c.start_sources(poll_ms=100)
    try:
        line = goblin_line("abcdef12")
        with open(ev, "a") as f:
            f.write(line[:-30])
        assert not spin(qapp, lambda: c.state.commits, 0.5)
        with open(ev, "a") as f:
            f.write(line[-30:])
        assert spin(qapp, lambda: c.state.commits == 1, 2.0)
    finally:
        stop(c)


# AC3 -----------------------------------------------------------------------
@pytest.mark.skipif(shutil.which("git") is None, reason="git missing")
def test_ac3_git_scan_counts_once_and_never_twice(qapp, tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    env = {"GIT_CONFIG_GLOBAL": str(tmp_path / "none"), "GIT_CONFIG_NOSYSTEM": "1",
           "PATH": __import__("os").environ["PATH"], "HOME": str(tmp_path)}
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "-c", "user.email=me@x.io", "-c", "user.name=Me",
                    "commit", "-q", "--allow-empty", "-m", "scan me"], check=True, env=env)
    full = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, env=env,
                          capture_output=True, text=True).stdout.strip()
    c = controller(tmp_path)
    try:
        now = datetime.now()
        since = first_since(now)
        res = scan([repo], since, "me@x.io", int(now.timestamp()))
        assert [x.hash for x in res.commits] == [full]
        c.on_scan(res)
        assert c.state.commits == 1
        c.on_scan(scan([repo], since - 120, "me@x.io", int(now.timestamp())))  # overlap rescan
        assert c.state.commits == 1
        # goblin reports the same commit with its short hash: still one
        c.on_events([ev_of(full[:7])])
        assert c.state.commits == 1
    finally:
        stop(c)


def test_ac3_goblin_first_then_git_full_hash_not_double(qapp, tmp_path):
    from commit_garden.core import CommitEvent
    c = controller(tmp_path)
    try:
        c.on_events([ev_of("deadbee")])
        full = "deadbee" + "0" * 33
        res = appmod.ScanResult([CommitEvent(full, datetime.now().date(), "m", "r", "git")], [], 1)
        c.on_scan(res)
        c.on_scan(res)
        assert c.state.commits == 1
    finally:
        stop(c)


def test_ac3_scan_interval_is_defined():
    assert appmod.SCAN_INTERVAL_MS == 600_000 and appmod.SCAN_OVERLAP_S >= 60


# AC4 -----------------------------------------------------------------------
def test_ac4_closed_three_days_wilt_after_real_restart(qapp, tmp_path):
    # Dec 8: one commit, app closed. Dec 9, 10, 11 pass without commits. Start on Dec 12.
    first = controller(tmp_path, clock=lambda: datetime(2026, 12, 8, 20, 0))
    first.on_events([ev_of("abcdef0", "2026-12-08T19:00:00")])
    assert first.state.commits == 1
    first.save()
    stop(first)
    st, hint = load_state(tmp_path / "state.json")
    assert hint is None and st.commits == 1
    c = controller(tmp_path, state=st, clock=lambda: datetime(2026, 12, 12, 9, 0))
    try:
        assert c.state.wilt == pytest.approx(0.75)  # 3 x 0.25; Dec 12 not finished yet
        assert c.widget._view.wilt == pytest.approx(0.75)
        assert c.state.commits == 1  # wilt never removes commits
    finally:
        stop(c)


def test_ac4_commit_on_gap_day_prevents_wilt_for_that_day(qapp, tmp_path):
    st = GardenState(last_day_evaluated=datetime(2026, 12, 8).date())
    (tmp_path / "events.jsonl").write_text(goblin_line("abcdef0", ts="2026-12-10T10:00:00"))
    c = controller(tmp_path, state=st, clock=lambda: datetime(2026, 12, 12, 9, 0))
    try:
        # Dec 9 and 11 missed (+0.5); Dec 10 had a commit so no wilt for it
        assert c.state.commits == 1
        assert c.state.wilt == pytest.approx(0.5)
    finally:
        stop(c)


# AC5 -----------------------------------------------------------------------
def test_ac5_position_scale_top_hidden_survive_restart(qapp, tmp_path):
    c = controller(tmp_path)
    key = next(iter(__import__("commit_garden.widget", fromlist=["x"])._screen_key_of(s)
                    for s in __import__("PySide6.QtGui", fromlist=["x"]).QGuiApplication.screens()))
    c.on_moved(key, 40, 50)
    c.on_scale(6)
    c.on_always_on_top(False)
    c.show_widget()
    c.toggle_hidden()
    assert not c.widget.isVisible()
    stop(c)
    st, _ = load_state(tmp_path / "state.json")
    assert st.ui.positions[key] == [40, 50]
    assert st.ui.scale == 6 and st.ui.always_on_top is False and st.ui.hidden is True
    c2 = controller(tmp_path, state=st)
    try:
        assert c2.widget.width() == 48 * 6
        assert not c2.widget.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
        assert (c2.widget.x(), c2.widget.y()) == (40, 50)
        c2.show_widget()
        assert not c2.widget.isVisible()  # hidden stays hidden
        c2.toggle_hidden()
        assert c2.widget.isVisible()
        assert c2.state.ui.hidden is False
    finally:
        stop(c2)


def test_ac5_menu_offers_size_top_and_quit(qapp, tmp_path):
    c = controller(tmp_path)
    try:
        m = c.widget.build_menu()
        titles = [a.text() for a in m.actions()]
        for t in ("Plant", "Size", "Always on top", "Replant", "Quit"):
            assert t in titles
    finally:
        stop(c)


# AC6 -----------------------------------------------------------------------
def test_ac6_everything_broken_still_starts_with_hints(qapp, tmp_path):
    (tmp_path / "config.toml").write_bytes(b"\xff\xfe plant = [")
    (tmp_path / "state.json").write_text('{"commits": "lots", ')
    (tmp_path / "events.jsonl").write_bytes(b"\x00\xff garbage\n{\"v\": 99}\n[1]\n{\"v\":1}\n")
    cfg, hints = load_config(tmp_path / "config.toml")
    st, sh = load_state(tmp_path / "state.json")
    assert hints and sh
    c = controller(tmp_path, cfg=cfg, state=st, hints=hints, state_hint=sh)
    try:
        assert c.state.commits == 0
        assert (tmp_path / "state.json.broken").exists() or list(tmp_path.glob("state.json*broken*"))
        assert "config.toml has an error" in c.widget.toolTip()
        assert "state was unreadable" in c.widget.toolTip()
    finally:
        stop(c)


def test_ac6_missing_everything_shows_no_sources_hint(qapp, tmp_path):
    c = controller(tmp_path)
    try:
        assert "No commits found yet" in c.widget.toolTip()
    finally:
        stop(c)


def test_ac6_events_path_is_a_directory(qapp, tmp_path, monkeypatch):
    d = tmp_path / "evdir"
    d.mkdir()
    monkeypatch.setenv("USELESS_FRIENDS_EVENTS", str(d))
    c = controller(tmp_path)
    try:
        assert c.widget is not None
    finally:
        stop(c)


def test_ac6_state_dir_unwritable_does_not_crash(qapp, tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    c = appmod.GardenController(Config(), [], GardenState(), None, blocker / "state.json",
                                tmp_path / "c.toml", datetime.now)
    c.start()
    try:
        c.refresh()  # the hint appears on the next refresh after the failed save
        assert "could not save state" in c.widget.toolTip()
    finally:
        stop(c)


# AC7 -----------------------------------------------------------------------
def test_ac7_readme_sections():
    t = (ROOT / "README.md").read_text()
    assert re.search(r"!\[[^\]]*\]\(docs/garden\.gif\)", t), "GIF reference missing"
    for word in ("macOS", "Linux", "Windows", "WSL", "pipx install", "doctor"):
        assert word in t
    assert re.search(r"^#+ .*Windows with WSL", t, re.M)
    assert re.search(r"^#+ .*Linux", t, re.M)


def test_ac7_gif_file_exists():
    assert (ROOT / "docs" / "garden.gif").is_file()


# Addendum -------------------------------------------------------------------
def test_addendum_species_in_menu_config_and_all_render(qapp, tmp_path):
    assert PLANTS == ("sprout", "cactus", "sunflower", "fern")
    c = controller(tmp_path, cfg=Config(plant="fern"))
    try:
        assert c.state.plant == "fern"
        from PySide6.QtWidgets import QMenu
        m = c.widget.build_menu()  # keep it: its submenus are its children
        pm = [x for x in m.findChildren(QMenu) if x.title() == "Plant"][0]  # not QAction.menu(): dead wrapper in 6.10
        assert [a.text() for a in pm.actions()] == list(PLANTS)
    finally:
        stop(c)


def test_addendum_config_plant_parses_and_bad_value_falls_back(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('plant = "cactus"\n')
    assert load_config(p)[0].plant == "cactus"
    p.write_text('plant = "banana"\n')
    cfg, hints = load_config(p)
    assert cfg.plant == "sprout" and hints


def test_addendum_species_change_asks_confirm_then_resets_keeps_seen(qapp, tmp_path):
    c = controller(tmp_path)
    try:
        asked = []
        c.widget.confirm = lambda title, text: (asked.append(text), True)[1]
        c.on_events([ev_of("abc1234")])
        assert c.state.commits == 1
        c.state.wilt = 0.5
        chosen = []
        c.widget.plant_chosen.connect(lambda n: (chosen.append(n), c.on_plant_chosen(n)))
        c.widget._choose_plant("sunflower")
        assert asked and "reset" in asked[0].lower() and "commit" in asked[0].lower()
        assert chosen == ["sunflower"]
        assert c.state.plant == "sunflower" and c.state.commits == 0 and c.state.wilt == 0.0
        assert c.state.seen_hashes
        # same commit arriving again (goblin + a git full hash) is not counted
        c.on_events([ev_of("abc1234")])
        assert c.state.commits == 0
        saved, _ = load_state(tmp_path / "state.json")
        assert saved.plant == "sunflower"
    finally:
        stop(c)


def test_addendum_declined_confirm_changes_nothing(qapp, tmp_path):
    c = controller(tmp_path)
    try:
        c.widget.confirm = lambda *_a: False
        c.widget._choose_plant("cactus")
        assert c.state.plant == "sprout"
    finally:
        stop(c)


def test_addendum_each_species_has_goldens():
    for sp in PLANTS:
        assert list((ROOT / "tests" / "golden" / sp).glob("*.png")), sp


def test_no_python_310_syntax_or_stdlib():
    import ast
    bad = []
    for p in (ROOT / "src").rglob("*.py"):
        src = p.read_text()
        ast.parse(src, feature_version=(3, 9))
        for pat in (r"zip\([^)]*strict=", r"\bmatch\s+\w+.*:\s*$", r"\bTypeAlias\b", r"\bParamSpec\b",
                    r"slots=True", r"kw_only=", r"\bremoveprefix\b.*\|", r"\bint \| ", r"\bstr \| ", r"\| None\b", r"\bbisect\w*\(.*key="):
            for m in re.finditer(pat, src, re.M):
                bad.append((str(p), pat))
    assert not bad, bad
