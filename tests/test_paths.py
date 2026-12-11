from __future__ import annotations

from pathlib import Path

from commit_garden import paths

H = Path("/h")


def test_cg_home_overrides_both():
    env = {"COMMIT_GARDEN_HOME": "/x", "XDG_CONFIG_HOME": "/c"}
    for plat in ("linux", "darwin", "win32"):
        assert paths.config_dir(env, plat, H) == Path("/x")
        assert paths.state_dir(env, plat, H) == Path("/x")
    assert paths.config_path(env, "linux", H) == Path("/x/config.toml")
    assert paths.state_path(env, "linux", H) == Path("/x/state.json")


def test_unix_defaults_and_xdg():
    for plat in ("linux", "darwin"):
        assert paths.config_dir({}, plat, H) == H / ".config" / "commit-garden"
        assert paths.state_dir({}, plat, H) == H / ".local/state/commit-garden"
        env = {"XDG_CONFIG_HOME": "/c", "XDG_STATE_HOME": "/s"}
        assert paths.config_dir(env, plat, H) == Path("/c/commit-garden")
        assert paths.state_dir(env, plat, H) == Path("/s/commit-garden")
        assert paths.config_dir({"XDG_CONFIG_HOME": ""}, plat, H) == H / ".config/commit-garden"


def test_windows():
    env = {"APPDATA": "C:/Roam", "LOCALAPPDATA": "C:/Loc"}
    assert paths.config_dir(env, "win32", H) == Path("C:/Roam/commit-garden")
    assert paths.state_dir(env, "win32", H) == Path("C:/Loc/commit-garden")
    assert paths.config_dir({}, "win32", H) == H / "AppData/Roaming/commit-garden"
    assert paths.state_dir({}, "win32", H) == H / "AppData/Local/commit-garden"


def test_events_path():
    assert paths.default_events_path({"USELESS_FRIENDS_EVENTS": "/e.jsonl"}, H) == Path("/e.jsonl")
    assert paths.default_events_path({}, H) == H / ".local/share/useless-friends/events.jsonl"
    assert paths.default_events_path({"XDG_DATA_HOME": "/d"}, H) == Path("/d/useless-friends/events.jsonl")
    assert paths.default_events_path({"USELESS_FRIENDS_EVENTS": ""}, H) == H / ".local/share/useless-friends/events.jsonl"


def test_isolation_fixture(isolated_env):
    import os
    assert str(isolated_env) in os.environ["COMMIT_GARDEN_HOME"]
    assert str(isolated_env) in str(paths.config_path())
