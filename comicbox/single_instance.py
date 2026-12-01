from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QIODevice
from PySide6.QtNetwork import QLocalSocket, QLocalServer
from PySide6.QtCore import QSharedMemory


class SingleInstanceGuard(QObject):
    """Enforce one ComicBox GUI process per Windows user session.

    QSharedMemory is the authoritative process lock. QLocalServer/QLocalSocket
    is used only to notify the primary process that it should activate its window.
    Keeping those responsibilities separate avoids treating a stale or unavailable
    local-server endpoint as proof that no other ComicBox process is running.
    """

    SERVER_NAME = "ComicBox.SingleInstance.v1"
    SHARED_MEMORY_KEY = "ComicBox.SingleInstance.SharedMemory.v1"

    def __init__(self, on_activate: Callable[[], None] | None = None, parent=None):
        super().__init__(parent)
        self.on_activate = on_activate
        self.shared_memory = QSharedMemory(self.SHARED_MEMORY_KEY, self)
        self.server = QLocalServer(self)
        self.server.newConnection.connect(self._accept_connections)

        # Creating the shared segment is an atomic OS-level ownership operation.
        # Unlike a local-server pathname, it cannot be removed by a competing
        # ComicBox process while the owning process is alive.
        self.is_primary = self.shared_memory.create(1)
        if not self.is_primary:
            self.notify_existing_instance()
            return

        if not self.server.listen(self.SERVER_NAME):
            # The shared-memory lock proves we are the only live primary process,
            # so a leftover local-server endpoint can safely be removed.
            QLocalServer.removeServer(self.SERVER_NAME)
            self.server.listen(self.SERVER_NAME)

    @classmethod
    def notify_existing_instance(cls, timeout_ms: int = 1000) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(cls.SERVER_NAME, QIODevice.OpenModeFlag.WriteOnly)
        if not socket.waitForConnected(timeout_ms):
            return False
        socket.write(b"ACTIVATE\n")
        socket.flush()
        socket.waitForBytesWritten(timeout_ms)
        socket.disconnectFromServer()
        return True

    def _accept_connections(self) -> None:
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            if socket is None:
                continue
            socket.readyRead.connect(lambda s=socket: self._read_message(s))
            socket.disconnected.connect(socket.deleteLater)
            if socket.bytesAvailable():
                self._read_message(socket)

    def _read_message(self, socket: QLocalSocket) -> None:
        message = bytes(socket.readAll())
        if b"ACTIVATE" in message and self.on_activate is not None:
            self.on_activate()

    def close(self) -> None:
        if self.server.isListening():
            self.server.close()
            QLocalServer.removeServer(self.SERVER_NAME)
        if self.shared_memory.isAttached():
            self.shared_memory.detach()
