# ComicBox Server (alpha.1)

A read-only API for browsing existing ComicBox CBZ and CBX archives.

## API

- `GET /api/health`
- `GET /api/library?q=keyword`
- `GET /api/comics/{id}`
- `GET /api/comics/{id}/pages/{page_number}`
- Interactive API docs: `/docs`

Library items keep the original `id` field as the relative archive path for
backward compatibility and add `comic_id` as a persistent UUID for cross-client
features. CBX archives use a valid embedded `metadata.comic_id` on first
registration. CBZ archives receive a server-generated UUID stored in SQLite.
The server identity database also fingerprints archive content, allowing the
UUID to survive a file rename or move within the library. Unchanged files are
cached by path, size, and modification time to avoid hashing the archive on
every library scan.

The identity database is stored at `COMICBOX_DATABASE_PATH` (default
`/data/comicbox-server.sqlite3`). Keep the Docker named volume mounted at
`/data`; deleting that volume will delete server-side identity mappings.

## Local development

```bash
cd server
python -m pip install -r requirements.txt
COMICBOX_LIBRARY_ROOT=/path/to/Comics uvicorn app.main:app --host 127.0.0.1 --port 8780
```

## Security boundary

- The library mount in the supplied Compose file is read-only.
- No archive mutation, upload, rename, or delete endpoints are implemented.
- Keep port 8780 restricted to the trusted home LAN using the router/firewall.
- Do not expose this service directly to the internet.
- User accounts, authorization, write grants, audit logs, reading-progress sync,
  and the browser UI are later phases; this alpha does not claim to implement them.


## Web Alpha 1.5 — Requirements 26–28

See `WEB-ALPHA1-REQUIREMENTS-26-28.md` for desktop scroll-step control, dedicated folder covers, and CBX metadata-aware numeric sorting.

## Docker deployment: configure one library directory

The server supports one library directory in Alpha 1. The host-side directory is
configurable without changing Python source code.

1. In the repository root, copy `.env.example` to `.env`.
2. Edit `COMICBOX_LIBRARY_HOST_PATH` in `.env` to the absolute path of the
   directory containing your CBZ/CBX files on the Docker host.
3. Start or update the service with `docker compose up -d`.

Example:

```dotenv
COMICBOX_LIBRARY_HOST_PATH=/mnt/MyCloudHome/Comics
```

The Compose file mounts that host directory read-only at `/library` inside the
container. `COMICBOX_LIBRARY_ROOT` therefore remains `/library`; it is the
container path, not the NAS/host path. The database remains in the independent
`comicbox_data` Docker volume and is not moved when the library path changes.

For a different NAS share, first mount the share on the Docker host, then set
`COMICBOX_LIBRARY_HOST_PATH` to that mounted directory. The directory must
exist and be readable by Docker. Keep the `:ro` mount option: Alpha 1 is
intentionally read-only.

If `.env` is not created, the Compose file keeps the previous default
`/mnt/MyCloudHome/Comics` for backward compatibility.


## Admin 管理后台（Alpha 1）

- 管理入口：`/admin`
- 认证状态 API：`GET /api/auth/status`
- 首次初始化：`POST /api/auth/setup`；登录：`POST /api/auth/login`
- 概览 API：`GET /api/admin/overview`（需要管理员会话）
- 退出 API：`POST /api/auth/logout`

本版本采用本地管理员账号密码登录。首次部署时在网页创建账号；登录后默认保持 30 天。本阶段只读，不修改 NAS 挂载或漫画目录。

## Admin 本地账号密码认证

- 首次部署打开 `http://服务器IP:8780/`，创建唯一管理员账号和至少 10 位密码。
- 登录后阅读器、漫画 API 与 `/admin` 后台共用登录状态。
- 会话使用 HttpOnly、SameSite=Strict Cookie，默认有效期 30 天；可通过 `COMICBOX_DEVICE_TOKEN_DAYS` 调整（1–90 天）。
- 管理员账号和会话保存在 SQLite 数据库 `/data/comicbox-server.sqlite3`，因此迁移服务器时应备份并恢复 `comicbox_data` 数据卷。
- 忘记密码：执行 `docker exec -it comicbox-server python -m app.admin_cli`，按提示输入新密码。重置会撤销所有已有设备会话。
- 不使用 Resend、邮箱地址或邮件验证。`COMICBOX_ADMIN_COOKIE_SECURE=1` 仅在 HTTPS 部署时启用。
