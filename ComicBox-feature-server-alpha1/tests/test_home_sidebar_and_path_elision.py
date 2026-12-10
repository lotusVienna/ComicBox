from pathlib import Path


def test_sidebar_has_three_vector_navigation_icons_and_centered_brand():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert 'configure_sidebar_nav_button(self.home_nav_button, "home", "首页"' in source
    assert 'configure_sidebar_nav_button(recent_nav, "history", "最近阅读")' in source
    assert 'configure_sidebar_nav_button(fav_nav, "favorite", "收藏")' in source
    assert 'f"{name}.png"' in source
    for icon in ("home", "history", "favorite"):
        assert Path(f"assets/sidebar/{icon}.png").is_file()
    assert 'brand = QLabel("ComicBox")' in source
    assert 'brand.setAlignment(Qt.AlignmentFlag.AlignCenter)' in source
    assert 'series_brand = QLabel("ComicBox")' in source
    assert 'series_brand.setAlignment(Qt.AlignmentFlag.AlignCenter)' in source


def test_home_series_path_is_separate_single_line_elided_label():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert 'path_label = ElidedLabel(f"📁 {path_text}")' in source
    assert 'path_label.setFixedHeight(18)' in source
    assert 'context_target=folder, path_text=folder' in source
    assert 'subtitle = f"{len(own_files)} 本漫画' in source
    assert '\\n📁 {folder}' not in source
