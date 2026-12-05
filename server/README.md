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
- 状态 API：`GET /api/admin/status`
- 登录 API：`POST /api/admin/login`
- 概览 API：`GET /api/admin/overview`（需要管理员会话）
- 退出 API：`POST /api/admin/logout`

本版本采用 Resend 无密码邮箱验证登录，不再使用 `COMICBOX_ADMIN_PASSWORD`。登录和设备会话配置见下方 Resend 章节。本阶段只读，不修改 NAS 挂载或漫画目录。

## Admin email sign-in (Resend)

Admin uses passwordless email verification. Configure these variables in the deployment `.env` file (never commit that file):

- `COMICBOX_ADMIN_EMAIL`: the single pre-authorized administrator mailbox.
- `RESEND_API_KEY`: Resend API key.
- `RESEND_FROM_EMAIL`: verified sender, for example `noreply@ledger.lofla.at`.
- `COMICBOX_DEVICE_TOKEN_DAYS`: device session lifetime in days (default 30; maximum 90).
- `COMICBOX_ADMIN_BASE_URL`: externally reachable base URL used in email links, e.g. `http://192.168.1.10:8780`.
- `COMICBOX_ADMIN_COOKIE_SECURE`: set to `1` when Admin is served over HTTPS; keep `0` only for a trusted LAN HTTP deployment.

The email link expires after 10 minutes and is single-use. Each verified browser receives an independent HttpOnly device cookie; only a SHA-256 hash is stored in SQLite. Device sessions expire after the configured fixed lifetime and can be revoked from the Admin device API. The request-link endpoint returns a generic response for non-authorized email addresses and is rate-limited to five requests per 15 minutes per client IP.

The Admin routes are `/admin`, `/admin/verify`, and `/api/admin/*`. The device list is `GET /api/admin/devices`; revoke one device with `DELETE /api/admin/devices/{device_id}`; revoke all sessions with `POST /api/admin/devices/revoke-all`.
