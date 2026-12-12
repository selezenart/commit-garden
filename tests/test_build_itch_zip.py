"""build_itch_zip: content rules, determinism, forbidden strings."""
import importlib.util
import zipfile
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "build_itch_zip", str(Path(__file__).resolve().parent.parent / "_tools" / "build_itch_zip.py"))
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def _tree(root: Path) -> Path:
    web = root / "web"
    (web / "js" / "sub").mkdir(parents=True)
    (web / "test").mkdir()
    (web / "index.html").write_text("<html></html>\n")
    (web / "style.css").write_text("body{}\n")
    (web / "js" / "main.js").write_text("export const a = 1;\n")
    (web / "js" / "sub" / "b.js").write_text("export const b = 2;\n")
    (web / "js" / "notes.txt").write_text("no\n")
    (web / "js" / ".hidden.js").write_text("no\n")
    (web / "test" / "t.mjs").write_text("no\n")
    (web / "package.json").write_text("{}\n")
    (web / "ITCH.md").write_text("page\n")
    (web / ".DS_Store").write_text("x")
    return web


def test_content_and_root(tmp_path):
    web = _tree(tmp_path)
    out = tmp_path / "o" / "z.zip"
    names = mod.build_zip(web, out)
    assert names == ["index.html", "js/main.js", "js/sub/b.js", "style.css"]
    assert zipfile.ZipFile(str(out)).namelist() == names


def test_deterministic(tmp_path):
    web = _tree(tmp_path)
    mod.build_zip(web, tmp_path / "a.zip")
    mod.build_zip(web, tmp_path / "b.zip")
    assert (tmp_path / "a.zip").read_bytes() == (tmp_path / "b.zip").read_bytes()


@pytest.mark.parametrize("bad", ["https://example.com", "/Users/x", "/home/x", "a@b.co"])
def test_forbidden(tmp_path, bad):
    web = _tree(tmp_path)
    (web / "js" / "main.js").write_text("// ok\nconst s = '%s';\n" % bad)
    with pytest.raises(ValueError) as e:
        mod.build_zip(web, tmp_path / "z.zip")
    assert "js/main.js" in str(e.value) and "line 2" in str(e.value)


def test_repo_url_allowed(tmp_path):
    web = _tree(tmp_path)
    (web / "index.html").write_text('<a href="%s">repo</a>\n' % mod.REPO_URL)
    assert "index.html" in mod.build_zip(web, tmp_path / "z.zip")


def test_cli_error_exit(tmp_path, capsys):
    web = _tree(tmp_path)
    (web / "js" / "main.js").write_text("// ok\nconst s = 'https://example.com';\n")
    assert mod.main(["--web", str(web), "--out", str(tmp_path / "z.zip")]) == 1
    err = capsys.readouterr().err
    assert "js/main.js" in err and "line 2" in err


@pytest.mark.parametrize("name", ["index.html", "style.css"])
def test_missing_required_file(tmp_path, name):
    web = _tree(tmp_path)
    (web / name).unlink()
    with pytest.raises(ValueError) as e:
        mod.build_zip(web, tmp_path / "z.zip")
    assert name in str(e.value)
