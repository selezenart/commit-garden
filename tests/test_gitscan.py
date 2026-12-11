import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from commit_garden.sources import gitscan
from commit_garden.sources.gitscan import (
    GIT_FORMAT, ScanResult, first_since, git_log_args, parse_log, resolve_author, scan,
)

H1 = "a" * 40
H2 = "b" * 40


def test_git_log_args_exact():
    assert git_log_args(Path("/x/r"), 100, "me@x.io") == [
        "git", "-C", str(Path("/x/r")), "log", "--since=@100", "--author=me@x.io",
        "--format=" + GIT_FORMAT]
    assert GIT_FORMAT == "%H%x00%ct%x00%s"


def test_parse_log_unicode_spaces():
    ct = int(datetime(2024, 5, 6, 12, 0).timestamp())
    out = "%s\x00%d\x00fix: Umlaut ä and  spaces ☃\n%s\x00%d\x00second\n" % (H1, ct, H2, ct)
    ev = parse_log(out, "repo")
    assert [e.hash for e in ev] == [H1, H2]
    assert ev[0].message == "fix: Umlaut ä and  spaces ☃"
    assert ev[0].day == datetime.fromtimestamp(ct).date()
    assert ev[0].repo == "repo" and ev[0].source == "git"


def test_parse_log_empty_and_bad_lines():
    assert parse_log("", "r") == []
    assert parse_log("\n\n", "r") == []
    bad = "\n".join([
        "nofields", "%s\x00123" % H1, "short\x00123\tmsg".replace("\t", "\x00"),
        "%s\x00abc\x00msg" % H1, "%s\x00100\x00ok" % ("G" * 40), "%s\x00100\x00good" % H2,
    ])
    ev = parse_log(bad, "r")
    assert [e.message for e in ev] == ["good"]


def test_parse_log_subject_with_nul_kept():
    ev = parse_log("%s\x00100\x00a\x00b" % H1, "r")
    assert len(ev) == 1


def fake(returncode=0, stdout=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr="")


def test_resolve_author():
    calls = []

    def run(args, **kw):
        calls.append(args)
        return fake(0, "git@x.io\n")

    assert resolve_author(" cfg@x.io ", run) == "cfg@x.io"
    assert calls == []
    assert resolve_author("", run) == "git@x.io"
    assert calls == [["git", "config", "--get", "user.email"]]
    assert resolve_author("", lambda a, **k: fake(1, "")) is None
    assert resolve_author("", lambda a, **k: fake(0, "\n")) is None

    def boom(a, **k):
        raise FileNotFoundError()

    assert resolve_author("", boom) is None

    def slow(a, **k):
        raise subprocess.TimeoutExpired(a, 1)

    assert resolve_author("", slow) is None


def test_first_since_local_midnight():
    now = datetime(2024, 5, 6, 15, 30, 12)
    assert first_since(now) == int(datetime(2024, 5, 6, 0, 0).timestamp())


def test_scan_cases(tmp_path):
    ok = tmp_path / "ok"; ok.mkdir()
    bad = tmp_path / "bad"; bad.mkdir()
    nogit = tmp_path / "nogit"; nogit.mkdir()
    slow = tmp_path / "slow"; slow.mkdir()
    missing = tmp_path / "missing"
    calls = []

    def run(args, **kw):
        calls.append((args, kw))
        repo = Path(args[2]).name
        if repo == "ok":
            return fake(0, "%s\x00100\x00hi\n" % H1)
        if repo == "bad":
            return SimpleNamespace(returncode=128, stdout="", stderr="fatal: not a git repository\n")
        if repo == "nogit":
            raise FileNotFoundError()
        raise subprocess.TimeoutExpired(args, 15)

    res = scan([ok, bad, nogit, slow, missing], 50, "me", 999, run=run)
    assert isinstance(res, ScanResult)
    assert [c.hash for c in res.commits] == [H1]
    assert res.commits[0].repo == "ok"
    assert len(res.errors) == 4
    assert res.finished_ts == 999
    assert len(calls) == 4  # missing repo never run
    args, kw = calls[0]
    assert args == git_log_args(ok, 50, "me")
    assert kw["capture_output"] is True and kw["text"] is True
    assert kw["encoding"] == "utf-8" and kw["errors"] == "replace"
    assert kw["timeout"] == 15.0 and kw["check"] is False
    # only log is ever called
    assert all(c[0][3] == "log" for c in calls)


def test_scan_empty():
    res = scan([], 0, "me", 5, run=lambda *a, **k: 1 / 0)
    assert res.commits == [] and res.errors == [] and res.finished_ts == 5


@pytest.mark.skipif(shutil.which("git") is None, reason="git missing")
def test_integration_real_repo(tmp_path):
    repo = tmp_path / "my repo"
    repo.mkdir()
    env = {"GIT_CONFIG_GLOBAL": str(tmp_path / "none"), "GIT_CONFIG_NOSYSTEM": "1",
           "PATH": __import__("os").environ["PATH"], "HOME": str(tmp_path)}
    ident = ["-c", "user.email=me@x.io", "-c", "user.name=Me"]
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
    subprocess.run(["git", "-C", str(repo)] + ident + ["commit", "-q", "--allow-empty", "-m",
                   "hello ä world"], check=True, env=env)
    since = first_since(datetime.now()) - 86400
    res = scan([repo], since, "me@x.io", 1)
    assert res.errors == []
    assert len(res.commits) == 1
    assert res.commits[0].message == "hello ä world"
    assert res.commits[0].repo == "my repo"
    assert scan([repo], since, "other@x.io", 1).commits == []
