"""Pure growth model: no Qt, no clock reads (design 6). All functions return new objects."""
from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from typing import List, Sequence, Tuple

from .core import (DEFAULT_PLANT, MAX_DAYS, MAX_SEEN, MIN_HASH, PLANTS, CommitEvent,
                   GardenState, PlantView)

WILT_PER_COMMIT = 0.5
_HEX = set("0123456789abcdef")


def stem_height(commits: int) -> int:
    """Stem pixels: 5 + floor(1.4 * commits), capped at 30."""
    return min(5 + (commits * 14) // 10, 30)


def leaf_count(commits: int) -> int:
    return min(commits, 14)


def flower_count(commits: int) -> int:
    return min(commits // 5, 5)


def health_word(wilt: float) -> str:
    if wilt < 0.25:
        return "thriving"
    if wilt < 0.5:
        return "a little thirsty"
    if wilt < 0.75:
        return "droopy and sad"
    return "crispy. please commit."


def _valid_hash(h: str) -> bool:
    return len(h) >= MIN_HASH and all(c in _HEX for c in h.lower())


def same_commit(a: str, b: str) -> bool:
    """Both at least 7 chars and one is a prefix of the other (case-insensitive)."""
    a, b = a.lower(), b.lower()
    if len(a) < MIN_HASH or len(b) < MIN_HASH:
        return False
    return a.startswith(b) or b.startswith(a)


def _seen_index(h: str, seen: Sequence[str]) -> int:
    for i, x in enumerate(seen):
        if same_commit(h, x):
            return i
    return -1


def is_seen(h: str, seen: Sequence[str]) -> bool:
    return _seen_index(h, seen) >= 0


def apply_commit(s: GardenState, c: CommitEvent) -> Tuple[GardenState, bool]:
    """Count a commit once; a longer hash of a seen commit replaces the stored short one."""
    h = c.hash.lower()
    if not _valid_hash(h):
        return s, False
    i = _seen_index(h, s.seen_hashes)
    if i >= 0:
        if len(h) > len(s.seen_hashes[i]):
            seen = list(s.seen_hashes)
            seen[i] = h
            return replace(s, seen_hashes=seen), False
        return s, False
    seen = (list(s.seen_hashes) + [h])[-MAX_SEEN:]
    counts = dict(s.day_counts)
    key = c.day.isoformat()
    counts[key] = counts.get(key, 0) + 1
    if len(counts) > MAX_DAYS:
        counts = {k: counts[k] for k in sorted(counts)[-MAX_DAYS:]}
    return replace(
        s,
        commits=s.commits + 1,
        wilt=round(max(0.0, s.wilt - WILT_PER_COMMIT), 6),
        day_counts=counts,
        seen_hashes=seen,
        last_message=c.message,
        last_repo=c.repo,
    ), True


def evaluate_days(s: GardenState, today: date, wilt_per_day: float) -> GardenState:
    """Wilt for each finished day without commits; first run only sets the cursor."""
    yesterday = today - timedelta(days=1)
    last = s.last_day_evaluated
    if last is None:
        return replace(s, last_day_evaluated=yesterday)
    if last >= yesterday:
        return s
    wilt = s.wilt
    d = last + timedelta(days=1)
    while d <= yesterday:
        if s.day_counts.get(d.isoformat(), 0) == 0:
            wilt = round(min(1.0, wilt + wilt_per_day), 6)
        d += timedelta(days=1)
    return replace(s, wilt=wilt, last_day_evaluated=yesterday)


def commits_today(s: GardenState, today: date) -> int:
    return s.day_counts.get(today.isoformat(), 0)


def streak(s: GardenState, today: date) -> int:
    d = today if commits_today(s, today) > 0 else today - timedelta(days=1)
    n = 0
    while s.day_counts.get(d.isoformat(), 0) > 0:
        n += 1
        d -= timedelta(days=1)
    return n


def replant(s: GardenState, today: date) -> GardenState:
    """Start over; seen hashes, log cursor, scan time and ui stay (no recounting)."""
    return replace(s, commits=0, wilt=0.0, day_counts={}, last_message="", last_repo="",
                   last_day_evaluated=today - timedelta(days=1))


def change_plant(s: GardenState, plant: str, today: date) -> GardenState:
    if plant not in PLANTS:
        return s
    return replace(replant(s, today), plant=plant)


def plant_view(s: GardenState, default_plant: str, lean: int = 0) -> PlantView:
    plant = s.plant or default_plant
    if plant not in PLANTS:
        plant = DEFAULT_PLANT
    return PlantView(plant=plant, commits=s.commits, wilt=s.wilt, lean=lean)


def tooltip_text(s: GardenState, today: date, hints: Sequence[str] = (),
                 no_sources: bool = False) -> str:
    n = commits_today(s, today)
    d = streak(s, today)
    lines: List[str] = [
        "%d commit%s today · streak %d day%s" % (n, "" if n == 1 else "s", d, "" if d == 1 else "s"),
        health_word(s.wilt),
    ]
    if s.last_message or s.last_repo:
        msg = s.last_message
        if len(msg) > 60:
            msg = msg[:59] + "…"
        lines.append("last: %s (%s)" % (msg, s.last_repo))
    if no_sources and s.commits == 0:
        lines.append("No commits found yet. Install prompt-goblin or add repos in config.")
    lines.extend(hints)
    return "\n".join(lines)
