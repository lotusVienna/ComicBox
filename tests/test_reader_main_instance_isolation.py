from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_main_and_reader_use_separate_single_instance_namespaces():
    guard = (ROOT / "comicbox" / "single_instance.py").read_text(encoding="utf-8")
    main = (ROOT / "comicbox" / "main.py").read_text(encoding="utf-8")
    runner = (ROOT / "reader_run.py").read_text(encoding="utf-8")
    assert 'instance_name: str = "main"' in guard
    assert 'self.server_name = f"{self.SERVER_NAME}.{suffix}"' in guard
    assert 'self.shared_memory_key = f"{self.SHARED_MEMORY_KEY}.{suffix}"' in guard
    assert "guard = SingleInstanceGuard()" in main
    assert 'guard = SingleInstanceGuard(instance_name="reader")' in runner


def test_reader_repeated_launch_uses_reader_namespace_for_activation():
    guard = (ROOT / "comicbox" / "single_instance.py").read_text(encoding="utf-8")
    assert 'instance_name: str = "main"' in guard
    assert 'f"{cls.SERVER_NAME}.{suffix}"' in guard
    assert "self.shared_memory.detach()" in guard
