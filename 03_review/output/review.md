# Review - CI fixes round 3 (F02)

Verdict: **CHANGES NEEDED** (0 blockers, 1 should-fix, 0 nits)

Scope: `git diff fec1573 56b7c06` (branch `fix/ci-platforms`) and the "Round 3" section of
`02_build/output/F02.md`.

## Round-2 findings: status
| # | Finding | Status |
|---|---|---|
| 1 | blocker: Windows allows two owners without a lock dir, and the new test should fail there | fixed for an owner that answers: the owner is asked before `listen()`, and a stub server that always listens covers it on every OS. Finding 1 is what remains |
| 2 | should-fix: corrupt-lock recovery can delete another launch's fresh lock | fixed: no manual `unlink()`, Qt decides under its own guard lock |
| 3 | nit: the stale-socket test had no stale socket | fixed: an owner process ends with `os._exit`, and the test proves the socket is still there |
| 4 | nit: wrong test count in the notes | fixed |

## Findings

1. **should-fix** - `src/commit_garden/app.py:148`, `:156-158`: without a usable lock, a live owner
   that does not acknowledge within 500 ms counts as dead, and its socket is removed. This can
   happen when the owner is hung, or is still starting up and does not run its event loop yet
   (two launches close together). Reproduced on macOS with an uncreatable lock dir: A listens but
   does not run its loop, then B's `listen()` returns True, so two plants run. In the same
   situation `origin/main` refuses B with `other_running = True`, so this is a regression. It came
   with the ack change: `try_notify_running()` used to return True once connected and now only
   after an ack. I missed this in rounds 1 and 2, and the order I suggested there has the same gap.
   It needs both an unusable state dir and a busy owner, so it is rare.
   The corrupt-lock check at `:188` uses the same test: an old corrupt file plus a hung owner also
   counts as "nobody there".
   Fix: for ownership, "connected" is enough, because a dead owner's socket refuses the connection.
   Add a small helper `owner_alive(name, timeout_ms)` that returns True once
   `waitForConnected()` succeeds, then aborts the socket. Use it at `:148` and `:188`. Keep
   `try_notify_running()` with its ack for the "show" message in `run()`. Test: A listens without
   running its loop, and B, with the same unusable dir and nothing monkeypatched, must be
   refused. The tests that fake a live owner must then patch the new helper. In `run()`, leave out
   the lock file part of the message when `lock_path` is None, because this case can now reach it.

## What I checked
- Offscreen pytest, full suite, once: **336 passed, exit 0**. Nothing ran on the real display.
- Order with a lock: take the lock, remove the old socket, listen; the lock is released if
  `listen()` fails. No regression found. 25 trials with 4 simultaneous launches gave exactly one
  owner every time, both with an old corrupt lock file and with no lock file.
- Privacy: no local paths, names or emails in the diff; noreply author and committer.

## Not verifiable here
- Windows and Python 3.9 jobs, and inode reuse on Linux. Only the next CI run can show these.
