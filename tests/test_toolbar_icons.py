from pathlib import Path
from PIL import Image


def test_toolbar_png_assets_are_valid_and_complete():
    assets = Path("assets/toolbar")
    expected = {
        "back", "sidebar", "search", "cover-square", "cover-portrait",
        "cover-list", "refresh", "folder-plus", "settings",
    }
    pngs = list(assets.glob("*.png"))
    assert {p.stem for p in pngs} == expected
    for png in pngs:
        with Image.open(png) as image:
            assert image.format == "PNG"
            assert image.size == (96, 96)
            assert image.mode in ("RGBA", "RGB")


def test_toolbar_icon_loader_uses_png_for_qt_compatibility():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert 'f"{name}.png"' in source
    assert 'configure_toolbar_icon_button(self.back_home_button, "back", "返回")' in source
    assert 'configure_toolbar_icon_button(self.series_sidebar_hide_button, "sidebar", "隐藏 / 显示侧栏")' in source
    assert 'self.series_search_edit.addAction(toolbar_icon("search")' in source
    assert 'configure_toolbar_icon_button(self.series_refresh_button, "refresh", "刷新漫画库")' in source
    assert 'configure_toolbar_icon_button(self.series_add_folder_button, "folder-plus", "添加目录")' in source
    assert 'configure_toolbar_icon_button(self.series_settings_button, "settings", "设置")' in source
    assert '"cover-list" if mode == "list"' in source



def test_windows_build_and_release_bundle_toolbar_assets():
    build_script = Path("build_windows.bat").read_text(encoding="utf-8")
    workflow = Path(".github/workflows/release.yml").read_text(encoding="utf-8")
    assert '--add-data "assets\\toolbar;assets\\toolbar"' in build_script
    assert '--add-data "assets\\toolbar;assets\\toolbar"' in workflow
