"""Read-only git scan: `git log` per repo (design 8). Never writes to a repo."""
from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional, Sequence

from ..core import CommitEvent, MIN_HASH

GIT_FORMAT = "%H%x00%ct%x00%s"
_HEX = frozenset("0123456789abcdef")


@dataclass
class ScanResult:
    commits: List[CommitEvent]
    errors: List[str]  # one short line per failing repo
    finished_ts: int


def git_log_args(repo: Path, since_ts: int, author: str) -> List[str]:
    return ["git", "-C", str(repo), "log", "--since=@%d" % since_ts,
            "--author=%s" % author, "--format=%s" % GIT_FORMAT]


def parse_log(output: str, repo_name: str) -> List[CommitEvent]:
    events = []  # type: List[CommitEvent]
    for line in output.split("\n"):
        parts = line.rstrip("\r").split("\x00", 2)
        if len(parts) != 3:
            continue
        h, ct, subject = parts
        h = h.strip().lower()
        if len(h) != 40 or not set(h) <= _HEX:
            continue
        try:
            day = datetime.fromtimestamp(int(ct)).date()  # local date
        except (ValueError, OverflowError, OSError):
            continue
        events.append(CommitEvent(hash=h, day=day, message=subject, repo=repo_name, source="git"))
    return events


def _extra() -> dict:
    if sys.platform == "win32":
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
    return {}


def resolve_author(cfg_email: str, run=subprocess.run) -> Optional[str]:
    """Config email wins; else `git config --get user.email`; failure -> None."""
    cfg = (cfg_email or "").strip()
    if cfg:
        return cfg
    try:
        p = run(["git", "config", "--get", "user.email"], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=15.0, check=False, **_extra())
    except (OSError, subprocess.SubprocessError):
        return None
    if p.returncode != 0:
        return None
    return (p.stdout or "").strip() or None


def first_since(now: datetime) -> int:
    """Start of today (local midnight) as epoch seconds."""
    return int(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp())


def scan(repos: Sequence[Path], since_ts: int, author: str, now_ts: int,
         run=subprocess.run, timeout: float = 15.0) -> ScanResult:
    commits = []  # type: List[CommitEvent]
    errors = []  # type: List[str]
    for repo in repos:
        repo = Path(repo)
        name = repo.name
        if not repo.is_dir():
            errors.append("%s: directory not found" % name)
            continue
        try:
            p = run(git_log_args(repo, since_ts, author), capture_output=True, text=True,
                    encoding="utf-8", errors="replace", timeout=timeout, check=False, **_extra())
        except FileNotFoundError:
            errors.append("%s: git not found" % name)
            continue
        except subprocess.TimeoutExpired:
            errors.append("%s: git timed out" % name)
            continue
        except OSError as e:
            errors.append("%s: %s" % (name, e.__class__.__name__))
            continue
        if p.returncode != 0:
            msg = ((p.stderr or "").strip().splitlines() or ["git failed"])[0][:120]
            errors.append("%s: %s" % (name, msg))
            continue
        commits.extend(parse_log(p.stdout or "", name))
    return ScanResult(commits=commits, errors=errors, finished_ts=now_ts)
