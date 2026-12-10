"""SQLite sidecar catalog for fast ComicBox CBX metadata and reading state."""
from __future__ import annotations
import json, sqlite3, time
from pathlib import Path

class ComicCatalog:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self):
        db = sqlite3.connect(str(self.path), timeout=15)
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA busy_timeout=15000")
        return db

    def _init(self):
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS comics (
                path TEXT PRIMARY KEY, comic_id TEXT, file_size INTEGER NOT NULL,
                mtime_ns INTEGER NOT NULL, metadata_json TEXT NOT NULL,
                page_index_json TEXT, last_page INTEGER NOT NULL DEFAULT 0,
                updated_at REAL NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_comics_title ON comics(json_extract(metadata_json, '$.title'))")
            db.execute("""CREATE TABLE IF NOT EXISTS comic_flags (
                path TEXT PRIMARY KEY, is_favorite INTEGER NOT NULL DEFAULT 0,
                is_read INTEGER NOT NULL DEFAULT 0, updated_at REAL NOT NULL)""")

    def get(self, path: str | Path):
        p = Path(path)
        try: st = p.stat()
        except OSError: return None
        with self._connect() as db:
            row = db.execute("SELECT metadata_json, page_index_json, last_page FROM comics WHERE path=? AND file_size=? AND mtime_ns=?", (str(p.resolve()), st.st_size, st.st_mtime_ns)).fetchone()
        if not row: return None
        return {"metadata": json.loads(row[0]), "page_index": json.loads(row[1]) if row[1] else None, "last_page": row[2]}

    def upsert(self, path: str | Path, metadata: dict, page_index: dict | None = None):
        p = Path(path); st = p.stat(); key = str(p.resolve())
        with self._connect() as db:
            db.execute("""INSERT INTO comics(path,comic_id,file_size,mtime_ns,metadata_json,page_index_json,updated_at)
                VALUES(?,?,?,?,?,?,?) ON CONFLICT(path) DO UPDATE SET comic_id=excluded.comic_id,
                file_size=excluded.file_size,mtime_ns=excluded.mtime_ns,metadata_json=excluded.metadata_json,
                page_index_json=excluded.page_index_json,updated_at=excluded.updated_at""",
                (key, metadata.get("comic_id"), st.st_size, st.st_mtime_ns,
                 json.dumps(metadata, ensure_ascii=False), json.dumps(page_index, ensure_ascii=False) if page_index is not None else None, time.time()))

    def set_progress(self, path: str | Path, page: int):
        p = Path(path); st = p.stat(); key = str(p.resolve())
        with self._connect() as db:
            db.execute("UPDATE comics SET last_page=?,updated_at=? WHERE path=? AND file_size=? AND mtime_ns=?", (max(0,int(page)),time.time(),key,st.st_size,st.st_mtime_ns))

    def search_paths(self, query: str):
        """Return indexed archive paths whose path or metadata contains query text."""
        term = f"%{query.strip()}%"
        if not query.strip():
            return []
        with self._connect() as db:
            rows = db.execute(
                "SELECT path FROM comics WHERE path LIKE ? OR metadata_json LIKE ?",
                (term, term),
            ).fetchall()
        return [row[0] for row in rows]

    def get_flags(self, path: str | Path):
        key = str(Path(path).resolve())
        with self._connect() as db:
            row = db.execute("SELECT is_favorite,is_read FROM comic_flags WHERE path=?", (key,)).fetchone()
        return {"favorite": bool(row[0]), "read": bool(row[1])} if row else {"favorite": False, "read": False}

    def set_flags(self, path: str | Path, *, favorite: bool | None = None, read: bool | None = None):
        key = str(Path(path).resolve())
        current = self.get_flags(path)
        if favorite is not None:
            current["favorite"] = bool(favorite)
        if read is not None:
            current["read"] = bool(read)
        with self._connect() as db:
            db.execute("""INSERT INTO comic_flags(path,is_favorite,is_read,updated_at) VALUES(?,?,?,?)
                ON CONFLICT(path) DO UPDATE SET is_favorite=excluded.is_favorite,
                is_read=excluded.is_read,updated_at=excluded.updated_at""",
                (key, int(current["favorite"]), int(current["read"]), time.time()))
        return current
