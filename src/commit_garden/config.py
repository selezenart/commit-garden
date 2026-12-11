"""Tolerant config loading (TOML) and the commented default file."""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List, Mapping, Tuple

from .core import PLANTS, SCALES
from .paths import default_events_path

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib


@dataclass
class Config:
    plant: str = "sprout"
    scale: int = 4
    always_on_top: bool = True
    events_path: str = ""  # "" = default_events_path()
    repos: List[str] = field(default_factory=list)
    author_email: str = ""  # "" = git config user.email
    wilt_per_day: float = 0.25
    solid_background: bool = False  # no compositor -> solid pot-coloured square


def _line_of(err: Exception) -> int:
    line = getattr(err, "lineno", None)
    if isinstance(line, int):
        return line
    m = re.search(r"line (\d+)", str(err))
    return int(m.group(1)) if m else 0


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def load_config(path: Path) -> Tuple[Config, List[str]]:
    cfg = Config()
    hints: List[str] = []
    try:
        raw = Path(path).read_bytes()
    except FileNotFoundError:
        return cfg, hints
    except OSError:
        return cfg, ["config.toml could not be read; using defaults"]
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as err:
        return Config(), ["config.toml has an error (line %d); using defaults" % _line_of(err)]

    def bad(key: str) -> None:
        hints.append("config.toml: '%s' is invalid; using the default" % key)

    for key in ("plant", "scale", "always_on_top", "events_path", "repos",
                "author_email", "wilt_per_day", "solid_background"):
        if key not in data:
            continue
        v = data[key]
        if key == "plant":
            ok = isinstance(v, str) and v in PLANTS
        elif key == "scale":
            ok = isinstance(v, int) and not isinstance(v, bool) and v in SCALES
        elif key in ("always_on_top", "solid_background"):
            ok = isinstance(v, bool)
        elif key in ("events_path", "author_email"):
            ok = isinstance(v, str)
        elif key == "repos":
            ok = isinstance(v, list) and all(isinstance(x, str) for x in v)
        else:  # wilt_per_day
            ok = _is_num(v) and 0 <= v <= 1
        if not ok:
            bad(key)
            continue
        setattr(cfg, key, float(v) if key == "wilt_per_day" else (list(v) if key == "repos" else v))
    return cfg, hints


def default_config_text() -> str:
    return """\
# commit-garden config. Edit and restart the app.
# Menu choices (plant, size, always on top) are stored in the app's state file and
# win over the values here; this file only gives the first-run defaults.

# One of: "sprout", "cactus", "sunflower", "fern"
plant = "sprout"

# Pixel scale of the 48x48 plant: 2, 3, 4 or 6
scale = 4

# Keep the plant above other windows
always_on_top = true

# Path to prompt-goblin's event log ("" = default location)
events_path = ""

# Git repos to scan for your commits, e.g. ["~/code/libft", "~/code/minishell"]
repos = []

# Only count commits by this author ("" = git config user.email)
author_email = ""

# How much the plant wilts per day without a commit (0 to 1)
wilt_per_day = 0.25

# No transparent windows on your desktop? Draw a solid square behind the plant
solid_background = false
"""


def ensure_config_file(path: Path) -> Path:
    path = Path(path)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(default_config_text(), encoding="utf-8")
    return path


def resolve_events_path(cfg: Config, env: Mapping[str, str] = os.environ) -> Path:
    if cfg.events_path:
        return Path(cfg.events_path).expanduser()
    return default_events_path(env)


def expand_repos(cfg: Config) -> List[Path]:
    out: List[Path] = []
    for r in cfg.repos:
        p = Path(r).expanduser()
        if p not in out:
            out.append(p)
    return out
