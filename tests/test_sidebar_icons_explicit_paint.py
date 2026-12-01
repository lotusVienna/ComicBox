from pathlib import Path


def test_sidebar_navigation_uses_explicit_icon_painting():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert "class SidebarNavButton(QPushButton)" in source
    assert "self.style().drawControl(QStyle.ControlElement.CE_PushButton" in source
    assert "painter.drawPixmap(14, (self.height() - icon.height()) // 2, icon)" in source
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
