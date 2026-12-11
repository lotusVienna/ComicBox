# ComicBox Web (CBWeb)

CBWeb 是 ComicBox 的统一入口，负责漫画库管理、漫画阅读、管理 API 与在线画廊导入 UI。浏览器只访问 CBWeb；不需要也不应该直接打开 GTB。

## 服务边界

- **CBWeb**：FastAPI + Web UI。管理漫画库、阅读、索引、导入任务界面，并通过内部 API 调用 GTB。
- **GTB**：独立 .NET 8 + Playwright 下载服务。只负责画廊抓取、下载、断点续传和 CBX 打包，不提供用户管理 UI，不发布宿主机端口。
- **服务间认证**：CBWeb 后端请求携带 `X-GTB-Service-Token`。Token 仅存于服务器 `.env` 和容器环境，不会传给浏览器。
- **隔离网络**：GTB 只在 Docker bridge 网络中可被 CBWeb 访问。

## 数据流

1. 用户在 CBWeb 的 Gallery Import 页面提交 E-Hentai 画廊地址。
2. CBWeb 后端校验输入并调用 `http://gtb:8781` 内部 API。
3. GTB 只写入专用 Docker volume `gtb_staging`，任务与断点文件随该 volume 持久化。
4. CBWeb 以只读方式访问 staging，检查 CBX ZIP 完整性及 `manifest.json`。
5. CBWeb 将通过验证的 CBX 原子复制到漫画库内的 `ComicBox-Imports` 目录。
6. CBWeb 刷新自己的漫画库索引。GTB 不拥有正式漫画库写权限。

GTB 停止时，CBWeb 的漫画浏览、管理和阅读仍可继续；只有画廊导入功能暂时不可用。

## 部署（iStoreOS / Docker Compose）

### 1. 准备目录

```sh
mkdir -p /mnt/MyCloudHome/Comics/ComicBox-Imports
```

### 2. 配置环境变量

```sh
cp .env.example .env
```

`.env` 至少需要：

```dotenv
COMICBOX_LIBRARY_PATH=/mnt/MyCloudHome/Comics
COMICBOX_IMPORTS_PATH=/mnt/MyCloudHome/Comics/ComicBox-Imports
GTB_SERVICE_TOKEN=替换成至少32字符的随机密钥
```

生成随机密钥示例：

```sh
openssl rand -hex 32
```

### 3. 启动两个服务

```sh
docker compose pull
docker compose up -d
docker compose ps
docker compose logs -f comicbox-web
```

CBWeb 地址：

`http://<iStoreOS-LAN-IP>:8780`

GTB 没有宿主机端口映射，不能从公网或 LAN 直接访问。

### 4. 更新

CBWeb 与 GTB 分别由各自 GitHub 仓库的 Actions 构建并推送 Docker Hub。更新时：

```sh
docker compose pull
docker compose up -d
```

## Docker Hub / GitHub Actions

### CBWeb 仓库

镜像：`lotusvienna/comicbox-server`

- `main`：测试通过后构建并推送 `latest`、`main`、SHA 标签。
- `web-v*`：测试通过后构建并推送版本标签。
- PR：只运行测试和镜像构建，不推送。

### GTB 仓库

镜像：`lotusvienna/gallerytocbx-web`

- `main`：构建并推送 `latest`、`main`、SHA 标签。
- `gtb-v*`：构建并推送版本标签。
- PR：只构建，不推送。

两个仓库都需要配置 GitHub Actions Secrets：

- `DOCKERHUB_USERNAME`
- `DOCKERHUB_TOKEN`

## 数据和安全边界

- 漫画库 `/library` 对 CBWeb 只读挂载。
- 只有专用子目录 `/library/ComicBox-Imports` 对 CBWeb 可写。
- GTB 不挂载整个漫画库，只挂载 `gtb_staging` 和 `gtb_config` 两个 named volumes。
- GTB staging 对 CBWeb 只读。
- GTB 不映射 `8781` 到宿主机。
- `comicbox_data`、`gtb_staging`、`gtb_config` 都包含持久化数据，禁止随意删除。
- 不要执行 Docker 全局 prune 或递归修改漫画库权限。
- 默认只建议在可信 LAN 使用 CBWeb；不要直接把 8780 暴露到公网。

## 验证边界

源码整理与静态检查不等于部署验收。首次部署前应在 GitHub Actions 完成两个镜像构建，并在测试环境验证：CBWeb 健康检查、GTB Token 鉴权、提交任务、暂停/继续、重启恢复、CBX staging 校验与正式导入。
