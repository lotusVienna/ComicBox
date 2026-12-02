# ComicBox v0.3.44

## 修复：主程序与独立 Reader 的单实例锁冲突

- 主程序继续使用独立的 `main` 实例锁，保持主程序单实例。
- 独立 Reader 使用 `reader` 实例锁，允许主程序与 Reader 同时运行。
- Reader 自身仍然保持单实例；重复启动 Reader 会通知并激活现有 Reader。
- 修复从主程序点击 CBZ/CBX 后，状态栏提示已打开但 Reader 进程立即退出的问题。

## 验证说明

- 增加源码级回归测试，确认主程序和 Reader 使用不同实例命名空间。
- 需要在 Windows 上编译后验证主程序启动 Reader、Reader 重复启动激活、上下切换漫画等 GUI 行为。
