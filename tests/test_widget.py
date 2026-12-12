"""Widget tests (offscreen, no modal dialogs: confirm is injected)."""
from __future__ import annotations

import time

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QMenu

from commit_garden import macos, widget
from commit_garden.core import PlantView
from commit_garden.widget import (
    PlantWidget, clamp_pos, default_pos, lean_for, screen_key, window_flags,
)

VIEW = PlantView("sprout", 5, 0.0)


def make(qapp, **kw):
    w = PlantWidget(kw.pop("view", VIEW), kw.pop("scale", 3), kw.pop("top", True), False, **kw)
    return w


def test_screen_key():
    assert screen_key("DP-1", 0, 10, 1920, 1080) == "DP-1@0,10,1920x1080"


def test_lean_for():
    assert lean_for(10, 0, 1000) == -1
    assert lean_for(990, 0, 1000) == 1
    assert lean_for(500, 0, 1000) == 0
    assert lean_for(1250, 1000, 1000) == 0
    assert lean_for(1100, 1000, 1000) == -1


def test_clamp_and_default():
    avail = (0, 0, 1000, 800)
    assert clamp_pos(-50, 900, 100, 100, avail) == (0, 700)
    assert clamp_pos(950, -5, 100, 100, avail) == (900, 0)
    assert clamp_pos(10, 20, 100, 100, avail) == (10, 20)
    assert default_pos(100, 100, avail) == (876, 676)
    assert clamp_pos(0, 0, 2000, 2000, avail) == (0, 0)


def test_window_flags():
    f = window_flags(True, False)
    assert f & Qt.WindowType.FramelessWindowHint
    assert f & Qt.WindowType.Tool
    assert f & Qt.WindowType.WindowStaysOnTopHint
    g = window_flags(False, False)
    assert not g & Qt.WindowType.WindowStaysOnTopHint
    w = window_flags(True, True)
    assert not w & Qt.WindowType.FramelessWindowHint
    assert w == Qt.WindowType.Window
    assert not w & Qt.WindowType.WindowStaysOnTopHint


def test_size_and_scale(qapp):
    w = make(qapp, scale=4)
    assert (w.width(), w.height()) == (192, 192)
    w.set_scale(6)
    assert (w.width(), w.height()) == (288, 288)


def test_equal_view_no_repaint(qapp):
    class Counting(PlantWidget):
        n = 0

        def paintEvent(self, e):
            Counting.n += 1
            super().paintEvent(e)

    w = Counting(VIEW, 2, False, False)
    w.show()
    QApplication.processEvents()
    base = Counting.n
    assert base >= 1
    w.set_view(PlantView("sprout", 5, 0.0))
    QApplication.processEvents()
    assert Counting.n == base
    w.set_view(PlantView("sprout", 6, 0.0))
    QApplication.processEvents()
    assert Counting.n > base
    w.close()


def test_sway_timer_stops(qapp):
    w = make(qapp)
    assert not w._timer.isActive()
    w.play_sway()
    assert w._timer.isActive()
    end = time.monotonic() + 1.0
    while w._timer.isActive() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.01)
    assert not w._timer.isActive()


def _mouse(kind, pos, gpos, button=Qt.MouseButton.LeftButton, buttons=Qt.MouseButton.LeftButton):
    return QMouseEvent(kind, QPointF(pos), QPointF(gpos), button, buttons, Qt.KeyboardModifier.NoModifier)


def test_drag_emits_moved(qapp):
    w = make(qapp)
    w.show()
    w.move(100, 100)
    got = []
    w.moved.connect(lambda k, x, y: got.append((k, x, y)))
    QApplication.sendEvent(w, _mouse(QEvent.Type.MouseButtonPress, QPoint(5, 5), QPoint(105, 105)))
    QApplication.sendEvent(w, _mouse(QEvent.Type.MouseMove, QPoint(5, 5), QPoint(125, 135)))
    assert (w.x(), w.y()) == (120, 130)
    QApplication.sendEvent(
        w, _mouse(QEvent.Type.MouseButtonRelease, QPoint(5, 5), QPoint(125, 135), buttons=Qt.MouseButton.NoButton)
    )
    assert len(got) == 1 and got[0][1:] == (120, 130) and "@" in got[0][0]
    w.close()


def _menu(w):
    return w.build_menu()


def _titles(m):
    return [a.text() for a in m.actions() if not a.isSeparator()]


def test_menu_contents(qapp):
    w = make(qapp, view=PlantView("cactus", 1, 0.0), scale=4)
    m = _menu(w)
    top = _titles(m)
    for t in ("Plant", "Size", "Always on top", "Replant", "Open config", "Quit"):
        assert t in top
    sub = _submenus(m)
    plants = sub["Plant"].actions()
    assert [a.text() for a in plants] == ["sprout", "cactus", "sunflower", "fern"]
    assert [a.text() for a in plants if a.isChecked()] == ["cactus"]
    sizes = sub["Size"].actions()
    assert [a.text() for a in sizes] == ["2x", "3x", "4x", "6x"]
    assert [a.text() for a in sizes if a.isChecked()] == ["4x"]


def _submenus(menu):
    """Direct submenus by title. QAction.menu() is avoided: PySide6 6.10 returns a dead
    wrapper for it, while the submenu itself is alive and a child of the menu."""
    return {c.title(): c for c in menu.findChildren(QMenu, options=Qt.FindChildOption.FindDirectChildrenOnly)}


def _find(menu, name):
    for a in menu.actions():
        if a.text() == name:
            return a
    for sub in _submenus(menu).values():
        r = _find(sub, name)
        if r:
            return r
    return None


def test_plant_confirm(qapp):
    w = make(qapp)
    asked = []
    answer = [False]
    w.confirm = lambda title, text: asked.append(text) or answer[0]
    got = []
    w.plant_chosen.connect(got.append)
    _find(_menu(w), "fern").trigger()
    assert got == [] and "resets" in asked[0]
    answer[0] = True
    _find(_menu(w), "fern").trigger()
    assert got == ["fern"]
    # choosing the current plant does nothing
    asked.clear()
    _find(_menu(w), "sprout").trigger()
    assert asked == [] and got == ["fern"]


def test_replant_confirm(qapp):
    w = make(qapp)
    answer = [False]
    w.confirm = lambda title, text: answer[0]
    n = []
    w.replant_confirmed.connect(lambda: n.append(1))
    _find(_menu(w), "Replant").trigger()
    assert n == []
    answer[0] = True
    _find(_menu(w), "Replant").trigger()
    assert n == [1]


def test_other_signals(qapp):
    w = make(qapp)
    s, t, c, q = [], [], [], []
    w.scale_chosen.connect(s.append)
    w.always_on_top_toggled.connect(t.append)
    w.open_config_requested.connect(lambda: c.append(1))
    w.quit_requested.connect(lambda: q.append(1))
    m = _menu(w)
    _find(m, "6x").trigger()
    _find(m, "Always on top").trigger()
    _find(m, "Open config").trigger()
    _find(m, "Quit").trigger()
    assert s == [6] and t == [False] and c == [1] and q == [1]


def test_restore_position_and_lean(qapp):
    w = make(qapp)
    w.restore_position({})
    assert w.current_lean() in (-1, 0, 1)
    w.restore_position({"nope@0,0,1x1": [5, 5]})


def test_set_tooltip_and_flags_toggle(qapp):
    w = make(qapp)
    w.set_tooltip_text("hi")
    assert "hi" in w.toolTip()
    w.set_always_on_top(False)
    assert not w.windowFlags() & Qt.WindowType.WindowStaysOnTopHint


def test_macos_off_platform(monkeypatch):
    monkeypatch.setattr(macos.sys, "platform", "linux")
    assert macos.set_all_spaces(1, True) is False
    monkeypatch.setattr(macos.sys, "platform", "darwin")
    assert macos.set_all_spaces(0, True) is False  # null view, never raises
