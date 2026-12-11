"""Write the JSON fixtures the browser toy's JS ports must match.

    python _tools/export_web_fixtures.py          # writes web/test/fixtures/{model,render}.json
    python _tools/export_web_fixtures.py --check  # exit 1 and name stale files
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from commit_garden import model  # noqa: E402
from commit_garden.core import PLANTS, CommitEvent, GardenState, PlantView  # noqa: E402

FIXTURE_DIR = ROOT / "web" / "test" / "fixtures"
ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
WILT_PER_DAY = 0.25


def _load_cases() -> Dict[str, Any]:
    spec = importlib.util.spec_from_file_location("regen_goldens", ROOT / "tests" / "regen_goldens.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("regen_goldens", mod)
    spec.loader.exec_module(mod)
    return mod.CASES


# ---------------------------------------------------------------- render fixture

def _cases() -> List[Dict[str, Any]]:
    out = []  # type: List[Dict[str, Any]]
    seen = set()

    def add(name, commits, wilt, phase=0.0, lean=0):
        if name not in seen:
            seen.add(name)
            out.append({"name": name, "commits": commits, "wilt": wilt, "phase": phase, "lean": lean})

    for name, (c, w, p, l) in _load_cases().items():
        add(name, c, w, p, l)
    for n in range(31):
        add("c%d" % n, n, 0.0)
    for c in (14, 30):
        for w in (25, 50, 75, 100):
            if c == 30 and w == 25:
                continue
            add("c%d_w%03d" % (c, w), c, w / 100.0)
    for c in (14, 30):
        for p in (10, 50, 75, 90):
            add("c%d_sway%03d" % (c, p), c, 0.0, p / 100.0)
    add("c14_lean_r", 14, 0.0, 0.0, 1)
    add("c30_w060_lean_l", 30, 0.6, 0.0, -1)
    return out


def _encode(img) -> Dict[str, Any]:
    from PySide6.QtGui import QImage

    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    assert img.width() == 48 and img.height() == 48
    palette = []  # type: List[str]
    index = {}  # type: Dict[str, int]
    rows = []
    for y in range(48):
        row = []
        for x in range(48):
            c = img.pixelColor(x, y)
            a = c.alpha()
            if a == 0:
                row.append(".")
                continue
            assert a == 255, "alpha %d at %d,%d" % (a, x, y)
            h = "%02x%02x%02x" % (c.red(), c.green(), c.blue())
            if h not in index:
                assert len(palette) < len(ALPHABET), "palette overflow"
                index[h] = len(palette)
                palette.append(h)
            row.append(ALPHABET[index[h]])
        rows.append("".join(row))
    return {"palette": palette, "rows": rows}


def build_render_fixture() -> Dict[str, Any]:
    from PySide6.QtWidgets import QApplication

    from commit_garden.render import render

    QApplication.instance() or QApplication([])
    cases = []
    for species in PLANTS:
        for c in _cases():
            view = PlantView(species, c["commits"], c["wilt"], c["lean"])
            enc = _encode(render(view, c["phase"]))
            cases.append({
                "name": "%s/%s" % (species, c["name"]),
                "view": {"plant": species, "commits": c["commits"], "wilt": c["wilt"], "lean": c["lean"]},
                "phase": c["phase"],
                "palette": enc["palette"],
                "rows": enc["rows"],
            })
    return {"version": 1, "size": 48, "cases": cases}


# ---------------------------------------------------------------- model fixture

def _start(**kw) -> Dict[str, Any]:
    d = {"plant": None, "commits": 0, "wilt": 0.0, "lastDayEvaluated": None, "dayCounts": {},
         "seenHashes": [], "lastMessage": "", "lastRepo": ""}
    d.update(kw)
    return d


def _iso(s: Optional[str]) -> Optional[date]:
    return date.fromisoformat(s) if s else None


def _to_state(d: Dict[str, Any]) -> GardenState:
    return GardenState(plant=d["plant"], commits=d["commits"], wilt=d["wilt"],
                       last_day_evaluated=_iso(d["lastDayEvaluated"]), day_counts=dict(d["dayCounts"]),
                       seen_hashes=list(d["seenHashes"]), last_message=d["lastMessage"],
                       last_repo=d["lastRepo"])


def _snapshot(s: GardenState, today: date, counted: Optional[bool]) -> Dict[str, Any]:
    v = model.plant_view(s, "sprout")
    keys = sorted(s.day_counts)
    return {
        "counted": counted,
        "commits": s.commits,
        "wilt": s.wilt,
        "lastDayEvaluated": s.last_day_evaluated.isoformat() if s.last_day_evaluated else None,
        "plant": s.plant,
        "lastMessage": s.last_message,
        "lastRepo": s.last_repo,
        "dayCountsLen": len(s.day_counts),
        "dayCountsTail": [[k, s.day_counts[k]] for k in keys[-5:]],
        "seenLen": len(s.seen_hashes),
        "seenTail": list(s.seen_hashes[-3:]),
        "commitsToday": model.commits_today(s, today),
        "streak": model.streak(s, today),
        "health": model.health_word(s.wilt),
        "stemHeight": model.stem_height(s.commits),
        "leafCount": model.leaf_count(s.commits),
        "flowerCount": model.flower_count(s.commits),
        "view": {"plant": v.plant, "commits": v.commits, "wilt": v.wilt, "lean": v.lean},
        "tooltip": model.tooltip_text(s, today),
    }


def _run(start: Dict[str, Any], steps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    s = _to_state(start)
    expect = []
    for st in steps:
        today = date.fromisoformat(st["today"])
        counted = None  # type: Optional[bool]
        op = st["op"]
        if op == "evaluate":
            s = model.evaluate_days(s, today, WILT_PER_DAY)
        elif op == "commit":
            ev = CommitEvent(st["hash"], date.fromisoformat(st["day"]), st["message"], st["repo"], "git")
            s, counted = model.apply_commit(s, ev)
        elif op == "replant":
            s = model.replant(s, today)
        elif op == "change_plant":
            s = model.change_plant(s, st["plant"], today)
        else:
            raise ValueError(op)
        expect.append(_snapshot(s, today, counted))
    return expect


def _ev(today):
    return {"op": "evaluate", "today": today}


def _cm(today, h, day=None, msg="m", repo="r"):
    return {"op": "commit", "today": today, "hash": h, "day": day or today, "message": msg, "repo": repo}


def _day(base: str, n: int) -> str:
    return (date.fromisoformat(base) + timedelta(days=n)).isoformat()


def _scenarios() -> List[Dict[str, Any]]:
    sc = []  # type: List[Dict[str, Any]]

    def add(name, steps, start=None):
        sc.append({"name": name, "start": start or _start(), "steps": steps})

    add("fresh_first_evaluate", [_ev("2026-12-08"), _ev("2026-12-08"), _ev("2026-12-09")])
    add("acceptance4_closed_three_days", [
        _ev("2026-12-08"), _cm("2026-12-08", "abc1234", msg="m"),
        {"op": "replant", "today": "2026-12-09"},
        {"op": "change_plant", "today": "2026-12-09", "plant": "cactus"},
        _ev("2026-12-12")])
    add("acceptance4_restart_after_run", [_ev("2026-12-12")],
        _start(plant="sprout", lastDayEvaluated="2026-12-08"))
    add("commits_several_days_streak", [
        _ev("2026-12-01"), _cm("2026-12-01", "1000001"), _cm("2026-12-01", "1000002"),
        _ev("2026-12-02"), _cm("2026-12-02", "1000003"),
        _ev("2026-12-03"), _cm("2026-12-03", "1000004"),
        _ev("2026-12-04"),  # no commit yet today: streak still 3
        _ev("2026-12-05"),  # gap day breaks streak
        _cm("2026-12-06", "1000005"), _ev("2026-12-07")])
    add("wilt_clamps_at_one", [_ev("2026-01-01"), _ev("2026-03-01"), _cm("2026-03-01", "2000001"),
                               _cm("2026-03-01", "2000002"), _cm("2026-03-01", "2000003")])
    add("wilt_start_low_commit_clamps_zero", [_cm("2026-05-01", "3000001"), _cm("2026-05-01", "3000002")],
        _start(wilt=0.25, lastDayEvaluated="2026-04-30"))
    add("duplicate_and_long_hash", [
        _cm("2026-06-01", "abcdef1"), _cm("2026-06-01", "abcdef1"),
        _cm("2026-06-01", "abcdef1234567890"), _cm("2026-06-01", "abcdef1234567890"),
        _cm("2026-06-01", "abcdef1"), _cm("2026-06-01", "ABCDEF1234567890abcd"),
        _cm("2026-06-01", "ABCDEF2")])
    add("invalid_hashes", [
        _cm("2026-06-01", "abcdef"), _cm("2026-06-01", "xyz1234"), _cm("2026-06-01", ""),
        _cm("2026-06-01", "abc123g"), _cm("2026-06-01", "ABC1234")])
    add("replant_keeps_seen", [
        _cm("2026-07-01", "4000001"), _cm("2026-07-01", "4000002"),
        {"op": "replant", "today": "2026-07-02"}, _cm("2026-07-02", "4000001"),
        _cm("2026-07-02", "4000003"), _ev("2026-07-04")])
    steps = []
    for p in ("sprout", "cactus", "sunflower", "fern", "fern", "rose", "", "Cactus"):
        steps.append(_cm("2026-08-01", "5%06d" % len(steps)))
        steps.append({"op": "change_plant", "today": "2026-08-01", "plant": p})
    add("change_plant_all_same_unknown", steps)
    add("clock_backwards", [
        _ev("2026-09-10"), _ev("2026-09-14"), _ev("2026-09-05"), _cm("2026-09-14", "6000001"),
        _ev("2026-09-12"), _ev("2026-09-15")])
    st = []
    for i in range(510):
        st.append(_cm("2026-10-01", "%07x" % (0x7000000 + i), day=_day("2025-01-01", i % 30)))
    add("510_commits_max_seen", st)
    st = []
    for i in range(402):
        d = _day("2025-01-01", i)
        st.append(_cm(d, "%07x" % (0x8000000 + i), day=d))
    add("402_distinct_days_max_days", st)
    add("long_message_and_dot", [
        _cm("2026-11-01", "9000001", msg="x" * 59),
        _cm("2026-11-01", "9000002", msg="y" * 60),
        _cm("2026-11-01", "9000003", msg="z" * 58 + "\U0001F331" + "tail"),
        _cm("2026-11-01", "9000004", msg="fix · thing · other", repo="re·po"),
        _cm("2026-11-01", "9000005", msg="", repo="")])
    st = []
    base = "2026-12-01"
    for i in range(20):
        today = _day(base, i)
        if i % 3 != 2:
            st.append(_cm(today, "a%06x" % i, msg="work %d" % i))
            if i % 4 == 0:
                st.append(_cm(today, "b%06x" % i, msg="more %d" % i))
        st.append(_ev(_day(base, i + 1)))
    add("toy_flow_20_cycles", st, _start(lastDayEvaluated="2026-11-30"))
    for s in sc:
        s["expect"] = _run(s["start"], s["steps"])
    return sc


def build_model_fixture() -> Dict[str, Any]:
    return {"version": 1, "wilt_per_day": WILT_PER_DAY, "scenarios": _scenarios()}


# ---------------------------------------------------------------- io

def _dump(obj: Dict[str, Any]) -> str:
    return json.dumps(obj, indent=1, ensure_ascii=False, sort_keys=False) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    files = {"render.json": build_render_fixture(), "model.json": build_model_fixture()}
    stale = []
    for name, obj in files.items():
        path = FIXTURE_DIR / name
        if args.check:
            try:
                same = json.loads(path.read_text(encoding="utf-8")) == obj
            except (OSError, ValueError):
                same = False
            if not same:
                stale.append(name)
        else:
            FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
            with open(str(path), "w", encoding="utf-8", newline="\n") as f:
                f.write(_dump(obj))
            print("wrote", path.relative_to(ROOT))
    if stale:
        print("stale: " + ", ".join(stale) + " (run _tools/export_web_fixtures.py)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
