# Review - round 2 (fix round F01)

Verdict: **CHANGES NEEDED**

Scope: `git diff 5065a24 3b75ef0` (src, tests, SOW), notes `02_build/output/F01.md`, against round-1 findings,
`design.md` and SOW 5-10.

Verified:
- `QT_QPA_PLATFORM=offscreen python -X faulthandler -m pytest -q` (run once): 281 passed, 1 xfailed
  (`docs/garden.gif`, owner action). No new `Python-*.ips` in `~/Library/Logs/DiagnosticReports` (newest is
  still `Python-2026-12-11-055909.ips`, from the implementer's red phase). No real-platform Qt process was started.
- All `src/` and `tests/` files parse with `feature_version=(3, 9)`.

## Round-1 findings: status
| # | Status | Note |
|---|---|---|
| 1 blocker, quit during scan | fixed, with one risk left | `finished -> _on_worker_finished -> deleteLater`, `_worker` ref dropped first, scan skipped while one is running, `stop_scan` from `quit()` and `aboutToQuit`. The subprocess test quits mid-scan with rc 0. The `terminate()` fallback is new risk, see finding 1. |
| 2 single-instance race | fixed | `listen()` notifies again before `removeServer`. On macOS a unix-socket connect succeeds from the listen backlog before the owner reaches `exec()`, so a starting owner is detected too. `run()` returns 0 or 1 and never starts a second instance. |
| 3 start-up order | fixed | Evaluation is deferred when repos are set and `last_day_evaluated < yesterday`, and resolved in `on_scan` (after `_count`), when there is no author, or at midnight. `GitScanWorker.run` always emits, even on an exception, so the pending flag cannot get stuck. Edge case: finding 4. |
| 4 `ui.scale` | fixed | state.py:99-100 |
| 5 QMenu leak | fixed | widget.py:245-247 |
| 6 tooltip rich text | fixed | escaped, inside `white-space:pre` |
| 7 midnight poll | fixed | `poll_now` emits synchronously (direct connection), so events are counted before `evaluate_days` |
| 8 `_clients` | fixed | sockets are Qt-owned children of the server; `disconnected -> deleteLater` is a native slot; `_on_ready` uses `sender()`. No Python container holds a socket. `try_notify_running` aborts and frees its unparented socket in `finally`. |
| 9 wayland | fixed | `is_wayland()` used in both places |
| 10 SOLID_BG | fixed | |
| 11 sunflower petals | fixed | golden regenerated, test updated |
| 12 `_tray_menu` | fixed | |
| 13 SOW name | fixed in SOW.md:104 | F01.md says "#13 skipped as told", but the diff does change it. Notes and diff disagree (nit 7). |

The macOS crash fix is sound. objc calls go through separately typed `CFUNCTYPE` pointers to `objc_msgSend`,
built per signature, and the shared function object is no longer mutated. These fixed (non-variadic) prototypes
are correct on arm64. `NSUInteger` is `c_ulong`, which is 64-bit on macOS. A nil window is checked. Ids <= 0 and
any platform other than `cocoa` are refused before `libobjc` is loaded. The winId is read fresh on the GUI thread.

## Findings (most severe first)

### 1. should-fix - app.py:352-361 - the `terminate()` fallback can hang or crash the process it is meant to protect
`stop_scan` waits 20 s (`SCAN_WAIT_MS`) and then calls `QThread.terminate()`. A scan can take up to 15 s per repo
(`gitscan.scan`, timeout 15.0), so two stuck repos already reach this path. On macOS `terminate()` is
`pthread_cancel` on a thread that is running Python code (`subprocess.run` -> `communicate`/`waitpid`). The
interpreter's thread state is never released, PySide's `run()` wrapper never finishes its GIL bookkeeping, and the
`git` child is left orphaned. The result is undefined: it can hang the next time the GIL is needed, or abort at
interpreter finalization. If the thread is still running after `wait(2000)`, the controller is destroyed with a
running QThread, which is the original SIGABRT. The GUI is also frozen for up to 22 s after Quit. `w.quit()` on
line 358 does nothing, because `run()` is overridden and has no event loop.
Fix: make the scan cancellable and never terminate.
- Pass a `threading.Event` into `scan`. Check it between repos. Run git through `Popen` and `kill()` it when the
  event is set, so `stop_scan` can set the event and `wait()` returns within milliseconds.
- If a bounded wait still times out, do not call `terminate()`. State is saved on every change, so call
  `save()` and then `os._exit(0)`. This skips Qt destructors and cannot produce a crash report.
- Drop `w.quit()`.
- Add a test with a fake scan that blocks until it is cancelled.

### 2. should-fix - tests/conftest.py:9, 21-24 - the documented `pytest -q` builds the QApplication on the real platform (cocoa)
`qapp` is session-scoped. `isolated_env` is function-scoped and sets `QT_QPA_PLATFORM=offscreen` through
`monkeypatch`, which undoes it after each test. Pytest sets up higher-scoped fixtures first. Confirmed with
`pytest --setup-plan` (nothing executed): `SETUP S qapp` comes before `SETUP F isolated_env`. So unless the shell
exports the variable, `QApplication([])` is created on cocoa. README.md:163 documents exactly that command
(`.venv/bin/python -m pytest -q`). A plain run then shows real windows and makes real `objc_msgSend` calls
(`test_widget_all_spaces_offscreen_is_safe` reaches real NSViews). It also defeats the new `_native_view_ok()`
guard, which is the only thing between the tests and a fake id. That is how crash report 055038 came about, by
F01's own reading. No test sends a fake id to objc today, but the next test that does will produce a crash dialog.
Fix: at the top of `tests/conftest.py`, before any Qt import, add
`os.environ["QT_QPA_PLATFORM"] = "offscreen"`. In `qapp`, `assert app.platformName() == "offscreen"`.
`regen_goldens.py` already does this with `setdefault`; force it here.

### 3. nit - macos.py:31-33 - the `winId` callable runs before the platform check
`win_id()` is called before `_native_view_ok()`. Calling `QWidget.winId()` forces a native window, even on
platforms that are then refused.
Fix: check `_native_view_ok()` first, then read the id.

### 4. nit - app.py:286 - midnight clears a pending start-up evaluation before the first scan has returned
If the app starts with a gap shortly before midnight and the first scan is still running when the date changes,
`on_tick` sets `_eval_pending = False` and evaluates without the gap days' git commits. This is the round-1 #3
case in a narrow window.
Fix: if `_eval_pending` and a worker is running, leave the flag set and skip the tick's `evaluate_days`.
`on_scan` will evaluate up to the new `_today`.

### 5. nit - widget.py:140-141 - `set_all_spaces` is applied twice after `set_always_on_top`
`self.show()` already triggers `showEvent`, which applies it when `_all_spaces` is set. The explicit call right
after it repeats the native call.
Fix: drop lines 140-141, or keep them and drop the call in `showEvent`. Keep the call that runs after the native
window is recreated.

### 6. nit - app.py:126-130 - sockets that are already disconnected when accepted are never deleted
A connection that is queued and already unconnected when `nextPendingConnection()` returns gets its
`disconnected` connection too late. It stays a child of the server until exit. The leak is tiny and bounded by
the number of launches.
Fix: after connecting, `if sock.state() == QLocalSocket.LocalSocketState.UnconnectedState: sock.deleteLater()`,
after reading what is available.

### 7. nit - 02_build/output/F01.md:12 - the notes say #13 was skipped, but SOW.md:104 was changed
Fix: correct the note. `02_build/output/T01.md:11` still names the owner; that is the owner's decision.

## Counts
- blocker: 0
- should-fix: 2
- nit: 5
