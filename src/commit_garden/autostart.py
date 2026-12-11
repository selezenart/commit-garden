"""Start commit-garden at login: one small file per OS, no extra dependencies."""
from __future__ import annotations

import os
import plistlib
import shutil
import sys
from pathlib import Path
from typing import List, Mapping, Optional

LABEL = "com.useless-friends.commit-garden"


def launch_command() -> List[str]:
    found = shutil.which("commit-garden")
    if found:
        return [found]
    exe = sys.executable
    if sys.platform == "win32" and exe.lower().endswith("python.exe"):
        exe = exe[:-len("python.exe")] + "pythonw.exe"
    return [exe, "-m", "commit_garden"]


def macos_plist(cmd: List[str]) -> str:
    data = {"Label": LABEL, "ProgramArguments": list(cmd), "RunAtLoad": True,
            "ProcessType": "Interactive"}
    return plistlib.dumps(data).decode("utf-8")


def _desktop_arg(arg: str) -> str:
    """Quote one Exec argument per the Desktop Entry spec."""
    if not any(c in arg for c in ' \t\n"\'\\><~|&;$*?#()`%'):
        return arg
    esc = arg.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$")
    return '"%s"' % esc.replace("%", "%%")


def linux_desktop(cmd: List[str]) -> str:
    exec_line = " ".join(_desktop_arg(a) for a in cmd)
    return ("[Desktop Entry]\nType=Application\nName=commit-garden\n"
            "Comment=A pixel plant that grows with your commits\n"
            "Exec=%s\nX-GNOME-Autostart-enabled=true\nTerminal=false\n" % exec_line)


def windows_cmd(cmd: List[str]) -> str:
    return '@echo off\r\nstart "" %s\r\n' % " ".join('"%s"' % a if " " in a else a for a in cmd)


def autostart_file(platform: str, env: Mapping[str, str], home: Path) -> Path:
    home = Path(home)
    if platform == "darwin":
        return home / "Library" / "LaunchAgents" / (LABEL + ".plist")
    if platform == "win32":
        appdata = env.get("APPDATA")
        base = Path(appdata) if appdata else home / "AppData" / "Roaming"
        return (base / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
                / "commit-garden.bat")
    xdg = env.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else home / ".config"
    return base / "autostart" / "commit-garden.desktop"


def install(platform: str = sys.platform, env: Mapping[str, str] = os.environ,
            home: Optional[Path] = None) -> Path:
    path = autostart_file(platform, env, home if home is not None else Path.home())
    cmd = launch_command()
    if platform == "darwin":
        text = macos_plist(cmd)
    elif platform == "win32":
        text = windows_cmd(cmd)
    else:
        text = linux_desktop(cmd)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return path


def uninstall(platform: str = sys.platform, env: Mapping[str, str] = os.environ,
              home: Optional[Path] = None) -> bool:
    path = autostart_file(platform, env, home if home is not None else Path.home())
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    return True
