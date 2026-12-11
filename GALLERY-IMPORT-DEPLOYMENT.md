# 在线画廊导入部署说明

## 集成方式

- ComicBox 后台保留原有「在线画廊导入」页面；没有使用 GalleryToCbxWeb 自带的独立网页 UI。
- 页面通过 ComicBox `/api/admin/gallery/*` 接口调用原版 `GalleryToCbxWeb` .NET 8 / Playwright 服务。
- 目前支持 E-Hentai 画廊 URL。ExHentai 需要 Cookie / 登录态支持，当前不开放。

## 写入范围

Compose 将宿主机目录 `/mnt/MyCloudHome/Comics/ComicBox-Imports` 单独映射到下载器容器 `/data`。下载器只能在这个目录内写入；不能访问漫画库其他目录。ComicBox 主服务继续使用 `/mnt/MyCloudHome/Comics:/library:ro`。

首次启动时 Docker Compose 会创建缺失的 bind-mount 目录。建议首次部署前在宿主机确认路径，并确认它确实位于漫画库目录内。

UI 输出路径以 `/library/ComicBox-Imports` 显示，只允许浏览此目录及子目录。不要把整个漫画库挂载为下载器 `/data`。

## 构建

在仓库根目录执行：

```sh
docker compose build comicbox-server gallerytocbx
docker compose up -d comicbox-server gallerytocbx
```

部署前先备份现有 `/mnt/apps/comicbox/data` 与 Compose 配置。此开发包不会自动部署，也不会更改运行中的容器。

## 完成后的行为

下载器在专用输出目录生成并验证 CBX；ComicBox 检测到任务完成后触发一次漫画库索引刷新。阅读库仍只读挂载。
