from pathlib import Path


def test_multiple_cover_picker_and_persisted_selection_are_present():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert "def _choose_series_cover_if_needed" in source
    assert 're.fullmatch(r"cover(?:[_ -]?\\d+)?"' in source
    assert 'record["cover"] = cover_list.currentItem().data' in source
    assert 'record["cover_candidates_signature"] = signature' in source


def test_series_mode_is_visible_and_menu_marks_active_choice():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert 'self.series_mode_badge = QLabel()' in source
    assert 'continuous.setCheckable(True)' in source
    assert 'independent.setCheckable(True)' in source
    assert 'continuous.setChecked(self.series_mode == "continuous")' in source
    assert 'independent.setChecked(self.series_mode != "continuous")' in source
    assert '当前模式：{self._series_mode_text()}' in source
