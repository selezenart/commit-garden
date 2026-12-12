#!/usr/bin/env python3
"""Zip the runtime files of web/ for itch.io: dist/commit-garden-web.zip.

Usage: python3 _tools/build_itch_zip.py [--out PATH]
Includes index.html, style.css and js/**/*.js only. Deterministic output. Fails if an included
file holds a URL other than the GitHub repo, a /Users/ or /home/ path, or an email-like string.
Standard library only.
"""
import argparse
import re
import sys
import zipfile
from pathlib import Path
from typing import List

REPO_URL = "https://github.com/selezenart/commit-garden"
FORBIDDEN = [
    ("URL", re.compile(r"https?://")),
    ("local path", re.compile(r"/Users/|/home/")),
    ("email-like string", re.compile(r"@[A-Za-z0-9-]+\.[A-Za-z]")),
]
DATE_TIME = (1980, 1, 1, 0, 0, 0)


def _files(web_dir: Path) -> List[Path]:
    """Runtime files, sorted by their zip name."""
    found = [web_dir / "index.html", web_dir / "style.css"]
    for p in found:
        if not p.is_file():
            raise ValueError("%s is missing" % p.name)
    js = web_dir / "js"
    if js.is_dir():
        found += [p for p in js.rglob("*.js") if p.is_file()]
    found = [p for p in found if not any(part.startswith(".") for part in p.relative_to(web_dir).parts)]
    return sorted(found, key=lambda p: p.relative_to(web_dir).as_posix())


def _check(rel: str, data: bytes) -> None:
    text = data.decode("utf-8", errors="replace")
    for n, line in enumerate(text.splitlines(), 1):
        line = line.replace(REPO_URL, "")
        for what, rx in FORBIDDEN:
            if rx.search(line):
                raise ValueError("%s line %d: forbidden %s" % (rel, n, what))


def build_zip(web_dir: Path, out: Path) -> List[str]:
    """Write the zip to `out`; return the entry names. Raises ValueError on a forbidden string."""
    web_dir = Path(web_dir)
    entries = []
    for p in _files(web_dir):
        rel = p.relative_to(web_dir).as_posix()
        data = p.read_bytes()
        _check(rel, data)
        entries.append((rel, data))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(str(out), "w", zipfile.ZIP_DEFLATED) as z:
        for rel, data in entries:
            info = zipfile.ZipInfo(rel, DATE_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.create_system = 3
            z.writestr(info, data)
    return [rel for rel, _ in entries]


def main(argv=None) -> int:
    root = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(root / "dist" / "commit-garden-web.zip"))
    ap.add_argument("--web", default=str(root / "web"), help="web directory (default: web/)")
    args = ap.parse_args(argv)
    try:
        names = build_zip(Path(args.web), Path(args.out))
    except ValueError as e:
        print("error: %s" % e, file=sys.stderr)
        return 1
    out = Path(args.out)
    print("%s  %d files  %d bytes" % (out, len(names), out.stat().st_size))
    return 0


if __name__ == "__main__":
    sys.exit(main())
