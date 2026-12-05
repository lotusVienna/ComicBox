from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .config import settings

router = APIRouter(prefix="/api/admin", tags=["admin"])
COOKIE_NAME = "comicbox_admin_device"
MAGIC_LINK_TTL = 10 * 60
DEFAULT_DEVICE_TTL = 30 * 24 * 60 * 60


class EmailPayload(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class VerifyPayload(BaseModel):
    token: str = Field(min_length=40, max_length=200)


def _db_path() -> Path:
    return settings.database_path


def _connect() -> sqlite3.Connection:
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS admin_magic_links (
        token_hash TEXT PRIMARY KEY, email TEXT NOT NULL, expires_at INTEGER NOT NULL,
        created_at INTEGER NOT NULL, used_at INTEGER)""")
    db.execute("""CREATE TABLE IF NOT EXISTS admin_login_rate (
        rate_key TEXT PRIMARY KEY, window_started_at INTEGER NOT NULL, attempts INTEGER NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS admin_devices (
        device_id TEXT PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE,
        label TEXT NOT NULL, user_agent TEXT NOT NULL,
        created_at INTEGER NOT NULL, last_seen_at INTEGER NOT NULL,
        expires_at INTEGER NOT NULL, revoked_at INTEGER)""")
    return db


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _admin_email() -> str:
    return os.environ.get("COMICBOX_ADMIN_EMAIL", "").strip().casefold()


def _resend_configured() -> bool:
    return bool(os.environ.get("RESEND_API_KEY") and os.environ.get("RESEND_FROM_EMAIL"))


def _device_ttl() -> int:
    try:
        days = int(os.environ.get("COMICBOX_DEVICE_TOKEN_DAYS", "30"))
    except ValueError:
        days = 30
    return max(1, min(days, 90)) * 24 * 60 * 60


def _secure_cookie() -> bool:
    return os.environ.get("COMICBOX_ADMIN_COOKIE_SECURE", "0").strip() == "1"


def _send_email(to_email: str, link: str) -> None:
    api_key = os.environ.get("RESEND_API_KEY", "")
    from_email = os.environ.get("RESEND_FROM_EMAIL", "")
    payload = {
        "from": from_email,
        "to": [to_email],
        "subject": "ComicBox Admin 登录验证",
        "html": (
            '<div style="font-family:Arial,sans-serif;max-width:560px;margin:auto">'
            '<h2>ComicBox Admin 登录验证</h2>'
            '<p>有人正在请求登录 ComicBox Admin。点击下面的按钮继续：</p>'
            f'<p><a href="{link}" style="display:inline-block;padding:12px 20px;'
            'background:#2869c7;color:white;text-decoration:none;border-radius:8px">验证并登录</a></p>'
            '<p>此链接 10 分钟内有效，且只能使用一次。如果不是你本人操作，请忽略此邮件。</p>'
            '</div>'
        ),
    }
    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "ComicBox-Admin/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            if response.status not in (200, 201, 202):
                raise RuntimeError(f"Resend HTTP {response.status}")
    except urllib.error.HTTPError as exc:
        detail = exc.read(512).decode("utf-8", "replace")
        raise HTTPException(status_code=502, detail=f"邮件发送失败（Resend {exc.code}）：{detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise HTTPException(status_code=502, detail="无法连接 Resend 邮件服务") from exc


def _current_device(request: Request) -> sqlite3.Row | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    now = int(time.time())
    with _connect() as db:
        row = db.execute(
            "SELECT * FROM admin_devices WHERE token_hash=? AND revoked_at IS NULL AND expires_at>?",
            (_hash(token), now),
        ).fetchone()
        if row:
            db.execute("UPDATE admin_devices SET last_seen_at=? WHERE device_id=?", (now, row["device_id"]))
        return row


def require_admin(request: Request):
    if _current_device(request) is None:
        raise HTTPException(status_code=401, detail="需要验证管理员邮箱")


@router.get("/status")
def admin_status(request: Request):
    device = _current_device(request)
    return {
        "configured": bool(_admin_email() and _resend_configured()),
        "authenticated": device is not None,
        "email_configured": bool(_admin_email()),
        "resend_configured": _resend_configured(),
        "device_ttl_seconds": _device_ttl(),
        "expires_at": device["expires_at"] if device else None,
    }


@router.post("/request-link")
def request_login_link(payload: EmailPayload, request: Request):
    expected = _admin_email()
    if not expected:
        raise HTTPException(status_code=503, detail="尚未配置 COMICBOX_ADMIN_EMAIL")
    if not _resend_configured():
        raise HTTPException(status_code=503, detail="尚未配置 Resend API")
    supplied = payload.email.strip().casefold()
    if not hmac.compare_digest(supplied.encode(), expected.encode()):
        # Do not disclose whether an address is an authorized administrator.
        return {"ok": True, "message": "如果该邮箱已获授权，验证邮件将很快送达。"}

    now = int(time.time())
    client_ip = request.client.host if request.client else "unknown"
    rate_key = _hash(f"{client_ip}:{expected}")
    token = secrets.token_urlsafe(36)
    with _connect() as db:
        rate = db.execute("SELECT window_started_at,attempts FROM admin_login_rate WHERE rate_key=?", (rate_key,)).fetchone()
        if rate and now - rate["window_started_at"] < 900 and rate["attempts"] >= 5:
            raise HTTPException(status_code=429, detail="请求过于频繁，请 15 分钟后再试")
        if not rate or now - rate["window_started_at"] >= 900:
            db.execute("INSERT OR REPLACE INTO admin_login_rate(rate_key,window_started_at,attempts) VALUES(?,?,1)", (rate_key, now))
        else:
            db.execute("UPDATE admin_login_rate SET attempts=attempts+1 WHERE rate_key=?", (rate_key,))
        db.execute("DELETE FROM admin_magic_links WHERE expires_at<? OR used_at IS NOT NULL", (now,))
        db.execute(
            "INSERT INTO admin_magic_links(token_hash,email,expires_at,created_at) VALUES(?,?,?,?)",
            (_hash(token), expected, now + MAGIC_LINK_TTL, now),
        )
    base_url = os.environ.get("COMICBOX_ADMIN_BASE_URL", "").strip() or str(request.base_url).rstrip("/")
    link = f"{base_url.rstrip('/')}/admin/verify?token={token}"
    _send_email(expected, link)
    return {"ok": True, "message": "验证邮件已发送，请检查收件箱。"}


@router.post("/verify")
def verify_login(payload: VerifyPayload, request: Request, response: Response):
    now = int(time.time())
    token_hash = _hash(payload.token)
    raw_device_token = secrets.token_urlsafe(48)
    device_id = str(uuid.uuid4())
    user_agent = request.headers.get("user-agent", "Unknown device")[:300]
    label = user_agent[:120] or "Unknown device"
    with _connect() as db:
        row = db.execute(
            "SELECT email,expires_at,used_at FROM admin_magic_links WHERE token_hash=?",
            (token_hash,),
        ).fetchone()
        if not row or row["used_at"] is not None or row["expires_at"] < now:
            raise HTTPException(status_code=400, detail="验证链接无效、已使用或已过期")
        if not hmac.compare_digest(row["email"].encode(), _admin_email().encode()):
            raise HTTPException(status_code=403, detail="管理员邮箱配置已变更，请重新申请验证邮件")
        db.execute("UPDATE admin_magic_links SET used_at=? WHERE token_hash=? AND used_at IS NULL", (now, token_hash))
        expires_at = now + _device_ttl()
        db.execute(
            "INSERT INTO admin_devices(device_id,token_hash,label,user_agent,created_at,last_seen_at,expires_at) VALUES(?,?,?,?,?,?,?)",
            (device_id, _hash(raw_device_token), label, user_agent, now, now, expires_at),
        )
    response.set_cookie(
        COOKIE_NAME, raw_device_token, max_age=_device_ttl(), httponly=True,
        secure=_secure_cookie(), samesite="strict", path="/",
    )
    return {"ok": True, "expires_at": expires_at, "device_id": device_id}


@router.get("/devices")
def list_devices(request: Request):
    require_admin(request)
    with _connect() as db:
        rows = db.execute(
            "SELECT device_id,label,created_at,last_seen_at,expires_at,revoked_at FROM admin_devices ORDER BY created_at DESC"
        ).fetchall()
    return {"devices": [dict(row) for row in rows]}


@router.delete("/devices/{device_id}")
def revoke_device(device_id: str, request: Request):
    require_admin(request)
    with _connect() as db:
        cur = db.execute("UPDATE admin_devices SET revoked_at=? WHERE device_id=? AND revoked_at IS NULL", (int(time.time()), device_id))
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="设备不存在或已撤销")
    return {"ok": True}


@router.post("/devices/revoke-all")
def revoke_all_devices(request: Request, response: Response):
    require_admin(request)
    with _connect() as db:
        db.execute("UPDATE admin_devices SET revoked_at=? WHERE revoked_at IS NULL", (int(time.time()),))
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="strict", secure=_secure_cookie())
    return {"ok": True}


@router.post("/logout")
def admin_logout(response: Response):
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="strict", secure=_secure_cookie())
    return {"ok": True}
