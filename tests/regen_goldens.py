"""Rewrite golden PNGs and a 4x contact sheet: regen_goldens.py [--species NAME] [--preview OUT.png]."""
from __future__ import annotations

import argparse
import importlib
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtGui import QImage, QPainter  # noqa: E402

from commit_garden.core import PLANTS, PlantView  # noqa: E402
from commit_garden.render import render, scale_image  # noqa: E402

GOLDEN_DIR = ROOT / "tests" / "golden"

# case name -> (commits, wilt, sway_phase, lean)
CASES = {
    "c0": (0, 0.0, 0.0, 0),
    "c1": (1, 0.0, 0.0, 0),
    "c7": (7, 0.0, 0.0, 0),
    "c14": (14, 0.0, 0.0, 0),
    "c30": (30, 0.0, 0.0, 0),
    "c30_w040": (30, 0.4, 0.0, 0),
    "c30_w060": (30, 0.6, 0.0, 0),
    "c30_w080": (30, 0.8, 0.0, 0),
    "c7_w100": (7, 1.0, 0.0, 0),
    "c10_sway025": (10, 0.0, 0.25, 0),
    "c14_lean_l": (14, 0.0, 0.0, -1),
}


def render_case(species: str, case: str) -> QImage:
    commits, wilt, phase, lean = CASES[case]
    return render(PlantView(species, commits, wilt, lean), phase)


def species_available(name: str) -> bool:
    try:
        importlib.import_module(f"commit_garden.plants.{name}")
        return True
    except ImportError:
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--species")
    ap.add_argument("--preview")
    args = ap.parse_args()
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    names = [args.species] if args.species else list(PLANTS)
    names = [n for n in names if n in PLANTS and species_available(n)]
    for n in names:
        d = GOLDEN_DIR / n
        d.mkdir(parents=True, exist_ok=True)
        for case in CASES:
            render_case(n, case).save(str(d / f"{case}.png"), "PNG")
        print(f"{n}: {len(CASES)} goldens")
    if args.preview and names:
        cell, f = 48 * 4, 4
        sheet = QImage(cell * len(CASES), cell * len(names), QImage.Format.Format_ARGB32)
        sheet.fill(0xFF2B2236)
        p = QPainter(sheet)
        for r, n in enumerate(names):
            for col, case in enumerate(CASES):
                p.drawImage(col * cell, r * cell, scale_image(render_case(n, case), f))
        p.end()
        sheet.save(args.preview, "PNG")
        print("preview:", args.preview)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
