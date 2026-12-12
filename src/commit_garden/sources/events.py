"""Event log reader (pure, no Qt): tails the shared JSONL event log."""
from __future__ import annotations

import json
import os
import string
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..core import MIN_HASH, CommitEvent, LogCursor

SUPPORTED_V = 1
KNOWN_EVENTS = ("commit", "mood")
FINGERPRINT_BYTES = 64  # tail of the consumed bytes, to notice a replaced file


@dataclass(frozen=True)
class Event:
    event: str  # "commit" | "mood"
    ts: Optional[datetime]  # aware if the line had an offset
    data: Dict[str, Any]


class EventLogReader:
    """Reads new complete lines since the cursor; never consumes a partial line."""

    def __init__(self, path: Path, cursor: Optional[LogCursor] = None) -> None:
        self._path = Path(path)
        c = cursor if cursor is not None else LogCursor()
        if c.path != str(self._path):
            c = LogCursor(path=str(self._path), offset=None, inode=None)
        self._cursor = LogCursor(path=c.path, offset=c.offset, inode=c.inode)
        self._exists = False
        self._last_error: Optional[str] = None
        # In-memory only: (size, mtime_ns) seen at the last poll, and the last
        # consumed bytes. Lets us notice a file replaced under the same inode
        # (inode reuse, same-size rewrite). Unknown right after a restart.
        self._sig: Optional[tuple] = None
        self._fp: Optional[bytes] = None

    @property
    def cursor(self) -> LogCursor:
        c = self._cursor
        return LogCursor(path=c.path, offset=c.offset, inode=c.inode)

    @property
    def exists(self) -> bool:
        return self._exists

    @property
    def last_error(self) -> Optional[str]:
        return self._last_error

    def poll(self) -> List[Event]:
        self._last_error = None
        try:
            st = os.stat(self._path)
        except OSError:
            self._exists = False
            return []
        self._exists = True
        cur = self._cursor
        offset = cur.offset or 0
        ino = st.st_ino
        if st.st_size < offset or (cur.inode and ino and cur.inode != ino):
            offset = 0
        sig = (st.st_size, st.st_mtime_ns)
        try:
            with open(self._path, "rb") as f:
                if offset and self._fp and sig != self._sig:
                    # Changed since the last poll: do the consumed bytes still match?
                    n = len(self._fp)
                    f.seek(max(offset - n, 0))
                    if f.read(n) != self._fp:
                        offset = 0
                f.seek(offset)
                chunk = f.read(max(st.st_size - offset, 0))
                new_off = offset + len(chunk[: chunk.rfind(b"\n") + 1])
                if new_off:
                    f.seek(max(new_off - FINGERPRINT_BYTES, 0))
                    fp = f.read(min(new_off, FINGERPRINT_BYTES))
                else:
                    fp = None
        except OSError as exc:
            self._last_error = str(exc)
            return []
        end = chunk.rfind(b"\n")
        complete = chunk[: end + 1] if end >= 0 else b""
        events: List[Event] = []
        for raw in complete.split(b"\n"):
            ev = parse_line(raw)
            if ev is not None:
                events.append(ev)
        self._cursor = LogCursor(path=str(self._path), offset=offset + len(complete), inode=ino)
        self._sig, self._fp = sig, fp
        return events


def parse_line(line: bytes) -> Optional[Event]:
    """Parse one log line; None for anything unusable."""
    line = line.strip()
    if not line:
        return None
    try:
        obj = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    if not isinstance(obj, dict):
        return None
    v = obj.get("v")
    if isinstance(v, bool) or not isinstance(v, int) or v > SUPPORTED_V:
        return None
    name = obj.get("event")
    if not isinstance(name, str) or name not in KNOWN_EVENTS:
        return None
    data = obj.get("data")
    if not isinstance(data, dict):
        return None
    return Event(name, _parse_ts(obj.get("ts")), data)


def _parse_ts(value: Any) -> Optional[datetime]:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def to_commit(ev: Event, now: datetime) -> Optional[CommitEvent]:
    """Turn a commit Event into a CommitEvent (local day), or None."""
    if ev.event != "commit":
        return None
    h = ev.data.get("hash")
    if not isinstance(h, str):
        return None
    h = h.strip().lower()
    if len(h) < MIN_HASH or any(c not in string.hexdigits for c in h):
        return None
    if ev.ts is None:
        day = now.date()
    elif ev.ts.tzinfo is not None and ev.ts.utcoffset() is not None:
        day = ev.ts.astimezone().date()
    else:
        day = ev.ts.date()
    msg = ev.data.get("message")
    repo = ev.data.get("repo")
    return CommitEvent(
        hash=h,
        day=day,
        message=msg if isinstance(msg, str) else "",
        repo=repo if isinstance(repo, str) else "",
        source="events",
    )
