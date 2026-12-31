"""Validated live settings with observable, debounced atomic persistence."""
from copy import deepcopy
from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from core.survey_defaults import validate_settings


class SettingsService(QObject):
    status_changed = pyqtSignal()
    save_failed = pyqtSignal(str)

    def __init__(self, store, config, parent=None):
        super().__init__(parent)
        self.store = store
        self.config = validate_settings(deepcopy(config))
        self.dirty = False
        self.last_error = ''
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(self.flush)

    def apply(self, config, persist=True):
        candidate = validate_settings(deepcopy(config))
        if candidate == self.config:
            return
        self.config = candidate
        if persist:
            self.dirty = True
            self._timer.start()
        self.status_changed.emit()

    def flush(self) -> bool:
        self._timer.stop()
        if not self.dirty:
            return True
        try:
            self.store.save_settings(self.config)
        except (OSError, ValueError, TypeError) as exc:
            self.last_error = str(exc)
            self.save_failed.emit(f'Chưa lưu được thiết lập: {exc}')
            self.status_changed.emit()
            return False
        self.dirty = False
        self.last_error = ''
        self.status_changed.emit()
        return True

    def discard_pending(self):
        self._timer.stop()
        self.dirty = False
        self.status_changed.emit()
