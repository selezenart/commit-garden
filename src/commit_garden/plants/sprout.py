"""Default plant: a 1 px stem with 3-pixel leaves and plus-shaped flowers (design 9.4)."""
from __future__ import annotations

from ..core import PlantView
from .base import (
    BROWN,
    CENTER,
    LEAF,
    LEAF_DARK,
    PETAL,
    STEM,
    Canvas,
    draw_fallen_petals,
    flower_count,
    leaf_count,
    lerp_rgb,
    plus_shape,
    stem_height,
    stem_x,
    wilted,
)

FLOWER_LEAVES = (8, 5, 10, 3)  # leaf index carrying flower 1..4 (alternating sides)


def _leaf_k(i: int) -> int:
    return 2 + (14 * i) // 10


def draw(c: Canvas, view: PlantView, sway_phase: float) -> None:
    commits, wilt, lean = view.commits, view.wilt, view.lean
    h = stem_height(commits)

    def sx(k: int) -> int:
        return stem_x(k, h, wilt, lean, sway_phase)

    stem_rgb = wilted(STEM, wilt)
    for k in range(h):
        c.set(sx(k), 39 - k, stem_rgb)

    droop = wilt > 0.35
    leaf_rgb = wilted(LEAF, wilt)
    dark_rgb = wilted(LEAF_DARK, wilt, dark=True)
    tips = {}
    for i in range(leaf_count(commits)):
        k = _leaf_k(i)
        d = 1 if i % 2 == 0 else -1
        x, y = sx(k), 39 - k
        step = 1 if droop else -1
        c.set(x + d, y, leaf_rgb)
        c.set(x + 2 * d, y + step, dark_rgb)
        c.set(x + 3 * d, y + 2 * step, leaf_rgb)
        tips[i] = (x + 3 * d, y + 2 * step, d)

    f = flower_count(commits)
    if f > 0 and wilt <= 0.75:
        petal = wilted(PETAL, wilt)
        centre = wilted(CENTER, wilt)
        spots = [(sx(h - 1), 39 - h)]
        for j in range(1, 5):
            if f > j and FLOWER_LEAVES[j - 1] in tips:
                tx, ty, d = tips[FLOWER_LEAVES[j - 1]]
                spots.append((tx + d, ty - 1))
        for fx, fy in spots:
            for px, py in plus_shape(fx, fy):
                c.set(px, py, petal)
            c.set(fx, fy, centre)
    elif f > 0:
        draw_fallen_petals(c, min(2 * f, 5), lerp_rgb(PETAL, BROWN, wilt))
