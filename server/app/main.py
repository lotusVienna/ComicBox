import os
import zipfile
import sqlite3
import time
import json
import threading
from contextlib import asynccontextmanager
from pydantic import BaseModel, Field
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, FileResponse
from .config import settings
from .admin import router as admin_router, require_admin, account_exists, is_authenticated
from .library import get_page, inspect_archive, classify_comic, _archives, natural_key, find_folder_cover

@asynccontextmanager
async def lifespan(app: FastAPI):
    _ensure_library_tables(settings.database_path)
    # Cached content is available immediately; NAS refresh runs in background.
    _start_library_refresh()
    yield


app = FastAPI(title="ComicBox Server", version="1.0.0-alpha.1",
              description="Read-only ComicBox library API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8780"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.middleware("http")
async def authentication_gate(request: Request, call_next):
    path = request.url.path
    public_paths = {
        "/api/health", "/api/auth/status", "/api/auth/setup",
        "/api/auth/login", "/api/auth/logout",
        "/style.css", "/app.js", "/comicbox-logo.png", "/favicon.ico",
    }
    if path in public_paths or path.startswith("/assets/"):
        return await call_next(request)
    if is_authenticated(request):
        return await call_next(request)
    if path in {"/", "/admin", "/admin/"}:
        auth_file = Path(__file__).resolve().parent.parent / "web" / "auth.html"
        if auth_file.is_file():
            return FileResponse(auth_file)
    if path.startswith("/api/"):
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": "请先登录 ComicBox"}, status_code=401)
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/", status_code=303)


# Persistent library snapshot: the Web UI reads SQLite immediately and never
# waits for a NAS walk. A background worker refreshes the snapshot.
_scan_lock = threading.Lock()
_scan_state = {"running": False, "last_scan": 0.0, "error": None}

def _ensure_library_tables(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(db_path), timeout=10) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS library_cache (
            comic_path TEXT PRIMARY KEY, payload TEXT NOT NULL,
            file_mtime REAL NOT NULL DEFAULT 0, file_size INTEGER NOT NULL DEFAULT 0,
            updated_at REAL NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS library_cache_state (
            id INTEGER PRIMARY KEY CHECK(id=1), last_scan REAL NOT NULL DEFAULT 0,
            scanning INTEGER NOT NULL DEFAULT 0, error TEXT)""")
        db.execute("INSERT OR IGNORE INTO library_cache_state(id,last_scan,scanning,error) VALUES(1,0,0,NULL)")
        db.execute("""CREATE TABLE IF NOT EXISTS reading_progress (
            path TEXT PRIMARY KEY, page INTEGER NOT NULL DEFAULT 1, updated_at REAL NOT NULL)""")

def _cached_library(db_path: Path) -> tuple[list[dict], dict]:
    _ensure_library_tables(db_path)
    with sqlite3.connect(str(db_path), timeout=5) as db:
        rows = db.execute("SELECT payload FROM library_cache ORDER BY comic_path").fetchall()
        state = db.execute("SELECT last_scan,scanning,error FROM library_cache_state WHERE id=1").fetchone()
    items = []
    for (payload,) in rows:
        try:
            items.append(json.loads(payload))
        except (TypeError, json.JSONDecodeError):
            continue
    return items, {"last_scan": float(state[0] or 0), "scanning": bool(state[1]), "error": state[2]}

def _refresh_library_snapshot() -> None:
    if not _scan_lock.acquire(blocking=False):
        return
    db_path = settings.database_path
    try:
        _ensure_library_tables(db_path)
        with sqlite3.connect(str(db_path), timeout=10) as db:
            db.execute("UPDATE library_cache_state SET scanning=1,error=NULL WHERE id=1")
        root = settings.library_root.resolve()
        if not root.is_dir():
            raise RuntimeError(f"漫画目录不可用：{root}")
        # Reuse cached archive metadata when mtime+size are unchanged. The NAS
        # directory tree is checked in the background, but unchanged CBZ/CBX
        # archives are not reopened or decompressed on every server start.
        with sqlite3.connect(str(db_path), timeout=10) as db:
            old_rows = db.execute("SELECT comic_path,payload,file_mtime,file_size FROM library_cache").fetchall()
        old = {}
        for rel, payload, mtime, size in old_rows:
            try:
                old[rel] = (json.loads(payload), float(mtime), int(size))
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
        items = []
        now = time.time()
        for path in _archives(root):
            try:
                st = path.stat()
                rel = path.relative_to(root).as_posix()
                cached = old.get(rel)
                if cached and cached[1] == st.st_mtime and cached[2] == st.st_size:
                    item = dict(cached[0])
                else:
                    item = inspect_archive(path, settings.max_archive_entries, db_path)
                    item["id"] = rel
                    item["_absolute_path"] = str(path)
                    classify_comic(item, rel)
                    item.pop("_absolute_path", None)
                # Progress is small local SQLite data and can change independently
                # of the archive timestamp.
                with sqlite3.connect(str(db_path), timeout=5) as progress_db:
                    progress_row = progress_db.execute(
                        "SELECT page,updated_at FROM reading_progress WHERE path=?",
                        (str(path.resolve()),)).fetchone()
                item["last_page"] = int(progress_row[0]) if progress_row else 0
                item["progress_updated"] = float(progress_row[1]) if progress_row else 0
                items.append((rel, item, st.st_mtime, st.st_size))
            except (OSError, ValueError, zipfile.BadZipFile, KeyError, json.JSONDecodeError):
                continue
        items.sort(key=lambda row: natural_key(row[1].get("title", "")))
        with sqlite3.connect(str(db_path), timeout=30) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM library_cache")
            for rel, item, mtime, size in items:
                db.execute("INSERT OR REPLACE INTO library_cache(comic_path,payload,file_mtime,file_size,updated_at) VALUES(?,?,?,?,?)",
                           (rel, json.dumps(item, ensure_ascii=False), mtime, size, now))
            db.execute("UPDATE library_cache_state SET last_scan=?,scanning=0,error=NULL WHERE id=1", (now,))
            db.commit()
        _scan_state.update(running=False, last_scan=now, error=None)
    except Exception as exc:
        try:
            with sqlite3.connect(str(db_path), timeout=10) as db:
                db.execute("UPDATE library_cache_state SET scanning=0,error=? WHERE id=1", (str(exc),))
        except sqlite3.Error:
            pass
        _scan_state.update(running=False, error=str(exc))
    finally:
        _scan_lock.release()

def _start_library_refresh() -> bool:
    if _scan_state.get("running"):
        return False
    if not _scan_lock.acquire(blocking=False):
        return False
    _scan_lock.release()
    _scan_state["running"] = True
    worker = threading.Thread(target=_refresh_library_snapshot, name="comicbox-library-refresh", daemon=True)
    worker.start()
    return True

@app.get("/api/health")
def health():
    try:
        _, cache_state = _cached_library(settings.database_path)
    except Exception:
        cache_state = {"last_scan": 0, "scanning": False, "error": None}
    return {"status": "ok", "service": "comicbox-server", "version": app.version,
            "library_scanning": cache_state["scanning"], "library_last_scan": cache_state["last_scan"]}

@app.get("/api/library")
def library(q: str | None = Query(default=None, max_length=200)):
    root = settings.library_root.resolve()
    if not root.is_dir():
        raise HTTPException(status_code=503, detail="漫画目录不可用")
    items, cache_state = _cached_library(settings.database_path)
    if not items and not cache_state["scanning"]:
        _start_library_refresh()
        cache_state["scanning"] = True
    if q:
        term = q.casefold()
        items = [item for item in items if term in str(item.get("title", "")).casefold()
                 or term in str(item.get("filename", "")).casefold()
                 or term in str(item.get("category", "")).casefold()]
    return {"count": len(items), "items": items, "scanning": cache_state["scanning"],
            "cache_updated_at": cache_state["last_scan"], "scan_error": cache_state["error"]}

@app.post("/api/library/refresh")
def refresh_library():
    started = _start_library_refresh()
    items, cache_state = _cached_library(settings.database_path)
    return {"ok": True, "started": started, "scanning": True, "cached_count": len(items),
            "cache_updated_at": cache_state["last_scan"]}

class ProgressUpdate(BaseModel):
    page: int = Field(ge=1, le=100000)


@app.put("/api/comics/{comic_id:path}/progress")
def save_progress(comic_id: str, payload: ProgressUpdate):
    root = settings.library_root.resolve()
    candidate = (root / comic_id).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        raise HTTPException(status_code=404, detail="漫画不存在")
    if not candidate.is_file() or candidate.suffix.lower() not in {".cbz", ".cbx"}:
        raise HTTPException(status_code=404, detail="漫画不存在")
    db_path = settings.database_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(db_path), timeout=10) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS reading_progress (
            path TEXT PRIMARY KEY, page INTEGER NOT NULL DEFAULT 1,
            updated_at REAL NOT NULL)""")
        db.execute("""INSERT INTO reading_progress(path,page,updated_at) VALUES(?,?,?)
            ON CONFLICT(path) DO UPDATE SET page=excluded.page,updated_at=excluded.updated_at""",
            (str(candidate), payload.page, time.time()))
    # Keep the persistent library snapshot in sync without rescanning the NAS.
    try:
        rel = candidate.relative_to(root).as_posix()
        with sqlite3.connect(str(db_path), timeout=5) as db:
            row = db.execute("SELECT payload FROM library_cache WHERE comic_path=?", (rel,)).fetchone()
            if row:
                cached = json.loads(row[0])
                cached["last_page"] = payload.page
                cached["progress_updated"] = time.time()
                db.execute("UPDATE library_cache SET payload=?,updated_at=? WHERE comic_path=?",
                           (json.dumps(cached, ensure_ascii=False), time.time(), rel))
    except (sqlite3.Error, json.JSONDecodeError):
        pass
    return {"ok": True, "page": payload.page}



@app.get("/api/folders/{folder:path}/cover")
def folder_cover(folder: str):
    root = settings.library_root.resolve()
    cover = find_folder_cover(root, folder)
    if cover is None:
        raise HTTPException(status_code=404, detail="目录封面不存在")
    mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
            ".webp": "image/webp", ".gif": "image/gif", ".bmp": "image/bmp"}.get(
                cover.suffix.lower(), "application/octet-stream")
    return Response(content=cover.read_bytes(), media_type=mime,
                    headers={"Cache-Control": "private, max-age=300",
                             "X-Content-Type-Options": "nosniff"})

@app.get("/api/comics/{comic_id:path}/pages/{page_number}")
def comic_page(comic_id: str, page_number: int):
    if page_number < 1:
        raise HTTPException(status_code=404, detail="页码无效")
    try:
        raw, mime = get_page(settings.library_root.resolve(), comic_id,
                             page_number, settings.max_archive_entries)
        return Response(content=raw, media_type=mime,
                        headers={"Cache-Control": "private, max-age=300",
                                 "X-Content-Type-Options": "nosniff"})
    except (FileNotFoundError, IndexError):
        raise HTTPException(status_code=404, detail="页面不存在")
    except (OSError, ValueError, KeyError, zipfile.BadZipFile):
        raise HTTPException(status_code=422, detail="漫画文件损坏或格式不受支持")


@app.get("/api/comics/{comic_id:path}")
def comic_detail(comic_id: str):
    root = settings.library_root.resolve()
    candidate = (root / comic_id).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        raise HTTPException(status_code=404, detail="漫画不存在")
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="漫画不存在")
    try:
        item = inspect_archive(candidate, settings.max_archive_entries, settings.database_path)
        item["id"] = candidate.relative_to(root).as_posix()
        return item
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        raise HTTPException(status_code=422, detail="漫画文件无法解析") from exc


# Admin foundation: authenticated, read-only system overview.
app.include_router(admin_router)

@app.get("/api/admin/overview")
def admin_overview(request: Request):
    require_admin(request)
    root = settings.library_root
    try:
        stat = root.stat()
        library = {"configured_path": str(root), "available": root.is_dir(), "readable": os.access(root, os.R_OK), "writable": os.access(root, os.W_OK), "device": stat.st_dev}
    except OSError as exc:
        library = {"configured_path": str(root), "available": False, "readable": False, "writable": False, "error": str(exc)}
    try:
        db_path = settings.database_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(db_path), timeout=3) as db:
            db.execute("SELECT 1")
            row = db.execute("SELECT COUNT(*) FROM library_cache").fetchone()
        database = {"available": True, "cached_comics": int(row[0])}
    except (sqlite3.Error, OSError) as exc:
        database = {"available": False, "error": str(exc)}
    _, scan = _cached_library(settings.database_path)
    return {"service":"comicbox-server", "version":app.version, "library":library, "database":database, "scan":scan}

@app.get("/admin")
@app.get("/admin/verify")
def admin_page():
    page = Path(__file__).resolve().parent.parent / "web" / "admin.html"
    if not page.is_file(): raise HTTPException(status_code=404, detail="Admin 页面不存在")
    return FileResponse(page)

# Serve the bundled web client from the same origin as the API.
WEB_ROOT = Path(__file__).resolve().parent.parent / "web"
if WEB_ROOT.is_dir():
    app.mount("/", StaticFiles(directory=WEB_ROOT, html=True), name="web")
