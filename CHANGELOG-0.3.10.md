# ComicBox v0.3.18

## 修复
- 修复单实例启动崩溃：QLocalSocket / QLocalServer 从错误的 PySide6.QtCore 导入路径改为 PySide6.QtNetwork。
- 在 PyInstaller spec 中显式加入 PySide6.QtNetwork，降低打包时遗漏 Qt Network 模块的风险。

## 验证边界
- 已执行 Python 语法编译检查与 ZIP 完整性检查。
- 当前环境未安装 PySide6，未能进行 Qt 单实例运行测试或 Windows EXE 构建。
