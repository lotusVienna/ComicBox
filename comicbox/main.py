from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from .single_instance import SingleInstanceGuard

from .reader import ComicReader
from .updater import find_update, download_and_install


def resource_path(relative_path: str) -> str:
    """Resolve assets both in development and inside a PyInstaller bundle."""
    base_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return str(base_path / relative_path)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ComicBox")
    guard = SingleInstanceGuard()
    if not guard.is_primary:
        return 0
    app.setWindowIcon(QIcon(resource_path("assets/comicbox.ico")))

    args = sys.argv[1:]
    archive_arg = next((arg for arg in args if Path(arg).suffix.lower() in {".cbz", ".cbx", ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"} and Path(arg).is_file()), None)
    library_root = None
    if "--library-root" in args:
        index = args.index("--library-root")
        if index + 1 < len(args):
            library_root = args[index + 1]
    window = ComicReader(standalone_path=archive_arg, library_root=library_root)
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

    def check_updates():
        try:
            update = find_update()
            if not update:
                QMessageBox.information(window, "检查更新", "当前已是最新版本。")
                return
            answer = QMessageBox.question(
                window,
                "发现新版本",
                f"发现 ComicBox {update['version']}。\n是否下载并安装更新？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                download_and_install(update["url"])
                app.quit()
        except Exception as exc:
            # Update checking is non-blocking and must never prevent reading.
            QMessageBox.warning(window, "检查更新失败", f"软件仍可正常使用。\n{exc}")

    window.check_update_button.clicked.connect(check_updates)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
