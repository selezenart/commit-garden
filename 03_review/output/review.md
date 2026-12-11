# Review - round 3 (F01, second fix pass)

Verdict: **CHANGES NEEDED** (nits only; no blocker or should-fix left)

Scope: `git diff 3b75ef0 05d5649`, the round 2 notes appended to `02_build/output/F01.md`, and the round-2
findings.

Verified:
- `QT_QPA_PLATFORM=offscreen python -X faulthandler -m pytest -q` (run once): 285 passed, 1 xfailed
  (`docs/garden.gif`, owner action).
- No new `Python-*.ips`. The newest is still `Python-2026-12-11-055909.ips`.
- I started no Qt process on the real display.
- The changed files parse with `feature_version=(3, 9)`.

## Round-2 findings: status
| # | Status | Note |
|---|---|---|
| 1 should-fix, `terminate()` fallback | fixed | See the details below this table. |
| 2 should-fix, conftest platform | fixed | `os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")` is set at import, before any Qt import. `qapp` asserts `platformName() == "offscreen"`. The monkeypatch undo in `isolated_env` now restores `offscreen`. An exported non-offscreen value still fails the assert. It does not crash, so `setdefault` is acceptable. |
| 3 nit, `winId` before platform check | open | macos.py:31-33 is unchanged. |
| 4 nit, midnight clears pending evaluation | open | app.py `on_tick` is unchanged. |
| 5 nit, double `set_all_spaces` | open | widget.py:140-141 is unchanged. |
| 6 nit, already-disconnected socket | open | app.py `_on_connection` is unchanged. |
| 7 nit, notes vs SOW | fixed | The round 2 notes say #13 was applied by the orchestrator. |

Details for finding 1:
- `terminate()` and `w.quit()` are gone.
- `stop_scan` sets a shared `threading.Event`, stops the timer and waits 3 s. If the thread is still running, it
  calls `self.save()` and then `os._exit(0)`. State is written atomically before the exit. The later
  `aboutToQuit -> save` is skipped, but the state was already saved.
- A running QThread is never destroyed.
- `on_scan` ignores results after cancel, so a partial scan does not advance `last_scan_ts`.

`run_cancellable` (gitscan.py:80-99) is sound:
- **No pipe deadlock.** `communicate(timeout=0.1)` reads stdout and stderr together. Calling it again after
  `TimeoutExpired` loses no output and resumes the buffered read, as documented for `subprocess`. So large
  `git log` output drains while it is polled.
- **No zombie.** On success, `communicate` reaps the child. On cancel or timeout, `finally` calls `kill()` and
  then `communicate()`, which reaps it. If the child exited in between, `poll()` reaps it.
- **Errors.** A `Popen` failure (`FileNotFoundError`/`OSError`) is raised before the `try` and handled by
  `scan`. The deadline raises `TimeoutExpired`, which is handled as "git timed out".
- **Tests.** They cover: `sleep 30` killed in less than 3 s; cancel between repos; quit mid-scan with a
  cancellable fake; and a stubborn scan exiting through `os._exit` with the state file written.

## Findings (open, most severe first)

### 1. nit - macos.py:31-33 - the `winId` callable runs before the platform check
This is unchanged from round 2 (nit 3). `win_id()` forces a native window before `_native_view_ok()` refuses
the platform.
Fix: check `_native_view_ok()` first, then read the id.

### 2. nit - app.py `on_tick` (`self._eval_pending = False` before `evaluate_days`) - midnight drops a pending start-up evaluation
This is unchanged from round 2 (nit 4). Suppose the app starts with a gap shortly before midnight and the first
scan is still running at the date change. The tick then evaluates the gap days without their git commits.
Fix: if `_eval_pending` and `self._worker` is running, keep the flag and skip the tick's `evaluate_days`.
`on_scan` evaluates up to the new `_today`.

### 3. nit - widget.py:140-141 - `set_all_spaces` is applied twice after `set_always_on_top`
This is unchanged from round 2 (nit 5). `show()` already triggers `showEvent`, which makes the same native call.
Fix: drop one of the two calls.

### 4. nit - app.py `_on_connection` - a socket that is already disconnected when accepted is never deleted
This is unchanged from round 2 (nit 6). It is a tiny leak, bounded by the number of launches.
Fix: after reading what is available, call `sock.deleteLater()` if `sock.state()` is `UnconnectedState`.

## Counts
- blocker: 0
- should-fix: 0
- nit: 4

All crash and correctness issues are resolved. The four open items are cosmetic or narrow edge cases. Under the
stage contract (`pass` only with no open findings), this round is `fail`. The orchestrator may accept the nits
as known and treat the round as approved.
