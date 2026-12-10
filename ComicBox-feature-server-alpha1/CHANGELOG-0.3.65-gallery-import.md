# ComicBox 0.3.65 — Gallery import integration

- 保留 ComicBox 后台原有「在线画廊导入」页面和交互，不替换为 GalleryToCbxWeb 自带页面。
- 通过 ComicBox API 桥接原版 GalleryToCbxWeb 的 .NET 8 / Playwright 任务队列、下载、断点状态文件和 CBX 打包。
- GalleryToCbxWeb 仅挂载 `/mnt/MyCloudHome/Comics/ComicBox-Imports` 到容器 `/data`；不再把整个漫画库以读写方式挂载。
- ComicBox 主服务仍以只读方式挂载漫画库。输出目录选择器被限制在 `/library/ComicBox-Imports` 及其子目录。
- CBX 生成后由 ComicBox 自动触发索引刷新。
- 来源未提供的日期和年龄评级保持空值，不虚构日期，也不固定写入 `18+`。
- 当前只声明支持 E-Hentai；ExHentai 需要额外 Cookie / 登录支持，暂不开放。
