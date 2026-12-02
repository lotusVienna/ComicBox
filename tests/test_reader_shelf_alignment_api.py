from pathlib import Path


def test_reader_shelf_uses_custom_card_instead_of_widget_text_alignment():
    source = (Path(__file__).parents[1] / "comicbox" / "reader.py").read_text(encoding="utf-8")
    assert "self.reader_volume_list.setTextAlignment(" not in source
    assert "class ReaderShelfCard(QWidget):" in source
    assert "self.title_label.setAlignment(Qt.AlignmentFlag.AlignHCenter" in source
    assert "self.reader_volume_list.setItemWidget(item, card)" in source
