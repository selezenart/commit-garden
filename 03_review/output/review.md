# Review - v1.1 round 1 (T10 contract sync, T11 garden events)

Verdict: **CHANGES NEEDED**

Scope: `git diff 09a78d6 2f36f3a` (branch `feature/v1.1-garden-events`), `02_build/output/T11.md`,
T10/T11 in `01_architecture/output/tasks.md`, SOW "Shared event log", prompt-goblin
`design-v1.1.md` §A.1 (read only).

Verified:
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` (run once; the untracked
  `tests/test_acceptance_v11.py` is not part of the diff and was left out): 317 passed, 1 xfailed.
  I started no Qt process on the real display.
- The changed source and test files parse with `ast.parse(..., feature_version=(3, 9))`. They use
  `from __future__ import annotations` and `typing` generics.
- The SOW section "Shared event log (contract v1)" is identical, line for line, to the same section
  of prompt-goblin's SOW §6 rev. 2.3.
- Reader: `KNOWN_EVENTS = ("commit", "mood")` is unchanged (`sources/events.py:15`), so `garden`
  lines are skipped. There is a test for this (`tests/test_writer.py:97`).
- Writer: the folder is created 0700 and the file 0600. It opens with `O_APPEND|O_CREAT|O_WRONLY`
  and writes once. Lines of 4096 bytes or more are dropped. It returns `False` on win32 before it
  touches the filesystem, and every error is caught. `_emit_garden` adds a second try/except, so
  nothing reaches the UI.
- Path: `_emit_garden` passes `resolve_events_path(self.cfg)`, the same call the reader uses
  (`app.py:186`, `app.py:270`). There is a test for this (`test_writer_uses_the_readers_path`).
- Fields: `stage = leaf_count(commits)`, `health = round(1 - wilt, 2)`, `x`/`y` = null when
  hidden or on Wayland, and an empty screen name becomes null. All match T11 and §A.1.
- Triggers: grow fires once per counted commit and never for a duplicate hash. Wilt fires only
  when the evaluation raises `wilt`. Replant fires on Replant, and on a species change only when
  the state changed. Drag, scale, always-on-top and hide/show write nothing.
- Privacy: `git grep` over the tracked files finds no absolute home paths. The only matches are
  `~/...` docs placeholders and `/home/a/...` in the design example. It finds no real emails (only
  `a@b.c` and `me@x.io` in tests) and no owner name. LICENSE and T01.md now say `selezenart`. All
  commit authors and committers in the range use the noreply address, and no commit message
  mentions an AI tool or a local path.

## Findings

1. **blocker** - `src/commit_garden/app.py:290` (`on_scan` -> `_count(result.commits)`, emit on):
   the first git scan after start-up writes grow events.
   - `start_sources()` calls `start_scan()` right away (`app.py:224`), and `on_scan` emits one
     `grow` per counted commit.
   - First launch with `repos` set: `last_scan_ts` is None, so `since = first_since(now)`, which is
     local midnight. Every commit made today is counted and writes its own `grow` line at
     start-up. This also happens after any restart when commits were made while the app was
     closed and prompt-goblin's log no longer has them (log trimmed, or no goblin installed).
   - This breaks "Never on start-up" (T11 "When", §A.1 item 1). It is also inconsistent within
     the same `on_scan` call: the start-up wilt catch-up there is quiet (`quiet=True`,
     `app.py:299`), but its grows are not.
   - The tests cover only the log path at start-up (`test_startup_writes_nothing`). No test runs
     a first scan that contains commits.
   - Fix: treat the first scan after `start()` as start-up catch-up. Set
     `self._startup_scan = True` in `start()`. In `on_scan`, call
     `self._count(result.commits, emit=not self._startup_scan)` and then clear the flag.
   - Add a test: `cfg.repos` set, `start()`, then `on_scan(ScanResult(commits=[2 new], ...))`.
     Assert the log is not written. Assert that a later scan with a new commit writes one grow.

2. **should-fix** - `src/commit_garden/widget.py:91-93` (`widget_center`, X11 branch): scaling
   the global logical point by `devicePixelRatio` gives the wrong root-window pixels on any
   screen whose origin is not (0, 0).
   - In Qt's high-DPI mapping, a screen's top-left is the same in logical and native coordinates.
     Only the offset inside the screen is scaled.
   - Example: a 2x screen at native x=1920 and a widget at logical x=2000. The real root-window x
     is 1920 + 80*2 = 2080. The code reports 4000.
   - §A.1 item 3 says x/y must be root-window pixels on X11, so prompt-goblin would glance the
     wrong way on a second, scaled monitor.
   - Fix: `g = screen.geometry()`, then `x = g.x() + round((x - g.x()) * ratio)`, and the same
     for y with `g.y()`.
   - Add a test with a monkeypatched screen geometry that has a non-zero origin. The current test
     (`tests/test_garden_events.py:162`) only checks the plain multiply.

3. **nit** - `src/commit_garden/app.py:296-299` with `on_tick` `app.py:316-319`: a real midnight
   wilt can be lost.
   - This happens when the deferred start-up scan is still running as the day changes. `on_tick`
     skips the evaluation, and `on_scan` then evaluates up to the new day with `quiet=True`.
   - The wilt from the day that just ended was earned while the app was running, but no event is
     written.
   - The case is rare (the first scan has to run across midnight) and the state stays correct.
   - Fix (optional): in `on_tick`, when it defers to `on_scan`, set
     `self._pending_loud = True`. In `_evaluate_pending`, pass `quiet=not self._pending_loud`.
     Or document it as accepted in T11.md.

4. **nit** - `tests/test_garden_events.py:77-78`: sets `os.environ["USELESS_FRIENDS_EVENTS"]`
   directly. The conftest `monkeypatch.setenv` restores it at teardown, so nothing leaks today,
   but it depends on that fixture.
   - The same function also re-imports `Event` and `GardenState`, which are unused or already
     imported at module level (lines 71-72).
   - Fix: take `monkeypatch` and use `monkeypatch.setenv`, and drop the two local imports.

## Open
- When finding 1 is fixed, run the prompt-goblin integration script again (T10 acceptance,
  8/8).
