# ComicBox Server

独立的 ComicBox Docker / Web 服务端仓库。Windows 桌面客户端不包含在本仓库中。

## 组成

- `server/`：FastAPI 服务、Web 前端、CBX/CBZ 浏览与管理 API、测试。
- `gallerytocbx/`：原始 GalleryToCbxWeb .NET 8 下载与 CBX 构建程序源码。
- `server/Dockerfile`：多阶段构建，将 FastAPI 与 GalleryToCbxWeb worker 打包为同一个镜像。
- `docker-compose.yml`：从 Docker Hub 拉取已发布镜像的部署配置。
- `.github/workflows/docker.yml`：测试、构建多架构镜像并推送 Docker Hub。

GalleryToCbxWeb 作为 ComicBox Server 容器内部的 loopback worker 运行，不单独暴露公网端口；用户通过 ComicBox Web 管理界面使用导入功能。

## Docker Hub 自动发布

镜像仓库：`lotusvienna/comicbox-server`

GitHub Actions 需要在本仓库配置以下 Actions Repository Secrets：

- `DOCKERHUB_USERNAME`：Docker Hub 用户名。
- `DOCKERHUB_TOKEN`：Docker Hub Access Token（建议使用专用 token，不要使用账户密码）。

推送到 `main`：
- 先运行 `server/` 下的 pytest 测试。
- 测试通过后构建 `linux/amd64` 与 `linux/arm64`。
- 推送分支标签 `main`、提交 SHA 标签，以及默认分支的 `latest` 标签。

推送版本标签（例如 `server-v1.0.0`）：
- 同样先运行测试。
- 构建并推送对应版本标签及 SHA 标签。

Pull Request：
- 运行服务端测试和 Docker 构建检查。
- 不登录 Docker Hub，不推送镜像。

也可以在 GitHub Actions 页面使用 `workflow_dispatch` 手动触发构建检查；手动触发不会推送镜像。

## iStoreOS / Docker 部署

### 1. 准备目录

以下示例使用原漫画库路径。请先确认实际路径，并创建专用导入目录：

```sh
mkdir -p /mnt/MyCloudHome/Comics/ComicBox-Imports
```

### 2. 配置环境变量

```sh
cp .env.example .env
```

根据实际情况修改 `.env`：

```dotenv
COMICBOX_LIBRARY_PATH=/mnt/MyCloudHome/Comics
COMICBOX_IMPORTS_PATH=/mnt/MyCloudHome/Comics/ComicBox-Imports
```

### 3. 拉取并启动

```sh
docker compose pull
docker compose up -d
docker compose ps
docker compose logs -f comicbox-server
```

Web 入口：

`http://<iStoreOS-LAN-IP>:8780`

### 4. 更新

当 GitHub Actions 成功发布 `latest` 后，在服务器执行：

```sh
docker compose pull
docker compose up -d
```

### 数据与权限边界

- 漫画库以只读方式挂载到 `/library`。
- 只有专用 `ComicBox-Imports` 目录挂载为可写，用于 Gallery 导入。
- SQLite 数据库与 Gallery 配置保存在 Docker named volume `comicbox_data`。
- 不要随意删除 `comicbox_data`，其中包含服务端身份映射和配置数据。
- 不要将整个漫画库改为可写，也不要递归修改漫画库权限。
- 默认不要把 8780 端口直接暴露到公网；应限制在可信家庭 LAN 或通过受控反向代理访问。

### 可选：CBX Metadata 写入

默认部署不授予整个漫画库写权限。CBX metadata 编辑 API 默认不会获得写权限。若未来确实需要启用，必须单独设计最小写入范围、先备份漫画库并完成权限审查；当前部署包不提供全库可写的 Compose 覆盖配置。

## 本地测试

```sh
cd server
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -v
```

Docker 构建上下文必须是仓库根目录，因为 `server/Dockerfile` 会同时复制 `server/` 和 `gallerytocbx/`。
