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

As of 2026-12-24: v1.1.0 is released, everything built so far is merged to `main` (#1-#8), and no build round is open.

- 00_brief: SOW received 2026-12-11, plus [addendum](00_brief/addendum-2026-12-11.md) (demo look, plant species, public GitHub repo).
- 01_architecture: pass 2026-12-11 (`01_architecture/output/check.md`); browser toy design in `01_architecture/output/design-web.md`.
- 02_build: all merged. v1 (T01-T09, F01: #1), v1.1 `garden` events (T10-T11: #2), start-up crash fix (#3), release polish (T12-T14: #4), browser toy in `web/` (T15-T21: #5), CI fixes (F02: #6), README links to itch.io and prompt-goblin (#7, #8).
- 03_review: pass; last review was the browser toy, round 3.
- 04_test: pass (`04_test/output/test-report.md`). CI runs the Python tests on Linux, macOS and Windows (3.9, 3.12-3.14) and the browser toy tests.
- Released 2026-12-12: GitHub release `v1.1.0`. The [itch.io page](https://selezenart.itch.io/commit-garden) is public: browser toy, the v1.1.0 wheel as download, install steps. Its files do not update themselves: upload a new zip or wheel there after each release.

Manual checks (list in `04_test/output/test-report.md`):

- Done: M6 (README GIF), M8 (real position on macOS), M-W2 (itch.io page published). M5 (Python 3.9) is covered by CI, except the `doctor` run.
- Partly: M2 (a real commit reaches the plant, seen in M8; the 2 second limit was not timed), M10 (side worked out correctly; the glance in a real prompt is prompt-goblin's open check T22g).
- Open, for the owner: M1 (drag, sizes, Spaces on macOS), M3 and M9 (Linux X11 and Wayland), M4 (Windows with WSL), M7 (compare the preview with the demo), M-W1 (toy in Firefox, Safari and on a phone).

## Rules

- Nothing moves to the next stage until the last one's check passes. Agents never push or merge; the owner does.
- Git: the owner is the only author. No AI mention or co-author trailers in commits or PRs.
- Tests are offline; never read the owner's real state, config or event log from tests.
