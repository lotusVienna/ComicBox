# ComicBox 内置在线画廊导入 — 单容器部署说明

## 架构

- 用户只访问 ComicBox `:8780`，并继续使用 ComicBox 后台原有「在线画廊导入」页面。
- 原始 `GalleryToCbxWeb` C# / .NET 8 / Playwright 下载核心被编译进 ComicBox 镜像。
- 启动时由同一个容器的 entrypoint 启动内部 worker，worker 只监听 `127.0.0.1:8781`；不创建第二个容器、不发布第二个端口、不使用 Docker 服务发现。
- FastAPI 通过容器内 loopback 调用 worker，统一由 ComicBox 页面和 API 管理任务。

## 写入边界

- `/mnt/MyCloudHome/Comics:/library:ro` 保持整个漫画库只读。
- 只有 `/mnt/MyCloudHome/Comics/ComicBox-Imports` 这个专用目录通过嵌套 bind mount 映射为可写目录。
- worker 的 `DATA_DIR=/imports`，只能在该专用目录及其子目录写入。
- 同一宿主机目录同时映射为 `/library/ComicBox-Imports`（供 ComicBox 索引）和 `/imports`（供下载 worker）。
- SQLite 与 worker 设置仍在持久化 `/data` volume，不与下载目录混用。

## 部署前准备

先确认漫画库路径存在，然后只创建专用导入目录。不要对整个漫画库执行递归 chmod/chown：

```sh
mkdir -p /mnt/MyCloudHome/Comics/ComicBox-Imports
chown 10001:10001 /mnt/MyCloudHome/Comics/ComicBox-Imports
chmod 0750 /mnt/MyCloudHome/Comics/ComicBox-Imports
```

如果宿主机文件系统不支持 POSIX ownership，请按 iStoreOS 实际挂载方式设置 ACL/权限；不要扩大到父级漫画库目录。

## GitHub Actions 构建上下文

`.github/workflows/docker.yml` 使用仓库根目录 `context: .`，Dockerfile 保持 `file: ./server/Dockerfile`。这是必要配置：Dockerfile 从仓库根目录引用 `server/` 与 `gallerytocbx/`，不能将 `./server` 作为构建上下文。

## 构建和启动

在包含本文件的项目根目录执行：

```sh
docker compose config -q
docker compose build comicbox-server
docker compose up -d comicbox-server
docker compose ps
```

这是一个服务定义、一个容器。不要再部署旧方案中的 `gallerytocbx` 服务，也不要发布 8781 端口。

## 检查

```sh
docker logs --tail 100 comicbox-server
curl -fsS http://127.0.0.1:8780/api/health

docker exec comicbox-server sh -c 'python - <<"PY"
import urllib.request
r=urllib.request.urlopen("http://127.0.0.1:8781/api/state", timeout=3)
print(r.status, r.read(300).decode())
PY'
```

预期：容器健康；ComicBox 页面能显示「导入引擎已连接」；容器内 8781 可访问，但宿主机没有 8781 映射端口。

## 注意

- 目前原始下载器仅支持 E-Hentai 画廊页面，不能据此认为 ExHentai 或其他站点已支持。
- Playwright/Chromium 需要访问目标站点的网络；站点限流、验证码、Cookie 或地区访问限制仍可能影响任务。
- 本包没有在 iStoreOS 实机上构建 Docker 镜像或执行真实画廊下载。必须先部署验收，再宣布端到端完成。
- 未知发布日期保持空值；未知年龄评级不再自动标成 `18+`。
