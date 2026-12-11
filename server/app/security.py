"""CB Server administrator authentication and encrypted GTB credential storage."""
from __future__ import annotations
import base64, hashlib, hmac, json, os, secrets, sqlite3, time
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

DB_PATH = Path(os.environ.get("COMICBOX_DATABASE_PATH", "/data/comicbox-server.sqlite3"))
SECURITY_DIR = DB_PATH.parent / "security"
KEY_PATH = SECURITY_DIR / "gtb-token.key"
COOKIE_NAME = "comicbox_admin"
SESSION_TTL = 12 * 60 * 60

def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH, timeout=15)
    c.execute("""CREATE TABLE IF NOT EXISTS cb_admin (
        id INTEGER PRIMARY KEY CHECK(id=1), password_hash TEXT NOT NULL,
        must_change INTEGER NOT NULL DEFAULT 1, created_at REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS cb_admin_sessions (
        token_hash TEXT PRIMARY KEY, expires_at REAL NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS gtb_connection (
        id INTEGER PRIMARY KEY CHECK(id=1), base_url TEXT NOT NULL,
        encrypted_token BLOB NOT NULL, encryption_version INTEGER NOT NULL DEFAULT 1,
        connected_at REAL, last_checked_at REAL, connection_status TEXT NOT NULL DEFAULT 'unpaired')""")
    c.commit()
    return c

def _password_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return "pbkdf2_sha256$310000$" + base64.urlsafe_b64encode(salt).decode() + "$" + base64.urlsafe_b64encode(digest).decode()

def verify_password(password: str, encoded: str) -> bool:
    try:
        _, rounds, salt, expected = encoded.split("$")
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.urlsafe_b64decode(salt), int(rounds))
        return hmac.compare_digest(actual, base64.urlsafe_b64decode(expected))
    except Exception:
        return False

def initialize_admin() -> str | None:
    c = _connect()
    row = c.execute("SELECT id FROM cb_admin WHERE id=1").fetchone()
    if row:
        c.close()
        _ensure_key()
        return None
    temp = secrets.token_urlsafe(16)
    c.execute("INSERT INTO cb_admin(id,password_hash,must_change,created_at) VALUES(1,?,?,?)",
              (_password_hash(temp), 1, time.time()))
    c.commit(); c.close()
    _ensure_key()
    return temp

def _ensure_key():
    SECURITY_DIR.mkdir(parents=True, exist_ok=True)
    if not KEY_PATH.exists():
        fd = os.open(KEY_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            os.write(fd, secrets.token_bytes(32))
            os.fsync(fd)
        finally: os.close(fd)
    os.chmod(KEY_PATH, 0o600)
    key = KEY_PATH.read_bytes()
    if len(key) != 32:
        raise RuntimeError("CB Server GTB encryption key is invalid; restore the matching key backup.")

def _key() -> bytes:
    _ensure_key()
    return KEY_PATH.read_bytes()

def encrypt_gtb_token(token: str) -> bytes:
    nonce = secrets.token_bytes(12)
    ciphertext = AESGCM(_key()).encrypt(nonce, token.encode(), b"comicbox-gtb-token-v1")
    return nonce + ciphertext

def decrypt_gtb_token(blob: bytes) -> str:
    return AESGCM(_key()).decrypt(blob[:12], blob[12:], b"comicbox-gtb-token-v1").decode()

def admin_status(token: str | None) -> dict:
    c = _connect()
    row = c.execute("SELECT must_change FROM cb_admin WHERE id=1").fetchone()
    authenticated = False
    if token:
        th = hashlib.sha256(token.encode()).hexdigest()
        session = c.execute("SELECT expires_at FROM cb_admin_sessions WHERE token_hash=?", (th,)).fetchone()
        authenticated = bool(session and session[0] > time.time())
    c.close()
    return {"initialized": bool(row), "authenticated": authenticated,
            "must_change_password": bool(row[0]) if row else True}

def login(password: str) -> str | None:
    c = _connect()
    row = c.execute("SELECT password_hash FROM cb_admin WHERE id=1").fetchone()
    if not row or not verify_password(password, row[0]):
        c.close(); return None
    token = secrets.token_urlsafe(32)
    c.execute("INSERT INTO cb_admin_sessions(token_hash,expires_at) VALUES(?,?)",
              (hashlib.sha256(token.encode()).hexdigest(), time.time()+SESSION_TTL))
    c.commit(); c.close()
    return token

def logout(token: str | None):
    if not token: return
    c = _connect()
    c.execute("DELETE FROM cb_admin_sessions WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),))
    c.commit(); c.close()

def change_password(current: str, new: str):
    if len(new) < 12:
        raise ValueError("管理员密码至少需要 12 个字符")
    c = _connect()
    row = c.execute("SELECT password_hash FROM cb_admin WHERE id=1").fetchone()
    if not row or not verify_password(current, row[0]):
        c.close(); raise ValueError("当前密码不正确")
    c.execute("UPDATE cb_admin SET password_hash=?,must_change=0 WHERE id=1", (_password_hash(new),))
    c.execute("DELETE FROM cb_admin_sessions")
    c.commit(); c.close()

def save_gtb_connection(url: str, token: str):
    if len(token) < 32: raise ValueError("GTB Token 至少需要 32 个字符")
    c = _connect()
    c.execute("""INSERT INTO gtb_connection(id,base_url,encrypted_token,connected_at,last_checked_at,connection_status)
        VALUES(1,?,?,NULL,?,'connected')
        ON CONFLICT(id) DO UPDATE SET base_url=excluded.base_url, encrypted_token=excluded.encrypted_token,
        connected_at=excluded.connected_at,last_checked_at=excluded.last_checked_at,connection_status='connected'""",
        (url.rstrip("/"), encrypt_gtb_token(token), time.time()))
    c.commit(); c.close()

def get_gtb_connection():
    c = _connect()
    row = c.execute("SELECT base_url,encrypted_token,connected_at,last_checked_at,connection_status FROM gtb_connection WHERE id=1").fetchone()
    c.close()
    if not row: return None
    return {"base_url":row[0], "token":decrypt_gtb_token(row[1]), "connected_at":row[2],
            "last_checked_at":row[3], "status":row[4]}

def clear_gtb_connection():
    c = _connect(); c.execute("DELETE FROM gtb_connection WHERE id=1"); c.commit(); c.close()
