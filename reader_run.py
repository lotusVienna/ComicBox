from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from comicbox.reader import ComicReader
from comicbox.single_instance import SingleInstanceGuard


def resource_path(relative_path: str) -> str:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return str(base / relative_path)


def main() -> int:
    args = sys.argv[1:]
    archive_path = next((arg for arg in args if arg.lower().endswith((".cbz", ".cbx"))), None)
    library_root = None
    if "--library-root" in args:
        index = args.index("--library-root")
        if index + 1 < len(args):
            library_root = args[index + 1]
    if not archive_path or not Path(archive_path).is_file():
        app = QApplication(sys.argv[:1])
        QMessageBox.information(None, "ComicBox Reader", "请通过双击 CBZ/CBX 文件或从 ComicBox 漫画库打开漫画。")
        return 2
    app = QApplication(sys.argv[:1])
    app.setApplicationName("ComicBox")
    guard = SingleInstanceGuard(instance_name="reader")
    if not guard.is_primary:
        return 0
    app.setWindowIcon(QIcon(resource_path("assets/comicbox.ico")))
    window = ComicReader(standalone_path=archive_path, library_root=library_root)
    window.setWindowIcon(QIcon(resource_path("assets/comicbox.ico")))
    window.show()

    def activate_existing_window():
        if window.isMinimized():
            window.showNormal()
        else:
            window.show()
        window.raise_()
        window.activateWindow()

    guard.on_activate = activate_existing_window
    app.aboutToQuit.connect(guard.close)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
