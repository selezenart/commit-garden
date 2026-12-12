# Review - browser toy round 3 (fixes for round 2)

Verdict: **APPROVED** (0 blockers, 0 should-fix, 0 nits)

Scope: `git diff b994124 873fa2e` (branch `web/browser-toy`), the three round 2 findings and regressions only.

| # | Round 2 finding | Result |
|---|---|---|
| 1 | Focus lost after the plant dialog | Fixed: focus lands on the plant select after Cancel and after OK; Replant still returns focus to its button |
| 2 | Disabled "Plant it" looks enabled | Fixed: transparent, dashed border, muted text, default cursor, no hover change |
| 3 | "Plant it" wraps away from its select | Fixed: label, select and button wrap as one group |

## What I checked
- `node --test "web/test/*.test.mjs"`: 44 passed. Pytest not rerun: no Python file changed (339 passed in round 2).
- The built zip in a 360 px iframe from a subfolder, headless Chrome: no sideways scroll, and the
  choose / cancel / confirm flow and the save-state footer still work. Screenshot at 800 px checked.

## Not checked
Safari, Firefox, Windows, a screen reader, a real phone, the real itch.io frame (owner checks M-W1 and
M-W2), and the CI `web` job on GitHub.
