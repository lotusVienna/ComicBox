# ComicBox v0.3.37

- 基于现役 v0.3.36 源码。
- 修复漫画卡片标题过长时换行的问题，改为单行省略号显示，完整标题保留在提示文本中。
- 修复单实例锁：使用 QSharedMemory 原子创建作为进程唯一锁，QLocalServer/QLocalSocket 仅负责通知现有实例激活窗口。
- 第二次启动检测到已有实例后发送 ACTIVATE 消息并退出。
