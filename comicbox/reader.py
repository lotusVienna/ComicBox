from __future__ import annotations

import hashlib
import io
import json
import os
import re
import webbrowser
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
    QScrollArea, QToolButton, QComboBox, QInputDialog, QListWidgetItem,
    QDialog, QLineEdit, QDialogButtonBox, QGridLayout,
)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
ANIMATED_EXTENSIONS = {".gif", ".webp"}
THUMB_MAX_SIZE = 48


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

            if os.path.isdir(self.archive_path):
                raw = Path(self.member).read_bytes()
            else:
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


class ThumbnailScrollArea(QScrollArea):
    """Horizontal thumbnail navigation without displaying a scrollbar."""
    def wheelEvent(self, event):
        delta = event.angleDelta()
        amount = delta.x() if delta.x() else delta.y()
        if amount:
            bar = self.horizontalScrollBar()
            bar.setValue(bar.value() - amount)
            event.accept()
            return
        super().wheelEvent(event)


class ComicReader(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ComicBox")
        self.resize(1280, 850)
        self.archive_path: str | None = None
        self.pages: list[str] = []
        self.page_index = 0
        self._recent: list[str] = []
        self.series_root: str | None = None
        self.series_items: list[str] = []
        self.series_mode = "continuous"
        self._library_data_path = Path(os.environ.get("APPDATA", str(Path.home()))) / "ComicBox" / "library.json"
        self._library_data_path.parent.mkdir(parents=True, exist_ok=True)
        self._library_data = self._load_library_data()
        self._thumb_size = 48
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
            ("打开 CBZ", self.open_dialog), ("打开文件夹", self.open_folder_dialog),
            ("上一页", self.previous_page),
            ("下一页", self.next_page), ("适应窗口", self.fit_page),
            ("全屏 F11", self.toggle_fullscreen),
        ]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            toolbar.addWidget(button)
        self.check_update_button = QPushButton("检查更新")
        toolbar.addWidget(self.check_update_button)
        self.status = QLabel("打开一个 CBZ 文件开始阅读")
        toolbar.addWidget(self.status)

        splitter = QSplitter()
        splitter.setChildrenCollapsible(False)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(8, 8, 8, 8)
        left_layout.addWidget(QLabel("系列 / 漫画卷（双击打开）"))
        self.recent_list = QListWidget()
        self.recent_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.recent_list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.recent_list.itemDoubleClicked.connect(self._open_recent_item)
        self.recent_list.model().rowsMoved.connect(self._save_series_order)
        left_layout.addWidget(self.recent_list)
        left_layout.addWidget(QLabel("系列阅读模式"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("模式 A：连续连载", "continuous")
        self.mode_combo.addItem("模式 B：独立 CBZ", "independent")
        self.mode_combo.currentIndexChanged.connect(self._change_series_mode)
        left_layout.addWidget(self.mode_combo)
        cover_row = QHBoxLayout()
        self.search_cover_button = QPushButton("搜索封面")
        self.search_cover_button.clicked.connect(self._search_cover)
        self.upload_cover_button = QPushButton("上传封面")
        self.upload_cover_button.clicked.connect(self._upload_cover)
        cover_row.addWidget(self.search_cover_button)
        cover_row.addWidget(self.upload_cover_button)
        left_layout.addLayout(cover_row)
        self.cover_preview = QLabel("系列封面")
        self.cover_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_preview.setFixedHeight(110)
        self.cover_preview.setStyleSheet("background:#191c21;border:1px solid #3b414b;")
        left_layout.addWidget(self.cover_preview)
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
        self.thumb_scroll = ThumbnailScrollArea()
        self.thumb_scroll.setWidgetResizable(False)
        # Hide the native horizontal scrollbar/slider while retaining wheel navigation.
        self.thumb_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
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

    def _load_library_data(self):
        try:
            return json.loads(self._library_data_path.read_text(encoding="utf-8"))
        except Exception:
            return {"series": {}, "progress": {}}

    def _save_library_data(self):
        self._library_data_path.parent.mkdir(parents=True, exist_ok=True)
        self._library_data_path.write_text(json.dumps(self._library_data, ensure_ascii=False, indent=2), encoding="utf-8")

    def _series_record(self):
        if not self.series_root:
            return {}
        return self._library_data.setdefault("series", {}).setdefault(self.series_root, {})

    def _change_series_mode(self, _index):
        if not self.series_root:
            return
        self.series_mode = self.mode_combo.currentData()
        self._series_record()["mode"] = self.series_mode
        self._save_library_data()

    def _save_series_order(self, *_):
        if not self.series_root:
            return
        order = []
        for i in range(self.recent_list.count()):
            item = self.recent_list.item(i)
            path = item.data(Qt.ItemDataRole.UserRole)
            if path and Path(path).is_file() and Path(path).suffix.lower() == ".cbz":
                order.append(path)
        if order:
            self._series_record()["order"] = order
            self._save_library_data()

    def _search_cover(self):
        if not self.series_root:
            QMessageBox.information(self, "搜索封面", "请先打开一个系列文件夹。")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("在线搜索系列封面")
        dialog.resize(760, 560)
        layout = QVBoxLayout(dialog)
        search_row = QHBoxLayout()
        query_edit = QLineEdit(Path(self.series_root).name)
        query_edit.setPlaceholderText("输入系列名称或封面关键词")
        search_button = QPushButton("搜索")
        search_row.addWidget(query_edit, 1)
        search_row.addWidget(search_button)
        layout.addLayout(search_row)

        result_list = QListWidget()
        result_list.setViewMode(QListWidget.ViewMode.IconMode)
        result_list.setIconSize(QSize(140, 180))
        result_list.setGridSize(QSize(160, 220))
        result_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        result_list.setSpacing(8)
        layout.addWidget(result_list, 1)
        hint = QLabel("图片来源：Wikimedia Commons。选择封面后点击“使用所选封面”。")
        layout.addWidget(hint)
        buttons = QDialogButtonBox()
        use_button = buttons.addButton("使用所选封面", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        image_records = {}

        def search_images():
            query = query_edit.text().strip()
            if not query:
                return
            result_list.clear()
            image_records.clear()
            hint.setText("正在搜索在线图片，请稍候……")
            QApplication = __import__("PySide6.QtWidgets", fromlist=["QApplication"]).QApplication
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                from urllib.parse import urlencode
                from urllib.request import Request, urlopen
                api = "https://commons.wikimedia.org/w/api.php?" + urlencode({
                    "action": "query", "generator": "search",
                    "gsrsearch": query, "gsrnamespace": 6, "gsrlimit": 18,
                    "prop": "imageinfo", "iiprop": "url",
                    "iiurlwidth": 240, "format": "json",
                })
                request = Request(api, headers={"User-Agent": "ComicBox/0.2.9 (desktop comic reader)"})
                with urlopen(request, timeout=12) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                pages = (payload.get("query") or {}).get("pages") or {}
                entries = sorted(pages.values(), key=lambda item: item.get("title", "").lower())
                for entry in entries:
                    info = (entry.get("imageinfo") or [{}])[0]
                    thumb_url = info.get("thumburl") or info.get("url")
                    original_url = info.get("url")
                    if not thumb_url or not original_url:
                        continue
                    try:
                        request = Request(thumb_url, headers={"User-Agent": "ComicBox/0.2.9"})
                        with urlopen(request, timeout=8) as response:
                            image_bytes = response.read()
                        pixmap = QPixmap()
                        if not pixmap.loadFromData(image_bytes):
                            continue
                        item = QListWidgetItem(QIcon(pixmap), entry.get("title", "图片"))
                        item.setToolTip(entry.get("title", ""))
                        result_list.addItem(item)
                        image_records[item] = (original_url, entry.get("title", "cover"))
                    except Exception:
                        continue
                hint.setText(f"找到 {result_list.count()} 张可用图片。选择一张作为系列封面。")
            except Exception as exc:
                hint.setText(f"在线搜索失败：{exc}")
            finally:
                QApplication.restoreOverrideCursor()

        def apply_selected():
            item = result_list.currentItem()
            if item is None or item not in image_records:
                QMessageBox.information(dialog, "选择封面", "请先选择一张图片。")
                return
            original_url, title = image_records[item]
            try:
                from urllib.request import Request, urlopen
                request = Request(original_url, headers={"User-Agent": "ComicBox/0.2.9"})
                with urlopen(request, timeout=20) as response:
                    image_bytes = response.read()
                pixmap = QPixmap()
                if not pixmap.loadFromData(image_bytes):
                    raise ValueError("下载内容不是有效图片")
                cover_dir = Path(os.environ.get("APPDATA", str(Path.home()))) / "ComicBox" / "covers"
                cover_dir.mkdir(parents=True, exist_ok=True)
                target = cover_dir / (hashlib.sha256(self.series_root.encode("utf-8")).hexdigest() + ".jpg")
                if not pixmap.save(str(target), "JPG", quality=94):
                    raise OSError("无法保存封面图片")
                self._series_record()["cover"] = str(target)
                self._series_record()["cover_source"] = "online"
                self._series_record()["cover_credit"] = title
                self._save_library_data()
                self.cover_preview.setPixmap(pixmap.scaled(
                    self.cover_preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation))
                dialog.accept()
            except Exception as exc:
                QMessageBox.warning(dialog, "封面下载失败", str(exc))

        search_button.clicked.connect(search_images)
        query_edit.returnPressed.connect(search_images)
        use_button.clicked.connect(apply_selected)
        result_list.itemDoubleClicked.connect(lambda _item: apply_selected())
        search_images()
        dialog.exec()

    def _upload_cover(self):
        if not self.series_root:
            QMessageBox.information(self, "上传封面", "请先打开一个系列文件夹。")
            return
        path, _ = QFileDialog.getOpenFileName(self, "选择系列封面", "", "图片 (*.jpg *.jpeg *.png *.webp *.bmp)")
        if not path:
            return
        try:
            from shutil import copy2
            cover_dir = Path(os.environ.get("APPDATA", str(Path.home()))) / "ComicBox" / "covers"
            cover_dir.mkdir(parents=True, exist_ok=True)
            target = cover_dir / (hashlib.sha256(self.series_root.encode("utf-8")).hexdigest() + Path(path).suffix.lower())
            copy2(path, target)
            self._series_record()["cover"] = str(target)
            self._series_record()["cover_source"] = "upload"
            self._save_library_data()
            pix = QPixmap(str(target)).scaled(self.cover_preview.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self.cover_preview.setPixmap(pix)
        except Exception as exc:
            QMessageBox.warning(self, "封面导入失败", str(exc))

    def _show_series_cover(self):
        cover = self._series_record().get("cover") if self.series_root else None
        if cover and Path(cover).exists():
            self.cover_preview.setPixmap(QPixmap(cover).scaled(self.cover_preview.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            self.cover_preview.setText("系列封面")
            self.cover_preview.setPixmap(QPixmap())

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
            item = QListWidgetItem(path)
            item.setData(Qt.ItemDataRole.UserRole, path)
            self.recent_list.addItem(item)

    def open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "打开 CBZ 漫画", "", "CBZ 漫画 (*.cbz);;所有文件 (*.*)")
        if path:
            self.open_cbz(path)

    def _open_recent_item(self, item):
        path = item.data(Qt.ItemDataRole.UserRole) or item.text()
        if Path(path).is_dir():
            self.open_folder(path)
        else:
            self.open_cbz(path)

    def open_folder_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, "选择漫画图片文件夹", "")
        if folder:
            self.open_folder(folder)

    def open_folder(self, folder: str):
        folder_path = Path(folder)
        try:
            if not folder_path.is_dir():
                raise ValueError("所选路径不是文件夹。")
            cbz_files = [str(p) for p in folder_path.iterdir() if p.is_file() and p.suffix.lower() == ".cbz"]
            child_dirs = [str(p) for p in folder_path.iterdir() if p.is_dir()]
            images = [str(p) for p in folder_path.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS]
            if not cbz_files and not child_dirs and images:
                self._open_image_folder(folder_path)
                return
            if not cbz_files and not child_dirs:
                raise ValueError("此系列目录中没有 CBZ 或子系列文件夹。")
        except Exception as exc:
            QMessageBox.critical(self, "无法打开系列", str(exc))
            return

        self.series_root = str(folder_path.resolve())
        record = self._series_record()
        mode = record.get("mode")
        if not mode:
            parsed = [re.match(r"^(.*?)(\d+)([^0-9]*)$", Path(x).stem) for x in cbz_files]
            numbered = len(cbz_files) >= 2 and all(parsed)
            same_series = numbered and len({(m.group(1).casefold(), m.group(3).casefold()) for m in parsed}) == 1
            nums = [int(m.group(2)) for m in parsed] if numbered else []
            consecutive = numbered and sorted(nums) == list(range(min(nums), min(nums) + len(nums)))
            mode = "continuous" if same_series and consecutive else "independent"
            record["mode"] = mode
        self.series_mode = mode
        self.mode_combo.blockSignals(True)
        self.mode_combo.setCurrentIndex(0 if mode == "continuous" else 1)
        self.mode_combo.blockSignals(False)
        order = record.get("order", [])
        cbz_files.sort(key=lambda x: natural_key(Path(x).name))
        if order:
            rank = {p: i for i, p in enumerate(order)}
            cbz_files.sort(key=lambda x: (0, rank[x]) if x in rank else (1, natural_key(Path(x).name)))
        self.series_items = cbz_files
        self.recent_list.clear()
        for path in cbz_files:
            item = QListWidgetItem("📖 " + Path(path).name)
            item.setData(Qt.ItemDataRole.UserRole, path)
            self.recent_list.addItem(item)
        for child in sorted(child_dirs, key=lambda x: natural_key(Path(x).name)):
            item = QListWidgetItem("📁 " + Path(child).name + "  (子系列)")
            item.setData(Qt.ItemDataRole.UserRole, child)
            self.recent_list.addItem(item)
        self._show_series_cover()
        self._recent = [str(folder_path)] + [p for p in self._recent if p != str(folder_path)]
        self._save_recent()
        self.status.setText(f"系列：{folder_path.name}    {len(cbz_files)} 本 CBZ / {len(child_dirs)} 个子系列")

    def _open_image_folder(self, folder_path: Path):
        pages = sorted((str(path) for path in folder_path.rglob("*") if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS), key=lambda value: natural_key(str(Path(value).relative_to(folder_path))))
        if not pages:
            QMessageBox.information(self, "打开文件夹", "没有找到支持的图片格式。")
            return
        self.series_root = None
        self._load_pages(str(folder_path), pages)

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
        saved = self._library_data.setdefault("progress", {}).get(str(Path(path).resolve()), 0)
        self.page_index = max(0, min(int(saved), len(pages) - 1))
        self._page_cache.clear()
        self._thumb_cache.clear()
        self._thumb_pending.clear()
        self._page_pending.clear()
        self._rebuild_thumbnail_strip()
        self._recent = [path] + [p for p in self._recent if p != path]
        self._save_recent()
        if not self.series_root:
            self._refresh_recent()
        self._show_page()

    def _load_pages(self, archive_path: str, pages: list[str]):
        self._stop_animation()
        self.archive_path = archive_path
        self.pages = pages
        self.page_index = 0
        self._page_cache.clear()
        self._thumb_cache.clear()
        self._thumb_pending.clear()
        self._page_pending.clear()
        self._rebuild_thumbnail_strip()
        self._show_page()

    def _thumb_cache_path(self, index: int) -> str:
        assert self.archive_path
        source_stat = os.stat(self.pages[index] if os.path.isdir(self.archive_path) else self.archive_path)
        identity = f"{os.path.abspath(self.archive_path)}|{source_stat.st_size}|{source_stat.st_mtime_ns}|{self.pages[index]}|{THUMB_MAX_SIZE}"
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
        # Rebuild a real, fixed-width horizontal strip. The previous implementation
        # relied on child geometry immediately after layout creation; Qt may not
        # have assigned those geometries yet, leaving the lazy-loader with no items.
        while self.thumb_layout.count():
            item = self.thumb_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self._thumb_buttons.clear()
        self._thumb_cache.clear()
        self._thumb_pending.clear()
        if not self.pages:
            self.thumb_container.setFixedSize(1, self.thumb_scroll.viewport().height())
            return

        button_width = self._thumb_size + 18
        item_height = int(self._thumb_size * 1.55) + 27
        for index in range(len(self.pages)):
            button = QToolButton(self.thumb_container)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            button.setIconSize(QSize(self._thumb_size, int(self._thumb_size * 1.35)))
            button.setText(str(index + 1))
            button.setToolTip(f"第 {index + 1} 页")
            button.setFixedSize(button_width, item_height)
            button.setCheckable(True)
            button.setChecked(index == self.page_index)
            button.setStyleSheet("QToolButton { color:#dce2ec; background:#252a32; border:1px solid #424a56; border-radius:4px; padding:2px; } QToolButton:checked { border:2px solid #1685ff; background:#263b55; }")
            button.clicked.connect(lambda checked=False, page=index: self._jump_to_page(page))
            self.thumb_layout.addWidget(button)
            self._thumb_buttons.append(button)

        # Force the scroll area's child to have the complete strip width, rather
        # than depending on a not-yet-activated layout sizeHint.
        margins = self.thumb_layout.contentsMargins()
        spacing = self.thumb_layout.spacing()
        total_width = margins.left() + margins.right() + len(self.pages) * button_width + max(0, len(self.pages) - 1) * spacing
        total_height = margins.top() + margins.bottom() + item_height
        self.thumb_container.setFixedSize(total_width, total_height)
        self.thumb_container.updateGeometry()
        self.thumb_layout.activate()
        QTimer.singleShot(50, self._load_visible_thumbnails)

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
        if not self._thumb_buttons or not self.pages:
            return
        # Compute visible indices from the scroll offset and known fixed item stride.
        # This is deterministic even before Qt has populated every child geometry.
        bar = self.thumb_scroll.horizontalScrollBar()
        margins = self.thumb_layout.contentsMargins()
        stride = self._thumb_size + 18 + self.thumb_layout.spacing()
        first = max(0, (bar.value() - margins.left()) // max(1, stride))
        visible_count = (self.thumb_scroll.viewport().width() // max(1, stride)) + 2
        start = max(0, first - 3)
        end = min(len(self.pages), first + visible_count + 10)
        # Always include the current page so its thumbnail is available after navigation.
        start = min(start, self.page_index)
        end = max(end, self.page_index + 1)
        for index in range(start, end):
            if index not in self._thumb_cache:
                self._schedule_worker(index, "thumb")

    def _jump_to_page(self, index: int):
        if 0 <= index < len(self.pages):
            self.page_index = index
            self._show_page()

    def _show_page(self):
        if not self.archive_path or not self.pages:
            return
        self._stop_animation()
        self.status.setText(f"  {Path(self.archive_path).name}    {self.page_index + 1} / {len(self.pages)}")
        if self.archive_path and Path(self.archive_path).suffix.lower() == ".cbz":
            self._library_data.setdefault("progress", {})[str(Path(self.archive_path).resolve())] = self.page_index
            self._save_library_data()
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
        elif self.pages and self.archive_path and Path(self.archive_path).suffix.lower() == ".cbz" and self.series_root and self.series_mode == "continuous":
            try:
                current = str(Path(self.archive_path).resolve())
                ordered = [self.recent_list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.recent_list.count())]
                ordered = [p for p in ordered if p and Path(p).is_file() and Path(p).suffix.lower() == ".cbz"]
                if current in ordered and ordered.index(current) + 1 < len(ordered):
                    self.open_cbz(ordered[ordered.index(current) + 1])
            except Exception as exc:
                QMessageBox.warning(self, "连续阅读", str(exc))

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
