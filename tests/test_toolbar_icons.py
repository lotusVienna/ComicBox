from pathlib import Path
import xml.etree.ElementTree as ET


def test_toolbar_svg_assets_are_valid_and_complete():
    assets = Path("assets/toolbar")
    expected = {
        "back", "sidebar", "search", "cover-square", "cover-portrait",
        "cover-list", "refresh", "folder-plus", "settings",
    }
    assert {p.stem for p in assets.glob("*.svg")} == expected
    for svg in assets.glob("*.svg"):
        root = ET.parse(svg).getroot()
        assert root.tag.endswith("svg")


def test_series_toolbar_uses_requested_icon_actions():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert 'configure_toolbar_icon_button(self.back_home_button, "back", "返回")' in source
    assert 'configure_toolbar_icon_button(self.series_sidebar_hide_button, "sidebar", "隐藏 / 显示侧栏")' in source
    assert 'self.series_search_edit.addAction(toolbar_icon("search")' in source
    assert 'configure_toolbar_icon_button(self.series_refresh_button, "refresh", "刷新漫画库")' in source
    assert 'configure_toolbar_icon_button(self.series_add_folder_button, "folder-plus", "添加目录")' in source
    assert 'configure_toolbar_icon_button(self.series_settings_button, "settings", "设置")' in source
    assert '"cover-list" if mode == "list"' in source
