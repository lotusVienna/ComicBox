"""ComicBox native CBX archive format (ZIP container, schema v1)."""
from __future__ import annotations

import datetime as _dt
import io
import json
import os
import tempfile
import uuid
import zipfile
from pathlib import Path, PurePosixPath

from PIL import Image, ImageOps

SCHEMA_VERSION = 1
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
IGNORED_NAMES = {"thumbs.db", "desktop.ini", ".ds_store"}


def is_comic_archive(path: str | os.PathLike) -> bool:
    return Path(path).suffix.lower() in {".cbz", ".cbx"}


def default_manifest(display_name: str = "") -> dict:
    today = _dt.date.today().isoformat()
    return {
        "format": "CBX", "schema_version": SCHEMA_VERSION,
        "comic_id": str(uuid.uuid4()), "display_name": display_name,
        "title": "", "series": "", "custom_name": display_name,
        "number": "", "summary": "", "writer": "", "source": "",
        "date": today, "language_iso": "", "image_formats": [],
        "age_rating": "", "black_and_white": None,
        "reading_direction": "rtl", "page_count": 0,
        "characters": [], "genres": [], "tags": [], "web": "",
        "created_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "updated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
    }


def _image_info(raw: bytes) -> tuple[int, int, bool]:
    with Image.open(io.BytesIO(raw)) as im:
        width, height = im.size
        animated = bool(getattr(im, "is_animated", False))
    return width, height, animated


def validate_cbx(path: str | os.PathLike, check_crc: bool = True) -> dict:
    """Validate required CBX members and return its manifest."""
    with zipfile.ZipFile(path, "r") as archive:
        names = set(archive.namelist())
        if "manifest.json" not in names or "index.json" not in names:
            raise ValueError("CBX 缺少 manifest.json 或 index.json")
        manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
        index = json.loads(archive.read("index.json").decode("utf-8"))
        if manifest.get("format") != "CBX" or manifest.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("不支持的 CBX 格式或 schema_version")
        pages = index.get("pages") if isinstance(index, dict) else None
        if not isinstance(pages, list) or not pages:
            raise ValueError("CBX 页面索引为空或格式错误")
        for page in pages:
            member = page.get("path") if isinstance(page, dict) else None
            if not isinstance(member, str) or member not in names or not member.startswith("pages/"):
                raise ValueError(f"CBX 页面不存在或路径无效：{member}")
        if check_crc and archive.testzip() is not None:
            raise ValueError("CBX ZIP CRC 校验失败")
        if int(manifest.get("page_count", -1)) != len(pages):
            raise ValueError("CBX 页数与 manifest 不一致")
        return manifest


def convert_cbz_to_cbx(source: str | os.PathLike, replace_source: bool = True,
                       metadata: dict | None = None) -> Path:
    """Convert CBZ to CBX safely. Original is retained until validated CBX is in place."""
    source = Path(source)
    if source.suffix.lower() != ".cbz" or not source.is_file():
        raise ValueError("请选择存在的 CBZ 文件")
    target = source.with_suffix(".cbx")
    if target.exists():
        raise FileExistsError(f"目标 CBX 已存在，不会覆盖：{target}")

    temp = source.with_name(f".{source.stem}.{uuid.uuid4().hex}.tmp.cbx")
    backup = source.with_name(f".{source.name}.{uuid.uuid4().hex}.bak")
    try:
        with zipfile.ZipFile(source, "r") as src:
            bad = src.testzip()
            if bad:
                raise ValueError(f"原始 CBZ CRC 校验失败：{bad}")
            image_names = [n for n in src.namelist()
                           if not n.endswith("/") and not n.startswith("__MACOSX/")
                           and Path(n).name.lower() not in IGNORED_NAMES
                           and Path(n).suffix.lower() in IMAGE_EXTENSIONS]
            image_names.sort(key=lambda x: [int(p) if p.isdigit() else p.casefold()
                                            for p in __import__('re').split(r'(\d+)', x)])
            if not image_names:
                raise ValueError("CBZ 中没有支持的图片")
            manifest = default_manifest(source.stem)
            if metadata:
                # Only allow the user's declared metadata fields to be overridden.
                allowed = {"title", "series", "custom_name", "number", "summary", "writer",
                           "source", "date", "language_iso", "age_rating", "black_and_white",
                           "reading_direction", "characters", "genres", "tags", "web"}
                manifest.update({k: v for k, v in metadata.items() if k in allowed})
            formats = set()
            page_index = []
            cover_raw = None
            with zipfile.ZipFile(temp, "w", allowZip64=True) as out:
                for number, name in enumerate(image_names, 1):
                    raw = src.read(name)
                    width, height, animated = _image_info(raw)
                    suffix = Path(name).suffix.lower()
                    formats.add(suffix.lstrip('.'))
                    member = f"pages/{number:06d}{suffix}"
                    out.writestr(member, raw, compress_type=zipfile.ZIP_STORED)
                    page_index.append({"number": number, "path": member,
                                       "original_name": name, "format": suffix.lstrip('.'),
                                       "width": width, "height": height,
                                       "size": len(raw), "animated": animated})
                    if number == 1:
                        cover_raw = raw
                manifest["page_count"] = len(page_index)
                manifest["image_formats"] = sorted(formats)
                manifest["updated_at"] = _dt.datetime.now(_dt.timezone.utc).isoformat()
                out.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
                out.writestr("index.json", json.dumps({"index_version": 1, "pages": page_index}, ensure_ascii=False, indent=2).encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
                if cover_raw:
                    try:
                        with Image.open(io.BytesIO(cover_raw)) as image:
                            image.seek(0)
                            cover = ImageOps.exif_transpose(image.copy()).convert("RGB")
                            cover.thumbnail((600, 800), Image.Resampling.LANCZOS)
                            buf = io.BytesIO(); cover.save(buf, "JPEG", quality=88)
                            out.writestr("cover.jpg", buf.getvalue(), compress_type=zipfile.ZIP_STORED)
                    except Exception:
                        pass
        validate_cbx(temp, check_crc=True)
        if replace_source:
            # Keep source recoverable until the validated CBX has its final name.
            os.replace(source, backup)
            try:
                os.replace(temp, target)
            except Exception:
                os.replace(backup, source)
                raise
            try:
                validate_cbx(target, check_crc=False)
            except Exception:
                target.unlink(missing_ok=True)
                os.replace(backup, source)
                raise
            backup.unlink()
        else:
            os.replace(temp, target)
        if os.name == "nt":
            try:
                import ctypes
                attrs = ctypes.windll.kernel32.GetFileAttributesW(str(target))
                if attrs != -1:
                    ctypes.windll.kernel32.SetFileAttributesW(str(target), attrs & ~0x2)
            except Exception:
                pass
        return target
    finally:
        temp.unlink(missing_ok=True)
        # A backup is intentionally retained if rollback itself could not complete.


def read_cbx(path: str | os.PathLike) -> tuple[dict, dict]:
    """Read and validate CBX metadata/index."""
    validate_cbx(path, check_crc=False)
    with zipfile.ZipFile(path, "r") as archive:
        manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
        index = json.loads(archive.read("index.json").decode("utf-8"))
    return manifest, index




def recent_display_name(manifest: dict, fallback_path: str | os.PathLike) -> str:
    """Build a stable sidebar label from CBX title/custom-name/volume metadata.

    Accept both the current lower-case manifest schema and older/exported CBX
    manifests that store these fields with display-style or nested metadata keys.
    """
    if not isinstance(manifest, dict):
        return Path(fallback_path).stem

    nested = manifest.get("metadata")
    sources = [manifest, nested] if isinstance(nested, dict) else [manifest]

    aliases = {
        "title": ("title", "Title", "comic_title", "ComicTitle", "漫画名称"),
        "custom_name": ("custom_name", "CustomName", "customName", "自定义名称"),
        "number": ("number", "Number", "volume", "Volume", "chapter", "Chapter",
                   "volume_number", "chapter_number", "卷号", "章节号"),
    }

    def value_for(field: str) -> str:
        for source in sources:
            for key in aliases[field]:
                value = source.get(key)
                if value is not None and str(value).strip():
                    return str(value).strip()
        return ""

    parts = []
    for field in ("title", "custom_name", "number"):
        value = value_for(field)
        if value and value.casefold() not in {part.casefold() for part in parts}:
            parts.append(value)
    return "_".join(parts) if parts else Path(fallback_path).stem



def recent_label_for_path(labels: dict, path: str | os.PathLike) -> str | None:
    """Find a cached recent label even when Windows path casing/separators differ."""
    if not isinstance(labels, dict):
        return None
    def normalized(value):
        raw = os.fspath(value)
        if os.name != "nt":
            raw = raw.replace("\\", os.sep)
        return os.path.normcase(os.path.normpath(os.path.abspath(raw))).casefold()

    target = normalized(path)
    for key, value in labels.items():
        if not isinstance(value, str) or not value.strip():
            continue
        try:
            candidate = normalized(key)
        except (TypeError, ValueError):
            continue
        if candidate == target:
            return value.strip()
    return None


def update_cbx_metadata(path: str | os.PathLike, metadata: dict) -> dict:
    """Rewrite only manifest.json via a validated sibling archive and rollback backup."""
    path = Path(path)
    allowed = {"title", "series", "custom_name", "number", "summary", "writer", "source",
               "date", "language_iso", "age_rating", "black_and_white",
               "reading_direction", "characters", "genres", "tags", "web"}
    manifest, _ = read_cbx(path)
    for key, value in metadata.items():
        if key in allowed:
            manifest[key] = value
    # display_name is a derived label: CustomName + optional volume/chapter number.
    # Keep it separate from the archive filename and the Title/Series fields.
    custom_name = str(manifest.get("custom_name") or "").strip()
    number = str(manifest.get("number") or "").strip()
    manifest["display_name"] = " ".join(part for part in (custom_name, number) if part)
    manifest["updated_at"] = _dt.datetime.now(_dt.timezone.utc).isoformat()
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    backup = path.with_name(f".{path.name}.{uuid.uuid4().hex}.bak")
    try:
        with zipfile.ZipFile(path, "r") as src, zipfile.ZipFile(temp, "w", allowZip64=True) as dst:
            for info in src.infolist():
                raw = (json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
                       if info.filename == "manifest.json" else src.read(info.filename))
                dst.writestr(info, raw)
        validate_cbx(temp, check_crc=True)
        os.replace(path, backup)
        try:
            os.replace(temp, path)
            validate_cbx(path, check_crc=False)
        except Exception:
            path.unlink(missing_ok=True)
            os.replace(backup, path)
            raise
        backup.unlink(missing_ok=True)
        return manifest
    finally:
        temp.unlink(missing_ok=True)
