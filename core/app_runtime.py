"""One idempotent resource shutdown path, independent of window presentation."""
from PyQt6.QtCore import QObject, pyqtSignal


class AppRuntime(QObject):
    finished = pyqtSignal()

    def __init__(self, controller, overlay=None, drawer=None, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.overlay = overlay
        self.drawer = drawer
        self.closing = False
        self._done = False
        self._closers = []

    def add_closer(self, callback):
        self._closers.append(callback)

    def request_shutdown(self, force=False):
        if self.closing:
            return True
        if not self.controller.settings_service.flush() and not force:
            return False
        self.closing = True
        minimap_setup = getattr(self.controller, 'minimap_setup', None)
        if minimap_setup is not None:
            minimap_setup.close()
        game_settings = getattr(self.controller, 'game_settings_monitor', None)
        if game_settings is not None:
            game_settings.close()
        self.controller.settings_service.discard_pending()
        self.controller.set_marking(False)
        self.controller.set_survey_active(False)
        self.controller.set_running(False)
        monitor = getattr(self.controller, 'spike_monitor', None)
        if monitor is not None:
            monitor.close()
        native = getattr(self.controller, 'native', None)
        if native is not None and hasattr(native, 'close'):
            native.close()
        for window in (self.overlay, self.drawer):
            if window is not None:
                window.close()
        self._finish_when_idle()
        return True

    def _finish_when_idle(self):
        if self._done or not self.closing:
            return
        self._done = True
        for closer in self._closers:
            closer()
        self.finished.emit()

    def cleanup(self):
        return self.request_shutdown(force=True)
