# ComicBox v0.3.1

Windows CBZ comic reader and library manager.

## v0.3.1 changes (based on the published v0.2.192 source)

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


## 独立阅读器（v0.3.1）

从本版本开始，ComicBox 采用单仓库、双进程/双 EXE 架构：

- `ComicBox.exe`：漫画库、目录索引和管理界面。
- `ComicBoxReader.exe`：独立 CBZ 阅读进程。

从漫画库打开 CBZ 时，会启动独立 Reader 进程；Windows 的 `.cbz` 文件关联也指向 `ComicBoxReader.exe`。两个程序使用同一 Windows 用户配置目录，以共享阅读进度和设置。

运行 `build_windows.bat` 会分别构建两个 EXE。当前拆分阶段复用现有 Reader UI/解码代码，后续再逐步把阅读器实现从 `comicbox/reader.py` 中抽离为独立模块。
