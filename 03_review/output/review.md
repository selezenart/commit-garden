# Review - release polish round 3 (fix for the round-2 blocker)

Verdict: **APPROVED** (0 blockers, 0 should-fix, 0 nits)

Scope: `git diff e9c4f92 d1d769d` (branch `polish/release-prep`, worktree checkout). The change is
in `tests/test_garden_events.py`, 2 insertions and 1 deletion.

## What I checked
- The fix matches the round-2 suggestion. `@posix_writer` is now on
  `test_duplicate_hash_writes_nothing` (line 61). `test_day_change_without_wilt_writes_nothing`
  uses `log.unlink(missing_ok=True)` (line 104), which works on Python 3.8+, so that test still
  runs on Windows.
- Offscreen pytest, run once in the worktree (`QT_QPA_PLATFORM=offscreen`, home/XDG/events env
  pointed at scratch): **325 passed, exit 0**. A session hook confirmed that `commit_garden` was
  imported from the worktree's `src/`.
- Windows stub: I re-ran the full suite with `commit_garden.app.append_event` replaced by the
  Windows no-op (a scratch plugin, not in the repo). 14 failed and 311 passed. Every failure is a
  `@posix_writer` test or in the module-skipped `test_acceptance_v11.py`, so Windows skips all
  of them. No unmarked test fails. `test_day_change_without_wilt_writes_nothing` passes with the
  stub.
- Privacy: the commit uses the noreply author and committer. The diff has no paths, names or
  emails.

## Round-2 finding: status
| # | Finding | Status |
|---|---|---|
| 1 | blocker: `test_garden_events.py:60` and `:99` fail on Windows | fixed |

Round-1 findings 2-5 were fixed in round 2, and finding 1 is now fully fixed.

## Not verifiable here
- Real CI results (Linux, Windows, Python 3.9) come only after the push. Check the first Windows
  run, in particular the git tests at `tests/test_acceptance.py:127` and
  `tests/test_gitscan.py:129` (they give git a reduced env).
