"""Cactus: a thick ribbed column with white spines, arms and pink blossoms (design 9.5)."""
from __future__ import annotations

from ..core import PlantView
from .base import (
    CACTUS,
    CACTUS_DARK,
    CENTER,
    PETAL,
    SPINE,
    Canvas,
    draw_fallen_petals,
    flower_count,
    leaf_count,
    lerp_rgb,
    stem_x,
    wilted,
    BROWN,
)


def body_height(commits: int) -> int:
    return min(4 + commits, 26)


def draw(c: Canvas, view: PlantView, sway_phase: float) -> None:
    commits, wilt, lean = view.commits, view.wilt, view.lean
    hc = body_height(commits)
    direction = lean if lean != 0 else 1
    body = wilted(CACTUS, wilt)
    shade = wilted(CACTUS_DARK, wilt, dark=True)

    def sx(k: int) -> int:
        return stem_x(k, hc, wilt, lean, sway_phase)

    def put(x: int, y: int, rgb: int) -> None:
        if y <= 39:
            c.set(x, y, rgb)

    for k in range(hc):
        x, y = sx(k), 39 - k
        if k == hc - 1 and hc >= 3:
            put(x, y, body)
            continue
        put(x - 1, y, shade)
        put(x, y, body)
        put(x + 1, y, body)

    for i in range(leaf_count(commits)):
        k = 1 + (3 * i) // 2
        if k >= hc - 1:
            continue
        side = 1 if i % 2 == 0 else -1
        put(sx(k) + (2 if side > 0 else -2), 39 - k, SPINE)

    droop = wilt > 0.35
    arm_tips = []
    for n, (side, k) in enumerate(((1, hc // 3), (-1, hc // 2))):
        if n >= min(commits // 4, 2):
            break
        edge = sx(k) + (1 if side > 0 else -1)
        y = 39 - k
        for ox in (1, 2):
            for oy in (0, -1):
                put(edge + ox * side, y + oy, body)
        for j in range(3):
            yy = y + 1 + j if droop else y - 2 - j
            put(edge + 2 * side, yy, body)
            put(edge + 3 * side, yy, shade)
        arm_tips.append((edge + 2 * side, y + 4 if droop else y - 5, side))

    f = flower_count(commits)
    if f > 0 and wilt <= 0.75:
        petal = wilted(PETAL, wilt)
        centre = wilted(CENTER, wilt)
        top_x, top_y = sx(hc - 1), 40 - hc
        spots = [(top_x, top_y - 2)]
        if f > 1 and len(arm_tips) > 0:
            spots.append((arm_tips[0][0] + (0 if arm_tips[0][2] > 0 else -1), arm_tips[0][1] - (0 if not droop else 0)))
        if f > 2 and len(arm_tips) > 1:
            spots.append((arm_tips[1][0] + (0 if arm_tips[1][2] > 0 else -1), arm_tips[1][1]))
        if f > 3:
            spots.append((top_x - 2, top_y - 1))
        if f > 4:
            spots.append((top_x + 2, top_y - 1))
        for bx, by in spots:
            put(bx, by, petal)
            put(bx + 1, by, petal)
            put(bx, by + 1, petal)
            put(bx + 1, by + 1, centre)
    elif f > 0:
        draw_fallen_petals(c, min(2 * f, 5), lerp_rgb(PETAL, BROWN, wilt))
