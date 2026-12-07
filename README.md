# ComicBox v0.3.57 

## v0.3.39 — 优化模式 C 手动选择入口

- 手动选择目录后，直接显示其下符合模式 A 规则的一级子文件夹。
- 隐藏空目录，保留包含更深层漫画的中间目录；进入后仍按模式 A 浏览。

## v0.3.33 — 修复作品链接颜色与 CBX 最近添加名称

- CBX 最近添加条目按 `漫画名称_自定义名称_卷号或章节号` 显示；缺失字段自动省略，缺少元数据时回退为文件名。
- CBZ 最近添加条目继续显示原文件名。
- 作品网页链接调整为更清晰的亮蓝色，保留下划线和外部打开行为。

## v0.3.30 — 移除搜索框放大镜

- 移除首页与系列页面搜索框内的放大镜图标。
- 保留原有搜索输入框、占位提示、清空按钮、实时搜索逻辑及尺寸布局。
- 不改动工具栏其他图标、按钮、侧栏和 Reader 界面。

## v0.3.28 — 搜索框对齐与侧栏宽度统一

- 重绘刷新图标，采用清晰的循环箭头样式。
- 放大工具栏图标与按钮，搜索图标和文字留出更合适的间距。
- 修复 Ctrl+D 显示 / 隐藏顶部工具栏，支持首页和系列页；Reader 页面不显示该工具栏。
- 在工具栏下方增加左右内缩的细分隔线。

## v0.3.25 — 修复工具栏图标打包遗漏

- 修复 Windows 本地构建脚本和 GitHub Actions 发布工作流未将 `assets/toolbar` 图标目录打包的问题。
- 主程序和独立 Reader 均显式包含工具栏 PNG 图标资源。
- 不改变工具栏布局、图标设计、尺寸或交互行为。

## v0.3.24 — 工具栏图标细节优化

基于 0.3.23 工具栏图标修复版，优化设置、刷新图标、悬停提示和视图按钮点击区域。

## v0.3.20 — 智能系列封面管理

**智能系列封面管理（Smart Series Cover Management）** 是 ComicBox 的基础功能，统一负责系列封面的自动发现、手动导入、优先级和显示。

- 自动发现系列文件夹中的命名封面，例如 `<系列名>_cover.webp`、`cover.jpg`、`poster.png`。
- 手动导入图片后，保留原格式并保存为 `<系列名>_cover.<后缀>`；目标文件验证成功、元数据保存后才删除源文件。
- 封面优先级：用户保存的封面 > 系列文件夹自动发现的封面 > CBZ/CBX 内嵌封面。
- 主页卡片创建时同步读取系列封面，避免只依赖后台扫描信号而显示占位图。
- 上传或刷新后更新漫画库显示；保留设置菜单版本号及 F5 刷新功能。
- 若目标目录没有写入/重命名权限，导入会报错，不应提示成功或删除源文件。

## v0.3.17 — 封面路径与 F5 快捷键修复

- 修复手动上传系列封面后的路径键不一致问题，兼容 Windows 路径大小写和规范化差异，确保元数据保存、卡片显示和后台扫描使用同一目录键。
- F5 使用应用级快捷键，在漫画库首页和系列页面均可刷新；独立 Reader 页面不响应。
- 设置菜单版本号继续显示在“检查更新”后面。


## v0.3.15 — 设置菜单、封面上传与 F5 刷新完善

- 图片文件夹可打包为 CBX（默认，ComicBox 原生格式）或 CBZ。
- 设置菜单隐藏幻灯片自动翻页设置入口，阅读器中的幻灯片功能保留。

- Removed the extra application-wide toolbar row that caused Refresh to appear above the page controls.
- Home toolbar order is Search → Cover layout → Refresh → Add Directory → Settings.
- Series toolbar places Refresh immediately after the cover-layout control; it refreshes the library index without adding a separate top row.
- Reader pages do not create or display a library Refresh button.
- Removed the unrequested Ctrl+D toolbar-visibility shortcut; Ctrl+H sidebar behavior and other existing shortcuts remain.
- Kept the hidden vertical scrollbars with native mouse-wheel scrolling and retained removal of the four unused settings actions.

# ComicBox v0.3.14

## v0.3.14
- Added Ctrl+D to hide/show the top toolbar; the preference is saved and restored on next launch.
- Added Ctrl+D to the configurable shortcut settings dialog.
- Fixed Ctrl+H shortcut routing by using application-wide shortcut context; it toggles the left navigation/sidebar on Home, Series, and Reader pages.
- Added right-click actions to both Recent Added lists: open comic, reveal in Explorer, copy path, and remove from Recent Added (without deleting the archive).
- Made Home and Series navigation sidebars resizable with a clearer splitter handle; widths persist between launches.

## v0.3.11
- Homepage display options are limited to 2:3 portrait covers, 1:1 square covers, and list view.
- List/card layout switching rebuilds from the in-memory library index and does not trigger a NAS rescan.
- CBX volume cards show display name, series, page count, archive type, and Tags.
- The right-click menu always includes “打开作品网页”; it is enabled only when the CBX Web field contains a valid HTTP(S) URL.

# ComicBox v0.3.10

Windows CBZ comic reader and library manager.

## v0.3.5 changes (based on the published v0.2.192 source)

### Persistent and incremental library index
- Load the local directory index first and display the last successful library immediately.
- Compare directory modification timestamps in a background worker. Unchanged folders reuse their cached direct CBZ/child-directory listing, while child folders are still checked independently so nested changes are found.
- A changed folder is enumerated again; newly discovered CBZ files enter the recent-added list, and removed CBZ files/directories disappear from the refreshed index.
- A missing cached CBZ forces its containing folder to be enumerated again, even if the NAS timestamp did not change.
- NAS/root access errors abort the current index generation. The previous successful index remains in place and the existing library stays visible.
- Index writes use a temporary file and atomic replacement; the previous index is copied to `directory_index.json.bak` before replacement.
- A malformed index is reported on startup and is not silently replaced by an empty index or automatically followed by a full scan. An explicit Refresh starts a rebuild.
- An unfinished scan never emits or commits a partial directory index.

### Navigation and UI
- Switching A/B/C browse mode automatically starts a background index comparison.
- The series page now has a persistent left-side CBZ list and a Hide List control. `Ctrl+H` toggles it on the series page and in the reader; entering reading mode switches to the reader's own volume list.
- Removed the hidden update button from the status bar and removed status-bar item borders/size grip to eliminate the extra separators near Ready.

### Faster CBZ opening
- ZIP central-directory enumeration now runs in a worker for both Explorer standalone launch and in-app opening. The UI no longer waits synchronously for `ZipFile.namelist()`.
- Page decoding and thumbnail work continue to use background workers.

## Test status
- Python syntax compilation and ZIP integrity are checked when packaging.
- Windows GUI behavior, NAS timestamp behavior, real NAS disconnect/reconnect, PyInstaller build, and perceived startup/opening speed still require testing on the target Windows machine.

## Build
Run `build_windows.bat` on Windows with Python 3 and Inno Setup 6 installed.


## 独立阅读器（v0.3.5）

从本版本开始，ComicBox 采用单仓库、双进程/双 EXE 架构：

- `ComicBox.exe`：漫画库、目录索引和管理界面。
- `ComicBoxReader.exe`：独立 CBZ 阅读进程。

从漫画库打开 CBZ 时，会启动独立 Reader 进程；Windows 的 `.cbz` 文件关联也指向 `ComicBoxReader.exe`。两个程序使用同一 Windows 用户配置目录，以共享阅读进度和设置。

运行 `build_windows.bat` 会分别构建两个 EXE。当前拆分阶段复用现有 Reader UI/解码代码，后续再逐步把阅读器实现从 `comicbox/reader.py` 中抽离为独立模块。


## v0.3.5 Reader startup optimization

- ComicBoxReader is now packaged as PyInstaller `onedir` instead of `onefile`. This avoids extracting the full application bundle into a temporary directory on every CBZ double-click.
- The installer places the Reader runtime under `ComicBoxReader\`, and the library launches that executable.
- Standalone path normalization uses `abspath` rather than `Path.resolve` to avoid unnecessary path resolution against a network share before the window appears.
- This is an architectural startup optimization; actual timing improvement must be measured on the target Windows/NAS environment.


## v0.3.5

- 主程序首页与系列页面左侧栏改为可拖动分隔器，可用鼠标左右调整宽度。
- 分隔线悬停时高亮，首页与系列页面分别记住上次调整的宽度。


## v0.3.5

- 反转 Reader 的 Ctrl + 鼠标滚轮缩放方向：向前滚动放大，向后滚动缩小。


## v0.3.6

- 在主程序设置菜单中新增“将图片文件夹打包为 CBZ”。
- 支持递归收集常见图片格式，按自然文件名顺序写入 CBZ，并保留子目录相对路径。
- 使用 ZIP_STORED，避免对 JPEG/PNG/WebP 等已压缩图片重复压缩；后台打包并显示进度，可取消。


## v0.3.7 — CBX native archive foundation

- Added the ComicBox-native `.cbx` ZIP container with `manifest.json`, `index.json`, original image bytes under `pages/`, and a generated `cover.jpg`.
- Added CBZ-to-CBX conversion from Settings. Conversion runs in a worker, validates the source ZIP and generated CBX, and only then replaces the source CBZ. A same-name CBX is never overwritten.
- CBX metadata schema follows the user's selected fields: Title, Series, CustomName (replacing Volume), Number, Summary, Writer, Source, Date, LanguageISO, image formats, AgeRating, BlackAndWhite, reading direction, PageCount, Characters, Genre, Tags, and Web.
- The library scanner, recent-added list, archive launcher, and standalone reader now recognize `.cbx` alongside `.cbz`.
- CBX v1 stores original page bytes without recompressing images. Page order is natural-sorted and original filenames are retained in the index.

### Current CBX v1 limitations
- Metadata editing UI and SQLite-backed CBX catalog records are not yet implemented. Metadata is currently initialized during conversion; this is the first integration milestone, not the complete CBX roadmap.
- Cover is generated from the first naturally sorted page. Thumbnail cache continues to use the existing ComicBox cache pipeline.
- Windows GUI, NAS rename/rollback behavior, and PyInstaller packaging still require testing on the target Windows machine.

### Test status
- `python -m py_compile comicbox/*.py run.py reader_run.py` — passed.
- `python -m unittest discover -s tests -v` — passed (3 tests).


## v0.3.8 — Installer registry fix
- 修复 CBX 文件关联注册项误放在 `[Run]` 区段导致 Inno Setup 编译失败的问题。
- 将 CBX 注册表项移入 `[Registry]` 区段，启动程序项保留在 `[Run]`。

## v0.3.9 — CBX metadata and catalog integration
- Added a CBX metadata editor for Title, Series, CustomName, Number, Summary, Writer, Source, Date, LanguageISO, AgeRating, BlackAndWhite, reading direction, Characters, Genre, Tags, and Web.
- Format and PageCount are displayed as automatically detected/read-only values.
- Metadata edits rewrite only `manifest.json` into a temporary archive, validate it, and replace the original with a rollback backup retained until validation succeeds.
- Added a SQLite sidecar catalog keyed by absolute path, file size, and nanosecond mtime. It stores manifest metadata, page index, and reading progress.
- CBX reader startup can reuse a matching SQLite page index; stale entries fall back to reading the archive.
- CBX cards now display their actual file type instead of hard-coded `CBZ`; directory status labels use the neutral “本漫画” count.
- SQLite failures are non-fatal to reading; existing JSON reading-progress storage remains the fallback.
- NAS disconnect/reconnect, Windows GUI interaction, installer build, and filesystem-specific atomic rename behavior still require target-machine verification.


## v0.3.10 — CBX metadata workflow and library card improvements
- Metadata archive rewriting and SQLite catalog updates now run in a background QRunnable so the main window remains responsive during large CBX saves.
- `manifest.json` `display_name` is derived from `CustomName` plus an optional `Number`, separated by one space (example: `爱丽儿 01`).
- CBX volume cards show the indexed page count and expose a clickable “打开作品网页” link when `Web` contains an HTTP(S) URL.
- Added library search across indexed archive paths and metadata JSON, covering title/name, characters, genres, and tags. Search results filter matching library folder cards.
- Added home/series cover presentation ratios: 3:5 portrait, 2:3 portrait, and 1:1 square.
- Added regression checks for derived display_name and SQLite metadata search.
- Automated tests pass in the development environment; Windows GUI responsiveness, real NAS performance, and full library search coverage still require target-machine testing.


## v0.3.17 启动索引行为

- 正常启动时优先从 `%APPDATA%\ComicBox\directory_index.json` 和 `library.json` 读取本地目录快照。
- 存在有效索引时，不自动遍历 NAS，也不逐个 stat 漫画文件；最近添加顺序从本地 `library.json` 快照恢复。
- 没有索引时首次添加/启动漫画库会建立完整索引。
- 用户点击“刷新”或添加漫画目录时，才执行目录扫描并更新索引。
- NAS 离线时保留本地快照；扫描失败不会覆盖上一次成功的索引。
- 切换 A/B/C 或卡片显示模式只重绘界面，不触发扫描。


## v0.3.42 修复说明
- 修复 Windows 打包时遗漏 `assets/sidebar`，导致首页、最近阅读、收藏三个导航图标在 EXE 中无法显示的问题。
- `build_windows.bat` 已为 ComicBox 和 ComicBoxReader 两个构建目标添加侧边栏 PNG 资源。


## v0.3.44 需求20：Reader 漫画切换侧栏

Reader 增加左侧漫画列表：主程序启动时使用当前漫画所属漫画库，资源管理器直接启动时使用同目录下的 CBX/CBZ。支持点击切换、Up/Down 切换以及 Ctrl+D 显示/隐藏列表。


## v0.3.46 Reader 修正

- Reader 漫画列表统一限定为当前打开文件所在目录中的 CBX/CBZ，不再显示整个漫画库。
- Reader 支持多窗口并行；主程序仍保持单实例。
- Reader 可直接打开 WEBP 等常见图片文件；安装程序提供可选 WEBP 文件关联。


## v0.3.47 Reader 漫画侧栏封面卡片布局

- Reader 左侧同目录漫画列表采用纵向 2:3 漫画封面比例。
- 封面显示在上方，漫画名称显示在下方并居中；过长名称单行省略。
- 保留悬停提示中的完整漫画名称和路径。
- 保持纵向单列，当前漫画仍然高亮。


## v0.3.48

- 基于 v0.3.47 修复补丁继续发布，保留 Reader 左侧漫画封面卡片布局。
- Reader 侧栏封面使用 2:3 比例，名称居中单行显示，超长名称省略。
- 修复 QListWidget 不支持 setTextAlignment 导致的 Reader 启动异常。
