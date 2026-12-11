# Review - build round 1

Verdict: **CHANGES NEEDED**

Scope: `git diff 00eb08a~1 5065a24 -- src tests pyproject.toml README.md`, notes `02_build/output/T01-T09.md`,
checked against `design.md`, `SOW.md` (5-10) and the addendum. Tracked files checked for hygiene with `git ls-files`.

Verified while reviewing:
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`: 236 passed.
- Every file in `src/` and `tests/` parses with `ast.parse(..., feature_version=(3, 9))`. No `match`, no runtime
  `X | Y` types, no 3.10+ stdlib. `tomllib` is gated on 3.11 and falls back to `tomli`. No Python 3.9
  interpreter was available, so this is a syntax check only.
- No network: the only socket is `QLocalSocket`/`QLocalServer`. Git is only called as `git log` and
  `git config --get` (list args, no shell). Nothing writes to repos.
- Growth and wilt (`model.py`) match design 6: day loop, clamp, rounding, clock going backwards, first run,
  multi-day close, prefix dedupe both ways with the longer hash kept, and `replant`/`change_plant` keeping
  `seen_hashes`, the cursor and `last_scan_ts`.
- Event reader matches design 7: partial lines are not consumed; truncation and inode change reset to 0;
  malformed lines, bool `v`, `v > 1` and unknown events are skipped.
- `save_state` writes a tmp file, fsyncs, then `os.replace`s it into place.
- Idle: after the sway the only timers are the 1 Hz date compare, the 2 s `stat` poll and the 10 min scan.
  No redraw happens unless the view changes.

## Findings (most severe first)

### 1. blocker - app.py:308-310, 376-380, 392-409 - quitting during a git scan aborts the process
`GitScanWorker` is a `QThread` child of the controller. Nothing stops it or waits for it on quit. After
`app.exec()` returns, `run()` returns, and the controller and its running child thread are destroyed.
Reproduced in the scratchpad with the same structure (worker running a 2 s function, `app.quit()` after
100 ms): `QThread: Destroyed while thread '' is still running`, exit code 134 (SIGABRT). On macOS the user
gets a "Python quit unexpectedly" crash report. The scan runs at every start and every 10 min, with up to
15 s per repo, so Quit can hit it. Also, `self._worker` is replaced on every scan and the finished threads
are never deleted (about 144 leaked QThread objects per day).
Fix:
- Connect `worker.finished` to `worker.deleteLater`.
- In `quit()` / `aboutToQuit`, stop the scan timer. If a worker is running, `wait()` for it with a bound,
  for example `wait(timeout*len(repos))`. Or have `run()` call it before returning, while the controller is
  still alive.
- Add a test that quits while a slow fake scan runs.

### 2. should-fix - app.py:103-107, 396-399 - single-instance check can delete a live instance's socket
If `listen()` fails, `QLocalServer.removeServer(name)` runs without checking that the owner is dead.
Two near-simultaneous launches (autostart plus a manual start, or a double-click) can go like this: B's
`try_notify_running` fails because A is not listening yet; B's `listen` fails; B removes A's socket and
listens. Now both run, both save `state.json` (last writer wins), and A can no longer be focused. The same
happens if A does not accept within 500 ms. `run()` also ignores a second `listen()` failure and starts
anyway (comment on line 399).
Fix: when the first `listen()` fails, call `try_notify_running(name)` again. Only if that also fails,
remove the server and listen. If listening still fails, print a short message and return 1 instead of
running a second instance. Add a test with two `SingleInstance` objects on the same name.

### 3. should-fix - app.py:166-168 (with 199, 240-244) - start-up evaluates days before the first git scan, unlike design 6
Design 6 says: "Order on start-up: read new events (and git scan results when they arrive) first, then
`evaluate_days`". The code runs `evaluate_days` in `start()`; the first scan starts later in
`start_sources()` and is applied asynchronously. For a git-only user who closed the app over days with
commits, those days are first counted as missed and only then the commits lower wilt. Example: last run
Mon, one commit Tue, start Fri. The design order gives `w + 0.5 - 0.5` clamped; the code gives
`w + 0.75 - 0.5`. The result is 0.25 too wilted, a visible wrong state, and it breaks acceptance 4 for
git-only users. The "known limit" in design 6 covers only commits found after midnight, not start-up.
Fix: when repos are configured and `last_day_evaluated < today - 1`, defer the start-up `evaluate_days`
until the first `on_scan` arrives (or the scan fails or times out). Or call `evaluate_days` again for the
same range with the scanned days first. The simplest correct option is to hold the evaluation until the
first scan result. Add a controller test.

### 4. should-fix - state.py:315 - `ui.scale` from state is not validated
`u.scale = _int(ui.get("scale"))` accepts any int. A corrupt or hand-edited `"scale": 0` gives
`setFixedSize(0, 0)`, an invisible widget; `"scale": 100` gives a 4800 px window. Both are restored on
every start. Config rejects values outside `SCALES` (config.py:69), and design 5 says bad fields fall back
to their default.
Fix: `u.scale = s if s in SCALES else None`. Test with 0, 5 and 100.

### 5. should-fix - widget.py:235-236 - every right-click leaks a QMenu
`build_menu()` creates `QMenu(self)` and its actions and groups, and `exec()` is called on it, but it is
never deleted. Each right-click adds one more child to the widget for the life of the app.
Fix: `m = self.build_menu(); m.exec(e.globalPos()); m.deleteLater()`. Or set
`WA_DeleteOnClose` on the menu.

### 6. should-fix - widget.py:146 / model.py:212 - commit message in the tooltip is read as rich text
`setToolTip(text)` treats the text as HTML when `Qt.mightBeRichText` matches, so a message like
`fix <b>` or `<img src=...>` is rendered as markup. In that mode the `\n` line breaks also collapse and
the tooltip becomes one line. The message comes from the event log or git, which counts as external
input.
Fix: build the tooltip as escaped HTML (`html.escape` per line, joined with `<br>`), or wrap it in
`<p style='white-space:pre'>` after escaping. Add a test with a message containing `<b>`.

### 7. nit - app.py:252-259 - the midnight tick does not read the log first
`on_tick` runs `evaluate_days` as soon as the date changes. A commit logged at 23:59:59 can still be
unread, because the poll runs every 2 s. Yesterday is then counted as missed (+0.25), and the commit
lowers wilt afterwards.
Fix: in `on_tick`, on a date change, call `self.watcher.poll_now()` (or `reader.poll()` + `on_events`)
before `evaluate_days`.

### 8. nit - app.py:101, 115 - `SingleInstance._clients` only grows
Sockets are appended and never removed. Each second launch leaks one socket.
Fix: on `disconnected`, remove the socket from the list and call `deleteLater()`.

### 9. nit - app.py:170, 322 - Wayland detection is an exact match
`platformName() == "wayland"` misses `wayland-egl`, which users can select through `QT_QPA_PLATFORM`.
Fix: `.startswith("wayland")`, in one helper used by both places.

### 10. nit - widget.py:16 - the solid background colour differs from design 9.1
`SOLID_BG = QColor(26, 28, 46)` is `#1a1c2e`; design 9.1 says `#2b2236`.
Fix: use `#2b2236`, or update the design table.

### 11. nit - plants/sunflower.py:67 - sunflower fallen petals use the sprout's pink
They are drawn as `lerp_rgb(PETAL, BROWN, wilt)` (pink). The sunflower's petals are `SUN_PETAL`.
Fix: `lerp_rgb(SUN_PETAL, BROWN, wilt)`, then regenerate `sunflower/c30_w080.png`. Or, if the pink is
intended, note it as owner-approved.

### 12. nit - app.py:212 - `_tray_menu` is set outside `__init__`
Fix: initialise `self._tray_menu = None` in `__init__` with the other attributes.

### 13. nit (public-repo hygiene) - 00_brief/SOW.md:104 - personal name in a tracked file
The WSL example path `'\\wsl$\Ubuntu\home\<user>\...'` contains the owner's first name and will be public.
The LICENSE holder name is expected and is not flagged. `02_build/output/T01.md:11` also names the owner
and the account handle. No emails, secrets, absolute local paths or tokens were found in tracked files
(PNG metadata checked).
Fix: replace the first name with `<user>` in the SOW (`README.md` already uses a neutral example). The owner
decides about the T01 note.

## Counts
- blocker: 1
- should-fix: 5
- nit: 7
