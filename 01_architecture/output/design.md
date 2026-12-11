# commit-garden - design (v1, SOW milestones 1-4)

Inputs: `00_brief/SOW.md` (requirements, event contract in section 6), `00_brief/addendum-2026-12-11.md`
(owner changes: demo look, four plant species, species change resets), `00_brief/demo-reference.png`.
Where the addendum and the SOW differ, the addendum wins.

## 1. Goal and non-goals

Goal: a pipx-installable PySide6 desktop widget: a 48x48 pixel plant in a pot, transparent, frameless,
always on top, that grows from real commits (shared event log first, `git log` scan as fallback) and
wilts on calendar days without commits. Four species: `sprout` (default, the web demo plant), `cactus`,
`sunflower`, `fern`.

Non-goals (v1): milestone 5 (`garden` events, mood reactions/shiver, watering can), network use, charts,
multiple plants, writing to git repos, the demo's night sky (widget draws pot + plant + fallen petals
only), hiding the macOS Dock icon, a Tkinter fallback. `mood` events are parsed and ignored.

## 2. Decided facts (from the orchestrator)

- Python 3.9+ syntax (`from __future__ import annotations` in every module, `typing.Optional/List/Dict`
  where evaluated at runtime). Runtime deps: `PySide6`, `tomli; python_version<'3.11'`. Nothing else.
- Dev venv `.venv` (Python 3.14, PySide6 6.12, pytest 9). Tests:
  `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`. No pytest-qt.
- Layout `src/commit_garden/`; `pyproject.toml` has `[tool.pytest.ini_options] pythonpath = ["src"]`,
  `testpaths = ["tests"]`. Build backend setuptools (>=61), entry point
  `commit-garden = commit_garden.app:main`, plus `python -m commit_garden` via `__main__.py`.
- Tests are offline and never touch the real home, config, state or event log (autouse fixture, 3.3).

## 3. Modules

```
src/commit_garden/
  __init__.py        __version__ = "0.1.0"
  __main__.py        from .app import main; raise SystemExit(main())
  core.py            shared dataclasses + constants (contract, T01)
  paths.py           config/state/events/autostart locations per OS (T01)
  config.py          Config load (tolerant TOML), default file text (T01)
  state.py           GardenState <-> JSON, atomic save, tolerant load (T01)
  model.py           pure growth/wilt/dedupe/streak/tooltip rules (T02)
  render.py          render(view, sway_phase) dispatcher + scale_image (T03)
  plants/__init__.py empty (T01)
  plants/base.py     Canvas, palette, lerp, pot, fallen petals, sway/bend/lean offsets (T03)
  plants/sprout.py   draw(canvas, view, sway_phase) (T03)
  plants/cactus.py, plants/sunflower.py, plants/fern.py   same signature (T04)
  sources/__init__.py empty (T01)
  sources/events.py  EventLogReader (pure, no Qt) + to_commit (T05)
  sources/gitscan.py git log args/parser/runner (pure + subprocess) (T06)
  sources/qt_adapters.py  EventLogWatcher (QFileSystemWatcher + 2 s poll), GitScanWorker (QThread) (T08)
  widget.py          PlantWidget + pure helpers (screen key, lean, clamp) (T07)
  macos.py           best-effort all-Spaces via ctypes/objc (T07)
  app.py             main(argv), CLI dispatch, single instance, tray, GardenController (T08)
  doctor.py          doctor report (T09)
  autostart.py       autostart file builders + install/uninstall (T09)
tests/
  conftest.py        offscreen QGuiApplication/QApplication session fixture, isolated env (T01)
  golden/<species>/<case>.png   render goldens
  regen_goldens.py   script: regenerate goldens + preview sheet (T03, cases added by T04)
```

### 3.1 core.py (contract, written in T01, read by everyone)

```python
PLANTS: tuple = ("sprout", "cactus", "sunflower", "fern")
DEFAULT_PLANT = "sprout"
SCALES: tuple = (2, 3, 4, 6)
MAX_SEEN = 500          # seen hashes kept
MAX_DAYS = 400          # day_counts entries kept (newest)
MIN_HASH = 7

@dataclass(frozen=True)
class CommitEvent:
    hash: str           # lowercase hex, len >= 7 (short from goblin, full from git)
    day: date           # LOCAL calendar date of the commit (sources compute it)
    message: str
    repo: str           # repo dir basename
    source: str         # "events" | "git"

@dataclass
class LogCursor:
    path: str = ""                  # events path the offset belongs to; other path -> reset
    offset: Optional[int] = None    # None = never read (first run reads whole file)
    inode: Optional[int] = None     # None or 0 = unknown (e.g. \\wsl$ shares)

@dataclass
class UiState:
    positions: Dict[str, List[int]] = field(default_factory=dict)   # screen_key -> [x, y]
    scale: Optional[int] = None          # None = config.scale
    always_on_top: Optional[bool] = None # None = config.always_on_top
    all_spaces: bool = False
    hidden: bool = False

@dataclass
class GardenState:
    plant: Optional[str] = None          # None = config.plant (first run); menu sets it
    commits: int = 0
    wilt: float = 0.0                    # 0..1
    last_day_evaluated: Optional[date] = None   # days <= this are evaluated
    day_counts: Dict[str, int] = field(default_factory=dict)  # "YYYY-MM-DD" -> commits that day
    seen_hashes: List[str] = field(default_factory=list)      # oldest first, <= MAX_SEEN
    last_message: str = ""
    last_repo: str = ""
    last_scan_ts: Optional[int] = None   # epoch seconds of last finished git scan
    log: LogCursor = field(default_factory=LogCursor)
    ui: UiState = field(default_factory=UiState)

@dataclass(frozen=True)
class PlantView:
    plant: str          # one of PLANTS (unknown -> drawn as sprout)
    commits: int
    wilt: float
    lean: int = 0       # -1 left, 0 none, +1 right
```

### 3.2 paths.py

```python
def config_dir(env: Mapping[str, str] = os.environ, platform: str = sys.platform, home: Optional[Path] = None) -> Path
def state_dir(env=..., platform=..., home=None) -> Path
def config_path(env=..., platform=..., home=None) -> Path   # config_dir / "config.toml"
def state_path(env=..., platform=..., home=None) -> Path    # state_dir / "state.json"
def default_events_path(env=..., home=None) -> Path         # contract path
```
Rules:
- `COMMIT_GARDEN_HOME` set: config and state both in that dir (tests, portable use).
- macOS + Linux: config `${XDG_CONFIG_HOME:-~/.config}/commit-garden`, state
  `${XDG_STATE_HOME:-~/.local/state}/commit-garden` (SOW 7: macOS uses `~/.config` too).
- Windows (`platform == "win32"`): config `%APPDATA%\commit-garden`, state `%LOCALAPPDATA%\commit-garden`
  (fallback `home/AppData/Roaming|Local`).
- Events: `$USELESS_FRIENDS_EVENTS` if non-empty, else `${XDG_DATA_HOME:-~/.local/share}/useless-friends/events.jsonl`
  (same on every OS, matches prompt-goblin's `events_path()`).
- `home` defaults to `Path.home()`; everything injectable for tests.

### 3.3 Test isolation (tests/conftest.py, T01)
Autouse fixture sets `COMMIT_GARDEN_HOME`, `XDG_CONFIG_HOME`, `XDG_STATE_HOME`, `XDG_DATA_HOME` to
`tmp_path` subdirs and `USELESS_FRIENDS_EVENTS` to `tmp_path/events.jsonl`. Session fixture `qapp`
returns the single `QApplication` (create if `QApplication.instance()` is None).

## 4. Config (config.py)

```python
@dataclass
class Config:
    plant: str = "sprout"
    scale: int = 4
    always_on_top: bool = True
    events_path: str = ""          # "" = default_events_path()
    repos: List[str] = field(default_factory=list)
    author_email: str = ""         # "" = git config user.email
    wilt_per_day: float = 0.25
    solid_background: bool = False # SOW risk 14: no compositor -> draw a solid pot-coloured square

def load_config(path: Path) -> Tuple[Config, List[str]]          # (config, hints)
def default_config_text() -> str                                 # commented TOML, parses to Config()
def ensure_config_file(path: Path) -> Path                       # writes default text if missing, never overwrites
def resolve_events_path(cfg: Config, env=os.environ) -> Path     # expanduser; "" -> default_events_path(env)
def expand_repos(cfg: Config) -> List[Path]                      # expanduser, keeps order, drops duplicates
```
- TOML via `tomllib` (3.11+) else `tomli`. Missing file: defaults, no hint. Unparseable file: defaults +
  hint `"config.toml has an error (line N); using defaults"`. Per key: wrong type or out of range
  (`scale` not in SCALES, `plant` not in PLANTS, `wilt_per_day` not in [0, 1]) -> default for that key +
  hint naming the key. Unknown keys ignored.
- Precedence: menu choices (plant, size, always on top, all Spaces) are stored in state and win;
  config gives first-run defaults. Rejected: rewriting config.toml from the menu (would destroy the
  user's comments; TOML writing would also need a new dependency). The default file says this in a comment.

## 5. State (state.py)

```python
def state_to_dict(s: GardenState) -> dict
def state_from_dict(d: Any) -> Tuple[GardenState, List[str]]       # tolerant per field
def load_state(path: Path) -> Tuple[GardenState, Optional[str]]    # (state, hint)
def save_state(path: Path, s: GardenState) -> None                 # atomic
```
JSON (UTF-8, `version: 1`):
```json
{"version": 1, "plant": "sprout", "commits": 12, "wilt": 0.25,
 "last_day_evaluated": "2026-12-10", "day_counts": {"2026-12-10": 3},
 "seen_hashes": ["3f2a9c1", "9b1e..."], "last_message": "fix: leak", "last_repo": "libft",
 "last_scan_ts": 1765400000,
 "log": {"path": "/home/a/.local/share/useless-friends/events.jsonl", "offset": 1234, "inode": 5678},
 "ui": {"positions": {"Built-in Retina Display@0,0,1512x982": [1200, 700]},
        "scale": null, "always_on_top": null, "all_spaces": false, "hidden": false}}
```
- Save: `mkdir(parents=True)`, write `state.json.tmp` in the same dir, flush + `os.fsync`, `os.replace`.
- Load: missing -> defaults, no hint. Unreadable/invalid JSON/not a dict/`version` > 1 -> rename the
  file to `state.json.broken` (best effort), defaults, hint `"state was unreadable; started fresh"`.
  Bad single fields -> default for that field (no crash). `seen_hashes` trimmed to the last MAX_SEEN,
  `day_counts` to the newest MAX_DAYS, `wilt` clamped to [0, 1].

## 6. Model (model.py, pure, no Qt, no clock reads)

```python
WILT_PER_COMMIT = 0.5
def stem_height(commits: int) -> int            # min(5 + (commits * 14) // 10, 30)  (integer, = floor(c*1.4))
def leaf_count(commits: int) -> int             # min(commits, 14)
def flower_count(commits: int) -> int           # min(commits // 5, 5)  (render hides them when wilt > 0.75)
def health_word(wilt: float) -> str             # <0.25 "thriving"; <0.5 "a little thirsty"; <0.75 "droopy and sad"; else "crispy. please commit."
def same_commit(a: str, b: str) -> bool         # both len >= 7, lowercased, one is a prefix of the other
def is_seen(h: str, seen: Sequence[str]) -> bool
def apply_commit(s: GardenState, c: CommitEvent) -> Tuple[GardenState, bool]
def evaluate_days(s: GardenState, today: date, wilt_per_day: float) -> GardenState
def commits_today(s: GardenState, today: date) -> int
def streak(s: GardenState, today: date) -> int
def replant(s: GardenState, today: date) -> GardenState
def change_plant(s: GardenState, plant: str, today: date) -> GardenState
def plant_view(s: GardenState, default_plant: str, lean: int = 0) -> PlantView
def tooltip_text(s: GardenState, today: date, hints: Sequence[str] = (), no_sources: bool = False) -> str
```
All functions return new objects (`dataclasses.replace`, copied lists/dicts); inputs are never mutated.

Rules:
- `apply_commit`: hash shorter than 7 or not hex -> `(s, False)`. Seen (prefix match either way) ->
  `(s, False)`, except that a longer hash replaces the stored shorter one in place. Else: `commits += 1`,
  `wilt = max(0, wilt - 0.5)`, `day_counts[c.day] += 1`, append hash (drop oldest beyond MAX_SEEN),
  `last_message`, `last_repo` set, `day_counts` trimmed to the newest MAX_DAYS. Every newly counted
  commit lowers wilt (SOW: "each commit"), whatever its day.
- `evaluate_days`: if `last_day_evaluated is None`: set it to `today - 1`, no wilt change (fresh plant).
  Else for each day d with `last_day_evaluated < d < today`: if `day_counts.get(d, 0) == 0`:
  `wilt = min(1, wilt + wilt_per_day)`. Then `last_day_evaluated = max(last_day_evaluated, today - 1)`.
  Clock going backwards: no-op. Wilt rounded to 6 decimals after every change (no float drift).
  Example (acceptance 4): last run Dec 8 (evaluated through Dec 7), restart Dec 12, commit only on Dec 8
  -> Dec 9, 10, 11 missed -> +0.75.
- Order on start-up: read new events (and git scan results when they arrive) first, then
  `evaluate_days`, so commits made while the app was closed (logged by the goblin) mark their days as
  not missed. Same at midnight: 1 Hz timer sees the date change -> `evaluate_days(today)`.
  Known limit: a commit found only by git scan after midnight for the previous day does not undo that
  day's wilt (it still lowers wilt by 0.5 when counted). Accepted.
- `commits_today` = `day_counts.get(today, 0)`. `streak`: count consecutive days with count > 0 going
  back from today; if today has 0, start from yesterday; 0 if neither.
- `replant(s, today)`: commits 0, wilt 0, day_counts {}, last_message/last_repo "", last_day_evaluated
  `today - 1`. Keeps plant, seen_hashes, log cursor, last_scan_ts, ui (old commits are never recounted).
- `change_plant(s, plant, today)`: `replant` plus `plant = plant` (unknown name -> unchanged state).
  So commits, wilt, flowers (derived), today count and streak (derived from day_counts) all become 0.
- `plant_view`: plant = `s.plant or default_plant`, unknown -> "sprout".
- `tooltip_text` (lines joined with "\n"):
  1. `"N commit(s) today · streak D day(s)"`
  2. health word
  3. `"last: <message> (<repo>)"` if any, message cut to 60 chars with "…"
  4. if `no_sources and commits == 0`: `"No commits found yet. Install prompt-goblin or add repos in config."`
  5. each hint on its own line (config/state/events/Wayland hints).

## 7. Event log reader (sources/events.py, pure, no Qt)

```python
SUPPORTED_V = 1
KNOWN_EVENTS = ("commit", "mood")

@dataclass(frozen=True)
class Event:
    event: str                # "commit" | "mood"
    ts: Optional[datetime]    # aware if the line had an offset
    data: Dict[str, Any]

class EventLogReader:
    def __init__(self, path: Path, cursor: Optional[LogCursor] = None) -> None
    def poll(self) -> List[Event]       # new complete lines since the cursor
    @property
    def cursor(self) -> LogCursor       # save this in state
    @property
    def exists(self) -> bool            # result of the last poll
    @property
    def last_error(self) -> Optional[str]

def parse_line(line: bytes) -> Optional[Event]
def to_commit(ev: Event, now: datetime) -> Optional[CommitEvent]
```
- Cursor whose `path` differs from `str(path)` -> treated as `offset None`.
- `offset None` (first ever run): read from 0, so existing commits count (the file is capped at ~2000
  lines by writers; dedupe protects against recounting). Rejected: start at end of file (a goblin user
  would start with a bare plant although commits exist).
- Each poll: `os.stat`; missing -> `[]`, `exists False`, cursor kept. If `st_size < offset` or
  (`inode` known and nonzero and `st_ino` nonzero and different) -> offset 0 (rotation/truncation;
  dedupe stops recounting). Read bytes `[offset, size)`. Split on `b"\n"`; complete lines are parsed;
  a trailing fragment without newline is NOT consumed (offset stops at its start; re-read next poll).
  Offset advances by the bytes of complete lines. OSError on read -> `[]`, `last_error` set.
- `parse_line`: strip, empty -> None; UTF-8 decode errors, JSON errors, non-dict, `v` not an int or
  `v > 1` (also bool `v`), `event` not in KNOWN_EVENTS, `data` not a dict -> None. `ts` parsed with
  `datetime.fromisoformat` after replacing a trailing `Z` with `+00:00`; bad ts -> `None`. Unknown fields ignored.
- `to_commit`: event must be "commit"; `data.hash` str, hex, len >= 7 (lowercased) else None;
  `day = ts.astimezone().date()` if ts aware, `ts.date()` if naive, `now.date()` if None;
  message/repo default "" (non-str -> "").
- Known limit: a writer that rewrites the file in place with the same inode and a size still >= offset
  would make us read from mid-line; that line is malformed and skipped; dedupe covers the rest.

Qt adapter (T08, `sources/qt_adapters.py`):
```python
class EventLogWatcher(QObject):
    events_ready = Signal(list)          # List[Event]
    def __init__(self, reader: EventLogReader, poll_ms: int = 2000, parent=None)
    def start(self) -> None              # watch file + parent dir, start poll timer, poll once now
    def poll_now(self) -> None
```
QFileSystemWatcher on the file and its parent directory (re-add the file path after `directoryChanged`,
because rotation drops the watch) + QTimer 2000 ms. Every trigger calls `reader.poll()`; non-empty
results are emitted. Acceptance 2 (leaf within 2 s): watcher is instant, the poll bounds it at 2 s.

## 8. Git scan (sources/gitscan.py)

```python
GIT_FORMAT = "%H%x00%ct%x00%s"
@dataclass
class ScanResult:
    commits: List[CommitEvent]
    errors: List[str]          # one short line per failing repo
    finished_ts: int

def git_log_args(repo: Path, since_ts: int, author: str) -> List[str]
    # ["git", "-C", str(repo), "log", f"--since=@{since_ts}", f"--author={author}", f"--format={GIT_FORMAT}"]
def parse_log(output: str, repo_name: str) -> List[CommitEvent]
def resolve_author(cfg_email: str, run=subprocess.run) -> Optional[str]   # cfg or `git config user.email`
def first_since(now: datetime) -> int                                     # local midnight today, epoch s
def scan(repos: Sequence[Path], since_ts: int, author: str, now_ts: int,
         run=subprocess.run, timeout: float = 15.0) -> ScanResult
```
- `parse_log`: lines split on "\n", fields on "\x00"; needs 3 fields, 40-hex hash, int ct; bad lines
  skipped. `day = datetime.fromtimestamp(ct).date()` (local), source "git".
- `scan`: per repo `run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
  timeout=timeout, check=False)`; on Windows also `creationflags=CREATE_NO_WINDOW` (no console flash).
  Missing dir, non-zero exit, `FileNotFoundError` (no git), `TimeoutExpired` -> error line, continue.
  Never writes (only `log` and `config --get`).
- since: `last_scan_ts - 120` (overlap; dedupe removes repeats); first scan (`None`): `first_since(now)`
  = start of today, so a big old repo does not create a huge plant on day one. `last_scan_ts` =
  `finished_ts` after the results are applied.
- No author resolvable -> skip the scan, hint `"set author_email in config"` (rejected: scanning all
  authors, would count other people's commits).
- Scans HEAD history only (orchestrator's command; see open question 3).

Qt adapter (T08): `GitScanWorker(QThread)` with `finished_scan = Signal(object)` (ScanResult); a QTimer
every 600 s plus one at start starts a worker unless one is running. Results applied on the GUI thread.

## 9. Rendering (render.py + plants/)

```python
# render.py
def render(view: PlantView, sway_phase: float = 0.0) -> QImage   # 48x48 Format_ARGB32, transparent
def scale_image(img: QImage, factor: int) -> QImage              # img.scaled(48f, 48f, IgnoreAspectRatio, FastTransformation)
# plants/base.py
SIZE = 48
class Canvas:
    def __init__(self) -> None                    # QImage(48, 48, Format_ARGB32), fill 0x00000000
    def set(self, x: int, y: int, rgb: int) -> None   # opaque 0xFFRRGGBB; out of bounds ignored
    def image(self) -> QImage
def lerp_rgb(a: int, b: int, t: float) -> int    # per channel floor(a + (b-a)*t + 0.5), t clamped to [0,1]
def round_half_up(x: float) -> int               # floor(x + 0.5); never Python's round()
def draw_pot(c: Canvas) -> None
def draw_fallen_petals(c: Canvas, count: int, rgb: int) -> None
def sway_offset(k: int, h: int, phase: float) -> int
def bend_offset(k: int, h: int, wilt: float) -> int
def lean_offset(k: int, h: int, lean: int) -> int
# plants/<species>.py
def draw(c: Canvas, view: PlantView, sway_phase: float) -> None
```
- `render` dispatches with `importlib.import_module(f"commit_garden.plants.{name}").draw`, name from
  PLANTS (unknown or missing module -> sprout). Draw order: pot, plant, flowers, fallen petals.
- Determinism: only `setPixel` with opaque colours on a transparent ARGB32 image, no QPainter, no
  antialiasing, no randomness, no clock. Alpha is always 0 or 255, so PNG round trips are exact.
- QImage needs no QApplication, but tests run with the offscreen `qapp` fixture anyway.

Coordinates: x right, y down, 0..47. `k` = stem row counted from the bottom stem pixel (k = 0 at y = 39).

### 9.1 Palette (exact)
| Name | Hex | Use |
|---|---|---|
| RIM | `#c56a45` | pot rim (rows 40-41) |
| BODY | `#a0553a` | pot body |
| BASE | `#85452c` | darker base band (row 47) |
| SOIL | `#4a2e1c` | soil rim (row 40 inside the rim) |
| BROWN | `#8a6a3c` | wilted target for stem, leaves, petals (demo `#856b43`) |
| BROWN_DARK | `#5a462b` | wilted target for leaf middle pixel |
| STEM | `#58b548` | healthy stem |
| LEAF | `#6fd35b` | healthy leaf |
| LEAF_DARK | `#3f9a3a` | healthy leaf middle pixel |
| PETAL | `#ff8fc7` | sprout petals |
| CENTER | `#ffd84a` | flower centre (lerps to BROWN) |
| CACTUS | `#5fae4f` / CACTUS_DARK `#3d7f36` / SPINE `#e8f0c8` | cactus body, shade, spines |
| SUN_PETAL | `#ffcf3a` / SUN_SEED `#6b4423` | sunflower petals, seed head |
| FERN | `#5cc26a` / FERN_DARK `#2f8a45` / FIDDLE `#a6e08a` | fern fronds, rachis, fiddleheads |
| SOLID_BG | `#2b2236` | solid background when `solid_background = true` (widget only, not in render) |

Wilt colour: every living colour X is drawn as `lerp_rgb(X, BROWN, wilt)` (dark variants lerp to
BROWN_DARK; SPINE and SUN_SEED stay). Pot, soil, BASE never change.

### 9.2 Pot (shared, all species; measured from demo-reference.png, 18 px rim, 14 px body)
- Row 40: x 15 and 32 RIM; x 16..31 SOIL.
- Row 41: x 15..32 RIM.
- Rows 42..46: x 17..30 BODY.
- Row 47: x 17..30 BASE.
- Soil top: plants stand on row 40; stem bottom pixel at y 39 (k = 0).

### 9.3 Shared offsets (all species with a stem)
- `bend_offset(k, h, wilt)`: 0 if wilt <= 0.5. Else top segment `s = h - max(2, (h + 2) // 3)`;
  for k >= s: `1 + ((k - s) * 2) // (h - s)`, else 0. (h = 14 gives +1 for 3 rows, +2 for the top 2:
  the demo's bent stem.) Direction: `+x`, or `lean` if lean != 0.
- `sway_offset(k, h, phase)`: 0 if phase <= 0 or >= 1. `amp = 2 * sin(2π·phase) * (1 - phase)`;
  `u = max(0, (k - 0.4h) / (0.6h))`; result `round_half_up(amp * u)` (range -2..2). Only upper stem moves.
- `lean_offset(k, h, lean)`: `lean` for k >= (2h) // 3, else 0.
- Stem column at row k: `sx(k) = 24 + bend_offset + sway_offset + lean_offset`. Leaves, flowers and
  spines attach relative to `sx(k)` so they move with the stem.

### 9.4 sprout (default; must match the demo look)
- Height `h = stem_height(commits)`; stem pixels `(sx(k), 39 - k)` for k in 0..h-1, colour STEM (1 px wide).
- Leaves: `n = leaf_count(commits)`; leaf i (0-based) at `k_i = 2 + (14 * i) // 10` (spacing 1.4 rows
  like the stem's growth, so a leaf never moves once drawn and always fits: `k_i <= h - 2`).
  Side `d = +1` (right) for even i, `-1` for odd i. Three pixels, middle one dark:
  - healthy (wilt <= 0.35), angled up: `(sx+d, y)`, `(sx+2d, y-1)` dark, `(sx+3d, y-2)`
  - droop (wilt > 0.35), angled down (demo): `(sx+d, y)`, `(sx+2d, y+1)` dark, `(sx+3d, y+2)`
  with `y = 39 - k_i`, `sx = sx(k_i)`; colours `lerp(LEAF, BROWN, wilt)` / `lerp(LEAF_DARK, BROWN_DARK, wilt)`.
- Flowers: `f = flower_count(commits)`, drawn only if wilt <= 0.75. Plus shape: centre C (CENTER lerp),
  4 petals N/E/S/W (PETAL lerp). Flower 0 centre at `(sx(h-1), 39 - h)` (one row above the stem tip,
  petal S overlaps the tip). Flowers 1..4 at the tips of leaves `[8, 5, 10, 3][j-1]` (alternating right, left, right, left) (exist whenever
  `f > j`): centre = tip pixel moved one more step outward `(tip_x + d, tip_y - 1)`.
- Fallen petals (wilt > 0.75 and f > 0): `count = min(2 * f, 5)` pixels from the fixed list
  `[(14,47), (30,47), (33,47), (12,47), (16,46)]` (first two = demo), colour `lerp(PETAL, BROWN, wilt)`.
- Lean, sway, bend per 9.3.

### 9.5 cactus
- Body height `hc = min(4 + commits, 26)`, columns x 23..25 for k in 0..hc-1 (x 23 CACTUS_DARK edge,
  24..25 CACTUS), top row rounded: only x 24 at k = hc-1 when hc >= 3. Bend/sway/lean shift the
  whole row (all three columns) by the 9.3 offsets with h = hc.
- Spines (the "leaves"): `n = leaf_count`; spine i at `k = 1 + (3 * i) // 2` clipped to `< hc - 1`,
  left (x = left edge - 1) for odd i, right (right edge + 1) for even i, colour SPINE; droop changes
  nothing for spines.
- Arms: one arm per 4 commits, max 2 (right first, at k = hc//3; left at k = hc//2): 2 px out
  horizontally then 3 px up (healthy) / 3 px down (wilt > 0.35), 2 px thick, CACTUS lerp.
- Flowers: `f` small blossoms on top row and arm tips in order (top centre, right arm tip, left arm tip,
  top-left, top-right): 2x2 PETAL lerp with 1 CENTER pixel; hidden when wilt > 0.75 -> fallen petals 9.4 rule.

### 9.6 sunflower
- Stem 2 px wide (x = sx(k), sx(k)+1), `h = stem_height(commits)`, STEM.
- Leaves: 14 max as sprout but each leaf is 4 px: healthy `(sx+d', y), (sx+2d', y-1), (sx+3d', y-1) dark,
  (sx+4d', y-2)`; droop mirrored downward; `d'` measured from the stem edge on that side.
- Head (replaces flowers): `f = flower_count`; f == 0 none; radius by f: 1 (f 1-2), 2 (f 3-4), 3 (f 5).
  Head centre `(sx(h-1) + 1, 39 - h - r)`. Seed disc: square of side 2r-1 (min 1) SUN_SEED; petals: ring of
  pixels at Chebyshev distance r around the disc, SUN_PETAL lerp. wilt > 0.5: head nods (centre +1 x
  in bend direction, +1 y). wilt > 0.75: petals hidden (seed disc stays), fallen petals per 9.4 count.
- Bend/sway/lean per 9.3.

### 9.7 fern
- No single stem. Fronds rise from soil centre x 24, y 39. Frond count `fc = 1 + leaf_count(commits) // 2`
  (1..8). Frond j uses direction table (dx per step, dy per step) in this order:
  `[(0,-1), (1,-1), (-1,-1), (2,-1), (-2,-1), (1,-2), (-1,-2), (3,-1)]`, steps as Bresenham-like integer
  walk; length `L = min(4 + commits, 22)` scaled per frond by `[1, .9, .9, .75, .75, .85, .85, .6]`
  (floor). Rachis pixels FERN_DARK lerp; leaflets every second pixel: one FERN pixel on each side
  perpendicular (left/right for steep fronds, up/down for flat ones).
- Droop (wilt > 0.35): last third of each frond curls outward and down (dy +1 per step instead of -1).
  Bend (> 0.5): the centre frond's last 3 pixels shift by bend direction like 9.3.
- Fiddleheads (replace flowers): `f` curls (2x2 FIDDLE with one FERN_DARK pixel) at tips of fronds
  0..f-1; hidden when wilt > 0.75 -> fallen petals per 9.4 in FIDDLE lerp colour.
- Sway: each frond's pixels at step >= 40% of its length shift by `sway_offset` (h = L).

Sections 9.5-9.7 are binding for counts, positions and thresholds; small cosmetic pixel choices inside
them are the implementer's, fixed by goldens and approved by the owner on the preview sheet (11).

### 9.8 Goldens
Cases per species (file `tests/golden/<species>/<case>.png`):
`c0` (0 commits), `c1`, `c7`, `c14`, `c30` (5 flowers) at wilt 0; `c30_w040` (droop), `c30_w060`
(bend), `c30_w080` (fallen petals), `c7_w100` (demo crispy state, sprout must look like the demo
screenshot), `c10_sway025` (phase 0.25), `c14_lean_l` (lean -1).
`tests/regen_goldens.py [--species NAME] [--preview OUT.png]` rewrites goldens and writes a 4x contact
sheet for the owner. Test compares `convertToFormat(ARGB32)` pixels exactly; on mismatch it saves the
actual image to `tmp_path` and reports the differing pixel count. Extra structural tests (no golden):
every image is 48x48 ARGB32, alpha only 0/255, pot pixels identical across species, leaf/flower counts
by colour at chosen states, `render` deterministic (same bytes twice), unknown species -> sprout.

## 10. Widget (widget.py) and macOS helper (macos.py)

```python
def screen_key(name: str, x: int, y: int, w: int, h: int) -> str     # f"{name}@{x},{y},{w}x{h}"
def lean_for(center_x: int, left: int, width: int) -> int           # -1 in left 25%, +1 in right 25%, else 0
def clamp_pos(x: int, y: int, w: int, h: int, avail: Tuple[int, int, int, int]) -> Tuple[int, int]
def default_pos(w: int, h: int, avail) -> Tuple[int, int]           # bottom-right, 24 px margin
def window_flags(always_on_top: bool, wayland: bool) -> Qt.WindowFlags

class PlantWidget(QWidget):
    moved = Signal(str, int, int)            # screen_key, x, y (on drag release)
    scale_chosen = Signal(int)
    always_on_top_toggled = Signal(bool)
    all_spaces_toggled = Signal(bool)
    plant_chosen = Signal(str)               # after the user confirmed the reset
    replant_confirmed = Signal()
    open_config_requested = Signal()
    quit_requested = Signal()
    def __init__(self, view: PlantView, scale: int, always_on_top: bool, all_spaces: bool,
                 wayland: bool = False, solid_background: bool = False, parent=None)
    def set_view(self, view: PlantView) -> None        # update only if changed
    def play_sway(self) -> None                         # 300 ms, 33 ms timer, stopped afterwards
    def set_scale(self, factor: int) -> None
    def set_always_on_top(self, on: bool) -> None
    def set_all_spaces(self, on: bool) -> None
    def set_tooltip_text(self, text: str) -> None
    def restore_position(self, positions: Dict[str, List[int]]) -> None
    def current_lean(self) -> int
```
- Flags: `FramelessWindowHint | Tool` (+ `WindowStaysOnTopHint` if on); `WA_TranslucentBackground`;
  macOS also `WA_MacAlwaysShowToolWindow` (Tool windows otherwise hide when the app is inactive).
  Wayland: normal window (no frameless/Tool/top flags), fixed size, hint. `solid_background`: no
  translucency, fill SOLID_BG.
- paintEvent draws a cached `scale_image(render(view, phase), scale)`; cache key (view, phase, scale).
  No timers run when idle; sway timer only for 300 ms after `play_sway`.
- Drag: left press stores offset, move moves, release emits `moved` with the key of
  `self.screen()` and updates lean (re-render only if lean changed).
- Restore: key of the screen containing the saved point present in positions -> move there (clamped);
  else `default_pos` on the primary screen.
- Context menu: Plant ▸ (sprout, cactus, sunflower, fern; current checked; choosing another asks
  QMessageBox "Changing the plant resets your commit count." Yes/No), Size ▸ (2x, 3x, 4x, 6x,
  checked), Always on top (checkable), Show on all desktops (checkable, macOS only), Replant (confirm
  "Replant? Your commit count starts again at 0."), Open config, Quit.
- `macos.set_all_spaces(win_id: int, on: bool) -> bool`: ctypes `libobjc`, `objc_msgSend` with explicit
  argtypes/restype; NSView from `winId()`, `[view window]`, set collectionBehavior bit
  `CanJoinAllSpaces (1<<0)` (+ `FullScreenAuxiliary (1<<8)`) on/off. Any exception or non-darwin ->
  False; the menu then shows a hint. Rejected: pyobjc (new dependency).

## 11. App (app.py)

```python
def main(argv: Optional[List[str]] = None) -> int
def parse_args(argv: List[str]) -> argparse.Namespace   # [doctor] [--install-autostart | --uninstall-autostart]
def instance_name() -> str                              # "commit-garden-" + sha1(user + state dir)[:10]
def try_notify_running(name: str, timeout_ms: int = 500) -> bool   # QLocalSocket connect + b"show\n"
class SingleInstance(QObject):  show_requested = Signal(); def listen(self) -> bool   # removeServer on stale
class GardenController(QObject):
    def __init__(self, cfg: Config, cfg_hints: List[str], state: GardenState, state_hint: Optional[str],
                 state_file: Path, config_file: Path, clock: Callable[[], datetime] = datetime.now)
    def start(self) -> None
    def on_events(self, events: List[Event]) -> None
    def on_scan(self, result: ScanResult) -> None
    def on_tick(self) -> None                 # 1 Hz day-change check
    def save(self) -> None
```
- `doctor` -> `doctor.main(out=sys.stdout) -> int`; `--install-autostart` / `--uninstall-autostart` ->
  `autostart.install() -> Path` / `autostart.uninstall() -> bool`, print result, exit 0/1. Imported lazily
  inside `main` so the widget path does not depend on them.
- Run: QApplication (`setQuitOnLastWindowClosed(False)`); single instance (second launch notifies and
  returns 0; the first shows, raises and activates the widget); load config + state; seed
  `state.plant` from config if None; reader from state cursor; poll once; `evaluate_days`; build widget,
  tray (`QSystemTrayIcon` with a 16/32 px render of the current plant, menu Show/Hide, Quit; if tray
  unavailable, menu still on the widget); EventLogWatcher, git scan timer (600 s + once at start, only
  if repos configured), 1 Hz day timer; save state after every change (commit, move, menu, day change,
  scan) and on quit.
- On counted commits: update view + tooltip, `play_sway()` once per batch, save.
- Hints shown in the tooltip: config/state hints, events file missing and no repos (first-run text),
  scan errors (first error only), no author, Wayland.
- Open config: `ensure_config_file` then `QDesktopServices.openUrl(QUrl.fromLocalFile(...))`.
- Hide/show via tray stored in `ui.hidden`.

## 12. Doctor (doctor.py) and autostart (autostart.py)

```python
def detect_session(env: Mapping[str, str], platform_name: str = "") -> str   # "wayland" | "x11" | "macos" | "windows" | "unknown"
def wsl_distros(listdir: Callable[[str], List[str]] = os.listdir) -> List[str]  # tries \\wsl.localhost\ then \\wsl$\
def wsl_event_candidates(distro: str, listdir=os.listdir, exists=os.path.exists) -> List[str]
    # \\wsl$\<distro>\home\<user>\.local\share\useless-friends\events.jsonl that exist
def report_lines(env, platform, run=subprocess.run, listdir=os.listdir, exists=os.path.exists) -> List[str]
def main(out=sys.stdout) -> int    # prints report_lines, returns 0
```
Doctor prints: version, Python, Qt version, platform + session (Wayland line says always-on-top and
positioning may not work; suggests `QT_QPA_PLATFORM=xcb` under XWayland), events path + exists, config
path + "ok"/hint, state path + "ok"/hint, each repo + exists + is git repo, git on PATH, author email
(or "not set"), on Windows WSL distros and suggested `events_path` lines (TOML single-quoted).

```python
def launch_command() -> List[str]       # shutil.which("commit-garden") or [sys.executable(pythonw on win), "-m", "commit_garden"]
def macos_plist(cmd: List[str]) -> str  # Label "com.useless-friends.commit-garden", ProgramArguments, RunAtLoad true, ProcessType Interactive
def linux_desktop(cmd: List[str]) -> str  # [Desktop Entry] Type=Application, Name, Exec (quoted per spec), X-GNOME-Autostart-enabled=true
def windows_cmd(cmd: List[str]) -> str  # .bat: @echo off / start "" <quoted cmd>
def autostart_file(platform: str, env: Mapping[str, str], home: Path) -> Path
    # ~/Library/LaunchAgents/com.useless-friends.commit-garden.plist
    # ${XDG_CONFIG_HOME:-~/.config}/autostart/commit-garden.desktop
    # %APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\commit-garden.bat
def install(platform=sys.platform, env=os.environ, home=None) -> Path
def uninstall(platform=sys.platform, env=os.environ, home=None) -> bool
```
Rejected: Windows `.lnk` (needs COM/pywin32). `.bat` with `pythonw` keeps it dependency-free.

README (T09): what it is, GIF placeholder, install (`pipx install .`, `pip --user`), run, species,
menu, autostart per OS (command + manual steps), Wayland note, transparent-black note
(`solid_background`), Windows + WSL (`events_path` example, `doctor`), event contract summary linking
the SOW section 6 / prompt-goblin, config reference, MIT.

## 13. Acceptance criteria mapping (SOW 12)

| # | How it is met | Proven by |
|---|---|---|
| 1 | pyproject entry point; frameless/top/Tool flags | T01 install check; T07 flag test; owner runs `pipx install .` |
| 2 | QFileSystemWatcher + 2 s poll -> reader -> apply_commit -> sway | T05 reader tests; T08 offscreen test appends a line and sees the count within 2.5 s |
| 3 | 10-min scan, overlap + prefix dedupe across sources | T02 dedupe tests (short vs full both ways); T06 parser tests; T08 controller test |
| 4 | evaluate_days on start + midnight | T02 "closed 3 days" test with injected today |
| 5 | drag, size, top, tray hide/show, positions in state per screen key | T07 unit tests + owner manual |
| 6 | tolerant config/state/events, hints in tooltip | T01, T05 tests; T08 start with broken files |
| 7 | README | T09; GIF recorded by the owner |
| Addendum 1-3 | demo pot + sprout rules, 4 species, change_plant | T03/T04 goldens + preview; T02 reset test; T07 menu confirm |

## 14. Key decisions (with rejected alternatives)

1. Shared dataclasses in `core.py`, written first (T01) so T02-T07 can run in parallel. Rejected:
   dataclasses spread over model/state (would serialise the tasks).
2. Leaf position `k_i = 2 + floor(1.4 i)`: leaves never move and always fit. Rejected: even spacing
   recomputed per commit (leaves jump on every commit).
3. Menu choices stored in state, config = first-run defaults (see 4).
4. First run reads the whole event log; first git scan starts at local midnight today.
5. Dedupe by prefix (>= 7 chars) both ways, keeping the longer hash.
6. Per-species modules loaded by importlib so T04 can add species without touching render.py.
7. Golden PNGs + a preview sheet for owner approval of the three new species.

## 15. Risks and open questions

Risks: Wayland (normal window fallback + doctor); black background without compositor
(`solid_background`); WSL file watching (2 s poll; inode 0 on `\\wsl$` treated as unknown);
Qt.Tool windows on macOS hiding when inactive (`WA_MacAlwaysShowToolWindow`); all-Spaces via ctypes is
best effort; PySide6 install size on 42 machines (owner checks `pip --user` early, T09 manual).

Open questions for the owner:
1. First git scan from midnight today (chosen) or count some history (e.g. last 7 days)?
2. Should a commit found late (after midnight) for yesterday undo yesterday's wilt? (Chosen: no.)
3. Git scan HEAD only (chosen, as specified) or `--branches` (catches feature branches, but rebases
   create new hashes that would be counted again)?
4. cactus/sunflower/fern look: the rules in 9.5-9.7 are mine (no reference); owner approves the preview sheet.
5. Addendum item 4 (public GitHub repo `commit-garden`) is the owner's action; agents never push.
