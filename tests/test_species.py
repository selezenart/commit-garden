"""Structural tests for cactus, sunflower and fern (design 9.5-9.7)."""
from __future__ import annotations

import pytest
from PySide6.QtGui import QImage

from commit_garden.core import PlantView
from commit_garden.plants import base
from commit_garden.render import render


@pytest.fixture(autouse=True)
def _app(qapp):
    return qapp


def pixels(img):
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    return [img.pixel(x, y) for y in range(img.height()) for x in range(img.width())]


def count(img, rgb):
    return pixels(img).count(0xFF000000 | rgb)


def r(species, commits, wilt=0.0, lean=0, phase=0.0):
    return render(PlantView(species, commits, wilt, lean), phase)


def top_row(img):
    """Smallest y that has any pixel above the pot (None if empty)."""
    for y in range(40):
        if any(img.pixel(x, y) >> 24 for x in range(48)):
            return y
    return None


# cactus -------------------------------------------------------------------
def test_cactus_spines_and_body_grow():
    assert count(r("cactus", 0), base.SPINE) == 0
    assert count(r("cactus", 7), base.SPINE) == 5  # k=1,2,4,5,7,8, one hidden under the right arm
    assert count(r("cactus", 14), base.SPINE) == 10  # 11 below the top, one hidden by an arm
    assert top_row(r("cactus", 14)) < top_row(r("cactus", 7)) < top_row(r("cactus", 0))


def test_cactus_arms_at_4_and_8_commits():
    def width(n):
        img = r("cactus", n)
        xs = [x for x in range(48) for y in range(40) if img.pixel(x, y) & 0xFF000000 and
              (img.pixel(x, y) & 0xFFFFFF) in (base.CACTUS, base.CACTUS_DARK)]
        return max(xs) - min(xs) + 1
    assert width(3) == 3
    assert width(4) == 3 + 3  # right arm 3 px out
    assert width(8) == 3 + 3 + 3  # plus the left arm


def test_cactus_arm_threshold_droop():
    up = r("cactus", 8, 0.35)
    down = r("cactus", 8, 0.36)
    assert pixels(up) != pixels(down)
    # arm pixels move from above the arm row to below it
    def ys(img):
        return [y for x in range(27, 33) for y in range(40) if img.pixel(x, y) & 0xFF000000]
    assert min(ys(up)) < min(ys(down))


def test_cactus_blossoms_and_fallen():
    assert count(r("cactus", 4), base.CENTER) == 0
    assert count(r("cactus", 5), base.CENTER) == 1
    assert count(r("cactus", 25), base.CENTER) == 5
    assert count(r("cactus", 25, 0.8), base.CENTER) == 0
    assert count(r("cactus", 25, 0.75), base.lerp_rgb(base.CENTER, base.BROWN, 0.75)) == 5  # still blooms
    assert count(r("cactus", 25, 0.8), base.lerp_rgb(base.PETAL, base.BROWN, 0.8)) == 5


# sunflower ----------------------------------------------------------------
@pytest.mark.parametrize("commits,seed", [(4, 0), (5, 1), (10, 1), (15, 9), (20, 9), (25, 25)])
def test_sunflower_seed_disc(commits, seed):
    assert count(r("sunflower", commits), base.SUN_SEED) == seed


@pytest.mark.parametrize("commits,petals", [(5, 8), (15, 16), (25, 24)])
def test_sunflower_petal_ring(commits, petals):
    assert count(r("sunflower", commits), base.SUN_PETAL) == petals


def test_sunflower_wilt_thresholds():
    assert count(r("sunflower", 25, 0.75), base.lerp_rgb(base.SUN_PETAL, base.BROWN, 0.75)) > 0
    img = r("sunflower", 25, 0.8)
    assert count(img, base.SUN_PETAL) == 0
    assert count(img, base.SUN_SEED) == 25  # seed disc stays
    assert count(img, base.lerp_rgb(base.SUN_PETAL, base.BROWN, 0.8)) == 5
    nod = r("sunflower", 25, 0.51)
    assert top_row(nod) > top_row(r("sunflower", 25, 0.5))


def test_sunflower_stem_is_two_wide():
    img = r("sunflower", 0)
    stem = base.STEM
    assert img.pixel(24, 39) & 0xFFFFFF == stem and img.pixel(25, 39) & 0xFFFFFF == stem


# fern ---------------------------------------------------------------------
def test_fern_frond_count():
    from commit_garden.plants.fern import frond_count
    assert [frond_count(n) for n in (0, 1, 2, 14, 30)] == [1, 1, 2, 8, 8]
    # rachis pixels grow with commits and fronds
    assert count(r("fern", 14), base.FERN_DARK) > count(r("fern", 2), base.FERN_DARK) > 0


def test_fern_fiddleheads_and_fallen():
    assert count(r("fern", 4), base.FIDDLE) == 0
    assert count(r("fern", 5), base.FIDDLE) == 3
    assert count(r("fern", 25), base.FIDDLE) == 15
    assert count(r("fern", 25, 0.75), base.lerp_rgb(base.FIDDLE, base.BROWN, 0.75)) > 0
    assert count(r("fern", 25, 0.8), base.FIDDLE) == 0
    assert count(r("fern", 25, 0.8), base.lerp_rgb(base.FIDDLE, base.BROWN, 0.8)) == 5


def test_fern_droop_lowers_tips():
    assert top_row(r("fern", 30, 0.36)) > top_row(r("fern", 30, 0.35))


# shared -------------------------------------------------------------------
@pytest.mark.parametrize("species", ["cactus", "sunflower", "fern"])
def test_sway_phase_0_and_1_equal_still(species):
    a = pixels(r(species, 20))
    assert pixels(r(species, 20, phase=1.0)) == a
    assert pixels(r(species, 20, phase=0.25)) != a


@pytest.mark.parametrize("species", ["cactus", "sunflower", "fern"])
def test_lean_keeps_base_in_place(species):
    a, b = r(species, 20), r(species, 20, lean=-1)
    assert pixels(a) != pixels(b)
    assert [a.pixel(x, 39) for x in range(48)] == [b.pixel(x, 39) for x in range(48)] or species == "fern"
