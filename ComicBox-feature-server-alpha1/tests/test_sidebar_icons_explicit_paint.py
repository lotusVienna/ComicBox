from pathlib import Path


def test_sidebar_navigation_draws_icons_with_native_painter_primitives():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert "class SidebarNavButton(QPushButton)" in source
    assert "self.style().drawControl(QStyle.ControlElement.CE_PushButton" in source
    assert "painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)" in source
    assert 'if name == "home":' in source
    assert 'elif name == "history":' in source
    assert 'elif name == "favorite":' in source
    assert "painter.drawPath(heart)" in source
    assert "sidebar_icon_pixmap" not in source
    assert 'padding:9px 14px 9px 42px' in source
    for variable, icon in (
        ("self.home_nav_button", "home"),
        ("recent_nav", "history"),
        ("fav_nav", "favorite"),
        ("series_home_nav", "home"),
        ("series_recent_nav", "history"),
        ("series_fav_nav", "favorite"),
    ):
        assert f'{variable} = SidebarNavButton("{icon}")' in source
