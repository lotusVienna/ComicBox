from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap, QImageReader
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QLabel, QPushButton, QFileDialog, QListWidget,
    QHBoxLayout, QVBoxLayout, QSplitter, QMessageBox, QToolBar, QSizePolicy
)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
NATURAL_PARTS = None


def natural_key(value: str):
    import re
    return [int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", value)]


class ComicReader(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ComicBox")
        self.resize(1200, 800)
        self.archive_path: str | None = None
        self.archive: zipfile.ZipFile | None = None
        self.pages: list[str] = []
        self.page_index = 0
        self._pixmap: QPixmap | None = None
        self._cache: dict[int, QPixmap] = {}
        self._recent: list[str] = []
        self._settings_path = Path.home() / "AppData" / "Roaming" / "ComicBox" / "recent.txt"
        self._settings_path.parent.mkdir(parents=True, exist_ok=True)
        self._load_recent()
        self._build_ui()
        self._refresh_recent()

    def _build_ui(self):
        toolbar = QToolBar("工具栏")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        actions = [
            ("打开 CBZ", self.open_dialog),
            ("上一页", self.previous_page),
            ("下一页", self.next_page),
            ("适应窗口", self.fit_page),
            ("全屏 F11", self.toggle_fullscreen),
        ]
        for label, callback in actions:
            button = QPushButton(label)
            button.clicked.connect(callback)
            toolbar.addWidget(button)

        self.status = QLabel("打开一个 CBZ 文件开始阅读")
        toolbar.addWidget(self.status)

        splitter = QSplitter()
        splitter.setChildrenCollapsible(False)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(8, 8, 8, 8)
        left_layout.addWidget(QLabel("最近打开"))
        self.recent_list = QListWidget()
        self.recent_list.itemDoubleClicked.connect(self._open_recent_item)
        left_layout.addWidget(self.recent_list)
        add_button = QPushButton("添加 / 打开 CBZ…")
        add_button.clicked.connect(self.open_dialog)
        left_layout.addWidget(add_button)
        left.setMinimumWidth(210)

        self.page_label = QLabel("ComicBox")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.page_label.setStyleSheet("background:#17191d;color:#aeb4bf;")
        splitter.addWidget(left)
        splitter.addWidget(self.page_label)
        splitter.setStretchFactor(1, 1)
        self.setCentralWidget(splitter)

        self.setStyleSheet("""
            QMainWindow, QWidget { background: #22252b; color: #e7eaf0; }
            QToolBar { background: #2b2f37; spacing: 6px; padding: 5px; }
            QPushButton { background: #3a404b; border: 1px solid #505866;
                          border-radius: 5px; padding: 6px 10px; color: #f2f4f8; }
            QPushButton:hover { background: #4a5260; }
            QListWidget { background: #191c21; border: 1px solid #3b414b; }
        """)

    def _load_recent(self):
        try:
            self._recent = [line.strip() for line in self._settings_path.read_text(
                encoding="utf-8").splitlines() if line.strip() and Path(line.strip()).exists()]
        except OSError:
            self._recent = []

    def _save_recent(self):
        self._settings_path.write_text("\n".join(self._recent[:30]), encoding="utf-8")

    def _refresh_recent(self):
        self.recent_list.clear()
        for path in self._recent:
            self.recent_list.addItem(path)

    def open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "打开 CBZ 漫画", "", "CBZ 漫画 (*.cbz);;所有文件 (*.*)"
        )
        if path:
            self.open_cbz(path)

    def _open_recent_item(self, item):
        self.open_cbz(item.text())

    def open_cbz(self, path: str):
        try:
            new_archive = zipfile.ZipFile(path, "r")
            pages = sorted(
                [name for name in new_archive.namelist()
                 if not name.startswith("__MACOSX/")
                 and Path(name).suffix.lower() in IMAGE_EXTENSIONS
                 and not name.endswith("/")],
                key=natural_key,
            )
            if not pages:
                new_archive.close()
                raise ValueError("这个 CBZ 文件中没有找到可显示的图片。")
        except Exception as exc:
            QMessageBox.critical(self, "无法打开 CBZ", str(exc))
            return

        if self.archive:
            self.archive.close()
        self.archive = new_archive
        self.archive_path = path
        self.pages = pages
        self.page_index = 0
        self._cache.clear()
        self._recent = [path] + [p for p in self._recent if p != path]
        self._save_recent()
        self._refresh_recent()
        self._show_page()

    def _load_page(self, index: int) -> QPixmap:
        if index in self._cache:
            return self._cache[index]
        if not self.archive:
            return QPixmap()
        raw = self.archive.read(self.pages[index])
        pixmap = QPixmap()
        if not pixmap.loadFromData(raw):
            raise ValueError(f"无法解码图片：{self.pages[index]}")
        self._cache[index] = pixmap
        # Keep only a tiny sliding cache around the current page.
        for key in list(self._cache):
            if abs(key - index) > 2:
                del self._cache[key]
        return pixmap

    def _show_page(self):
        if not self.archive or not self.pages:
            return
        try:
            self._pixmap = self._load_page(self.page_index)
            self.fit_page()
            name = Path(self.archive_path or "").name
            self.status.setText(
                f"  {name}    {self.page_index + 1} / {len(self.pages)}"
            )
            # Warm the next page without decoding the entire archive.
            next_index = self.page_index + 1
            if next_index < len(self.pages):
                self._load_page(next_index)
        except Exception as exc:
            QMessageBox.warning(self, "读取页面失败", str(exc))

    def fit_page(self):
        if not self._pixmap or self._pixmap.isNull():
            return
        available = self.page_label.size()
        scaled = self._pixmap.scaled(
            available, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.page_label.setPixmap(scaled)

    def previous_page(self):
        if self.archive and self.page_index > 0:
            self.page_index -= 1
            self._show_page()

    def next_page(self):
        if self.archive and self.page_index + 1 < len(self.pages):
            self.page_index += 1
            self._show_page()

    def toggle_fullscreen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key.Key_Right, Qt.Key.Key_PageDown, Qt.Key.Key_Space):
            self.next_page()
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_PageUp, Qt.Key.Key_Backspace):
            self.previous_page()
        elif key == Qt.Key.Key_F11:
            self.toggle_fullscreen()
        elif key == Qt.Key.Key_Escape and self.isFullScreen():
            self.showNormal()
        else:
            super().keyPressEvent(event)

    def wheelEvent(self, event):
        if event.angleDelta().y() < 0:
            self.next_page()
        elif event.angleDelta().y() > 0:
            self.previous_page()
        event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_page()

    def closeEvent(self, event):
        if self.archive:
            self.archive.close()
        event.accept()
