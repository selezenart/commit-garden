# Review - release polish round 1 (T12-T14)

Verdict: **CHANGES NEEDED** (no blockers, 2 should-fix, 3 nits)

Scope: `git diff origin/main 27028a2` (branch `polish/release-prep`), tasks T12-T14 in
`01_architecture/output/tasks.md`, notes `02_build/output/T12.md`..`T14.md`.

## What I checked
- Offscreen pytest, run once (`QT_QPA_PLATFORM=offscreen`, home/XDG/events env pointed at scratch):
  **325 passed, exit 0**. The `test_ac7_gif_file_exists` xfail is gone and the test passes. No skips
  on macOS. I started no Qt process on the real display.
- GIF: `_tools/make_gif.py` ran twice into scratch. The two outputs are byte-identical, and both
  match the committed `docs/garden.gif` (83 frames, 192x216, 76064 bytes). I decoded the GIF with
  my own pure-Python LZW decoder (scratch only, not in the repo). All 83 frames match the
  encoder's input pixel for pixel, so the code-width switch and the 4096 reset are correct. The
  script imports only stdlib, PySide6 (through commit_garden's renderer) and commit_garden. No new
  dependencies.
- Qt modules: `src`, `tests` and `_tools` import only QtCore, QtGui, QtWidgets and QtNetwork.
  PySide6-Essentials ships all four. `doctor`'s `import PySide6` works with Essentials, and T13
  checked it in a fresh venv. Note: the local `.venv` still has the full PySide6, so the local
  pytest does not prove Essentials is enough. T13's fresh-venv run does.
- CI won't silently skip everything. `conftest.py` forces offscreen, and `qapp` asserts the
  `offscreen` platform, so a broken Qt install fails instead of skipping. The only conditional
  skips are git-missing, `win32` (below) and missing goldens.
- Linux libs: the `apt` list covers what offscreen QtGui needs (EGL/GL, xkbcommon, fontconfig,
  dbus, glib). On ubuntu-24.04, `libglib2.0-0` resolves to its single provider `libglib2.0-0t64`.
- Caching: `cache: pip` keyed on `pyproject.toml` is fine. The install command quoting works in
  pwsh and bash.
- Every classifier is a real trove classifier. `project.urls` and `authors` (handle only, no
  email) are valid.
- The changed `.py` files parse with `feature_version=(3, 9)`.
- Privacy: the changed files contain no home paths, real names or emails (only `~/...`
  documentation and the `me@x.io` test fixture). No path strings in the GIF. Both commits have the
  noreply author and committer.
- README: the badge URL matches the workflow file. The GIF link resolves. The TODO comment is
  removed.

## Findings

1. **should-fix** - `tests/test_writer.py:18`, `tests/test_garden_events.py:16`: the module-level
   `pytestmark` skip on `win32` is too broad. It skips `test_windows_noop` (`test_writer.py:79`)
   and `test_windows_writes_nothing` (`test_garden_events.py:181`). These are the tests that prove
   the Windows no-op, and Windows is the only OS where they check something real. Both pass on real
   Windows: `append_event` returns False before any POSIX call. The skip also drops tests that do
   not depend on a real append: `test_oversized_line_not_written` (`test_writer.py:86`, returns
   False on Windows anyway), `test_widget_center_matches_frame_geometry` (153),
   `test_widget_center_scales_by_ratio_on_x11` (162), `test_write_failure_never_breaks_the_app`
   (172) and `test_x11_scaling_keeps_screen_origin` (270). So Windows CI never runs the Windows
   writer path.
   Fix: remove the module-level marks. Add a shared `posix_writer = pytest.mark.skipif(sys.platform == "win32", ...)`
   and put it only on the tests that assert a line was written or check file modes. Leave the
   two Windows tests and the geometry tests unmarked. The `test_acceptance_v11.py:12` module skip
   is justified, because all three of its tests assert written lines.

2. **should-fix** - `pyproject.toml:11` (`license = { text = "MIT" }`) and `pyproject.toml:19`
   (`License :: OSI Approved :: MIT License`): this is the pre-PEP 639 style. Since setuptools 77,
   both the TOML table form and License classifiers raise `SetuptoolsDeprecationWarning`, and
   setuptools set their support end date to 2026-02-18, which has already passed.
   `[build-system] requires = ["setuptools>=61"]` has no upper bound, so pip and CI always build
   with the newest setuptools, and a release that turns the warning into an error breaks every
   install. T13's fresh-venv install worked, so it does not break today. I could not see the
   build warnings offline because `.venv` has no setuptools.
   Fix: `license = "MIT"`, `license-files = ["LICENSE"]`, drop the License classifier, and set
   `requires = ["setuptools>=77"]`. setuptools 77 runs on Python 3.9, so the 3.9 support stays.

3. **nit** - `pyproject.toml:28` claims `Programming Language :: Python :: 3.14`, but the CI
   matrix (`.github/workflows/ci.yml:19`) stops at 3.13, and T13 did not run 3.14 either. Add
   `"3.14"` to the matrix, or drop the classifier until it has been tested.

4. **nit** - `.github/workflows/ci.yml:3-5`: `push:` and `pull_request:` have no branch filter,
   so every commit on a PR branch runs the 9-job matrix twice. Fix:
   `push: { branches: [main] }` and keep `pull_request:`.

5. **nit** - `README.md:18-21`: "The only runtime dependency is `PySide6-Essentials` ...
   `tomli` is added on Python older than 3.11" contradicts itself. Reword to "Runtime
   dependencies: `PySide6-Essentials` (plus `tomli` on Python < 3.11)".

## Not verifiable here
- The Linux and Windows CI jobs only run after the push (T14 says so). On Windows, the two
  real-git tests (`tests/test_acceptance.py:127`, `tests/test_gitscan.py:129`) pass git a reduced
  env (`PATH`, `HOME` and the two git config vars only). If Windows git needs more variables,
  they fail there. Check the first Windows run.
