"""App wiring: CLI, single instance, tray and the controller (design 11)."""
from __future__ import annotations

import argparse
import getpass
import hashlib
import os
import threading
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, List, Optional

from PySide6.QtCore import QLockFile, QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import model
from .config import Config, ensure_config_file, expand_repos, load_config, resolve_events_path
from .core import CommitEvent, GardenState
from .paths import config_path, state_dir, state_path
from .render import render
from .sources.events import Event, EventLogReader, to_commit
from .sources.gitscan import (ScanResult, first_since, resolve_author, scan)
from .sources.qt_adapters import EventLogWatcher, GitScanWorker
from .sources.writer import append_event
from .state import load_state, save_state
from .widget import is_wayland, widget_center

SCAN_INTERVAL_MS = 600_000
SCAN_OVERLAP_S = 120
NO_AUTHOR_HINT = "set author_email in config"
SCAN_WAIT_MS = 3_000  # bound for waiting on a cancelled scan at quit


# --- CLI ---------------------------------------------------------------
def parse_args(argv: List[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="commit-garden",
                                description="A tiny pixel plant that grows with your commits.")
    p.add_argument("command", nargs="?", choices=["doctor"], help="doctor: print a diagnostic report")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--install-autostart", action="store_true", help="start at login")
    g.add_argument("--uninstall-autostart", action="store_true", help="remove the login entry")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(list(sys.argv[1:] if argv is None else argv))
    if args.command == "doctor":
        from . import doctor
        return doctor.main(out=sys.stdout)
    if args.install_autostart:
        from . import autostart
        try:
            print("Autostart installed: %s" % autostart.install())
            return 0
        except OSError as exc:
            print("Could not install autostart: %s" % exc)
            return 1
    if args.uninstall_autostart:
        from . import autostart
        try:
            removed = autostart.uninstall()
        except OSError as exc:
            print("Could not remove autostart: %s" % exc)
            return 1
        print("Autostart removed." if removed else "No autostart entry found.")
        return 0 if removed else 1
    return run()


# --- single instance -----------------------------------------------------
def instance_name() -> str:
    try:
        user = getpass.getuser()
    except Exception:
        user = ""
    digest = hashlib.sha1((user + str(state_dir())).encode("utf-8")).hexdigest()[:10]
    return "commit-garden-" + digest


def owner_alive(name: str, timeout_ms: int = 500) -> bool:
    """True if something accepts connections on the name. For ownership decisions only:
    a dead owner's socket refuses, a busy or still starting one still connects."""
    sock = QLocalSocket()
    try:
        sock.connectToServer(name)
        return bool(sock.waitForConnected(timeout_ms))
    finally:
        sock.abort()
        del sock


def try_notify_running(name: str, timeout_ms: int = 500) -> bool:
    """Ask the running instance to show itself; True once it acknowledged.

    The client keeps the connection open until the owner replied: on Windows a pipe
    closed before the server read it loses the message. Every wait is bounded. The
    owner answers from its event loop, so call this from a process or thread that
    is not the owner's GUI thread.
    """
    sock = QLocalSocket()
    try:
        sock.connectToServer(name)
        if not sock.waitForConnected(timeout_ms):
            return False
        sock.write(b"show\n")
        sock.flush()
        sock.waitForBytesWritten(timeout_ms)  # False also when already written: not an error
        acked = False
        deadline = time.monotonic() + timeout_ms / 1000.0
        buf = b""
        while time.monotonic() < deadline:
            if sock.bytesAvailable() == 0 and not sock.waitForReadyRead(
                    max(1, int((deadline - time.monotonic()) * 1000))):
                break
            buf += bytes(sock.readAll())
            if b"ok" in buf:
                acked = True
                break
        sock.disconnectFromServer()
        if sock.state() != QLocalSocket.LocalSocketState.UnconnectedState:
            sock.waitForDisconnected(timeout_ms)
        return acked
    finally:
        sock.abort()  # the socket is Python-owned and freed right here, not at exit
        del sock


class SingleInstance(QObject):
    """Ownership by a per-user lock file; the local server only carries the "show" message.

    A QLocalServer is a named pipe on Windows, where a second listen() on the same name
    can succeed while the owner lives, so it cannot decide who owns the app.
    """

    show_requested = Signal()

    def __init__(self, name: Optional[str] = None, parent=None,
                 lock_dir: Optional[Path] = None) -> None:
        super().__init__(parent)
        self._name = name or instance_name()
        self._lock_dir = lock_dir
        self._lock: Optional[QLockFile] = None
        self._lock_file: Optional[str] = None
        self._server = QLocalServer(self)
        self._server.newConnection.connect(self._on_connection)
        self.other_running = False

    def listen(self) -> bool:
        """Become the owner. False if it failed; `other_running` says a live instance owns it.

        Order matters: the lock decides who owns the app. Without a usable lock the socket
        decides, but a listen() can succeed next to a live owner (Windows pipes), so ask first.
        """
        self.other_running = False
        state = self._acquire_lock()  # "held", "other" or "none"
        if state == "none" and owner_alive(self._name):
            state = "other"
        if state == "other":
            self.other_running = True
            return False
        if state == "held":
            QLocalServer.removeServer(self._name)  # we own the app: any old socket is stale
        ok = self._server.listen(self._name)
        if not ok and state == "none":  # nobody answered above: a stale socket from a crash
            QLocalServer.removeServer(self._name)
            ok = self._server.listen(self._name)
        if not ok:
            self._release_lock()
        return ok

    @property
    def lock_path(self) -> Optional[str]:
        return self._lock_file

    def _acquire_lock(self) -> str:
        """"held", "other" (a live owner holds it) or "none" (no lock can be used)."""
        if self._lock is not None:
            return "held"
        try:
            d = Path(self._lock_dir) if self._lock_dir is not None else state_dir()
            d.mkdir(parents=True, exist_ok=True)
        except OSError:
            return "none"
        path = d / (self._name + ".lock")
        self._lock_file = str(path)
        lock = QLockFile(self._lock_file)
        lock.setStaleLockTime(0)  # only a dead owner makes a lock stale, never its age
        if lock.tryLock(0):
            self._lock = lock
            return "held"
        if lock.error() != QLockFile.LockError.LockFailedError:
            return "none"  # permission or unknown error: do not block the app
        # Held. An empty or corrupt file names no owner and is never stale by itself. When
        # no live owner answers either, let Qt judge it under its own guard lock: a lock
        # younger than 5 s (just taken by another launch) does not count as stale.
        if lock.getLockInfo()[0] == 0 and not owner_alive(self._name):
            lock.setStaleLockTime(5000)
            got = lock.tryLock(0)
            lock.setStaleLockTime(0)
            if got:
                self._lock = lock
                return "held"
        return "other"

    def _release_lock(self) -> None:
        if self._lock is not None:
            self._lock.unlock()
            self._lock = None

    def close(self) -> None:
        self._server.close()
        self._release_lock()

    def _on_connection(self) -> None:
        while self._server.hasPendingConnections():
            sock = self._server.nextPendingConnection()
            # One owner: Qt (child of the server). No Python list holds the socket; it is
            # deleted by Qt itself via a native slot (no Python wrapper in the delete path).
            sock.readyRead.connect(self._on_ready)
            sock.disconnected.connect(sock.deleteLater)
            if sock.bytesAvailable():
                self._read(sock)
            if sock.state() == QLocalSocket.LocalSocketState.UnconnectedState:
                sock.deleteLater()  # already gone before `disconnected` could be connected

    def _on_ready(self) -> None:
        sock = self.sender()
        if sock is not None and sock.bytesAvailable():
            self._read(sock)

    def _read(self, sock) -> None:
        data = bytes(sock.readAll())
        if b"show" in data:
            self.show_requested.emit()
            sock.write(b"ok\n")  # acknowledge; the client closes the connection
            sock.flush()


# --- controller ----------------------------------------------------------
class GardenController(QObject):
    def __init__(self, cfg: Config, cfg_hints: List[str], state: GardenState,
                 state_hint: Optional[str], state_file: Path, config_file: Path,
                 clock: Callable[[], datetime] = datetime.now, parent=None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.cfg_hints = list(cfg_hints)
        self.state = state
        self.state_hint = state_hint
        self.state_file = Path(state_file)
        self.config_file = Path(config_file)
        self.clock = clock
        self.widget = None  # type: Optional[object]
        self.tray = None  # type: Optional[QSystemTrayIcon]
        self.reader = None  # type: Optional[EventLogReader]
        self.watcher = None  # type: Optional[EventLogWatcher]
        self._worker = None  # type: Optional[GitScanWorker]
        self._scan_timer = None  # type: Optional[QTimer]
        self._tray_menu = None  # type: Optional[QMenu]
        self._eval_pending = False
        self._startup_scan = True  # the first scan after start() is catch-up: no grow events
        self._startup_day = clock().date()
        self._midnight_pending = False  # a day boundary crossed while the first scan ran
        self._cancel = threading.Event()  # set once: the app is quitting
        self._day_timer = None  # type: Optional[QTimer]
        self._scan_errors = []  # type: List[str]
        self._no_author = False
        self._save_error = False
        self._today = clock().date()

    # -- setup --
    def start(self) -> None:
        """Seed state, read the log once, evaluate days, build the widget (not shown)."""
        from .widget import PlantWidget

        s = self.state
        if s.plant is None:
            s.plant = self.cfg.plant
        self._today = self.clock().date()
        self.reader = EventLogReader(resolve_events_path(self.cfg), s.log)
        self._count([c for c in self._commits(self.reader.poll())], emit=False)
        self.state.log = self.reader.cursor
        if expand_repos(self.cfg) and self.state.last_day_evaluated is not None \
                and self.state.last_day_evaluated < self._today - timedelta(days=1):
            self._eval_pending = True  # design 6: git commits of the gap days first
        else:
            self.state = model.evaluate_days(self.state, self._today, self.cfg.wilt_per_day)
        s = self.state  # start-up never writes a garden event
        wayland = is_wayland()
        aot = s.ui.always_on_top if s.ui.always_on_top is not None else self.cfg.always_on_top
        scale = s.ui.scale if s.ui.scale is not None else self.cfg.scale
        w = PlantWidget(model.plant_view(s, self.cfg.plant), scale, aot, s.ui.all_spaces,
                        wayland=wayland, solid_background=self.cfg.solid_background)
        self.widget = w
        w.moved.connect(self.on_moved)
        w.scale_chosen.connect(self.on_scale)
        w.always_on_top_toggled.connect(self.on_always_on_top)
        w.all_spaces_toggled.connect(self.on_all_spaces)
        w.plant_chosen.connect(self.on_plant_chosen)
        w.replant_confirmed.connect(self.on_replant)
        w.open_config_requested.connect(self.open_config)
        w.quit_requested.connect(self.quit)
        w.restore_position(s.ui.positions)
        self.refresh()
        self.save()

    def start_sources(self, poll_ms: int = 2000) -> None:
        """Start the file watcher, the git scan timer and the 1 Hz day timer."""
        if self.reader is not None:
            self.watcher = EventLogWatcher(self.reader, poll_ms, self)
            self.watcher.events_ready.connect(self.on_events)
            self.watcher.start()
        if expand_repos(self.cfg):
            self._scan_timer = QTimer(self)
            self._scan_timer.setInterval(SCAN_INTERVAL_MS)
            self._scan_timer.timeout.connect(self.start_scan)
            self._scan_timer.start()
            self.start_scan()
        self._day_timer = QTimer(self)
        self._day_timer.setInterval(1000)
        self._day_timer.timeout.connect(self.on_tick)
        self._day_timer.start()

    def setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(self._icon(), self)
        menu = QMenu()
        menu.addAction("Show / Hide").triggered.connect(lambda _c=False: self.toggle_hidden())
        menu.addAction("Quit").triggered.connect(lambda _c=False: self.quit())
        self._tray_menu = menu
        self.tray.setContextMenu(menu)
        self.tray.setToolTip(self.tooltip())
        self.tray.show()

    # -- state changes --
    def _commits(self, events: List[Event]) -> List[CommitEvent]:
        now = self.clock()
        out = []
        for ev in events:
            c = to_commit(ev, now)
            if c is not None:
                out.append(c)
        return out

    def _count(self, commits: List[CommitEvent], emit: bool = True) -> int:
        n = 0
        for c in commits:
            self.state, counted = model.apply_commit(self.state, c)
            if counted:
                n += 1
                if emit:
                    self._emit_garden("grow")  # one event per counted commit
        return n

    def _emit_garden(self, change: str) -> None:
        """Append one `garden` event (never raises)."""
        try:
            x, y, screen = widget_center(self.widget) if self.widget is not None else (None, None, None)
            append_event("garden", {
                "stage": model.leaf_count(self.state.commits),
                "health": round(1 - self.state.wilt, 2),
                "change": change, "x": x, "y": y, "screen": screen},
                         path=resolve_events_path(self.cfg))
        except Exception:
            pass

    def _evaluate(self, today, quiet: bool = False) -> None:
        """Evaluate gap days; one `wilt` event if that raised wilt (never for start-up catch-up)."""
        before = self.state.wilt
        self.state = model.evaluate_days(self.state, today, self.cfg.wilt_per_day)
        if self.state.wilt > before and not quiet:
            self._emit_garden("wilt")

    def on_events(self, events: List[Event]) -> None:
        n = self._count(self._commits(events))
        if self.reader is not None:
            self.state.log = self.reader.cursor
        self._after_change(n)

    def on_scan(self, result: ScanResult) -> None:
        if self._cancel.is_set():  # cancelled scan: partial, do not advance last_scan_ts
            return
        n = self._count(result.commits, emit=not self._startup_scan)
        self._startup_scan = False
        self._evaluate_pending()
        self.state.last_scan_ts = result.finished_ts
        self._scan_errors = list(result.errors[:1])
        self._after_change(n)

    def _evaluate_pending(self) -> None:
        if self._eval_pending:
            self._eval_pending = False
            if self._midnight_pending:
                self._midnight_pending = False
                self._evaluate(self._startup_day, quiet=True)  # start-up catch-up days
                self._evaluate(self._today)  # days that ended while running: one wilt event
            else:
                self._evaluate(self._today, quiet=True)  # only the start-up catch-up

    def _after_change(self, counted: int) -> None:
        self.refresh()
        if counted and self.widget is not None:
            self.widget.play_sway()
        self.save()

    def on_tick(self) -> None:
        today = self.clock().date()
        if today == self._today:
            return
        self._today = today
        if self.watcher is not None:  # read what was logged just before midnight first
            self.watcher.poll_now()
        elif self.reader is not None:
            self.on_events(self.reader.poll())
        scanning = self._worker is not None and self._worker.isRunning()
        if self._eval_pending and scanning:  # on_scan evaluates up to the new day
            self._midnight_pending = True
        else:
            self._eval_pending = False
            self._evaluate(today)
        self.refresh()
        self.save()

    def on_plant_chosen(self, name: str) -> None:
        before = self.state
        self.state = model.change_plant(self.state, name, self.clock().date())
        if self.state is not before:
            self._emit_garden("replant")  # a new species resets the plant
        self.refresh()
        self.save()

    def on_replant(self) -> None:
        self.state = model.replant(self.state, self.clock().date())
        self._emit_garden("replant")
        self.refresh()
        self.save()

    def on_moved(self, key: str, x: int, y: int) -> None:
        self.state.ui.positions[key] = [x, y]
        self.refresh()
        self.save()

    def on_scale(self, factor: int) -> None:
        self.state.ui.scale = factor
        if self.widget is not None:
            self.widget.set_scale(factor)
        self.save()

    def on_always_on_top(self, on: bool) -> None:
        self.state.ui.always_on_top = on
        if self.widget is not None:
            self.widget.set_always_on_top(on)
        self.save()

    def on_all_spaces(self, on: bool) -> None:
        self.state.ui.all_spaces = on
        if self.widget is not None:
            self.widget.set_all_spaces(on)
        self.save()

    # -- git scan --
    def start_scan(self) -> None:
        repos = expand_repos(self.cfg)
        if not repos or (self._worker is not None and self._worker.isRunning()):
            return
        author = resolve_author(self.cfg.author_email)
        self._no_author = author is None
        if author is None:
            self._evaluate_pending()
            self.refresh()
            return
        now = self.clock()
        last = self.state.last_scan_ts
        since = last - SCAN_OVERLAP_S if last is not None else first_since(now)
        now_ts = int(now.timestamp())
        cancel = self._cancel
        worker = GitScanWorker(lambda: scan(repos, since, author, now_ts, cancel=cancel), self)
        worker.finished_scan.connect(self.on_scan)
        worker.finished.connect(self._on_worker_finished)  # bound method: runs on the GUI thread
        self._worker = worker
        worker.start()

    def _on_worker_finished(self) -> None:
        w = self.sender()
        if w is self._worker:
            self._worker = None
        if w is not None:
            w.deleteLater()

    def stop_scan(self) -> None:
        """Cancel a running scan (git child killed) and wait a short bound; safe to call twice.

        If the thread still runs after the bound, save and `os._exit(0)`: never `terminate()`,
        never destroy a running QThread.
        """
        self._cancel.set()
        if self._scan_timer is not None:
            self._scan_timer.stop()
        w = self._worker
        if w is not None and w.isRunning() and not w.wait(SCAN_WAIT_MS):
            self.save()
            os._exit(0)

    # -- view --
    def hints(self) -> List[str]:
        h = list(self.cfg_hints)
        if self.state_hint:
            h.append(self.state_hint)
        h.extend(self._scan_errors)
        if self._no_author:
            h.append(NO_AUTHOR_HINT)
        if self._save_error:
            h.append("could not save state")
        if is_wayland():
            h.append("Wayland: always on top and position may not work")
        return h

    def tooltip(self) -> str:
        no_sources = (self.reader is not None and not self.reader.exists
                      and not expand_repos(self.cfg))
        return model.tooltip_text(self.state, self._today, self.hints(), no_sources)

    def _icon(self) -> QIcon:
        view = model.plant_view(self.state, self.cfg.plant)
        return QIcon(QPixmap.fromImage(render(view)).scaled(32, 32))

    def refresh(self) -> None:
        text = self.tooltip()
        if self.widget is not None:
            lean = self.widget.current_lean()
            self.widget.set_view(model.plant_view(self.state, self.cfg.plant, lean))
            self.widget.set_tooltip_text(text)
        if self.tray is not None:
            self.tray.setIcon(self._icon())
            self.tray.setToolTip(text)

    # -- window --
    def show_widget(self) -> None:
        if self.widget is not None and not self.state.ui.hidden:
            self.widget.show()

    def bring_to_front(self) -> None:
        if self.widget is None:
            return
        self.state.ui.hidden = False
        self.widget.show()
        self.widget.raise_()
        self.widget.activateWindow()
        self.save()

    def toggle_hidden(self) -> None:
        if self.widget is None:
            return
        if self.state.ui.hidden or not self.widget.isVisible():
            self.bring_to_front()
        else:
            self.state.ui.hidden = True
            self.widget.hide()
            self.save()

    def open_config(self) -> None:
        try:
            path = ensure_config_file(self.config_file)
        except OSError:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def quit(self) -> None:
        self.stop_scan()
        self.save()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def save(self) -> None:
        try:
            if self.reader is not None:
                self.state.log = self.reader.cursor
            save_state(self.state_file, self.state)
            self._save_error = False
        except OSError:
            self._save_error = True


def run() -> int:
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    name = instance_name()
    single = SingleInstance(name)
    if not single.listen():
        if single.other_running:
            if not try_notify_running(name, 1000):  # ask the owner to show itself
                where = " (lock file: %s)" % single.lock_path if single.lock_path else ""
                print("commit-garden: another instance seems to be running but did not answer"
                      + where)
            return 0
        print("commit-garden: could not set up the single-instance socket; not starting")
        return 1
    cfg, hints = load_config(config_path())
    state, state_hint = load_state(state_path())
    ctrl = GardenController(cfg, hints, state, state_hint, state_path(), config_path())
    ctrl.start()
    single.show_requested.connect(ctrl.bring_to_front)
    app.aboutToQuit.connect(ctrl.stop_scan)
    app.aboutToQuit.connect(ctrl.save)
    try:
        ctrl.start_sources()
        ctrl.setup_tray()
        ctrl.show_widget()
        return app.exec()
    finally:
        # Any exit path, including an exception before or during exec(): never leave a
        # running scan thread for interpreter shutdown to destroy (Qt aborts on that).
        ctrl.stop_scan()
        single.close()  # release the lock on every exit path
