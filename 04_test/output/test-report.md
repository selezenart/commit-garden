# Test report - build round 1

Verdict: **PASS** (automated). Full suite: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` -> 258 passed, 1 xfailed (3 runs, stable). New file: `tests/test_acceptance.py` (22 tests + 1 xfail). No production code changed.

## Acceptance criteria

| # | Criterion | Tests | Result |
|---|---|---|---|
| 1 | frameless, on top, entry point | test_acceptance::test_ac1_* (flags, translucent, visible, `commit-garden` script); throwaway venv `pip install .` + `commit-garden doctor` exit 0 | PASS (pipx itself not run, equivalent pip install) |
| 2 | goblin commit grows leaf < 2 s | test_ac2_goblin_commit_counted_within_2s_with_default_poll (real controller + watcher, default 2 s poll, goblin-format line, sway + state saved), test_ac2_partial_line_waits_for_newline; test_events, test_qt_adapters | PASS |
| 3 | git scan counts once, never twice | test_ac3_git_scan_counts_once_and_never_twice (real git repo, overlap rescan, goblin short hash of same commit), test_ac3_goblin_first_then_git_full_hash_not_double; test_gitscan | PASS |
| 4 | closed 3 days -> right wilt | test_ac4_closed_three_days_wilt_after_real_restart (state file, restart Dec 8 -> Dec 12 = 0.75), test_ac4_commit_on_gap_day_prevents_wilt_for_that_day; test_model | PASS |
| 5 | drag/size/top/hide, position survives restart | test_ac5_position_scale_top_hidden_survive_restart (saved, reloaded, new controller restores x/y, size, flags, hidden), test_ac5_menu_offers_*; test_widget | PASS (real drag/Spaces: manual M1) |
| 6 | broken/missing files still start with hint | test_ac6_everything_broken_*, _missing_everything_*, _events_path_is_a_directory, _state_dir_unwritable | PASS |
| 7 | README GIF + macOS/Linux/Windows+WSL | test_ac7_readme_sections; test_ac7_gif_file_exists | PARTIAL: README ok; `docs/garden.gif` not recorded yet (xfail, owner action, TODO in README line 6) |
| Add. | 4 species, menu + config `plant` | test_addendum_species_in_menu_config_and_all_render, _config_plant_parses_*, _each_species_has_goldens; test_render, test_species | PASS |
| Add. | species change = confirm + reset, seen kept | test_addendum_species_change_asks_confirm_then_resets_keeps_seen, _declined_confirm_changes_nothing; test_model, test_app | PASS |

## Python 3.9 check
- `ast.parse(feature_version=(3,9))` on every src file: ok (also asserted in test_no_python_310_syntax_or_stdlib).
- Grep for match, zip(strict=), `X | Y` annotations, slots=/kw_only=, TypeAlias, ParamSpec: none. Every module except the three empty `__init__` has `from __future__ import annotations`. `tomllib` is guarded by `sys.version_info >= (3, 11)` with `tomli` fallback (declared in pyproject).
- Runtime import under /usr/bin/python3 (3.9.6) of core/model/state/events: could not complete beyond config.py because `tomli` is not installed there (expected). PySide6 not installed under 3.9, so a real 3.9 run is manual (M5).

## Install check
Throwaway venv (python3.12) under a scratch dir, `pip install .` from a copy of the repo: ok. `commit-garden doctor` with env pointed into scratch: exit 0, prints version, Qt, platform, events (not found), config ok, state, git, author.

## Observation (not a failure)
- After a failed state save at startup, the "could not save state" hint shows only from the next refresh (start() refreshes before save()). Cosmetic.

## Manual items (need a person, real desktop, Linux, Windows)
- M1 macOS: run `commit-garden`; drag the plant, quit, relaunch: same position. Right-click -> Size 2x..6x, Always on top off/on (open a window over it), "Show on all desktops" on, switch Space (Ctrl+Right): plant follows. Tray/menu bar icon: Show/Hide hides and shows it.
- M2 macOS, real goblin: `pipx install .`; in a terminal with prompt-goblin installed, `git commit --allow-empty -m t` in a repo; stopwatch: leaf and sway within 2 s.
- M3 42 Linux, X11 and Wayland: `pip install --user .`, `commit-garden doctor`, `commit-garden`; check transparency (no black box; else `solid_background = true`), always-on-top (X11 only; Wayland shows the hint), position restore on X11, `--install-autostart` then re-login.
- M4 Windows + WSL: install on Windows, set `events_path = '\\wsl$\<Distro>\home\<user>\.local\share\useless-friends\events.jsonl'` (as printed by `commit-garden doctor`), commit inside WSL, verify count within about 2 s (poll fallback), `--install-autostart` creates the Startup .bat.
- M5 Python 3.9: `python3.9 -m venv v && v/bin/pip install . && v/bin/commit-garden doctor`.
- M6 README GIF: record `docs/garden.gif` (owner action).
- M7 Compare `02_build/output/preview-sprout.png` with demo-reference.png (owner glance, per T03).

---

# v1.1 round (T10 + T11, branch feature/v1.1-garden-events)

Verdict: **PASS** (automated). Full suite `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` -> 320 passed, 1 xfailed (xfail = missing `docs/garden.gif`, owner action). New file: `tests/test_acceptance_v11.py` (3 end-to-end tests). No production code changed. Real display and real event log never used (tmp events file via conftest).

| Criterion | Test | Result |
|---|---|---|
| Goblin-format commit appended -> exactly one `garden` grow line in the same file, correct stage/health; reader neither counts it nor loops | test_acceptance_v11::test_goblin_commit_appends_one_garden_grow_line_no_loop (running controller + watcher; 2 commits -> stage 1, 2, health 1.0, 4 lines total after 1 s settle, commits == 2) | PASS |
| Duplicate hash -> nothing | test_acceptance_v11::test_duplicate_hash_appends_nothing; also test_garden_events | PASS |
| Replant -> one event | test_acceptance_v11::test_replant_appends_exactly_one (stage 0, health 1.0); species change in test_garden_events | PASS |
| Line format, triggers, no events on start-up/drag/resize/hide, Wayland/hidden null x/y, modes, Windows no-op, oversized, reader ignores `garden` | test_writer, test_garden_events (T11 author tests) | PASS |
| T10: prompt-goblin integration script, 8 checks | `cd ~/Documents/prompt-goblin && .venv/bin/python -B _tools/integration_commit_garden.py` | PASS 8/8 |

Integration script results: 1 Path agreement PASS; 2 Real commits, command/mood events parsed PASS; 3 Tailing + restart with saved cursor PASS; 4 log_commit_messages=false -> message null PASS; 5 Long/unicode message cut to <4096 bytes PASS; 6 Trim (new inode), no commit counted twice PASS; 7 Concurrency (200 commits while polling) PASS; 8 Contract text diff between the two SOWs PASS. Its own report: `~/Documents/prompt-goblin/04_test/output/integration-commit-garden.md`.

## Manual (v1.1)
- M8 macOS: run `commit-garden` with `USELESS_FRIENDS_EVENTS` pointed at a scratch file; `git commit` in a goblin shell; the file gets one `garden` line whose x, y match the widget centre on screen (Qt logical points), screen name set. Hide the widget, commit: x/y null.
- M9 Linux X11 with scaling, and Wayland: x/y scaled by devicePixelRatio on X11, null on Wayland.
- M10 real goblin glance toward the widget (prompt-goblin side).

## v1.1 manual results (2026-12-11, macOS)

- **M8 real position: pass.** Plant running on the real display (Retina, second screen arrangement). A real `git commit` in a hooked zsh wrote `{"stage":2,"health":1.0,"change":"grow","x":3879,"y":875,"screen":"Built-in Retina Display"}`. CoreGraphics reports the widget window at (3784, 780), 192 x 192 points, centre (3880, 876): within 1 point (Qt `QRect.center()` rounds down for even sizes). Global desktop points, origin top-left of the main display, as the contract says.
- **M10 goblin glance: partial.** The glance is not wired into prompt-goblin's prompt yet (its task T22f, round 12, not built), so no real prompt can glance. Checked instead with prompt-goblin `build/round-11` parts on the real log: `glance.read_garden` read the real `grow` event (x 3879, y 875); `glance.side_for` gave `right` for a window left of the plant and `left` for one right of it; `mood.glance_display` gave `( ^ v ^)` / `(^ v ^ )` over love/happy and kept it pending over sad. Re-run end to end after prompt-goblin T22f lands (its T22g).

## Release polish (T12-T14, 2026-12-11)

Verdict: PASS (CI result itself only after push; Python 3.9 not run).

| Criterion | Check | Result |
|---|---|---|
| T12 deterministic GIF | `make_gif.py` twice to scratch: identical sha256 `908dcc66...`, 76064 bytes, also identical to tracked `docs/garden.gif` (tracked file untouched) | PASS |
| T12 GIF decodes | QImageReader: format gif, 83 frames, 192x216; header GIF89a; size < 1.5 MB | PASS |
| T12 links | `python3 -I _tools/links.py`: 32 files, 23 links, 0 broken | PASS |
| T13 Essentials | fresh Python 3.12 venv, `pip install .[dev]`: PySide6_Essentials 6.12.1 + shiboken6, no PySide6 | PASS |
| T13 doctor, tests | `commit-garden doctor` exit 0; full pytest in that venv: 325 passed (offscreen, COMMIT_GARDEN_HOME / USELESS_FRIENDS_EVENTS / HOME redirected). Venv site-packages 379 MB | PASS |
| T13 Python 3.9 | not available here | NOT RUN (manual / CI) |
| T14 CI YAML | parses (ruby YAML; no actionlint); matrix 3 OS x 3.9/3.12/3.13; steps `pip install -e ".[dev]"`, `python -m pytest -q` match README Development section; QT_QPA_PLATFORM=offscreen; Linux Qt libs step | PASS |
| T14 real run | needs a push to GitHub | MANUAL |

## Browser toy (T15-T21, branch web/browser-toy, 2026-12-12)

Verdict: PASS (real CI run after push; Firefox, Safari, phone and itch.io not run).

| Criterion | Check | Result |
|---|---|---|
| JS unit tests | `node --test "web/test/*.test.mjs"` (Node 24.20) | PASS 42/42 |
| Python | `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` | PASS 337 passed |
| Fixtures fresh | `.venv/bin/python _tools/export_web_fixtures.py --check` | PASS (needs PySide6, so the venv python, not `python3 -I`) |
| Zip deterministic | `python3 -I _tools/build_itch_zip.py` twice | PASS identical sha256 `6ef6eb95...`, 14 files, 15691 bytes; `git status` clean (no dist/ tracked) |
| Served from subfolder | zip unzipped to a scratch folder, served as `/games/cg/index.html` on 127.0.0.1, headless Chrome via DevTools script (scratch, not committed) | PASS 29/29 checks |
| Commit via Enter and via button | typed message + Enter -> "1 commit"; button -> "2 commits"; input cleared | PASS |
| Commit perks up | after "A day passes" and after crispy, a commit raises health word and changes the canvas | PASS |
| 20 commits -> flowers | status "20 commits", `flowerCount(20)` = 4, canvas differs from 2 commits | PASS |
| A day passes x4 -> crispy | "crispy. please commit.", then commit -> "a little thirsty" | PASS |
| Replant / species change dialogs | Replant opens dialog; Esc and Cancel keep the garden; plant change opens dialog, Esc reverts the select, OK resets to 0 commits and keeps the species after reload | PASS |
| Reload keeps state | 20 commits identical status and canvas after reload | PASS |
| Storage blocked | `localStorage` getter throws: footer says the browser does not let the page save, toy still works, no console errors | PASS |
| 360 px | no horizontal scroll (scrollWidth 360), stage 320 css px x DPR 2 = 640 = 10 x 64 | PASS |
| DPR 1.5 | 1000 px wide: canvas 768 = 12 x 64, css 512 | PASS |
| Reduced motion | one distinct frame after a commit (no sway) | PASS |
| Keyboard | Tab reaches msg, commit button, day, replant, plant, GitHub link; computed focus outline present | PASS |
| Console errors / network | none in main flow or blocked-storage flow; 14 requests, all own files under `/games/cg/` | PASS |

Notes: the first driver run had 3 failures that were test-script faults (Escape sent without a key code; "flowers" looked for text the UI does not show). Fixed in the script, no production change. Servers and Chrome were stopped.

### Manual (owner)
- M-W1: open the preview on desktop Firefox and Safari and on a phone (`python3 -m http.server -d web --bind 0.0.0.0 8000`, same Wi-Fi). Compare with `demo-reference.png`: crisp pixels, all buttons work, garden survives reload, Esc closes the dialog.
- M-W2: create the itch.io draft with `web/ITCH.md`, upload `dist/commit-garden-web.zip` (build it first), check the embed (size, mobile, save across reload inside the iframe, GitHub link opens), then publish.
- CI: after push, check the `web` job (Node 24) is green.
