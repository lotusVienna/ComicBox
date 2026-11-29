from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QIODevice
from PySide6.QtNetwork import QLocalSocket, QLocalServer


class SingleInstanceGuard(QObject):
    """Allow only one ComicBox GUI process per Windows user session.

    A second launch sends an activation message to the existing process and exits.
    The same server name is shared by the library and standalone reader executables.
    """

    SERVER_NAME = "ComicBox.SingleInstance.v1"

    def __init__(self, on_activate: Callable[[], None] | None = None, parent=None):
        super().__init__(parent)
        self.on_activate = on_activate
        self.server = QLocalServer(self)
        self.server.newConnection.connect(self._accept_connections)
        self.is_primary = self._start_server()

    @classmethod
    def notify_existing_instance(cls, timeout_ms: int = 500) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(cls.SERVER_NAME, QIODevice.OpenModeFlag.WriteOnly)
        if not socket.waitForConnected(timeout_ms):
            return False
        socket.write(b"ACTIVATE\n")
        socket.flush()
        socket.waitForBytesWritten(timeout_ms)
        socket.disconnectFromServer()
        return True

    def _start_server(self) -> bool:
        if self.server.listen(self.SERVER_NAME):
            return True
        # If a live instance owns the name, never remove its server endpoint.
        if self.notify_existing_instance():
            return False
        # The endpoint is stale (e.g. previous crash); remove it and retry.
        QLocalServer.removeServer(self.SERVER_NAME)
        return self.server.listen(self.SERVER_NAME)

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
