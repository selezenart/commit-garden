"""GardenState <-> JSON: tolerant load, atomic save."""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .core import MAX_DAYS, MAX_SEEN, SCALES, GardenState, LogCursor, UiState

VERSION = 1


def _day(d: Optional[date]) -> Optional[str]:
    return d.isoformat() if d else None


def state_to_dict(s: GardenState) -> dict:
    return {
        "version": VERSION,
        "plant": s.plant,
        "commits": s.commits,
        "wilt": s.wilt,
        "last_day_evaluated": _day(s.last_day_evaluated),
        "day_counts": dict(s.day_counts),
        "seen_hashes": list(s.seen_hashes),
        "last_message": s.last_message,
        "last_repo": s.last_repo,
        "last_scan_ts": s.last_scan_ts,
        "log": {"path": s.log.path, "offset": s.log.offset, "inode": s.log.inode},
        "ui": {
            "positions": {k: list(v) for k, v in s.ui.positions.items()},
            "scale": s.ui.scale,
            "always_on_top": s.ui.always_on_top,
            "all_spaces": s.ui.all_spaces,
            "hidden": s.ui.hidden,
        },
    }


def _int(v: Any) -> Optional[int]:
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _str(v: Any) -> str:
    return v if isinstance(v, str) else ""


def state_from_dict(d: Any) -> Tuple[GardenState, List[str]]:
    hints: List[str] = []
    s = GardenState()
    if not isinstance(d, dict):
        return s, ["state was unreadable; started fresh"]
    v = d.get("plant")
    s.plant = v if isinstance(v, str) else None
    c = _int(d.get("commits"))
    s.commits = c if c is not None and c >= 0 else 0
    w = d.get("wilt")
    if isinstance(w, (int, float)) and not isinstance(w, bool):
        s.wilt = min(1.0, max(0.0, float(w)))
    led = d.get("last_day_evaluated")
    if isinstance(led, str):
        try:
            s.last_day_evaluated = date.fromisoformat(led)
        except ValueError:
            pass
    dc = d.get("day_counts")
    if isinstance(dc, dict):
        counts: Dict[str, int] = {}
        for k, n in dc.items():
            try:
                date.fromisoformat(k)
            except (TypeError, ValueError):
                continue
            if _int(n) is not None and n >= 0:
                counts[k] = n
        keys = sorted(counts)[-MAX_DAYS:]
        s.day_counts = {k: counts[k] for k in keys}
    sh = d.get("seen_hashes")
    if isinstance(sh, list):
        s.seen_hashes = [h for h in sh if isinstance(h, str)][-MAX_SEEN:]
    s.last_message = _str(d.get("last_message"))
    s.last_repo = _str(d.get("last_repo"))
    s.last_scan_ts = _int(d.get("last_scan_ts"))
    log = d.get("log")
    if isinstance(log, dict):
        s.log = LogCursor(path=_str(log.get("path")), offset=_int(log.get("offset")),
                          inode=_int(log.get("inode")))
    ui = d.get("ui")
    if isinstance(ui, dict):
        u = UiState()
        pos = ui.get("positions")
        if isinstance(pos, dict):
            for k, p in pos.items():
                if (isinstance(k, str) and isinstance(p, list) and len(p) == 2
                        and all(_int(x) is not None for x in p)):
                    u.positions[k] = [p[0], p[1]]
        sc = _int(ui.get("scale"))
        u.scale = sc if sc in SCALES else None
        aot = ui.get("always_on_top")
        u.always_on_top = aot if isinstance(aot, bool) else None
        u.all_spaces = ui.get("all_spaces") is True
        u.hidden = ui.get("hidden") is True
        s.ui = u
    return s, hints


def load_state(path: Path) -> Tuple[GardenState, Optional[str]]:
    path = Path(path)
    hint = "state was unreadable; started fresh"
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return GardenState(), None
    except (OSError, UnicodeDecodeError):
        raw = None
    data: Any = None
    ok = False
    if raw is not None:
        try:
            data = json.loads(raw)
            ok = isinstance(data, dict) and not (
                isinstance(data.get("version"), int) and data["version"] > VERSION)
        except ValueError:
            ok = False
    if not ok:
        try:
            os.replace(str(path), str(path) + ".broken")
        except OSError:
            pass
        return GardenState(), hint
    s, _ = state_from_dict(data)
    return s, None


def save_state(path: Path, s: GardenState) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(str(tmp), "w", encoding="utf-8") as f:
        json.dump(state_to_dict(s), f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(str(tmp), str(path))
