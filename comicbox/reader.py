from __future__ import annotations

import datetime
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import threading
import webbrowser
import zipfile
import uuid
from collections import OrderedDict
from pathlib import Path

from PIL import Image, ImageOps
from .version import VERSION
from .cbx import convert_cbz_to_cbx, is_comic_archive, validate_cbx, read_cbx, update_cbx_metadata, recent_display_name, recent_label_for_path
from .catalog import ComicCatalog
from .library_modes import manual_mode_entries, hidden_path_key, is_hidden_path, filter_hidden_entries
from PySide6.QtCore import (
    QByteArray, QObject, QRunnable, QSize, Qt, QThreadPool, QTimer, QBuffer, QPoint, QSettings, QRect, QEvent,
    QKeyCombination, Signal, Slot,
)
from PySide6.QtGui import QImage, QIcon, QKeySequence, QPixmap, QAction, QShortcut, QColor, QPalette, QPainter, QPen, QPainterPath
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QFileDialog, QListWidget, QTabWidget,
    QHBoxLayout, QVBoxLayout, QSplitter, QMessageBox, QToolBar, QSizePolicy,
    QScrollArea, QToolButton, QComboBox, QInputDialog, QListWidgetItem,
    QDialog, QLineEdit, QDialogButtonBox, QGridLayout, QStackedWidget, QDateEdit,
    QFrame, QMenu, QScrollBar, QKeySequenceEdit, QSpinBox, QFormLayout, QProgressDialog,
    QStyle, QStyleOptionButton, QProgressBar,
)

class ReaderShelfCard(QWidget):
    """Compact vertical comic card with a 2:3 cover and an elided title."""

    def __init__(self, cover: QPixmap, title: str, parent=None):
        super().__init__(parent)
        self._full_title = title
        self.setObjectName("ReaderShelfCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(210)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(3)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.cover_label = QLabel()
        self.cover_label.setFixedSize(120, 180)
        self.cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_label.setStyleSheet(
            "QLabel { background:#191c21; border:0; border-radius:3px; }"
        )
        if cover is not None and not cover.isNull():
            self.cover_label.setPixmap(
                cover.scaled(
                    self.cover_label.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        layout.addWidget(self.cover_label, 0, Qt.AlignmentFlag.AlignHCenter)

        self.title_label = QLabel()
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        self.title_label.setFixedHeight(20)
        self.title_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.title_label.setToolTip(title)
        layout.addWidget(self.title_label)
        self.setStyleSheet("""
            QWidget#ReaderShelfCard { background: transparent; border: 1px solid transparent; border-radius: 5px; }
            QWidget#ReaderShelfCard[selected="true"] { background: #17334b; border: 1px solid #28577b; }
        """)
        self._update_elided_title()

    def _update_elided_title(self):
        available = max(20, self.title_label.width() - 8)
        self.title_label.setText(
            self.title_label.fontMetrics().elidedText(
                self._full_title, Qt.TextElideMode.ElideRight, available
            )
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_elided_title()

    def set_selected(self, selected: bool):
        self.setProperty("selected", bool(selected))
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
ANIMATED_EXTENSIONS = {".gif", ".webp"}
THUMB_MAX_SIZE = 48


def toolbar_icon(name: str) -> QIcon:
    """Load a consistent thin-line toolbar icon from bundled SVG assets."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return QIcon(str(base / "assets" / "toolbar" / f"{name}.png"))


class SidebarNavButton(QPushButton):
    """Draw small sidebar navigation icons with native QPainter primitives.

    This deliberately avoids external PNG/SVG loading: icons remain visible in
    source runs, PyInstaller one-file builds, and onedir builds alike.
    """

    def __init__(self, icon_name: str, text: str = "", parent=None):
        super().__init__(text, parent)
        self._sidebar_icon_name = icon_name

    def paintEvent(self, event):
        option = QStyleOptionButton()
        self.initStyleOption(option)
        option.icon = QIcon()
        painter = QPainter(self)
        self.style().drawControl(QStyle.ControlElement.CE_PushButton, option, painter, self)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor("#cbd5e1"), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.translate(14, (self.height() - 18) / 2)

        name = self._sidebar_icon_name
        if name == "home":
            painter.drawLine(1, 8, 9, 1)
            painter.drawLine(9, 1, 17, 8)
            painter.drawLine(3, 7, 3, 17)
            painter.drawLine(15, 7, 15, 17)
            painter.drawLine(3, 17, 15, 17)
            painter.drawLine(7, 17, 7, 11)
            painter.drawLine(7, 11, 11, 11)
            painter.drawLine(11, 11, 11, 17)
        elif name == "history":
            painter.drawArc(2, 2, 14, 14, 35 * 16, 300 * 16)
            painter.drawLine(2, 2, 2, 7)
            painter.drawLine(2, 2, 7, 2)
            painter.drawLine(9, 4, 9, 9)
            painter.drawLine(9, 9, 13, 11)
        elif name == "favorite":
            heart = QPainterPath()
            heart.moveTo(9, 16)
            heart.cubicTo(7, 14, 1, 9, 1, 6)
            heart.cubicTo(1, 2, 6, 1, 9, 5)
            heart.cubicTo(12, 1, 17, 2, 17, 6)
            heart.cubicTo(17, 9, 11, 14, 9, 16)
            painter.drawPath(heart)

        painter.restore()
        painter.end()


def configure_sidebar_nav_button(button, icon_name: str, text: str, *, active: bool = False):
    button.setText(text)
    button.setMinimumHeight(40)
    button.setStyleSheet(
        "QPushButton{ text-align:left; background:%s; border:0; "
        "border-radius:7px; padding:9px 14px 9px 42px; color:#e8ebf0; }"
        "QPushButton:hover{background:#303743;}"
        % ("#75400f" if active else "transparent")
    )


def configure_toolbar_icon_button(button, icon_name: str, tooltip: str):
    """Apply the reference toolbar's compact, icon-only button treatment."""
    button.setText("")
    button.setIcon(toolbar_icon(icon_name))
    button.setIconSize(QSize(23, 23))
    button.setFixedSize(40, 40)
    button.setMinimumSize(40, 40)
    button.setMaximumSize(40, 40)
    button.setToolTip(tooltip)
    button.setToolTipDuration(2200)
    button.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)
    button.setStyleSheet(
        "QPushButton, QToolButton { min-width:40px; max-width:40px; min-height:40px; max-height:40px; "
        "background:transparent; border:0; border-radius:7px; padding:0; margin:0; color:#e8ebf0; }"
        "QPushButton:hover, QToolButton:hover { background:#343a45; }"
        "QPushButton:pressed, QToolButton:pressed { background:#414956; }"
        "QToolButton::menu-indicator { image:none; width:0px; height:0px; }"
    )


def natural_key(value: str):
    import re
    return [int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", value)]


def series_path_key(value: str | Path) -> str:
    """Return one stable key for series metadata across Windows path casing."""
    return os.path.normcase(os.path.realpath(os.path.abspath(os.fspath(value))))



class PackSignals(QObject):
    progress = Signal(int, int, str)
    finished = Signal(str, str)


class DropBatchPrepareSignals(QObject):
    prepared = Signal(object, object)


class DropBatchPrepareWorker(QRunnable):
    """Validate dropped sources off the GUI thread before starting the batch."""
    def __init__(self, sources):
        super().__init__()
        self.sources = list(sources)
        self.signals = DropBatchPrepareSignals()

    @Slot()
    def run(self):
        valid, rejected = [], []
        ignored = {"thumbs.db", "desktop.ini", ".ds_store"}
        seen = set()
        for source in self.sources:
            source = Path(source)
            try:
                key = str(source.resolve()).casefold()
            except Exception:
                key = str(source).casefold()
            if key in seen:
                continue
            seen.add(key)
            try:
                if source.is_dir():
                    nested = next((p for p in source.rglob("*")
                                   if p.is_dir() and not any(
                                       part.startswith(".") for part in p.relative_to(source).parts
                                   )), None)
                    images = [p for p in source.iterdir()
                              if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
                              and p.name.lower() not in ignored and not p.name.startswith(".")]
                    if nested:
                        rejected.append(f"{source.name}：包含子文件夹")
                    elif not images:
                        rejected.append(f"{source.name}：没有可打包的图片")
                    else:
                        valid.append(source)
                elif source.is_file() and source.suffix.lower() == ".cbz":
                    if source.with_suffix(".cbx").exists():
                        rejected.append(f"{source.name}：同名 CBX 已存在")
                    else:
                        valid.append(source)
            except Exception as exc:
                rejected.append(f"{source.name}：检查失败（{exc}）")
        self.signals.prepared.emit(valid, rejected)


class ImageFolderPackWorker(QRunnable):
    """Pack an image folder as CBZ or native CBX, preserving natural page order."""
    def __init__(self, folder: str, output: str, output_format: str = "CBX", metadata: dict | None = None):
        super().__init__()
        self.folder = Path(folder)
        self.output = Path(output)
        self.output_format = output_format.upper()
        self.metadata = dict(metadata or {})
        self.cancel_event = threading.Event()
        self.signals = PackSignals()

    def cancel(self):
        self.cancel_event.set()

    @Slot()
    def run(self):
        try:
            ignored = {"thumbs.db", "desktop.ini", ".ds_store"}
            nested_dirs = [p for p in self.folder.rglob("*") if p.is_dir()
                           and not any(part.startswith(".") for part in p.relative_to(self.folder).parts)]
            if nested_dirs:
                raise RuntimeError(
                    "该图片文件夹包含子文件夹。为避免页面顺序混乱，本次不打包：\n"
                    + "\n".join(str(p.relative_to(self.folder)) for p in nested_dirs[:8])
                )
            files = [p for p in self.folder.iterdir()
                     if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
                     and p.name.lower() not in ignored and not p.name.startswith(".")]
            files.sort(key=lambda p: natural_key(p.relative_to(self.folder).as_posix()))
            if not files:
                raise RuntimeError("所选文件夹及其子文件夹中没有可打包的图片。")
            if self.output_format not in {"CBX", "CBZ"}:
                raise ValueError("不支持的漫画格式。")
            if self.output.exists():
                raise FileExistsError(f"目标文件已存在，不会覆盖：{self.output}")
            self.output.parent.mkdir(parents=True, exist_ok=True)
            temp_output = self.output.with_name(f".{self.output.stem}.{uuid.uuid4().hex}.tmp{self.output.suffix}")
            temp_cbz = None
            try:
                archive_target = temp_output
                if self.output_format == "CBX":
                    temp_cbz = self.output.with_name(f".{self.output.stem}.{uuid.uuid4().hex}.source.cbz")
                    archive_target = temp_cbz
                with zipfile.ZipFile(archive_target, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
                    for index, image_path in enumerate(files, 1):
                        if self.cancel_event.is_set():
                            raise InterruptedError("已取消打包。")
                        relative = image_path.relative_to(self.folder).as_posix()
                        archive.write(image_path, arcname=relative, compress_type=zipfile.ZIP_STORED)
                        self.signals.progress.emit(index, len(files), image_path.name)
                if self.cancel_event.is_set():
                    raise InterruptedError("已取消打包。")
                if self.output_format == "CBX":
                    converted = convert_cbz_to_cbx(temp_cbz, replace_source=False, metadata=self.metadata)
                    try:
                        if self.cancel_event.is_set():
                            raise InterruptedError("已取消打包。")
                        os.replace(converted, temp_output)
                    finally:
                        converted.unlink(missing_ok=True)
                os.replace(temp_output, self.output)
                # Clear a possible Windows hidden attribute inherited during archive replacement.
                if os.name == "nt":
                    try:
                        import ctypes
                        attrs = ctypes.windll.kernel32.GetFileAttributesW(str(self.output))
                        if attrs != -1:
                            ctypes.windll.kernel32.SetFileAttributesW(str(self.output), attrs & ~0x2)
                    except Exception:
                        pass
            finally:
                for temporary in (temp_output, temp_cbz):
                    if temporary is not None:
                        try:
                            temporary.unlink(missing_ok=True)
                        except OSError:
                            pass
            self.signals.finished.emit(str(self.output), "")
        except Exception as exc:
            self.signals.finished.emit("", str(exc))


class CBXConvertSignals(QObject):
    finished = Signal(str, str)


class CBXConvertWorker(QRunnable):
    def __init__(self, source: str):
        super().__init__()
        self.source = source
        self.signals = CBXConvertSignals()

    @Slot()
    def run(self):
        try:
            result = convert_cbz_to_cbx(self.source, replace_source=True)
            self.signals.finished.emit(str(result), "")
        except Exception as exc:
            self.signals.finished.emit("", str(exc))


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

            source_path = Path(self.archive_path)
            member_path = Path(self.member)
            if os.path.isdir(self.archive_path):
                raw = member_path.read_bytes()
            elif (source_path.suffix.lower() in IMAGE_EXTENSIONS
                  and source_path.is_file()
                  and os.path.abspath(source_path) == os.path.abspath(member_path)):
                # A standalone image (including WEBP) is a one-page Reader source,
                # not a ZIP archive. Read its bytes directly.
                raw = source_path.read_bytes()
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


class ArchiveOpenSignals(QObject):
    finished = Signal(str, object, str)


class ArchiveOpenWorker(QRunnable):
    """Read CBZ central directory off the GUI thread for fast Explorer launch."""
    def __init__(self, path: str, catalog_path: str | None = None):
        super().__init__()
        self.path = path
        self.catalog_path = catalog_path
        self.signals = ArchiveOpenSignals()

    @Slot()
    def run(self):
        try:
            if self.path.lower().endswith(".cbx") and self.catalog_path:
                try:
                    cached = ComicCatalog(self.catalog_path).get(self.path)
                    cached_pages = cached.get("page_index", {}).get("pages", []) if cached else []
                    if cached_pages:
                        pages = [item["path"] for item in cached_pages]
                        if pages:
                            self.signals.finished.emit(self.path, pages, "")
                            return
                except Exception:
                    pass
            with zipfile.ZipFile(self.path, "r") as archive:
                names = archive.namelist()
                is_cbx = "manifest.json" in names and "index.json" in names
                if is_cbx:
                    manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
                    if manifest.get("format") != "CBX":
                        raise ValueError("CBX manifest 格式标记无效。")
                pages = sorted([name for name in names
                                if not name.startswith("__MACOSX/")
                                and not name.endswith("/")
                                and Path(name).suffix.lower() in IMAGE_EXTENSIONS
                                and (not is_cbx or name.startswith("pages/"))], key=natural_key)
            if not pages:
                raise ValueError("这个 CBZ 文件中没有找到可显示的图片。")
            self.signals.finished.emit(self.path, pages, "")
        except Exception as exc:
            self.signals.finished.emit(self.path, [], str(exc))


class LibraryScanSignals(QObject):
    scanned = Signal(int, object)
    cover_ready = Signal(int, str, object)
    progress = Signal(int, int, int, str)
    finished = Signal(int)


class LibraryScanWorker(QRunnable):
    """Scan library roots and extract first covers without blocking the GUI."""
    def __init__(self, generation: int, roots: list[str], browse_mode: str, series_data: dict, cache_root: str, previous_index: dict | None = None, catalog_path: str | None = None):
        super().__init__()
        self.generation = generation
        self.roots = roots
        self.browse_mode = browse_mode
        self.series_data = series_data if isinstance(series_data, dict) else {}
        self.cache_root = Path(cache_root)
        self.previous_index = previous_index if isinstance(previous_index, dict) else {}
        self.catalog_path = catalog_path
        self.signals = LibraryScanSignals()

    @staticmethod
    def _cover_member(archive: zipfile.ZipFile):
        names = [n for n in archive.namelist() if not n.endswith('/') and not n.startswith('__MACOSX/') and Path(n).suffix.lower() in IMAGE_EXTENSIONS]
        if not names:
            return None
        names.sort(key=natural_key)
        preferred = [n for n in names if Path(n).stem.casefold() in {'cover', 'folder', 'front', '000', '001', '1'}]
        return preferred[0] if preferred else names[0]

    def _cover(self, folder: str, cbz_files: list[str]):
        key = series_path_key(folder)
        record = self.series_data.get(key, {})
        if not isinstance(record, dict):
            record = {}
        if not record:
            record = next((value for old_key, value in self.series_data.items()
                           if series_path_key(old_key) == key and isinstance(value, dict)), {})
        # Explicit user-selected covers remain authoritative; automatically
        # discovered covers are always recalculated from cover, cover1, cover2...
        saved = record.get("manual_cover") or (record.get("cover") if record.get("cover_source") in {"manual", "online"} else None)
        if saved and Path(saved).is_file():
            try:
                return Path(saved).read_bytes()
            except OSError:
                pass

        # Automatic series cover order: cover, cover1, cover2 ... (valid images only).
        try:
            folder_path = Path(folder)
            if folder_path.is_dir():
                def numbered_cover(path: Path):
                    match = re.fullmatch(r"cover(?:[_ -]?(\d+))?", path.stem, re.IGNORECASE)
                    if not match:
                        return None
                    return 0 if match.group(1) is None else int(match.group(1))
                candidates = [p for p in folder_path.iterdir()
                              if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
                              and numbered_cover(p) is not None]
                candidates.sort(key=lambda p: (numbered_cover(p), p.suffix.lower(), natural_key(p.name)))
                for candidate in candidates:
                    try:
                        raw = candidate.read_bytes()
                        with Image.open(io.BytesIO(raw)) as check:
                            check.verify()
                        return raw
                    except Exception:
                        continue
        except OSError:
            pass

        # 3) Fall back to a cover extracted from the first comic archive.
        if not cbz_files:
            return None
        archive_path = cbz_files[0]
        try:
            stat = os.stat(archive_path)
            key = hashlib.sha256(f'{archive_path}|{stat.st_mtime_ns}|{stat.st_size}'.encode('utf-8')).hexdigest()
            cache_file = self.cache_root / 'covers' / f'{key}.jpg'
            if cache_file.is_file():
                return cache_file.read_bytes()
            with zipfile.ZipFile(archive_path, 'r') as archive:
                member = self._cover_member(archive)
                if not member:
                    return None
                raw = archive.read(member)
            with Image.open(io.BytesIO(raw)) as source:
                source.seek(0)
                image = ImageOps.exif_transpose(source.copy()).convert('RGB')
                image.thumbnail((300, 380), Image.Resampling.LANCZOS)
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                image.save(cache_file, 'JPEG', quality=82, optimize=True)
                return cache_file.read_bytes()
        except Exception:
            return None

    @Slot()
    def run(self):
        try:
            directory_index: dict[str, dict] = {}
            scanned_dirs = 0
            reused_dirs = 0
            recent_files = []
            recent_labels = {}
            roots_ok = []

            def visit(folder: Path):
                nonlocal scanned_dirs, reused_dirs
                folder_key = str(folder.resolve())
                try:
                    st = folder.stat()
                    if not folder.is_dir():
                        raise OSError(f"不是可访问的目录：{folder}")
                except OSError as exc:
                    raise OSError(f"目录不可访问（可能 NAS 离线）：{folder}；{exc}") from exc

                old = self.previous_index.get(folder_key, {})
                # Directory mtime changes when immediate files/subdirectories are added or removed.
                # Reuse the cached subtree only when the directory timestamp and index schema match.
                cached_files_ok = (isinstance(old, dict) and isinstance(old.get("own_files"), list)
                                   and all(Path(value).is_file() for value in old.get("own_files", [])))
                reusable = (isinstance(old, dict) and cached_files_ok
                            and old.get("directory_mtime_ns") == st.st_mtime_ns
                            and isinstance(old.get("children"), list)
                            and old.get("index_version") == 2)
                if reusable:
                    # Reuse this folder's file listing, but still stat each child folder.
                    # This catches changes several levels below an unchanged parent.
                    children = list(old.get("children", []))
                    own_files = list(old.get("own_files", []))
                    reused_dirs += 1
                else:
                    try:
                        with os.scandir(folder) as iterator:
                            children = []
                            own_files = []
                            for entry in iterator:
                                if entry.name.startswith('.'):
                                    continue
                                try:
                                    if entry.is_dir(follow_symlinks=False):
                                        children.append(str(Path(entry.path).resolve()))
                                    elif entry.is_file(follow_symlinks=False) and Path(entry.name).suffix.lower() in {'.cbz', '.cbx'}:
                                        own_files.append(str(Path(entry.path).resolve()))
                                except OSError as exc:
                                    raise OSError(f"无法检查项目：{entry.path}；{exc}") from exc
                    except OSError as exc:
                        raise OSError(f"无法读取目录：{folder}；{exc}") from exc
                    children.sort(key=natural_key)
                    own_files.sort(key=lambda value: natural_key(Path(value).name))

                record = {"index_version": 2, "folder": folder_key,
                          "directory_mtime_ns": st.st_mtime_ns,
                          "own_files": own_files, "children": children,
                          "has_comics": bool(own_files), "child_count": 0}
                directory_index[folder_key] = record
                scanned_dirs += 1
                for cbz in own_files:
                    try:
                        recent_files.append((os.path.getmtime(cbz), cbz))
                        if Path(cbz).suffix.lower() == ".cbx":
                            # Read metadata in the background so the sidebar can show a
                            # meaningful CBX label without opening NAS files on the GUI thread.
                            try:
                                with zipfile.ZipFile(cbz, "r") as archive:
                                    manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
                                    page_index = json.loads(archive.read("index.json").decode("utf-8"))
                                recent_labels[cbz] = recent_display_name(manifest, cbz)
                                if self.catalog_path:
                                    ComicCatalog(self.catalog_path).upsert(cbz, manifest, page_index)
                            except Exception:
                                # A single malformed/locked CBX must not invalidate the directory index.
                                pass
                    except OSError:
                        raise OSError(f"扫描期间文件消失：{cbz}")
                self.signals.progress.emit(self.generation, scanned_dirs, len(recent_files), folder_key)
                for child in children:
                    visit(Path(child))
                valid_children = [child for child in children
                                  if directory_index.get(child, {}).get("has_comics", False)]
                record["child_count"] = len(valid_children)
                record["has_comics"] = bool(own_files) or bool(valid_children)

            for root in self.roots:
                root_path = Path(root)
                if not root_path.exists() or not root_path.is_dir():
                    raise OSError(f"漫画库目录不可访问，保留旧索引：{root}")
                visit(root_path)
                roots_ok.append(str(root_path.resolve()))

            entries = {}
            total_cbz = 0
            for root_key in roots_ok:
                if self.browse_mode == 'B':
                    for key, item in directory_index.items():
                        if (key == root_key or key.startswith(root_key + os.sep)) and item.get('own_files'):
                            entries[key] = {'folder': key, 'own_files': item['own_files'], 'child_count': 0}
                elif self.browse_mode == 'C':
                    # Manual mode treats the selected directory as a starting
                    # point, not as a single library card. Present each direct
                    # child whose subtree qualifies under Mode A.
                    entries.update(manual_mode_entries(root_key, directory_index))
                else:
                    root_item = directory_index.get(root_key, {})
                    if root_item.get('has_comics'):
                        entries[root_key] = {'folder': root_key, 'own_files': root_item.get('own_files', []),
                                             'child_count': root_item.get('child_count', 0)}
            total_cbz = sum(len(item.get('own_files', [])) for key, item in directory_index.items()
                            if any(key == root or key.startswith(root + os.sep) for root in roots_ok))
            for key, item in directory_index.items():
                if not any(key == root or key.startswith(root + os.sep) for root in roots_ok):
                    continue
                for cbz in item.get('own_files', []):
                    try:
                        recent_files.append((os.path.getmtime(cbz), cbz))
                    except OSError:
                        raise OSError(f"扫描期间文件消失：{cbz}")
            # De-duplicate recent records after reusing cached subtrees.
            recent_by_path = {}
            for mtime, path in recent_files:
                recent_by_path[path] = mtime
            recent_sorted = sorted(((mtime, path) for path, mtime in recent_by_path.items()), reverse=True)
            # Rebuild labels for the actual displayed top-30 set. This also repairs
            # old caches whose path keys differ only by Windows case/separators.
            displayed_recent = [path for _, path in recent_sorted[:30]]
            normalized_labels = {}
            for path in displayed_recent:
                if Path(path).suffix.lower() != ".cbx":
                    continue
                label = recent_label_for_path(recent_labels, path)
                if not label:
                    try:
                        with zipfile.ZipFile(path, "r") as archive:
                            manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
                        label = recent_display_name(manifest, path)
                    except Exception:
                        label = Path(path).stem
                normalized_labels[path] = label
            self.signals.scanned.emit(self.generation, {
                'roots': roots_ok, 'entries': entries, 'total_cbz': total_cbz,
                'recent_cbz': displayed_recent,
                'recent_cbz_labels': normalized_labels,
                'scanned_dirs': scanned_dirs, 'reused_dirs': reused_dirs,
                'directory_index': directory_index})
            for folder, item in entries.items():
                raw = self._cover(folder, item['own_files'])
                if raw:
                    self.signals.cover_ready.emit(self.generation, folder, raw)
            self.signals.finished.emit(self.generation)
        except Exception as exc:
            self.signals.scanned.emit(self.generation, {'error': str(exc), 'preserve_index': True})
            self.signals.finished.emit(self.generation)


class ElidedLabel(QLabel):
    """Single-line label that keeps its full text and paints an ellipsis."""
    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self._full_text = str(text)
        self.setWordWrap(False)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.setToolTip(self._full_text)
        self._refresh_elided_text()

    def setFullText(self, text: str) -> None:
        self._full_text = str(text)
        self.setToolTip(self._full_text)
        self._refresh_elided_text()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh_elided_text()

    def _refresh_elided_text(self) -> None:
        metrics = self.fontMetrics()
        available = max(0, self.contentsRect().width())
        displayed = metrics.elidedText(self._full_text, Qt.TextElideMode.ElideRight, available)
        if self.text() != displayed:
            super().setText(displayed)


class DoubleClickPageLabel(QLabel):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.owner.toggle_fullscreen()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton and self.owner._image_zoom_factor > 1.0:
            self.owner._begin_pan(event.globalPosition().toPoint())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.owner._pan_active:
            self.owner._update_pan(event.globalPosition().toPoint())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton and self.owner._pan_active:
            self.owner._end_pan()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        # 静默快捷键：Ctrl + 鼠标滚轮只缩放当前页面，不进入快捷键设置菜单。
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta:
                self.owner.adjust_image_zoom(delta)
            event.accept()
            return
        self.owner.wheelEvent(event)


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



class CoverSearchSignals(QObject):
    finished = Signal(int, object, str)


class CoverSearchWorker(QRunnable):
    """Fetch cover candidates and thumbnail bytes away from the GUI thread."""
    def __init__(self, generation: int, query: str):
        super().__init__()
        self.generation = generation
        self.query = query
        self.signals = CoverSearchSignals()

    @staticmethod
    def _json(url: str, headers: dict | None = None, timeout: int = 7):
        from urllib.request import Request, urlopen
        request = Request(url, headers=headers or {"User-Agent": "ComicBox/0.3.5"})
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    @Slot()
    def run(self):
        from urllib.parse import urlencode
        from concurrent.futures import ThreadPoolExecutor, as_completed
        query = self.query
        headers = {"User-Agent": "ComicBox/0.3.5 (desktop comic reader)"}
        jobs = {}
        variants = [query, f"{query} manga cover"]
        normalized_query = query.casefold().replace(" ", "")
        known_aliases = {
            "无职转生": ["Mushoku Tensei", "無職転生", "Mushoku Tensei Jobless Reincarnation"],
            "無職転生": ["Mushoku Tensei", "无职转生", "Jobless Reincarnation"],
            "mushokutensei": ["無職転生", "无职转生", "Jobless Reincarnation"],
            "joblessreincarnation": ["Mushoku Tensei", "無職転生", "无职转生"],
        }
        for key, aliases in known_aliases.items():
            if key in normalized_query:
                variants.extend(aliases)
                break
        if any(ord(ch) > 127 for ch in query):
            variants.append(f"{query} 漫画 封面")
        variants = list(dict.fromkeys(variants))

        def commons(term):
            api = "https://commons.wikimedia.org/w/api.php?" + urlencode({"action":"query","generator":"search","gsrsearch":term,"gsrnamespace":6,"gsrlimit":8,"prop":"imageinfo","iiprop":"url","iiurlwidth":240,"format":"json"})
            payload = self._json(api, headers, 7)
            out=[]
            for entry in ((payload.get("query") or {}).get("pages") or {}).values():
                info=(entry.get("imageinfo") or [{}])[0]
                if info.get("url"):
                    out.append({"title":entry.get("title","Wikimedia image"),"thumb":info.get("thumburl") or info["url"],"url":info["url"],"source":"Wikimedia Commons","landing":info.get("descriptionurl",info["url"])})
            return out

        def openverse(term):
            api="https://api.openverse.org/v1/images/?"+urlencode({"q":term,"page_size":8,"mature":"false"})
            payload=self._json(api,headers,7); out=[]
            for e in payload.get("results",[]):
                url=e.get("url")
                if url:
                    title=e.get("title") or "Openverse image"
                    meta=f"{title}\n来源：Openverse / {e.get('provider','')}\n作者：{e.get('creator','未知')}\n许可：{e.get('license','未知')}\n详情：{e.get('foreign_landing_url','')}"
                    out.append({"title":title,"thumb":e.get("thumbnail") or url,"url":url,"source":"Openverse","landing":e.get("foreign_landing_url") or url,"meta":meta})
            return out

        def google():
            out=[]
            for term in variants[:5]:
                api="https://www.googleapis.com/books/v1/volumes?"+urlencode({"q":term,"maxResults":8,"printType":"books"})
                payload=self._json(api,headers,7)
                for e in payload.get("items",[]):
                    v=e.get("volumeInfo",{}); links=v.get("imageLinks",{}); thumb=links.get("thumbnail") or links.get("smallThumbnail")
                    if thumb:
                        thumb=thumb.replace("http://","https://"); title=v.get("title","Google Books")
                        out.append({"title":title,"thumb":thumb,"url":thumb,"source":"Google Books","landing":v.get("infoLink",thumb),"meta":f"{title}\n来源：Google Books\n作者：{', '.join(v.get('authors',[]))}"})
                if out:
                    break
            return out

        def jikan(kind, label):
            out=[]; seen=set()
            for term in variants[:4]:
                api=f"https://api.jikan.moe/v4/{kind}?"+urlencode({"q":term,"limit":8})
                payload=self._json(api,headers,7)
                for e in payload.get("data",[]):
                    images=e.get("images",{}).get("jpg",{}); thumb=images.get("large_image_url") or images.get("image_url")
                    if thumb and thumb not in seen:
                        seen.add(thumb); title=e.get("title") or e.get("title_english") or label
                        out.append({"title":title,"thumb":thumb,"url":thumb,"source":label,"landing":e.get("url",thumb),"meta":f"{title}\n来源：{label}\n目录封面候选，不保证为官方出版封面。"})
                if out:
                    break
            return out

        def kitsu():
            out=[]; seen=set()
            for term in variants[:5]:
                api="https://kitsu.io/api/edge/manga?"+urlencode({"filter[text]":term,"page[limit]":8})
                payload=self._json(api,{**headers,"Accept":"application/vnd.api+json"},7)
                for e in payload.get("data",[]):
                    a=e.get("attributes",{}); poster=a.get("posterImage",{}); thumb=poster.get("large") or poster.get("medium")
                    if thumb and thumb not in seen:
                        seen.add(thumb); title=a.get("canonicalTitle") or "Kitsu manga"
                        out.append({"title":title,"thumb":thumb,"url":thumb,"source":"Kitsu","landing":f"https://kitsu.io/manga/{e.get('id','')}","meta":f"{title}\n来源：Kitsu\n目录封面候选，不保证为官方出版封面。"})
                if out:
                    break
            return out

        def anilist():
            from urllib.request import Request, urlopen
            gql = "query ($search: String) { Media(search: $search, type: MANGA) { id title { romaji english native } coverImage { large extraLarge } siteUrl } }"
            out = []
            for term in variants[:5]:
                body = json.dumps({"query": gql, "variables": {"search": term}}).encode("utf-8")
                req = Request("https://graphql.anilist.co", data=body,
                              headers={**headers, "Content-Type": "application/json", "Accept": "application/json"}, method="POST")
                with urlopen(req, timeout=8) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                media = (payload.get("data") or {}).get("Media")
                if media:
                    title_data = media.get("title") or {}
                    title = title_data.get("english") or title_data.get("romaji") or title_data.get("native") or "AniList manga"
                    cover = media.get("coverImage") or {}
                    image_url = cover.get("extraLarge") or cover.get("large")
                    if image_url:
                        out.append({"title": title, "thumb": image_url, "url": image_url,
                                    "source": "AniList", "landing": media.get("siteUrl", "https://anilist.co"),
                                    "meta": f"{title}\n来源：AniList\n漫画作品封面候选。"})
                    break
            return out

        for i, term in enumerate(variants):
            jobs[f"Wikimedia {i+1}"]=lambda term=term: commons(term)
            if i < 2: jobs[f"Openverse {i+1}"]=lambda term=term: openverse(term)
        jobs.update({"Google Books":google,"Jikan Manga":lambda:jikan("manga","Jikan"),"Jikan Anime":lambda:jikan("anime","Jikan Anime"),"Kitsu":kitsu,"AniList":anilist})
        merged={}; errors=[]
        with ThreadPoolExecutor(max_workers=7) as executor:
            futures={executor.submit(fn):name for name,fn in jobs.items()}
            for future in as_completed(futures):
                name=futures[future]
                try:
                    for entry in future.result(): merged[entry["url"]]=entry
                except Exception as exc: errors.append(f"{name}: {exc}")

        terms=[part.casefold() for term in variants for part in re.findall(r"[\w\u4e00-\u9fff]+",term) if len(part)>1]
        ranked=[]
        for entry in merged.values():
            title=entry["title"].casefold(); matches=sum(1 for term in terms if term in title)
            if terms and matches==0: continue
            bonus=sum(2 for word in ("cover","manga","comic","volume","表紙","封面") if word in title)
            ranked.append((matches*10+bonus,entry))
        ranked.sort(key=lambda pair:(-pair[0],pair[1]["title"].casefold()))
        candidates=[entry for _,entry in ranked[:40]]
        def fetch_thumb(entry):
            from urllib.request import Request, urlopen
            req=Request(entry["thumb"],headers=headers)
            with urlopen(req,timeout=6) as response: return entry,response.read()
        results=[]
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures=[executor.submit(fetch_thumb,e) for e in candidates]
            for future in as_completed(futures):
                try: results.append(future.result())
                except Exception: pass
        self.signals.finished.emit(self.generation,results,"；".join(errors[:3]))


class MetadataSaveSignals(QObject):
    finished = Signal(str, object, object, str)


class MetadataSaveWorker(QRunnable):
    """Rewrite CBX metadata and update SQLite without blocking the GUI thread."""
    def __init__(self, path: str, values: dict, index: dict, catalog_path: str):
        super().__init__()
        self.path = path
        self.values = values
        self.index = index
        self.catalog_path = catalog_path
        self.signals = MetadataSaveSignals()

    @Slot()
    def run(self):
        try:
            updated = update_cbx_metadata(self.path, self.values)
            ComicCatalog(self.catalog_path).upsert(self.path, updated, self.index)
            self.signals.finished.emit(self.path, updated, self.index, "")
        except Exception as exc:
            self.signals.finished.emit(self.path, None, self.index, str(exc))


class ComicReader(QMainWindow):
    def __init__(self, standalone_path: str | None = None, library_root: str | None = None):
        super().__init__()
        self.setAcceptDrops(True)
        self._reader_library_root = str(Path(library_root).resolve()) if library_root else None
        self._reader_shelf_paths: list[str] = []
        self._standalone_mode = bool(standalone_path)
        self._standalone_path = os.path.abspath(os.fspath(standalone_path)) if standalone_path else None
        self.setWindowTitle("ComicBox")
        self.resize(1280, 850)
        self.archive_path: str | None = None
        self.pages: list[str] = []
        self.page_index = 0
        self._recent: list[str] = []
        self.series_root: str | None = None
        self.series_items: list[str] = []
        self.series_mode = "continuous"
        self._navigation_history: list[str] = []
        self._current_folder: str | None = None
        self._is_fullscreen = False
        self._fullscreen_slide_button = None
        self._image_zoom_factor = 1.0
        self._pan_active = False
        self._pan_last = QPoint()
        self._current_page_image: QImage | None = None
        self._slideshow_timer = QTimer(self)
        self._slideshow_timer.timeout.connect(self._slideshow_next)
        self._shortcut_actions: dict[str, QAction] = {}
        self._library_data_path = Path(os.environ.get("APPDATA", str(Path.home()))) / "ComicBox" / "library.json"
        self._library_data_path.parent.mkdir(parents=True, exist_ok=True)
        self._catalog = ComicCatalog(self._library_data_path.parent / "comic_catalog.sqlite3")
        self._library_data = self._load_library_data()
        saved_layout = self._library_data.get("card_layout", "1:1")
        self._card_layout_mode = "list" if saved_layout == "list" else "cover"
        self._card_cover_ratio = (1, 1) if saved_layout == "1:1" else (2, 3)
        self.browse_mode = str(self._library_data.get("browse_mode", "A"))
        if self.browse_mode not in {"A", "B", "C"}:
            self.browse_mode = "A"
        self._slideshow_interval = max(1, min(120, int(self._library_data.get("slideshow_interval", 5) or 5)))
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
        self._library_scan_generation = 0
        self._library_scan_running = False
        self._library_scan_worker = None
        self._library_cards = {}
        self._directory_index: dict[str, dict] = {}
        self._directory_index_path = self._library_data_path.parent / "directory_index.json"
        self._index_corrupt = False
        self._index_error = ""
        if self._directory_index_path.exists():
            try:
                cached_index = json.loads(self._directory_index_path.read_text(encoding="utf-8"))
                if not isinstance(cached_index, dict) or any(
                    not isinstance(k, str) or not isinstance(v, dict)
                    or not isinstance(v.get("own_files", []), list)
                    or not isinstance(v.get("children", []), list)
                    for k, v in cached_index.items()
                ):
                    raise ValueError("索引结构不完整")
                self._directory_index = cached_index
            except Exception as exc:
                self._directory_index = {}
                self._index_corrupt = True
                self._index_error = str(exc)
        self._scan_dialog = None
        self._scan_dialog_label = None
        self._scan_dialog_bar = None
        self._scan_first_time = False
        self._load_recent()
        self._build_ui()
        if self._standalone_mode:
            self._configure_standalone_reader()
        else:
            self._build_navigation_shortcuts()
            self.home_hint.setText("正在加载本地漫画库索引…")
            QTimer.singleShot(0, self._startup_library_load)

    def _build_ui(self):
        """Build a simple three-level UI: library -> series -> reader."""
        # Library pages own their toolbars. Refresh is placed beside the cover
        # layout control on Home/Series and is intentionally absent from Reader.
        central = QWidget()
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)
        self.stack = QStackedWidget()
        central_layout.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        # Home: compact navigation rail + recursive CBZ series library.
        self.home_page = QWidget()
        home_root = QHBoxLayout(self.home_page)
        home_root.setContentsMargins(0, 0, 0, 0)
        home_root.setSpacing(0)
        self.home_sidebar = QWidget()
        self.home_sidebar.setMinimumWidth(150)
        self.home_sidebar.setMaximumWidth(520)
        self.home_sidebar.setStyleSheet("background:#191d24;border-right:1px solid #303743;")
        side_layout = QVBoxLayout(self.home_sidebar)
        side_layout.setContentsMargins(16, 20, 16, 16)
        side_layout.setSpacing(10)
        brand = QLabel("ComicBox")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.setStyleSheet("font-size:21px;font-weight:700;color:#f5f6f8;padding:4px 2px 18px 2px;")
        side_layout.addWidget(brand)
        self.home_nav_button = SidebarNavButton("home")
        configure_sidebar_nav_button(self.home_nav_button, "home", "首页", active=True)
        self.home_nav_button.clicked.connect(self._show_home)
        side_layout.addWidget(self.home_nav_button)
        recent_nav = SidebarNavButton("history")
        configure_sidebar_nav_button(recent_nav, "history", "最近阅读")
        recent_nav.clicked.connect(lambda: QMessageBox.information(self, "最近阅读", "最近阅读记录可从设置和阅读历史中查看。"))
        side_layout.addWidget(recent_nav)
        fav_nav = SidebarNavButton("favorite")
        configure_sidebar_nav_button(fav_nav, "favorite", "收藏")
        fav_nav.clicked.connect(lambda: QMessageBox.information(self, "收藏", "收藏功能将在后续版本完善。"))
        side_layout.addWidget(fav_nav)
        side_layout.addSpacing(8)
        recent_title = QLabel("最近添加")
        recent_title.setStyleSheet("color:#aab2bf;font-weight:600;padding:6px 8px 2px 8px;")
        side_layout.addWidget(recent_title)
        self.recent_cbz_list = QListWidget()
        self.recent_cbz_list.setFrameShape(QFrame.Shape.NoFrame)
        self.recent_cbz_list.setSpacing(3)
        self.recent_cbz_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.recent_cbz_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.recent_cbz_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.recent_cbz_list.itemClicked.connect(lambda item: self.open_cbz(item.data(Qt.ItemDataRole.UserRole)))
        self.recent_cbz_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.recent_cbz_list.customContextMenuRequested.connect(
            lambda pos, widget=self.recent_cbz_list: self._recent_item_context_menu(widget, pos)
        )
        recent_list_style = "QListWidget{background:transparent;border:0;padding:2px;} QListWidget::item{padding:9px 10px;border-radius:7px;} QListWidget::item:hover{background:#303640;} QListWidget::item:selected{background:#75400f;}"
        self.recent_cbz_list.setStyleSheet(recent_list_style)
        side_layout.addWidget(self.recent_cbz_list, 1)
        # Legacy root-list controls are retained as hidden compatibility objects;
        # the visible sidebar no longer duplicates the library directory browser.
        self.library_path_label = QLabel("")
        self.library_root_list = QListWidget()
        self.library_path_label.hide()
        self.library_root_list.hide()
        home_main = QWidget()
        home_layout = QVBoxLayout(home_main)
        home_layout.setContentsMargins(24, 20, 24, 18)
        home_layout.setSpacing(14)
        self.home_header_widget = QWidget()
        home_header = QHBoxLayout(self.home_header_widget)
        home_header.setContentsMargins(12, 8, 12, 8)
        home_header.setSpacing(9)
        heading_box = QVBoxLayout()
        heading = QLabel("漫画库")
        heading.setStyleSheet("font-size:25px;font-weight:700;color:#f5f6f8;")
        heading_box.addWidget(heading)
        self.home_hint = QLabel("0 个系列 · 0 本漫画")
        self.home_hint.setStyleSheet("color:#aab2bf;font-size:13px;")
        heading_box.addWidget(self.home_hint)
        home_header.addLayout(heading_box)
        home_header.addStretch(1)
        self.library_search_edit = QLineEdit()
        self.library_search_edit.setObjectName("librarySearchEdit")
        self.library_search_edit.setPlaceholderText("搜索名称、角色、类型、标签…")
        self.library_search_edit.setClearButtonEnabled(True)
        self.library_search_edit.setMinimumWidth(150)
        self.library_search_edit.setMaximumWidth(360)
        self.library_search_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.library_search_edit.textChanged.connect(self._apply_library_search)
        home_header.addWidget(self.library_search_edit)
        self.card_layout_button = QPushButton()
        self.card_layout_button.setObjectName("layoutCycleButton")
        configure_toolbar_icon_button(self.card_layout_button, "cover-square", "封面模式：1:1 → 2:3 → 列表")
        self.card_layout_button.clicked.connect(self._cycle_card_layout)
        home_header.addWidget(self.card_layout_button)
        self.home_refresh_button = QPushButton()
        configure_toolbar_icon_button(self.home_refresh_button, "refresh", "刷新漫画库")
        self.home_refresh_button.clicked.connect(self._refresh_recent)
        home_header.addWidget(self.home_refresh_button)
        self.add_series_button = QPushButton()
        configure_toolbar_icon_button(self.add_series_button, "folder-plus", "添加目录")
        self.add_series_button.clicked.connect(self.open_folder_dialog)
        home_header.addWidget(self.add_series_button)
        self.home_settings_button = QToolButton()
        configure_toolbar_icon_button(self.home_settings_button, "settings", "设置")
        self.home_settings_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.home_settings_button.setMenu(self._create_settings_menu())
        home_header.addWidget(self.home_settings_button)
        home_layout.addWidget(self.home_header_widget)
        self.home_toolbar_divider = QFrame()
        self.home_toolbar_divider.setFixedHeight(1)
        self.home_toolbar_divider.setStyleSheet("background:#39414d; border:0;")
        home_layout.addWidget(self.home_toolbar_divider)
        self.home_scroll = QScrollArea()
        self.home_scroll.setWidgetResizable(True)
        self.home_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.home_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.home_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.home_content = QWidget()
        self.home_grid = QGridLayout(self.home_content)
        self.home_grid.setContentsMargins(2, 6, 2, 6)
        self.home_grid.setSpacing(18)
        self.home_scroll.setWidget(self.home_content)
        home_layout.addWidget(self.home_scroll, 1)
        self.home_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.home_splitter.setObjectName("homeSidebarSplitter")
        self.home_splitter.setHandleWidth(8)
        self.home_splitter.setChildrenCollapsible(False)
        self.home_splitter.setOpaqueResize(True)
        self.home_splitter.addWidget(self.home_sidebar)
        self.home_splitter.addWidget(home_main)
        self.home_splitter.setStretchFactor(0, 0)
        self.home_splitter.setStretchFactor(1, 1)
        self.home_splitter.setStyleSheet("QSplitter::handle{background:#3a424e;} QSplitter::handle:hover{background:#d07824;}")
        home_root.addWidget(self.home_splitter, 1)
        self.stack.addWidget(self.home_page)

        # Series: one card per CBZ. Cards remain separate even if names repeat.
        self.series_page = QWidget()
        series_root = QHBoxLayout(self.series_page)
        series_root.setContentsMargins(0, 0, 0, 0)
        series_root.setSpacing(0)
        # A series page gets the same navigation/recent-added sidebar as Home.
        self.series_sidebar = QWidget()
        self.series_sidebar.setMinimumWidth(150)
        self.series_sidebar.setMaximumWidth(520)
        self.series_sidebar.setStyleSheet("background:#191d24;border-right:1px solid #303743;")
        series_nav_layout = QVBoxLayout(self.series_sidebar)
        series_nav_layout.setContentsMargins(16, 20, 16, 16)
        series_nav_layout.setSpacing(10)
        series_brand = QLabel("ComicBox")
        series_brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        series_brand.setStyleSheet("font-size:21px;font-weight:700;color:#f5f6f8;padding:4px 2px 18px 2px;")
        series_nav_layout.addWidget(series_brand)
        series_home_nav = SidebarNavButton("home")
        configure_sidebar_nav_button(series_home_nav, "home", "首页")
        series_home_nav.clicked.connect(self._show_home)
        series_nav_layout.addWidget(series_home_nav)
        series_recent_nav = SidebarNavButton("history")
        configure_sidebar_nav_button(series_recent_nav, "history", "最近阅读")
        series_recent_nav.clicked.connect(lambda: QMessageBox.information(self, "最近阅读", "最近阅读记录可从设置和阅读历史中查看。"))
        series_nav_layout.addWidget(series_recent_nav)
        series_fav_nav = SidebarNavButton("favorite")
        configure_sidebar_nav_button(series_fav_nav, "favorite", "收藏")
        series_fav_nav.clicked.connect(lambda: QMessageBox.information(self, "收藏", "收藏功能将在后续版本完善。"))
        series_nav_layout.addWidget(series_fav_nav)
        series_nav_layout.addSpacing(8)
        series_recent_title = QLabel("最近添加")
        series_recent_title.setStyleSheet("color:#aab2bf;font-weight:600;padding:6px 8px 2px 8px;")
        series_nav_layout.addWidget(series_recent_title)
        self.series_recent_cbz_list = QListWidget()
        self.series_recent_cbz_list.setFrameShape(QFrame.Shape.NoFrame)
        self.series_recent_cbz_list.setSpacing(3)
        self.series_recent_cbz_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.series_recent_cbz_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.series_recent_cbz_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.series_recent_cbz_list.itemClicked.connect(lambda item: self.open_cbz(item.data(Qt.ItemDataRole.UserRole)))
        self.series_recent_cbz_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.series_recent_cbz_list.customContextMenuRequested.connect(
            lambda pos, widget=self.series_recent_cbz_list: self._recent_item_context_menu(widget, pos)
        )
        self.series_recent_cbz_list.setStyleSheet(recent_list_style)
        series_nav_layout.addWidget(self.series_recent_cbz_list, 1)
        series_main = QWidget()
        series_layout = QVBoxLayout(series_main)
        series_layout.setContentsMargins(24, 18, 24, 22)
        series_layout.setSpacing(16)
        self.series_header_widget = QWidget()
        series_header = QHBoxLayout(self.series_header_widget)
        series_header.setContentsMargins(12, 8, 12, 8)
        series_header.setSpacing(9)
        self.back_home_button = QPushButton()
        configure_toolbar_icon_button(self.back_home_button, "back", "返回")
        self.back_home_button.clicked.connect(self._go_back)
        series_header.addWidget(self.back_home_button)
        self.series_sidebar_hide_button = QPushButton()
        configure_toolbar_icon_button(self.series_sidebar_hide_button, "sidebar", "隐藏 / 显示侧栏")
        self.series_sidebar_hide_button.clicked.connect(self._toggle_series_sidebar)
        series_header.addWidget(self.series_sidebar_hide_button)
        self.series_title_label = QLabel("系列")
        self.series_title_label.setStyleSheet("font-size:22px;font-weight:700;")
        series_header.addWidget(self.series_title_label, 1)
        self.series_search_edit = QLineEdit()
        self.series_search_edit.setObjectName("seriesSearchEdit")
        self.series_search_edit.setPlaceholderText("搜索名称、角色、类型、标签…")
        self.series_search_edit.setClearButtonEnabled(True)
        self.series_search_edit.setMinimumWidth(140)
        self.series_search_edit.setMaximumWidth(320)
        self.series_search_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.series_search_edit.textChanged.connect(self._apply_library_search)
        series_header.addWidget(self.series_search_edit)
        self.series_layout_button = QPushButton()
        self.series_layout_button.setObjectName("layoutCycleButton")
        configure_toolbar_icon_button(self.series_layout_button, "cover-square", "封面模式：1:1 → 2:3 → 列表")
        self.series_layout_button.clicked.connect(self._cycle_card_layout)
        series_header.addWidget(self.series_layout_button)
        self.series_refresh_button = QPushButton()
        configure_toolbar_icon_button(self.series_refresh_button, "refresh", "刷新漫画库")
        self.series_refresh_button.clicked.connect(self._refresh_recent)
        series_header.addWidget(self.series_refresh_button)
        self.series_add_folder_button = QPushButton()
        configure_toolbar_icon_button(self.series_add_folder_button, "folder-plus", "添加目录")
        self.series_add_folder_button.clicked.connect(self.open_folder_dialog)
        series_header.addWidget(self.series_add_folder_button)
        self.series_settings_button = QToolButton()
        configure_toolbar_icon_button(self.series_settings_button, "settings", "设置")
        self.series_settings_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.series_settings_button.setMenu(self._create_settings_menu())
        series_header.addWidget(self.series_settings_button)
        series_layout.addWidget(self.series_header_widget)
        self.series_toolbar_divider = QFrame()
        self.series_toolbar_divider.setFixedHeight(1)
        self.series_toolbar_divider.setStyleSheet("background:#39414d; border:0;")
        series_layout.addWidget(self.series_toolbar_divider)
        self.series_cover_label = QLabel()
        self.series_cover_label.setVisible(False)
        series_layout.addWidget(self.series_cover_label)
        self.volume_scroll = QScrollArea()
        self.volume_scroll.setWidgetResizable(True)
        self.volume_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.volume_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.volume_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.volume_content = QWidget()
        self.volume_grid = QGridLayout(self.volume_content)
        self.volume_grid.setContentsMargins(2, 4, 2, 4)
        self.volume_grid.setSpacing(20)
        self.volume_scroll.setWidget(self.volume_content)
        self.series_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.series_cbz_list = QListWidget()
        self.series_cbz_list.itemDoubleClicked.connect(lambda item: self._start_reading(item.data(Qt.ItemDataRole.UserRole)))
        # Keep the actual series-volume list available in the series content area,
        # while the navigation sidebar mirrors Home's recent-added list.
        self.series_splitter.addWidget(self.volume_scroll)
        self.series_splitter.setStretchFactor(0, 1)
        self.series_splitter.setSizes([1200])
        series_layout.addWidget(self.series_splitter, 1)
        self.series_page_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.series_page_splitter.setObjectName("seriesSidebarSplitter")
        self.series_page_splitter.setHandleWidth(8)
        self.series_page_splitter.setOpaqueResize(True)
        self.series_page_splitter.setChildrenCollapsible(False)
        self.series_page_splitter.addWidget(self.series_sidebar)
        self.series_page_splitter.addWidget(series_main)
        self.series_page_splitter.setStretchFactor(0, 0)
        self.series_page_splitter.setStretchFactor(1, 1)
        self.series_page_splitter.setStyleSheet("QSplitter::handle{background:#3a424e;} QSplitter::handle:hover{background:#d07824;}")
        series_root.addWidget(self.series_page_splitter, 1)
        self._series_sidebar_collapsed = False
        self.stack.addWidget(self.series_page)

        # Reader: volume navigation at left, page and thumbnail strip at right.
        self.reader_page = QWidget()
        reader_root = QVBoxLayout(self.reader_page)
        reader_root.setContentsMargins(0, 0, 0, 0)
        reader_root.setSpacing(0)
        reader_header = QHBoxLayout()
        reader_header.setContentsMargins(12, 8, 12, 8)
        self.reader_home_button = QPushButton("← 返回")
        self.reader_home_button.clicked.connect(self._return_from_reader)
        reader_header.addWidget(self.reader_home_button)
        self.sidebar_toggle_button = QPushButton("收起列表")
        self.sidebar_toggle_button.clicked.connect(self._toggle_sidebar)
        reader_header.addWidget(self.sidebar_toggle_button)
        self._sidebar_collapsed = False
        self.reader_title_label = QLabel("ComicBox")
        self.reader_title_label.setStyleSheet("font-weight:600;font-size:15px;")
        reader_header.addWidget(self.reader_title_label, 1)
        self.slideshow_button = QPushButton("幻灯片")
        self.slideshow_button.clicked.connect(self._toggle_slideshow)
        reader_header.addWidget(self.slideshow_button)
        self.reader_settings_button = QToolButton()
        self.reader_settings_button.setText("⚙ 设置")
        self.reader_settings_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.reader_settings_button.setMenu(self._create_settings_menu())
        reader_header.addWidget(self.reader_settings_button)
        self.reader_header = QWidget()
        self.reader_header.setLayout(reader_header)
        reader_root.addWidget(self.reader_header)

        splitter = QSplitter()
        splitter.setChildrenCollapsible(True)
        self.reader_splitter = splitter
        self.volume_sidebar = QWidget()
        sidebar_layout = QVBoxLayout(self.volume_sidebar)
        sidebar_layout.setContentsMargins(10, 8, 8, 8)
        self.reader_shelf_title = QLabel("本系列")
        sidebar_layout.addWidget(self.reader_shelf_title)
        self.reader_volume_list = QListWidget()
        self.reader_volume_list.setMinimumWidth(190)
        self.reader_volume_list.setMaximumWidth(260)
        # A custom ListMode card avoids IconMode's oversized grid cells and
        # keeps the cover/title spacing compact and predictable.
        self.reader_volume_list.setViewMode(QListWidget.ViewMode.ListMode)
        self.reader_volume_list.setFlow(QListWidget.Flow.TopToBottom)
        self.reader_volume_list.setWrapping(False)
        self.reader_volume_list.setMovement(QListWidget.Movement.Static)
        self.reader_volume_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.reader_volume_list.setSpacing(4)
        self.reader_volume_list.setWordWrap(False)
        self.reader_volume_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.reader_volume_list.currentItemChanged.connect(self._reader_shelf_current_changed)
        self.reader_volume_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.reader_volume_list.itemClicked.connect(self._reader_volume_clicked)
        self.reader_volume_list.setDragDropMode(QListWidget.DragDropMode.NoDragDrop)
        self.reader_volume_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.reader_volume_list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.reader_volume_list.model().rowsMoved.connect(self._save_series_order)
        sidebar_layout.addWidget(self.reader_volume_list, 1)
        splitter.addWidget(self.volume_sidebar)

        reader_area = QWidget()
        reader_layout = QVBoxLayout(reader_area)
        reader_layout.setContentsMargins(0, 0, 0, 0)
        reader_layout.setSpacing(5)
        self.page_scroll = QScrollArea()
        self.page_scroll.setWidgetResizable(False)
        self.page_scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.page_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.page_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.page_label = DoubleClickPageLabel(self)
        self.page_label.setText("选择一本漫画开始阅读")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_label.setMinimumSize(220, 220)
        self.page_label.setStyleSheet("background:#15171b;color:#aeb4bf;")
        self.page_scroll.setWidget(self.page_label)
        reader_layout.addWidget(self.page_scroll, 1)

        thumb_bar = QWidget()
        thumb_layout = QHBoxLayout(thumb_bar)
        thumb_layout.setContentsMargins(8, 2, 8, 6)
        thumb_layout.setSpacing(8)
        self.thumb_scroll = ThumbnailScrollArea()
        self.thumb_scroll.setWidgetResizable(False)
        self.thumb_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.thumb_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.thumb_scroll.setFixedHeight(int(self._thumb_size * 1.55) + 34)
        self.thumb_container = QWidget()
        self.thumb_layout = QHBoxLayout(self.thumb_container)
        self.thumb_layout.setContentsMargins(5, 4, 5, 4)
        self.thumb_layout.setSpacing(5)
        self.thumb_scroll.setWidget(self.thumb_container)
        self.thumb_scroll.horizontalScrollBar().valueChanged.connect(self._load_visible_thumbnails)
        thumb_layout.addWidget(self.thumb_scroll, 1)
        reader_layout.addWidget(thumb_bar)
        splitter.addWidget(reader_area)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([210, 1000])
        reader_root.addWidget(splitter, 1)
        self.stack.addWidget(self.reader_page)
        self._ui_settings = QSettings("ComicBox", "ComicBox")
        saved_home_sizes = self._ui_settings.value("layout/home_splitter_sizes")
        saved_series_sizes = self._ui_settings.value("layout/series_splitter_sizes")
        # Home and Series share one persistent sidebar width. Older per-page
        # settings are used only as a migration fallback.
        saved_sidebar_width = self._ui_settings.value("layout/library_sidebar_width")
        if saved_sidebar_width is not None:
            sidebar_width = int(saved_sidebar_width)
        elif saved_home_sizes:
            sidebar_width = int(saved_home_sizes[0])
        elif saved_series_sizes:
            sidebar_width = int(saved_series_sizes[0])
        else:
            sidebar_width = 205
        self.home_splitter.setSizes([sidebar_width, 100000])
        self.series_page_splitter.setSizes([sidebar_width, 100000])
        self.home_splitter.splitterMoved.connect(
            lambda position, *_: self._sync_library_sidebar_width(
                self.home_splitter, self.series_page_splitter, position
            )
        )
        self.series_page_splitter.splitterMoved.connect(
            lambda position, *_: self._sync_library_sidebar_width(
                self.series_page_splitter, self.home_splitter, position
            )
        )

        self.series_mode_status = QLabel("当前模式：连续阅读")
        self.series_mode_status.setMinimumWidth(150)
        self.series_mode_status.setStyleSheet("color:#aeb8c6; padding:0 10px 0 4px; border:0;")
        self.statusBar().addWidget(self.series_mode_status, 0)
        self.status = QLabel("添加一个系列文件夹开始使用 ComicBox")
        self.statusBar().addWidget(self.status, 1)
        self.work_status = QLabel("● 就绪")
        self.work_status.setMinimumWidth(210)
        self.work_status.setStyleSheet("border:0; padding-left:8px;")
        self.work_status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.statusBar().addPermanentWidget(self.work_status)
        self.drop_batch_progress_widget = QWidget(self)
        batch_layout = QHBoxLayout(self.drop_batch_progress_widget)
        batch_layout.setContentsMargins(8, 0, 8, 0)
        batch_layout.setSpacing(7)
        self.drop_batch_progress_label = QLabel("后台任务")
        self.drop_batch_progress_label.setMinimumWidth(170)
        self.drop_batch_progress_label.setMaximumWidth(310)
        self.drop_batch_progress_label.setStyleSheet("border:0; color:#cbd5e1;")
        self.drop_batch_progress = QProgressBar()
        self.drop_batch_progress.setFixedSize(112, 12)
        self.drop_batch_progress.setTextVisible(False)
        self.drop_batch_progress.setStyleSheet(
            "QProgressBar { background:#343b46; border:0; border-radius:5px; }"
            "QProgressBar::chunk { background:#58a6ff; border-radius:5px; }"
        )
        batch_layout.addWidget(self.drop_batch_progress_label)
        batch_layout.addWidget(self.drop_batch_progress)
        self.statusBar().addPermanentWidget(self.drop_batch_progress_widget)
        self.drop_batch_progress_widget.setVisible(False)
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().setStyleSheet("QStatusBar::item { border: 0px; } QStatusBar { border: 0px; }")
        self.check_update_button = QPushButton("检查更新")
        self.check_update_button.setVisible(False)  # kept for updater integration; not inserted into status bar

        self.setStyleSheet("""
            QMainWindow, QWidget { background:#202329; color:#e8ebf0; }
            QToolBar { background:#292e36; spacing:6px; padding:5px; }
            QPushButton, QToolButton { background:#303640; border:1px solid #414a57; border-radius:7px; padding:7px 12px; color:#f2f4f8; }
            QPushButton:hover, QToolButton:hover { background:#3d4653; border-color:#687587; }
            QPushButton:pressed, QToolButton:pressed { background:#75400f; }
            #layoutCycleButton { min-width:40px; max-width:40px; min-height:40px; max-height:40px; padding:0; margin:0; background:transparent; border:0; border-radius:7px; font-weight:normal; }
            #layoutCycleButton:hover { background:#343a45; border:0; }
            QToolTip { color:#f2f4f8; background:#252b34; border:1px solid #596779; padding:5px 8px; border-radius:5px; }
            #homeHeaderWidget, #seriesHeaderWidget { background:#252b34; border:1px solid #3b4654; border-radius:12px; }
            #homeHeaderWidget QPushButton, #seriesHeaderWidget QPushButton, #homeHeaderWidget QToolButton, #seriesHeaderWidget QToolButton { min-height:20px; padding:8px 13px; font-weight:600; }
            #homeHeaderWidget QPushButton:hover, #seriesHeaderWidget QPushButton:hover, #homeHeaderWidget QToolButton:hover, #seriesHeaderWidget QToolButton:hover { background:#465365; border-color:#8292a7; }
            QLineEdit { background:#171c23; border:1px solid #4b5869; border-radius:8px; padding:9px 11px; min-height:18px; selection-background-color:#75400f; }
            QLineEdit:focus { border:1px solid #54aeea; background:#1b222b; }
            QListWidget { background:#171a1f; border:1px solid #343b45; border-radius:7px; padding:4px; }
            QScrollArea { background:transparent; }
            QScrollBar:vertical { background:#191d24; width:9px; margin:2px 1px 2px 1px; border:0; border-radius:4px; }
            QScrollBar::handle:vertical { background:#46505e; min-height:28px; border-radius:4px; }
            QScrollBar::handle:vertical:hover { background:#647184; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0px; border:0; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background:transparent; }
            QScrollBar:horizontal { height:0px; background:transparent; border:0; }
            QScrollBar::handle:horizontal { height:0px; }
            QMenu { background:#282d35; color:#f1f3f6; border:1px solid #444c58; padding:4px; }
            QMenu::item { min-height:22px; padding:7px 28px 7px 14px; margin:1px 2px; border-radius:4px; }
            QMenu::item:selected { background:#3d4653; }
        """)
        self.stack.setCurrentWidget(self.home_page)
        self.home_header_widget.setObjectName("homeHeaderWidget")
        self.series_header_widget.setObjectName("seriesHeaderWidget")
        # No separate global toolbar: Home and Series each place Refresh in
        # their own header. Reader remains a clean, dedicated reading surface.
        self._update_layout_cycle_buttons()

    def _create_settings_menu(self):
        menu = QMenu(self)
        add_series = menu.addAction("添加系列文件夹…")
        add_series.triggered.connect(self.open_folder_dialog)
        pack_images = menu.addAction("将图片文件夹打包成漫画…")
        pack_images.triggered.connect(self.pack_image_folder_as_comic)
        convert_cbx = menu.addAction("将 CBZ 转换为 CBX 原生格式…")
        convert_cbx.triggered.connect(self.convert_cbz_to_cbx_dialog)
        menu.addSeparator()
        browse_menu = menu.addMenu("漫画库目录模式")
        browse_a = browse_menu.addAction("模式 A：完整目录层级")
        browse_b = browse_menu.addAction("模式 B：纯漫画入口（只显示含漫画文件的文件夹）")
        browse_c = browse_menu.addAction("模式 C：手动选择入口目录")
        browse_a.triggered.connect(lambda: self._set_browse_mode("A"))
        browse_b.triggered.connect(lambda: self._set_browse_mode("B"))
        browse_c.triggered.connect(lambda: self._choose_manual_root())
        mode_menu = menu.addMenu("系列阅读模式")
        continuous = mode_menu.addAction("连续阅读（自动进入下一本）")
        independent = mode_menu.addAction("独立阅读（读完返回系列）")
        # Plain actions only: mode state is shown in the bottom-left status area.
        continuous.triggered.connect(lambda: self._set_series_mode("continuous"))
        independent.triggered.connect(lambda: self._set_series_mode("independent"))
        hidden = menu.addAction("隐藏列表…")
        hidden.triggered.connect(self._show_hidden_list)
        shortcuts = menu.addAction("快捷键设置…")
        shortcuts.triggered.connect(self._configure_shortcuts)
        menu.addSeparator()
        fit = menu.addAction("适应窗口")
        fit.triggered.connect(self.fit_page)
        fullscreen = menu.addAction("全屏 / 退出全屏")
        fullscreen.triggered.connect(self.toggle_fullscreen)
        menu.addSeparator()
        update = menu.addAction(f"检查更新    ·    v{VERSION}")
        update.triggered.connect(lambda: self.check_update_button.click())
        menu.addSeparator()
        initialize = menu.addAction("初始化数据（清空列表）…")
        initialize.triggered.connect(self._initialize_library)
        return menu

    def _series_mode_text(self, mode: str | None = None) -> str:
        current = mode or self.series_mode
        return "连续阅读 · 自动进入下一本" if current == "continuous" else "独立阅读 · 读完返回系列"

    def _update_series_mode_status(self):
        label = getattr(self, "series_mode_status", None)
        if label is not None:
            text = "连续阅读" if self.series_mode == "continuous" else "独立阅读"
            label.setText(f"当前模式：{text}")

    def _set_series_mode(self, mode: str):
        if mode not in {"continuous", "independent"}:
            return
        if not self.series_root:
            QMessageBox.information(self, "系列阅读模式", "请先进入一个系列。")
            return
        self.series_mode = mode
        self._series_record()["mode"] = mode
        self._save_library_data()
        self._update_series_mode_status()

    def _choose_series_cover_if_needed(self, folder: str):
        """Ask the user to choose among multiple cover*.image files in a series folder."""
        folder_path = Path(folder)
        try:
            candidates = [p for p in folder_path.iterdir()
                          if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
                          and re.fullmatch(r"cover(?:[_ -]?\d+)?", p.stem, re.IGNORECASE)]
        except OSError:
            return
        candidates.sort(key=lambda p: natural_key(p.name))
        if len(candidates) < 2:
            return
        record = self._series_record()
        signature = "|".join(f"{p.name}:{p.stat().st_size}:{p.stat().st_mtime_ns}" for p in candidates)
        if record.get("cover_candidates_signature") == signature and record.get("cover"):
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("选择系列封面")
        dialog.resize(620, 520)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel(f"检测到 {len(candidates)} 张封面，请选择系列封面："))
        cover_list = QListWidget()
        cover_list.setViewMode(QListWidget.ViewMode.IconMode)
        cover_list.setIconSize(QSize(110, 165))
        cover_list.setGridSize(QSize(132, 205))
        cover_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        cover_list.setMovement(QListWidget.Movement.Static)
        cover_list.setSpacing(8)
        for candidate in candidates:
            pixmap = QPixmap(str(candidate))
            if pixmap.isNull():
                continue
            item = QListWidgetItem(QIcon(pixmap), candidate.name)
            item.setData(Qt.ItemDataRole.UserRole, str(candidate))
            item.setToolTip(str(candidate))
            cover_list.addItem(item)
        if cover_list.count() == 0:
            return
        cover_list.setCurrentRow(0)
        layout.addWidget(cover_list, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted and cover_list.currentItem():
            record["cover"] = cover_list.currentItem().data(Qt.ItemDataRole.UserRole)
            record["cover_candidates_signature"] = signature
            self._save_library_data()

    def _recent_item_context_menu(self, list_widget: QListWidget, position):
        item = list_widget.itemAt(position)
        if item is None:
            return
        path = str(item.data(Qt.ItemDataRole.UserRole) or "")
        if not path:
            return
        menu = QMenu(self)
        open_action = menu.addAction("打开漫画")
        edit_metadata_action = menu.addAction("编辑漫画信息…") if Path(path).suffix.lower() == ".cbx" else None
        reveal_action = menu.addAction("打开所在文件夹")
        copy_action = menu.addAction("复制文件路径")
        menu.addSeparator()
        try:
            flags = self._catalog.get_flags(path)
        except Exception:
            flags = {"favorite": False, "read": False}
        is_favorite = flags["favorite"]
        favorite_action = menu.addAction("取消收藏" if is_favorite else "添加到收藏")
        is_read = flags["read"]
        read_action = menu.addAction("标记为未读" if is_read else "标记为已读")
        reload_action = menu.addAction("重新加载封面")
        menu.addSeparator()
        remove_action = menu.addAction("从最近添加中移除")
        chosen = menu.exec(list_widget.mapToGlobal(position))
        if chosen == open_action:
            self._start_reading(path)
        elif edit_metadata_action is not None and chosen == edit_metadata_action:
            self._edit_cbx_metadata(path)
        elif chosen == reveal_action:
            try:
                if sys.platform == "win32":
                    subprocess.Popen(["explorer.exe", "/select,", os.path.normpath(path)])
                else:
                    import webbrowser
                    webbrowser.open(Path(path).parent.as_uri())
            except Exception as exc:
                QMessageBox.warning(self, "无法打开文件夹", str(exc))
        elif chosen == copy_action:
            QApplication.clipboard().setText(path)
            self.status.setText("已复制文件路径")
        elif chosen == favorite_action:
            try:
                self._catalog.set_flags(path, favorite=not is_favorite)
            except Exception as exc:
                QMessageBox.warning(self, "收藏状态保存失败", str(exc))
        elif chosen == read_action:
            try:
                self._catalog.set_flags(path, read=not is_read)
            except Exception as exc:
                QMessageBox.warning(self, "阅读状态保存失败", str(exc))
        elif chosen == reload_action:
            self._invalidate_archive_cover(path)
            self._refresh_visible_cards()
        elif chosen == remove_action:
            for target in (self.recent_cbz_list, getattr(self, "series_recent_cbz_list", None)):
                if target is not None:
                    for row in range(target.count() - 1, -1, -1):
                        if target.item(row).data(Qt.ItemDataRole.UserRole) == path:
                            target.takeItem(row)
            self._recent = [value for value in self._recent if value != path]
            self._save_recent()

    def _invalidate_archive_cover(self, path: str):
        """Remove only this archive's generated thumbnail; never touch source archive."""
        try:
            st = os.stat(path)
            key = hashlib.sha256(f'{path}|{st.st_mtime_ns}|{st.st_size}'.encode('utf-8')).hexdigest()
            (self._cache_root / 'covers' / f'{key}.jpg').unlink(missing_ok=True)
        except OSError:
            pass

    def _refresh_visible_cards(self):
        if self.stack.currentWidget() == self.home_page and getattr(self, "_last_library_scan_result", None):
            self._library_scan_finished(self._library_scan_generation, self._last_library_scan_result)
        elif self.series_root:
            self._show_series_page()

    def _sync_library_sidebar_width(self, source: QSplitter, target: QSplitter, position: int):
        """Keep the Home and Series navigation columns at one user-resizable width."""
        width = max(150, int(position))
        self._ui_settings.setValue("layout/library_sidebar_width", width)
        target_total = max(target.width(), width + 1)
        target.setSizes([width, max(1, target_total - width)])
        # Keep legacy keys aligned so older builds do not restore divergent widths.
        self._ui_settings.setValue("layout/home_splitter_sizes", self.home_splitter.sizes())
        self._ui_settings.setValue("layout/series_splitter_sizes", self.series_page_splitter.sizes())

    def _toggle_sidebar(self):
        self._sidebar_collapsed = not self._sidebar_collapsed
        self.volume_sidebar.setVisible(not self._sidebar_collapsed)
        self.sidebar_toggle_button.setText("展开列表" if self._sidebar_collapsed else "收起列表")

    def _toggle_series_sidebar(self):
        self._series_sidebar_collapsed = not self._series_sidebar_collapsed
        self.series_sidebar.setVisible(not self._series_sidebar_collapsed)
        self.series_sidebar_hide_button.setToolTip("显示侧栏" if self._series_sidebar_collapsed else "隐藏侧栏")

    def _initialize_library(self):
        answer = QMessageBox.question(
            self, "初始化 ComicBox",
            "确定清空所有已登记的系列、最近记录和阅读进度吗？\n\n不会删除磁盘上的 CBZ、图片或原始文件。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._stop_animation()
        self._slideshow_timer.stop()
        # Invalidate any in-flight scan so its stale result cannot repopulate the UI/index.
        self._library_scan_generation += 1
        self._library_scan_running = False
        self._library_scan_worker = None
        self._recent = []
        self._directory_index = {}
        self._index_corrupt = False
        self._index_error = ""
        self._library_data = {
            "roots": [], "series": {}, "progress": {}, "favorites": [],
            "cbz_metadata": {}, "shortcuts": {}, "browse_mode": "A",
            "slideshow_interval": 5, "scanned_roots": [], "manual_root": None,
        }
        self.browse_mode = "A"
        self._slideshow_interval = 5
        self.series_root = None
        self.series_items = []
        self._navigation_history.clear()
        self._current_folder = None
        self.archive_path = None
        self.pages = []
        self.page_index = 0
        # Clear persisted index and recent-history files; never touch NAS source files.
        for path in (self._directory_index_path,
                     self._directory_index_path.with_suffix(".json.bak"),
                     self._directory_index_path.with_suffix(".tmp")):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        self._settings_path.write_text("", encoding="utf-8")
        self._save_library_data()
        self._build_navigation_shortcuts()
        self.reader_volume_list.clear()
        self.library_root_list.clear()
        self.recent_cbz_list.clear()
        if hasattr(self, "series_recent_cbz_list"):
            self.series_recent_cbz_list.clear()
        self._library_cards = {}
        self._clear_grid(self.home_grid)
        self.home_hint.setText("尚未选择漫画库目录；请添加目录以重新建立索引。")
        self.work_status.setText("● 等待目录")
        self._show_home()
        self.status.setText("已初始化：漫画库索引、系列、最近添加、收藏和阅读记录已清空")

    def _show_home(self):
        self._stop_animation()
        self._slideshow_timer.stop()
        self._navigation_history.clear()
        self._current_folder = None
        if self._is_fullscreen:
            self._leave_fullscreen()
        self.stack.setCurrentWidget(self.home_page)
        # Do not rescan NAS whenever returning home. The explicit Refresh button
        # and adding a library root are the only user-triggered full rescans.
        if not self._directory_index and not self._library_scan_running:
            self._refresh_recent()

    def _clear_grid(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    def _series_cover_pixmap(self, folder: str, size: QSize = QSize(150, 205)):
        series_data = self._library_data.get("series", {})
        key = series_path_key(folder)
        record = series_data.get(key, {})
        if not isinstance(record, dict) or not record:
            record = next((value for old_key, value in series_data.items()
                           if series_path_key(old_key) == key and isinstance(value, dict)), {})
        cover = record.get("cover") if isinstance(record, dict) else None
        if cover and Path(cover).is_file():
            pix = QPixmap(cover)
            if not pix.isNull():
                return pix.scaled(size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        # Also resolve a cover stored directly beside the series archives.
        # This synchronous path is important when rebuilding Home cards: the
        # card should not depend solely on a later worker signal to show it.
        try:
            folder_path = Path(folder)
            if folder_path.is_dir():
                folder_name = folder_path.name
                preferred_names = [
                    f"{folder_name}_cover", f"{folder_name}_封面",
                    "cover", "folder", "poster", "front",
                ]
                direct_images = [p for p in folder_path.iterdir()
                                 if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS]
                direct_images.sort(key=lambda p: (
                    next((i for i, name in enumerate(preferred_names)
                          if p.stem.casefold() == name.casefold()), 99),
                    natural_key(p.name)))
                for candidate in direct_images:
                    if any(candidate.stem.casefold() == name.casefold()
                           for name in preferred_names):
                        pix = QPixmap(str(candidate))
                        if not pix.isNull():
                            return pix.scaled(size, Qt.AspectRatioMode.KeepAspectRatio,
                                              Qt.TransformationMode.SmoothTransformation)
        except OSError:
            pass
        # Only use an archive located directly in this folder as the fallback.
        # Never borrow a random descendant comic's cover for a parent folder:
        # that made the library root display the first child's first volume.
        direct_cbz = self._direct_cbz(folder)
        return self._volume_cover_pixmap(str(direct_cbz[0]), size) if direct_cbz else QPixmap()

    def _volume_cover_pixmap(self, archive_path: str, size: QSize = QSize(150, 205)):
        try:
            with zipfile.ZipFile(archive_path, "r") as archive:
                names_in_archive = set(archive.namelist())
                if Path(archive_path).suffix.lower() == ".cbx" and "cover.jpg" in names_in_archive:
                    raw = archive.read("cover.jpg")
                    pix = QPixmap()
                    pix.loadFromData(raw)
                    if not pix.isNull():
                        return pix.scaled(size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                names = [n for n in archive.namelist() if not n.endswith("/") and not n.startswith("__MACOSX/") and Path(n).suffix.lower() in IMAGE_EXTENSIONS]
                if not names:
                    return QPixmap()
                names.sort(key=natural_key)
                preferred = [n for n in names if Path(n).stem.casefold() in {"cover", "folder", "front", "000", "001", "1"}]
                member = preferred[0] if preferred else names[0]
                raw = archive.read(member)
            pix = QPixmap()
            pix.loadFromData(raw)
            if pix.isNull():
                return QPixmap()
            return pix.scaled(size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        except Exception:
            return QPixmap()

    def _make_cover_card(self, title: str, cover: QPixmap, callback, subtitle: str = "", context_target: str | None = None, page_count: int | None = None, web_url: str = "", tags=None, series_name: str = "", archive_type: str = "", path_text: str = ""):

        card = QFrame()
        if context_target and Path(context_target).is_file():
            card._archive_path = os.path.normcase(os.path.abspath(context_target))
        else:
            card._archive_path = None
        list_mode = getattr(self, "_card_layout_mode", "2:3") == "list"
        card.setMinimumWidth(190)
        card.setMaximumWidth(16777215 if list_mode else 270)
        card.setMinimumHeight(112 if list_mode else 0)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        card.setStyleSheet("QFrame { background:#292e36; border:1px solid #39414c; border-radius:10px; } QFrame:hover { background:#343b46; border:1px solid #687587; }")
        layout = QHBoxLayout(card) if list_mode else QVBoxLayout(card)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10 if list_mode else 4)
        image = QLabel()
        ratio = getattr(self, "_card_cover_ratio", (2, 3))
        cover_width = 82 if list_mode else 150
        cover_height = round(cover_width * ratio[1] / ratio[0])
        image.setFixedSize(cover_width, cover_height)
        image.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        image.setStyleSheet("background:#191c21;border:0;border-radius:5px;")
        if not cover.isNull():
            image.setPixmap(cover.scaled(image.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            image.setText("ComicBox")
            image.setStyleSheet("background:#191c21;color:#858d99;border:0;border-radius:5px;")
        card._cover_label = image
        layout.addWidget(image, 0, Qt.AlignmentFlag.AlignVCenter if list_mode else Qt.AlignmentFlag.AlignHCenter)
        details = QVBoxLayout() if list_mode else layout
        if list_mode:
            layout.addLayout(details, 1)
        name = ElidedLabel(title)
        name.setWordWrap(False)
        name.setAlignment((Qt.AlignmentFlag.AlignLeft if list_mode else Qt.AlignmentFlag.AlignHCenter) | Qt.AlignmentFlag.AlignVCenter)
        name.setStyleSheet("font-size:13px;font-weight:700;border:0;background:transparent;color:#f5f7fa;")
        if not list_mode:
            # Keep the title row compact; the previous 38px fixed row created
            # an oversized visual gap before the series/page information.
            name.setFixedHeight(23)
        details.addWidget(name)
        info_parts = []
        if series_name:
            info_parts.append(series_name)
        if page_count is not None:
            info_parts.append(f"{int(page_count)} 页")
        if archive_type:
            info_parts.append(archive_type.upper())
        if info_parts:
            info = QLabel(" · ".join(info_parts))
            info.setWordWrap(True)
            info.setAlignment(Qt.AlignmentFlag.AlignLeft if list_mode else Qt.AlignmentFlag.AlignHCenter)
            info.setStyleSheet("font-size:11px;color:#aab2bf;border:0;background:transparent;")
            details.addWidget(info)
        tag_values = [str(tag).strip() for tag in (tags or []) if str(tag).strip()]
        if tag_values:
            tag_label = ElidedLabel("、".join(tag_values))
            tag_label.setWordWrap(False)
            tag_label.setFixedHeight(18)
            tag_label.setAlignment(Qt.AlignmentFlag.AlignLeft if list_mode else Qt.AlignmentFlag.AlignHCenter)
            tag_label.setStyleSheet("font-size:11px;color:#c2cad5;border:0;background:transparent;")
            details.addWidget(tag_label)
        if web_url and str(web_url).strip().startswith(("https://", "http://")):
            import html
            web_link = QLabel(
                f'<a href="{html.escape(str(web_url).strip(), quote=True)}" '
                'style="color:#58AAFF;text-decoration:underline;">打开作品网页 ↗</a>'
            )
            web_link.setOpenExternalLinks(True)
            web_link.setAlignment(Qt.AlignmentFlag.AlignLeft if list_mode else Qt.AlignmentFlag.AlignHCenter)
            # QLabel rich-text anchors use the palette link role; set both the
            # anchor itself and the widget palette so Qt styles cannot override it.
            web_link.setStyleSheet("QLabel{font-size:12px;font-weight:600;border:0;background:transparent;} QLabel a{color:#58AAFF;text-decoration:underline;}")
            link_palette = web_link.palette()
            link_palette.setColor(QPalette.ColorRole.Link, QColor("#58AAFF"))
            link_palette.setColor(QPalette.ColorRole.LinkVisited, QColor("#58AAFF"))
            web_link.setPalette(link_palette)
            web_link.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            details.addWidget(web_link)
        elif subtitle and not archive_type:
            sub = QLabel(subtitle)
            sub.setWordWrap(True)
            sub.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            sub.setStyleSheet("font-size:11px;color:#929ba8;border:0;background:transparent;")
            details.addWidget(sub)
        if path_text:
            path_label = ElidedLabel(f"📁 {path_text}")
            path_label.setFixedHeight(18)
            path_label.setAlignment(Qt.AlignmentFlag.AlignLeft if list_mode else Qt.AlignmentFlag.AlignHCenter)
            path_label.setStyleSheet("font-size:10px;color:#aab2bf;border:0;background:transparent;")
            path_label.setToolTip(str(path_text))
            details.addWidget(path_label)
        card.mousePressEvent = lambda event: callback() if event.button() == Qt.MouseButton.LeftButton else None
        if context_target:
            card.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            card.customContextMenuRequested.connect(
                lambda pos, target=context_target, widget=card: self._entry_context_menu(target, widget.mapToGlobal(pos))
            )
            for child in (image, name):
                child.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                child.customContextMenuRequested.connect(
                    lambda pos, target=context_target, widget=child: self._entry_context_menu(target, widget.mapToGlobal(pos))
                )
        return card

    def _entry_context_menu(self, target: str, global_pos):
        """Context actions for folders and comic archives."""
        path = Path(target).resolve()
        menu = QMenu(self)
        edit_metadata = None
        if path.is_file() and path.suffix.lower() == ".cbx":
            edit_metadata = menu.addAction("编辑漫画信息…")
            menu.addSeparator()
        folder = str(path if path.is_dir() else path.parent)
        search = menu.addAction("选择封面…")
        upload = menu.addAction("手动上传封面…")
        hide = menu.addAction("隐藏此漫画" if path.is_file() else "隐藏此入口")
        chosen = menu.exec(global_pos)
        if chosen == hide:
            self._hide_library_path(str(path))
        elif edit_metadata is not None and chosen == edit_metadata:
            self._edit_cbx_metadata(str(path))
        elif chosen == search:
            self._search_cover(folder)
        elif chosen == upload:
            self._upload_cover(folder)

    def _hide_library_path(self, target: str):
        """Hide a library entry/archive without deleting or moving source files."""
        path = str(Path(target).resolve())
        hidden = self._library_data.setdefault("hidden_paths", [])
        key = hidden_path_key(path)
        if not any(hidden_path_key(value) == key for value in hidden if value):
            hidden.append(path)
            self._library_data["recent_cbz"] = [value for value in self._library_data.get("recent_cbz", [])
                                             if not is_hidden_path(value, self._library_data.get("hidden_paths", []))]
        self._save_library_data()
        self._rebuild_recent_widgets_from_cache()
        self._render_cached_library()
        if self.series_root:
            self._show_series_page()
        self.status.setText("已隐藏索引项目；原始文件没有被删除")

    def _rebuild_recent_widgets_from_cache(self):
        """Refresh both recent-add sidebars using the local persisted snapshot."""
        paths = [value for value in self._library_data.get("recent_cbz", [])
                 if not is_hidden_path(value, self._library_data.get("hidden_paths", []))]
        self._library_data["recent_cbz"] = paths[:30]
        labels = self._library_data.get("recent_cbz_labels", {})
        for widget in (getattr(self, "recent_cbz_list", None),
                       getattr(self, "series_recent_cbz_list", None)):
            if widget is None:
                continue
            widget.clear()
            for path in paths[:30]:
                label = labels.get(path) if isinstance(labels, dict) else None
                if not label:
                    label = Path(path).name
                item = QListWidgetItem(str(label))
                item.setToolTip(path)
                item.setData(Qt.ItemDataRole.UserRole, path)
                widget.addItem(item)

    def _show_hidden_list(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("隐藏列表")
        dialog.resize(680, 460)
        layout = QVBoxLayout(dialog)
        hint = QLabel("这里的项目仅从漫画库隐藏，不会删除磁盘上的漫画或文件夹。")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        listing = QListWidget()
        hidden = list(self._library_data.get("hidden_paths", []))
        for value in hidden:
            item = QListWidgetItem(f"{Path(value).name}    —    {value}")
            item.setData(Qt.ItemDataRole.UserRole, value)
            item.setToolTip(value)
            listing.addItem(item)
        layout.addWidget(listing, 1)
        buttons = QHBoxLayout()
        restore = QPushButton("恢复选中")
        restore_all = QPushButton("全部恢复")
        close = QPushButton("关闭")
        buttons.addWidget(restore)
        buttons.addWidget(restore_all)
        buttons.addStretch(1)
        buttons.addWidget(close)
        layout.addLayout(buttons)
        def apply_restore(values):
            keys = {hidden_path_key(value) for value in values}
            self._library_data["hidden_paths"] = [value for value in self._library_data.get("hidden_paths", [])
                                                   if hidden_path_key(value) not in keys]
            self._save_library_data()
            self._rebuild_recent_widgets_from_cache()
            self._render_cached_library()
            if self.series_root:
                self._show_series_page()
            dialog.accept()
        restore.clicked.connect(lambda: apply_restore([item.data(Qt.ItemDataRole.UserRole)
                                                       for item in listing.selectedItems()]))
        restore_all.clicked.connect(lambda: apply_restore(hidden))
        close.clicked.connect(dialog.reject)
        dialog.exec()

    def _edit_cbx_metadata(self, archive_path: str):
        """Edit the user's CBX metadata schema and refresh the SQLite sidecar."""
        path = Path(archive_path)
        try:
            manifest, index = read_cbx(path)
        except Exception as exc:
            QMessageBox.warning(self, "CBX 元数据", f"无法读取 CBX：\n{exc}")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"编辑漫画信息 - {path.name}")
        dialog.resize(620, 720)
        dialog.setMinimumWidth(580)
        dialog.setStyleSheet("""
            QDialog { background:#20252d; }
            QLabel { color:#dce2ea; }
            QLineEdit, QComboBox, QDateEdit { background:#171c23; border:1px solid #465363; border-radius:6px; padding:7px 9px; min-height:20px; }
            QLineEdit:focus, QComboBox:focus, QDateEdit:focus { border:1px solid #55b8f2; }
            QPushButton { min-width:82px; padding:8px 14px; }
            QDialogButtonBox { button-layout:2; }
        """)
        form = QFormLayout(dialog)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(9)
        form.setContentsMargins(20, 18, 20, 18)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        fields = {}
        definitions = [
            ("title", "Title / 漫画名称", "text"),
            ("series", "Series / 系列名称", "text"),
            ("custom_name", "CustomName / 自定义名称", "text"),
            ("number", "Number / 卷号或章节号", "text"),
            ("summary", "Summary / 简介", "text"),
            ("writer", "Writer / 原作者或编剧", "text"),
            ("source", "Source / 来源", "text"),
            ("date", "Date / 日期（YYYY-MM-DD）", "text"),
            ("language_iso", "LanguageISO / 语言", "combo"),
            ("age_rating", "AgeRating / 年龄评级", "text"),
            ("black_and_white", "BlackAndWhite / 黑白", "combo_bool"),
            ("reading_direction", "Manga / 阅读方向", "combo_direction"),
            ("characters", "Characters / 角色（逗号分隔）", "list"),
            ("genres", "Genre / 类型（逗号分隔）", "list"),
            ("tags", "Tags / 标签（逗号分隔）", "list"),
            ("web", "Web / 作品网址", "text"),
        ]
        for key, label, kind in definitions:
            if key == "date":
                from PySide6.QtCore import QDate
                widget = QDateEdit(dialog)
                widget.setCalendarPopup(True)
                widget.setDisplayFormat("yyyy-MM-dd")
                parsed = QDate.fromString(str(manifest.get(key, "") or ""), "yyyy-MM-dd")
                widget.setDate(parsed if parsed.isValid() else QDate.currentDate())
            elif kind == "text":
                widget = QLineEdit(str(manifest.get(key, "") or ""))
            elif kind == "list":
                widget = QLineEdit(", ".join(manifest.get(key, []) or []))
            elif kind == "combo":
                widget = QComboBox(); widget.addItems(["", "zh", "ja", "en"])
                widget.setCurrentText(str(manifest.get(key, "") or ""))
            elif kind == "combo_bool":
                widget = QComboBox(); widget.addItem("未设置", "")
                widget.addItem("Yes", True); widget.addItem("No", False)
                value = manifest.get(key)
                widget.setCurrentIndex(1 if value is True else 2 if value is False else 0)
            else:
                widget = QComboBox(); widget.addItem("从右向左", "rtl"); widget.addItem("从左向右", "ltr")
                widget.setCurrentIndex(0 if manifest.get(key, "rtl") == "rtl" else 1)
            fields[key] = widget
            form.addRow(label, widget)
        form.addRow("Format / 图片格式", QLabel(", ".join(manifest.get("image_formats", []) or [])))
        form.addRow("PageCount / 图片页数", QLabel(str(len(index.get("pages", [])))))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = {}
        for key, widget in fields.items():
            if isinstance(widget, QDateEdit):
                value = widget.date().toString("yyyy-MM-dd")
            elif isinstance(widget, QLineEdit):
                value = widget.text().strip()
                if key in {"characters", "genres", "tags"}:
                    value = [part.strip() for part in value.split(",") if part.strip()]
            elif key in {"language_iso", "reading_direction"}:
                value = widget.currentData() if key == "reading_direction" else widget.currentText()
            else:
                value = widget.currentData()
            values[key] = value
        self.work_status.setText(f"● 正在后台保存元数据：{path.name}")
        worker = MetadataSaveWorker(
            str(path), values, index, str(self._library_data_path.parent / "comic_catalog.sqlite3")
        )
        worker.signals.finished.connect(self._metadata_save_finished)
        self._metadata_save_worker = worker
        self._pool.start(worker)

    @Slot(str, object, object, str)
    def _metadata_save_finished(self, path: str, updated, index, error: str):
        if error:
            self.work_status.setText("● 元数据保存失败")
            QMessageBox.critical(self, "保存失败", f"CBX 元数据未能安全保存：\n{error}\n\n请检查 NAS 连接和文件占用；原文件应保持不变。")
            return
        self.work_status.setText(f"● 元数据已保存：{Path(path).name}")
        self.status.setText(f"已更新 CBX 信息：{Path(path).name}")
        if self.series_root:
            self._show_series_page()
        else:
            self._refresh_recent()

    def _apply_library_search(self, text: str):
        query = text.strip().casefold()
        matching = set()
        if query:
            try:
                matching = {os.path.normcase(os.path.abspath(p)) for p in self._catalog.search_paths(query)}
            except Exception:
                matching = set()
        for folder, card in getattr(self, "_library_cards", {}).items():
            folder_key = os.path.normcase(os.path.abspath(folder))
            visible = not query or query in Path(folder).name.casefold() or any(
                path == folder_key or path.startswith(folder_key + os.sep) for path in matching
            )
            card.setVisible(visible)

    def _current_card_layout(self):
        if getattr(self, "_card_layout_mode", "cover") == "list":
            return "列表"
        return "封面 1:1" if getattr(self, "_card_cover_ratio", (2, 3)) == (1, 1) else "封面 2:3"

    def _update_layout_cycle_buttons(self):
        label = self._current_card_layout()
        mode = getattr(self, "_card_layout_mode", "cover")
        icon_name = "cover-list" if mode == "list" else (
            "cover-square" if getattr(self, "_card_cover_ratio", (2, 3)) == (1, 1) else "cover-portrait"
        )
        for name in ("card_layout_button", "series_layout_button"):
            button = getattr(self, name, None)
            if button is not None:
                button.setIcon(toolbar_icon(icon_name))
                button.setToolTip(f"当前：{label}；点击循环切换：1:1 → 2:3 → 列表")

    def _cycle_card_layout(self):
        current = "list" if getattr(self, "_card_layout_mode", "cover") == "list" else ("1:1" if self._card_cover_ratio == (1, 1) else "2:3")
        next_mode = {"1:1": "2:3", "2:3": "list", "list": "1:1"}[current]
        self._apply_card_layout(next_mode)

    def _apply_card_layout(self, value=None):
        if value is None:
            value = "1:1"
        if value in (0, 1, 2):
            value = ("1:1", "2:3", "list")[int(value)]
        if value == "list":
            self._card_layout_mode = "list"
        else:
            self._card_layout_mode = "cover"
            self._card_cover_ratio = (1, 1) if value == "1:1" else (2, 3)
        self._library_data["card_layout"] = value
        self._save_library_data()
        self._update_layout_cycle_buttons()
        # Rebuild widgets only from the last successful in-memory index; no NAS walk.
        if self.stack.currentWidget() == self.home_page:
            cached = getattr(self, "_last_library_scan_result", None)
            if cached:
                self._library_scan_finished(self._library_scan_generation, cached)
        elif self.series_root:
            self._show_series_page()

    def _apply_library_search(self, text: str):
        query = text.strip().casefold()
        matching = set()
        if query:
            try:
                matching = {os.path.normcase(os.path.abspath(p)) for p in self._catalog.search_paths(query)}
            except Exception:
                matching = set()
        for folder, card in getattr(self, "_library_cards", {}).items():
            folder_key = os.path.normcase(os.path.abspath(folder))
            visible = not query or query in Path(folder).name.casefold() or any(
                path == folder_key or path.startswith(folder_key + os.sep) for path in matching
            )
            card.setVisible(visible)
        if self.series_root:
            for index in range(self.volume_grid.count()):
                widget = self.volume_grid.itemAt(index).widget()
                if widget is not None:
                    title = " ".join(child.text() for child in widget.findChildren(QLabel))
                    archive_path = getattr(widget, "_archive_path", None)
                    widget.setVisible(not query or query in title.casefold() or (archive_path in matching if archive_path else False))

    def _edit_author(self, target: str | None = None):
        folder = str(Path(target or self.series_root or "").resolve()) if (target or self.series_root) else None
        if not folder:
            QMessageBox.information(self, "作者信息", "请先选择一个系列或漫画入口。")
            return
        is_cbz = Path(folder).is_file() and is_comic_archive(folder)
        bucket = "cbz_metadata" if is_cbz else "series"
        record = self._library_data.setdefault(bucket, {}).setdefault(folder, {})
        author, accepted = QInputDialog.getText(self, "作者信息", "作者 / 漫画家：", text=str(record.get("author", "")))
        if not accepted:
            return
        record["author"] = author.strip()
        self._save_library_data()
        if self.series_root == folder:
            self._show_series_page()
        if not is_cbz:
            self._refresh_recent()

    def _configure_standalone_reader(self):
        """A minimal archive/image Reader launched by Windows Explorer or the main app."""
        self.setWindowTitle(f"ComicBox Reader - {Path(self._standalone_path).name}")
        # The standalone reader is intentionally isolated from library controls.
        # No library Refresh button is created on the Reader page.
        self.home_page.hide()
        self.series_page.hide()
        self.reader_home_button.hide()
        self.sidebar_toggle_button.hide()
        self.reader_settings_button.hide()
        self.reader_title_label.setText(Path(self._standalone_path).stem)
        self.reader_header.setStyleSheet("background:#202329;")
        self._update_slideshow_button()
        self.statusBar().hide()
        self.reader_splitter.setCollapsible(0, True)
        self.reader_splitter.setStretchFactor(1, 1)
        self._sidebar_collapsed = False
        self.reader_shelf_title.setText("同目录漫画")
        self.reader_splitter.setSizes([220, max(1, self.width() - 220)])
        QTimer.singleShot(0, self._refresh_reader_shelf)
        self.stack.setCurrentWidget(self.reader_page)
        # Arrow keys must work even when the thumbnail strip or shelf list has focus.
        for widget in [self.reader_page, *self.reader_page.findChildren(QWidget)]:
            widget.installEventFilter(self)
        self.page_label.setText("正在快速打开漫画…")
        # Quick-reader shortcuts are intentionally local to this isolated mode.
        quick_shortcuts = ((Qt.Key.Key_Space, self._toggle_slideshow),
                           (Qt.Key.Key_Left, self.previous_page),
                           (Qt.Key.Key_Right, self.next_page),
                           (Qt.Key.Key_F11, self.toggle_fullscreen))
        for key, callback in quick_shortcuts:
            action = QAction(self)
            action.setShortcut(QKeySequence(key))
            action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
            action.triggered.connect(callback)
            self.addAction(action)
        shelf_toggle = QAction("显示 / 隐藏漫画列表", self)
        shelf_toggle.setShortcut(QKeySequence("Ctrl+D"))
        shelf_toggle.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        shelf_toggle.triggered.connect(self._toggle_reader_shelf)
        self.addAction(shelf_toggle)
        # Up/Down are handled by eventFilter on Reader child widgets below.
        QTimer.singleShot(0, self._open_standalone_source)

    def _open_standalone_source(self):
        """Open an archive or a standalone supported image in this Reader window."""
        if not self._standalone_path:
            return
        source = Path(self._standalone_path)
        if source.suffix.lower() in IMAGE_EXTENSIONS and source.is_file() and not is_comic_archive(source):
            self._load_pages(str(source), [str(source)])
            self._refresh_reader_shelf()
        else:
            self._open_cbz_async(str(source))

    def _direct_cbz(self, folder: str | Path) -> list[Path]:
        path = Path(folder)
        try:
            return sorted((p.resolve() for p in path.iterdir()
                           if p.is_file() and is_comic_archive(p)),
                          key=lambda p: natural_key(p.name))
        except OSError:
            return []

    def _has_comics_recursive(self, folder: str | Path) -> bool:
        path = Path(folder)
        if self._direct_cbz(path):
            return True
        try:
            children = sorted((p for p in path.iterdir() if p.is_dir() and not p.name.startswith(".")),
                              key=lambda p: natural_key(p.name))
        except OSError:
            return False
        return any(self._has_comics_recursive(child) for child in children)

    def _scan_series_directories(self, root: str) -> list[Path]:
        """Find every directory that directly contains CBZ files (mode B)."""
        root_path = Path(root).resolve()
        found: list[Path] = []
        if not root_path.is_dir():
            return found
        for current, dirs, files in os.walk(root_path):
            dirs[:] = sorted([d for d in dirs if not d.startswith(".")], key=natural_key)
            if any(Path(name).suffix.lower() in {".cbz", ".cbx"} for name in files):
                found.append(Path(current).resolve())
        return found

    def _startup_library_load(self):
        """Load the persisted library snapshot without touching NAS on normal startup.

        A full directory walk is deliberately limited to first-time library setup and
        explicit user refresh/add-root actions. This keeps startup fast and avoids
        repeatedly waking a NAS just to redraw an already indexed library.
        """
        if self._standalone_mode:
            return
        if self._index_corrupt:
            self.home_hint.setText("本地索引损坏，旧索引文件已保留；请点击刷新并确认重新扫描。")
            self.work_status.setText("● 索引异常")
            return
        if self._directory_index:
            self._render_cached_library()
            self.work_status.setText("● 已加载本地索引 · 启动时未扫描 NAS")
            return
        self._refresh_recent()

    def _render_cached_library(self):
        roots = [os.path.normpath(os.path.abspath(v)) for v in self._library_data.get("roots", [])]
        if self.browse_mode == "C":
            manual = self._library_data.get("manual_root")
            roots = [os.path.normpath(os.path.abspath(manual))] if manual else []
        entries = {}
        for root in roots:
            key = next((k for k in self._directory_index if os.path.normcase(k) == os.path.normcase(root)), None)
            if not key:
                continue
            item = self._directory_index[key]
            if self.browse_mode == "B":
                for folder, record in self._directory_index.items():
                    if (folder == key or folder.startswith(key + os.sep)) and record.get("own_files"):
                        entries[folder] = {"folder": folder, "own_files": record.get("own_files", []), "child_count": 0}
            elif self.browse_mode == "C":
                entries.update(manual_mode_entries(key, self._directory_index))
            elif item.get("has_comics"):
                entries[key] = {"folder": key, "own_files": item.get("own_files", []), "child_count": item.get("child_count", 0)}
        entries = filter_hidden_entries(entries, self._library_data.get("hidden_paths", []))
        total = 0
        for folder, record in self._directory_index.items():
            if not any(folder == root or folder.startswith(root + os.sep) for root in roots):
                continue
            total += len(record.get("own_files", []))
        # Recent ordering is persisted after a successful scan. Do not stat NAS files
        # here: cached startup must remain an offline/local-index operation.
        recent_paths = self._library_data.get("recent_cbz", [])
        if not isinstance(recent_paths, list):
            recent_paths = []
        known_paths = {
            os.path.normcase(os.path.abspath(path))
            for record in self._directory_index.values()
            for path in record.get("own_files", [])
        }
        recent_paths = [path for path in recent_paths
                        if os.path.normcase(os.path.abspath(path)) in known_paths
                        and not is_hidden_path(path, self._library_data.get("hidden_paths", []))]
        if not recent_paths:
            # Backward compatibility with older indexes: stable path ordering is
            # preferable to touching every NAS file during startup.
            recent_paths = sorted(
                (path for record in self._directory_index.values()
                 for path in record.get("own_files", [])),
                key=lambda value: natural_key(Path(value).name), reverse=True
            )[:30]
        result = {"roots": roots, "entries": entries, "total_cbz": total,
                  "recent_cbz": recent_paths[:30],
                  "recent_cbz_labels": self._library_data.get("recent_cbz_labels", {}),
                  "directory_index": self._directory_index, "cached": True}
        self._library_scan_finished(self._library_scan_generation, result)
        self.work_status.setText("● 已加载本地索引，正在检查变化…")

    def _refresh_recent(self):
        if self._standalone_mode:
            return
        # Explicit refresh is the user's consent to rebuild a damaged/missing index.
        self._index_corrupt = False
        roots = []
        for value in self._library_data.get("roots", []):
            path = os.path.normpath(os.path.abspath(value))
            if path not in roots:
                roots.append(path)
        if not roots:
            for value in self._recent:
                path = os.path.normpath(os.path.abspath(value))
                if path not in roots and not is_comic_archive(path):
                    roots.append(path)
            if roots:
                self._library_data["roots"] = roots
                self._save_library_data()
        if self.browse_mode == "C":
            manual = self._library_data.get("manual_root")
            roots = [os.path.normpath(os.path.abspath(manual))] if manual else []
        if not roots:
            self._clear_grid(self.home_grid)
            self._library_cards = {}
            self.recent_cbz_list.clear()
            if hasattr(self, "series_recent_cbz_list"):
                self.series_recent_cbz_list.clear()
            self.home_hint.setText("尚未选择漫画库目录；请添加目录以建立索引。")
            self.work_status.setText("● 等待目录")
            return
        if not self._directory_index:
            self._clear_grid(self.home_grid)
        self.home_hint.setText("正在后台比较漫画目录…")
        self.work_status.setText("● 正在扫描漫画库…")
        self.library_path_label.setText("漫画库目录")
        self.library_root_list.clear()
        for root in roots:
            item = QListWidgetItem(Path(root).name or root)
            item.setToolTip(root)
            item.setData(Qt.ItemDataRole.UserRole, root)
            self.library_root_list.addItem(item)
        if self._library_scan_running:
            # Let the current worker finish; a new generation will be scheduled after it.
            self._library_scan_generation += 1
            return
        self._start_library_scan(roots)

    def _start_library_scan(self, roots: list[str]):
        self._library_scan_generation += 1
        generation = self._library_scan_generation
        self._library_scan_running = True
        worker = LibraryScanWorker(
            generation, roots, self.browse_mode,
            self._library_data.get("series", {}), str(self._cache_root), self._directory_index,
            str(self._library_data_path.parent / "comic_catalog.sqlite3"),
        )
        worker.signals.scanned.connect(self._library_scan_finished)
        worker.signals.cover_ready.connect(self._library_cover_ready)
        worker.signals.progress.connect(self._library_scan_progress)
        worker.signals.finished.connect(self._library_scan_done)
        self._library_scan_worker = worker
        self._pool.start(worker)

    @Slot(int, int, int, str)
    def _library_scan_progress(self, generation: int, scanned_dirs: int, found_cbz: int, current_path: str):
        if generation != self._library_scan_generation:
            return
        short_path = current_path if len(current_path) < 70 else "…" + current_path[-67:]
        self.work_status.setText(f"● 扫描中：{scanned_dirs} 个目录 · {found_cbz} 本 CBZ")
        if self._scan_dialog is not None:
            self._scan_dialog_label.setText(f"正在扫描：{short_path}\n已检查 {scanned_dirs} 个目录，发现 {found_cbz} 本 CBZ")
            self._scan_dialog_bar.setRange(0, 0)

    @Slot(int)
    def _library_scan_done(self, generation: int):
        if generation == self._library_scan_generation:
            self._library_scan_running = False
            self._library_scan_worker = None
            if not getattr(self, "_library_scan_failed", False):
                self.work_status.setText("● 就绪")
            self._library_scan_failed = False
            if self._scan_dialog is not None:
                self._scan_dialog.accept()
                self._scan_dialog = None

    @Slot(int, str, object)
    def _library_cover_ready(self, generation: int, folder: str, raw: object):
        if generation != self._library_scan_generation:
            return
        card = self._library_cards.get(folder)
        if card is None:
            card = next((value for key, value in self._library_cards.items()
                         if series_path_key(key) == series_path_key(folder)), None)
        if card is None or not raw:
            return
        image = QImage()
        if image.loadFromData(raw):
            pixmap = QPixmap.fromImage(image).scaled(card._cover_label.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            card._cover_label.setPixmap(pixmap)
            card._cover_label.setText("")

    @Slot(int, object)
    def _library_scan_finished(self, generation: int, result: object):
        if generation != self._library_scan_generation:
            self._library_scan_running = False
            self._library_scan_worker = None
            # A refresh/settings change arrived while scanning; start with current settings.
            roots = []
            for value in self._library_data.get("roots", []):
                path = os.path.normpath(os.path.abspath(value))
                if path not in roots:
                    roots.append(path)
            if self.browse_mode == "C":
                manual = self._library_data.get("manual_root")
                roots = [os.path.normpath(os.path.abspath(manual))] if manual else []
            if roots:
                self._start_library_scan(roots)
            else:
                self._library_scan_running = False
                self._library_scan_worker = None
            return
        if not isinstance(result, dict) or result.get("error"):
            self._library_scan_failed = True
            self.home_hint.setText("漫画库检查失败，继续使用上次成功的索引：" + str(result.get("error", "未知错误")))
            self.work_status.setText("● 扫描失败")
            if self._scan_dialog is not None:
                self._scan_dialog_label.setText("扫描失败：" + str(result.get("error", "未知错误")))
                self._scan_dialog_bar.setRange(0, 1)
                self._scan_dialog_bar.setValue(0)
            return
        entries = filter_hidden_entries(result.get("entries", {}), self._library_data.get("hidden_paths", []))
        total_cbz = int(result.get("total_cbz", 0))
        scanned_index = result.get("directory_index", {})
        if isinstance(scanned_index, dict):
            self._directory_index = scanned_index
            try:
                self._directory_index_path.parent.mkdir(parents=True, exist_ok=True)
                temp_index = self._directory_index_path.with_suffix(".tmp")
                temp_index.write_text(json.dumps(scanned_index, ensure_ascii=False), encoding="utf-8")
                if self._directory_index_path.exists():
                    backup = self._directory_index_path.with_suffix(".json.bak")
                    backup.write_bytes(self._directory_index_path.read_bytes())
                temp_index.replace(self._directory_index_path)
            except OSError:
                pass
        self.recent_cbz_list.clear()
        if hasattr(self, "series_recent_cbz_list"):
            self.series_recent_cbz_list.clear()
        # Persist recent ordering alongside the directory snapshot so next launch
        # can render the sidebar without stat/open calls against the NAS.
        self._library_data["recent_cbz"] = list(result.get("recent_cbz", []))[:30]
        recent_labels = result.get("recent_cbz_labels", {})
        if not isinstance(recent_labels, dict):
            recent_labels = {}
        self._library_data["recent_cbz_labels"] = {
            path: label for path in self._library_data["recent_cbz"]
            if (label := recent_label_for_path(recent_labels, path))
        }
        visible_recent = [path for path in result.get("recent_cbz", [])
                          if not is_hidden_path(path, self._library_data.get("hidden_paths", []))]
        self._library_data["recent_cbz"] = visible_recent[:30]
        for path in visible_recent:
            for target_list in (self.recent_cbz_list, getattr(self, "series_recent_cbz_list", None)):
                if target_list is None:
                    continue
                label = (recent_label_for_path(recent_labels, path) or Path(path).stem
                         if Path(path).suffix.lower() == ".cbx" else Path(path).name)
                item = QListWidgetItem(str(label))
                item.setToolTip(path)
                item.setData(Qt.ItemDataRole.UserRole, path)
                target_list.addItem(item)
        scanned_roots = self._library_data.setdefault("scanned_roots", [])
        for root in result.get("roots", []):
            if root not in scanned_roots:
                scanned_roots.append(root)
        self._save_library_data()
        if result.get("cached"):
            self.work_status.setText(f"● 已加载本地索引：{total_cbz} 本漫画 · 未访问 NAS")
        else:
            self.work_status.setText(f"● 扫描完成：{total_cbz} 本漫画")
        folders = sorted(entries.values(), key=lambda item: (natural_key(Path(item['folder']).name), natural_key(item['folder'])))
        # Critical: remove every old card/layout item before reconstructing from the cached index.
        self._clear_grid(self.home_grid)
        self._library_cards = {}
        self.home_hint.setText(f"{len(folders)} 个系列 · {total_cbz} 本漫画")
        if not folders:
            self.home_hint.setText("没有找到漫画 · 添加一个漫画目录，自动扫描其中的 CBZ / CBX")
            return
        columns = 1 if getattr(self, "_card_layout_mode", "cover") == "list" else max(1, min(6, max(1, self.home_scroll.viewport().width()) // 230))
        for index, item in enumerate(folders):
            folder = item['folder']
            own_files = item.get('own_files', [])
            author = self._library_data.get("series", {}).get(str(Path(folder).resolve()), {}).get("author", "")
            author_line = f"\n作者：{author}" if author else ""
            if self.browse_mode == "B":
                subtitle = f"{len(own_files)} 本漫画{author_line}"
            else:
                subtitle = f"{len(own_files)} 本漫画 · {item.get('child_count', 0)} 个系列{author_line}"
            card_cover = self._series_cover_pixmap(folder)
            card = self._make_cover_card(Path(folder).name, card_cover,
                                         lambda f=folder: self.open_folder(f), subtitle,
                                         context_target=folder, path_text=folder)
            self._library_cards[folder] = card
            self.home_grid.addWidget(card, index // columns, index % columns)
        self.home_grid.setRowStretch((len(folders) + columns - 1) // columns, 1)
        self._last_library_scan_result = result
        if hasattr(self, "library_search_edit"):
            self._apply_library_search(self.library_search_edit.text())

    @staticmethod
    def _comic_volume_sort_key(path: str):
        """Sort volumes by CBX metadata number first, then filename volume/chapter."""
        name = Path(path).stem
        metadata_number = ""
        if Path(path).suffix.lower() == ".cbx":
            try:
                manifest, _ = read_cbx(path)
                metadata_number = str(manifest.get("number") or "").strip()
            except Exception:
                pass

        def numeric_value(value):
            match = re.search(r"\d+(?:\.\d+)?", str(value or "").strip())
            if not match:
                return None
            try:
                return float(match.group(0))
            except ValueError:
                return None

        number = numeric_value(metadata_number)
        if number is not None:
            return (0, number, natural_key(name))
        patterns = (
            r"(?i)\b(?:volume|vol\.?|v)\s*[-_#]?\s*(\d+(?:\.\d+)?)",
            r"(?i)\b(?:chapter|chap\.?|ch\.?)\s*[-_#]?\s*(\d+(?:\.\d+)?)",
            r"第\s*(\d+(?:\.\d+)?)\s*(?:卷|话|話|章)?",
            r"(\d+(?:\.\d+)?)\s*(?:卷|话|話|章)",
        )
        for pattern in patterns:
            match = re.search(pattern, name)
            if match:
                try:
                    return (0, float(match.group(1)), natural_key(name))
                except ValueError:
                    pass
        return (1, 0.0, natural_key(name))

    def _show_series_page(self):
        if not self.series_root:
            return
        author = self._series_record().get("author", "")
        self.series_title_label.setText(Path(self.series_root).name + (f"  ·  作者：{author}" if author else ""))
        self._clear_grid(self.volume_grid)
        files = [p for p in self.series_items if is_comic_archive(p)
                 and not is_hidden_path(p, self._library_data.get("hidden_paths", []))]
        files.sort(key=self._comic_volume_sort_key)
        self.series_cbz_list.clear()
        for path in files:
            entry = QListWidgetItem(Path(path).stem)
            entry.setToolTip(path)
            entry.setData(Qt.ItemDataRole.UserRole, path)
            self.series_cbz_list.addItem(entry)
        self.series_sidebar.setVisible(not self._series_sidebar_collapsed)
        self.series_sidebar_hide_button.setToolTip("显示侧栏" if self._series_sidebar_collapsed else "隐藏侧栏")
        columns = 1 if getattr(self, "_card_layout_mode", "cover") == "list" else max(1, min(7, max(1, self.volume_scroll.viewport().width()) // 230))
        slot = 0
        for path in files:
            title = Path(path).stem
            cover = self._volume_cover_pixmap(path)
            cbz_author = self._library_data.get("cbz_metadata", {}).get(path, {}).get("author", "")
            archive_type = Path(path).suffix[1:].upper()
            subtitle = f"{archive_type} · 作者：{cbz_author}" if cbz_author else archive_type
            page_count = None
            web_url = ""
            tags = []
            series_name = ""
            if Path(path).suffix.lower() == ".cbx":
                try:
                    cached = self._catalog.get(path)
                    manifest = cached.get("metadata", {}) if cached else None
                    if not manifest:
                        manifest, _ = read_cbx(path)
                        self._catalog.upsert(path, manifest)
                    page_count = int(manifest.get("page_count", 0) or 0)
                    web_url = str(manifest.get("web", "") or "")
                    tags = manifest.get("tags", []) or []
                    series_name = str(manifest.get("series", "") or "")
                    title = manifest.get("display_name") or title
                except Exception:
                    pass
            card = self._make_cover_card(title, cover, lambda p=path: self._start_reading(p), subtitle, context_target=path, page_count=page_count, web_url=web_url, tags=tags, series_name=series_name, archive_type=archive_type)
            self.volume_grid.addWidget(card, slot // columns, slot % columns)
            slot += 1
        if self.browse_mode in {"A", "C"}:
            indexed = self._directory_index.get(str(Path(self.series_root)), {})
            child_dirs = [Path(child) for child in indexed.get("children", [])
                          if self._directory_index.get(child, {}).get("has_comics", False)
                          and not is_hidden_path(child, self._library_data.get("hidden_paths", []))]
            child_dirs.sort(key=lambda p: natural_key(p.name))
            for child in child_dirs:
                child_data = self._directory_index.get(str(child), {})
                child_files = [value for value in child_data.get("own_files", [])
                               if not is_hidden_path(value, self._library_data.get("hidden_paths", []))]
                subtitle = f"{len(child_files)} 本漫画 · {child_data.get('child_count', 0)} 个系列"
                child_cover = self._series_cover_pixmap(str(child))
                card = self._make_cover_card(child.name, child_cover,
                                             lambda f=str(child): self.open_folder(f), subtitle, context_target=str(child))
                self.volume_grid.addWidget(card, slot // columns, slot % columns)
                slot += 1
        self.volume_grid.setRowStretch((slot + columns - 1) // columns, 1)
        self.stack.setCurrentWidget(self.series_page)

    def _launch_reader_process(self, path: str) -> bool:
        """Launch a separate Reader window for an archive or supported image file."""
        target = str(Path(path).resolve())
        target_path = Path(target)
        supported_source = is_comic_archive(target) or target_path.suffix.lower() in IMAGE_EXTENSIONS
        if not target_path.is_file() or not supported_source:
            QMessageBox.warning(self, "无法打开漫画", "找不到支持的 CBX、CBZ 或图片文件。")
            return False
        try:
            # Reader determines its shelf from the opened file's parent folder.
            # Passing a library root would incorrectly expand the shelf to the whole library.
            extra_args = []
            if getattr(sys, "frozen", False):
                app_dir = Path(sys.executable).parent
                # Reader is packaged as onedir to avoid PyInstaller onefile extraction on every launch.
                reader_exe = app_dir / "ComicBoxReader" / "ComicBoxReader.exe"
                if not reader_exe.is_file():
                    # Backward compatibility with older onefile installations.
                    reader_exe = app_dir / "ComicBoxReader.exe"
                if not reader_exe.is_file():
                    raise FileNotFoundError(f"找不到独立阅读器：{reader_exe}")
                subprocess.Popen([str(reader_exe), target, *extra_args], cwd=str(reader_exe.parent), close_fds=True)
            else:
                project_root = Path(__file__).resolve().parent.parent
                reader_entry = project_root / "reader_run.py"
                subprocess.Popen([sys.executable, str(reader_entry), target, *extra_args], cwd=str(project_root), close_fds=True)
            self._recent = [target] + [item for item in self._recent if item != target]
            self._save_recent()
            self.status.setText(f"已在独立阅读器中打开：{Path(target).name}")
            return True
        except Exception as exc:
            QMessageBox.critical(self, "启动独立阅读器失败", f"无法启动 ComicBox Reader。\n{exc}")
            return False

    def _start_reading(self, path: str):
        if self._standalone_mode:
            self.open_cbz(path)
        else:
            self._launch_reader_process(path)

    def _reader_shelf_candidates(self) -> list[str]:
        """Return only CBX/CBZ files beside the currently opened source.

        The library root is intentionally not used here: a library can contain
        many unrelated folders, while the Reader shelf is a local reading queue.
        """
        current_value = self.archive_path or self._standalone_path or ""
        if not current_value:
            return []
        current = Path(current_value).resolve()
        folder = current if current.is_dir() else current.parent
        if not folder.is_dir():
            return []
        candidates = [str(path.resolve()) for path in self._direct_cbz(folder)]
        unique = {os.path.normcase(os.path.abspath(value)): value for value in candidates}
        return sorted(unique.values(), key=lambda value: natural_key(str(Path(value).name)))

    def _reader_shelf_label(self, path: str) -> str:
        """Return the metadata-oriented label used beside each shelf cover."""
        source = Path(path)
        if source.suffix.lower() == ".cbx":
            try:
                manifest, _ = read_cbx(source)
                return recent_display_name(manifest, source)
            except Exception:
                pass
        metadata = self._library_data.get("cbz_metadata", {}).get(str(source), {})
        if isinstance(metadata, dict):
            parts = []
            for key in ("title", "custom_name", "number"):
                value = str(metadata.get(key, "") or "").strip()
                if value and value.casefold() not in {part.casefold() for part in parts}:
                    parts.append(value)
            if parts:
                return "_".join(parts)
        return source.stem

    def _make_reader_shelf_item(self, path: str, label: str, cover: QPixmap):
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, path)
        item.setToolTip(f"{label}\n{path}")
        item.setSizeHint(QSize(170, 214))
        card = ReaderShelfCard(cover, label)
        self.reader_volume_list.addItem(item)
        self.reader_volume_list.setItemWidget(item, card)
        return item

    def _reader_shelf_current_changed(self, current, previous=None):
        for item in (previous, current):
            if item is None:
                continue
            widget = self.reader_volume_list.itemWidget(item)
            if widget is not None and hasattr(widget, "set_selected"):
                widget.set_selected(item is current)


    def _refresh_reader_shelf(self):
        if not hasattr(self, "reader_volume_list"):
            return
        self._reader_shelf_paths = self._reader_shelf_candidates()
        self.reader_volume_list.blockSignals(True)
        self.reader_volume_list.clear()
        current = os.path.normcase(os.path.abspath(self.archive_path or self._standalone_path or ""))
        for path in self._reader_shelf_paths:
            label = self._reader_shelf_label(path)
            cover = self._volume_cover_pixmap(path, QSize(120, 180))
            item = self._make_reader_shelf_item(path, label, cover)
            if os.path.normcase(os.path.abspath(path)) == current:
                self.reader_volume_list.setCurrentItem(item)
                card = self.reader_volume_list.itemWidget(item)
                if card is not None:
                    card.set_selected(True)
                self.reader_volume_list.scrollToItem(item)
        self.reader_volume_list.blockSignals(False)

    def _reader_shelf_step(self, delta: int):
        if self.stack.currentWidget() != self.reader_page:
            return
        paths = self._reader_shelf_paths
        if not paths:
            return
        current = os.path.normcase(os.path.abspath(self.archive_path or ""))
        index = next((i for i, value in enumerate(paths)
                      if os.path.normcase(os.path.abspath(value)) == current), -1)
        target_index = max(0, min(len(paths) - 1, (index if index >= 0 else 0) + delta))
        if target_index != index:
            self.open_cbz(paths[target_index])

    def _toggle_reader_shelf(self):
        self._sidebar_collapsed = not self._sidebar_collapsed
        self.volume_sidebar.setVisible(not self._sidebar_collapsed)
        if self._sidebar_collapsed:
            self.reader_splitter.setSizes([0, max(1, self.reader_splitter.width())])
        else:
            self.reader_splitter.setSizes([220, max(1, self.reader_splitter.width() - 220)])

    def _reader_volume_clicked(self, item):
        path = item.data(Qt.ItemDataRole.UserRole)
        if path and Path(path).is_file():
            self._start_reading(path)

    def _update_reader_volume_list(self):
        self.reader_volume_list.blockSignals(True)
        self.reader_volume_list.clear()
        current = str(Path(self.archive_path).resolve()) if self.archive_path and is_comic_archive(self.archive_path) else None
        for path in self.series_items:
            if Path(path).is_file() and is_comic_archive(path):
                label = self._reader_shelf_label(path)
                cover = self._volume_cover_pixmap(path, QSize(120, 180))
                item = self._make_reader_shelf_item(path, label, cover)
                if current and str(Path(path).resolve()) == current:
                    self.reader_volume_list.setCurrentItem(item)
                    card = self.reader_volume_list.itemWidget(item)
                    if card is not None:
                        card.set_selected(True)
        self.reader_volume_list.blockSignals(False)

    def _save_series_order(self, *_):
        if not self.series_root:
            return
        order = []
        for index in range(self.reader_volume_list.count()):
            path = self.reader_volume_list.item(index).data(Qt.ItemDataRole.UserRole)
            if path and Path(path).is_file() and is_comic_archive(path):
                order.append(path)
        if order:
            self.series_items = order
            self._series_record()["order"] = order
            self._save_library_data()
            self._show_series_page()

    def _set_browse_mode(self, mode: str):
        if mode not in {"A", "B", "C"}:
            return
        self.browse_mode = mode
        self._library_data["browse_mode"] = mode
        self._save_library_data()
        self._navigation_history.clear()
        self._show_home()
        labels = {"A": "完整目录层级", "B": "纯漫画入口", "C": "手动入口目录（显示匹配的子文件夹）"}
        self.status.setText(f"漫画库模式：{labels[mode]}")
        self._refresh_recent()

    def _choose_manual_root(self):
        folder = QFileDialog.getExistingDirectory(self, "选择手动入口目录", "")
        if not folder:
            return
        folder = str(Path(folder).resolve())
        roots = self._library_data.setdefault("roots", [])
        if folder not in roots:
            roots.append(folder)
        self._library_data["manual_root"] = folder
        self._save_library_data()
        self._set_browse_mode("C")

    def _return_from_reader(self):
        self._slideshow_timer.stop()
        self.slideshow_button.setText("幻灯片")
        if self._is_fullscreen:
            self._leave_fullscreen()
        if self.series_root and Path(self.series_root).is_dir():
            self._show_series_page()
        else:
            self._show_home()

    def _library_root_context_menu(self, position):
        item = self.library_root_list.itemAt(position)
        if item is None:
            return
        target = item.data(Qt.ItemDataRole.UserRole)
        self._entry_context_menu(target, self.library_root_list.mapToGlobal(position))

    def _go_back(self):
        current = self.stack.currentWidget()
        if current == self.reader_page:
            if self._slideshow_timer.isActive():
                self._slideshow_timer.stop()
                self._update_slideshow_button()
                if not self._standalone_mode:
                    self.status.setText("幻灯片已暂停；再次按 Backspace 返回")
                return
            if self._standalone_mode:
                self.close()
                return
            self._return_from_reader()
            return
        if current != self.series_page:
            return
        if self._navigation_history:
            previous = self._navigation_history.pop()
            self._current_folder = previous
            self.open_folder(previous, push_history=False)
        else:
            self._show_home()

    def _build_navigation_shortcuts(self):
        defaults = {
            "back": "Backspace", "home": "Ctrl+B", "sidebar": "Ctrl+H",
            "fullscreen": "F11",
        }
        saved = self._library_data.get("shortcuts", {})
        # Remove the obsolete Ctrl+D toolbar toggle from older settings.
        if isinstance(saved, dict) and "toolbar" in saved:
            saved.pop("toolbar", None)
            self._library_data["shortcuts"] = saved
            self._save_library_data()
        for old_action in self._shortcut_actions.values():
            self.removeAction(old_action)
            old_action.deleteLater()
        self._shortcut_actions.clear()
        for key, default in defaults.items():
            sequence = saved.get(key, default)
            action = QAction(self)
            if sequence:
                action.setShortcut(QKeySequence(sequence))
            action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
            action.triggered.connect(lambda checked=False, name=key: self._handle_shortcut(name))
            self.addAction(action)
            self._shortcut_actions[key] = action
        # F5 refreshes the library from Home or Series, but is deliberately
        # ignored while the dedicated Reader page is active.
        refresh_action = QAction("刷新漫画库", self)
        refresh_action.setShortcut(QKeySequence(Qt.Key.Key_F5))
        refresh_action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        refresh_action.triggered.connect(self._refresh_from_f5)
        self.addAction(refresh_action)
        self._refresh_shortcut_action = refresh_action
        # Ctrl+D toggles only the library-page top toolbar; Reader stays untouched.
        toolbar_toggle_action = QAction("显示 / 隐藏顶部工具栏", self)
        toolbar_toggle_action.setShortcut(QKeySequence("Ctrl+D"))
        toolbar_toggle_action.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        toolbar_toggle_action.triggered.connect(self._toggle_top_toolbar)
        self.addAction(toolbar_toggle_action)
        self._toolbar_toggle_action = toolbar_toggle_action
        # Use QKeyCombination instead of casting KeyboardModifier to int.
        # WindowShortcut keeps keypad controls available from child widgets.
        for key, delta in ((Qt.Key.Key_Plus, +1), (Qt.Key.Key_Minus, -1)):
            shortcut = QShortcut(QKeySequence(QKeyCombination(Qt.KeyboardModifier.KeypadModifier, key)), self)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(lambda value=delta: self._adjust_slideshow_speed(value))
        for key, callback in ((Qt.Key.Key_Left, self.previous_page), (Qt.Key.Key_Right, self.next_page)):
            action = QAction(self)
            action.setShortcut(QKeySequence(key))
            action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
            action.triggered.connect(callback)
            self.addAction(action)

    def _toggle_top_toolbar(self):
        current = self.stack.currentWidget()
        if current == self.home_page:
            visible = not self.home_header_widget.isVisible()
            self.home_header_widget.setVisible(visible)
            self.home_toolbar_divider.setVisible(visible)
        elif current == self.series_page:
            visible = not self.series_header_widget.isVisible()
            self.series_header_widget.setVisible(visible)
            self.series_toolbar_divider.setVisible(visible)

    def _refresh_from_f5(self):
        if self._standalone_mode or self.stack.currentWidget() not in (self.home_page, self.series_page):
            return
        self._refresh_recent()

    def _handle_shortcut(self, name: str):
        focus = self.focusWidget()
        if isinstance(focus, QLineEdit) or (focus is not None and focus.property("comicbox_editing")):
            return
        if name == "back":
            self._go_back()
        elif name == "home":
            self._show_home()
        elif name == "sidebar":
            current = self.stack.currentWidget()
            if current == self.reader_page:
                self._toggle_sidebar()
            elif current == self.series_page:
                self._toggle_series_sidebar()
            elif current == self.home_page:
                self.home_sidebar.setVisible(not self.home_sidebar.isVisible())
        elif name == "fullscreen" and self.stack.currentWidget() == self.reader_page:
            self.toggle_fullscreen()
        elif name == "faster":
            self._adjust_slideshow_speed(-1)
        elif name == "slower":
            self._adjust_slideshow_speed(1)

    def _configure_shortcuts(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("快捷键设置")
        form = QFormLayout(dialog)
        labels = {"back": "返回上一个界面", "home": "返回首页", "sidebar": "隐藏 / 显示左侧列表",
                  "fullscreen": "全屏 / 退出全屏"}
        defaults = {"back": "Backspace", "home": "Ctrl+B", "sidebar": "Ctrl+H", "fullscreen": "F11"}
        edits = {}
        for key, label in labels.items():
            edit = QKeySequenceEdit(self._shortcut_actions[key].shortcut(), dialog)
            edits[key] = edit
            row = QWidget(dialog)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.addWidget(edit, 1)
            clear_button = QPushButton("清空", row)
            clear_button.clicked.connect(edit.clear)
            row_layout.addWidget(clear_button)
            form.addRow(label, row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            saved = {}
            for key, edit in edits.items():
                sequence = edit.keySequence().toString()
                saved[key] = sequence
                self._shortcut_actions[key].setShortcut(QKeySequence(sequence))
            self._library_data["shortcuts"] = saved
            self._save_library_data()

    def _update_slideshow_button(self):
        if hasattr(self, "slideshow_button"):
            state = "暂停" if self._slideshow_timer.isActive() else "播放"
            self.slideshow_button.setText(f"幻灯片 {self._slideshow_interval}秒 · {state}  Space")
            self.slideshow_button.setToolTip(f"当前每页停留 {self._slideshow_interval} 秒；数字键盘 + 减速（增加 1 秒），- 加速（减少 1 秒）")
            if self._fullscreen_slide_button is not None:
                self._fullscreen_slide_button.setText(self.slideshow_button.text())
                self._fullscreen_slide_button.adjustSize()
                self._position_fullscreen_slide_button()

    def _configure_slideshow(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("幻灯片自动翻页")
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        spin = QSpinBox(dialog)
        spin.setRange(1, 120)
        spin.setSuffix(" 秒")
        spin.setValue(self._slideshow_interval)
        form.addRow("每页停留时间", spin)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._slideshow_interval = spin.value()
            self._library_data["slideshow_interval"] = self._slideshow_interval
            self._save_library_data()
            if self._slideshow_timer.isActive():
                self._slideshow_timer.start(self._slideshow_interval * 1000)
            self._update_slideshow_button()

    def _adjust_slideshow_speed(self, delta: int):
        self._slideshow_interval = max(1, min(120, self._slideshow_interval + delta))
        self._library_data["slideshow_interval"] = self._slideshow_interval
        self._save_library_data()
        if self._slideshow_timer.isActive():
            self._slideshow_timer.start(self._slideshow_interval * 1000)
        self._update_slideshow_button()
        if not self._standalone_mode:
            self.status.setText(f"幻灯片间隔：{self._slideshow_interval} 秒")

    def _toggle_slideshow(self):
        if self._slideshow_timer.isActive():
            self._slideshow_timer.stop()
            self._update_slideshow_button()
            if not self._standalone_mode:
                self.status.setText("幻灯片已暂停")
        elif self.pages:
            self._slideshow_timer.start(self._slideshow_interval * 1000)
            self._update_slideshow_button()
            if not self._standalone_mode:
                self.status.setText(f"幻灯片播放中：每 {self._slideshow_interval} 秒翻页")

    def _slideshow_next(self):
        if not self.pages or self.stack.currentWidget() != self.reader_page:
            self._slideshow_timer.stop()
            return
        if self._standalone_mode:
            self.next_page()
        elif self.page_index + 1 < len(self.pages):
            self.next_page()
        else:
            self._slideshow_timer.stop()
            self._update_slideshow_button()
            if not self._standalone_mode:
                self.status.setText("幻灯片播放结束")

    def _load_library_data(self):
        try:
            return json.loads(self._library_data_path.read_text(encoding="utf-8"))
        except Exception:
            return {"series": {}, "progress": {}, "hidden_paths": []}

    def _save_library_data(self):
        self._library_data_path.parent.mkdir(parents=True, exist_ok=True)
        self._library_data_path.write_text(json.dumps(self._library_data, ensure_ascii=False, indent=2), encoding="utf-8")

    def _series_record(self):
        if not self.series_root:
            return {}
        return self._library_data.setdefault("series", {}).setdefault(self.series_root, {})

    def _search_cover(self, target: str | None = None):
        target_folder = str(Path(target or self.series_root or "").resolve()) if (target or self.series_root) else None
        if not target_folder:
            QMessageBox.information(self, "选择封面", "请先选择一个系列文件夹。")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("选择系列封面")
        dialog.resize(860, 640)
        dialog.setMinimumSize(680, 480)
        dialog.setStyleSheet("""
            QDialog { background:#202329; color:#e8ebf0; }
            QTabWidget::pane { border:1px solid #3b4654; border-radius:7px; top:-1px; background:#202329; }
            QTabBar::tab { background:#292e36; color:#aeb8c6; border:1px solid #3b4654; padding:9px 18px; margin-right:4px; border-top-left-radius:6px; border-top-right-radius:6px; }
            QTabBar::tab:selected { background:#343c48; color:#ffffff; border-bottom-color:#343c48; }
            QLabel#coverPickerHint { color:#aeb8c6; padding:5px 2px; }
            QListWidget#localCoverList, QListWidget { background:#171c23; border:1px solid #3b4654; border-radius:7px; padding:8px; }
            QListWidget::item { color:#e8ebf0; border:1px solid transparent; border-radius:6px; padding:5px; }
            QListWidget::item:hover { background:#2b333e; border-color:#4b5869; }
            QListWidget::item:selected { background:#354354; border-color:#54aeea; }
            QLineEdit { background:#171c23; color:#f2f4f8; border:1px solid #4b5869; border-radius:6px; padding:8px 10px; }
            QPushButton { background:#303640; color:#f2f4f8; border:1px solid #414a57; border-radius:6px; padding:7px 14px; }
            QPushButton:hover { background:#3d4653; border-color:#687587; }
        """)
        layout = QVBoxLayout(dialog)
        tabs = QTabWidget(dialog)
        local_page = QWidget(dialog)
        local_layout = QVBoxLayout(local_page)
        local_intro = QLabel("本地封面 · 当前系列目录中的图片。双击任意图片即可设为封面。")
        local_intro.setObjectName("coverPickerHint")
        local_layout.addWidget(local_intro)
        local_list = QListWidget(local_page)
        local_list.setObjectName("localCoverList")
        local_list.setViewMode(QListWidget.ViewMode.IconMode)
        local_list.setMovement(QListWidget.Movement.Static)
        local_list.setFlow(QListWidget.Flow.LeftToRight)
        local_list.setWrapping(True)
        local_list.setIconSize(QSize(132, 176))
        local_list.setGridSize(QSize(158, 218))
        local_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        local_list.setSpacing(10)
        local_list.setUniformItemSizes(True)
        try:
            # Include every supported image in this series directory, not only
            # files literally named cover/cover1/cover2.
            local_candidates = [p for p in Path(target_folder).iterdir()
                                if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS]
        except OSError:
            local_candidates = []
        local_candidates.sort(key=lambda p: natural_key(p.name))
        for candidate in local_candidates:
            pix = QPixmap(str(candidate))
            if not pix.isNull():
                item = QListWidgetItem(QIcon(pix), candidate.name)
                item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
                item.setData(Qt.ItemDataRole.UserRole, str(candidate))
                item.setToolTip(f"{candidate.name}\n{pix.width()} × {pix.height()}")
                local_list.addItem(item)
        if not local_candidates:
            local_intro.setText("本地封面 · 当前系列目录中没有找到 JPG、PNG、WEBP 或 BMP 图片。")
        local_layout.addWidget(local_list, 1)
        online_page = QWidget(dialog)
        online_layout = QVBoxLayout(online_page)
        search_row = QHBoxLayout()
        query_edit = QLineEdit(Path(target_folder).name)
        query_edit.setPlaceholderText("输入系列名称或封面关键词")
        search_button = QPushButton("搜索")
        search_row.addWidget(query_edit, 1)
        search_row.addWidget(search_button)
        online_layout.addLayout(search_row)
        result_list = QListWidget()
        result_list.setViewMode(QListWidget.ViewMode.IconMode)
        result_list.setIconSize(QSize(140, 180))
        result_list.setGridSize(QSize(160, 220))
        result_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        result_list.setSpacing(8)
        online_layout.addWidget(result_list, 1)
        hint = QLabel("在线搜索将在后台执行，搜索期间仍可操作其他窗口。")
        online_layout.addWidget(hint)
        buttons = QDialogButtonBox()
        use_button = buttons.addButton("使用所选封面", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        buttons.rejected.connect(dialog.reject)
        online_layout.addWidget(buttons)
        tabs.addTab(local_page, "本地封面")
        tabs.addTab(online_page, "在线搜索")
        layout.addWidget(tabs)
        local_list.itemDoubleClicked.connect(lambda item: self._apply_local_series_cover(target_folder, item.data(Qt.ItemDataRole.UserRole), dialog))
        image_records = {}
        generation = {"value": 0}

        def search_finished(token, results, errors):
            if token != generation["value"] or not dialog.isVisible():
                return
            search_button.setEnabled(True)
            query_edit.setEnabled(True)
            result_list.clear()
            image_records.clear()
            for entry, image_bytes in results:
                pixmap = QPixmap()
                if not pixmap.loadFromData(image_bytes):
                    continue
                item = QListWidgetItem(QIcon(pixmap), f"[{entry['source']}] {entry['title']}")
                item.setToolTip(entry.get("meta") or f"{entry['title']}\n来源：{entry['source']}\n详情：{entry['landing']}\n来源或授权信息需自行核实。")
                result_list.addItem(item)
                image_records[item] = (entry["url"], entry["title"])
            if result_list.count():
                hint.setText(f"找到 {result_list.count()} 张候选图片。来源和许可信息请查看提示。")
            else:
                hint.setText("没有找到匹配图片。" + (f" 部分来源不可用：{errors}" if errors else "可尝试作品英文名、日文名或更短关键词。"))

        def search_images():
            query = query_edit.text().strip()
            if not query:
                return
            generation["value"] += 1
            token = generation["value"]
            result_list.clear()
            image_records.clear()
            hint.setText("正在后台搜索多个图片来源并下载候选缩略图…")
            search_button.setEnabled(False)
            query_edit.setEnabled(False)
            worker = CoverSearchWorker(token, query)
            worker.signals.finished.connect(search_finished)
            self._cover_search_worker = worker
            self._pool.start(worker)

        def apply_selected():
            item = result_list.currentItem()
            if item is None or item not in image_records:
                QMessageBox.information(dialog, "选择封面", "请先选择一张图片。")
                return
            original_url, title = image_records[item]
            try:
                from urllib.request import Request, urlopen
                request = Request(original_url, headers={"User-Agent": "ComicBox/0.3.5"})
                with urlopen(request, timeout=10) as response:
                    image_bytes = response.read()
                pixmap = QPixmap()
                if not pixmap.loadFromData(image_bytes):
                    raise ValueError("下载内容不是有效图片")
                cover_dir = Path(os.environ.get("APPDATA", str(Path.home()))) / "ComicBox" / "covers"
                cover_dir.mkdir(parents=True, exist_ok=True)
                cover_path = cover_dir / (hashlib.sha256(target_folder.encode("utf-8")).hexdigest() + ".jpg")
                if not pixmap.save(str(cover_path), "JPG", quality=94):
                    raise OSError("无法保存封面图片")
                record = self._library_data.setdefault("series", {}).setdefault(target_folder, {})
                record["cover"] = str(cover_path)
                record["cover_source"] = "online"
                record["cover_credit"] = title
                self._save_library_data()
                if self.series_root == target_folder:
                    self._show_series_page()
                self._refresh_recent()
                dialog.accept()
            except Exception as exc:
                QMessageBox.warning(dialog, "封面下载失败", str(exc))

        search_button.clicked.connect(search_images)
        query_edit.returnPressed.connect(search_images)
        use_button.clicked.connect(apply_selected)
        dialog.exec()

    def _apply_local_series_cover(self, target_folder: str, cover_path: str, dialog: QDialog):
        if not cover_path or not Path(cover_path).is_file():
            return
        record = self._library_data.setdefault("series", {}).setdefault(target_folder, {})
        record["manual_cover"] = cover_path
        record["cover"] = cover_path
        record["cover_source"] = "manual"
        self._save_library_data()
        if self.series_root == target_folder:
            self._show_series_page()
        self._refresh_recent()
        dialog.accept()

    def _upload_cover(self, target: str | None = None):
        target_folder = series_path_key(target or self.series_root) if (target or self.series_root) else None
        if not target_folder or not Path(target_folder).is_dir():
            QMessageBox.information(self, "上传封面", "请先在漫画库中选择一个有效的系列文件夹。")
            return
        path, _ = QFileDialog.getOpenFileName(self, "选择系列封面", "", "图片 (*.jpg *.jpeg *.png *.webp *.bmp)")
        if not path:
            return
        try:
            # Keep the original image format and place the cover beside the
            # series archives using the stable naming convention:
            # <series folder name>_cover.<original extension>.
            source_path = Path(path)
            suffix = source_path.suffix.lower()
            if suffix not in IMAGE_EXTENSIONS:
                raise ValueError("不支持该图片格式。请使用 JPG、PNG、WebP、BMP 或 GIF。")
            pixmap = QPixmap()
            if not pixmap.load(str(source_path)) or pixmap.isNull():
                raise ValueError("所选文件不是可读取的图片，或图片文件已损坏。")
            cover_path = Path(target_folder) / f"{Path(target_folder).name}_cover{suffix}"
            # Write through a temporary file so an interrupted copy cannot
            # leave a partially written series cover.
            temp_path = cover_path.with_name(cover_path.name + ".tmp")
            try:
                temp_path.write_bytes(source_path.read_bytes())
                verified = QPixmap(str(temp_path))
                if verified.isNull():
                    raise OSError("封面复制后重新读取验证失败。")
                temp_path.replace(cover_path)
            finally:
                temp_path.unlink(missing_ok=True)
            verified = QPixmap(str(cover_path))
            if verified.isNull():
                raise OSError("封面已放入系列文件夹，但重新读取验证失败。")
            series_data = self._library_data.setdefault("series", {})
            # Migrate any older spelling/casing of the same path to the canonical key.
            record = {}
            for old_key in list(series_data):
                if series_path_key(old_key) == target_folder:
                    record.update(series_data.pop(old_key) if isinstance(series_data[old_key], dict) else {})
            record["cover"] = str(cover_path)
            record["cover_source"] = "upload"
            series_data[target_folder] = record
            self._save_library_data()

            # The series folder now owns the cover. Remove the user's selected
            # source file only after the destination and library metadata are
            # safely written. Never delete the destination when it was selected
            # as the source itself.
            try:
                same_file = os.path.normcase(str(source_path.resolve())) == os.path.normcase(str(cover_path.resolve()))
            except OSError:
                same_file = source_path == cover_path
            if not same_file:
                source_path.unlink()

            # Update the visible Home card immediately; the next scan reads the
            # canonical metadata key and keeps the selected local image.
            card = next((value for key, value in self._library_cards.items()
                         if series_path_key(key) == target_folder), None)
            if card is not None and hasattr(card, "_cover_label"):
                card._cover_label.setPixmap(verified.scaled(
                    card._cover_label.size(), Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation))
                card._cover_label.setText("")
            self._refresh_recent()
            QMessageBox.information(self, "封面上传成功", "系列封面已保存，并已更新漫画库显示。")
        except Exception as exc:
            QMessageBox.warning(self, "封面导入失败", str(exc))

    def _show_series_cover(self):
        # Series covers are rendered on the home cards; volume covers are rendered
        # from each CBZ's own cover/first image on the series page.
        self._refresh_recent()

    def _load_recent(self):
        try:
            self._recent = [line.strip() for line in self._settings_path.read_text(encoding="utf-8").splitlines()
                            if line.strip() and Path(line.strip()).exists()]
        except OSError:
            self._recent = []

    def _save_recent(self):
        self._settings_path.write_text("\n".join(self._recent), encoding="utf-8")


    def open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "打开漫画", "", "ComicBox 漫画 (*.cbx *.cbz);;CBX (*.cbx);;CBZ (*.cbz)")
        if path:
            self.open_cbz(path)

    def _open_recent_item(self, item):
        path = item.data(Qt.ItemDataRole.UserRole) or item.text()
        if Path(path).is_dir():
            self.open_folder(path)
        else:
            self.open_cbz(path)

    def open_folder_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, "添加漫画库根目录", "")
        if folder:
            folder = str(Path(folder).resolve())
            roots = self._library_data.setdefault("roots", [])
            if folder not in roots:
                roots.append(folder)
            self._recent = [folder] + [p for p in self._recent if p != folder]
            self._save_library_data()
            self._save_recent()
            is_first_scan = folder not in self._library_data.get("scanned_roots", [])
            if is_first_scan:
                from PySide6.QtWidgets import QDialog, QProgressBar
                dialog = QDialog(self)
                dialog.setWindowTitle("ComicBox - 首次扫描")
                dialog.setModal(True)
                dialog.setMinimumWidth(480)
                layout = QVBoxLayout(dialog)
                title = QLabel("正在建立漫画库")
                title.setStyleSheet("font-size:18px;font-weight:700;")
                detail = QLabel("正在连接并扫描目录，请稍候…")
                detail.setWordWrap(True)
                bar = QProgressBar()
                bar.setRange(0, 0)
                layout.addWidget(title)
                layout.addWidget(detail)
                layout.addWidget(bar)
                self._scan_dialog = dialog
                self._scan_dialog_label = detail
                self._scan_dialog_bar = bar
                QTimer.singleShot(0, self._refresh_recent)
                dialog.show()
            else:
                self._refresh_recent()
            self.status.setText(f"已添加漫画目录：{Path(folder).name}")

    def open_folder(self, folder: str, push_history: bool = True):
        # Navigation is index-only: no recursive walk or NAS directory enumeration on the GUI thread.
        target = os.path.normpath(os.path.abspath(folder))
        index_key = next((key for key in self._directory_index if os.path.normcase(key) == os.path.normcase(target)), None)
        indexed = self._directory_index.get(index_key) if index_key else None
        if index_key:
            target = index_key
        if indexed is None:
            QMessageBox.information(self, "目录索引尚未建立", "该目录尚未进入扫描索引。请先刷新漫画库，等待后台扫描完成。")
            return
        cbz_paths = [Path(value) for value in indexed.get("own_files", [])]
        visible_children = [child for child in indexed.get("children", [])
                            if self._directory_index.get(child, {}).get("has_comics", False)
                          and not is_hidden_path(child, self._library_data.get("hidden_paths", []))] if self.browse_mode in {"A", "C"} else []
        folder_path = Path(target)
        target = str(folder_path)
        if push_history and self._current_folder and self._current_folder != target:
            self._navigation_history.append(self._current_folder)
        self._current_folder = target
        self.series_root = target
        record = self._series_record()
        # Do not interrupt navigation with a cover-selection dialog.
        mode = record.get("mode")
        if not mode:
            parsed = [re.match(r"^(.*?)(\d+)([^0-9]*)$", p.stem) for p in cbz_paths]
            numbered = len(cbz_paths) >= 2 and all(parsed)
            same_series = numbered and len({(m.group(1).casefold(), m.group(3).casefold()) for m in parsed}) == 1
            nums = [int(m.group(2)) for m in parsed] if numbered else []
            consecutive = numbered and sorted(nums) == list(range(min(nums), min(nums) + len(nums)))
            mode = "continuous" if same_series and consecutive else "independent"
            record["mode"] = mode
        self.series_mode = mode
        self._update_series_mode_status()
        cbz_files = [str(p) for p in cbz_paths]
        order = record.get("order", [])
        if order:
            rank = {p: i for i, p in enumerate(order)}
            cbz_files.sort(key=lambda x: (0, rank[x]) if x in rank else (1, natural_key(Path(x).name)))
        self.series_items = cbz_files
        self._show_series_page()
        self._recent = [target] + [p for p in self._recent if p != target]
        self._save_recent()
        self.status.setText(f"目录：{folder_path.name}    {len(cbz_files)} 本漫画 / {len(visible_children)} 个子目录")

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            paths = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
            if any(path.is_dir() or (path.is_file() and path.suffix.lower() == ".cbz") for path in paths):
                event.acceptProposedAction()
                return
        event.ignore()

    def dropEvent(self, event):
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        supported = [path for path in paths
                     if path.is_dir() or (path.is_file() and path.suffix.lower() == ".cbz")]
        if not supported:
            event.ignore()
            return
        event.acceptProposedAction()
        self._start_drop_batch(supported)

    def _show_drop_batch_progress(self, visible=True):
        if hasattr(self, "drop_batch_progress_widget"):
            self.drop_batch_progress_widget.setVisible(visible)

    def _set_drop_batch_progress(self, value=None, maximum=None, text=None, busy=False):
        if not hasattr(self, "drop_batch_progress"):
            return
        if busy:
            self.drop_batch_progress.setRange(0, 0)
        elif maximum is not None:
            self.drop_batch_progress.setRange(0, max(1, int(maximum)))
            self.drop_batch_progress.setValue(max(0, min(int(value or 0), int(maximum))))
        if text is not None:
            self.drop_batch_progress_label.setText(text)

    def _start_drop_batch(self, sources):
        """Prepare and run dropped CBZ/image-folder tasks without blocking the GUI."""
        if getattr(self, "_drop_batch_running", False) or getattr(self, "_drop_batch_preparing", False):
            self.status.setText("批量任务正在运行，请等待当前任务完成")
            return
        self._drop_batch_preparing = True
        self._show_drop_batch_progress(True)
        self._set_drop_batch_progress(text="正在后台检查拖入项目…", busy=True)
        worker = DropBatchPrepareWorker(sources)
        worker.signals.prepared.connect(self._drop_batch_prepared)
        self._drop_batch_prepare_worker = worker
        self._pool.start(worker)

    @Slot(object, object)
    def _drop_batch_prepared(self, valid, rejected):
        self._drop_batch_preparing = False
        self._drop_batch_prepare_worker = None
        if rejected:
            self.status.setText("部分拖入项目已跳过：" + "；".join(rejected[:3]))
        if not valid:
            self._show_drop_batch_progress(False)
            if rejected:
                QMessageBox.warning(self, "没有可处理的项目", "以下项目已跳过：\n" + "\n".join(rejected[:20]))
            return
        cbz_count = sum(1 for path in valid if path.is_file())
        if cbz_count:
            answer = QMessageBox.question(
                self, "批量转换为 CBX",
                f"即将后台处理 {len(valid)} 个项目，其中 {cbz_count} 个 CBZ 将在转换成功后由 CBX 替换。"
                "\n图片文件夹将在原目录旁生成同名 CBX。是否继续？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                self._show_drop_batch_progress(False)
                return
        self._drop_batch_queue = list(valid)
        self._drop_batch_total = len(valid)
        self._drop_batch_errors = list(rejected)
        self._drop_batch_completed = 0
        self._drop_batch_running = True
        self._set_drop_batch_progress(0, self._drop_batch_total,
                                      f"准备处理 {self._drop_batch_total} 项…")
        self._process_next_drop_batch_item()

    def _process_next_drop_batch_item(self):
        queue = getattr(self, "_drop_batch_queue", [])
        if not queue:
            self._drop_batch_running = False
            errors = getattr(self, "_drop_batch_errors", [])
            completed = getattr(self, "_drop_batch_completed", 0)
            total = getattr(self, "_drop_batch_total", completed)
            self._set_drop_batch_progress(total, max(1, total),
                                          f"批量处理完成：成功 {completed}/{total} 项")
            self._refresh_recent()
            if errors:
                self.status.setText(f"批量完成：成功 {completed} 项，跳过/失败 {len(errors)} 项")
                QMessageBox.information(
                    self, "拖放处理完成",
                    f"成功 {completed} 项，跳过/失败 {len(errors)} 项。\n\n" + "\n".join(errors[:20])
                )
            QTimer.singleShot(2600, lambda: self._show_drop_batch_progress(False))
            return
        source = queue.pop(0)
        self._drop_batch_current_source = source
        current = self._drop_batch_completed + 1
        self._set_drop_batch_progress(self._drop_batch_completed, self._drop_batch_total,
                                      f"后台处理 {current}/{self._drop_batch_total}：{source.name}")
        if source.is_dir():
            output = source.parent / f"{source.name}.cbx"
            if output.exists():
                self._drop_batch_errors.append(f"{source.name}：目标文件已存在")
                QTimer.singleShot(0, self._process_next_drop_batch_item)
                return
            worker = ImageFolderPackWorker(str(source), str(output), "CBX", metadata={
                "title": source.parent.name, "series": source.parent.name,
                "custom_name": source.name, "number": "",
                "date": datetime.date.today().isoformat(),
            })
            worker.signals.progress.connect(self._drop_batch_page_progress)
        else:
            worker = CBXConvertWorker(str(source))
        worker.signals.finished.connect(self._drop_batch_item_finished)
        self._drop_batch_worker = worker
        self._pool.start(worker)

    @Slot(int, int, str)
    def _drop_batch_page_progress(self, current, total, name):
        task = self._drop_batch_completed + 1
        all_tasks = getattr(self, "_drop_batch_total", 1)
        self._set_drop_batch_progress(self._drop_batch_completed, all_tasks,
                                      f"后台打包 {task}/{all_tasks} · 图片 {current}/{total}：{name}")

    @Slot(str, str)
    def _drop_batch_item_finished(self, output: str, error: str):
        source = getattr(self, "_drop_batch_current_source", None)
        self._drop_batch_worker = None
        if error:
            self._drop_batch_errors.append(f"{source.name if source else '项目'}：{error}")
        else:
            self._drop_batch_completed += 1
        self._set_drop_batch_progress(self._drop_batch_completed, self._drop_batch_total,
                                      f"已完成 {self._drop_batch_completed}/{self._drop_batch_total} 项")
        QTimer.singleShot(0, self._process_next_drop_batch_item)

    def pack_image_folder_as_comic(self):
        formats = ["CBX（ComicBox 原生格式，推荐）", "CBZ（通用漫画压缩格式）"]
        selected, accepted = QInputDialog.getItem(
            self, "选择漫画格式", "打包格式（默认 CBX 原生格式）:", formats, 0, False
        )
        if not accepted:
            return
        output_format = "CBX" if selected.startswith("CBX") else "CBZ"
        folder = QFileDialog.getExistingDirectory(self, "选择要打包的图片文件夹", "")
        if not folder:
            return
        self._pack_image_folder_path(Path(folder), output_format)

    def _pack_image_folder_path(self, folder_path: Path, output_format: str | None = None):
        folder_path = Path(folder_path)
        if output_format is None:
            formats = ["CBX（ComicBox 原生格式，推荐）", "CBZ（通用漫画压缩格式）"]
            selected, accepted = QInputDialog.getItem(self, "选择漫画格式", "打包格式（默认 CBX 原生格式）:", formats, 0, False)
            if not accepted:
                return
            output_format = "CBX" if selected.startswith("CBX") else "CBZ"
        suffix = ".cbx" if output_format == "CBX" else ".cbz"
        suggested = str(folder_path.parent / f"{folder_path.name}{suffix}")
        file_filter = "CBX 漫画（*.cbx）" if output_format == "CBX" else "CBZ 漫画（*.cbz）"
        output, _ = QFileDialog.getSaveFileName(
            self, "保存漫画文件", suggested, file_filter
        )
        if not output:
            return
        if not output.lower().endswith(suffix):
            output += suffix
        output_path = Path(output)
        if output_path.exists():
            QMessageBox.warning(self, "无法打包", f"目标文件已存在，为防止覆盖不会执行：\n{output_path}")
            return
        if output_path.resolve() == folder_path.resolve():
            QMessageBox.warning(self, "无法打包", "输出文件不能是图片文件夹本身。")
            return

        progress = QProgressDialog(f"正在整理图片并创建 {output_format} 漫画…", "取消", 0, 0, self)
        progress.setWindowTitle(f"打包 {output_format} 漫画")
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        pack_metadata = {}
        if output_format == "CBX":
            # Metadata is derived from the final CBX destination and selected image folder.
            # Count only existing CBX files in the destination directory; the next volume
            # is count + 1 and is stored as a two-digit string (01, 02, ...).
            existing_cbx_count = sum(
                1 for item in output_path.parent.iterdir()
                if item.is_file() and item.suffix.lower() == ".cbx"
            ) if output_path.parent.is_dir() else 0
            today = datetime.date.today().isoformat()
            destination_folder_name = output_path.parent.name
            pack_metadata = {
                "title": destination_folder_name,
                "series": destination_folder_name,
                "custom_name": folder_path.name,
                "number": f"{existing_cbx_count + 1:02d}",
                "date": today,
            }
        worker = ImageFolderPackWorker(
            str(folder_path), str(output_path), output_format, metadata=pack_metadata
        )
        worker.signals.progress.connect(
            lambda current, total, name: self._update_pack_progress(progress, current, total, name)
        )
        worker.signals.finished.connect(
            lambda path, error: self._finish_pack_images(progress, worker, path, error)
        )
        progress.canceled.connect(worker.cancel)
        self._active_pack_worker = worker
        self._active_pack_progress = progress
        self._pool.start(worker)

    @staticmethod
    def _update_pack_progress(progress, current: int, total: int, name: str):
        progress.setRange(0, total)
        progress.setValue(current)
        progress.setLabelText(f"正在打包 {current}/{total}：{name}")

    def _finish_pack_images(self, progress, worker, output: str, error: str):
        progress.close()
        self._active_pack_worker = None
        self._active_pack_progress = None
        if error:
            if error != "已取消打包。":
                QMessageBox.warning(self, "漫画打包失败", error)
            else:
                self.status.setText("已取消漫画打包")
            return
        size_mb = Path(output).stat().st_size / (1024 * 1024)
        output_format = Path(output).suffix.upper().lstrip(".")
        self.status.setText(f"漫画打包完成：{Path(output).name}")
        QMessageBox.information(
            self, "打包完成",
            f"已创建 {output_format} 漫画：\n{output}\n\n文件大小：{size_mb:.2f} MB\n\n图片按自然顺序排列。CBX 文件包含 ComicBox 原生索引、元数据和封面；CBZ 使用 ZIP 存储模式，避免对已压缩图片重复压缩。"
        )

    def convert_cbz_to_cbx_dialog(self):
        """Convert a selected CBZ into ComicBox native CBX format."""
        source, _ = QFileDialog.getOpenFileName(self, "选择要转换的 CBZ", "", "Comic archives (*.cbz)")
        if source:
            self._convert_cbz_path(source)

    def _convert_cbz_path(self, source: str):
        source_path = Path(source)
        if source_path.suffix.lower() != ".cbz" or not source_path.is_file():
            QMessageBox.warning(self, "无法转换", "请拖入有效的 CBZ 文件。")
            return
        if source_path.with_suffix(".cbx").exists():
            QMessageBox.warning(self, "无法转换", "同名 CBX 已存在；为防止覆盖，不会执行转换。")
            return
        answer = QMessageBox.question(
            self, "转换为 CBX",
            "转换成功并通过完整性验证后，将用 CBX 替换原始 CBZ。\n"
            "转换失败时会保留原始 CBZ。是否继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.work_status.setText("● 正在转换 CBX…")
        worker = CBXConvertWorker(str(source_path))
        worker.signals.finished.connect(self._cbx_conversion_finished)
        self._cbx_worker = worker
        self._pool.start(worker)

    @Slot(str, str)
    def _cbx_conversion_finished(self, output: str, error: str):
        self._cbx_worker = None
        if error:
            self.work_status.setText("● CBX 转换失败")
            QMessageBox.critical(self, "CBX 转换失败", error + "\n\n原始 CBZ 应保持不变；请检查文件和 NAS 状态。")
            return
        self.work_status.setText("● CBX 转换完成")
        QMessageBox.information(self, "转换完成", f"已转换为 ComicBox 原生格式：\n{output}")
        self._refresh_recent()

    def _open_image_folder(self, folder_path: Path):
        pages = sorted((str(path) for path in folder_path.rglob("*") if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS), key=lambda value: natural_key(str(Path(value).relative_to(folder_path))))
        if not pages:
            QMessageBox.information(self, "打开文件夹", "没有找到支持的图片格式。")
            return
        self.series_root = None
        self._load_pages(str(folder_path), pages)

    def _open_cbz_async(self, path: str):
        """Load archive metadata in a worker; keep the standalone reader responsive."""
        self.page_label.setText("正在读取漫画目录…")
        worker = ArchiveOpenWorker(path, str(self._library_data_path.parent / "comic_catalog.sqlite3"))
        worker.signals.finished.connect(self._archive_open_finished)
        self._archive_open_worker = worker
        self._pool.start(worker)

    @Slot(str, object, str)
    def _archive_open_finished(self, path: str, pages, error: str):
        if error:
            QMessageBox.critical(self, "无法打开 CBZ", error)
            return
        self._open_cbz_with_pages(path, list(pages))
        if Path(path).suffix.lower() == ".cbx":
            try:
                manifest, index = read_cbx(path)
                self._catalog.upsert(path, manifest, index)
            except Exception:
                pass

    def open_cbz(self, path: str):
        # Library mode delegates all reading to a separate process. The Reader
        # process uses the same per-user settings/progress store.
        if not self._standalone_mode:
            self._launch_reader_process(path)
            return
        # The isolated Reader reads the ZIP central directory on a worker thread.
        self._open_cbz_async(path)

    def _open_cbz_with_pages(self, path: str, pages: list[str]):
        if self.series_root and Path(path).resolve().parent != Path(self.series_root).resolve():
            self.series_root = None
            self.series_items = []
        if not pages:
            QMessageBox.warning(self, "无法打开 CBZ", "这个 CBZ 文件中没有找到可显示的图片。")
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
        self.reader_title_label.setText(Path(path).stem)
        if self._standalone_mode:
            self._refresh_reader_shelf()
        else:
            self._update_reader_volume_list()
        self.stack.setCurrentWidget(self.reader_page)
        if not self._standalone_mode:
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
        self.reader_title_label.setText(Path(archive_path).name)
        if self._standalone_mode:
            self._refresh_reader_shelf()
        else:
            self.reader_volume_list.clear()
        self.stack.setCurrentWidget(self.reader_page)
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
        self._image_zoom_factor = 1.0
        self._end_pan()
        self._current_page_image = None
        self._stop_animation()
        self.status.setText(f"  {Path(self.archive_path).name}    {self.page_index + 1} / {len(self.pages)}")
        if self.archive_path and is_comic_archive(self.archive_path):
            self._library_data.setdefault("progress", {})[str(Path(self.archive_path).resolve())] = self.page_index
            self._save_library_data()
            if Path(self.archive_path).suffix.lower() == ".cbx":
                try:
                    self._catalog.set_progress(self.archive_path, self.page_index)
                except Exception:
                    # JSON remains the compatibility fallback; catalog failure must not interrupt reading.
                    pass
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
        self._current_page_image = image
        self._render_current_page_image()

    def _render_current_page_image(self):
        image = self._current_page_image
        if image is None or image.isNull():
            return
        viewport = self.page_scroll.viewport().size()
        available = QSize(max(1, viewport.width() - 12), max(1, viewport.height() - 12))
        base = image.size().scaled(available, Qt.AspectRatioMode.KeepAspectRatio)
        width = max(1, int(base.width() * self._image_zoom_factor))
        height = max(1, int(base.height() * self._image_zoom_factor))
        pixmap = QPixmap.fromImage(image).scaled(
            width, height, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation)
        self.page_label.setPixmap(pixmap)
        self.page_label.resize(pixmap.size())
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # The first render can occur before splitter/layout geometry is final.
        if not getattr(self, "_render_retry_pending", False):
            self._render_retry_pending = True
            QTimer.singleShot(120, self._rerender_after_layout)

    def _rerender_after_layout(self):
        self._render_retry_pending = False
        if self._current_page_image is not None and not self._current_page_image.isNull():
            viewport = self.page_scroll.viewport().size()
            if viewport.width() > 300 and viewport.height() > 250:
                self._render_current_page_image_once()

    def _render_current_page_image_once(self):
        image = self._current_page_image
        if image is None or image.isNull():
            return
        viewport = self.page_scroll.viewport().size()
        available = QSize(max(1, viewport.width() - 12), max(1, viewport.height() - 12))
        base = image.size().scaled(available, Qt.AspectRatioMode.KeepAspectRatio)
        pixmap = QPixmap.fromImage(image).scaled(
            max(1, int(base.width() * self._image_zoom_factor)),
            max(1, int(base.height() * self._image_zoom_factor)),
            Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.page_label.setPixmap(pixmap)
        self.page_label.resize(pixmap.size())

    def _begin_pan(self, global_pos: QPoint):
        self._pan_active = True
        self._pan_last = global_pos
        self.page_label.setCursor(Qt.CursorShape.ClosedHandCursor)

    def _update_pan(self, global_pos: QPoint):
        delta = global_pos - self._pan_last
        self._pan_last = global_pos
        hbar = self.page_scroll.horizontalScrollBar()
        vbar = self.page_scroll.verticalScrollBar()
        hbar.setValue(hbar.value() - delta.x())
        vbar.setValue(vbar.value() - delta.y())

    def _end_pan(self):
        self._pan_active = False
        self.page_label.unsetCursor()

    def adjust_image_zoom(self, wheel_delta: int):
        if self.stack.currentWidget() != self.reader_page or self._current_page_image is None:
            return
        # Ctrl+wheel direction: wheel forward zooms in, wheel backward zooms out.
        steps = wheel_delta / 120.0
        self._image_zoom_factor = max(0.25, min(5.0, self._image_zoom_factor * (1.15 ** steps)))
        policy = Qt.ScrollBarPolicy.ScrollBarAlwaysOff if self._image_zoom_factor > 1.01 else Qt.ScrollBarPolicy.ScrollBarAsNeeded
        self.page_scroll.setHorizontalScrollBarPolicy(policy)
        self.page_scroll.setVerticalScrollBarPolicy(policy)
        self._render_current_page_image()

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
        self._current_page_image = qimage
        self._render_current_page_image()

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
        self._current_page_image = None

    def fit_page(self):
        if self._animation_image:
            self._display_pillow_frame()
        elif self._current_page_image is not None:
            self._render_current_page_image()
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
        elif self._standalone_mode and self.pages:
            self.page_index = 0
            self._show_page()
        elif self.pages and self.archive_path and is_comic_archive(self.archive_path) and self.series_root and self.series_mode == "continuous":
            try:
                current = str(Path(self.archive_path).resolve())
                ordered = [p for p in self.series_items if Path(p).is_file() and is_comic_archive(p)]
                if current in ordered and ordered.index(current) + 1 < len(ordered):
                    self.open_cbz(ordered[ordered.index(current) + 1])
            except Exception as exc:
                QMessageBox.warning(self, "连续阅读", str(exc))

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self._leave_fullscreen()
        else:
            self._enter_fullscreen()

    def _enter_fullscreen(self):
        if self.stack.currentWidget() != self.reader_page:
            return
        self._is_fullscreen = True
        self.reader_header.hide()
        self.volume_sidebar.hide()
        self.statusBar().hide()
        self.showFullScreen()
        if self._fullscreen_slide_button is None:
            self._fullscreen_slide_button = QPushButton(self)
            self._fullscreen_slide_button.clicked.connect(self._toggle_slideshow)
            self._fullscreen_slide_button.setStyleSheet("background:#303640;border:1px solid #596273;border-radius:7px;padding:8px 14px;")
        self._update_slideshow_button()
        self._fullscreen_slide_button.show()
        self._fullscreen_slide_button.raise_()
        self._position_fullscreen_slide_button()

    def _position_fullscreen_slide_button(self):
        if self._fullscreen_slide_button and self._is_fullscreen:
            self._fullscreen_slide_button.adjustSize()
            self._fullscreen_slide_button.move(max(8, self.width() - self._fullscreen_slide_button.width() - 18), 12)
            self._fullscreen_slide_button.raise_()

    def _leave_fullscreen(self):
        self.showNormal()
        self._is_fullscreen = False
        if self._fullscreen_slide_button:
            self._fullscreen_slide_button.hide()
        self.reader_header.show()
        self.volume_sidebar.setVisible(not self._sidebar_collapsed)
        self.statusBar().show()

    def eventFilter(self, watched, event):
        """Route Up/Down to comic navigation from any Reader child widget."""
        if (self._standalone_mode and self.stack.currentWidget() == self.reader_page
                and event.type() == QEvent.Type.KeyPress
                and not (event.modifiers() & (Qt.KeyboardModifier.ControlModifier
                                              | Qt.KeyboardModifier.AltModifier
                                              | Qt.KeyboardModifier.MetaModifier))):
            if event.key() == Qt.Key.Key_Up:
                self._reader_shelf_step(-1)
                event.accept()
                return True
            if event.key() == Qt.Key.Key_Down:
                self._reader_shelf_step(1)
                event.accept()
                return True
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event):
        if self.stack.currentWidget() == self.reader_page and not (event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.MetaModifier)):
            if event.key() == Qt.Key.Key_Up:
                self._reader_shelf_step(-1)
                event.accept()
                return
            if event.key() == Qt.Key.Key_Down:
                self._reader_shelf_step(1)
                event.accept()
                return
        if event.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self._leave_fullscreen()
            event.accept()
            return
        # Handle keypad keys directly: QAction/QKeySequence("Num+") is unreliable
        # across Windows keyboard layouts and NumLock states.
        keypad = bool(event.modifiers() & Qt.KeyboardModifier.KeypadModifier)
        if keypad and event.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self._adjust_slideshow_speed(+1)  # slower: add one second
            event.accept()
            return
        if keypad and event.key() in (Qt.Key.Key_Minus, Qt.Key.Key_Underscore):
            self._adjust_slideshow_speed(-1)  # faster: subtract one second
            event.accept()
            return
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
        if not self._standalone_mode and hasattr(self, "home_scroll"):
            if not hasattr(self, "_layout_resize_timer"):
                self._layout_resize_timer = QTimer(self)
                self._layout_resize_timer.setSingleShot(True)
                self._layout_resize_timer.timeout.connect(self._reflow_current_cards)
            self._layout_resize_timer.start(140)

    def _reflow_current_cards(self):
        if self.stack.currentWidget() == self.home_page:
            cached = getattr(self, "_last_library_scan_result", None)
            if cached:
                self._library_scan_finished(self._library_scan_generation, cached)
        elif self.stack.currentWidget() == self.series_page and self.series_root:
            self._show_series_page()

    def closeEvent(self, event):
        self._stop_animation()
        event.accept()
