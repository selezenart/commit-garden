# commit-garden

[![CI](https://github.com/selezenart/commit-garden/actions/workflows/ci.yml/badge.svg)](https://github.com/selezenart/commit-garden/actions/workflows/ci.yml)

A tiny pixel plant that lives on your desktop and grows with every git commit.
Skip a day and it starts to wilt; commit again and it recovers.

**[Try it in your browser on itch.io](https://selezenart.itch.io/commit-garden)**: a small toy version of the same plant.

![commit-garden demo](docs/garden.gif)

The window is frameless and transparent: only the pot, the plant and (when it is very
wilted) the fallen petals are drawn. It counts commits from two sources:

1. the shared event log written by [prompt-goblin](https://github.com/selezenart/prompt-goblin) (instant), and
2. an optional git scan of the repos you list in the config (every 10 minutes).

## Works together with prompt-goblin

[prompt-goblin](https://github.com/selezenart/prompt-goblin) is a tiny goblin that lives in
your shell prompt (zsh and bash). With both installed:

- Commit in the terminal, and the goblin tells the plant: it grows right away.
- When the plant grows or wilts, the goblin looks over at it, happy or worried.

They talk through a small file on your own computer (see
[Event contract (summary)](#event-contract-summary)); nothing goes online. Each one also works alone: without the
goblin, commit-garden finds your commits with the git scan.

## Install

Requires Python 3.9 or newer. Runtime dependencies:
`PySide6-Essentials` (the Qt modules this app uses, without the large add-on modules of
the full `PySide6` package, so the install is much smaller) and, on Python older than
3.11, `tomli`.

```bash
# recommended: isolated app
pipx install .

# or into your user site-packages (no admin rights needed)
python3 -m pip install --user .
```

If `commit-garden` is not found afterwards, add the install location (`pipx ensurepath`,
or `~/.local/bin` for `pip --user`) to your `PATH`.

## Usage

```bash
commit-garden                           # start the plant (a second launch focuses the first)
commit-garden doctor                    # print a diagnostics report and exit
commit-garden --install-autostart       # start at login (see below)
commit-garden --uninstall-autostart
```

Without the script on your `PATH`: `python -m commit_garden`.

Drag the plant to move it; the position is remembered per screen. Closing it from the
menu quits the app; the tray icon (if your desktop has one) hides and shows it.

**Quit it by mistake?** Run `commit-garden` again. Your plant, commit count and position
are kept. To have it come back on its own after every login, run
`commit-garden --install-autostart` once (details in [Start at login](#start-at-login)).

### Run from a source checkout (no install)

```bash
git clone https://github.com/selezenart/commit-garden.git
cd commit-garden
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python -m commit_garden                        # start the plant
.venv/bin/python -m commit_garden --install-autostart    # start it at every login
```

`--install-autostart` points the login item at the Python that ran the command, so run it
with the same `.venv/bin/python` you start the plant with.

## Right-click menu

| Entry | What it does |
| --- | --- |
| Plant | Choose the species. Asks first: changing the plant resets your commit count. |
| Size | 2x, 3x, 4x or 6x (the plant is 48 x 48 pixels before scaling). |
| Always on top | Keep the plant above other windows. |
| Show on all desktops | macOS only: show on every Space. |
| Replant | Start again at 0 commits (asks first). Already counted commits are never counted twice. |
| Open config | Opens `config.toml` in your editor. |
| Quit | Closes the app. |

Menu choices are stored in the state file and win over `config.toml`, which only supplies
the first-run defaults.

## Plant species

| Species | Look |
| --- | --- |
| `sprout` (default) | Terracotta pot, thin stem, single-pixel leaves that alternate left and right. |
| `cactus` | A small cactus that grows arms. |
| `sunflower` | A tall stem that ends in a sunflower. |
| `fern` | Arching fronds. |

Wilting is the same for all of them: each calendar day without a commit adds 0.25 wilt
(configurable), each commit removes 0.5. Leaves fade from green to brown, then droop; at
high wilt the flowers drop and petals lie next to the pot.

## Configuration

The file is created on first start:

| OS | Path |
| --- | --- |
| macOS, Linux | `~/.config/commit-garden/config.toml` (`$XDG_CONFIG_HOME` is respected) |
| Windows | `%APPDATA%\commit-garden\config.toml` |

Set `COMMIT_GARDEN_HOME` to keep config and state in one folder instead. A broken file
never stops the app: it falls back to defaults and shows a hint in the tooltip.

```toml
plant = "sprout"             # sprout, cactus, sunflower or fern
scale = 4                    # 2, 3, 4 or 6
always_on_top = true
events_path = ""             # empty = default path from the event contract
repos = ["~/code/libft", "~/code/get_next_line"]
author_email = ""            # empty = git config user.email
wilt_per_day = 0.25
solid_background = false     # true = solid square instead of a transparent window
```

State (commits, wilt, window position, ...) lives in `~/.local/state/commit-garden/state.json`
(Windows: `%LOCALAPPDATA%\commit-garden\state.json`).

## Start at login

The easy way on every OS:

```bash
commit-garden --install-autostart
commit-garden --uninstall-autostart
```

What it writes, and how to do it by hand:

- **macOS**: `~/Library/LaunchAgents/com.useless-friends.commit-garden.plist` (RunAtLoad).
  Active from the next login; to start it now:
  `launchctl load ~/Library/LaunchAgents/com.useless-friends.commit-garden.plist`.
- **Linux**: `${XDG_CONFIG_HOME:-~/.config}/autostart/commit-garden.desktop`. Works on
  GNOME, KDE, XFCE and other desktops that follow the XDG autostart spec. By hand: add
  `commit-garden` to your desktop's "Startup applications".
- **Windows**: `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\commit-garden.bat`
  (uses `pythonw`, so no console window). By hand: press `Win+R`, run `shell:startup`, and
  put a shortcut to `commit-garden` there.

## Linux: X11 and Wayland

On X11 everything works. On Wayland, the compositor decides window placement, so
always-on-top and remembered positions may be ignored; the plant then behaves like a normal
window. If you want the X11 behaviour, run it through XWayland:

```bash
QT_QPA_PLATFORM=xcb commit-garden
```

If the plant has a black square around it, your desktop has no compositor (no
transparency). Set `solid_background = true` in the config.

`commit-garden doctor` prints your session type and tells you what applies.

## Windows with WSL

If prompt-goblin runs inside WSL, its event log lives in the Linux file system. Point
commit-garden at it with `events_path` (single quotes keep the backslashes literal in TOML):

```toml
events_path = '\\wsl$\Ubuntu\home\<your-linux-user>\.local\share\useless-friends\events.jsonl'
```

Run `commit-garden doctor` on Windows: it lists your WSL distros and prints a ready-made
`events_path` line for every event log it finds. Windows has no change notifications for
these network-style paths, so the app falls back to its 2-second poll.

## Event contract (summary)

commit-garden and prompt-goblin share one append-only log (contract v1; full text in
[SOW section 6](00_brief/SOW.md)):

- Path: `$USELESS_FRIENDS_EVENTS`, else `${XDG_DATA_HOME:-~/.local/share}/useless-friends/events.jsonl`.
- JSON Lines, UTF-8, one event per line, for example:
  `{"v":1,"ts":"2026-12-09T21:40:00+01:00","source":"prompt-goblin","event":"commit","data":{"repo":"libft","branch":"main","hash":"3f2a9c1","message":"fix: leak in ft_split"}}`
- commit-garden reads `commit` events (and reacts to `mood`); unknown events, unknown
  fields and malformed lines are skipped.
- Writers append with `O_APPEND`, one `write()` per line (under 4 KB).

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -q
```

Tests never use the network, your home directory or your real config.

## License

MIT, see [LICENSE](LICENSE).
