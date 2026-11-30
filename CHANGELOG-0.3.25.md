# ComicBox 0.3.25

## 修复工具栏图标打包遗漏
- 修复 `build_windows.bat` 未将 `assets/toolbar` 目录加入主程序和独立 Reader 构建的问题。
- 修复 GitHub Actions 发布工作流遗漏工具栏图标资源的问题。
- 主程序和独立 Reader 均显式打包 `assets/toolbar` 下的 PNG 图标。
- 不修改工具栏布局、图标图形、尺寸、按钮区域或其他功能。
