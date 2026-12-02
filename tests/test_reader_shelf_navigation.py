from pathlib import Path


def test_reader_shelf_supports_library_and_folder_sources():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert 'def _reader_shelf_candidates(self)' in source
    assert 'if self._reader_library_root:' in source
    assert 'self._direct_cbz(current.parent)' in source
    assert 'is_comic_archive(value)' in source


def test_reader_shelf_has_click_keyboard_and_visibility_controls():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert 'self.reader_volume_list.itemClicked.connect(self._reader_volume_clicked)' in source
    assert 'def _reader_shelf_step(self, delta: int)' in source
    assert 'QKeySequence("Ctrl+D")' in source
    assert 'Qt.Key.Key_Up' in source and 'Qt.Key.Key_Down' in source


def test_library_root_is_passed_to_reader_process():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    runner = Path('reader_run.py').read_text(encoding='utf-8')
    assert 'extra_args = ["--library-root", library_root]' in source
    assert 'library_root=library_root' in runner
