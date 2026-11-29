# ComicBox v0.3.12

## v0.3.12 — Global toolbar and navigation refinements
- Added a persistent application-level toolbar above Home, Series, and Reader pages, including a Refresh button.
- Ctrl+D hides/shows the global toolbar and page-specific headers together.
- Hid vertical scrollbars in the left-side recent lists and reader volume list; mouse-wheel scrolling remains enabled by native QListWidget behavior.
- Removed the four unused settings-menu actions: direct comic opening, opening an image folder, searching series covers, and uploading series covers.

## v0.3.14 — Historical notes (source baseline documentation)
- Replaced the home layout dropdown with a persistent cycle button: 1:1 → 2:3 → List → 1:1.
- Added the same always-visible search and layout controls to the series header. Search continues to use the local catalog/index.
- Fixed duplicate/overlapping home cards by clearing the previous grid before rebuilding from the last successful in-memory scan result.
- Reflowed cards after window resizing without starting a NAS scan.
- CBX cover loading now prefers the archive's `cover.jpg`; directory cards reuse existing generated cover cache when available.
- Comic cards use the compact four-line metadata presentation and a higher-contrast blue work-site link; duplicate archive-type footer is removed.
- Recent Added context menu now includes open, reveal folder, copy path, favorite toggle, read/unread state, reload cover, and remove from Recent Added. Removal never deletes the archive.
- Removed archive-card context actions for editing metadata and opening the work website.
- Improved metadata dialog spacing, colors, date picker, and field presentation.
- Version bumped to 0.3.14.

# ComicBox v0.3.13

## v0.3.13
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
