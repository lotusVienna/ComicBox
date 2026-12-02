from pathlib import Path


def test_reader_shelf_is_scoped_to_current_file_folder():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert 'def _reader_shelf_candidates(self)' in source
    assert 'folder = current if current.is_dir() else current.parent' in source
    assert 'self._direct_cbz(folder)' in source
    block = source[source.index('def _reader_shelf_candidates'):source.index('def _refresh_reader_shelf')]
    assert 'self._reader_library_root' not in block


def test_reader_shelf_has_click_keyboard_and_visibility_controls():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert 'self.reader_volume_list.itemClicked.connect(self._reader_volume_clicked)' in source
    assert 'def _reader_shelf_step(self, delta: int)' in source
    assert 'QKeySequence("Ctrl+D")' in source
    assert 'Qt.Key.Key_Up' in source and 'Qt.Key.Key_Down' in source


def test_main_reader_launch_does_not_pass_whole_library_root():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert 'extra_args = []' in source
    assert "Reader determines its shelf from the opened file's parent folder." in source


def test_standalone_reader_accepts_webp_and_other_image_files():
    runner = Path('reader_run.py').read_text(encoding='utf-8')
    reader = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert '".webp"' in runner
    assert 'def _open_standalone_source(self)' in reader
    assert 'self._load_pages(str(source), [str(source)])' in reader
    assert 'source_path.read_bytes()' in reader


def test_webp_file_association_is_optional_and_targets_reader():
    installer = Path('installer/ComicBox.iss').read_text(encoding='utf-8')
    assert 'Name: "webpassoc"' in installer
    assert 'ComicBoxReader\\ComicBoxReader.exe' in installer
    assert 'Tasks: webpassoc' in installer


def test_reader_shelf_items_include_cover_and_metadata_label():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert 'def _reader_shelf_label(self, path: str) -> str:' in source
    assert 'manifest, _ = read_cbx(source)' in source
    assert 'recent_display_name(manifest, source)' in source
    assert 'self._volume_cover_pixmap(path, QSize(126, 189))' in source
    assert 'self.reader_volume_list.setIconSize(QSize(126, 189))' in source
    assert 'self.reader_volume_list.setGridSize(QSize(218, 232))' in source
    assert 'item.setSizeHint(QSize(218, 232))' in source
    assert 'QListWidgetItem(QIcon(cover) if not cover.isNull() else QIcon(), label)' in source
    assert 'setViewMode(QListWidget.ViewMode.IconMode)' in source
    assert 'setTextElideMode(Qt.TextElideMode.ElideRight)' in source


def test_reader_up_down_keys_are_intercepted_from_child_widgets():
    source = Path('comicbox/reader.py').read_text(encoding='utf-8')
    assert 'for widget in [self.reader_page, *self.reader_page.findChildren(QWidget)]:' in source
    assert 'widget.installEventFilter(self)' in source
    block = source[source.index('def eventFilter(self, watched, event):'):source.index('def keyPressEvent(self, event):')]
    assert 'Qt.Key.Key_Up' in block
    assert 'Qt.Key.Key_Down' in block
    assert 'self._reader_shelf_step(-1)' in block
    assert 'self._reader_shelf_step(1)' in block
