"""Sunflower: a thick stem, broad leaves and a big yellow head that grows (design 9.6)."""
from __future__ import annotations

from ..core import PlantView
from .base import (
    BROWN,
    LEAF,
    LEAF_DARK,
    PETAL,
    STEM,
    SUN_PETAL,
    SUN_SEED,
    Canvas,
    draw_fallen_petals,
    flower_count,
    leaf_count,
    lerp_rgb,
    stem_height,
    stem_x,
    wilted,
)


def _leaf_k(i: int) -> int:
    return 2 + (14 * i) // 10


def head_radius(f: int) -> int:
    return 0 if f == 0 else 1 if f <= 2 else 2 if f <= 4 else 3


def draw(c: Canvas, view: PlantView, sway_phase: float) -> None:
    commits, wilt, lean = view.commits, view.wilt, view.lean
    h = stem_height(commits)
    direction = lean if lean != 0 else 1

    def sx(k: int) -> int:
        return stem_x(k, h, wilt, lean, sway_phase)

    def put(x: int, y: int, rgb: int) -> None:
        if y <= 39:
            c.set(x, y, rgb)

    stem_rgb = wilted(STEM, wilt)
    for k in range(h):
        put(sx(k), 39 - k, stem_rgb)
        put(sx(k) + 1, 39 - k, stem_rgb)

    droop = wilt > 0.35
    step = 1 if droop else -1
    leaf_rgb = wilted(LEAF, wilt)
    dark_rgb = wilted(LEAF_DARK, wilt, dark=True)
    for i in range(leaf_count(commits)):
        k = _leaf_k(i)
        d = 1 if i % 2 == 0 else -1
        edge = sx(k) + (1 if d > 0 else 0)
        y = 39 - k
        put(edge + d, y, leaf_rgb)
        put(edge + 2 * d, y + step, leaf_rgb)
        put(edge + 3 * d, y + step, dark_rgb)
        put(edge + 4 * d, y + 2 * step, leaf_rgb)

    f = flower_count(commits)
    if f == 0:
        return
    if wilt > 0.75:
        draw_fallen_petals(c, min(2 * f, 5), lerp_rgb(PETAL, BROWN, wilt))
    r = head_radius(f)
    cx, cy = sx(h - 1) + 1, 39 - h - r
    if wilt > 0.5:
        cx += direction
        cy += 1
    e = r - 1
    for dy in range(-e, e + 1):
        for dx in range(-e, e + 1):
            put(cx + dx, cy + dy, SUN_SEED)
    if wilt <= 0.75:
        petal = wilted(SUN_PETAL, wilt)
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if max(abs(dx), abs(dy)) == r and not (r >= 2 and abs(dx) == abs(dy) == r):
                    put(cx + dx, cy + dy, petal)
        if r >= 2:  # pointed petals at the four compass points
            for ox, oy in ((r + 1, 0), (-r - 1, 0), (0, r + 1), (0, -r - 1)):
                put(cx + ox, cy + oy, petal)
