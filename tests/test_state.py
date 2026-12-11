from __future__ import annotations

import json
from datetime import date

from commit_garden.core import (MAX_DAYS, MAX_SEEN, GardenState, LogCursor,
                                UiState)
from commit_garden.state import load_state, save_state, state_from_dict, state_to_dict


def full_state():
    return GardenState(
        plant="cactus", commits=12, wilt=0.25, last_day_evaluated=date(2026, 12, 10),
        day_counts={"2026-12-10": 3}, seen_hashes=["3f2a9c1", "9b1e" * 10],
        last_message="fix: leak ünï", last_repo="libft", last_scan_ts=1765400000,
        log=LogCursor(path="/e.jsonl", offset=1234, inode=5678),
        ui=UiState(positions={"Screen@0,0,1x1": [1200, 700]}, scale=6,
                   always_on_top=False, all_spaces=True, hidden=True))


def test_dict_round_trip_every_field():
    s = full_state()
    back, hints = state_from_dict(json.loads(json.dumps(state_to_dict(s))))
    assert back == s and hints == []
    assert state_to_dict(s)["version"] == 1


def test_file_round_trip_and_no_tmp(tmp_path):
    p = tmp_path / "a" / "state.json"
    save_state(p, full_state())
    assert load_state(p) == (full_state(), None)
    assert [x.name for x in p.parent.iterdir()] == ["state.json"]


def test_defaults_round_trip():
    back, _ = state_from_dict(state_to_dict(GardenState()))
    assert back == GardenState()


def test_missing_file(tmp_path):
    assert load_state(tmp_path / "state.json") == (GardenState(), None)


def test_broken_json(tmp_path):
    p = tmp_path / "state.json"
    p.write_text("{nope")
    s, hint = load_state(p)
    assert s == GardenState() and hint == "state was unreadable; started fresh"
    assert not p.exists() and (tmp_path / "state.json.broken").read_text() == "{nope"


def test_not_a_dict_and_future_version(tmp_path):
    for text in ("[1]", json.dumps({"version": 2, "commits": 5})):
        p = tmp_path / "state.json"
        p.write_text(text)
        s, hint = load_state(p)
        assert s == GardenState() and hint
        assert (tmp_path / "state.json.broken").exists()


def test_bad_bytes(tmp_path):
    p = tmp_path / "state.json"
    p.write_bytes(b"\xff\xfe\x00")
    s, hint = load_state(p)
    assert s == GardenState() and hint


def test_seen_trimmed_and_days_trimmed():
    hashes = ["%07x" % i for i in range(MAX_SEEN + 20)]
    days = {date.fromordinal(738000 + i).isoformat(): 1 for i in range(MAX_DAYS + 10)}
    s, _ = state_from_dict({"seen_hashes": hashes, "day_counts": days})
    assert s.seen_hashes == hashes[-MAX_SEEN:]
    assert len(s.day_counts) == MAX_DAYS and max(s.day_counts) == max(days)


def test_wilt_clamped():
    assert state_from_dict({"wilt": 7})[0].wilt == 1.0
    assert state_from_dict({"wilt": -3})[0].wilt == 0.0
    assert state_from_dict({"wilt": "x"})[0].wilt == 0.0


def test_bad_single_fields_default():
    s, _ = state_from_dict({"plant": 3, "commits": "x", "last_day_evaluated": "nope",
                            "day_counts": {"bad": 1, "2026-01-01": "x"}, "seen_hashes": "abc",
                            "log": [1], "ui": {"scale": "big", "positions": {"a": [1]}}})
    assert s == GardenState()
