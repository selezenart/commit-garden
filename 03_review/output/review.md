# Review - v1.1 round 2 (T11 review fixes)

Verdict: **APPROVED**

Scope: `git diff HEAD~1 HEAD` (`40244c1`, branch `feature/v1.1-garden-events`), the tester's
`tests/test_acceptance_v11.py` (`870656a`), and the "Review fix round" section of
`02_build/output/T11.md`.

Verified:
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` (run once, full suite including
  `test_acceptance_v11.py`): 323 passed, 1 xfailed. I started no Qt process on the real display.
- The changed and new files parse with `feature_version=(3, 9)`.
- Privacy: `git grep` finds no new absolute home paths or emails. Both new commits use the noreply
  author and committer.

## Round-1 findings: status
| # | Status | Note |
|---|---|---|
| 1 blocker: the first scan writes grow events | fixed | `_startup_scan` starts True. `on_scan` counts with `emit=not _startup_scan` and then clears the flag. `GitScanWorker.run` always emits `finished_scan` (an exception becomes an empty result), so the flag is always cleared after the first scan. The only exception is a cancelled scan, which happens only when the app quits. With no repos, or with no author, no scan runs and the flag never matters. A test shows a quiet first scan followed by one `grow` (stage 3) for the next new commit. |
| 2 should-fix: X11 scaling ignores the screen origin | fixed | `g.x() + round((x - g.x()) * ratio)`, and the same for y. A test uses a fake screen at (1920, 0) with ratio 2. |
| 3 nit: midnight during the first scan | fixed | `on_tick` sets `_midnight_pending` when it defers to the running scan. `_evaluate_pending` then evaluates quietly up to `_startup_day` (the catch-up) and loudly up to `_today` (the days that ended while the app ran). That gives exactly one `wilt`, and only if those days raised wilt. If the second call raises nothing, no event is written, and the catch-up is never reported twice. Without a midnight, the old path is unchanged (`quiet=True`). There is a test for this. |
| 4 nit: test environment and imports | fixed | The test now uses `monkeypatch.setenv`, and the unused local imports are gone. |

## New logic: checked for missed or double events
- Grow: the first scan is quiet, and log events (`on_events`) are still loud. A commit that
  appears in both the log and the git scan is counted once (`seen_hashes`), so it writes one
  event or none, never two.
- Wilt: the normal midnight path (`not (_eval_pending and scanning)`) is unchanged and loud. The
  deferred path writes at most one event per `on_scan`.
- Replant, drag, resize and hide paths are untouched by this diff.

## Findings
None.
