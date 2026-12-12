# Review - browser toy round 1

Verdict: **CHANGES NEEDED** (0 blockers, 4 should-fix, 5 nits)

Scope: `git diff e9c4f92 c05f7e1` (branch `web/browser-toy`), against `design-web.md` and T15-T21.

## What I checked
- `node --test "web/test/*.test.mjs"`: 42 passed. Offscreen pytest, run once: 337 passed.
- Port fidelity: the render fixtures reach every branch in `web/js/render/` except three that cannot
  be reached (`cactus.js:67,70` with no arms at 10+ commits, `headRadius(0)`). An extra scratch sweep
  of 21,384 Python renders (4 species, 0-31 and 99 commits, 9 wilts around the thresholds, 3 leans,
  6 phases) matches the JS output with 0 differences. `model.js` matches `model.py` line by line.
- XSS: messages reach the page only through `textContent`, `title` and `setAttribute`. An
  `<img onerror>` message created no element in headless Chrome.
- itch.io: no `window.confirm`, only relative paths; the real zip, unpacked in a subfolder and loaded in
  an iframe, works. Two zip builds are byte-identical and hold the 14 runtime files only.
- CI `web` job: correct command, Node 24, read-only permissions. Not yet seen running on GitHub.
- Privacy: no names, emails or home paths in the diff (grep hits are the checker's own patterns);
  commits use the handle and the noreply address.
- Not checked: Safari, Firefox, a screen reader, a real phone, the real itch.io frame.

## Findings

1. **should-fix** `web/style.css:19` - a long message without spaces makes the page scroll sideways on a
   phone. `.detail` has no wrapping rule, and up to 60 characters are shown. Measured at 360 px with an
   84-character URL as the message: scroll width 458, client width 360. This breaks design 9 ("360 px
   without horizontal scroll"). Fix: add `overflow-wrap: anywhere` to `.detail`.
2. **should-fix** `web/js/font.js:8` - the "i" is a solid 7-row bar with no dot, so the title reads
   "CommIt garden" / "Commlt garden" (checked in a screenshot). Fix: leave row 1 empty:
   `G("##", "..", "##", "##", "##", "##", "##", "..", "..")`. Add a test that "i" has an empty row
   between dot and stem.
3. **should-fix** `web/js/toy.js:24,27` - `save()` ignores the `false` from `saveToy`, and `persisted` is
   set once at load by a 1-byte probe. If a later write fails (quota full, storage revoked), the footer
   still says "Your garden is saved in this browser only." and progress is lost on reload. Confirmed by
   making `setItem` throw after load. Fix: `let persisted`, set it from every `saveToy` result; test
   with a storage whose `setItem` starts to throw after the probe, and recovers.
4. **should-fix** `web/js/app.js:110` - the plant select acts on `change`. Where arrow keys change a
   closed select directly (Chrome and Firefox on Windows/Linux), the first Down press opens the
   reset dialog, and Cancel goes back to the old plant. A keyboard user cannot arrow from sprout to
   sunflower without first accepting cactus (Alt+Down to open the list is the only way round). From
   known browser behaviour, not reproduced on macOS. Fix: let the select only choose, and apply it with
   a "Change plant" button next to it (then the dialog); do not reset the choice in `showStatus`
   unless the plant really changed.
5. **nit** `_tools/build_itch_zip.py:28` - a missing `index.html` or `style.css` is skipped silently, so
   the tool exits 0 with a zip itch.io cannot play. Fix: raise `ValueError` for either and test it.
6. **nit** `tests/test_build_itch_zip.py:61-63` - `test_cli_error_exit` proves nothing: it ignores its
   own tree, runs on the real `web/` and accepts 0 or 1. Fix: give `main` a testable web directory (for
   example `--web`), put a forbidden string in it, and assert exit 1 and the file and line on stderr.
7. **nit** `web/style.css:26` - placeholder `#7d7390` on `#15111c` is 4.19:1, below the 4.5:1 AA minimum.
   Fix: a lighter colour, for example `#8f85a3`. The input border (`#3b3049`, 1.35:1 on the page) is
   also below 3:1 for controls, but that is the design's colour: the owner decides.
8. **nit** `web/ITCH.md:7` - title is "Commit Garden"; the orchestrator decision Q2 in `design-web.md`
   says "commit-garden". Fix: use the decided title.
9. **nit** `_tools/export_web_fixtures.py:13` - unused import `replace`. Fix: remove it.
