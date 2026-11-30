from pathlib import Path


def test_toolbar_assets_are_included_in_local_and_release_builds():
    local_build = Path("build_windows.bat").read_text(encoding="utf-8")
    workflow = Path(".github/workflows/release.yml").read_text(encoding="utf-8")
    expected = '--add-data "assets\\toolbar;assets\\toolbar"'
    assert local_build.count(expected) == 2
    assert workflow.count(expected) == 2


def test_toolbar_asset_directory_contains_runtime_pngs():
    assets = Path("assets/toolbar")
    expected = {
        "back.png", "sidebar.png", "search.png", "cover-square.png",
        "cover-portrait.png", "cover-list.png", "refresh.png",
        "folder-plus.png", "settings.png",
    }
    assert expected <= {path.name for path in assets.glob("*.png")}


def test_pyinstaller_spec_already_includes_toolbar_assets():
    spec = Path("ComicBox.spec").read_text(encoding="utf-8")
    assert "('assets/toolbar', 'assets/toolbar')" in spec
