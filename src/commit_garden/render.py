"""Render a PlantView to a 48x48 ARGB32 QImage, pixel by pixel (design 9)."""
from __future__ import annotations

import importlib

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from .core import DEFAULT_PLANT, PLANTS, PlantView
from .plants.base import Canvas, draw_pot


def _draw_func(name: str):
    if name not in PLANTS:
        name = DEFAULT_PLANT
    try:
        return importlib.import_module(f"commit_garden.plants.{name}").draw
    except ImportError:
        return importlib.import_module(f"commit_garden.plants.{DEFAULT_PLANT}").draw


def render(view: PlantView, sway_phase: float = 0.0) -> QImage:
    """Pot, then the plant; transparent background, alpha only 0 or 255."""
    c = Canvas()
    draw_pot(c)
    _draw_func(view.plant)(c, view, sway_phase)
    return c.image()


def scale_image(img: QImage, factor: int) -> QImage:
    """Nearest-neighbour upscale: every source pixel becomes a factor x factor block."""
    return img.scaled(
        img.width() * factor,
        img.height() * factor,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.FastTransformation,
    )
