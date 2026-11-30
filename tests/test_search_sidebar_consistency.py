from pathlib import Path


def test_search_icon_is_positioned_independently_from_text_cursor():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert "class SearchLineEdit(QLineEdit):" in source
    assert "self.setTextMargins(40, 0, 8, 0)" in source
    # 16px icon at x=18px => center x=26px, centered between frame and text start.
    assert "self._search_icon.setGeometry(18," in source
    assert "self._search_icon.setGeometry(18," in source
    assert "self.library_search_edit = SearchLineEdit()" in source
    assert "self.series_search_edit = SearchLineEdit()" in source
    assert 'addAction(toolbar_icon("search")' not in source


def test_home_and_series_share_one_resizable_sidebar_width():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert '"layout/library_sidebar_width"' in source
    assert "def _sync_library_sidebar_width(self, source: QSplitter, target: QSplitter, position: int):" in source
    assert "self.home_splitter, self.series_page_splitter, position" in source
    assert "self.series_page_splitter, self.home_splitter, position" in source
    assert "self.series_sidebar.setMaximumWidth(520)" in source
    assert "self.home_sidebar.setMaximumWidth(520)" in source
