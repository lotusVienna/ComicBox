from __future__ import annotations
import hashlib, hmac, os, time
from fastapi import APIRouter, HTTPException, Response, Request
from pydantic import BaseModel, Field
router = APIRouter(prefix="/api/admin", tags=["admin"])
COOKIE_NAME = "comicbox_admin"
SESSION_TTL = 8 * 60 * 60
class LoginPayload(BaseModel):
    password: str = Field(min_length=1, max_length=256)
def _password() -> str:
    return os.environ.get("COMICBOX_ADMIN_PASSWORD", "")
def _secret() -> bytes:
    return (os.environ.get("COMICBOX_ADMIN_SECRET", "") or _password()).encode("utf-8")
def _signature(payload: str) -> str:
    return hmac.new(_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
def _valid_session(token: str | None) -> bool:
    if not token or not _secret() or not _password(): return False
    try: timestamp, signature = token.split(".", 1); issued = int(timestamp)
    except (ValueError, AttributeError): return False
    now = int(time.time())
    return issued <= now and now-issued <= SESSION_TTL and hmac.compare_digest(signature, _signature(timestamp))
def require_admin(request: Request):
    if not _valid_session(request.cookies.get(COOKIE_NAME)):
        raise HTTPException(status_code=401, detail="需要管理员登录")
@router.get("/status")
def admin_status(request: Request):
    return {"configured": bool(_password()), "authenticated": _valid_session(request.cookies.get(COOKIE_NAME)), "session_ttl_seconds": SESSION_TTL}
@router.post("/login")
def admin_login(payload: LoginPayload, response: Response):
    expected=_password()
    if not expected: raise HTTPException(status_code=503, detail="管理员密码尚未配置")
    if not hmac.compare_digest(payload.password.encode(), expected.encode()): raise HTTPException(status_code=401, detail="密码错误")
    timestamp=str(int(time.time()))
    response.set_cookie(COOKIE_NAME, f"{timestamp}.{_signature(timestamp)}", max_age=SESSION_TTL, httponly=True, secure=os.environ.get("COMICBOX_ADMIN_COOKIE_SECURE","0")=="1", samesite="strict", path="/")
    return {"ok":True,"expires_in":SESSION_TTL}
@router.post("/logout")
def admin_logout(response: Response):
    response.delete_cookie(COOKIE_NAME,path="/",httponly=True,samesite="strict")
    return {"ok":True}
