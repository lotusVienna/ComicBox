from pathlib import Path

import pytest
from fastapi import HTTPException

from app import main


def configure_gallery_roots(monkeypatch, tmp_path: Path):
    library = tmp_path / "Comics"
    dedicated = library / "ComicBox-Imports"
    (dedicated / "nested").mkdir(parents=True)
    outside = library / "Other"
    outside.mkdir()
    monkeypatch.setattr(main.settings, "library_root", library)
    monkeypatch.setattr(main, "_GALLERY_OUTPUT_ROOT", dedicated)
    return library, dedicated, outside


def test_gallery_output_root_maps_only_dedicated_folder(monkeypatch, tmp_path):
    library, dedicated, _ = configure_gallery_roots(monkeypatch, tmp_path)

    resolved, sidecar = main._gallery_to_sidecar(str(dedicated))
    assert resolved == dedicated
    assert sidecar == "/imports"

    resolved, sidecar = main._gallery_to_sidecar(str(dedicated / "nested"))
    assert resolved == dedicated / "nested"
    assert sidecar == "/imports/nested"


def test_gallery_picker_rejects_other_library_directories(monkeypatch, tmp_path):
    library, dedicated, outside = configure_gallery_roots(monkeypatch, tmp_path)

    with pytest.raises(HTTPException) as exc:
        main._gallery_to_sidecar(str(outside))
    assert exc.value.status_code == 400

    with pytest.raises(HTTPException):
        main._gallery_to_sidecar(str(library))


def test_sidecar_paths_are_presented_as_virtual_gallery_paths(monkeypatch, tmp_path):
    _, dedicated, _ = configure_gallery_roots(monkeypatch, tmp_path)
    assert main._sidecar_to_gallery("/imports") == str(dedicated)
    assert main._sidecar_to_gallery("/imports/nested/book.cbx") == str(dedicated / "nested" / "book.cbx")
