"""Qt adapters for the pure sources: file watching and the background git scan (design 7, 8)."""
from __future__ import annotations

import os
from typing import Callable

from PySide6.QtCore import QFileSystemWatcher, QObject, QThread, QTimer, Signal

from .events import EventLogReader
from .gitscan import ScanResult


class EventLogWatcher(QObject):
    """Polls the event log on file changes and every `poll_ms`; emits non-empty results."""

    events_ready = Signal(list)  # List[Event]

    def __init__(self, reader: EventLogReader, poll_ms: int = 2000, parent=None) -> None:
        super().__init__(parent)
        self._reader = reader
        self._path = os.fspath(reader.cursor.path)
        self._watcher = QFileSystemWatcher(self)
        self._watcher.fileChanged.connect(self._on_file)
        self._watcher.directoryChanged.connect(self._on_dir)
        self._timer = QTimer(self)
        self._timer.setInterval(poll_ms)
        self._timer.timeout.connect(self.poll_now)

    def _add_paths(self) -> None:
        have = set(self._watcher.files()) | set(self._watcher.directories())
        parent = os.path.dirname(self._path)
        if parent and os.path.isdir(parent) and parent not in have:
            self._watcher.addPath(parent)
        if os.path.isfile(self._path) and self._path not in have:
            self._watcher.addPath(self._path)

    def start(self) -> None:
        self._add_paths()
        self._timer.start()
        self.poll_now()

    def stop(self) -> None:
        self._timer.stop()

    def _on_file(self, _path: str) -> None:
        self._add_paths()  # rotation drops the watch
        self.poll_now()

    def _on_dir(self, _path: str) -> None:
        self._add_paths()
        self.poll_now()

    def poll_now(self) -> None:
        events = self._reader.poll()
        if events:
            self.events_ready.emit(events)


class GitScanWorker(QThread):
    """Runs `scan_fn` off the GUI thread; the result signal is delivered on the GUI thread."""

    finished_scan = Signal(object)  # ScanResult

    def __init__(self, scan_fn: Callable[[], ScanResult], parent=None) -> None:
        super().__init__(parent)
        self._fn = scan_fn

    def run(self) -> None:
        try:
            result = self._fn()
        except Exception as exc:  # never let the thread die silently
            import time
            result = ScanResult(commits=[], errors=["scan failed: %s" % exc.__class__.__name__],
                                finished_ts=int(time.time()))
        self.finished_scan.emit(result)
