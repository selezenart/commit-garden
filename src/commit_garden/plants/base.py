"""Shared pixel helpers for all plants: canvas, colours, pot, offsets (design 9)."""
from __future__ import annotations

import math
from typing import Tuple

from PySide6.QtGui import QImage

from ..model import flower_count, leaf_count, stem_height  # noqa: F401  (re-exported for plants)

SIZE = 48

RIM = 0xC56A45
BODY = 0xA0553A
BASE = 0x85452C
SOIL = 0x4A2E1C
BROWN = 0x8A6A3C
BROWN_DARK = 0x5A462B
STEM = 0x58B548
LEAF = 0x6FD35B
LEAF_DARK = 0x3F9A3A
PETAL = 0xFF8FC7
CENTER = 0xFFD84A
CACTUS = 0x5FAE4F
CACTUS_DARK = 0x3D7F36
SPINE = 0xE8F0C8
SUN_PETAL = 0xFFCF3A
SUN_SEED = 0x6B4423
FERN = 0x5CC26A
FERN_DARK = 0x2F8A45
FIDDLE = 0xA6E08A

# Fallen petal pixels, in order (the first two are the demo's).
FALLEN_SPOTS = ((14, 47), (30, 47), (33, 47), (12, 47), (16, 46))


class Canvas:
    """48x48 ARGB32 image, transparent, written pixel by pixel (no QPainter)."""

    def __init__(self) -> None:
        self._img = QImage(SIZE, SIZE, QImage.Format.Format_ARGB32)
        self._img.fill(0x00000000)

    def set(self, x: int, y: int, rgb: int) -> None:
        """Set one opaque pixel; out of bounds is ignored."""
        if 0 <= x < SIZE and 0 <= y < SIZE:
            self._img.setPixel(x, y, 0xFF000000 | (rgb & 0xFFFFFF))

    def image(self) -> QImage:
        return self._img


def round_half_up(x: float) -> int:
    """floor(x + 0.5); never Python's round()."""
    return int(math.floor(x + 0.5))


def lerp_rgb(a: int, b: int, t: float) -> int:
    """Per channel blend a -> b, t clamped to [0, 1]."""
    t = max(0.0, min(1.0, t))
    out = 0
    for shift in (16, 8, 0):
        ca = (a >> shift) & 0xFF
        cb = (b >> shift) & 0xFF
        out |= (int(math.floor(ca + (cb - ca) * t + 0.5)) & 0xFF) << shift
    return out


def draw_pot(c: Canvas) -> None:
    """Terracotta pot (design 9.2): rim rows 40-41, body 42-46, base row 47."""
    c.set(15, 40, RIM)
    c.set(32, 40, RIM)
    for x in range(16, 32):
        c.set(x, 40, SOIL)
    for x in range(15, 33):
        c.set(x, 41, RIM)
    for y in range(42, 47):
        for x in range(17, 31):
            c.set(x, y, BODY)
    for x in range(17, 31):
        c.set(x, 47, BASE)


def draw_fallen_petals(c: Canvas, count: int, rgb: int) -> None:
    """Up to 5 fallen petal pixels by the pot."""
    for x, y in FALLEN_SPOTS[: max(0, min(count, len(FALLEN_SPOTS)))]:
        c.set(x, y, rgb)


def sway_offset(k: int, h: int, phase: float) -> int:
    """Horizontal sway of stem row k (0 for phase <= 0 or >= 1); only the upper stem moves."""
    if phase <= 0 or phase >= 1 or h <= 0:
        return 0
    amp = 2 * math.sin(2 * math.pi * phase) * (1 - phase)
    u = max(0.0, (k - 0.4 * h) / (0.6 * h))
    return round_half_up(amp * u)


def bend_offset(k: int, h: int, wilt: float) -> int:
    """Magnitude (>= 0) of the wilt bend at row k; direction is chosen by the caller."""
    if wilt <= 0.5 or h <= 0:
        return 0
    s = h - max(2, (h + 2) // 3)
    if k < s or h == s:
        return 0
    return 1 + ((k - s) * 2) // (h - s)


def lean_offset(k: int, h: int, lean: int) -> int:
    """`lean` for the top third of the stem, else 0."""
    return lean if k >= (2 * h) // 3 else 0


def stem_x(k: int, h: int, wilt: float, lean: int, phase: float) -> int:
    """Stem column at row k: 24 + bend (towards lean, default +x) + sway + lean."""
    direction = lean if lean != 0 else 1
    return 24 + direction * bend_offset(k, h, wilt) + sway_offset(k, h, phase) + lean_offset(k, h, lean)


def wilted(rgb: int, wilt: float, dark: bool = False) -> int:
    """Living colour blended towards BROWN (or BROWN_DARK for dark variants)."""
    return lerp_rgb(rgb, BROWN_DARK if dark else BROWN, wilt)


def plus_shape(x: int, y: int) -> Tuple[Tuple[int, int], ...]:
    """The 4 petal offsets around a centre."""
    return ((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y))
