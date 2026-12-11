# ComicBox 内置在线画廊导入

本版本把用户上传的 GalleryToCbxWeb 原始 C# 下载核心编译进 ComicBox 镜像。ComicBox 后台原有模拟导入页面保留，API 由 FastAPI 提供，任务执行由同一容器内的 Playwright worker 完成。

- 唯一对外服务：`comicbox-server`，端口 `8780`。
- 内部 worker：`127.0.0.1:8781`，仅容器 loopback 可访问，不发布端口、不创建第二个容器。
- 漫画库根目录保持只读；只有 `ComicBox-Imports` 子目录可写。
- 部署准备、权限、构建和验收命令见 `GALLERY-IMPORT-DEPLOYMENT.md`。
