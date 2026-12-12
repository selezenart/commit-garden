# CI findings, first run on PR #4 (all 12 jobs red)

1. **All macOS + Ubuntu:** `test_writer.py::test_line_format_and_json_shape` expects `+01:00`, runner is UTC. Same instant. Test depends on the machine timezone.
2. **Ubuntu 3.12-3.14:** `test_qt_adapters.py::test_watcher_survives_rotation`. Real reader gap: delete + recreate with the same size can reuse the inode on Linux, so neither "inode changed" nor "size < offset" fires and the new line is never read.
3. **Ubuntu 3.9:** setup-python has no 3.9 for Ubuntu 26.04 (`ubuntu-latest`). No tests ran.
4. **Windows, all versions:** `test_app.py::test_dispatch_autostart` compares `/x/y` with `\x\y` (test only).
5. **Windows, all versions:** `test_single_instance_notify`, `test_listen_fails_when_live_owner`, `test_single_instance_connect_cycles_subprocess`. On Windows `QLocalServer` is a named pipe: a second `listen()` on the same name succeeds while the first owner lives, and the "show" message never arrives. App bug: two widgets could run, and a second launch would not focus the first.
6. **Python 3.9 (macOS, Windows; an older PySide6-Essentials is resolved there):** `test_acceptance.py::test_addendum_species_in_menu_config_and_all_render`, `test_widget.py::{test_menu_contents,test_other_signals,test_plant_confirm}`: `RuntimeError: Internal C++ object (QMenu/QAction) already deleted`. Object lifetime of submenus/actions; may also break the real right-click menu on 3.9.
