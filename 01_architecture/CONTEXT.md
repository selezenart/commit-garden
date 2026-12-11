# 01_architecture - design plus task list

One job: turn the SOW into a design and a list of tasks that implementers can build independently.

## Inputs
- Reference (every run): `../00_brief/SOW.md`, `../00_brief/addendum-2026-12-11.md`, `../00_brief/demo-reference.png`

Do NOT load: code, other stages' outputs.

## Process
1. If the SOW is missing, stop and say so.
2. Write `design.md`: modules and their interfaces (function signatures), data shapes (state.json, config.toml, event lines), the pixel-plant drawing rules, error handling, how each SOW acceptance criterion is met. Name open questions instead of guessing.
3. Write `tasks.md`: tasks grouped by SOW milestone (1-4; 5 is out of scope). Each task has an id (`T01`...), goal, files it owns (no two parallel tasks own the same file), dependencies, acceptance checks (commands to run), and whether it needs the owner (manual checks on Linux/Windows).

## Outputs
- `design.md` -> `output/`
- `tasks.md` -> `output/`

## Check
The orchestrator (or owner) reads both. Verdict as the first line of `output/check.md` (`pass` or `fail: <why>`).
