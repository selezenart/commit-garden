# Review - browser toy round 2 (fixes for round 1)

Verdict: **CHANGES NEEDED** (0 blockers, 2 should-fix, 1 nit)

Scope: staged fixes on `web/browser-toy`, `git diff c05f7e1`.

## What I checked
- `node --test "web/test/*.test.mjs"`: 44 passed. Offscreen pytest, run once: 339 passed.
- The built zip, unpacked in a subfolder and loaded in a 360 px iframe in headless Chrome, driven by a
  scratch script. Not checked: Safari, Firefox, Windows, a screen reader, the real itch.io frame.

## Round 1 findings
| # | Finding | Result |
|---|---|---|
| 1 | Long message scrolls the page sideways | Fixed: scroll width 360 at 360 px with an 84-character URL |
| 2 | "i" reads as "l" | Fixed: the title reads "Commit garden" in a screenshot; test added |
| 3 | Footer ignores failed saves | Fixed: the text changes when `setItem` throws and changes back when it works; test added |
| 4 | Select opens the reset dialog | Fixed: the select only chooses. The choice survives "A day passes"; Cancel reverts it; OK plants it at 0 commits. The new button brings findings 1-3 below |
| 5-9 | Zip tool, CLI test, placeholder contrast, ITCH.md title, unused import | Fixed |

## New findings

1. **should-fix** `web/js/app.js:63` - keyboard focus is lost after the plant dialog closes, on Cancel and
   on OK. The browser returns focus to "Plant it", then `showStatus` disables that button, and focus falls
   to `<body>` (measured both ways; Replant returns focus correctly). Screen reader users lose their
   place. Fix: after the dialog, call `$("plant").focus()` in the "Plant it" handler (both outcomes).
2. **should-fix** `web/style.css:27` - a disabled "Plant it" looks exactly like an enabled one: same colour,
   background, opacity and pointer cursor (computed styles compared), because `button` sets its own
   colours and there is no `:disabled` rule. It is disabled on first load, so it looks like a broken
   button. Fix: `button:disabled { opacity: 0.5; cursor: default; }` and limit the hover rule to
   `button:hover:not(:disabled)`.
3. **nit** `web/index.html:35` - at full column width "Plant it" wraps alone onto the next line, away from
   the select it belongs to. Fix: put the label and the button in one flex group that wraps together.
