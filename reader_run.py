from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from comicbox.reader import ComicReader


def resource_path(relative_path: str) -> str:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return str(base / relative_path)


def main() -> int:
    archive_path = next((arg for arg in sys.argv[1:] if arg.lower().endswith((".cbz", ".cbx"))), None)
    if not archive_path or not Path(archive_path).is_file():
        app = QApplication(sys.argv[:1])
        QMessageBox.information(None, "ComicBox Reader", "请通过双击 CBZ/CBX 文件或从 ComicBox 漫画库打开漫画。")
        return 2
    app = QApplication(sys.argv[:1])
    app.setApplicationName("ComicBox Reader")
    app.setWindowIcon(QIcon(resource_path("assets/comicbox.ico")))
    window = ComicReader(standalone_path=archive_path)
    window.setWindowIcon(QIcon(resource_path("assets/comicbox.ico")))
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
