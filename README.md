# ComicBox

当前版本：v0.2.9

## v0.2.9 更新

- 更换为统一的橙色 CB 多尺寸 Windows 图标，EXE、窗口、安装程序和快捷方式使用同一图标源。
- 重做主界面：首页以封面卡片展示已添加的系列。
- 点击系列后，以封面卡片展示每一本 CBZ；优先使用压缩包内的 cover/folder/front 图片，否则使用第一张漫画图片。
- 每本 CBZ 的名称显示在封面下方；相同名称的不同文件仍分别显示。
- 点击 CBZ 卡片进入阅读器；阅读器左侧显示本系列卷列表，可切换卷。
- 阅读器提供返回首页按钮；打开文件、封面管理、阅读模式、适应窗口、全屏和检查更新集中到设置菜单。
- 保留阅读进度、缩略图懒加载、动图播放、连续阅读、封面搜索/上传和卷顺序拖动。


轻量级 Windows 漫画阅读器，支持 CBZ 压缩包和指定文件夹。v0.2.7 固定 48px 缩略图、隐藏底部横向滚动条，并增加手动检查更新按钮。

## v0.2.7 更新

- 新增“打开文件夹”，可选择一个目录并读取其中支持的图片格式。
- 递归扫描所选目录的子文件夹，按自然顺序排列图片文件。
- 文件夹模式支持 JPG、JPEG、PNG、WebP、GIF、BMP；GIF/WebP 动图仍可自动播放。
- 最近打开列表同时记录 CBZ 文件和文件夹。

## v0.2.3 更新

- 缩略图固定为 48px，移除缩略图大小调节滑块。
- 隐藏缩略图区域底部的横向滚动条；仍可通过鼠标滚轮横向浏览缩略图。
- 工具栏增加“检查更新”按钮，点击后检查 GitHub 最新 Release；无更新时明确提示。
- 更新检查改为手动触发，不再启动软件后自动弹出检查窗口。

## v0.2.2 更新

- 支持 500–1000 张图片的 CBZ：打开时只扫描 ZIP 目录，不解码整本漫画。
- 缩略图采用后台线程生成，按横向列表可视区域懒加载，并保存到本地磁盘缓存。
- 缩略图固定为 48px；列表保留全部页面，可滚动到最后一张。
- 左右方向键、PageUp/PageDown、空格和 Backspace 固定用于翻页，不再被缩略图横向滚动条抢走。
- WebP 和 GIF 动图自动播放；离开当前页面后停止动画。缩略图只显示第一帧。
- 静态页面在后台解码，当前页附近预加载，避免一次性解码大量图片。
- EXE、安装程序和桌面快捷方式明确使用 ComicBox 的橙色 CB 图标。

## 支持格式

CBZ 容器及文件夹中的 JPG、JPEG、PNG、WebP、GIF、BMP 图片。动画 WebP/GIF 由 Pillow 解码播放；需要使用本项目的 Windows 打包流程，确保 Pillow 的 WebP 组件一并打包。

## 本地运行（Windows）

需要 Python 3.10 或更新版本。

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

## 打包 EXE

双击 `build_windows.bat`。生成 `dist\ComicBox.exe`。

如需制作安装程序，安装 Inno Setup 6，然后在项目根目录执行：

```powershell
$env:APP_VERSION = "0.2.9"
ISCC.exe installer\ComicBox.iss
```

安装包输出为 `dist\ComicBox-Setup.exe`。

## GitHub 发布

仓库配置位于 `comicbox/config.py`。发布新版本时创建并推送对应 Tag，例如 `v0.2.3`。GitHub Actions 会构建 Windows EXE、安装程序并创建 Release。

自动更新从公开 GitHub Releases 下载 `ComicBox-Setup.exe`。私有仓库尚未配置 API 身份验证。

## 性能说明

缩略图按需加载，不会在打开 CBZ 时同步解码全部图片。缓存目录位于 `%LOCALAPPDATA%\ComicBox\thumbnail_cache`。缓存键包含 CBZ 路径、文件大小、修改时间、成员路径和缩略图基准尺寸；漫画文件变化后会生成新的缓存项。

大量图片和高分辨率动图仍需在目标 Windows 设备上用实际 CBZ 验收。当前开发环境未执行 Windows PyInstaller/Inno Setup 实机打包。


## v0.2.8 系列管理

- 打开父文件夹作为漫画系列，列出其中的 CBZ 文件与子系列文件夹。
- 子文件夹可作为独立子系列进入。
- 支持连续连载与独立 CBZ 两种模式；同一前缀、尾部数字连续的 CBZ 自动建议连续模式。
- 每本 CBZ 单独保存阅读页码。
- 系列列表支持拖放手动排序。
- 支持按系列名称打开图片搜索，并上传保存选定封面。
- 系列设置、封面路径、排序和阅读进度保存在用户 AppData\Roaming\ComicBox\library.json。
