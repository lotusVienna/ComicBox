from __future__ import annotations

import hashlib
import io
import os
import zipfile
from collections import OrderedDict
from pathlib import Path

from PIL import Image, ImageOps
from PySide6.QtCore import (
    QByteArray, QObject, QRunnable, QSize, Qt, QThreadPool, QTimer, QBuffer,
    Signal, Slot,
)
from PySide6.QtGui import QImage, QIcon, QKeySequence, QPixmap, QAction
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QLabel, QPushButton, QFileDialog, QListWidget,
    QHBoxLayout, QVBoxLayout, QSplitter, QMessageBox, QToolBar, QSizePolicy,
    QScrollArea, QSlider, QToolButton, QFrame,
)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
ANIMATED_EXTENSIONS = {".gif", ".webp"}
THUMB_MAX_SIZE = 160


def natural_key(value: str):
    import re
    return [int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", value)]


class WorkerSignals(QObject):
    finished = Signal(int, str, str, object, object, str)


class ImageWorker(QRunnable):
    """Reads one ZIP member in its own ZipFile handle, never on the UI thread."""
    def __init__(self, archive_path: str, member: str, index: int, mode: str,
                 cache_path: str | None = None):
        super().__init__()
        self.archive_path = archive_path
        self.member = member
        self.index = index
        self.mode = mode
        self.cache_path = cache_path
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        try:
            if self.mode == "thumb" and self.cache_path and os.path.isfile(self.cache_path):
                image = QImage(self.cache_path)
                if not image.isNull():
                    self.signals.finished.emit(self.index, self.archive_path, self.mode, image, None, "")
                    return

            with zipfile.ZipFile(self.archive_path, "r") as archive:
                raw = archive.read(self.member)

            suffix = Path(self.member).suffix.lower()
            if self.mode == "page" and suffix in ANIMATED_EXTENSIONS:
                self.signals.finished.emit(self.index, self.archive_path, self.mode, None, raw, "")
                return

            with Image.open(io.BytesIO(raw)) as source:
                source.seek(0)
                image = ImageOps.exif_transpose(source.copy())
                if self.mode == "thumb":
                    image.thumbnail((THUMB_MAX_SIZE, THUMB_MAX_SIZE * 2), Image.Resampling.LANCZOS)
                image = image.convert("RGBA")
                qimage = QImage(image.tobytes("raw", "RGBA"), image.width, image.height,
                                image.width * 4, QImage.Format.Format_RGBA8888).copy()

            if self.mode == "thumb" and self.cache_path:
                Path(self.cache_path).parent.mkdir(parents=True, exist_ok=True)
                qimage.save(self.cache_path, "PNG")
            self.signals.finished.emit(self.index, self.archive_path, self.mode, qimage, None, "")
        except Exception as exc:
            self.signals.finished.emit(self.index, self.archive_path, self.mode, None, None, str(exc))


class ComicReader(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ComicBox")
        self.resize(1280, 850)
        self.archive_path: str | None = None
        self.pages: list[str] = []
        self.page_index = 0
        self._recent: list[str] = []
        self._thumb_size = 96
        self._thumb_buttons: list[QToolButton] = []
        self._thumb_cache: OrderedDict[int, QPixmap] = OrderedDict()
        self._thumb_pending: set[int] = set()
        self._page_pending: set[int] = set()
        self._page_cache: OrderedDict[int, QImage] = OrderedDict()
        self._animation_timer = QTimer(self)
        self._animation_timer.timeout.connect(self._advance_animation)
        self._animation_stream: io.BytesIO | None = None
        self._animation_image = None
        self._animation_frame = 0
        self._animation_loops_left = 0
        self._cache_root = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ComicBox" / "thumbnail_cache"
        self._settings_path = Path.home() / "AppData" / "Roaming" / "ComicBox" / "recent.txt"
        self._settings_path.parent.mkdir(parents=True, exist_ok=True)
        self._pool = QThreadPool.globalInstance()
        self._pool.setMaxThreadCount(max(2, min(4, os.cpu_count() or 2)))
        self._load_recent()
        self._build_ui()
        self._build_navigation_shortcuts()
        self._refresh_recent()

    def _build_ui(self):
        toolbar = QToolBar("工具栏")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        for label, callback in [
            ("打开 CBZ", self.open_dialog), ("上一页", self.previous_page),
            ("下一页", self.next_page), ("适应窗口", self.fit_page),
            ("全屏 F11", self.toggle_fullscreen),
        ]:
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

        reader_area = QWidget()
        reader_layout = QVBoxLayout(reader_area)
        reader_layout.setContentsMargins(0, 0, 0, 0)
        reader_layout.setSpacing(5)
        self.page_label = QLabel("ComicBox")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.page_label.setMinimumHeight(220)
        self.page_label.setStyleSheet("background:#17191d;color:#aeb4bf;")
        reader_layout.addWidget(self.page_label, 1)

        thumb_bar = QWidget()
        thumb_layout = QHBoxLayout(thumb_bar)
        thumb_layout.setContentsMargins(8, 2, 8, 6)
        thumb_layout.setSpacing(8)
        thumb_layout.addWidget(QLabel("缩略图大小"))
        self.thumb_size_slider = QSlider(Qt.Orientation.Horizontal)
        self.thumb_size_slider.setRange(48, 160)
        self.thumb_size_slider.setValue(self._thumb_size)
        self.thumb_size_slider.setFixedWidth(150)
        self.thumb_size_slider.setToolTip("调整缩略图大小")
        self.thumb_size_slider.valueChanged.connect(self._change_thumb_size)
        thumb_layout.addWidget(self.thumb_size_slider)
        self.thumb_size_value = QLabel(f"{self._thumb_size}px")
        self.thumb_size_value.setMinimumWidth(44)
        thumb_layout.addWidget(self.thumb_size_value)

        self.thumb_scroll = QScrollArea()
        self.thumb_scroll.setWidgetResizable(False)
        self.thumb_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.thumb_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.thumb_scroll.setFixedHeight(int(self._thumb_size * 1.55) + 34)
        self.thumb_scroll.setStyleSheet("QScrollArea { background:#191c21; border:1px solid #3b414b; }")
        self.thumb_container = QWidget()
        self.thumb_layout = QHBoxLayout(self.thumb_container)
        self.thumb_layout.setContentsMargins(5, 4, 5, 4)
        self.thumb_layout.setSpacing(5)
        self.thumb_scroll.setWidget(self.thumb_container)
        self.thumb_scroll.horizontalScrollBar().valueChanged.connect(self._load_visible_thumbnails)
        thumb_layout.addWidget(self.thumb_scroll, 1)
        reader_layout.addWidget(thumb_bar)

        splitter.addWidget(left)
        splitter.addWidget(reader_area)
        splitter.setStretchFactor(1, 1)
        self.setCentralWidget(splitter)
        self.setStyleSheet("""
            QMainWindow, QWidget { background:#22252b; color:#e7eaf0; }
            QToolBar { background:#2b2f37; spacing:6px; padding:5px; }
            QPushButton { background:#3a404b; border:1px solid #505866; border-radius:5px;
                          padding:6px 10px; color:#f2f4f8; }
            QPushButton:hover { background:#4a5260; }
            QListWidget { background:#191c21; border:1px solid #3b414b; }
            QSlider::groove:horizontal { height:5px; background:#59616d; }
            QSlider::handle:horizontal { background:#1685ff; width:12px; margin:-5px 0; border-radius:6px; }
        """)

    def _build_navigation_shortcuts(self):
        # ApplicationShortcut takes priority over the thumbnail scrollbar's arrow-key handling.
        bindings = [
            ("Right", self.next_page), ("Left", self.previous_page),
            ("PageDown", self.next_page), ("PageUp", self.previous_page),
            ("Space", self.next_page), ("Backspace", self.previous_page),
            ("F11", self.toggle_fullscreen),
        ]
        for sequence, callback in bindings:
            action = QAction(self)
            action.setShortcut(QKeySequence(sequence))
            action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
            action.triggered.connect(callback)
            self.addAction(action)

    def _load_recent(self):
        try:
            self._recent = [line.strip() for line in self._settings_path.read_text(encoding="utf-8").splitlines()
                            if line.strip() and Path(line.strip()).exists()]
        except OSError:
            self._recent = []

    def _save_recent(self):
        self._settings_path.write_text("\n".join(self._recent[:30]), encoding="utf-8")

    def _refresh_recent(self):
        self.recent_list.clear()
        for path in self._recent:
            self.recent_list.addItem(path)

    def open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "打开 CBZ 漫画", "", "CBZ 漫画 (*.cbz);;所有文件 (*.*)")
        if path:
            self.open_cbz(path)

    def _open_recent_item(self, item):
        self.open_cbz(item.text())

    def open_cbz(self, path: str):
        try:
            with zipfile.ZipFile(path, "r") as archive:
                pages = sorted([name for name in archive.namelist()
                                if not name.startswith("__MACOSX/")
                                and not name.endswith("/")
                                and Path(name).suffix.lower() in IMAGE_EXTENSIONS], key=natural_key)
            if not pages:
                raise ValueError("这个 CBZ 文件中没有找到可显示的图片。")
        except Exception as exc:
            QMessageBox.critical(self, "无法打开 CBZ", str(exc))
            return

        self._stop_animation()
        self.archive_path = path
        self.pages = pages
        self.page_index = 0
        self._page_cache.clear()
        self._thumb_cache.clear()
        self._thumb_pending.clear()
        self._page_pending.clear()
        self._rebuild_thumbnail_strip()
        self._recent = [path] + [p for p in self._recent if p != path]
        self._save_recent()
        self._refresh_recent()
        self._show_page()

    def _thumb_cache_path(self, index: int) -> str:
        assert self.archive_path
        stat = os.stat(self.archive_path)
        identity = f"{os.path.abspath(self.archive_path)}|{stat.st_size}|{stat.st_mtime_ns}|{self.pages[index]}|{THUMB_MAX_SIZE}"
        digest = hashlib.sha256(identity.encode("utf-8", "surrogatepass")).hexdigest()
        return str(self._cache_root / digest[:2] / f"{digest}.png")

    def _schedule_worker(self, index: int, mode: str):
        if not self.archive_path or index < 0 or index >= len(self.pages):
            return
        pending = self._thumb_pending if mode == "thumb" else self._page_pending
        if index in pending:
            return
        pending.add(index)
        cache_path = self._thumb_cache_path(index) if mode == "thumb" else None
        worker = ImageWorker(self.archive_path, self.pages[index], index, mode, cache_path)
        worker.signals.finished.connect(self._worker_finished)
        self._pool.start(worker)

    @Slot(int, str, str, object, object, str)
    def _worker_finished(self, index: int, archive_path: str, mode: str, image, raw, error: str):
        if archive_path != self.archive_path:
            return
        if mode == "thumb":
            self._thumb_pending.discard(index)
        else:
            self._page_pending.discard(index)
        if error:
            if index == self.page_index:
                self.page_label.setText(f"无法读取第 {index + 1} 页\n{error}")
            return
        # A worker can finish after the user opened another archive; ignore stale results.
        if image is not None and index < len(self.pages):
            if mode == "thumb":
                self._thumb_cache[index] = QPixmap.fromImage(image)
                self._thumb_cache.move_to_end(index)
                while len(self._thumb_cache) > 100:
                    self._thumb_cache.popitem(last=False)
                self._set_thumbnail_icon(index)
            else:
                self._page_cache[index] = image
                self._page_cache.move_to_end(index)
                while len(self._page_cache) > 5:
                    self._page_cache.popitem(last=False)
                if index == self.page_index:
                    self._display_page_image(image)
        if raw is not None and index == self.page_index:
            self._start_animation(raw, Path(self.pages[index]).suffix.lower())

    def _rebuild_thumbnail_strip(self):
        while self.thumb_layout.count():
            item = self.thumb_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self._thumb_buttons.clear()
        if not self.pages:
            self.thumb_container.resize(0, self.thumb_scroll.viewport().height())
            return
        button_width = self._thumb_size + 18
        item_height = int(self._thumb_size * 1.45) + 27
        for index in range(len(self.pages)):
            button = QToolButton()
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setIconSize(QSize(self._thumb_size, int(self._thumb_size * 1.35)))
            button.setText(str(index + 1))
            button.setFixedSize(button_width, item_height)
            button.setCheckable(True)
            button.setChecked(index == self.page_index)
            button.setStyleSheet("QToolButton { color:#dce2ec; background:#252a32; border:1px solid #424a56; border-radius:4px; padding:2px; } QToolButton:checked { border:2px solid #1685ff; background:#263b55; }")
            button.clicked.connect(lambda checked=False, page=index: self._jump_to_page(page))
            self.thumb_layout.addWidget(button)
            self._thumb_buttons.append(button)
        self.thumb_container.adjustSize()
        self.thumb_container.setFixedSize(self.thumb_layout.sizeHint())
        QTimer.singleShot(0, self._load_visible_thumbnails)

    def _set_thumbnail_icon(self, index: int):
        if index >= len(self._thumb_buttons):
            return
        pixmap = self._thumb_cache.get(index)
        if pixmap is None:
            return
        scaled = pixmap.scaled(self._thumb_size, int(self._thumb_size * 1.35),
                               Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self._thumb_buttons[index].setIcon(QIcon(scaled))

    def _load_visible_thumbnails(self, *_):
        if not self._thumb_buttons:
            return
        bar = self.thumb_scroll.horizontalScrollBar()
        left_edge = bar.value() - 20
        right_edge = bar.value() + self.thumb_scroll.viewport().width() + 20
        visible = []
        for index, button in enumerate(self._thumb_buttons):
            rect = button.geometry()
            if rect.right() >= left_edge and rect.left() <= right_edge:
                visible.append(index)
        if not visible:
            return
        # Load visible items and a small look-ahead window; the rest are requested as the user scrolls.
        start = max(0, min(visible) - 2)
        end = min(len(self.pages), max(visible) + 9)
        for index in range(start, end):
            if index not in self._thumb_cache:
                self._schedule_worker(index, "thumb")

    def _change_thumb_size(self, value: int):
        self._thumb_size = value
        self.thumb_size_value.setText(f"{value}px")
        self.thumb_scroll.setFixedHeight(int(value * 1.55) + 34)
        for button in self._thumb_buttons:
            button.setIconSize(QSize(value, int(value * 1.35)))
            button.setFixedSize(value + 18, int(value * 1.45) + 27)
        self.thumb_container.adjustSize()
        self.thumb_container.setFixedSize(self.thumb_layout.sizeHint())
        for index in list(self._thumb_cache):
            self._set_thumbnail_icon(index)
        self._load_visible_thumbnails()

    def _jump_to_page(self, index: int):
        if 0 <= index < len(self.pages):
            self.page_index = index
            self._show_page()

    def _show_page(self):
        if not self.archive_path or not self.pages:
            return
        self._stop_animation()
        self.status.setText(f"  {Path(self.archive_path).name}    {self.page_index + 1} / {len(self.pages)}")
        for index, button in enumerate(self._thumb_buttons):
            button.setChecked(index == self.page_index)
        self.thumb_scroll.ensureWidgetVisible(self._thumb_buttons[self.page_index])
        suffix = Path(self.pages[self.page_index]).suffix.lower()
        cached = self._page_cache.get(self.page_index)
        if cached is not None:
            self._display_page_image(cached)
        else:
            self.page_label.setText("正在加载页面…")
            self._schedule_worker(self.page_index, "page")
        # Prefetch one page ahead and one behind, without blocking navigation.
        for index in (self.page_index + 1, self.page_index - 1):
            if 0 <= index < len(self.pages) and Path(self.pages[index]).suffix.lower() not in ANIMATED_EXTENSIONS:
                self._schedule_worker(index, "page")
        QTimer.singleShot(0, self._load_visible_thumbnails)

    def _display_page_image(self, image: QImage):
        self.page_label.setPixmap(QPixmap.fromImage(image).scaled(
            self.page_label.size(), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation))

    def _start_animation(self, raw: bytes, suffix: str):
        self._stop_animation()
        try:
            stream = io.BytesIO(raw)
            animated = Image.open(stream)
            frame_count = int(getattr(animated, "n_frames", 1))
            if frame_count <= 1:
                frame = animated.convert("RGBA")
                self._display_pillow_frame_image(frame)
                animated.close()
                stream.close()
                return
            self._animation_stream = stream
            self._animation_image = animated
            self._animation_frame = 0
            self._animation_loops_left = int(animated.info["loop"]) if "loop" in animated.info else -1
            self._display_pillow_frame()
        except Exception as exc:
            self.page_label.setText(f"无法播放动图：{exc}")
            return

    def _display_pillow_frame(self):
        if not self._animation_image:
            return
        frame = self._animation_image.convert("RGBA")
        self._display_pillow_frame_image(frame)
        duration = int(self._animation_image.info.get("duration", 100) or 100)
        self._animation_timer.start(max(20, duration))

    def _display_pillow_frame_image(self, frame):
        qimage = QImage(frame.tobytes("raw", "RGBA"), frame.width, frame.height,
                        frame.width * 4, QImage.Format.Format_RGBA8888).copy()
        self.page_label.setPixmap(QPixmap.fromImage(qimage).scaled(
            self.page_label.size(), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation))

    def _advance_animation(self):
        if not self._animation_image:
            self._animation_timer.stop()
            return
        next_frame = self._animation_frame + 1
        frame_count = int(getattr(self._animation_image, "n_frames", 1))
        if next_frame >= frame_count:
            if self._animation_loops_left == -1:
                self._animation_timer.stop()
                return
            if self._animation_loops_left > 0:
                self._animation_loops_left -= 1
            next_frame = 0
        try:
            self._animation_image.seek(next_frame)
            self._animation_frame = next_frame
            self._display_pillow_frame()
        except Exception:
            self._animation_timer.stop()

    def _stop_animation(self):
        self._animation_timer.stop()
        if self._animation_image:
            try:
                self._animation_image.close()
            except Exception:
                pass
            self._animation_image = None
        if self._animation_stream:
            self._animation_stream.close()
            self._animation_stream = None
        self.page_label.clear()

    def fit_page(self):
        if self._animation_image:
            self._display_pillow_frame()
        elif self.page_index in self._page_cache:
            self._display_page_image(self._page_cache[self.page_index])

    def previous_page(self):
        if self.pages and self.page_index > 0:
            self.page_index -= 1
            self._show_page()

    def next_page(self):
        if self.pages and self.page_index + 1 < len(self.pages):
            self.page_index += 1
            self._show_page()

    def toggle_fullscreen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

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
        self._stop_animation()
        event.accept()
