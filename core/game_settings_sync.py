"""Import saved game settings only on an explicit user request."""
import os
from pathlib import Path

from PyQt6.QtCore import QObject, QRunnable, QThreadPool, pyqtSignal

from core.game_settings import GameSettingsRead, read_game_settings


class _Signals(QObject):
    finished = pyqtSignal(object)


class _ReadTask(QRunnable):
    def __init__(self, root, selected, generation):
        super().__init__()
        self.root, self.selected, self.generation = root, selected, generation
        self.signals = _Signals()

    def run(self):
        try:
            result = read_game_settings(self.root, self.selected) if self.root else GameSettingsRead()
            if result.code == 'OK':
                confirmation = read_game_settings(self.root, result.selected)
                if confirmation.code != 'OK':
                    result = confirmation
                elif (result.settings.sensitivity, result.settings.minimap_zoom) != (
                        confirmation.settings.sensitivity, confirmation.settings.minimap_zoom):
                    result = GameSettingsRead(result.profiles, result.selected, code='CHANGING')
                else:
                    result = confirmation
        except Exception:
            # Never expose raw config contents/paths through exception text.
            result = GameSettingsRead(code='INVALID')
        self.signals.finished.emit((self.generation, result))


class GameSettingsSync(QObject):
    def __init__(self, controller, root=None, parent=None):
        super().__init__(parent)
        self.controller = controller
        base = os.environ.get('LOCALAPPDATA')
        self.default_root = Path(root) if root is not None else (
            Path(base)/'VALORANT/Saved/Config' if base else None)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.busy = self.closed = False
        self.job = None
        self.generation = 0
        self._context = None
        controller.changed.connect(self._configure)
        controller.game_settings_sync_requested.connect(self.request_sync)
        self._configure()

    def _publish(self, text, profiles=None):
        c = self.controller
        profiles = c.game_settings_profiles if profiles is None else profiles
        if (c.game_settings_status, c.game_settings_profiles, c.game_settings_busy) != (text, profiles, self.busy):
            c.game_settings_status, c.game_settings_profiles = text, profiles
            c.game_settings_busy = self.busy
            c.changed.emit()

    def _configure(self):
        custom = self.controller.config['game_settings_directory']
        self.root = Path(custom) if custom else self.default_root
        context = (str(self.root) if self.root else '', self.controller.config['game_settings_profile'])
        if context != self._context:
            root_changed = self._context is not None and context[0] != self._context[0]
            self._context = context
            self.generation += 1
            self._publish('Bấm Đồng bộ setting game để đọc giá trị đã lưu.', () if root_changed else None)

    def request_sync(self):
        if self.closed:
            return
        self._configure()
        if self.busy:
            return
        c = self.controller
        if c.pending is not None or c.marking or c.survey_active:
            self._publish('Hoàn tất khảo sát/lần ném rồi bấm Đồng bộ lại.')
            return
        self.busy = True
        self._publish('Đang đọc setting từ file game…')
        self.job = _ReadTask(self.root, self._context[1], self.generation)
        self.job.signals.finished.connect(self._finished)
        self.pool.start(self.job)

    def _finished(self, payload):
        self.busy = False
        self.job = None
        generation, result = payload
        if self.closed:
            return
        if generation != self.generation:
            self._publish('Nguồn đã thay đổi; bấm Đồng bộ lại.')
            return
        messages = {
            'NOT_FOUND':'Chưa tìm thấy file cấu hình game.',
            'PROFILE_MISSING':'Nguồn đã chọn không còn tồn tại.',
            'SELECT_PROFILE':'Có nhiều nguồn cấu hình; hãy chọn nguồn bên dưới.',
            'INVALID_PROFILE':'Nguồn cấu hình không hợp lệ.',
            'INVALID':'Không đọc được cấu hình hợp lệ hoặc file đang được ghi.',
            'CHANGING':'File cấu hình đang thay đổi; hãy bấm Đồng bộ lại.',
        }
        if result.code != 'OK':
            self._publish(messages.get(result.code, 'Không đọc được cấu hình.') +
                          ' Giữ giá trị calculator hiện tại.', result.profiles)
            return
        c = self.controller
        if c.pending is not None or c.marking or c.survey_active:
            self._publish('Hoàn tất khảo sát/lần ném rồi bấm Đồng bộ lại.', result.profiles)
            return
        settings = result.settings
        changes = dict(sensitivity=settings.sensitivity, minimap_zoom=settings.minimap_zoom)
        if not c.config['game_settings_profile']:
            # Pin the first successful singleton; never silently follow a new account.
            changes['game_settings_profile'] = result.selected
        if any(c.config[key] != value for key, value in changes.items()):
            try:
                c.update_config(**changes)
            except ValueError:
                self._publish('Chưa áp dụng được setting. Giữ giá trị calculator hiện tại.', result.profiles)
                return
        self._publish(f'Đã đồng bộ từ file · Sens {settings.sensitivity:g} · Zoom {settings.minimap_zoom:g}'
                      ' · Chưa bao gồm thay đổi game chưa lưu.', result.profiles)

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.generation += 1
        self.pool.clear()
        self.pool.waitForDone(2000)
