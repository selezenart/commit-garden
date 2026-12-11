"""Fern: arching fronds with leaflets and curled fiddleheads (design 9.7)."""
from __future__ import annotations

from ..core import PlantView
from .base import (
    BROWN,
    FERN,
    FERN_DARK,
    FIDDLE,
    Canvas,
    bend_offset,
    draw_fallen_petals,
    flower_count,
    leaf_count,
    lean_offset,
    lerp_rgb,
    round_half_up,
    sway_offset,
    wilted,
)

DIRS = ((0, -1), (1, -1), (-1, -1), (2, -1), (-2, -1), (1, -2), (-1, -2), (3, -1))
SCALES = (100, 90, 90, 75, 75, 85, 85, 60)  # percent


def frond_count(commits: int) -> int:
    return 1 + leaf_count(commits) // 2


def frond_length(commits: int, j: int) -> int:
    return (min(4 + commits, 22) * SCALES[j]) // 100


def frond_pixels(j: int, length: int, wilt: float, lean: int, phase: float):
    """Rachis pixels (x, y, steep) of frond j, steps 1..length, offsets applied."""
    dx, dy = DIRS[j]
    m = max(abs(dx), abs(dy))
    outward = (1 if dx > 0 else -1) if dx != 0 else (lean if lean != 0 else 1)
    droop = wilt > 0.35
    third = (2 * length + 2) // 3
    x, y = 24, 39
    out = []
    for s in range(1, length + 1):
        if s <= third:
            x = 24 + round_half_up(s * dx / m)
            y = 39 + round_half_up(s * dy / m)
        elif droop:
            x += outward
            y += 1
        else:  # healthy: the tip keeps rising and leans outward at half rate
            x += outward if (dx != 0 and s % 2 == 0) else 0
            y -= 1
        off = sway_offset(s, length, phase) + lean_offset(s, length, lean)
        if j == 0:
            off += (lean if lean != 0 else 1) * bend_offset(s - 1, length, wilt)
        out.append((x + off, y, abs(dy) >= abs(dx)))
    return out


def draw(c: Canvas, view: PlantView, sway_phase: float) -> None:
    commits, wilt, lean = view.commits, view.wilt, view.lean
    fc = frond_count(commits)

    def put(x: int, y: int, rgb: int) -> None:
        if y <= 39:
            c.set(x, y, rgb)

    leaflet = wilted(FERN, wilt)
    rachis = wilted(FERN_DARK, wilt, dark=True)
    fronds = [frond_pixels(j, frond_length(commits, j), wilt, lean, sway_phase) for j in range(fc)]
    for px in fronds:
        for s, (x, y, steep) in enumerate(px, start=1):
            if s % 2 == 0 and s < len(px):
                if steep:
                    put(x - 1, y, leaflet)
                    put(x + 1, y, leaflet)
                else:
                    put(x, y - 1, leaflet)
                    put(x, y + 1, leaflet)
    for px in fronds:
        for x, y, _ in px:
            put(x, y, rachis)

    f = flower_count(commits)
    if f > 0 and wilt <= 0.75:
        light = wilted(FIDDLE, wilt)
        for j in range(min(f, fc)):
            tx, ty, _ = fronds[j][-1]
            by = ty + 1 if wilt > 0.35 else ty - 2
            put(tx, by, light)
            put(tx + 1, by, light)
            put(tx + 1, by + 1, light)
            put(tx, by + 1, rachis)
    elif f > 0:
        draw_fallen_petals(c, min(2 * f, 5), lerp_rgb(FIDDLE, BROWN, wilt))
