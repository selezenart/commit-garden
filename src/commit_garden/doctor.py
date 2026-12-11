"""`commit-garden doctor`: a read-only report that helps when something does not show up."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Callable, List, Mapping, TextIO

from . import __version__
from .config import expand_repos, load_config, resolve_events_path
from .paths import config_path, state_path

WSL_ROOTS = ("\\\\wsl.localhost\\", "\\\\wsl$\\")
EVENTS_REL = ".local\\share\\useless-friends\\events.jsonl"


def detect_session(env: Mapping[str, str], platform_name: str = "") -> str:
    """One of "wayland", "x11", "macos", "windows", "unknown"."""
    plat = platform_name or sys.platform
    if plat == "darwin":
        return "macos"
    if plat in ("win32", "cygwin"):
        return "windows"
    kind = env.get("XDG_SESSION_TYPE", "").lower()
    if env.get("WAYLAND_DISPLAY") or kind == "wayland":
        return "wayland"
    if kind == "x11" or env.get("DISPLAY"):
        return "x11"
    return "unknown"


def wsl_distros(listdir: Callable[[str], List[str]] = os.listdir) -> List[str]:
    for root in WSL_ROOTS:
        try:
            names = list(listdir(root))
        except OSError:
            continue
        if names:
            return names
    return []


def wsl_event_candidates(distro: str, listdir: Callable[[str], List[str]] = os.listdir,
                         exists: Callable[[str], bool] = os.path.exists) -> List[str]:
    """Event log paths that exist inside one WSL distro (one per Linux user)."""
    base = "\\\\wsl$\\%s\\home" % distro
    try:
        users = list(listdir(base))
    except OSError:
        return []
    out = []
    for user in users:
        p = "%s\\%s\\%s" % (base, user, EVENTS_REL)
        if exists(p):
            out.append(p)
    return out


def _git(run, args: List[str]):
    try:
        return run(["git"] + args, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None


def _state_hint(path: Path) -> str:
    """Read-only check (load_state would move a broken file aside)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return "not created yet (ok)"
    except (OSError, ValueError):
        return "unreadable; the app will start fresh"
    return "ok" if isinstance(data, dict) else "unreadable; the app will start fresh"


def _qt_version() -> str:
    try:
        import PySide6
        return PySide6.__version__
    except Exception:  # noqa: BLE001 - report, never fail
        return "not installed"


def report_lines(env: Mapping[str, str] = os.environ, platform: str = sys.platform,
                 run=subprocess.run, listdir=os.listdir, exists=os.path.exists) -> List[str]:
    lines = ["commit-garden %s" % __version__,
             "Python: %s" % sys.version.split()[0],
             "Qt (PySide6): %s" % _qt_version()]
    session = detect_session(env, platform)
    lines.append("Platform: %s, session: %s" % (platform, session))
    if session == "wayland":
        lines.append("Wayland: always-on-top and window positioning may not work. "
                     "Try QT_QPA_PLATFORM=xcb commit-garden (XWayland).")

    cpath = config_path(env, platform)
    cfg, hints = load_config(cpath)
    events = resolve_events_path(cfg, env)
    lines.append("Events: %s (%s)" % (events, "found" if exists(str(events)) else "not found"))
    lines.append("Config: %s - %s" % (cpath, "; ".join(hints) if hints else "ok"))
    spath = state_path(env, platform)
    lines.append("State: %s - %s" % (spath, _state_hint(spath)))

    repos = expand_repos(cfg)
    if not repos:
        lines.append("Repos: none configured")
    for r in repos:
        if not exists(str(r)):
            status = "missing"
        elif exists(str(Path(r) / ".git")):
            status = "git repo"
        else:
            status = "exists, but not a git repo"
        lines.append("Repo: %s - %s" % (r, status))

    ver = _git(run, ["--version"])
    if ver is None or ver.returncode != 0:
        lines.append("git: not found on PATH (git scan is off)")
    else:
        lines.append("git: %s" % (ver.stdout.strip() or "found"))
    email = cfg.author_email
    if not email and ver is not None and ver.returncode == 0:
        res = _git(run, ["config", "--get", "user.email"])
        email = res.stdout.strip() if res is not None and res.returncode == 0 else ""
    lines.append("Author email: %s" % (email or "not set"))

    if session == "windows":
        distros = wsl_distros(listdir)
        if not distros:
            lines.append("WSL: no distros found")
        for d in distros:
            for cand in wsl_event_candidates(d, listdir, exists):
                lines.append("WSL %s: events found, add to config.toml:" % d)
                lines.append("events_path = '%s'" % cand)
    return lines


def main(out: TextIO = sys.stdout) -> int:
    for line in report_lines():
        out.write(line + "\n")
    return 0
