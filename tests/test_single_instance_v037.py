from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_title_uses_single_line_elision():
    source = (ROOT / "comicbox" / "reader.py").read_text(encoding="utf-8")
    assert "class ElidedLabel(QLabel):" in source
    assert "metrics.elidedText(self._full_text, Qt.TextElideMode.ElideRight, available)" in source
    assert "name = ElidedLabel(title)" in source

def test_shared_memory_is_authoritative_single_instance_lock():
    guard = (ROOT / "comicbox" / "single_instance.py").read_text(encoding="utf-8")
    main = (ROOT / "comicbox" / "main.py").read_text(encoding="utf-8")
    assert "QSharedMemory(self.SHARED_MEMORY_KEY, self)" in guard
    assert "self.shared_memory.create(1)" in guard
    assert "self.shared_memory.detach()" in guard
    assert main.index("guard = SingleInstanceGuard()") < main.index("window = ComicReader(")
    assert "if not guard.is_primary:" in main
    assert "ACTIVATE" in guard
