# commit-garden - tasks (SOW milestones 1-4 + addendum 2026-12-11)

Design: `01_architecture/output/design.md` (section numbers below refer to it). Every task: Python 3.9
syntax, no new runtime deps, tests offline and isolated (design 3.3), test first, note in
`02_build/output/T{NN}.md`. Test command prefix used below: `T=QT_QPA_PLATFORM=offscreen`.

## Waves (parallelism)

| Wave | Tasks | Why |
|---|---|---|
| 1 | T01 | contract (`core.py`), pyproject, conftest: everyone imports them |
| 2 | T02, T03, T05, T06, T09 in parallel | disjoint files, depend only on T01 |
| 3 | T04, T07 in parallel | T04 needs T03's `plants/base.py`; T07 needs `render.py` |
| 4 | T08 | wires everything |

Two tasks never own the same file. Golden directories are split per species.

---

## Milestone 4 foundation (needed first)

### T01 - scaffold, core types, paths, config, state
- Goal: installable package skeleton and the shared contract (design 2, 3.1-3.3, 4, 5).
- Owns: `pyproject.toml`, `LICENSE` (MIT, owner's name as in prompt-goblin's LICENSE), `src/commit_garden/{__init__,__main__,core,paths,config,state}.py`, empty `src/commit_garden/{plants,sources}/__init__.py`,
  `tests/conftest.py`, `tests/test_{paths,config,state}.py`.
- Depends on: none. parallel: no (wave 1, alone).
- Notes: `__main__.py` imports `app.main` lazily (`from .app import main` inside the run block) so the
  package imports before T08 exists. pyproject: setuptools>=61, `requires-python = ">=3.9"`, deps
  `PySide6`, `tomli; python_version<'3.11'`, optional `dev = ["pytest"]`, script
  `commit-garden = "commit_garden.app:main"`, `[tool.setuptools.packages.find] where = ["src"]`,
  pytest `pythonpath = ["src"]`, `testpaths = ["tests"]`.
- Acceptance:
  - `$T .venv/bin/python -m pytest -q tests/test_paths.py tests/test_config.py tests/test_state.py` passes.
  - Tests cover: path rules per platform incl. XDG overrides, `COMMIT_GARDEN_HOME`, Windows APPDATA/LOCALAPPDATA,
    events env override; config missing / broken TOML / wrong-typed key / bad `plant` / bad `scale` ->
    defaults + hint; `default_config_text()` parses to `Config()`; `ensure_config_file` never overwrites;
    state round trip of every field; atomic save leaves no `.tmp`; broken JSON -> defaults + hint +
    `.broken` file; seen_hashes trimmed to 500; wilt clamped.
  - `.venv/bin/python -m pip install --dry-run --no-deps -e .` (or a `pip wheel --no-deps .` into tmp) succeeds.
- Owner needed: no.

## Milestone 1 - pure model and render

### T02 - growth model
- Goal: `model.py` per design 6, incl. `change_plant` (addendum 3).
- Owns: `src/commit_garden/model.py`, `tests/test_model.py`.
- Depends on: T01. parallel: yes (wave 2).
- Acceptance: `$T .venv/bin/python -m pytest -q tests/test_model.py` passes. Tests cover: stem height
  (0 -> 5, 1 -> 6, 7 -> 14, 18+ -> 30), leaf/flower caps; dedupe short vs full both directions, < 7
  chars rejected, longer hash replaces shorter, cap 500 drops oldest; wilt -0.5 per commit floored at
  0; `evaluate_days` first run (no wilt), one missed day, closed 3 days (+0.75, Dec 8 -> Dec 12 example),
  days with commits not counted, clamp at 1, `wilt_per_day` from config, clock backwards no-op, called
  twice same day no-op; commits made on gap days (ingested before evaluation) prevent wilt; streak ending
  today / yesterday / broken; commits_today; health words at 0.24/0.25/0.5/0.75; `replant` and
  `change_plant` reset commits, wilt, flower count, commits_today and streak to 0 but keep seen_hashes
  (re-applying an old hash is not counted), log cursor and ui; `change_plant` to unknown name is a no-op;
  inputs never mutated; tooltip text incl. first-run line and hints.
- Owner needed: no.

### T03 - render core, pot and sprout + goldens
- Goal: `render`, `scale_image`, `plants/base.py` helpers and the default sprout (design 9.1-9.4, 9.8),
  matching `00_brief/demo-reference.png` (pot, 1 px stem, 3-pixel leaves with dark middle, droop, bend,
  fallen petals by the pot).
- Owns: `src/commit_garden/render.py`, `src/commit_garden/plants/{base,sprout}.py`,
  `tests/test_render.py`, `tests/regen_goldens.py`, `tests/golden/sprout/*.png`.
- Depends on: T01. parallel: yes (wave 2).
- Notes: `regen_goldens.py` holds the case table for all species (T04 adds no cases, it only generates
  its directories by running the script with `--species`); species whose module is missing are skipped.
  `test_render.py` parametrises over PLANTS and skips species without a golden directory, so T04 needs
  no edit to it. Write `02_build/output/preview-sprout.png` (4x contact sheet) for the owner.
- Acceptance:
  - `$T .venv/bin/python -m pytest -q tests/test_render.py` passes.
  - Tests: 48x48 ARGB32, alpha only 0/255, deterministic bytes, pot pixels exactly as 9.2 for every
    plant, `scale_image(img, 4)` is 192x192 with each source pixel a 4x4 block, unknown species ->
    sprout, leaf pixel counts at c7 healthy and droop, no flower colours at c30_w080 but 5 fallen petal
    pixels, sway phase 0 and 1 equal the still image, lean -1 moves only the top third, goldens equal.
  - `$T .venv/bin/python tests/regen_goldens.py --species sprout` reproduces identical files (git diff empty).
- Owner needed: yes, glance at `preview-sprout.png` vs the demo screenshot (c7_w100).

### T04 - species cactus, sunflower, fern + goldens
- Goal: `draw` for the three species per design 9.5-9.7, using only `plants/base.py` helpers.
- Owns: `src/commit_garden/plants/{cactus,sunflower,fern}.py`, `tests/test_species.py` (structural tests
  per species: counts of spines/arms/head pixels/fronds, thresholds 0.35/0.5/0.75),
  `tests/golden/{cactus,sunflower,fern}/*.png`, `02_build/output/preview-species.png`.
- Depends on: T03. parallel: yes (wave 3, with T07). May be split into three implementers (one file +
  one golden dir each, shared `tests/test_species.py` then split into `test_species_<name>.py`).
- Acceptance: `$T .venv/bin/python -m pytest -q tests/test_render.py tests/test_species.py` passes
  (goldens for all four species); regen script reproduces identical files.
- Owner needed: yes, approve `preview-species.png` (design open question 4).

## Milestone 3 - event log reader

### T05 - event log reader (pure)
- Goal: `sources/events.py` per design 7.
- Owns: `src/commit_garden/sources/events.py`, `tests/test_events.py`.
- Depends on: T01. parallel: yes (wave 2).
- Acceptance: `$T .venv/bin/python -m pytest -q tests/test_events.py` passes. Tests (files in tmp_path):
  missing file then created; first run reads all; appends read once; partial last line not consumed then
  completed; truncation (size < offset) restarts at 0; rotation (replace with new inode) restarts at 0;
  inode 0/None skips the inode check; malformed JSON, non-dict, `v: 2`, `v: true`, unknown event,
  non-dict data, bad UTF-8 skipped without stopping later lines; `Z` and `+01:00` timestamps; to_commit:
  short hash lowercased, missing/short/non-hex hash -> None, local day from offset ts, naive ts, missing
  ts uses `now`; cursor for another path resets; a line exactly like prompt-goblin's (SOW 6 example) parses.
- Owner needed: no.

## Milestone 4 - git scan, doctor, autostart

### T06 - git scan
- Goal: `sources/gitscan.py` per design 8.
- Owns: `src/commit_garden/sources/gitscan.py`, `tests/test_gitscan.py`.
- Depends on: T01. parallel: yes (wave 2).
- Acceptance: `$T .venv/bin/python -m pytest -q tests/test_gitscan.py` passes. Tests: exact args;
  parse_log with subjects containing spaces/unicode, empty output, bad lines; `resolve_author` config
  wins, git fallback, failure -> None; scan with a fake `run` covering ok, non-zero exit, missing repo,
  FileNotFoundError, TimeoutExpired; `first_since` = local midnight; one integration test that creates a
  real temp repo with `git init` + a commit (skipped if git missing) and finds it; the code never calls
  git subcommands other than `log` and `config --get` (assert on fake run calls).
- Owner needed: no.

### T09 - doctor, autostart, README
- Goal: design 12.
- Owns: `src/commit_garden/{doctor,autostart}.py`, `tests/test_{doctor,autostart}.py`, `README.md`.
- Depends on: T01. parallel: yes (wave 2).
- Acceptance: `$T .venv/bin/python -m pytest -q tests/test_doctor.py tests/test_autostart.py` passes.
  Tests: `detect_session` for Wayland/X11/macOS/Windows env combos; WSL distro listing and candidate
  paths with fake listdir/exists; report lines with fake run (git missing, author unset, broken config);
  plist is valid (`plistlib.loads`), desktop file has Exec with quoted path containing a space, bat
  content; `autostart_file` per platform; install writes into `tmp_path` home and uninstall removes it
  (returns False when absent). README covers every item in design 12 and has a GIF placeholder
  `docs/demo.gif` (path only).
- Owner needed: yes, manual: Linux X11 + Wayland doctor output, Windows doctor with WSL, autostart on
  each OS, `pip --user` install on a 42 machine.

## Milestone 2 (+ 3, 4 wiring) - widget and app

### T07 - widget and macOS helper
- Goal: design 10.
- Owns: `src/commit_garden/{widget,macos}.py`, `tests/test_widget.py`.
- Depends on: T01, T03. parallel: yes (wave 3).
- Acceptance: `$T .venv/bin/python -m pytest -q tests/test_widget.py` passes. Tests (offscreen, `qapp`):
  `screen_key`, `lean_for`, `clamp_pos`, `default_pos`, `window_flags` (top on/off, Wayland normal
  window); widget size = 48 x scale; `set_view` with an equal view schedules no repaint (count
  paintEvents); `play_sway` timer stops after ~300 ms (spin event loop); simulated drag emits `moved`;
  menu contains Plant (4 entries), Size (4), Always on top, Replant, Open config, Quit; plant and replant
  emit signals only after confirm (patch the confirm helper to return True/False); `macos.set_all_spaces`
  returns False off macOS and never raises.
- Owner needed: yes, manual on macOS: frameless, transparent, top, all Spaces, stays visible when another
  app is active.

### T08 - app: CLI, single instance, tray, controller, Qt source adapters
- Goal: design 7 (adapter), 8 (worker), 11.
- Owns: `src/commit_garden/app.py`, `src/commit_garden/sources/qt_adapters.py`, `tests/test_app.py`,
  `tests/test_qt_adapters.py`.
- Depends on: T02, T03, T05, T06, T07 (T04 and T09 not required: species load by importlib, doctor and
  autostart are imported lazily; tests replace them via `sys.modules` fakes). parallel: no (wave 4).
- Acceptance: `$T .venv/bin/python -m pytest -q` (full suite) passes. Tests: `parse_args` variants;
  dispatch to fake doctor/autostart; single instance (second `try_notify_running` -> True and
  `show_requested` fires); EventLogWatcher emits within 2.5 s after a line is appended (acceptance 2);
  GitScanWorker with a fake scan function delivers ScanResult on the GUI thread; controller with
  injected clock: commit event -> commits +1, sway started, state saved; same commit from git (full
  hash) not counted again (acceptance 3); start after "3 days closed" state shows wilt 0.75 (acceptance
  4); broken config + broken state + missing events file -> starts and tooltip has hints (acceptance 6);
  day change at midnight via `on_tick`; plant change resets and persists; position saved on `moved`.
  Manual smoke: `.venv/bin/python -m commit_garden` shows the plant; second launch exits and focuses.
- Owner needed: yes, end-to-end with prompt-goblin (`git commit` -> leaf within 2 s), tray hide/show,
  restart keeps position and size.

---

## Out of scope
Milestone 5 (garden events, mood reactions, watering can). Creating/pushing the public GitHub repo
(addendum 4): owner's action after review passes.

---

## v1.1 (owner-approved 2026-12-11, handed over from prompt-goblin T25 / T22b)

### T10 - sync the event contract (prompt-goblin T25) - done
- `00_brief/SOW.md` "Shared event log" section replaced word for word with prompt-goblin SOW §6 rev. 2.3, plus a rev. 2.3 note at the top.
- Acceptance: from the prompt-goblin checkout, `.venv/bin/python -B _tools/integration_commit_garden.py` reports check 8 PASS.

### T11 - commit-garden writes `garden` events (prompt-goblin T22b)
- Goal: append one `garden` event to the shared log when the plant visibly changes, so the goblin can glance toward the widget.
- Reference (read-only, never edit that repo): prompt-goblin `00_brief/SOW.md` §6 and `01_architecture/output/design-v1.1.md` §A.1. Our contract: `00_brief/SOW.md`, "Shared event log".
- Owns: new `src/commit_garden/sources/writer.py` (pure writer: path rule, 0700 folder / 0600 file, O_APPEND, one `write()` per line under 4 KB, no trim, no-op on Windows, never raises), `src/commit_garden/app.py` (call sites only), `src/commit_garden/widget.py` (only a pure helper that returns centre x, y and screen name, or None on Wayland / hidden), new `tests/test_writer.py`, new `tests/test_garden_events.py`.
- When (exactly one event each): a new commit counted -> `change: "grow"`; day evaluation raises wilt -> `"wilt"`; Replant -> `"replant"`; changing the species also resets the plant -> `"replant"` (orchestrator decision). Never on start-up, drag, resize, hide/show, or for a hash already seen. Several commits counted in one poll write one event per counted commit.
- Fields: `stage = model.leaf_count(commits)`, `health = round(1 - wilt, 2)`, `x`, `y` = `frameGeometry().center()` in global coordinates (macOS: Qt logical points; X11: multiply by the screen's devicePixelRatio when Qt scaling is on), both null on Wayland and while hidden; `screen = QScreen.name()` or null. `source = "commit-garden"`, `v = 1`, `ts` local ISO 8601 with offset, seconds precision.
- Our reader keeps ignoring `garden` (`KNOWN_EVENTS` stays `("commit", "mood")`).
- Acceptance: `.venv/bin/python -m pytest -q` passes (offscreen by default). Tests: line format and JSON shape; each trigger writes exactly one line; start-up, drag, resize, hide/show and duplicate hashes write none; Wayland and hidden give x/y null; folder/file modes; Windows no-op; oversized line not written; reader ignores `garden`; the prompt-goblin integration script still passes all 8 checks.

---

## Release polish (owner-approved 2026-12-11)

Three parallel tasks, disjoint files. Branch `polish/release-prep` from `main`.

### T12 - README GIF rendered from the real drawing code
- Goal: `docs/garden.gif` exists and the README GIF link resolves; the xfail for it turns into a pass.
- Owns: new `_tools/make_gif.py`, new `docs/garden.gif`, the test that is currently xfailed for the GIF (remove the xfail only).
- How: render frames with `commit_garden.render` (offscreen Qt), no screen recording. Sequence: sprout from 0 to ~20 commits growing (a sway on each new leaf), then a few days without commits wilting to crispy with fallen petals, then a commit perking it up; then a short strip of cactus, sunflower and fern. Transparent background is not reliable in GIF viewers: use a solid dark background close to the demo (`#2b2236`). Integer scale 4x, nearest neighbour. Write GIF89a with a small stdlib-only encoder in the script (palette < 256 colours, LZW, looping NETSCAPE block): no new dependencies. Deterministic: same input gives byte-identical output. Keep the file under ~1.5 MB.
- Acceptance: `.venv/bin/python _tools/make_gif.py` writes `docs/garden.gif`; running it twice gives identical bytes; the GIF opens in macOS Preview / a browser (check by decoding it back with Qt `QImageReader` or `QMovie`, frame count > 1); `python3 -I _tools/links.py` passes; full pytest passes with no xfail.

### T13 - smaller install and release metadata
- Goal: depend on `PySide6-Essentials` instead of `PySide6`; add release metadata; version `1.1.0`.
- Owns: `pyproject.toml`, `src/commit_garden/__init__.py` (version), `README.md` (install notes only: size, Essentials), any test that pins the version.
- Check first that the code uses only modules shipped in PySide6-Essentials (QtCore, QtGui, QtWidgets, QtNetwork for QLocalServer/QLocalSocket). Add `[project.urls]` (Homepage/Source/Issues on github.com/selezenart/commit-garden), `classifiers` (MIT, Python 3.9-3.14, macOS/Linux/Windows, Environment :: X11 Applications :: Qt / MacOS X), `keywords`, `authors = [{ name = "selezenart" }]` (no email).
- Acceptance: in a fresh throwaway venv in the scratch dir: `pip install .` pulls `PySide6-Essentials`, not `PySide6`; installed size reported; `commit-garden doctor` exits 0; full pytest in that venv passes (offscreen). Also a real Python 3.9 run if one is available (`uv python find 3.9` / pyenv); if not, say so.

### T14 - CI
- Goal: GitHub Actions runs the test suite on push and pull request.
- Owns: new `.github/workflows/ci.yml`, README badge line only (top of `README.md`, coordinate: T13 edits only the install section).
- Matrix: ubuntu-latest, macos-latest, windows-latest x Python 3.9 and 3.12 (plus 3.13). `QT_QPA_PLATFORM=offscreen`; on Ubuntu install the Qt runtime libs needed by offscreen (`libegl1`, `libxkbcommon0`, `libgl1`, `libfontconfig1`, `libdbus-1-3` or whatever PySide6-Essentials needs). `pip install -e ".[dev]"`, `python -m pytest -q`. Tests that are POSIX-only (file modes, pty) must already skip on Windows; if some do not, mark them with a skip on `sys.platform == "win32"` and list them in the note (owning those test lines only).
- Acceptance: `actionlint` if available, else YAML parses; workflow cannot run locally, so the real result comes after the push (note says so).

---

## Browser toy (itch.io), design: [design-web.md](design-web.md)

Branch `feature/web-toy` from `main`. Every task: no npm deps, no network, no names/emails/absolute
paths in committed files. JS tests run from the repo root with Node 24:
`node --test "web/test/*.test.mjs"` (a single file: `node --test web/test/<name>.test.mjs`).
Python: `.venv/bin/python -m pytest -q` (offscreen by default).

Waves (files are disjoint inside a wave):
- Wave A, parallel: T15 fixtures, T18 scene + font, T20 itch packaging.
- Wave B, parallel (need T15's fixtures to pass acceptance): T16 model + storage + toy, T17 render port.
  T16/T17 may start in wave A against the fixture shape in design-web 8.2/8.3; their acceptance runs
  once T15 is merged.
- Wave C: T19 page (needs T16, T17, T18), T21 CI (needs T15-T17). T19 and T21 are parallel.

### T15 - Python fixture exporter
- Goal: design-web 8.1-8.3. Committed JSON that the JS ports must match.
- Owns: new `_tools/export_web_fixtures.py`, new `web/test/fixtures/render.json`,
  new `web/test/fixtures/model.json`, new `tests/test_web_fixtures.py`.
- Interface: CLI `[--check]`; importable `build_render_fixture() -> dict`, `build_model_fixture() -> dict`;
  JSON shapes exactly as design-web 8.2 / 8.3 (camelCase snapshot keys, per-case palette, `.` + `0-9a-zA-Z`).
  Imports `CASES` from `tests/regen_goldens.py` (by path), does not copy it. Python 3.9 syntax.
- Depends on: none. parallel: yes.
- Acceptance: `.venv/bin/python _tools/export_web_fixtures.py` writes both files; running it again
  leaves `git diff --stat web/test/fixtures` empty; `--check` exits 0, and exits 1 after editing one
  pixel char in `render.json` by hand (then restore); `tests/test_web_fixtures.py` asserts the
  committed files equal `build_*_fixture()` (parsed JSON), every render case has 48 rows of 48 chars,
  palette < 62, the case list covers all 4 species with the 11 golden cases each, and the model
  fixture contains the scenarios listed in design-web 8.3 (by name); full pytest passes.
  `grep -nE '/Users/|/home/|@[a-z0-9-]+\.[a-z]+' web/test/fixtures/*.json` finds nothing.
- Owner needed: no.

### T16 - JS model, storage and toy controller
- Goal: design-web 4, 5, 6.
- Owns: new `web/js/model.js`, `web/js/storage.js`, `web/js/toy.js`, `web/package.json`,
  `web/test/model.test.mjs`, `web/test/storage.test.mjs`, `web/test/toy.test.mjs`.
- Interface: exactly the exports in design-web 4-6 (names, parameters, return shapes, constants).
- Depends on: T15 (fixture `model.json`) for acceptance. parallel: yes with T17, T18, T20.
- Acceptance: `node --test web/test/model.test.mjs web/test/storage.test.mjs web/test/toy.test.mjs`
  passes. Tests: every `model.json` scenario snapshot equal (design-web 8.4); inputs never mutated
  (deep-frozen garden); storage: null storage, throwing `getItem`/`setItem`, missing key, bad JSON,
  `v: 2`, a non-object, and each field invalid in turn (wrong type, negative commits, wilt 7, bad date
  "2026-02-30", uppercase/short hashes, 600 hashes, 450 days) -> sanitized as specified, never
  throws; `saveToy` false on quota error; round trip load(save(x)) == x. Toy (fake storage, fixed
  `now`, counter `makeHash`): start evaluates days; commit with empty message uses "wip", is saved,
  sets last message; 3 x `dayPasses()` with no commits -> wilt 0.75 and "crispy" after the 4th;
  commit after that lowers wilt by 0.5; `replant` keeps seen hashes; `changePlant` same/unknown is a
  no-op; real date advancing in `now` + `refresh()` wilts; status `line` "1 commit · thriving" and
  "7 commits · crispy. please commit."; `detail` omits the health line.
- Owner needed: no.

### T17 - JS render port (all four species)
- Goal: design-web 7: the same 48x48 pixels as the Python renderer.
- Owns: new `web/js/render/{base,sprout,cactus,sunflower,fern,index}.js`, `web/test/render.test.mjs`.
- Interface: design-web 7 exports. Imports `stemHeight`, `leafCount`, `flowerCount` from
  `web/js/model.js` (T16). If T16 is not merged yet, the implementer may add a temporary local copy
  of those three one-liners inside `base.js` and switch to the import before review (note it).
- Depends on: T15 (fixture `render.json`) for acceptance; T16 for the final import. parallel: yes.
- Acceptance: `node --test web/test/render.test.mjs` passes: every fixture case pixel-identical
  (failure message names case, differing count, first 5 pixels); unknown species == sprout; two
  renders identical; `Canvas.set` ignores out-of-bounds; no `Math.random`, `Date`, `Math.round` or
  `document` in `web/js/render/` (`grep -rnE 'Math\.random|Date|Math\.round|document' web/js/render`
  finds nothing). If a sway case differs only at an x.5 boundary (design-web R1), stop and report.
- Owner needed: no.

### T18 - scene and pixel font
- Goal: design-web 10, 11.
- Owns: new `web/js/scene.js`, `web/js/font.js`, `web/test/scene.test.mjs`, `web/test/font.test.mjs`.
- Interface: design-web 10.1 / 11 exports. `composeScene` takes any object with `get(x, y)`
  returning -1 or `0xRRGGBB` (the T17 `Canvas`); tests use a tiny fake, so no dependency on T17.
  `lerpRgb` for the sky: local copy of the one-line formula is fine (no import from render/ to keep
  the wave parallel) - or import from `render/base.js` once T17 is merged.
- Depends on: none. parallel: yes.
- Acceptance: `node --test web/test/scene.test.mjs web/test/font.test.mjs` passes. Tests:
  `composeScene` length 64*56*4, all alpha 255, sky top/bottom rows and ground colours, every star
  pixel, a plant pixel overwrites at (PLANT_X + x, PLANT_Y + y), transparent plant pixels do not;
  `fitScale` for (336, 500, 3) -> 15, (336, 500, 1) -> 5, (20, 20, 1) -> 1, (1000, 300, 2) ->
  floor(600/56) = 10, dpr 1.5 cases give integers; `textMask("Commit garden")` height 9, width = sum
  of glyph widths + gaps, every glyph rectangular and only `#`/`.`, unknown char -> 3 px space.
- Owner needed: no.

### T19 - page: HTML, CSS, DOM wiring
- Goal: design-web 9 (and 10.2 painting): the playable toy matching `demo-reference.png`.
- Owns: new `web/index.html`, `web/style.css`, `web/js/app.js`.
- Interface: uses only the exports of T16 (`createToy`), T17 (`render`), T18 (`composeScene`,
  `fitScale`, `SCENE_W`, `SCENE_H`, `textMask`). No game logic in `app.js`.
- Depends on: T16, T17, T18. parallel: yes with T21.
- Acceptance: `node --test "web/test/*.test.mjs"` still passes; `python3 -m http.server -d web 8000`
  and open http://localhost:8000 in a desktop browser: no console errors, no network requests other
  than the page's own files (DevTools network tab); the HTML validates structurally (every control
  labelled, one `h1`, `lang="en"`); `grep -rnE 'https?://' web/index.html web/style.css web/js`
  shows only the GitHub repo URL. Manual checks for the implementer (headless OK, describe results in
  the note): commit via Enter and via button grows a leaf and sways; with reduced motion emulated no
  sway; "A day passes" x4 -> "crispy. please commit." and brown plant; Replant and plant change show
  the dialog, Cancel/Esc change nothing (select reverts); reload keeps the garden; storage blocked
  (DevTools or a stub) -> footer message and the toy still works; Tab order reaches every control
  with a visible focus ring; at 360 px width no horizontal scroll and the stage is integer-scaled and
  crisp; DPR 1, 2 and 1.5 emulation crisp.
- Owner needed: yes, M-W1 (below).

### T20 - itch.io zip tool and page kit
- Goal: design-web 12.
- Owns: new `_tools/build_itch_zip.py`, `web/ITCH.md`, `tests/test_build_itch_zip.py`.
- Interface: `build_zip(web_dir: Path, out: Path) -> List[str]` (returns the zip entry names; raises
  `ValueError` naming file and line on a forbidden string) plus the CLI `[--out PATH]`, default
  `dist/commit-garden-web.zip`. Python 3.9 syntax, stdlib only.
- Depends on: none (tests build a fake `web/` tree in `tmp_path`). parallel: yes.
- Acceptance: `.venv/bin/python -m pytest -q tests/test_build_itch_zip.py` passes: only
  index.html/style.css/js/**.js included, `index.html` at the zip root, `test/`, `package.json`,
  `ITCH.md`, dotfiles excluded; two builds byte-identical; a file containing `https://example.com`,
  `/Users/x`, `/home/x` or `a@b.co` is rejected; the GitHub repo URL is allowed. Full pytest passes.
  `python3 -I _tools/links.py` passes (ITCH.md links). After T19 exists:
  `.venv/bin/python _tools/build_itch_zip.py` prints path, count, size, and `git status` shows no
  `dist/` file.
- Owner needed: yes, M-W2 (below).

### T21 - CI runs the JS tests
- Goal: GitHub Actions runs `node --test` on push / PR; fixture freshness is already in pytest (T15).
- Owns: `.github/workflows/ci.yml` (new job `web` only; the existing `test` job unchanged),
  `README.md` (one short "Browser toy" line under the existing intro: what it is, link to
  `web/ITCH.md`; itch URL added later by the owner).
- Job: `ubuntu-latest`, `actions/checkout@v4`, `actions/setup-node@v4` with `node-version: 24`,
  `node --test "web/test/*.test.mjs"`, timeout 10 min.
- Depends on: T15, T16, T17 (test files must exist). parallel: yes with T19.
- Acceptance: `actionlint` if available, else
  `ruby -ryaml -e 'YAML.load_file(ARGV[0])' .github/workflows/ci.yml` exits 0 (say which); the `node --test` command from the job passes
  locally; `python3 -I _tools/links.py` passes. Real result after push (note says so).
- Owner needed: no.

### Manual checks for the owner (browser toy)
- M-W1 (T19): open the local preview on a phone (same Wi-Fi, `http.server --bind 0.0.0.0`) and on
  desktop Safari/Chrome/Firefox: looks like `demo-reference.png`, crisp pixels, all buttons work,
  garden survives reload.
- M-W2 (T20): create the itch.io page with `web/ITCH.md`, upload `dist/commit-garden-web.zip` as a
  draft, check the embed (size, mobile, saving across reload inside the iframe, the GitHub link
  opens), then publish.
