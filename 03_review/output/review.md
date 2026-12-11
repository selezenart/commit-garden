# Review - round 4 (F01, third fix pass)

Verdict: **APPROVED**

Scope: `git diff 55918bd 3499606` and the "Round 3" section of `02_build/output/F01.md`.

Verified:
- `QT_QPA_PLATFORM=offscreen python -X faulthandler -m pytest -q` (run once): 288 passed, 1 xfailed
  (`docs/garden.gif`, owner action).
- No new `Python-*.ips` (the newest is still `Python-2026-12-11-055909.ips`).
- I started no Qt process on the real display.
- The changed files parse with `feature_version=(3, 9)`.

## Round-3 nits: status
| # | Status | Note |
|---|---|---|
| 1 macos.py, `winId` before platform check | fixed | `_native_view_ok()` now runs before `win_id()`. The id check (`<= 0`) is still there. A test shows that the callable is not called on platforms other than cocoa. |
| 2 app.py `on_tick`, pending evaluation at midnight | fixed | While the first scan runs, `_eval_pending` stays set and the tick skips `evaluate_days`. `on_scan` then evaluates up to the new `_today`. Only the first scan can be running while the flag is set, because `on_scan` clears it. If the scan is cancelled, the app is quitting and the next start repeats the evaluation. A test runs a blocked scan across midnight. |
| 3 widget.py, double `set_all_spaces` | fixed | The explicit call is removed. `show()` -> `showEvent` applies it once to the new native window. The test asserts exactly one call. |
| 4 app.py `_on_connection`, already-disconnected socket | fixed | The socket is read first, then `deleteLater()` if it is already `UnconnectedState`. If `disconnected` also fires, a second `deleteLater` on the same object is safe in Qt. The deletion is still deferred, and no Python ref is kept. A subprocess test leaves 0 `QLocalSocket` children. |

Regressions: none found.
- `T01.md` changed one note line (the LICENSE holder is now named). This is a notes file, not code. The name in
  LICENSE was accepted in round 1.

## Findings
None.

## Counts
- blocker: 0
- should-fix: 0
- nit: 0
