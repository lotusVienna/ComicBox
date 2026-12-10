from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_main_remains_single_instance_but_reader_is_multi_window():
    main = (ROOT / "comicbox" / "main.py").read_text(encoding="utf-8")
    runner = (ROOT / "reader_run.py").read_text(encoding="utf-8")
    guard = (ROOT / "comicbox" / "single_instance.py").read_text(encoding="utf-8")
    assert "guard = SingleInstanceGuard()" in main
    assert "SingleInstanceGuard" not in runner
    assert 'instance_name="reader"' not in runner
    assert "QSharedMemory" in guard


def test_reader_runner_does_not_block_independent_windows():
    runner = (ROOT / "reader_run.py").read_text(encoding="utf-8")
    assert "app.exec()" in runner
    assert "guard.is_primary" not in runner
    assert "guard.on_activate" not in runner
