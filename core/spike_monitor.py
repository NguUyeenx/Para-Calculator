"""Foreground-gated screen observations, independent of trajectory input."""

from copy import deepcopy
import time
import pywintypes

from PyQt6.QtCore import QObject, QTimer

from core.screen_capture import ScreenCapture, foreground_title, monitor_geometry
from core.spike_vision import SpikeDetector, detection_rect


class SpikeMonitor(QObject):
    def __init__(self, controller, parent=None, capture=None, title_reader=None, geometry_reader=None):
        super().__init__(parent)
        self.controller = controller
        self.detector = SpikeDetector()
        self.capture = capture  # Lazily allocate native API, never sample on load.
        self.title_reader = title_reader or foreground_title
        self.geometry_reader = geometry_reader or monitor_geometry
        self.last_rgb = None
        self.last_detection = None
        self._settings = None
        self._context = None
        self._reported_error = None
        self._closed = False
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.sample)
        controller.changed.connect(self.configure)
        self.configure()

    def configure(self):
        if self._closed:
            return
        config = self.controller.config['spike']
        geometry = self.controller.geometry
        context = (geometry['monitor_name'], geometry['physical_width'], geometry['physical_height'])
        restart_fields = ('enabled', 'roi_center_x', 'roi_top', 'roi_width', 'roi_height', 'foreground_keyword')
        restart = self._settings is None or context != self._context or any(
            config[key] != self._settings[key] for key in restart_fields)
        if restart:
            self.controller.spike.reset_if_idle()
            self.last_rgb = self.last_detection = None
        self.controller.spike.configure(config)
        self._settings, self._context = deepcopy(config), context
        if config['enabled']:
            if not self.timer.isActive():
                self.timer.start()
        else:
            self.timer.stop()
            self.controller.spike_capture_status = 'Tự nhận diện đang tắt'

    def sample(self):
        self.controller.spike.advance()
        config = self.controller.config['spike']
        if not config['enabled']:
            return
        if self.controller.marking:
            self.controller.spike.pause_observations()
            self.controller.spike_capture_status = 'Tạm đọc ảnh khi đang đánh dấu điểm rơi'
            return
        try:
            if config['foreground_keyword'].casefold() not in self.title_reader().casefold():
                self.controller.spike.pause_observations()
                self.controller.spike_capture_status = f'Chờ cửa sổ {config["foreground_keyword"]} ở phía trước'
                return
            name = self.controller.geometry['monitor_name']
            left, top, width, height = self.geometry_reader(name)
            expected = self.controller.geometry
            if (width, height) != (expected['physical_width'], expected['physical_height']):
                self.controller.spike.reset_if_idle()
                raise ValueError('Độ phân giải màn hình đã đổi; chờ overlay cập nhật')
            x, y, w, h = detection_rect(width, height, config)
            if self.capture is None:
                self.capture = ScreenCapture()
            rgb = self.capture.grab(left+x, top+y, w, h)
            observed_at = time.monotonic()
            detection = self.detector.classify(rgb, config['match_threshold'])
            self.last_rgb, self.last_detection = rgb, detection
            self.controller.spike.observe(detection.kind, observed_at)
            self.controller.spike_capture_status = (
                f'{detection.kind} · khớp hình {detection.score:.1%} / ngưỡng {config["match_threshold"]:.1%}')
            self._reported_error = None
        except (OSError, ValueError, RuntimeError, pywintypes.error) as exc:
            self.controller.spike.pause_observations()
            self.controller.spike_capture_status = f'Lỗi đọc vùng Spike: {exc}'
            if str(exc) != self._reported_error:
                self._reported_error = str(exc)
                self.controller.error.emit(self.controller.spike_capture_status)

    def close(self):
        self._closed = True
        self.timer.stop()
        self.last_rgb = None
