# ComicBox v0.3.40

## 修复：侧边栏导航图标在 Windows EXE 中不显示
- 根因：`sidebar_icon()` 已从 `assets/sidebar/*.png` 读取图标，但 `build_windows.bat` 的两个 PyInstaller 构建命令均未将 `assets/sidebar` 目录打包进 EXE。
- 为主程序 `ComicBox.exe` 和独立阅读器 `ComicBoxReader.exe` 的构建命令增加 `--add-data "assets\\sidebar;assets\\sidebar"`。
- 保留 PNG 图标资源、图标加载代码、需求18品牌标题居中和需求19长路径省略逻辑。
- `ComicBox.spec` 原本已包含 `assets/sidebar`，本次同步检查并保留。
