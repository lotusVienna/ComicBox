# ComicBox v0.3.11

## 修复
- 修复单实例启动崩溃：QLocalSocket / QLocalServer 从错误的 PySide6.QtCore 导入路径改为 PySide6.QtNetwork。
- 在 PyInstaller spec 中显式加入 PySide6.QtNetwork，降低打包时遗漏 Qt Network 模块的风险。

## 验证边界
- 已执行 Python 语法编译检查与 ZIP 完整性检查。
- 当前环境未安装 PySide6，未能进行 Qt 单实例运行测试或 Windows EXE 构建。


## UI Refinements (基于 v0.3.10 源码)
- 顶部工具栏提升为应用级全局工具栏，在首页、系列页和阅读页持续显示；可通过原快捷键 Ctrl+D 隐藏/显示。
- 左侧最近添加列表与阅读器系列列表隐藏垂直滚动条，仍支持鼠标滚轮滚动。
- 设置菜单移除“直接打开漫画”“打开图片文件夹”“搜索系列封面”“上传系列封面”四项入口。
