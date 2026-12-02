from pathlib import Path


def test_cover_upload_uses_canonical_series_path_key():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert 'def series_path_key(' in source
    assert 'series_path_key(old_key) == target_folder' in source
    assert 'series_data[target_folder] = record' in source
    assert 'if series_path_key(key) == target_folder' in source


def test_f5_is_application_shortcut_and_excludes_reader():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert 'refresh_action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)' in source
    assert 'self.stack.currentWidget() not in (self.home_page, self.series_page)' in source


def test_version_is_0350():
    assert '0.3.50' in Path('comicbox/version.py').read_text(encoding='utf-8')
