# commit-garden - workspace entry

A pixel plant in a pot on the desktop that grows from real commits (shared `useless-friends` event log, `git log` fallback) and wilts on days without them. Leaves as: a pipx-installable PySide6 package (this repo).

## Where things live

| Path | What it holds |
|---|---|
| `00_brief/` | the SOW (what we build, for whom, constraints) |
| `01_architecture/` | architect → `output/design.md`, `output/tasks.md` |
| `02_build/` | implementers → code at repo root + one note per task in `output/` |
| `03_review/` | reviewer → `output/review.md` (runs in parallel with 04) |
| `04_test/` | tester → `output/test-report.md` (runs in parallel with 03) |
| `_tools/` | scripts; `python3 -I _tools/links.py` checks every link and input path |
| `src/`, `tests/`, `pyproject.toml` | the product code (created in 02) |

Deliberate break from ICM layout: product code lives at the repo root, not in `02_build/output/`, because pipx, pytest and CI expect it there. `02_build/output/` holds only task notes.

## Route by what just happened

| If | Go to | Then stop at |
|---|---|---|
| starting, or the SOW changed | [01_architecture](01_architecture/CONTEXT.md) | design + tasks checked |
| design checked | [02_build](02_build/CONTEXT.md), one implementer per task | task tests green |
| a build round finished | [03_review](03_review/CONTEXT.md) + [04_test](04_test/CONTEXT.md) in parallel | both `check.md` say pass |
| review or tests failed | back to 02 with the findings file | re-run 03 + 04; after 3 rounds ask the owner |
| asked for status | scan `*/output/` and every `check.md` | report what exists |

## Current state

- 00_brief: SOW received 2026-12-11, plus [addendum](00_brief/addendum-2026-12-11.md) (demo look, plant species, public GitHub repo).
- 01_architecture: pass 2026-12-11 (`01_architecture/output/check.md`).
- 02_build: T01-T09 built; fix round F01 (3 native crashes + review findings, 3 rounds) done.
- 03_review: pass (round 4, owner approved an extra fix round for the nits).
- 04_test: pass (`04_test/output/test-report.md`); manual checks M1-M7 there wait for the owner.
- v1.1 (branch `feature/v1.1-garden-events`): T10 contract sync to rev. 2.3, T11 `garden` events. Review pass (round 2), tests pass, manual M8-M10 open. Waits for the owner to approve the push.

## Rules

- Nothing moves to the next stage until the last one's check passes. Agents never push or merge; the owner does.
- Git: the owner is the only author. No AI mention or co-author trailers in commits or PRs.
- Tests are offline; never read the owner's real state, config or event log from tests.
