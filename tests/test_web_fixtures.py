"""The committed web fixtures equal a fresh export and cover what design-web 8 lists."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "web" / "test" / "fixtures"


@pytest.fixture(scope="module")
def exporter():
    spec = importlib.util.spec_from_file_location("export_web_fixtures", ROOT / "_tools" / "export_web_fixtures.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def render_fx(exporter, qapp):
    return exporter.build_render_fixture()


def test_render_fixture_is_fresh(render_fx):
    assert _load("render.json") == render_fx


def test_model_fixture_is_fresh(exporter):
    assert _load("model.json") == exporter.build_model_fixture()


def test_render_cases_shape(render_fx):
    from commit_garden.core import PLANTS

    names = set()
    for c in render_fx["cases"]:
        assert len(c["rows"]) == 48 and all(len(r) == 48 for r in c["rows"])
        assert len(c["palette"]) < 62
        names.add(c["name"])
    assert len(names) == len(render_fx["cases"])
    goldens = sorted(p.stem for p in (ROOT / "tests" / "golden" / "sprout").glob("*.png"))
    assert len(goldens) == 11
    for sp in PLANTS:
        for g in goldens:
            assert "%s/%s" % (sp, g) in names


def test_model_scenarios_present(exporter):
    fx = _load("model.json")
    names = {s["name"] for s in fx["scenarios"]}
    for want in ("fresh_first_evaluate", "acceptance4_closed_three_days", "wilt_clamps_at_one",
                 "duplicate_and_long_hash", "invalid_hashes", "replant_keeps_seen",
                 "change_plant_all_same_unknown", "clock_backwards", "510_commits_max_seen",
                 "402_distinct_days_max_days", "long_message_and_dot", "toy_flow_20_cycles"):
        assert want in names
    for s in fx["scenarios"]:
        assert len(s["expect"]) == len(s["steps"])
    last = {s["name"]: s["expect"][-1] for s in fx["scenarios"]}
    assert last["510_commits_max_seen"]["seenLen"] == 500
    assert last["402_distinct_days_max_days"]["dayCountsLen"] == 400
    assert last["acceptance4_closed_three_days"]["wilt"] == 0.75
