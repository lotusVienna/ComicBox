from __future__ import annotations
import getpass
import secrets
import time
from .admin import _connect, _hash_password


def main():
    first = getpass.getpass("输入新的管理员密码（至少 10 位）：")
    second = getpass.getpass("再次输入新密码：")
    if len(first) < 10:
        raise SystemExit("密码至少需要 10 位")
    if first != second:
        raise SystemExit("两次输入的密码不一致")
    salt = secrets.token_bytes(16)
    password_hash = _hash_password(first, salt)
    now = int(time.time())
    with _connect() as db:
        account = db.execute("SELECT username FROM admin_account WHERE id=1").fetchone()
        if not account:
            raise SystemExit("尚未初始化管理员账号，请先在网页创建账号")
        db.execute("UPDATE admin_account SET password_hash=?,password_salt=?,updated_at=? WHERE id=1",
                   (password_hash, salt.hex(), now))
        db.execute("UPDATE admin_sessions SET revoked_at=? WHERE revoked_at IS NULL", (now,))
    print("管理员密码已重置，所有设备会话已撤销。请使用新密码重新登录。")


if __name__ == "__main__":
    main()
