"""Explicit point marking on a frozen minimap; no screenshots are saved."""

import math

from PyQt6.QtCore import QObject, QPointF, QRect, QRectF, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel,
                            QPushButton, QVBoxLayout, QWidget)

from core.survey import make_sample
from core.display_context import DisplayContext


class FrozenMinimap(QWidget):
    point_selected = pyqtSignal(float, float)

    def __init__(self, image, origin, geometry):
        super().__init__()
        self.image = image.copy()
        self.image.setDevicePixelRatio(1)
        self.origin = origin
        self.geometry_data = geometry
        self.selected = None
        self.setMinimumSize(260, 260)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def image_rect(self):
        scale = min(self.width() / self.image.width(), self.height() / self.image.height())
        width, height = self.image.width() * scale, self.image.height() * scale
        return QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)

    def screen_point_at(self, position):
        rect = self.image_rect()
        if not rect.contains(position):
            return None
        return (self.origin[0] + (position.x() - rect.left()) * self.image.width() / rect.width(),
                self.origin[1] + (position.y() - rect.top()) * self.image.height() / rect.height())

    def _view_point(self, x, y):
        rect = self.image_rect()
        return QPointF(rect.left() + (x - self.origin[0]) * rect.width() / self.image.width(),
                       rect.top() + (y - self.origin[1]) * rect.height() / self.image.height())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            point = self.screen_point_at(event.position())
            if point is not None:
                self.point_selected.emit(*point)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor('#0b1019'))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.drawImage(self.image_rect(), self.image)
        geometry = self.geometry_data
        center = self._view_point(geometry['center_x'], geometry['center_y'])
        radius = geometry['circle_radius'] * self.image_rect().width() / self.image.width()
        painter.setPen(QPen(QColor('#62e6c5'), 1.5, Qt.PenStyle.DashLine))
        painter.drawEllipse(center, radius, radius)
        painter.drawLine(center + QPointF(-7, 0), center + QPointF(7, 0))
        painter.drawLine(center + QPointF(0, -7), center + QPointF(0, 7))
        if self.selected is not None:
            point = self._view_point(*self.selected)
            painter.setPen(QPen(QColor('#f7c87a'), 2))
            painter.drawLine(center, point)
            painter.drawEllipse(point, 6, 6)
            painter.drawLine(point + QPointF(-10, 0), point + QPointF(10, 0))
            painter.drawLine(point + QPointF(0, -10), point + QPointF(0, 10))


class LandingDialog(QDialog):
    def __init__(self, controller, image, origin, parent=None):
        super().__init__(parent)
        self.controller = controller
        if controller.pending is None:
            raise ValueError('Không có lần ném đang chờ')
        self.pending = controller.pending
        self.selected = None
        self.setWindowTitle('Đánh dấu điểm rơi thực tế')
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.setModal(True)
        available = QApplication.primaryScreen().availableGeometry()
        self.resize(min(660, available.width() - 60), min(760, available.height() - 80))
        layout = QVBoxLayout(self)
        heading = QLabel(f'Góc ném đã ghi: {self.pending.pitch:+.2f}°')
        heading.setObjectName('Title')
        layout.addWidget(heading)
        help_text = QLabel('Ảnh minimap đã đứng hình. Bấm vào điểm chạm đất đầu tiên của vật ném, rồi xác nhận. Tâm xanh là vị trí người chơi khi ném.')
        help_text.setWordWrap(True)
        layout.addWidget(help_text)
        self.view = FrozenMinimap(image, origin, self.pending.geometry)
        self.view.point_selected.connect(self.select_point)
        layout.addWidget(self.view, 1)
        self.readout = QLabel('Chưa chọn điểm rơi')
        self.readout.setWordWrap(True)
        layout.addWidget(self.readout)
        footer = QHBoxLayout()
        cancel = QPushButton('Hủy đánh dấu · giữ lần ném')
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        self.confirm_button = QPushButton('Xác nhận và lưu lần đo')
        self.confirm_button.setObjectName('Primary')
        self.confirm_button.setEnabled(False)
        self.confirm_button.clicked.connect(self._confirm)
        footer.addWidget(self.confirm_button)
        layout.addLayout(footer)

    def select_point(self, x, y):
        try:
            sample = make_sample(self.pending.pitch, (x, y), self.pending.geometry)
        except ValueError as exc:
            self.readout.setText(str(exc))
            self.selected = None
            self.view.selected = None
            self.confirm_button.setEnabled(False)
            self.view.update()
            return
        self.selected = (x, y)
        self.view.selected = self.selected
        self.view.update()
        self.readout.setText(f'Điểm rơi ({x:.1f}, {y:.1f}) px  ·  Cách tâm {sample["distance_px"]:.2f} px')
        self.confirm_button.setEnabled(True)

    def _confirm(self):
        if self.selected is None:
            return
        try:
            if self.controller.pending is not self.pending:
                raise ValueError('Lần ném đã thay đổi hoặc bị hủy; hãy đóng cửa sổ này')
            self.controller.confirm_landing(*self.selected)
        except (OSError, ValueError) as exc:
            self.readout.setText(f'Chưa lưu được: {exc}. Bạn có thể thử xác nhận lại.')
            return
        self.accept()


class MarkCoordinator(QObject):
    def __init__(self, controller, overlay, window):
        super().__init__(window)
        self.controller = controller
        self.overlay = overlay
        self.window = window
        self.dialog = None
        self._busy = False
        self._restore_window = False
        controller.mark_requested.connect(self.request)

    def request(self):
        if self._busy or self.controller.pending is None:
            return
        self._busy = True
        self.controller.set_marking(True)
        self._restore_window = self.window.isVisible()
        self.overlay.hide()
        self.window.hide()
        # Let the compositor remove our windows before the on-demand grab.
        QTimer.singleShot(120, self._capture)

    def _capture(self):
        try:
            pending = self.controller.pending
            if pending is None:
                raise ValueError('Lần ném đã bị hủy do thay đổi màn hình')
            geometry = pending.geometry
            screen = next((s for index, s in enumerate(QApplication.screens())
                           if DisplayContext.from_screen(s, index).identity == geometry['monitor_name']), None)
            if screen is None:
                raise ValueError('Màn hình của lần ném không còn khả dụng')
            image = screen.grabWindow(0).toImage()
            if image.isNull() or (image.width(), image.height()) != (
                    int(geometry['physical_width']), int(geometry['physical_height'])):
                raise ValueError('Không chụp được minimap ở độ phân giải ban đầu. Kiểm tra chế độ cửa sổ của game.')
            x = math.floor(geometry['center_x'] - geometry['circle_radius'] - 10)
            y = math.floor(geometry['center_y'] - geometry['circle_radius'] - 10)
            size = math.ceil(geometry['circle_radius'] * 2 + 20)
            crop = QRect(x, y, size, size).intersected(image.rect())
            self.dialog = LandingDialog(self.controller, image.copy(crop), (crop.x(), crop.y()), self.window)
            self.dialog.finished.connect(self._finish)
            self.dialog.open()
            self.dialog.raise_()
            self.dialog.activateWindow()
        except (OSError, ValueError, RuntimeError) as exc:
            self._finish()
            self.controller.error.emit(str(exc))

    def _finish(self, *_):
        self.dialog = None
        self._busy = False
        self.controller.set_marking(False)
        if self._restore_window:
            self.window.show()
        self.overlay.set_running(self.controller.running)
        self.controller.notice.emit('Alt+Tab trở lại game để tiếp tục. Giữ nguyên minimap và điều kiện ném.')
