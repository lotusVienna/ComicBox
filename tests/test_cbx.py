import tempfile
import unittest
import zipfile
from pathlib import Path
from PIL import Image

from comicbox.cbx import convert_cbz_to_cbx, validate_cbx, default_manifest


class CBXTests(unittest.TestCase):
    def make_cbz(self, folder: Path) -> Path:
        image_dir = folder / "images"
        image_dir.mkdir()
        for name, color in [("10.png", "red"), ("2.png", "blue"), ("1.png", "green")]:
            Image.new("RGB", (40, 60), color).save(image_dir / name)
        archive = folder / "sample.cbz"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as zf:
            for path in image_dir.iterdir():
                zf.write(path, path.name)
        return archive

    def test_manifest_has_selected_fields_and_no_volume(self):
        manifest = default_manifest("Custom")
        self.assertIn("custom_name", manifest)
        self.assertNotIn("volume", manifest)
        self.assertEqual(manifest["reading_direction"], "rtl")

    def test_conversion_replaces_cbz_and_preserves_natural_page_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = self.make_cbz(Path(tmp))
            target = convert_cbz_to_cbx(source, replace_source=True)
            self.assertTrue(target.exists())
            self.assertFalse(source.exists())
            manifest = validate_cbx(target)
            self.assertEqual(manifest["page_count"], 3)
            with zipfile.ZipFile(target) as zf:
                import json
                index = json.loads(zf.read("index.json"))
                self.assertEqual([p["original_name"] for p in index["pages"]], ["1.png", "2.png", "10.png"])
                self.assertIn("cover.jpg", zf.namelist())

    def test_existing_target_never_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = self.make_cbz(Path(tmp))
            target = source.with_suffix(".cbx")
            target.write_bytes(b"keep")
            with self.assertRaises(FileExistsError):
                convert_cbz_to_cbx(source)
            self.assertTrue(source.exists())
            self.assertEqual(target.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
