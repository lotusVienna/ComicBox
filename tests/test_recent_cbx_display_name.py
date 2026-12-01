from pathlib import Path

from comicbox.cbx import recent_display_name


def test_cbx_recent_label_uses_title_custom_name_and_number():
    label = recent_display_name(
        {"title": "Eris Greyrat", "custom_name": "Eris Greyrat 01", "number": "第01卷"},
        "fallback.cbx",
    )
    assert label == "Eris Greyrat_Eris Greyrat 01_第01卷"


def test_cbx_recent_label_skips_missing_metadata_fields():
    assert recent_display_name({"title": "漫画名称", "number": "第03话"}, "fallback.cbx") == "漫画名称_第03话"


def test_cbx_recent_label_falls_back_to_archive_stem():
    assert recent_display_name({}, Path("fallback.cbx")) == "fallback"


def test_recent_sidebar_uses_metadata_label_only_for_cbx():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert 'Path(path).suffix.lower() == ".cbx" else Path(path).name' in source
    assert '"recent_cbz_labels": self._library_data.get("recent_cbz_labels", {})' in source
    assert 'self._library_data["recent_cbz_labels"]' in source


def test_card_web_link_uses_refined_blue_color():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert "color:#58aaff;text-decoration:underline;" in source
