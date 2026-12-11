"""Config, state, events and autostart locations per OS."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Mapping, Optional

APP = "commit-garden"


def _home(home: Optional[Path]) -> Path:
    return Path(home) if home is not None else Path.home()


def _env_dir(env: Mapping[str, str], key: str) -> Optional[Path]:
    value = env.get(key, "")
    return Path(value) if value else None


def config_dir(env: Mapping[str, str] = os.environ, platform: str = sys.platform,
               home: Optional[Path] = None) -> Path:
    override = _env_dir(env, "COMMIT_GARDEN_HOME")
    if override is not None:
        return override
    h = _home(home)
    if platform == "win32":
        return (_env_dir(env, "APPDATA") or h / "AppData" / "Roaming") / APP
    return (_env_dir(env, "XDG_CONFIG_HOME") or h / ".config") / APP


def state_dir(env: Mapping[str, str] = os.environ, platform: str = sys.platform,
              home: Optional[Path] = None) -> Path:
    override = _env_dir(env, "COMMIT_GARDEN_HOME")
    if override is not None:
        return override
    h = _home(home)
    if platform == "win32":
        return (_env_dir(env, "LOCALAPPDATA") or h / "AppData" / "Local") / APP
    return (_env_dir(env, "XDG_STATE_HOME") or h / ".local" / "state") / APP


def config_path(env: Mapping[str, str] = os.environ, platform: str = sys.platform,
                home: Optional[Path] = None) -> Path:
    return config_dir(env, platform, home) / "config.toml"


def state_path(env: Mapping[str, str] = os.environ, platform: str = sys.platform,
               home: Optional[Path] = None) -> Path:
    return state_dir(env, platform, home) / "state.json"


def default_events_path(env: Mapping[str, str] = os.environ,
                        home: Optional[Path] = None) -> Path:
    """Contract path of prompt-goblin's event log (same on every OS)."""
    override = _env_dir(env, "USELESS_FRIENDS_EVENTS")
    if override is not None:
        return override
    base = _env_dir(env, "XDG_DATA_HOME") or _home(home) / ".local" / "share"
    return base / "useless-friends" / "events.jsonl"
