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
    assert 'style="color:#58AAFF;text-decoration:underline;"' in source


def test_cbx_recent_label_accepts_display_case_metadata_keys():
    label = recent_display_name(
        {"Title": "无职转生", "CustomName": "Lilia x Rudeus", "Number": "03"},
        "fallback.cbx",
    )
    assert label == "无职转生_Lilia x Rudeus_03"


def test_cbx_recent_label_accepts_nested_metadata():
    label = recent_display_name(
        {"metadata": {"title": "漫画名称", "custom_name": "自定义名称", "chapter": "第12话"}},
        "fallback.cbx",
    )
    assert label == "漫画名称_自定义名称_第12话"


def test_cbx_recent_label_deduplicates_case_insensitively():
    label = recent_display_name(
        {"title": "作品", "custom_name": "作品", "number": "第01卷"},
        "fallback.cbx",
    )
    assert label == "作品_第01卷"


def test_card_web_link_sets_anchor_color_and_palette():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert 'style="color:#58AAFF;text-decoration:underline;"' in source
    assert 'QLabel a{color:#58AAFF;text-decoration:underline;}' in source
    assert 'QPalette.ColorRole.Link' in source
    assert 'QPalette.ColorRole.LinkVisited' in source


def test_recent_label_lookup_matches_windows_path_case_and_separator_variants(tmp_path):
    import os
    from comicbox.cbx import recent_label_for_path

    archive = tmp_path / "Comics" / "Issue.cbx"
    archive.parent.mkdir()
    stored_key = str(archive).replace("/", "\\").upper()
    labels = {stored_key: "无职转生_Lilia x Rudeus_03"}
    assert recent_label_for_path(labels, str(archive)) == "无职转生_Lilia x Rudeus_03"


def test_recent_label_lookup_ignores_empty_or_unrelated_keys(tmp_path):
    from comicbox.cbx import recent_label_for_path

    archive = tmp_path / "Issue.cbx"
    labels = {str(tmp_path / "Other.cbx"): "其他作品", str(archive): "  "}
    assert recent_label_for_path(labels, archive) is None
