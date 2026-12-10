from pathlib import Path


def test_cover_picker_is_manual_and_local_images_are_all_listed():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert "def _search_cover" in source
    assert "local_candidates = [p for p in Path(target_folder).iterdir()" in source
    assert "p.suffix.lower() in IMAGE_EXTENSIONS" in source
    assert "local_list.itemDoubleClicked.connect" in source
    assert "双击任意图片即可设为封面" in source
    assert "self._choose_series_cover_if_needed(target)" not in source


def test_series_mode_is_shown_in_bottom_left_not_as_menu_checkmark():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert "QActionGroup" not in source
    assert "continuous.setCheckable(True)" not in source
    assert "independent.setCheckable(True)" not in source
    assert 'self.statusBar().addWidget(self.series_mode_status, 0)' in source
    assert 'self._update_series_mode_status()' in source
    assert 'label.setText(f"当前模式：{text}")' in source
    assert "series_mode_badge" not in source
    assert "当前系列阅读模式：" not in source
