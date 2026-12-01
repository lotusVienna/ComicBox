from pathlib import Path

from comicbox.library_modes import manual_mode_entries


def test_manual_mode_shows_each_immediate_mode_a_matching_child():
    root = r"L:\Comics"
    index = {
        root: {"children": [root + r"\Ai", root + r"\Fate", root + r"\Empty", root + r"\同人志"]},
        root + r"\Ai": {"own_files": [], "children": [root + r"\Ai\Ritigo15"], "has_comics": True, "child_count": 1},
        root + r"\Ai\Ritigo15": {"own_files": [root + r"\Ai\Ritigo15\a.cbx"], "children": [], "has_comics": True, "child_count": 0},
        root + r"\Fate": {"own_files": [root + r"\Fate\f.cbz"], "children": [], "has_comics": True, "child_count": 0},
        root + r"\Empty": {"own_files": [], "children": [], "has_comics": False, "child_count": 0},
        root + r"\同人志": {"own_files": [], "children": [], "has_comics": True, "child_count": 0},
    }

    entries = manual_mode_entries(root, index)

    assert list(entries) == [root + r"\Ai", root + r"\Fate", root + r"\同人志"]
    assert entries[root + r"\Ai"]["own_files"] == []
    assert entries[root + r"\Ai"]["child_count"] == 1
    assert entries[root + r"\Fate"]["own_files"] == [root + r"\Fate\f.cbz"]
    assert root not in entries
    assert root + r"\Empty" not in entries


def test_worker_and_cached_render_both_use_manual_mode_entry_helper():
    source = Path("comicbox/reader.py").read_text(encoding="utf-8")
    assert "entries.update(manual_mode_entries(root_key, directory_index))" in source
    assert "entries.update(manual_mode_entries(key, self._directory_index))" in source
