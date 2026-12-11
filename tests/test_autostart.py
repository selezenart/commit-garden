import plistlib
from pathlib import Path

from commit_garden import autostart

CMD = ["/opt/my tools/bin/commit-garden"]


def test_plist_valid():
    d = plistlib.loads(autostart.macos_plist(CMD).encode("utf-8"))
    assert d["Label"] == "com.useless-friends.commit-garden"
    assert d["ProgramArguments"] == CMD
    assert d["RunAtLoad"] is True
    assert d["ProcessType"] == "Interactive"


def test_desktop_exec_quoted():
    text = autostart.linux_desktop(CMD)
    assert text.startswith("[Desktop Entry]")
    assert "Type=Application" in text
    assert 'Exec="/opt/my tools/bin/commit-garden"' in text
    assert "X-GNOME-Autostart-enabled=true" in text


def test_desktop_exec_escapes():
    text = autostart.linux_desktop(['/a b/py"x', "-m", "commit_garden"])
    assert 'Exec="/a b/py\\"x" -m commit_garden' in text


def test_bat_content():
    text = autostart.windows_cmd([r"C:\Program Files\Py\pythonw.exe", "-m", "commit_garden"])
    lines = text.splitlines()
    assert lines[0] == "@echo off"
    assert lines[1] == 'start "" "C:\\Program Files\\Py\\pythonw.exe" -m commit_garden'


def test_launch_command_which(monkeypatch):
    monkeypatch.setattr(autostart.shutil, "which", lambda n: "/x/commit-garden")
    assert autostart.launch_command() == ["/x/commit-garden"]


def test_launch_command_fallback(monkeypatch):
    monkeypatch.setattr(autostart.shutil, "which", lambda n: None)
    cmd = autostart.launch_command()
    assert cmd[-2:] == ["-m", "commit_garden"]


def test_autostart_file_per_platform(tmp_path):
    home = tmp_path
    assert autostart.autostart_file("darwin", {}, home) == (
        home / "Library" / "LaunchAgents" / "com.useless-friends.commit-garden.plist")
    assert autostart.autostart_file("linux", {}, home) == (
        home / ".config" / "autostart" / "commit-garden.desktop")
    assert autostart.autostart_file("linux", {"XDG_CONFIG_HOME": str(home / "xc")}, home) == (
        home / "xc" / "autostart" / "commit-garden.desktop")
    assert autostart.autostart_file("win32", {"APPDATA": str(home / "ap")}, home) == (
        home / "ap" / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        / "commit-garden.bat")
    assert autostart.autostart_file("win32", {}, home).name == "commit-garden.bat"


def test_install_uninstall_each_platform(tmp_path, monkeypatch):
    monkeypatch.setattr(autostart, "launch_command", lambda: CMD)
    for plat in ("darwin", "linux", "win32"):
        home = tmp_path / plat
        env = {"APPDATA": str(home / "ap")}
        p = autostart.install(plat, env, home)
        assert p.exists() and home in p.parents
        assert autostart.uninstall(plat, env, home) is True
        assert not p.exists()
        assert autostart.uninstall(plat, env, home) is False
