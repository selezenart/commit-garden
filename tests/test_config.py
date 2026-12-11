from __future__ import annotations

from pathlib import Path

from commit_garden.config import (Config, default_config_text, ensure_config_file,
                                  expand_repos, load_config, resolve_events_path)


def write(tmp_path, text):
    p = tmp_path / "config.toml"
    p.write_text(text, encoding="utf-8")
    return p


def test_missing_file(tmp_path):
    assert load_config(tmp_path / "nope.toml") == (Config(), [])


def test_broken_toml(tmp_path):
    cfg, hints = load_config(write(tmp_path, 'plant = "fern"\nscale = = 3\n'))
    assert cfg == Config()
    assert len(hints) == 1 and "config.toml has an error (line 2)" in hints[0]


def test_valid_values(tmp_path):
    cfg, hints = load_config(write(tmp_path, 'plant = "fern"\nscale = 6\nwilt_per_day = 1\n'
                                   'always_on_top = false\nrepos = ["~/a"]\nunknown = 1\n'
                                   'author_email = "a@b.c"\nsolid_background = true\nevents_path = "/e"\n'))
    assert hints == []
    assert cfg == Config(plant="fern", scale=6, always_on_top=False, events_path="/e",
                         repos=["~/a"], author_email="a@b.c", wilt_per_day=1.0,
                         solid_background=True)


def test_wrong_typed_and_bad_values(tmp_path):
    text = ('plant = "tulip"\nscale = 5\nalways_on_top = "yes"\nrepos = "x"\n'
            'wilt_per_day = 2\nauthor_email = 3\nsolid_background = 1\nevents_path = 1\n')
    cfg, hints = load_config(write(tmp_path, text))
    assert cfg == Config()
    assert len(hints) == 8
    for key in ("plant", "scale", "always_on_top", "repos", "wilt_per_day"):
        assert any("'%s'" % key in h for h in hints)


def test_bool_not_int_scale(tmp_path):
    cfg, hints = load_config(write(tmp_path, "scale = true\n"))
    assert cfg.scale == 4 and len(hints) == 1


def test_one_bad_key_keeps_others(tmp_path):
    cfg, hints = load_config(write(tmp_path, 'plant = "cactus"\nscale = 9\n'))
    assert cfg.plant == "cactus" and cfg.scale == 4 and len(hints) == 1


def test_default_text_parses_to_defaults(tmp_path):
    cfg, hints = load_config(write(tmp_path, default_config_text()))
    assert cfg == Config() and hints == []


def test_ensure_never_overwrites(tmp_path):
    p = tmp_path / "sub" / "config.toml"
    assert ensure_config_file(p) == p
    assert p.read_text(encoding="utf-8") == default_config_text()
    p.write_text("plant = 'fern'\n")
    ensure_config_file(p)
    assert p.read_text() == "plant = 'fern'\n"


def test_resolve_events_path():
    assert resolve_events_path(Config(events_path="/x/e.jsonl"), {}) == Path("/x/e.jsonl")
    assert resolve_events_path(Config(), {"USELESS_FRIENDS_EVENTS": "/y"}) == Path("/y")
    assert resolve_events_path(Config(events_path="~/e"), {}) == Path.home() / "e"


def test_expand_repos_dedupes_in_order():
    got = expand_repos(Config(repos=["~/a", "/b", "~/a", "/b/"]))
    assert got == [Path.home() / "a", Path("/b")]
