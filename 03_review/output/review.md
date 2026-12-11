# Review - release polish round 2 (fixes for round 1)

Verdict: **CHANGES NEEDED** (1 blocker, 0 should-fix, 0 nits)

Scope: `git diff 27028a2 e9c4f92` (branch `polish/release-prep`), plus the fix-round sections of
`02_build/output/T13.md` and `T14.md`. I ignored the uncommitted `web/` and `design-web.md` files
(another task).

## What I checked
- Offscreen pytest, run once (`QT_QPA_PLATFORM=offscreen`, home/XDG/events env pointed at scratch):
  **325 passed, exit 0**. I started no Qt process on the real display.
- Windows emulation: I can't run Windows here, so I added a scratch-only pytest plugin (not in the
  repo) that replaces `commit_garden.app.append_event` with the Windows no-op (`return False`).
  Then I ran the full suite with it. 15 tests failed. 13 of those are expected: they are skipped
  on Windows by `@posix_writer` or the `test_acceptance_v11.py` module skip. The other 2 have no
  mark (finding 1).
- `pyproject.toml` loads with `license = "MIT"`, `license-files = ["LICENSE"]`, no License
  classifier, and `setuptools>=77`. T13 built it in a fresh venv with no licence warnings.
- No new home paths, names or emails in the diff. The commit has the noreply author and committer.

## Round-1 findings: status
| # | Round-1 finding | Status |
|---|---|---|
| 1 | should-fix: Windows skips too broad | partly fixed. The module marks are now per-test `@posix_writer` marks. `test_windows_noop`, `test_oversized_line_not_written`, `test_never_raises`, `test_windows_writes_nothing`, the geometry tests and the write-failure test now run on Windows. But two unmarked tests still need a real write (new finding 1). |
| 2 | should-fix: deprecated licence metadata | fixed (`pyproject.toml:2,11-12`, classifier removed). |
| 3 | nit: 3.14 classifier untested | fixed. `"3.14"` is in the matrix (`.github/workflows/ci.yml:20`). PySide6-Essentials 6.12.1 has 3.14 wheels (the local 3.14 venv uses them). |
| 4 | nit: CI runs twice on PR branches | fixed (`push: branches: [main]` plus `pull_request`). |
| 5 | nit: README says "only" dependency, then lists two | fixed (`README.md:18-21`). |

## Findings

1. **blocker** - `tests/test_garden_events.py:60` and `tests/test_garden_events.py:99`: both
   tests are unmarked, so Windows runs them, but both need the writer to write. That makes all 4
   `windows-latest` jobs red.
   - `test_duplicate_hash_writes_nothing` (60) asserts `len(lines(log)) == 1` after the first
     commit. With the Windows no-op it gets `assert 0 == 1` (seen in the emulated run).
   - `test_day_change_without_wilt_writes_nothing` (99) calls `log.unlink()` (line 103) on a log
     the writer never created, which raises `FileNotFoundError` (seen in the emulated run).

   Fix: put `@posix_writer` on `test_duplicate_hash_writes_nothing`, because it asserts a
   written line. For `test_day_change_without_wilt_writes_nothing`, change line 103 to
   `log.unlink(missing_ok=True)`. That works on Python 3.8+, and the test then checks the
   "no wilt event" rule on Windows too. Another option is to mark it as well. Re-run with a
   no-op writer, for example by monkeypatching `commit_garden.app.append_event` to
   `lambda *a, **k: False`. The only failures left should be marked tests.

## Not verifiable here
- Real CI results (Linux, Windows, Python 3.9) come only after the push. The note from round 1
  still applies: the git tests at `tests/test_acceptance.py:127` and `tests/test_gitscan.py:129`
  give git a reduced env on Windows. Check the first Windows run.
