# Review - CI fixes round 1 (F02)

Verdict: **CHANGES NEEDED** (0 blockers, 2 should-fix, 2 nits)

Scope: `git diff origin/main 3e86e66` (branch `fix/ci-platforms`), with
`02_build/output/ci-findings-1.md` and `F02.md`.

## Findings

1. **should-fix** - `src/commit_garden/app.py:144`, `:157`, `:166`: without a usable lock
   directory, a second launch takes the live owner's socket. `_acquire_lock()` returns True
   without a lock when the directory can't be created or written. `listen()` then always calls
   `removeServer()`, as if it owned the app. Reproduced on macOS with both an uncreatable and a
   read-only directory: the first and the second instance both get `listen() == True`, so two
   plants run and the first can no longer be reached. The comment "the server decides" is wrong
   here. This is also a regression: before this change, `listen()` tried the server first and
   never removed a live owner's socket.
   Fix: call `removeServer()` up front only when the lock is really held. Without a lock, use the
   old order: `listen()`; if it fails, `try_notify_running()` -> `other_running = True` and
   return False; otherwise `removeServer()` and `listen()` again. Add a test with an unusable
   `lock_dir` and a monkeypatched `try_notify_running`.

2. **should-fix** - `tests/test_crash_regressions.py:440`: this crash regression test no longer
   covers its original case. It checked clients that had already disconnected before the server
   ran. Now every client waits for an ack from a live event loop, so the "already gone" branch in
   `_on_connection` and the new `sock.write(b"ok\n")` to a client that has left are not tested.
   The code itself is fine: in my probe, three clients timed out before the owner ran its loop;
   then all three "show" messages arrived, no sockets were left and nothing crashed.
   Fix: keep the new version and add the old case: run the client process to completion while the
   owner does not process events (expect no ack), then spin and assert `children 0`.

3. **nit** - `src/commit_garden/app.py:553-556`: if the lock is held but nobody acknowledges, the
   second launch exits 0 and prints nothing. That is right for a hung owner, but a damaged lock
   file looks the same. An empty lock file is never stale with `setStaleLockTime(0)` (reproduced:
   `listen()` False, `other_running` True), so the app would never start again and would not say
   why. This is rare.
   Fix: when `try_notify_running` returns False, print that another instance seems to be running
   but did not answer, with the lock file path.

4. **nit** - `tests/test_app.py:23-28`, `:39` and `tests/test_crash_regressions.py:30-48`: the
   client script and the notify loop exist twice. Share one helper; the subprocess code can get
   the client source from it.

## What I checked
- Offscreen pytest, full suite, once: **330 passed, exit 0**. `TZ=UTC` `test_writer.py`:
  11 passed. Nothing ran on the real display.
- Lock: a new instance takes over after the owner ends with `os._exit` (the `stop_scan` path) and
  after a dead pid, also if the hostname changed since. `run()` releases the lock in `finally`.
  If start-up fails before that `try`, the process ends and the lock is stale. Of two close
  launches, only one gets the lock; the other exits.
- Ack: every wait has a timeout. With an owner that never ran its event loop, the client gave up
  after 1.0 s (`timeout_ms=1000`). The wait is in the second process, before it has a window, so
  no GUI freezes. The message is still handled when the owner recovers.
- Earlier crash fixes: sockets are still Qt-owned, `disconnected` still goes to the native
  `deleteLater`, and the client socket is still aborted in `finally`.
- Event reader, probed: partial line then completion, append, trim by `os.replace`, larger
  rewrite under the same inode, truncation, and restart with a saved cursor. Each gave the
  expected events, with no repeats when idle. An idle poll costs one stat, one open and a read of
  at most 64 bytes.
- CI matrix: the `include` entries make 3 new jobs, so there are still 12. On PyPI,
  PySide6-Essentials 6.10.3 allows Python 3.9 and its x86_64 wheel needs glibc 2.34; Ubuntu 22.04
  has 2.35. The apt package names exist on 22.04.
- Other test changes are justified: the timestamp test still checks the same instant, the
  autostart test compares native paths, and the menu tests check the same content without
  `QAction.menu()`.
- Privacy: no local paths, names or emails in the diff; noreply author and committer.

## Not verifiable here
- The Windows lock and ack, real inode reuse on Linux, and Python 3.9 on ubuntu-22.04. Only the
  next CI run can show these.
