# Review - CI fixes round 2 (F02)

Verdict: **CHANGES NEEDED** (1 blocker, 1 should-fix, 2 nits)

Scope: `git diff 3e86e66 fec1573` (branch `fix/ci-platforms`) and the "Round 2" section of
`02_build/output/F02.md`.

## Round-1 findings: status
| # | Finding | Status |
|---|---|---|
| 1 | should-fix: no usable lock dir, second launch takes the live owner's socket | fixed on macOS and Linux, not on Windows (finding 1) |
| 2 | should-fix: crash test lost the "client already gone" case | fixed (`tests/test_crash_regressions.py:443-445`) |
| 3 | nit: silent exit without an ack, empty lock file blocks start-up | message fixed; the new recovery has a race (finding 2) |
| 4 | nit: duplicated notify helper | fixed (`tests/notify_helper.py`; one loop per use, same client) |

## Findings

1. **blocker** - `src/commit_garden/app.py:153-158` and `tests/test_crash_regressions.py:158`: the
   path without a lock calls `listen()` first and treats success as "no other owner". The first CI
   run showed that on Windows a second `listen()` on the same name succeeds while the owner lives
   (`ci-findings-1.md`, item 5; the `SingleInstance` docstring says the same). So on Windows two
   plants still run in this case. The new test
   `test_no_usable_lock_dir_never_steals_a_live_owner` is not skipped on Windows and asserts
   `b.listen() is False`, so it should fail in all 4 Windows jobs. I can't run Windows here; with
   a stub server whose `listen()` always succeeds, both instances returned True even though
   `try_notify_running` was stubbed to report a live owner.
   Fix: in the path without a lock, call `try_notify_running()` before `listen()`. If it is
   acknowledged, set `other_running = True` and return False. Then `listen()`, and on failure
   `removeServer()` and `listen()` again. Add a test with such a stub server, so this is covered
   on every OS.

2. **should-fix** - `src/commit_garden/app.py:186-194`: the corrupt-lock recovery can let two
   plants run. Nothing protects the step from the second `getLockInfo()` to `path.unlink()`. If
   A and B both see the corrupt file, A can delete it and take the lock, and then B deletes A's
   new, valid lock file and takes the lock too. B then removes A's socket. Reproduced by forcing
   that order: both `listen()` calls returned True. The window is very short: 25 trials with 4
   simultaneous launches on a corrupt file gave one owner every time, as did 25 trials with no
   lock file.
   Fix: drop the manual `unlink()` and let Qt do it. `QLockFile` removes stale locks under its own
   guard lock (`.rmlock`) and checks again before it deletes. When `getLockInfo()` names no pid
   and nobody answers, call `setStaleLockTime(5000)`, `tryLock(0)`, then `setStaleLockTime(0)`. A
   lock that another launch has just taken is too new to count as stale. I tried this: an empty
   file 60 s old gave one owner in 25 of 25 trials with 4 launches. `test_corrupt_lock_without_answering_owner_is_replaced`
   then needs an old mtime (`os.utime`). A corrupt file younger than 5 s is refused once, with
   the new message.

3. **nit** - `tests/test_crash_regressions.py:162-166`: the comment says a stale socket is
   replaced, but `a.close()` already removed the socket, so `removeServer()` in that path is never
   tested. Let an owner process end with `os._exit` while listening, then call `c.listen()`.

4. **nit** - `02_build/output/F02.md`, "Round 2": it says 336 tests; the suite has 334.

## What I checked
- Offscreen pytest, full suite, once: **334 passed, exit 0**. Nothing ran on the real display.
- The no-ack message is one line with the lock file path, exit code 0.
- Privacy: no local paths, names or emails in the diff; noreply author and committer.

## Not verifiable here
- Windows and Python 3.9 jobs, and inode reuse on Linux. Only the next CI run can show these.
