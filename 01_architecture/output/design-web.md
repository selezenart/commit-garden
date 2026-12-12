# commit-garden - browser toy for itch.io (design)

Inputs: [SOW](../../00_brief/SOW.md) sections 4-5, [addendum](../../00_brief/addendum-2026-12-11.md),
`00_brief/demo-reference.png`, [design.md](design.md) sections 6 (model) and 9 (rendering).
Python sources ported: `src/commit_garden/model.py`, `render.py`, `plants/{base,sprout,cactus,sunflower,fern}.py`.

## 1. Goal and non-goals

Goal: a self-contained browser toy in `web/` that looks and behaves like the desktop plant: the same
48x48 pixels for all four species, the same growth/wilt rules, on the demo's night-sky scene. Visitors
"commit" by typing a message, let days pass, replant and switch species. State lives in localStorage.
The itch.io upload is a zip of the runtime files of `web/`.

Non-goals: reading git, the event log or anything outside the page; network calls of any kind (no
fonts, CDNs, analytics); a build step or npm dependencies; drag, size menu, tray, always-on-top,
garden events, lean (the toy never leans: `lean = 0`); config tuning (`wilt_per_day` fixed at 0.25).

## 2. Decided (orchestrator)

- Plain HTML + CSS + vanilla JS ES modules, no build step, no deps. Entry `web/index.html`.
- `_tools/build_itch_zip.py` (stdlib) zips the runtime files of `web/` into git-ignored `dist/`
  (`dist/` is already in `.gitignore`).
- Agreement with Python is proven by tests: `_tools/export_web_fixtures.py` (offscreen Qt) writes
  committed JSON fixtures; `node --test` (Node 24, no npm deps) compares the JS port pixel for pixel
  and state for state.
- Footer link "Get the real desktop widget" -> https://github.com/selezenart/commit-garden, MIT.
- Privacy: no names, emails, absolute paths, no analytics.

## 3. Layout

```
web/
  index.html            entry; markup only, loads js/app.js as type="module"
  style.css             page styles (dark theme from the demo)
  package.json          {"private": true, "type": "module"}  (Node only, so .js = ESM; not zipped)
  ITCH.md               itch.io page kit (not zipped)
  js/
    model.js            port of model.py (pure)
    storage.js          versioned, tolerant localStorage load/save (pure, storage injected)
    toy.js              toy controller: virtual day, commit/day/replant/change (pure, DOM-free)
    render/
      base.js           port of plants/base.py: Canvas, palette, lerp, pot, offsets
      sprout.js cactus.js sunflower.js fern.js   ports of plants/<species>.py
      index.js          render(view, phase) dispatch (port of render.py)
    scene.js            night sky, stars, ground, composition, integer fit scale (pure)
    font.js             bitmap pixel font for the title (pure)
    app.js              DOM wiring only (events, canvas paint, dialog, sway loop)
  test/                 not zipped
    model.test.mjs  storage.test.mjs  toy.test.mjs  render.test.mjs  scene.test.mjs  font.test.mjs
    fixtures/model.json  fixtures/render.json     written by _tools/export_web_fixtures.py
_tools/export_web_fixtures.py   Python -> JSON fixtures (+ --check)
_tools/build_itch_zip.py        web/ -> dist/commit-garden-web.zip
tests/test_web_fixtures.py      pytest: committed fixtures equal a fresh export
tests/test_build_itch_zip.py    pytest: zip content rules
```

All JS files use `.js` (served as `text/javascript` everywhere, unlike `.mjs`). Node sees them as ESM
through `web/package.json`. Tests import with relative paths (`../js/model.js`).
Run all JS tests: `node --test "web/test/*.test.mjs"` from the repo root.

Local preview: ES modules do not load from `file://`; use `python3 -m http.server -d web 8000`.

## 4. Model port (`web/js/model.js`)

Line-by-line port of `model.py`. Dates are ISO strings `"YYYY-MM-DD"` everywhere (Python `date`
objects become strings); day arithmetic via `addDays` in UTC so DST never shifts a day.

```js
export const PLANTS = ["sprout", "cactus", "sunflower", "fern"];
export const DEFAULT_PLANT = "sprout";
export const MAX_SEEN = 500, MAX_DAYS = 400, MIN_HASH = 7;
export const WILT_PER_COMMIT = 0.5, WILT_PER_DAY = 0.25;

/** @typedef {{plant: string|null, commits: number, wilt: number, lastDayEvaluated: string|null,
 *   dayCounts: Object<string, number>, seenHashes: string[], lastMessage: string, lastRepo: string}} Garden */
/** @typedef {{hash: string, day: string, message: string, repo: string}} Commit */
/** @typedef {{plant: string, commits: number, wilt: number, lean: number}} PlantView */

export function freshGarden(): Garden               // all defaults as GardenState() (plant null)
export function addDays(iso: string, n: number): string
export function round6(x: number): number           // Math.round(x * 1e6) / 1e6 (see risk R2)
export function stemHeight(commits): number
export function leafCount(commits): number
export function flowerCount(commits): number
export function healthWord(wilt): string
export function sameCommit(a, b): boolean
export function isSeen(h, seen): boolean
export function applyCommit(g: Garden, c: Commit): {garden: Garden, counted: boolean}
export function evaluateDays(g: Garden, today: string, wiltPerDay = WILT_PER_DAY): Garden
export function commitsToday(g, today): number
export function streak(g, today): number
export function replant(g, today): Garden
export function changePlant(g, plant, today): Garden
export function plantView(g, lean = 0): PlantView   // plant = g.plant || DEFAULT_PLANT, unknown -> sprout
export function tooltipText(g, today): string       // tooltip_text with no hints, no_sources = false
```

Rules: exactly design.md section 6 and `model.py`. Port notes:
- Never mutate inputs: copy `dayCounts` (`{...}`) and `seenHashes` (`slice`).
- Integer division: `Math.floor(a / b)` (all operands are non-negative here).
- `dayCounts` trim: sort keys as strings (ISO sorts by date), keep the newest MAX_DAYS.
- `tooltipText` message cut counts code points like Python: `[...msg]`, cut to 59 + "…" when > 60.
- Strings "·" (U+00B7) and "…" (U+2026) exactly as in Python.

## 5. Storage (`web/js/storage.js`)

```js
export const STORAGE_KEY = "commit-garden.toy";
export const STORAGE_VERSION = 1;
/** @typedef {{garden: Garden, dayOffset: number}} ToyRecord */
export function sanitizeGarden(raw: unknown): Garden
export function loadToy(storage: Storage|null): {record: ToyRecord, persisted: boolean}
export function saveToy(storage: Storage|null, record: ToyRecord): boolean   // false if not saved
```

Stored JSON: `{"v": 1, "garden": {<Garden fields>}, "dayOffset": <int>}`.
- `loadToy`: `storage` null, `getItem` throws, missing key, JSON parse error, not an object, or
  `v !== 1` -> fresh record (`freshGarden()`, dayOffset 0). `persisted` = storage usable (a
  `setItem`/`removeItem` probe on a test key succeeded).
- `sanitizeGarden` keeps each valid field and defaults each invalid one, never throws:
  plant in PLANTS else null; commits non-negative safe integer else 0; wilt finite, clamped to [0, 1],
  `round6`; lastDayEvaluated ISO date string (regex `^\d{4}-\d{2}-\d{2}$` and a real date) else null;
  dayCounts only ISO keys with positive integer values, newest MAX_DAYS; seenHashes only strings of
  7..40 lowercase hex, newest MAX_SEEN; lastMessage/lastRepo strings cut to 200 code points else "".
- `dayOffset`: integer 0..100000 else 0.
- `saveToy` wraps `setItem` in try/catch (quota, Safari private mode, sandboxed iframe) -> false.

## 6. Toy controller (`web/js/toy.js`)

DOM-free so Node tests drive it. The toy's "today" = real local date + `dayOffset` (so the plant also
wilts for real days between visits, like the widget, and "A day passes" adds one day).

```js
export const TOY_REPO = "toy";
export const DEFAULT_MESSAGE = "wip";
export function localDate(d: Date): string          // local Y-M-D of d as ISO
export function randomHash(): string                // 40 hex chars from crypto.getRandomValues
export function createToy({storage = null, now = () => new Date(), makeHash = randomHash} = {}): Toy

/** Toy methods (each that changes state saves it; all return the status after the action):
 *  today(): string
 *  garden(): Garden
 *  persisted(): boolean
 *  view(): PlantView                                  // plantView(garden, 0)
 *  refresh(): Status                                  // re-evaluate days (real midnight passed)
 *  commit(message: string): Status & {counted: boolean}
 *  dayPasses(): Status
 *  replant(): Status
 *  changePlant(name: string): Status                  // same plant or unknown -> no change
 *  status(): Status
 */
/** @typedef {{line: string, detail: string, tooltip: string}} Status */
```

- `createToy`: `loadToy(storage)`, then `evaluateDays(garden, today())`, save.
- `commit(message)`: trim; empty -> DEFAULT_MESSAGE; cut to 200 code points; first `refresh()`;
  `applyCommit(g, {hash: makeHash(), day: today(), message, repo: TOY_REPO})`.
  With random 40-hex hashes `counted` is always true in practice; the dedupe path still exists.
- `dayPasses()`: `dayOffset += 1`, then `evaluateDays(g, today())` (wilt +0.25 when the day that just
  ended had no commit, per the model).
- `replant()` -> `replant(g, today())`; `changePlant(name)` -> `changePlant(g, name, today())`.
  Confirmation is the UI's job (section 9).
- `status()`:
  - `line` = `"<N> commit<s> · <healthWord>"` (demo: `7 commits · crispy. please commit.`, `1 commit`).
  - `tooltip` = `tooltipText(g, today())`.
  - `detail` = tooltip lines without the health line (line 2), joined with "\n".

## 7. Render port (`web/js/render/`)

Line-by-line port of `plants/base.py`, the four species and `render.py`. Same constant names
(`RIM`, `BODY`, ... `FIDDLE`, `FALLEN_SPOTS`, sprout `FLOWER_LEAVES`, fern `DIRS`/`SCALES`).
Colours are plain numbers `0xRRGGBB`.

```js
// base.js
export const SIZE = 48;
export class Canvas {
  constructor()                       // this.pixels = new Int32Array(48 * 48).fill(-1)  (-1 = transparent)
  set(x, y, rgb)                      // out of bounds ignored; stores rgb & 0xFFFFFF
  get(x, y): number                   // -1 or 0xRRGGBB
}
export function floorDiv(a, b): number               // Math.floor(a / b)
export function roundHalfUp(x): number               // Math.floor(x + 0.5)
export function lerpRgb(a, b, t): number
export function drawPot(c)
export function drawFallenPetals(c, count, rgb)
export function swayOffset(k, h, phase): number
export function bendOffset(k, h, wilt): number
export function leanOffset(k, h, lean): number
export function stemX(k, h, wilt, lean, phase): number
export function wilted(rgb, wilt, dark = false): number
export function plusShape(x, y): [number, number][]
export { stemHeight, leafCount, flowerCount } from "../model.js";
// sprout.js / cactus.js / sunflower.js / fern.js
export function draw(c: Canvas, view: PlantView, swayPhase: number): void
//   plus the same helpers Python exposes: cactus bodyHeight, sunflower headRadius,
//   fern frondCount / frondLength / frondPixels
// index.js
export function render(view: PlantView, swayPhase = 0): Canvas   // drawPot, then species draw (unknown -> sprout)
```

Port notes (these are where ports usually drift):
- Python `//` -> `floorDiv`; `int(math.floor(...))` -> `Math.floor`; `round_half_up` -> `roundHalfUp`
  everywhere (one function, same formula as Python; never `Math.round` or `toFixed`).
- Python `range(a, b)` end-exclusive; `range(-e, e + 1)` inclusive of e.
- sprout `tips` is a dict keyed by leaf index (`FLOWER_LEAVES[j-1] in tips`) -> `Map` or object.
- cactus/sunflower/fern `put` only draws rows `y <= 39`; sprout uses `c.set` directly.
- Bit ops on colours are 32-bit signed in JS; colours stay below 2^24 so `>>`, `&`, `|` are safe.
- No randomness, no clock, no `Math.round`, no canvas 2D API in render code.

## 8. Fixtures and agreement tests

### 8.1 `_tools/export_web_fixtures.py`
Stdlib + the package (`sys.path` insert of `src/`, `QT_QPA_PLATFORM=offscreen`, a `QApplication` like
`tests/regen_goldens.py`). Python 3.9 compatible syntax (CI matrix).

```
python _tools/export_web_fixtures.py            # writes web/test/fixtures/{model,render}.json
python _tools/export_web_fixtures.py --check    # exit 1 and name the stale file if a fresh export differs
```
Also importable: `build_render_fixture() -> dict`, `build_model_fixture() -> dict` (used by the pytest).
Output: `json.dumps(obj, indent=1, ensure_ascii=False, sort_keys=False) + "\n"`, UTF-8, deterministic.
Comparison (`--check`, pytest) is on parsed JSON, so CRLF checkouts on Windows do not fail.

### 8.2 `web/test/fixtures/render.json`
```json
{
 "version": 1,
 "size": 48,
 "cases": [
  {
   "name": "sprout/c7_w100",
   "view": {"plant": "sprout", "commits": 7, "wilt": 1.0, "lean": 0},
   "phase": 0.0,
   "palette": ["c56a45", "4a2e1c", "..."],
   "rows": ["................................................", "...48 strings of 48 chars..."]
  }
 ]
}
```
- One palette per case (lowercase `rrggbb`, in order of first appearance scanning rows top to bottom,
  left to right). Pixel char: `.` = transparent (alpha 0), else the palette index written with the
  alphabet `0-9a-zA-Z` (62 max; the exporter asserts fewer). Alpha other than 0/255 -> exporter fails.
- Cases, for each species in `PLANTS` order (names `<species>/<case>`):
  1. the 11 golden cases of `tests/regen_goldens.py` `CASES` (import it, do not copy it);
  2. `c<N>` for N = 0..30 at wilt 0 not already in 1 (every growth step);
  3. `c14_w025`, `c14_w050`, `c14_w075`, `c14_w100`, `c30_w050`, `c30_w075`, `c30_w100`
     (thresholds: `> 0.35`, `> 0.5`, `> 0.75` are strict);
  4. sway `c14_sway<P>` and `c30_sway<P>` for P in 010, 050, 075, 090 (phase P/100);
  5. `c14_lean_r` (lean +1), `c30_w060_lean_l` (lean -1 with bend).
  About 55 cases x 4 species, ~0.5 MB: acceptable for a test fixture; not shipped in the zip.

### 8.3 `web/test/fixtures/model.json`
```json
{
 "version": 1,
 "wilt_per_day": 0.25,
 "scenarios": [
  {
   "name": "acceptance4_closed_three_days",
   "start": {"plant": null, "commits": 0, "wilt": 0.0, "lastDayEvaluated": null,
             "dayCounts": {}, "seenHashes": [], "lastMessage": "", "lastRepo": ""},
   "steps": [
    {"op": "evaluate", "today": "2026-12-08"},
    {"op": "commit", "today": "2026-12-08", "hash": "abc1234", "day": "2026-12-08", "message": "m", "repo": "r"},
    {"op": "replant", "today": "2026-12-09"},
    {"op": "change_plant", "today": "2026-12-09", "plant": "cactus"},
    {"op": "evaluate", "today": "2026-12-12"}
   ],
   "expect": [ { "...one snapshot per step, see below..." } ]
  }
 ]
}
```
Start state and ops use the JS field names (camelCase); the exporter maps them to `GardenState`.
Snapshot after each step (computed by Python):
`counted` (bool for commit ops, else null), `commits`, `wilt`, `lastDayEvaluated`, `plant`,
`lastMessage`, `lastRepo`, `dayCountsLen`, `dayCountsTail` (newest 5 as `[key, count]`),
`seenLen`, `seenTail` (newest 3), `commitsToday`, `streak`, `health`, `stemHeight`, `leafCount`,
`flowerCount`, `view` (`plant_view(s, "sprout")` as `{plant, commits, wilt, lean}`), `tooltip`
(`tooltip_text(s, today)`), all with `today` = the step's `today`.
Scenarios (generated in code, deterministic, no randomness):
- fresh plant first evaluate (cursor only); acceptance 4 (last run Dec 8, restart Dec 12 -> +0.75);
- commits on several days, streak with and without a commit today, gap breaks the streak;
- wilt clamps at 1 after many empty days; a commit lowers wilt by 0.5 and clamps at 0;
- duplicate hash, short then long hash (long replaces short, not counted), uppercase hash,
  invalid hashes (6 chars, non-hex);
- replant keeps seen hashes (re-sent old hash not counted); change_plant to each species, to the
  same species (still resets, like Python) and to an unknown name (no change);
- clock going backwards (evaluate with an earlier today -> no change);
- 510 commits (MAX_SEEN trim), 402 distinct commit days (MAX_DAYS trim);
- long message (> 60 code points, includes one emoji) and messages with "·";
- the toy flow: 20 x (commit, day passes) mixes like the toy's buttons produce.

### 8.4 Node tests
- `render.test.mjs`: for every case, decode the fixture rows to an `Int32Array` (-1 or rgb), render in
  JS, compare all 2304 pixels; on failure report case name, count of differing pixels and the first 5
  `(x, y, expected, actual)`. Plus: unknown species renders as sprout; `render` twice is identical.
- `model.test.mjs`: replay every scenario through the JS model, deep-equal each snapshot (wilt with
  `===`; it is `round6`-ed on both sides). Plus: inputs never mutated (deep-freeze the input garden).
- The fixture tests read files with `fs.readFileSync(new URL("./fixtures/x.json", import.meta.url))`.

## 9. Page (`index.html`, `style.css`, `app.js`)

Matches `demo-reference.png`, top to bottom, in one centred column (max-width ~560 px):
1. **Stage**: one `<canvas id="stage">` with the scene (section 10). `role="img"`, `aria-label`
   updated to the status line; `title` = `status.tooltip` (desktop hover).
2. **Title** "Commit garden": a `<h1>` whose visible content is a canvas painted with `font.js`
   (`aria-hidden="true"`), plus the text in a visually-hidden span for screen readers.
3. Intro paragraph (system sans): "Every commit grows a leaf, and every fifth one opens a flower.
   Days without commits make it droop." (no goblin sentence: the toy has no goblin.)
4. **Status line** `<p id="status" aria-live="polite">` in system monospace, bold: `status.line`.
   Below it `<p id="detail">` (smaller, muted): `status.detail` lines (`white-space: pre-line`), so
   phones without hover still see "N commits today · streak D days" and "last: ...".
5. **Commit form** `<form>`: `<label>` (visually hidden) "Commit message" + `<input id="msg"
   maxlength="200" placeholder="fix: norminette tantrum" autocomplete="off">` + `<button
   type="submit">git commit</button>`. Enter submits (native form). After submit the input is cleared
   and keeps focus.
6. **Buttons**: "A day passes", "Replant" (confirm), and a labelled `<select id="plant">` "Plant" with
   sprout / cactus / sunflower / fern.
7. **Footer**: `<a href="https://github.com/selezenart/commit-garden" target="_blank"
   rel="noopener">Get the real desktop widget</a>` · "MIT licensed" · one line "Your garden is saved
   in this browser only." (or, when `persisted()` is false, "This browser does not let the page save;
   the garden resets on reload.").

Confirm: an in-page `<dialog>` with `showModal()` (not `window.confirm`: itch.io's iframe sandbox may
block modals). Texts as the widget: Replant -> "Replant? Your commit count starts again at 0.";
plant change -> "Changing the plant resets your commit count." Buttons "Cancel" (default focus) and
the action ("Replant" / "Change plant"). Esc or Cancel -> nothing changes and the select returns to
the current plant.

`app.js` (DOM only, no logic beyond wiring):
```js
export function start(doc = document, win = window): void   // called at module load when doc exists
```
- `createToy({storage: safeLocalStorage(win)})` where `safeLocalStorage` returns `win.localStorage`
  inside try/catch, else null.
- Paint: `render(toy.view(), phase)` -> `composeScene(canvas)` -> `ImageData` -> offscreen 64x56
  canvas -> `drawImage` onto `#stage` with `imageSmoothingEnabled = false` (section 10.2).
- Sway: when `commit()` returns `counted`, run a `requestAnimationFrame` loop for 300 ms with
  `phase = elapsed / 300`, then repaint at phase 0. Skipped when
  `matchMedia("(prefers-reduced-motion: reduce)").matches` (checked at each commit). New leaves
  appear immediately either way.
- `visibilitychange` to visible and every button action call `toy.refresh()` first, so real midnight
  is noticed without a timer.
- Resize: `ResizeObserver` on the stage container plus `matchMedia("(resolution: <dpr>dppx)")` change
  -> recompute scale and repaint.

CSS: dark page `#221b2e`, panel/stage radius like the demo, text `#e9e2f2`, muted `#b8aecb`, input
background `#15111c`, buttons `#2c2238` with a 2 px border `#3b3049`; visible `:focus-visible`
outline (2 px, `#ffd84a`); buttons min 44 px tall; the form row wraps under 420 px (input full width,
buttons below). No external fonts: `font-family: system-ui, sans-serif` and
`ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`. `@media (prefers-reduced-motion: reduce)`
removes any CSS transitions. Works at 360 px width without horizontal scroll.

## 10. Scene and scaling (`web/js/scene.js`)

### 10.1 Scene (in plant pixels)
```js
export const SCENE_W = 64, SCENE_H = 56;
export const PLANT_X = 8, PLANT_Y = 4;           // plant row 47 (pot base) lands on scene row 51
export const SKY_TOP = 0x2f3d66, SKY_BOTTOM = 0x3a2b4e, GROUND = 0x261f33, STAR = 0xe8e0ff;
export const STARS = [[6,1],[40,2],[29,4],[3,8],[16,6],[23,12],[11,14],[46,16],[58,15],[52,5]];
export function sceneColor(x, y): number                         // background only
export function composeScene(plant: Canvas): Uint8ClampedArray   // SCENE_W*SCENE_H*4 RGBA, alpha 255
export function fitScale(availCssW, availCssH, dpr): number      // device px per scene pixel, >= 1
```
- Sky rows 0..51: `lerpRgb(SKY_TOP, SKY_BOTTOM, y / 51)` (banded vertical gradient, pixel rows).
  Ground rows 52..55: GROUND. Stars: single STAR pixels at `STARS` (fixed, from the demo's layout,
  all above row 20). Then every non-transparent plant pixel overwrites at `(PLANT_X + x, PLANT_Y + y)`.
- The scene is static apart from the plant (no twinkle: nothing to disable for reduced motion).

### 10.2 Integer scaling with crisp pixels
`fitScale = max(1, floor(min(availCssW * dpr / SCENE_W, availCssH * dpr / SCENE_H)))`.
`#stage` backing store = `SCENE_W*n x SCENE_H*n` device pixels; CSS size = backing / dpr. Every scene
pixel is exactly `n x n` device pixels at any devicePixelRatio (1, 1.5, 2, 3), so no blur and no
uneven pixels. `availCssW` = container width; `availCssH` = `min(0.6 * innerHeight, 640)`.
Example: 360 px phone, dpr 3, container 336 px -> n = floor(336*3/64) = 15 -> 320 CSS px wide.
Also set `image-rendering: pixelated` on `#stage` as a belt-and-braces fallback.

## 11. Pixel font (`web/js/font.js`)

```js
export const GLYPH_H = 9;          // rows 0..6 above the baseline, 7..8 descender (g)
export const GLYPHS: Record<string, string[]>;   // only the characters of "Commit garden" + space
export function textMask(text): {w: number, h: number, bits: Uint8Array}   // 1 = ink, 1 px gap between glyphs
```
Each glyph is `GLYPH_H` strings of equal width using `#` and `.`. Chunky style like the demo (2 px
strokes are fine). Unknown characters render as a 3 px space. `app.js` paints the mask on the title
canvas with integer scale (`fitScale`-style rule on the title width) in `#f3ead8`.

## 12. itch.io packaging

`_tools/build_itch_zip.py [--out dist/commit-garden-web.zip]` (stdlib `zipfile`, Python 3.9+):
- Includes `web/index.html`, `web/style.css`, `web/js/**/*.js`, and nothing else (no `test/`,
  `package.json`, `ITCH.md`, dotfiles). Paths inside the zip are relative to `web/` (`index.html` at
  the zip root, as itch.io requires).
- Deterministic: sorted entries, fixed timestamp (1980-01-01), fixed permissions, `ZIP_DEFLATED`.
- Fails (exit 1) if any included file contains `http://` or `https://` other than the GitHub repo URL,
  `/Users/`, `/home/`, or an `@x.y` email-like string; prints the offending file and line.
- Prints the zip path, file count and size. `dist/` is git-ignored.

`web/ITCH.md`: page title ("Commit Garden"), one-line and short description, kind of project HTML,
"This file will be played in the browser", suggested embed size 640 x 900 (portrait; also "Mobile
friendly" on, "Automatically start on page load" on, fullscreen button off), tags (pixel-art, cozy,
git, programming, toy, idle, plants, short), screenshot list (sprout thriving at 30 commits, crispy
sprout with fallen petals, cactus, sunflower, fern, phone width 360), the GitHub link, MIT, and the
upload steps (run the zip tool, upload `dist/commit-garden-web.zip`). No personal data.

## 13. Key decisions (rejected alternatives)

| Decision | Rejected | Why |
|---|---|---|
| Fixture-driven agreement tests (Python renders, JS compares) | Reviewing the port by eye; golden PNGs decoded in Node | Exact proof with zero npm deps; PNG decoding in Node needs zlib + filter code |
| Per-case palette + char rows | RGBA hex per pixel | ~4x smaller, readable diffs in review |
| Today = real local date + `dayOffset` | Pure virtual day counter | Same behaviour as the widget for return visits; one integer of extra state |
| `toy.js` separate from `app.js` | Logic in event handlers | Node can test the whole toy flow without a DOM |
| In-page `<dialog>` confirm | `window.confirm` | itch.io iframe sandbox may block modals |
| Backing store `n` device px per pixel | CSS `image-rendering` only | Exact squares at fractional DPR |
| `.js` + `web/package.json` type module | `.mjs` | Some static hosts serve `.mjs` with a wrong MIME type, breaking module loads |
| Random 40-hex hashes | Counter hashes | No state to keep across replant; dedupe path stays the real one |

## 14. Risks and open questions

- R1 `Math.sin` vs Python `math.sin`: both are IEEE doubles but libm may differ in the last ulp. Only
  matters when `amp * u` lands exactly on x.5, which the sway cases in 8.2 would expose. If one case
  fails only by that, report it (do not tweak the fixture by hand).
- R2 `round6`: `Math.round(x*1e6)/1e6` vs Python's `round(x, 6)` can differ for ties; with
  `wilt_per_day = 0.25` all wilt values are multiples of 0.25, so they never hit a tie. Fixtures cover it.
- R3 localStorage blocked (Safari private mode, third-party storage partitioning in the itch iframe):
  the toy keeps working in memory and says so in the footer.
- R4 itch.io iframe may block `target="_blank"` popups: link still works with middle click / long press;
  ITCH.md also carries the link on the page.
- Q1 (owner) Should real days wilt the toy between visits (current design) or only the button?
- Q2 (owner) itch.io project slug / page title wording; whether the README links to the itch page
  once it exists (not part of these tasks).
- Q3 (owner) Embed size 640 x 900 is a suggestion; check it on the itch preview.

## Orchestrator decisions (2026-12-11)

- Q1: keep "today = real local date + days added by the button" (the toy wilts between real visits, like the widget).
- Q2: itch.io title "commit-garden", slug `commit-garden`; the README links to the itch page only after the owner publishes it.
- Q3: 640 x 900 stays the suggested embed size; the owner checks it in the itch preview (M-W2).
