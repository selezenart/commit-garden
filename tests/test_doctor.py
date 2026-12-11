import io
import subprocess

from commit_garden import doctor


def test_detect_session():
    d = doctor.detect_session
    assert d({"WAYLAND_DISPLAY": "wayland-0"}, "linux") == "wayland"
    assert d({"XDG_SESSION_TYPE": "wayland"}, "linux") == "wayland"
    assert d({"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}, "linux") == "x11"
    assert d({"DISPLAY": ":0"}, "linux") == "x11"
    assert d({}, "linux") == "unknown"
    assert d({"WAYLAND_DISPLAY": "w"}, "darwin") == "macos"
    assert d({}, "win32") == "windows"


def test_wsl_distros_tries_both():
    calls = []

    def fake(p):
        calls.append(p)
        if "wsl.localhost" in p:
            raise OSError
        return ["Ubuntu", "docker-desktop"]

    assert doctor.wsl_distros(fake) == ["Ubuntu", "docker-desktop"]
    assert len(calls) == 2
    assert doctor.wsl_distros(lambda p: (_ for _ in ()).throw(OSError())) == []


def test_wsl_event_candidates():
    def fake_listdir(p):
        if p.endswith("home"):
            return ["bob", "carol"]
        raise OSError

    def fake_exists(p):
        return "bob" in p

    got = doctor.wsl_event_candidates("Ubuntu", fake_listdir, fake_exists)
    assert len(got) == 1
    assert got[0].startswith("\\\\wsl$\\Ubuntu\\home\\bob")
    assert got[0].endswith("events.jsonl")


def _run_factory(email="dev-at-example", git=True):
    def run(cmd, **kw):
        if not git:
            raise FileNotFoundError("git")
        if "config" in cmd:
            if email is None:
                return subprocess.CompletedProcess(cmd, 1, "", "")
            return subprocess.CompletedProcess(cmd, 0, email + "\n", "")
        return subprocess.CompletedProcess(cmd, 0, "git version 2.40\n", "")
    return run


def test_report_basic(tmp_path):
    env = {"COMMIT_GARDEN_HOME": str(tmp_path), "XDG_SESSION_TYPE": "wayland"}
    text = "\n".join(doctor.report_lines(env, "linux", _run_factory(), lambda p: [],
                                         lambda p: False))
    assert "commit-garden" in text and "Python" in text
    assert "wayland" in text.lower() and "QT_QPA_PLATFORM=xcb" in text
    assert "dev-at-example" in text
    assert "events" in text.lower()


def test_report_git_missing_author_unset_broken_config(tmp_path):
    (tmp_path / "config.toml").write_text("scale = [", encoding="utf-8")
    env = {"COMMIT_GARDEN_HOME": str(tmp_path)}
    text = "\n".join(doctor.report_lines(env, "linux", _run_factory(git=False)))
    assert "git: not found" in text
    assert "config.toml has an error" in text
    text2 = "\n".join(doctor.report_lines(env, "linux", _run_factory(email=None)))
    assert "not set" in text2


def test_report_repos(tmp_path):
    repo = tmp_path / "r"
    (repo / ".git").mkdir(parents=True)
    (tmp_path / "config.toml").write_text(
        'repos = ["%s", "%s"]\n' % (repo.as_posix(), (tmp_path / "nope").as_posix()),
        encoding="utf-8")
    env = {"COMMIT_GARDEN_HOME": str(tmp_path)}
    text = "\n".join(doctor.report_lines(env, "linux", _run_factory()))
    assert "git repo" in text and "missing" in text


def test_report_windows_wsl(tmp_path):
    env = {"COMMIT_GARDEN_HOME": str(tmp_path)}

    def ld(p):
        if p.endswith("home"):
            return ["bob"]
        return ["Ubuntu"]

    lines = doctor.report_lines(env, "win32", _run_factory(), ld, lambda p: "bob" in p)
    text = "\n".join(lines)
    assert "Ubuntu" in text
    assert "events_path = '\\\\wsl$\\Ubuntu\\home\\bob" in text


def test_main_returns_zero(tmp_path, monkeypatch):
    monkeypatch.setattr(doctor, "report_lines", lambda *a, **k: ["a", "b"])
    out = io.StringIO()
    assert doctor.main(out) == 0
    assert out.getvalue() == "a\nb\n"
