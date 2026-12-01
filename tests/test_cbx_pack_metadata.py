import tempfile
import zipfile
from pathlib import Path

from PIL import Image

from comicbox.cbx import convert_cbz_to_cbx, validate_cbx


def test_pack_metadata_is_written_and_other_fields_stay_empty():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        source = root / "source.cbz"
        image_path = root / "1.png"
        Image.new("RGB", (24, 32), "red").save(image_path)
        with zipfile.ZipFile(source, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.write(image_path, "1.png")
        output = convert_cbz_to_cbx(source, replace_source=False, metadata={
            "title": "Comics", "series": "Comics", "custom_name": "Summer",
            "number": "04", "date": "2026-12-01",
        })
        manifest = validate_cbx(output)
        assert manifest["title"] == "Comics"
        assert manifest["series"] == "Comics"
        assert manifest["custom_name"] == "Summer"
        assert manifest["number"] == "04"
        assert manifest["date"] == "2026-12-01"
        assert manifest["summary"] == ""
        assert manifest["writer"] == ""
        assert manifest["source"] == ""
        assert manifest["language_iso"] == ""
        assert manifest["characters"] == []
        assert manifest["genres"] == []
        assert manifest["tags"] == []
