from pathlib import Path


def test_windows_build_includes_sidebar_png_assets_for_both_executables():
    script = Path('build_windows.bat').read_text(encoding='utf-8')
    assert script.count('--add-data "assets\\sidebar;assets\\sidebar"') == 2
    assert 'assets\\sidebar;assets\\sidebar" --collect-all PIL run.py' in script
    assert 'assets\\sidebar;assets\\sidebar" --collect-all PIL reader_run.py' in script


def test_sidebar_png_assets_exist_and_spec_includes_them():
    for icon in ('home.png', 'history.png', 'favorite.png'):
        assert Path('assets/sidebar', icon).is_file()
    spec = Path('ComicBox.spec').read_text(encoding='utf-8')
    assert "('assets/sidebar', 'assets/sidebar')" in spec
