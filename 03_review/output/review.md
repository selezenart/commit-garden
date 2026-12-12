# Review - CI fixes round 4 (F02)

Verdict: **APPROVED** (0 blockers, 0 should-fix, 0 nits)

Scope: `git diff 56b7c06 6ed2bfc` (branch `fix/ci-platforms`) and the "Round 4" section of
`02_build/output/F02.md`. I checked the round-3 finding and looked for regressions only.

## Round-3 finding: status
| # | Finding | Status |
|---|---|---|
| 1 | should-fix: without a usable lock dir, a live owner that does not acknowledge loses its socket | fixed |

- Both ownership checks (`src/commit_garden/app.py:160` and `:200`) now use `owner_alive()`, where a
  successful connect is enough. `try_notify_running()` still waits for the ack and is used only
  for the "show" message.
- My round-3 reproduction now refuses the second instance, as `origin/main` does. An old corrupt
  lock file next to a busy owner is refused too.
- The new test uses a real owner that never runs its loop, with nothing monkeypatched.
- The message leaves out the lock file part when there is no lock path.

## Regression checks
- Offscreen pytest, full suite, once: **337 passed, exit 0**. Nothing ran on the real display.
- 25 trials with 4 simultaneous launches gave exactly one owner every time, both with an old
  corrupt lock file and with no lock file.
- A stale socket from a dead owner is still replaced (existing test).
- `owner_alive()` connects and leaves without sending anything. After 5 such connects to a busy
  owner, no "show" was triggered, no sockets were left once the loop ran, and the owner was still
  listening. The wait is at most 500 ms, and the client socket is aborted in `finally`.
- Privacy: no local paths, names or emails in the diff; noreply author and committer.

## Not verifiable here
- Windows (lock, ack and pipe behaviour), Python 3.9, and inode reuse on Linux. Only the next CI
  run can show these; check the Windows jobs first.
