import zipfile
import sqlite3
import time
from pydantic import BaseModel, Field
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from .config import settings
from .library import get_page, inspect_archive, list_library

app = FastAPI(title="ComicBox Server", version="1.0.0-alpha.2",
              description="Read-only ComicBox library API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8780"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "comicbox-server", "version": app.version}

@app.get("/api/library")
def library(q: str | None = Query(default=None, max_length=200)):
    root = settings.library_root.resolve()
    if not root.is_dir():
        raise HTTPException(status_code=503, detail="漫画目录不可用")
    items = list_library(root, settings.max_archive_entries, settings.database_path)
    if q:
        term = q.casefold()
        items = [item for item in items if term in item["title"].casefold()
                 or term in item["filename"].casefold()]
    return {"count": len(items), "items": items}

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
    return {"ok": True, "page": payload.page}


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


# Serve the bundled web client from the same origin as the API.
WEB_ROOT = Path(__file__).resolve().parent.parent / "web"
if WEB_ROOT.is_dir():
    app.mount("/", StaticFiles(directory=WEB_ROOT, html=True), name="web")
