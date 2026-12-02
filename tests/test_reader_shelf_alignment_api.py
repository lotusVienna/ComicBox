from pathlib import Path


def test_reader_shelf_alignment_is_set_on_items_not_list_widget():
    source = (Path(__file__).parents[1] / "comicbox" / "reader.py").read_text(encoding="utf-8")
    assert "self.reader_volume_list.setTextAlignment(" not in source
    assert "item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)" in source
