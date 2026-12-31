"""Visual Spike countdown settings and a frozen ROI preview."""

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (QCheckBox, QDialog, QDoubleSpinBox, QFormLayout,
    QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget)
from ui.responsive_page import ResponsivePage

COLORS = {'green':'#62e69a', 'orange':'#ffb65c', 'red':'#ff6767', 'muted':'#8d9aaf'}


def label(value, name=None):
    widget = QLabel(value)
    widget.setWordWrap(True)
    if name:
        widget.setObjectName(name)
    return widget


def panel(title):
    widget = QFrame()
    widget.setObjectName('Card')
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(14, 12, 14, 12)
    layout.setSpacing(8)
    layout.addWidget(label(title, 'Section'))
    return widget, layout


class SpikePage(ResponsivePage):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.inputs = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 2, 0)
        layout.setSpacing(10)
        layout.addWidget(label('Spike Timer · Đếm ngược 45 giây', 'Title'))
        layout.addWidget(label('Tự động nhận diện biểu tượng Spike trên HUD và đếm ngược không khung nền.', 'Muted'))
        self.enabled_toggle = QCheckBox('Bật tự nhận diện Spike và hiển thị bộ đếm')
        self.enabled_toggle.toggled.connect(lambda enabled: self._apply(enabled=enabled))
        layout.addWidget(self.enabled_toggle)
        status, inner = panel('TRẠNG THÁI NHẬN DIỆN')
        self.countdown_label = label('—')
        self.countdown_label.setStyleSheet('font-family: "Cascadia Code", "Consolas", monospace; font-size: 38px; font-weight: 700;')
        self.state_label = label('')
        self.capture_label = label('', 'Muted')
        self.margin_label = label('', 'Muted')
        for item in (self.countdown_label, self.state_label, self.capture_label, self.margin_label):
            item.setAlignment(Qt.AlignmentFlag.AlignCenter)
            inner.addWidget(item)
        layout.addWidget(status)
        columns = QHBoxLayout()
        self.set_columns(columns)
        columns.setSpacing(10)
        appearance, left = panel('NHẬN DIỆN & VỊ TRÍ')
        colors = QFormLayout()
        colors.setSpacing(6)
        for row in [('match_threshold', 'Ngưỡng nhận diện ban đầu (%)', 40, 98, .01, 1),
            ('orange_at', 'Ngưỡng cảnh báo gỡ đủ (s)', .1, 44.9, 1, 1),
            ('red_at', 'Ngưỡng cảnh báo giữ nửa (s)', .1, 44.8, 1, 1),
            ('hud_x', 'Vị trí ngang (%)', 0, 100, .01, 1),
            ('hud_y', 'Vị trí dọc (%)', 0, 100, .01, 1)]:
            self._input(colors, *row)
        left.addLayout(colors)
        left.addWidget(label('Gỡ đủ cần 7.0s; gỡ từ checkpoint nửa cần 3.5s. Các mốc màu là cảnh báo hỗ trợ.', 'Muted'))
        left.addStretch()
        columns.addWidget(appearance, 1)
        region, right = panel('VÙNG NHẬN DIỆN TRÊN HUD')
        roi = QFormLayout()
        roi.setSpacing(6)
        for row in [('roi_center_x', 'Tâm vùng ngang (%)', 5, 95, .01, 2),
            ('roi_top', 'Mép trên (% chiều cao)', 0, 90, .01, 2),
            ('roi_width', 'Rộng tại 1080p (px)', 21.6, 540, 1/1080, 1),
            ('roi_height', 'Cao tại 1080p (px)', 21.6, 324, 1/1080, 1)]:
            self._input(roi, *row)
        self.keyword = QLineEdit()
        self.keyword.editingFinished.connect(lambda: self._apply(foreground_keyword=self.keyword.text()))
        roi.addRow('Tiêu đề cửa sổ', self.keyword)
        right.addLayout(roi)
        preview = QPushButton('Xem vùng nhận diện gần nhất')
        preview.clicked.connect(self._preview)
        right.addWidget(preview)
        right.addStretch()
        columns.addWidget(region, 1)
        layout.addLayout(columns)
        self.message = label('', 'Muted')
        layout.addWidget(self.message)
        footer = QHBoxLayout()
        self.add_responsive_row(footer)
        reset = QPushButton('Đặt lại bộ đếm')
        reset.clicked.connect(self._reset)
        footer.addWidget(reset)
        footer.addStretch()
        save = QPushButton('Lưu thiết lập Spike')
        save.setObjectName('Primary')
        save.clicked.connect(self._save)
        footer.addWidget(save)
        layout.addLayout(footer)
        controller.changed.connect(self._sync)
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self._telemetry)
        self.timer.start()
        self._sync()

    def _input(self,form,key,title,low,high,factor,decimals):
        field = QDoubleSpinBox()
        field.setRange(low,high)
        field.setDecimals(decimals)
        field.setSingleStep(.1 if key.endswith('_at') else 1)
        field.setKeyboardTracking(False)
        field.setProperty('factor',factor)
        field.valueChanged.connect(lambda value,k=key,f=factor:self._apply(**{k:value*f}))
        self.inputs[key] = field
        form.addRow(title,field)

    def _apply(self,**changes):
        try:
            self.controller.update_spike(**changes)
            self.message.setText('Đã áp dụng; lưu thiết lập để giữ cho lần sau.')
        except (ValueError,OSError,RuntimeError) as exc:
            self.message.setText(str(exc))
            self._sync()

    def _sync(self):
        config = self.controller.config['spike']
        self.enabled_toggle.blockSignals(True)
        self.enabled_toggle.setChecked(config['enabled'])
        self.enabled_toggle.blockSignals(False)
        for key,field in self.inputs.items():
            field.blockSignals(True)
            field.setValue(config[key]/field.property('factor'))
            field.blockSignals(False)
        if not self.keyword.hasFocus():
            self.keyword.setText(config['foreground_keyword'])
        self._telemetry()

    def _telemetry(self):
        enabled = self.controller.config['spike']['enabled']
        clock = self.controller.spike
        remaining = clock.remaining() if enabled else None
        self.countdown_label.setText(f'{remaining:04.1f} s' if remaining is not None else '— — . —')
        color = COLORS[clock.color() if enabled else 'muted']
        self.countdown_label.setStyleSheet(f'font-size:42px; font-weight:700; color:{color};')
        self.state_label.setText(clock.status if enabled else 'Tự nhận diện đang tắt')
        self.capture_label.setText(self.controller.spike_capture_status)
        self.margin_label.setText(f'Dư thời gian gỡ đủ (7s): {remaining-7:+.1f}s · Nếu đã nửa (3,5s): {remaining-3.5:+.1f}s'
            if remaining is not None else 'Chờ biểu tượng Spike đạt ngưỡng nhận diện')

    def _reset(self):
        self.controller.spike.reset()
        self.controller.changed.emit()

    def _save(self):
        try:
            self.controller.save_settings()
            self.message.setText('Đã lưu thiết lập Spike.')
        except (ValueError,OSError) as exc:
            self.message.setText(str(exc))

    def _preview(self):
        monitor = self.controller.spike_monitor
        if monitor is None or monitor.last_rgb is None:
            self.message.setText('Chưa có ảnh. Bật nhận diện và đưa VALORANT ra trước, rồi quay lại xem vùng vừa đọc.')
            return
        rgb = monitor.last_rgb.copy()
        image = QImage(rgb.data,rgb.shape[1],rgb.shape[0],rgb.strides[0],QImage.Format.Format_RGB888).copy()
        dialog = QDialog(self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setWindowTitle('Vùng Spike gần nhất · ảnh đứng hình')
        layout = QVBoxLayout(dialog)
        layout.addWidget(label('Ảnh vùng nhỏ gần nhất, không phải video trực tiếp.'))
        view = QLabel()
        view.setPixmap(QPixmap.fromImage(image).scaled(480,440,Qt.AspectRatioMode.KeepAspectRatio))
        layout.addWidget(view)
        layout.addWidget(label(self.controller.spike_capture_status))
        dialog.open()
