from pathlib import Path


def test_scanner_prioritizes_saved_cover_then_folder_cover_then_archive():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    body = source.split("def _cover(self, folder: str, cbz_files: list[str]):", 1)[1].split("@Slot()", 1)[0]
    assert body.index("saved = record.get('cover')") < body.index("Discover a likely series cover")
    assert body.index("Discover a likely series cover") < body.index("Fall back to a cover extracted")


def test_series_cover_discovery_supports_cover_names_and_webp():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert "IMAGE_EXTENSIONS" in source
    assert "series + 'cover'" in source
    assert "'poster'" in source
    assert "check.verify()" in source


def test_cover_ready_uses_canonical_path_fallback():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    body = source.split("def _library_cover_ready", 1)[1].split("def _library_scan_finished", 1)[0]
    assert "series_path_key(key) == series_path_key(folder)" in body


def test_manual_upload_moves_cover_into_series_folder_and_preserves_extension():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    body = source.split("def _upload_cover", 1)[1].split("def _show_series_cover", 1)[0]
    assert 'f"{Path(target_folder).name}_cover{suffix}"' in body
    assert 'cover_path = Path(target_folder)' in body
    assert 'source_path.read_bytes()' in body
    assert 'source_path.unlink()' in body
    assert 'if not same_file:' in body
    assert body.index('self._save_library_data()') < body.index('source_path.unlink()')


def test_series_page_child_folder_cards_load_their_own_cover():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    body = source.split("def _show_series_page", 1)[1].split("def _launch_reader_process", 1)[0]
    assert "child_cover = self._series_cover_pixmap(str(child))" in body
    assert "self._make_cover_card(child.name, child_cover" in body


def test_parent_folder_never_borrows_a_descendant_archive_cover():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    body = source.split("def _series_cover_pixmap", 1)[1].split("def _volume_cover_pixmap", 1)[0]
    assert "direct_cbz = self._direct_cbz(folder)" in body
    assert "os.walk(folder)" not in body
