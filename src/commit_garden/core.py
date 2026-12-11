"""Shared dataclasses and constants (the contract every module imports)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional

PLANTS = ("sprout", "cactus", "sunflower", "fern")
DEFAULT_PLANT = "sprout"
SCALES = (2, 3, 4, 6)
MAX_SEEN = 500  # seen hashes kept
MAX_DAYS = 400  # day_counts entries kept (newest)
MIN_HASH = 7


@dataclass(frozen=True)
class CommitEvent:
    hash: str  # lowercase hex, len >= 7 (short from goblin, full from git)
    day: date  # LOCAL calendar date of the commit (sources compute it)
    message: str
    repo: str  # repo dir basename
    source: str  # "events" | "git"


@dataclass
class LogCursor:
    path: str = ""  # events path the offset belongs to; other path -> reset
    offset: Optional[int] = None  # None = never read (first run reads whole file)
    inode: Optional[int] = None  # None or 0 = unknown (e.g. \\wsl$ shares)


@dataclass
class UiState:
    positions: Dict[str, List[int]] = field(default_factory=dict)  # screen_key -> [x, y]
    scale: Optional[int] = None  # None = config.scale
    always_on_top: Optional[bool] = None  # None = config.always_on_top
    all_spaces: bool = False
    hidden: bool = False


@dataclass
class GardenState:
    plant: Optional[str] = None  # None = config.plant (first run); menu sets it
    commits: int = 0
    wilt: float = 0.0  # 0..1
    last_day_evaluated: Optional[date] = None  # days <= this are evaluated
    day_counts: Dict[str, int] = field(default_factory=dict)  # "YYYY-MM-DD" -> commits
    seen_hashes: List[str] = field(default_factory=list)  # oldest first, <= MAX_SEEN
    last_message: str = ""
    last_repo: str = ""
    last_scan_ts: Optional[int] = None  # epoch seconds of last finished git scan
    log: LogCursor = field(default_factory=LogCursor)
    ui: UiState = field(default_factory=UiState)


@dataclass(frozen=True)
class PlantView:
    plant: str  # one of PLANTS (unknown -> drawn as sprout)
    commits: int
    wilt: float
    lean: int = 0  # -1 left, 0 none, +1 right
