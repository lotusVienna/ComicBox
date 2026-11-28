from __future__ import annotations

import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from .reader import ComicReader
from .updater import find_update, download_and_install


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ComicBox")
    window = ComicReader()
    window.show()

    def check_updates():
        try:
            update = find_update()
            if not update:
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

    QTimer.singleShot(1800, check_updates)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
