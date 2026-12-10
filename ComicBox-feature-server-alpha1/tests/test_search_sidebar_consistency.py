from pathlib import Path


def test_search_fields_have_no_magnifier_icon():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert "self.library_search_edit = QLineEdit()" in source
    assert "self.series_search_edit = QLineEdit()" in source
    assert "class SearchLineEdit" not in source
    assert "_search_icon" not in source
    assert 'setPlaceholderText("搜索名称、角色、类型、标签…")' in source


def test_home_and_series_share_one_resizable_sidebar_width():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert '"layout/library_sidebar_width"' in source
    assert "def _sync_library_sidebar_width(self, source: QSplitter, target: QSplitter, position: int):" in source
    assert "self.home_splitter, self.series_page_splitter, position" in source
    assert "self.series_page_splitter, self.home_splitter, position" in source
    assert "self.series_sidebar.setMaximumWidth(520)" in source
    assert "self.home_sidebar.setMaximumWidth(520)" in source
