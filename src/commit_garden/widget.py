"""The always-visible plant window (design 10)."""
from __future__ import annotations

import html
import sys
import time
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QGuiApplication, QImage, QPainter
from PySide6.QtWidgets import QMenu, QMessageBox, QWidget

from . import macos
from .core import PLANTS, SCALES, PlantView
from .render import render, scale_image

SOLID_BG = QColor(0x2B, 0x22, 0x36)  # design 9.1 #2b2236
SWAY_MS = 300
SWAY_TICK_MS = 33
MARGIN = 24

Avail = Tuple[int, int, int, int]  # x, y, w, h


def is_wayland() -> bool:
    """True on any Qt wayland platform plugin (wayland, wayland-egl, ...)."""
    return QGuiApplication.platformName().startswith("wayland")


def screen_key(name: str, x: int, y: int, w: int, h: int) -> str:
    return f"{name}@{x},{y},{w}x{h}"


def lean_for(center_x: int, left: int, width: int) -> int:
    """-1 in the left 25% of the screen, +1 in the right 25%, else 0."""
    if width <= 0:
        return 0
    rel = (center_x - left) / width
    if rel < 0.25:
        return -1
    if rel > 0.75:
        return 1
    return 0


def clamp_pos(x: int, y: int, w: int, h: int, avail: Avail) -> Tuple[int, int]:
    ax, ay, aw, ah = avail
    x = max(ax, min(x, ax + aw - w))
    y = max(ay, min(y, ay + ah - h))
    return x, y


def default_pos(w: int, h: int, avail: Avail) -> Tuple[int, int]:
    ax, ay, aw, ah = avail
    return clamp_pos(ax + aw - w - MARGIN, ay + ah - h - MARGIN, w, h, avail)


def window_flags(always_on_top: bool, wayland: bool):
    if wayland:
        return Qt.WindowType.Window
    f = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
    if always_on_top:
        f |= Qt.WindowType.WindowStaysOnTopHint
    return f


def _ask_yes_no(title: str, text: str) -> bool:
    box = QMessageBox(QMessageBox.Icon.Question, title, text,
                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    box.setDefaultButton(QMessageBox.StandardButton.No)
    return box.exec() == QMessageBox.StandardButton.Yes


def _screen_key_of(screen) -> str:
    g = screen.geometry()
    return screen_key(screen.name(), g.x(), g.y(), g.width(), g.height())


def widget_center(widget) -> Tuple[Optional[int], Optional[int], Optional[str]]:
    """(x, y, screen name) of the widget centre in global desktop coordinates.

    x and y are None on Wayland and while hidden. On X11 they are scaled by the screen's
    devicePixelRatio (Qt scaling on); on macOS they stay Qt logical points.
    """
    try:
        screen = widget.screen()
        name = screen.name() if screen is not None else None
        if getattr(widget, "_wayland", False) or not widget.isVisible():
            return None, None, name or None
        c = widget.frameGeometry().center()
        x, y = c.x(), c.y()
        if screen is not None and QGuiApplication.platformName().startswith("xcb"):
            ratio = screen.devicePixelRatio()
            g = screen.geometry()  # the screen origin is the same in logical and native pixels
            x = g.x() + int(round((x - g.x()) * ratio))
            y = g.y() + int(round((y - g.y()) * ratio))
        return int(x), int(y), name or None
    except Exception:
        return None, None, None


class PlantWidget(QWidget):
    moved = Signal(str, int, int)
    scale_chosen = Signal(int)
    always_on_top_toggled = Signal(bool)
    all_spaces_toggled = Signal(bool)
    plant_chosen = Signal(str)
    replant_confirmed = Signal()
    open_config_requested = Signal()
    quit_requested = Signal()

    def __init__(self, view: PlantView, scale: int, always_on_top: bool, all_spaces: bool,
                 wayland: bool = False, solid_background: bool = False, parent=None):
        super().__init__(parent)
        self.confirm = _ask_yes_no  # tests replace this; never a modal dialog in tests
        self._view = view
        self._scale = scale
        self._top = always_on_top
        self._all_spaces = all_spaces
        self._wayland = wayland
        self._solid = solid_background
        self._phase = 0.0
        self._sway_start = 0.0
        self._cache: Optional[Tuple[tuple, QImage]] = None
        self._drag_offset: Optional[QPoint] = None
        self._timer = QTimer(self)
        self._timer.setInterval(SWAY_TICK_MS)
        self._timer.timeout.connect(self._tick)
        self.setWindowFlags(window_flags(always_on_top, wayland))
        if not solid_background:
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        if sys.platform == "darwin":
            self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self._apply_size()

    # --- size / state -------------------------------------------------
    def _apply_size(self) -> None:
        self.setFixedSize(48 * self._scale, 48 * self._scale)

    def set_view(self, view: PlantView) -> None:
        if view == self._view:
            return
        self._view = view
        self.update()

    def set_scale(self, factor: int) -> None:
        if factor == self._scale:
            return
        self._scale = factor
        self._apply_size()
        self.update()

    def set_always_on_top(self, on: bool) -> None:
        self._top = on
        if self._wayland:
            return
        visible = self.isVisible()
        pos = self.pos()
        self.setWindowFlags(window_flags(on, False))
        if visible:
            self.show()
            self.move(pos)
            # show() runs showEvent, which applies all-spaces once for the new native window

    def set_all_spaces(self, on: bool) -> None:
        self._all_spaces = on
        if self.isVisible():
            macos.set_all_spaces(self.winId, on)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        if self._all_spaces:
            macos.set_all_spaces(self.winId, True)

    def set_tooltip_text(self, text: str) -> None:
        # plain text shown through escaped HTML: commit messages are external input
        self.setToolTip("<p style='white-space:pre'>%s</p>" % html.escape(text, quote=False))

    def current_lean(self) -> int:
        s = self.screen()
        if s is None:
            return 0
        g = s.geometry()
        return lean_for(self.x() + self.width() // 2, g.x(), g.width())

    def _lean_view(self) -> PlantView:
        lean = self.current_lean()
        if lean != self._view.lean:
            self._view = PlantView(self._view.plant, self._view.commits, self._view.wilt, lean)
        return self._view

    # --- painting -----------------------------------------------------
    def play_sway(self) -> None:
        self._sway_start = time.monotonic()
        self._phase = 0.0
        if not self._timer.isActive():
            self._timer.start()

    def _tick(self) -> None:
        elapsed = (time.monotonic() - self._sway_start) * 1000
        if elapsed >= SWAY_MS:
            self._timer.stop()
            self._phase = 0.0
        else:
            self._phase = elapsed / SWAY_MS
        self.update()

    def _image(self) -> QImage:
        key = (self._view, round(self._phase, 3), self._scale)
        if self._cache is None or self._cache[0] != key:
            self._cache = (key, scale_image(render(self._view, self._phase), self._scale))
        return self._cache[1]

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        if self._solid:
            p.fillRect(self.rect(), SOLID_BG)
        p.drawImage(0, 0, self._image())
        p.end()

    # --- position -----------------------------------------------------
    def restore_position(self, positions: Dict[str, List[int]]) -> None:
        for s in QGuiApplication.screens():
            pos = positions.get(_screen_key_of(s))
            if pos and len(pos) == 2:
                g = s.geometry()
                if g.contains(QPoint(pos[0], pos[1])):
                    a = s.availableGeometry()
                    x, y = clamp_pos(pos[0], pos[1], self.width(), self.height(),
                                     (a.x(), a.y(), a.width(), a.height()))
                    self.move(x, y)
                    self._refresh_lean()
                    return
        s = QGuiApplication.primaryScreen()
        if s is not None:
            a = s.availableGeometry()
            self.move(*default_pos(self.width(), self.height(), (a.x(), a.y(), a.width(), a.height())))
        self._refresh_lean()

    def _refresh_lean(self) -> None:
        before = self._view
        if self._lean_view() != before:
            self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton and not self._wayland:
            self._drag_offset = e.globalPosition().toPoint() - self.pos()
            e.accept()

    def mouseMoveEvent(self, e) -> None:
        if self._drag_offset is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_offset)
            e.accept()

    def mouseReleaseEvent(self, e) -> None:
        if self._drag_offset is None or e.button() != Qt.MouseButton.LeftButton:
            return
        self._drag_offset = None
        self._refresh_lean()
        s = self.screen()
        if s is not None:
            self.moved.emit(_screen_key_of(s), self.x(), self.y())
        e.accept()

    # --- menu ---------------------------------------------------------
    def contextMenuEvent(self, e) -> None:
        m = self.build_menu()
        m.exec(e.globalPos())
        m.deleteLater()

    def build_menu(self) -> QMenu:
        m = QMenu(self)
        pm = m.addMenu("Plant")
        pg = QActionGroup(pm)
        for name in PLANTS:
            a = pm.addAction(name)
            a.setCheckable(True)
            a.setChecked(name == self._view.plant)
            pg.addAction(a)
            a.triggered.connect(lambda _c=False, n=name: self._choose_plant(n))
        sm = m.addMenu("Size")
        sg = QActionGroup(sm)
        for f in SCALES:
            a = sm.addAction(f"{f}x")
            a.setCheckable(True)
            a.setChecked(f == self._scale)
            sg.addAction(a)
            a.triggered.connect(lambda _c=False, f=f: self.scale_chosen.emit(f))
        top = m.addAction("Always on top")
        top.setCheckable(True)
        top.setChecked(self._top)
        top.triggered.connect(lambda c=False: self.always_on_top_toggled.emit(not self._top))
        if sys.platform == "darwin":
            sp = m.addAction("Show on all desktops")
            sp.setCheckable(True)
            sp.setChecked(self._all_spaces)
            sp.triggered.connect(lambda _c=False: self.all_spaces_toggled.emit(not self._all_spaces))
        m.addSeparator()
        m.addAction("Replant").triggered.connect(lambda _c=False: self._replant())
        m.addAction("Open config").triggered.connect(lambda _c=False: self.open_config_requested.emit())
        m.addAction("Quit").triggered.connect(lambda _c=False: self.quit_requested.emit())
        return m

    def _choose_plant(self, name: str) -> None:
        if name == self._view.plant:
            return
        if self.confirm("Change plant", "Changing the plant resets your commit count."):
            self.plant_chosen.emit(name)

    def _replant(self) -> None:
        if self.confirm("Replant", "Replant? Your commit count starts again at 0."):
            self.replant_confirmed.emit()
