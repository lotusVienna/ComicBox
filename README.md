# ComicBox

一个轻量级 Windows CBZ 阅读器。第一阶段只专注于：能运行、快速打开 CBZ、流畅翻页。

## 品牌图标

采用用户选定的第 5 款橙色 CB 字母图标。`assets/comicbox.ico` 用于 Windows EXE 图标，`assets/comicbox.png` 用于应用窗口和任务栏图标。

## 当前功能

- 只支持 `.cbz`
- 选择并打开 CBZ 文件；最近打开路径会保存在本机
- 直接从 ZIP 容器读取图片，不解压整个漫画
- 自然排序图片文件名（例如 1、2、10）
- 左右方向键、PageUp/PageDown、空格翻页
- 鼠标滚轮翻页
- 图片适应窗口、F11 全屏
- 底部页面缩略图条：显示当前页附近页面，点击缩略图跳转
- 缩略图大小滑块：可调节缩略图尺寸（64–180 px）
- 仅缓存当前页附近的少量页面
- GitHub Releases 自动检查更新；确认后下载并运行安装程序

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
$env:APP_VERSION = "0.1.0"
ISCC.exe installer\ComicBox.iss
```

安装包输出为 `dist\ComicBox-Setup.exe`。

## 配置 GitHub 自动更新（上传前必须做）

1. 在 GitHub 创建仓库，建议命名为 `ComicBox`。
2. 编辑 `comicbox/config.py`：
   - `GITHUB_OWNER` 改成你的 GitHub 用户名或组织名。
   - `GITHUB_REPO` 改成仓库名。
3. 提交代码并推送。
4. 发布版本时创建并推送版本标签，例如：

```powershell
git tag v0.1.0
git push origin v0.1.0
```

5. GitHub Actions 会自动构建 Windows EXE 和 `ComicBox-Setup.exe`，并创建 GitHub Release。
6. 后续发布 `v0.1.1`、`v0.1.2` 等新标签。已安装的旧版本启动后会检查最新 Release；用户确认后下载 `ComicBox-Setup.exe` 并静默安装。

**注意：** 自动更新仅从配置的 GitHub 仓库 Releases 下载名为 `ComicBox-Setup.exe` 的安装包。请保持仓库公开，或后续再增加 GitHub 私有仓库认证。首次发布必须先有一个 Release，软件才能检测到更新。

## 项目结构

```text
ComicBox/
├── comicbox/
│   ├── main.py
│   ├── reader.py
│   ├── updater.py
│   ├── config.py
│   └── version.py
├── installer/ComicBox.iss
├── .github/workflows/release.yml
├── build_windows.bat
├── requirements.txt
└── run.py
```

## 当前限制

- 只支持 CBZ，不支持 CBR/RAR/PDF。
- 当前按单页阅读，不包含双页跨页模式。
- 自动更新依赖 GitHub Releases 和 Windows 安装程序。
- 发布正式版本前，建议先在一台 Windows 测试机上验证安装、覆盖升级和卸载流程。
