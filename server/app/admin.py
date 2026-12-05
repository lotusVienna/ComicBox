from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .config import settings

router = APIRouter(prefix="/api/auth", tags=["authentication"])
COOKIE_NAME = "comicbox_session"
DEFAULT_SESSION_DAYS = 30


class SetupPayload(BaseModel):
    username: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=10, max_length=128)


class LoginPayload(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


def _db_path() -> Path:
    return settings.database_path


def _connect() -> sqlite3.Connection:
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS admin_account (
        id INTEGER PRIMARY KEY CHECK(id=1), username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL, password_salt TEXT NOT NULL,
        created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS admin_sessions (
        session_id TEXT PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE,
        label TEXT NOT NULL, created_at INTEGER NOT NULL,
        last_seen_at INTEGER NOT NULL, expires_at INTEGER NOT NULL,
        revoked_at INTEGER)""")
    db.execute("""CREATE TABLE IF NOT EXISTS admin_login_attempts (
        rate_key TEXT PRIMARY KEY, window_started_at INTEGER NOT NULL,
        attempts INTEGER NOT NULL)""")
    return db


def _hash_password(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=64).hex()


def _session_days() -> int:
    try:
        days = int(os.environ.get("COMICBOX_DEVICE_TOKEN_DAYS", "30"))
    except ValueError:
        days = DEFAULT_SESSION_DAYS
    return max(1, min(days, 90))


def _secure_cookie() -> bool:
    return os.environ.get("COMICBOX_ADMIN_COOKIE_SECURE", "0").strip() == "1"


def account_exists() -> bool:
    with _connect() as db:
        return db.execute("SELECT 1 FROM admin_account WHERE id=1").fetchone() is not None


def current_session(request: Request):
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    now = int(time.time())
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    with _connect() as db:
        row = db.execute(
            "SELECT * FROM admin_sessions WHERE token_hash=? AND revoked_at IS NULL AND expires_at>?",
            (token_hash, now),
        ).fetchone()
        if row:
            db.execute("UPDATE admin_sessions SET last_seen_at=? WHERE session_id=?", (now, row["session_id"]))
        return row


def is_authenticated(request: Request) -> bool:
    return current_session(request) is not None


def require_admin(request: Request):
    if not is_authenticated(request):
        raise HTTPException(status_code=401, detail="请先登录 ComicBox")


def _create_session(request: Request, response: Response):
    now = int(time.time())
    raw_token = secrets.token_urlsafe(48)
    session_id = str(uuid.uuid4())
    agent = request.headers.get("user-agent", "Unknown device")[:200]
    expires_at = now + _session_days() * 86400
    with _connect() as db:
        db.execute(
            "INSERT INTO admin_sessions(session_id,token_hash,label,created_at,last_seen_at,expires_at) VALUES(?,?,?,?,?,?)",
            (session_id, hashlib.sha256(raw_token.encode()).hexdigest(), agent[:120], now, now, expires_at),
        )
    response.set_cookie(
        COOKIE_NAME, raw_token, max_age=_session_days() * 86400,
        httponly=True, secure=_secure_cookie(), samesite="strict", path="/",
    )
    return {"ok": True, "expires_at": expires_at, "session_id": session_id}


@router.get("/status")
def auth_status(request: Request, response: Response):
    # This endpoint controls whether a device sees first-time setup or normal login.
    # It must never be served from a browser/proxy cache: another device may have
    # initialized the shared server database since this page was last opened.
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    session = current_session(request)
    initialized = account_exists()
    return {
        "initialized": initialized,
        "authenticated": session is not None,
        "username": None if not initialized else _account_username(),
        "session_days": _session_days(),
        "expires_at": session["expires_at"] if session else None,
    }


def _account_username():
    with _connect() as db:
        row = db.execute("SELECT username FROM admin_account WHERE id=1").fetchone()
    return row["username"] if row else None


@router.post("/setup")
def setup_account(payload: SetupPayload, request: Request, response: Response):
    now = int(time.time())
    salt = secrets.token_bytes(16)
    password_hash = _hash_password(payload.password, salt)
    with _connect() as db:
        if db.execute("SELECT 1 FROM admin_account WHERE id=1").fetchone():
            raise HTTPException(status_code=409, detail="管理员账号已经创建，不能再次初始化")
        db.execute(
            "INSERT INTO admin_account(id,username,password_hash,password_salt,created_at,updated_at) VALUES(1,?,?,?,?,?)",
            (payload.username, password_hash, salt.hex(), now, now),
        )
    return _create_session(request, response)


@router.post("/login")
def login(payload: LoginPayload, request: Request, response: Response):
    now = int(time.time())
    ip = request.client.host if request.client else "unknown"
    rate_key = hashlib.sha256(ip.encode()).hexdigest()
    with _connect() as db:
        attempt = db.execute("SELECT * FROM admin_login_attempts WHERE rate_key=?", (rate_key,)).fetchone()
        if attempt and now - attempt["window_started_at"] < 900 and attempt["attempts"] >= 8:
            raise HTTPException(status_code=429, detail="登录尝试过多，请 15 分钟后再试")
        if not attempt or now - attempt["window_started_at"] >= 900:
            db.execute("INSERT OR REPLACE INTO admin_login_attempts VALUES(?,?,1)", (rate_key, now))
        else:
            db.execute("UPDATE admin_login_attempts SET attempts=attempts+1 WHERE rate_key=?", (rate_key,))
        account = db.execute("SELECT * FROM admin_account WHERE id=1").fetchone()
    if not account:
        raise HTTPException(status_code=409, detail="请先创建管理员账号")
    salt = bytes.fromhex(account["password_salt"])
    candidate = _hash_password(payload.password, salt)
    if not hmac.compare_digest(payload.username.encode(), account["username"].encode()) or not hmac.compare_digest(candidate, account["password_hash"]):
        raise HTTPException(status_code=401, detail="账号或密码错误")
    with _connect() as db:
        db.execute("DELETE FROM admin_login_attempts WHERE rate_key=?", (rate_key,))
    return _create_session(request, response)


@router.post("/logout")
def logout(request: Request, response: Response):
    session = current_session(request)
    if session:
        with _connect() as db:
            db.execute("UPDATE admin_sessions SET revoked_at=? WHERE session_id=?", (int(time.time()), session["session_id"]))
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="strict", secure=_secure_cookie())
    return {"ok": True}


@router.get("/sessions")
def list_sessions(request: Request):
    require_admin(request)
    with _connect() as db:
        rows = db.execute(
            "SELECT session_id,label,created_at,last_seen_at,expires_at,revoked_at FROM admin_sessions ORDER BY created_at DESC"
        ).fetchall()
    return {"sessions": [dict(row) for row in rows]}


@router.delete("/sessions/{session_id}")
def revoke_session(session_id: str, request: Request):
    require_admin(request)
    with _connect() as db:
        cur = db.execute("UPDATE admin_sessions SET revoked_at=? WHERE session_id=? AND revoked_at IS NULL",
                         (int(time.time()), session_id))
    if not cur.rowcount:
        raise HTTPException(status_code=404, detail="会话不存在或已撤销")
    return {"ok": True}


@router.post("/sessions/revoke-all")
def revoke_all_sessions(request: Request, response: Response):
    require_admin(request)
    with _connect() as db:
        db.execute("UPDATE admin_sessions SET revoked_at=? WHERE revoked_at IS NULL", (int(time.time()),))
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="strict", secure=_secure_cookie())
    return {"ok": True}
