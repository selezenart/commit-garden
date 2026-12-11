"""Render core tests: format, determinism, pot, scaling, sprout counts, goldens."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from PySide6.QtGui import QImage

from commit_garden.core import PLANTS, PlantView
from commit_garden.plants import base
from commit_garden.render import render, scale_image

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("regen_goldens", HERE / "regen_goldens.py")
regen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(regen)
CASES = regen.CASES


@pytest.fixture(autouse=True)
def _app(qapp):
    return qapp


def px(img, x, y):
    return img.pixel(x, y) & 0xFFFFFFFF


def pixels(img):
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    return [img.pixel(x, y) for y in range(img.height()) for x in range(img.width())]


def count(img, rgb):
    return pixels(img).count(0xFF000000 | rgb)


def sprout(commits, wilt=0.0, lean=0):
    return PlantView("sprout", commits, wilt, lean)


def test_format_and_alpha():
    for case, (c, w, ph, ln) in CASES.items():
        img = render(PlantView("sprout", c, w, ln), ph)
        assert (img.width(), img.height()) == (48, 48)
        assert img.format() == QImage.Format.Format_ARGB32
        assert {p >> 24 for p in pixels(img)} <= {0, 255}


def test_deterministic_bytes():
    a = render(sprout(30, 0.6), 0.25)
    b = render(sprout(30, 0.6), 0.25)
    assert bytes(a.constBits()) == bytes(b.constBits())


def expected_pot():
    pot = {}
    pot[(15, 40)] = pot[(32, 40)] = base.RIM
    for x in range(16, 32):
        pot[(x, 40)] = base.SOIL
    for x in range(15, 33):
        pot[(x, 41)] = base.RIM
    for y in range(42, 47):
        for x in range(17, 31):
            pot[(x, y)] = base.BODY
    for x in range(17, 31):
        pot[(x, 47)] = base.BASE
    return pot


@pytest.mark.parametrize("name", PLANTS)
def test_pot_pixels(name):
    img = render(PlantView(name, 0, 0.0))
    for (x, y), rgb in expected_pot().items():
        if y == 40 and 16 <= x <= 31:
            continue  # soil row may be covered by a plant base
        assert px(img, x, y) == 0xFF000000 | rgb, (x, y)
    # nothing else outside the pot when there are no commits (only plant pixels above row 40)
    pot = expected_pot()
    for y in range(40, 48):
        for x in range(48):
            if (x, y) not in pot:
                assert px(img, x, y) >> 24 == 0, (x, y)


def test_scale_image():
    img = render(sprout(7))
    big = scale_image(img, 4)
    assert (big.width(), big.height()) == (192, 192)
    for y in range(0, 48, 5):
        for x in range(48):
            for dy in range(4):
                for dx in range(4):
                    assert big.pixel(x * 4 + dx, y * 4 + dy) == img.pixel(x, y)


def test_unknown_species_is_sprout():
    assert pixels(render(PlantView("rose", 7, 0.0))) == pixels(render(sprout(7)))


def test_leaf_counts_healthy_c7():
    img = render(sprout(7))
    # 7 leaves x 2 light pixels; the dark middle pixel; one flower at c7? no: f = 1
    assert count(img, base.LEAF) == 14
    assert count(img, base.LEAF_DARK) == 7


def test_leaf_counts_droop():
    img = render(sprout(7, 0.4))
    light = base.lerp_rgb(base.LEAF, base.BROWN, 0.4)
    dark = base.lerp_rgb(base.LEAF_DARK, base.BROWN_DARK, 0.4)
    assert count(img, light) == 14
    assert count(img, dark) == 7
    # drooping leaves go down: the dark pixel of leaf 0 sits below its attachment row
    h = base.stem_height(7)
    assert px(img, 24 + 2, 39 - 2 + 1) == 0xFF000000 | dark


def test_no_flowers_when_wilted_but_fallen_petals():
    img = render(sprout(30, 0.8))
    assert count(img, base.CENTER) == 0
    assert count(img, base.PETAL) == 0
    petal = base.lerp_rgb(base.PETAL, base.BROWN, 0.8)
    assert count(img, petal) == 5
    for x, y in base.FALLEN_SPOTS:
        assert px(img, x, y) == 0xFF000000 | petal


def test_flowers_healthy_c30():
    img = render(sprout(30))
    assert count(img, base.CENTER) == 5


def test_sway_phase_edges_equal_still():
    still = pixels(render(sprout(10)))
    assert pixels(render(sprout(10), 0.0)) == still
    assert pixels(render(sprout(10), 1.0)) == still
    assert pixels(render(sprout(10), 0.25)) != still


def test_lean_moves_only_top_third():
    h = base.stem_height(14)
    a = pixels(render(sprout(14)))
    b = pixels(render(sprout(14, 0.0, -1)))
    diff = [i for i in range(48 * 48) if a[i] != b[i]]
    assert diff
    top_row = 39 - (2 * h) // 3
    assert all(i // 48 <= top_row for i in diff)


def test_pure_helpers():
    assert base.round_half_up(0.5) == 1 and base.round_half_up(-0.5) == 0
    assert base.lerp_rgb(0x000000, 0xFFFFFF, 0.5) == 0x808080
    assert base.lerp_rgb(0x102030, 0x405060, 2) == 0x405060
    assert [base.bend_offset(k, 14, 1.0) for k in range(9, 14)] == [1, 1, 1, 2, 2]
    assert base.bend_offset(13, 14, 0.5) == 0
    assert base.sway_offset(10, 14, 0.0) == 0 and base.sway_offset(10, 14, 1.0) == 0
    assert base.lean_offset(9, 14, -1) == -1 and base.lean_offset(8, 14, -1) == 0
    c = base.Canvas()
    c.set(-1, 0, 1)
    c.set(48, 48, 1)
    assert set(pixels(c.image())) == {0}


@pytest.mark.parametrize("species", PLANTS)
@pytest.mark.parametrize("case", list(CASES))
def test_golden(species, case, tmp_path):
    path = HERE / "golden" / species / f"{case}.png"
    if not path.parent.is_dir():
        pytest.skip(f"no goldens for {species}")
    expected = QImage(str(path)).convertToFormat(QImage.Format.Format_ARGB32)
    actual = regen.render_case(species, case).convertToFormat(QImage.Format.Format_ARGB32)
    ea, aa = pixels(expected), pixels(actual)
    if ea != aa:
        actual.save(str(tmp_path / f"{species}_{case}_actual.png"), "PNG")
    assert ea == aa, f"{sum(1 for p, q in zip(ea, aa) if p != q)} pixels differ"
