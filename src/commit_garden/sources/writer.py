"""Pure writer for the shared event log (contract v1, `garden` events). Never raises."""
from __future__ import annotations

import json
import os
import stat
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from ..paths import default_events_path

SOURCE = "commit-garden"
MAX_LINE = 4096  # a line must stay under this many bytes (one atomic append)


def make_line(event: str, data: Dict[str, Any], now: Optional[datetime] = None) -> str:
    """One JSON line with newline; `ts` is local time with offset, seconds precision."""
    ts = (now or datetime.now()).astimezone().isoformat(timespec="seconds")
    obj = {"v": 1, "ts": ts, "source": SOURCE, "event": event, "data": data}
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n"


def append_event(event: str, data: Dict[str, Any], *, env: Optional[Mapping[str, str]] = None,
                 platform: Optional[str] = None, now: Optional[datetime] = None,
                 path: Optional[Path] = None) -> bool:
    """Append one event to `path` (default: the contract path); True if written. No-op on Windows; no trim; swallows every error."""
    try:
        if (platform or sys.platform) == "win32":
            return False
        raw = make_line(event, data, now).encode("utf-8")
        if len(raw) >= MAX_LINE:
            return False
        path = Path(path) if path is not None else default_events_path(os.environ if env is None else env)
        folder = path.parent
        if not folder.exists():
            os.makedirs(str(folder), mode=0o700, exist_ok=True)
            os.chmod(str(folder), 0o700)
        existed = path.exists()
        fd = os.open(str(path), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            if not existed:
                os.fchmod(fd, stat.S_IRUSR | stat.S_IWUSR)
            return os.write(fd, raw) == len(raw)
        finally:
            os.close(fd)
    except Exception:
        return False
