import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

from comicbox.cbx import validate_cbx, convert_cbz_to_cbx

if importlib.util.find_spec("PySide6") is not None:
    from comicbox.reader import ImageFolderPackWorker
else:
    ImageFolderPackWorker = None


@unittest.skipIf(ImageFolderPackWorker is None, "PySide6 is required to exercise the GUI worker")
class FolderPackTests(unittest.TestCase):
    def make_images(self, root: Path) -> Path:
        folder = root / "sample-images"
        folder.mkdir()
        for name, color in (("10.png", "red"), ("2.png", "blue"), ("1.png", "green")):
            Image.new("RGB", (32, 48), color).save(folder / name)
        return folder

    def run_worker(self, folder: Path, output: Path, fmt: str):
        worker = ImageFolderPackWorker(str(folder), str(output), fmt)
        result = []
        worker.signals.finished.connect(lambda path, error: result.append((path, error)))
        worker.run()
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0][1], "")
        self.assertEqual(Path(result[0][0]), output)

    def test_default_native_cbx_output_is_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = self.make_images(root)
            output = root / "sample.cbx"
            self.run_worker(folder, output, "CBX")
            manifest = validate_cbx(output)
            self.assertEqual(manifest["page_count"], 3)
            with zipfile.ZipFile(output) as archive:
                self.assertIn("manifest.json", archive.namelist())
                self.assertIn("index.json", archive.namelist())
                self.assertIn("cover.jpg", archive.namelist())


    def test_cbx_metadata_overrides_are_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = self.make_images(root)
            source = root / "packed-source.cbz"
            with zipfile.ZipFile(source, "w", compression=zipfile.ZIP_STORED) as archive:
                for image in sorted(folder.glob("*.png")):
                    archive.write(image, image.name)
            target = convert_cbz_to_cbx(source, replace_source=False, metadata={
                "title": "Comics", "series": "Comics", "custom_name": "Summer",
                "number": "04", "date": "2026-12-01",
            })
            manifest = validate_cbx(target)
            self.assertEqual(manifest["title"], "Comics")
            self.assertEqual(manifest["series"], "Comics")
            self.assertEqual(manifest["custom_name"], "Summer")
            self.assertEqual(manifest["number"], "04")
            self.assertEqual(manifest["date"], "2026-12-01")
            self.assertEqual(manifest["summary"], "")
            self.assertEqual(manifest["writer"], "")
            self.assertEqual(manifest["source"], "")

    def test_cbz_option_creates_regular_zip_comic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = self.make_images(root)
            output = root / "sample.cbz"
            self.run_worker(folder, output, "CBZ")
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(archive.testzip(), None)
                self.assertEqual(set(archive.namelist()), {"1.png", "2.png", "10.png"})

    def test_existing_output_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = self.make_images(root)
            output = root / "sample.cbx"
            output.write_bytes(b"keep")
            worker = ImageFolderPackWorker(str(folder), str(output), "CBX")
            result = []
            worker.signals.finished.connect(lambda path, error: result.append((path, error)))
            worker.run()
            self.assertIn("目标文件已存在", result[0][1])
            self.assertEqual(output.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
