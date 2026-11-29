import tempfile
import unittest
import zipfile
from pathlib import Path
from PIL import Image

from comicbox.cbx import convert_cbz_to_cbx, validate_cbx, default_manifest, update_cbx_metadata, read_cbx
from comicbox.catalog import ComicCatalog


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

    def test_metadata_update_preserves_pages_and_validates(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = self.make_cbz(Path(tmp))
            target = convert_cbz_to_cbx(source, replace_source=False)
            before = target.stat().st_size
            updated = update_cbx_metadata(target, {"title": "无职转生", "custom_name": "测试自定义名", "genres": ["奇幻", "冒险"]})
            self.assertEqual(updated["title"], "无职转生")
            self.assertEqual(updated["custom_name"], "测试自定义名")
            self.assertEqual(updated["display_name"], "测试自定义名")
            updated = update_cbx_metadata(target, {"custom_name": "爱丽儿", "number": "01"})
            self.assertEqual(updated["display_name"], "爱丽儿 01")
            manifest, index = read_cbx(target)
            self.assertEqual(manifest["page_count"], 3)
            self.assertEqual(len(index["pages"]), 3)
            self.assertTrue(target.exists())

    def test_sqlite_catalog_uses_file_fingerprint(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = self.make_cbz(Path(tmp))
            target = convert_cbz_to_cbx(source, replace_source=False)
            manifest, index = read_cbx(target)
            catalog = ComicCatalog(Path(tmp) / "catalog.sqlite3")
            catalog.upsert(target, manifest, index)
            cached = catalog.get(target)
            self.assertEqual(cached["metadata"]["page_count"], 3)
            self.assertEqual(len(cached["page_index"]["pages"]), 3)
            catalog.set_progress(target, 2)
            self.assertEqual(catalog.get(target)["last_page"], 2)
            self.assertIn(str(target.resolve()), catalog.search_paths("sample"))


if __name__ == "__main__":
    unittest.main()
