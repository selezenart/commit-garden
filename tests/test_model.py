from dataclasses import replace
from datetime import date, timedelta

import pytest

from commit_garden import model
from commit_garden.core import MAX_SEEN, CommitEvent, GardenState, LogCursor, UiState

D = date(2026, 12, 10)


def ev(h, day=D, msg="m", repo="r"):
    return CommitEvent(hash=h, day=day, message=msg, repo=repo, source="events")


@pytest.mark.parametrize("c,h", [(0, 5), (1, 6), (2, 7), (7, 14), (17, 28), (18, 30), (100, 30)])
def test_stem_height(c, h):
    assert model.stem_height(c) == h


def test_leaf_flower_caps():
    assert model.leaf_count(0) == 0 and model.leaf_count(5) == 5 and model.leaf_count(50) == 14
    assert [model.flower_count(c) for c in (0, 4, 5, 10, 24, 25, 99)] == [0, 0, 1, 2, 4, 5, 5]


@pytest.mark.parametrize("w,word", [
    (0.0, "thriving"), (0.24, "thriving"), (0.25, "a little thirsty"), (0.49, "a little thirsty"),
    (0.5, "droopy and sad"), (0.74, "droopy and sad"), (0.75, "crispy. please commit."),
    (1.0, "crispy. please commit."),
])
def test_health_word(w, word):
    assert model.health_word(w) == word


def test_same_commit():
    assert model.same_commit("3f2a9c1", "3F2A9C1abcdef")
    assert model.same_commit("3f2a9c1abcdef", "3f2a9c1")
    assert not model.same_commit("3f2a9c1", "3f2a9c2")
    assert not model.same_commit("3f2a9", "3f2a9c1")  # too short
    assert not model.same_commit("3f2a9c1", "")


def test_is_seen():
    assert model.is_seen("3f2a9c1abc", ["aaaaaaa", "3f2a9c1"])
    assert not model.is_seen("bbbbbbb", ["aaaaaaa"])


def test_apply_commit_counts():
    s = GardenState(wilt=0.8)
    s2, counted = model.apply_commit(s, ev("3f2a9c1", msg="fix", repo="libft"))
    assert counted and s2.commits == 1 and s2.wilt == pytest.approx(0.3)
    assert s2.day_counts == {"2026-12-10": 1}
    assert s2.seen_hashes == ["3f2a9c1"]
    assert (s2.last_message, s2.last_repo) == ("fix", "libft")
    assert s == GardenState(wilt=0.8)  # not mutated
    assert s.seen_hashes == [] and s.day_counts == {}


def test_wilt_floor():
    s, _ = model.apply_commit(GardenState(wilt=0.2), ev("aaaaaaa"))
    assert s.wilt == 0.0


def test_dedupe_short_then_full_and_back():
    s, _ = model.apply_commit(GardenState(), ev("3f2a9c1"))
    s2, counted = model.apply_commit(s, ev("3f2a9c1" + "0" * 33))
    assert not counted and s2.commits == 1
    assert s2.seen_hashes == ["3f2a9c1" + "0" * 33]  # longer replaces shorter
    s3, counted = model.apply_commit(s2, ev("3f2a9c1"))
    assert not counted and s3.seen_hashes == s2.seen_hashes
    assert s.seen_hashes == ["3f2a9c1"]  # input untouched


@pytest.mark.parametrize("h", ["abc12", "abcdef", "", "zzzzzzzz", "abc12g4"])
def test_rejects_bad_hash(h):
    s = GardenState()
    s2, counted = model.apply_commit(s, ev(h))
    assert not counted and s2 == s


def test_seen_cap_drops_oldest():
    s = GardenState()
    for i in range(MAX_SEEN + 3):
        s, counted = model.apply_commit(s, ev("%07x" % (i + 1)))
        assert counted
    assert len(s.seen_hashes) == MAX_SEEN
    assert s.seen_hashes[0] == "%07x" % 4
    assert s.commits == MAX_SEEN + 3


def test_day_counts_trimmed():
    s = GardenState()
    for i in range(405):
        s, _ = model.apply_commit(s, ev("%07x" % (i + 1), day=date(2025, 1, 1) + timedelta(days=i)))
    assert len(s.day_counts) == 400
    assert "2025-01-01" not in s.day_counts and min(s.day_counts) == "2025-01-06"


def test_evaluate_first_run():
    s = model.evaluate_days(GardenState(), D, 0.25)
    assert s.last_day_evaluated == D - timedelta(days=1) and s.wilt == 0.0


def test_evaluate_one_missed_day():
    s = GardenState(last_day_evaluated=D - timedelta(days=2))
    s = model.evaluate_days(s, D, 0.25)
    assert s.wilt == 0.25 and s.last_day_evaluated == D - timedelta(days=1)


def test_evaluate_closed_three_days():
    s = GardenState(last_day_evaluated=date(2026, 12, 7), day_counts={"2026-12-08": 2})
    s = model.evaluate_days(s, date(2026, 12, 12), 0.25)
    assert s.wilt == 0.75 and s.last_day_evaluated == date(2026, 12, 11)


def test_evaluate_days_with_commits_not_counted():
    s = GardenState(last_day_evaluated=date(2026, 12, 7),
                    day_counts={"2026-12-09": 1, "2026-12-10": 3})
    s = model.evaluate_days(s, date(2026, 12, 12), 0.25)
    assert s.wilt == 0.5  # Dec 8 and Dec 11 missed


def test_evaluate_clamp_and_config_rate():
    s = GardenState(last_day_evaluated=date(2026, 11, 1))
    assert model.evaluate_days(s, D, 0.25).wilt == 1.0
    s = GardenState(last_day_evaluated=D - timedelta(days=3))
    assert model.evaluate_days(s, D, 0.1).wilt == pytest.approx(0.2)
    assert model.evaluate_days(s, D, 0.0).wilt == 0.0


def test_evaluate_no_float_drift():
    s = GardenState(last_day_evaluated=D - timedelta(days=11))
    s = GardenState(last_day_evaluated=D - timedelta(days=4))
    assert model.evaluate_days(s, D, 0.1).wilt == 0.3


def test_evaluate_clock_backwards_and_twice():
    s = GardenState(last_day_evaluated=D, wilt=0.4)
    assert model.evaluate_days(s, D - timedelta(days=5), 0.25) == s
    assert model.evaluate_days(s, D, 0.25) == s
    s2 = GardenState(last_day_evaluated=D - timedelta(days=3))
    once = model.evaluate_days(s2, D, 0.25)
    assert model.evaluate_days(once, D, 0.25) == once


def test_gap_day_commit_prevents_wilt():
    s = GardenState(last_day_evaluated=D - timedelta(days=3))
    for_gap = ev("abcdef0", day=D - timedelta(days=1))
    s, _ = model.apply_commit(s, for_gap)
    s = model.evaluate_days(s, D, 0.25)
    assert s.wilt == 0.25  # D-2 missed only


def test_commits_today_and_streak():
    s = GardenState(day_counts={"2026-12-10": 2, "2026-12-09": 1, "2026-12-08": 4, "2026-12-06": 1})
    assert model.commits_today(s, D) == 2
    assert model.commits_today(s, date(2026, 12, 11)) == 0
    assert model.streak(s, D) == 3  # ends today
    assert model.streak(s, date(2026, 12, 11)) == 3  # ends yesterday
    assert model.streak(s, date(2026, 12, 12)) == 0  # broken
    assert model.streak(GardenState(), D) == 0


def _grown():
    s = GardenState(plant="cactus", commits=12, wilt=0.5, last_day_evaluated=D,
                    day_counts={"2026-12-10": 3}, seen_hashes=["abcdef0"], last_message="x",
                    last_repo="y", last_scan_ts=5,
                    log=LogCursor("/p", 10, 3), ui=UiState(scale=3, hidden=True))
    return s


@pytest.mark.parametrize("fn", [
    lambda s, t: model.replant(s, t),
    lambda s, t: model.change_plant(s, "fern", t),
])
def test_reset(fn):
    s = _grown()
    before = replace(s)
    r = fn(s, D)
    assert s == before
    assert (r.commits, r.wilt, r.day_counts, r.last_message, r.last_repo) == (0, 0.0, {}, "", "")
    assert model.flower_count(r.commits) == 0
    assert model.commits_today(r, D) == 0 and model.streak(r, D) == 0
    assert r.last_day_evaluated == D - timedelta(days=1)
    assert r.seen_hashes == ["abcdef0"] and r.log == s.log and r.ui == s.ui and r.last_scan_ts == 5
    again, counted = model.apply_commit(r, ev("abcdef0" + "1" * 33))
    assert not counted


def test_plant_names():
    assert model.replant(_grown(), D).plant == "cactus"
    assert model.change_plant(_grown(), "fern", D).plant == "fern"
    s = _grown()
    assert model.change_plant(s, "rose", D) == s


def test_plant_view():
    assert model.plant_view(GardenState(plant="fern", commits=3, wilt=0.2), "sprout", 1) == \
        model.PlantView("fern", 3, 0.2, 1)
    assert model.plant_view(GardenState(), "cactus").plant == "cactus"
    assert model.plant_view(GardenState(plant="rose"), "cactus").plant == "sprout"
    assert model.plant_view(GardenState(), "nope").plant == "sprout"


def test_tooltip():
    s = GardenState(commits=2, wilt=0.3, day_counts={"2026-12-10": 1, "2026-12-09": 1},
                    last_message="fix leak", last_repo="libft")
    assert model.tooltip_text(s, D).split("\n") == [
        "1 commit today · streak 2 days", "a little thirsty", "last: fix leak (libft)"]
    s0 = GardenState()
    assert model.tooltip_text(s0, D).split("\n")[:2] == ["0 commits today · streak 0 days", "thriving"]
    assert "No commits found yet. Install prompt-goblin or add repos in config." not in model.tooltip_text(s0, D)
    t = model.tooltip_text(s0, D, hints=["config bad", "state bad"], no_sources=True)
    assert t.split("\n")[2:] == ["No commits found yet. Install prompt-goblin or add repos in config.",
                                "config bad", "state bad"]
    assert "No commits found" not in model.tooltip_text(replace(s0, commits=1), D, no_sources=True)
    long = model.tooltip_text(GardenState(last_message="a" * 100, last_repo="r"), D)
    assert "last: " + "a" * 59 + "… (r)" in long
    one = model.tooltip_text(GardenState(day_counts={"2026-12-10": 2}), D)
    assert one.startswith("2 commits today · streak 1 day\n")
