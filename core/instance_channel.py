"""Restricted local activation IPC; payloads can only request showing a window."""
from PyQt6.QtCore import QObject, QCoreApplication, QElapsedTimer, pyqtSignal
from PyQt6.QtNetwork import QLocalServer, QLocalSocket


class InstanceChannel(QObject):
    show_requested = pyqtSignal()

    def __init__(self, identity, parent=None):
        super().__init__(parent)
        self.name = identity + '_activate'
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self._accept)
        self._connections = set()
        self._buffers = {}
        self._window = None
        self._pending = False
        self.show_requested.connect(self._show)

    def start(self):
        # Only the mutex owner calls start; no peer can remove its endpoint.
        QLocalServer.removeServer(self.name)
        if not self.server.listen(self.name):
            raise OSError(self.server.errorString())
        return True

    def _accept(self):
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            self._connections.add(socket)
            self._buffers[socket] = bytearray()
            socket.setReadBufferSize(32)
            socket.readyRead.connect(lambda s=socket: self._read(s))
            socket.disconnected.connect(lambda s=socket: self._release(s))
            if socket.bytesAvailable():
                self._read(socket)

    def _read(self, socket):
        data = self._buffers[socket]
        data.extend(bytes(socket.readAll()))
        if len(data) > 32:
            socket.abort()
            return
        if b'\n' not in data:
            return
        if data == b'show\n':
            self.show_requested.emit()
        socket.disconnectFromServer()

    def _release(self, socket):
        self._connections.discard(socket)
        self._buffers.pop(socket, None)
        socket.deleteLater()

    def set_window(self, window):
        self._window = window
        if self._pending:
            self._show()

    def _show(self):
        self._pending = self._window is None
        if self._window is not None:
            self._window.showNormal()
            self._window.raise_()
            self._window.activateWindow()

    def request_show(self, timeout_ms=1000):
        socket = QLocalSocket(self)
        try:
            timer = QElapsedTimer()
            timer.start()
            while True:
                QCoreApplication.processEvents()
                socket.connectToServer(self.name)
                if socket.waitForConnected(min(100, max(1, timeout_ms - timer.elapsed()))):
                    break
                socket.abort()
                if timer.elapsed() >= timeout_ms:
                    return False
            socket.write(b'show\n')
            socket.flush()
            while socket.bytesToWrite() and timer.elapsed() < timeout_ms:
                QCoreApplication.processEvents()
                socket.waitForBytesWritten(10)
            return socket.bytesToWrite() == 0
        finally:
            socket.disconnectFromServer()
            socket.deleteLater()

    def close(self):
        for socket in tuple(self._connections):
            socket.abort()
        self.server.close()
