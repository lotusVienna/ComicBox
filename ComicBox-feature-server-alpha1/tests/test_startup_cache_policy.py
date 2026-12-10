from pathlib import Path


def _method_source(name: str) -> str:
    source = (Path(__file__).parents[1] / "comicbox" / "reader.py").read_text(encoding="utf-8")
    start = source.index(f"    def {name}(")
    next_method = source.find("\n    def ", start + 5)
    if next_method < 0:
        next_method = len(source)
    return source[start:next_method]


def test_startup_with_cached_index_does_not_schedule_nas_scan():
    source = _method_source("_startup_library_load")
    cached_branch = source.split("if self._directory_index:", 1)[1].split("self._refresh_recent()", 1)[0]
    assert "_render_cached_library()" in cached_branch
    assert "_refresh_recent()" not in cached_branch


def test_cached_render_does_not_stat_nas_files_for_recent_order():
    source = _method_source("_render_cached_library")
    assert 'self._library_data.get("recent_cbz", [])' in source
    assert "os.path.getmtime" not in source
    assert ".stat()" not in source
