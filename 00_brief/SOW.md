# Statement of Work: commit-garden

> **Rev. 2.3 (2026-12-11)** the shared event log section below is synced word for word with prompt-goblin's SOW §6 rev. 2.3 (task T25): file permissions and the NFS caveat, lock-protected trim, readers track `(inode, offset)` and de-duplicate, `command.name`/`branch`/`message`/`errors` rules, and the `garden` row (`stage`, `health`, `change`, `x`, `y`, `screen`) that commit-garden v1.1 writes.

A small pixel plant in a pot that sits on your desktop. Every commit grows a leaf, every fifth opens a flower, and days without commits make it droop and slowly turn brown. A commit perks it back up.

Part of the "useless friends" set (prompt-goblin, commit-garden, campfire). Each is a separate repo and works on its own. commit-garden **reads** the shared event log that prompt-goblin writes. Without the goblin, it reads `git log` from repos you list.

Visual reference: the "Commit garden" section of the web demo (`useless-friends-demo.html`).

---

## 1. Goals

- A frameless, transparent, always-on-top desktop widget showing a pixel-art plant.
- Growth driven by **real commits**: instantly via the shared event log, or by scanning git repos as a fallback.
- Pleasant to leave running all day: low CPU, no noise, easy to move and hide.

## 2. Non-goals (v1)

- Charts, stats dashboards, GitHub API access or any network use.
- Multiple plants or a full garden (could be v2: one plant per repo).
- Writing to git repos in any way.

## 3. Platforms and stack

| Platform | Notes |
| --- | --- |
| macOS | Main target. Widget should also appear on all Spaces (option). |
| Linux (42 machines) | Install with `pipx` / `pip --user`. Under **Wayland**, always-on-top and positioning may not work: detect it and say so in `doctor` and the README. X11 should work fully. |
| Windows (with goblin in WSL) | Widget runs on the Windows side. It must be able to read the event file from the WSL home (section 7). |

- Python 3.9+, **PySide6** (Qt 6).
- Window: `Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool`, `WA_TranslucentBackground`.
- Drawing: `QPainter` on a small `QImage` (48×48 logical pixels), scaled by an integer factor (default 4×, so 192×192) with smoothing **off** for crisp pixels.

## 4. User experience

- The plant sits in a pot on a transparent background, with no window chrome.
- **Drag** to move it. The position is remembered per screen.
- **Hover** shows a small tooltip: commits today, current streak, health in words ("thriving", "a little thirsty", "droopy and sad", "crispy. please commit."), and the last commit message and repo.
- **On a new commit:** a short sway animation (300 ms) and a leaf appears.
- **Right-click menu:** Size (2×, 3×, 4×, 6×), Always on top (toggle), Show on all desktops (macOS), Replant (with confirm), Open config, Quit.
- **Tray / menu-bar icon** with Show/Hide and Quit, so the widget can be hidden without quitting.
- Optional: the plant leans slightly toward the screen edge it's closest to (cute, cheap).

## 5. Growth model

All tunable in config. The defaults below match the web demo.

| Quantity | Rule |
| --- | --- |
| `commits` | Total counted commits (deduplicated by hash). |
| Stem height | `min(5 + floor(commits × 1.4), 30)` pixels. |
| Leaves | One per commit, alternating sides, up to 14 visible. |
| Flowers | `floor(commits / 5)`, up to 5. Hidden when health is low. |
| `wilt` (0..1) | +0.25 for each **calendar day** that passes with no commit (computed on start-up and at midnight, so it also works if the app was closed). Each commit: `wilt = max(0, wilt − 0.5)`. |
| Colours | Leaves fade from green `#6fd35b` to brown `#8a6a3c` as wilt rises; petals from pink `#ff8fc7` to brown. |
| Droop | wilt > 0.35: leaves droop. wilt > 0.5: the stem top bends. wilt > 0.75: flowers drop (draw fallen petals by the pot). |

Optional fun:
- A tiny watering can shows up on the pot if there's been no commit today by 18:00.
- Mood events from the goblin: `sad`/`panic` make the plant shiver for a second.

## 6. Data sources

**A. Shared event log (preferred, instant).** Watch the file with `QFileSystemWatcher`, plus a 2 s poll as a fallback (watchers miss events on some filesystems and after file rotation). Read only new bytes since the last offset, and handle truncation or rotation by starting again from 0 when the file shrinks. Count `commit` events and react to `mood` events.

**B. Git scan (fallback, or always-on if configured).** Every 10 minutes, for each repo in `repos`, run `git log --since=<last scan> --author=<configured email or git config user.email> --format=%H%x00%ct%x00%s`. Deduplicate against hashes already counted from A. If no repos are configured and the event log is missing, show a friendly first-run tooltip: "No commits found yet. Install prompt-goblin or add repos in config."

### Shared event log (contract v1)

This section is identical in all three SOWs. Change it in all three at once.

- **Path:** `$USELESS_FRIENDS_EVENTS` if set, else `${XDG_DATA_HOME:-~/.local/share}/useless-friends/events.jsonl`.
- **Permissions:** writers create the folder with mode `0700` and the file with `0600` (commit messages and repo names are private on shared machines).
- **Format:** JSON Lines, UTF-8, one event per line:

```json
{"v":1,"ts":"2026-12-09T21:40:00+01:00","source":"prompt-goblin","event":"commit","data":{"repo":"libft","branch":"main","hash":"3f2a9c1","message":"fix: leak in ft_split"}}
```

| event | data | Writer |
| --- | --- | --- |
| `commit` | `repo`, `branch` (`"HEAD"` when detached), `hash` (short, as `git log --format=%h`), `message` (subject line; `null` when `log_commit_messages = false`) | prompt-goblin |
| `command` | `name` (first word only; `null` when the shell did not recognise it as a command, which includes every exit 127), `exit_code`, `duration_ms` | prompt-goblin |
| `mood` | `mood` | prompt-goblin (only when it changes) |
| `norminette` | `ok` (bool), `errors` (int or null; always null in prompt-goblin v1) | prompt-goblin |
| `garden` | `stage` (int), `health` (0..1), `change` (`"grow"` \| `"wilt"` \| `"replant"`), `x`, `y` (int or null: widget centre on the desktop), `screen` (str or null) | commit-garden (v1.1) |

- **Writing:** open with `O_APPEND` and write each line in **one** `write()` of under 4 KB, so appends from parallel shells stay whole on local filesystems. Writers truncate `message` so the line fits. Create the folder if it's missing. Appends take no lock.
- **NFS caveat:** `O_APPEND` is not atomic on NFS (common for 42 home folders), so lines may rarely interleave there. Readers must already skip malformed lines; no further guarantee.
- **Size / trim:** when the file passes 1 MB, a writer takes an exclusive `flock` on `events.jsonl.lock` (non-blocking; if it is busy, skip the trim), **re-checks the size under the lock**, copies the last 2,000 lines to a temp file in the same folder, and `os.replace`s it over the log. Lines appended to the old file during the copy may be lost; that is accepted.
- **Reading:**
  - Readers must skip malformed lines, unknown events and unknown fields, and ignore lines whose `v` is greater than they support.
  - Readers that follow the file keep `(inode, offset)`. If the inode changes or the size drops below the offset, the file was trimmed: re-read from the start and de-duplicate by `(ts, source, event, data)`.
  - **The log is a stream, not storage.** `command` events can fill 2,000 lines in about a day, so readers must keep whatever history they need (commit-garden: its own garden state) and must not expect old events to still be there.
- **Clock:** `ts` is local time with offset, ISO 8601, seconds precision (`datetime.now().astimezone().isoformat(timespec="seconds")`).

## 7. Configuration and state

- **Config:** `~/.config/commit-garden/config.toml` (macOS/Linux), `%APPDATA%\commit-garden\config.toml` (Windows).

```toml
scale = 4
always_on_top = true
events_path = ""              # empty = default path from the contract
# Windows + WSL example:
# events_path = '\\wsl$\Ubuntu\home\<you>\.local\share\useless-friends\events.jsonl'
repos = ["~/code/libft", "~/code/get_next_line"]
author_email = ""             # empty = git config user.email
wilt_per_day = 0.25
```

- **State:** `~/.local/state/commit-garden/state.json` (Windows: `%LOCALAPPDATA%`): commits, wilt, last day evaluated, seen hashes (last 500), log offset, window position. Write atomically.
- **WSL:** `doctor` should detect Windows, look for `\\wsl$\*` distros, and suggest the right `events_path`.

## 8. Repo layout

```
commit-garden/
  pyproject.toml            # entry point: commit-garden = commit_garden.app:main
  src/commit_garden/
    app.py                  # QApplication, tray, single-instance lock
    widget.py               # frameless window, drag, menu, scaling
    render.py               # pure function: (state, time) -> QImage, no Qt widgets
    model.py                # growth/wilt rules, pure and tested
    sources/events.py       # event log tail reader
    sources/gitscan.py      # git log fallback
    config.py, state.py
  tests/
  README.md                 # GIF, install, autostart per OS, event contract
  LICENSE                   # MIT
```

## 9. Autostart (documented, plus optional `commit-garden --install-autostart`)

- macOS: LaunchAgent plist in `~/Library/LaunchAgents`.
- Linux: `~/.config/autostart/commit-garden.desktop`.
- Windows: shortcut in the Startup folder.

## 10. Performance

- Idle CPU close to 0%: no redraws without changes, except a 1 Hz check for the day change. Animations run only during a sway.
- Memory under 80 MB (mostly Qt).
- Single instance: a second launch focuses the running widget.

## 11. Testing

- **Unit:** `model.py` (growth, wilt per missed day, the app being closed for several days, dedupe), the event reader (partial lines, truncation, rotation, malformed JSON, unknown versions), and the git scan parser.
- **Render snapshot tests:** render fixed states to PNG and compare with stored golden images.
- **Manual:** macOS (Spaces, menu bar), 42 Linux (X11 and Wayland), Windows reading the event file from WSL.

## 12. Deliverables and acceptance criteria

1. `pipx install .` then `commit-garden` shows the plant, frameless and on top.
2. With prompt-goblin installed, a `git commit` in the terminal grows a leaf within **2 seconds**.
3. Without the goblin, a commit in a configured repo is counted within one scan interval, and never counted twice.
4. Closing the app for 3 days without commits shows the right amount of wilt on the next start.
5. Drag, size, always-on-top and hide/show all work, and the position survives restarts.
6. Broken or missing event file, state file or config: the app still starts and shows a hint.
7. README with GIF and setup for macOS, Linux and Windows + WSL.

## 13. Milestones

1. Pure `model.py` and `render.py` (pixel plant, ported from the web demo) with snapshot tests.
2. Frameless widget: drag, scale, menu, tray, saved position.
3. Event log reader plus live sway on commit.
4. Git scan fallback, config, `doctor`, autostart.
5. (v1.1) `garden` events, goblin mood reactions, watering can.

## 14. Risks

| Risk | Mitigation |
| --- | --- |
| Wayland blocks always-on-top and positioning | Detect it, document it, and fall back to a normal small window. |
| Transparent windows render black on some Linux setups without a compositor | Fall back to a solid background matching the pot. |
| File watching across the WSL boundary is unreliable | Always keep the 2 s poll fallback. |
| PySide6 wheel size and install time on 42 machines | Test early with `pip --user`. If blocked, consider a Tkinter fallback for Linux. |
