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


def test_toolbar_buttons_keep_compact_hit_area_and_tooltips():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert 'button.setToolTipDuration(2200)' in source
    assert 'WA_AlwaysShowToolTips' in source
    assert 'QToolButton::menu-indicator { image:none;' in source
    assert '#layoutCycleButton { min-width:36px; max-width:36px;' in source


def test_refresh_and_settings_icons_are_redrawn_pngs():
    from PIL import Image
    for name in ('refresh', 'settings'):
        image = Image.open(Path('assets/toolbar') / f'{name}.png').convert('RGBA')
        assert image.size == (96, 96)
        assert image.getbbox() is not None
