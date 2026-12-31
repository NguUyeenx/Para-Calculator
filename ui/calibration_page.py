"""Feature-specific page composition; callbacks remain on the controller shell."""
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QColorDialog, QComboBox,
    QDoubleSpinBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
    QFileDialog, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QProgressBar,
    QPushButton, QScrollArea, QSlider, QSpinBox, QStackedWidget, QSystemTrayIcon, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget
)
from ui.theme import STYLESHEET
from core.ballistics import ABILITY_GROUPS, MAP_DATA, THROW_MODES
from ui.tactical_cards import TacticalCardWidget, MapPickerDialog, AgentPickerDialog
from ui.ability_dock import AbilityDockWidget
from ui.tactical_hub import MapCarouselWidget, AgentSectionWidget, TacticalSkillDockWidget
from ui.hotkey_widget import HotkeyRecorderWidget
from core.tactical_catalog import get_agent_for_ability, get_abilities_for_agent, get_agent_info

from ui.page_widgets import label, card
from ui.responsive_page import ResponsivePage
from ui.action_labels import ACTION_LABELS, DEPRECATED_MANUAL_ACTIONS


def choose_game_settings_directory(window):
    chosen = QFileDialog.getExistingDirectory(
        window, 'Chọn thư mục Config hoặc thư mục chứa RiotUserSettings.ini',
        window.controller.config['game_settings_directory'])
    if chosen:
        window._safe(window.controller.update_config, game_settings_directory=chosen)


def build_page(window):
    self = window
    page = ResponsivePage()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 2, 0)
    layout.setSpacing(12)

    columns = QHBoxLayout()
    page.set_columns(columns)
    columns.setSpacing(10)
    alignment, left = card('CĂN CHỈNH RADAR & ĐỘ NHẠY CHUỘT')
    left.setAlignment(Qt.AlignmentFlag.AlignTop)
    left.setSpacing(8)

    self.game_settings_button = QPushButton('Đồng bộ setting game')
    self.game_settings_button.clicked.connect(
        lambda: self.controller.game_settings_sync_requested.emit())
    left.addWidget(self.game_settings_button)
    self.game_settings_status = label('', 'Muted', wrap=True)
    left.addWidget(self.game_settings_status)
    self.game_settings_profile = QComboBox()
    self.game_settings_profile.activated.connect(lambda index: self._safe(
        self.controller.update_config, game_settings_profile=self.game_settings_profile.itemData(index)))
    left.addWidget(self.game_settings_profile)
    directory_row = QHBoxLayout()
    self.game_settings_directory_button = QPushButton('Chọn thư mục cấu hình…')
    self.game_settings_directory_button.setToolTip('Chọn thư mục Config hoặc thư mục chứa RiotUserSettings.ini.')
    self.game_settings_directory_button.clicked.connect(lambda: choose_game_settings_directory(self))
    directory_row.addWidget(self.game_settings_directory_button)
    self.game_settings_default_button = QPushButton('Dùng mặc định')
    self.game_settings_default_button.clicked.connect(
        lambda: self._safe(self.controller.update_config, game_settings_directory=''))
    directory_row.addWidget(self.game_settings_default_button)
    left.addLayout(directory_row)
    self.game_settings_directory_label = label('', 'Muted', wrap=True)
    self.game_settings_directory_label.setTextFormat(Qt.TextFormat.PlainText)
    left.addWidget(self.game_settings_directory_label)
    self.minimap_setup_button = QPushButton('Nhận diện minimap (thử nghiệm)')
    self.minimap_setup_button.clicked.connect(lambda: self.controller.minimap_setup_requested.emit())
    left.addWidget(self.minimap_setup_button)
    self.minimap_setup_status = label('', 'Muted', wrap=True)
    left.addWidget(self.minimap_setup_status)
    left.addWidget(label('Đọc giá trị đã lưu trong file VALORANT; không tự căn vùng minimap. '
                        'Chỉ cập nhật sensitivity/zoom khi bấm Đồng bộ; không tự cập nhật nền.', 'Muted', wrap=True))

    calib_row = QHBoxLayout()
    calib_row.setSpacing(8)
    self.calibration_toggle = QCheckBox()
    self.calibration_toggle.toggled.connect(lambda value: self._safe(self.controller.update_config, calibration_mode=value))
    calib_lbl = label('Hiện vòng căn chỉnh radar trên overlay', wrap=True)
    self.calibration_guide_label = calib_lbl
    calib_lbl.setCursor(Qt.CursorShape.PointingHandCursor)
    calib_lbl.mousePressEvent = lambda _: self.calibration_toggle.toggle()
    calib_row.addWidget(self.calibration_toggle)
    calib_row.addWidget(calib_lbl, 1)
    left.addLayout(calib_row)

    left.addWidget(label('CĂN NHANH THEO ĐỘ PHÂN GIẢI (PRESETS):', 'Section', wrap=True))
    preset_grid = QGridLayout()
    preset_grid.setSpacing(6)
    presets = [
        ('1080p FHD', 240.0, 232.0, 139.0),
        ('1440p 2K', 320.0, 310.0, 185.0),
        ('4K UHD', 480.0, 464.0, 278.0),
        ('4:3 Stretch', 180.0, 206.0, 124.0),
    ]
    for idx, (name, cx, cy, rad) in enumerate(presets):
        btn = QPushButton(name)
        btn.setObjectName('Segment')
        btn.setFixedHeight(26)
        btn.setToolTip(f'Căn nhanh theo chuẩn {name}: X={cx}, Y={cy}, R={rad}')
        btn.clicked.connect(lambda _, x=cx, y=cy, r=rad: self._apply_radar_preset(x, y, r))
        r, c = divmod(idx, 2)
        preset_grid.addWidget(btn, r, c)
    left.addLayout(preset_grid)

    form = QFormLayout()
    form.setVerticalSpacing(6)
    form.setHorizontalSpacing(10)
    form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
    form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.DontWrapRows)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    self.calibration_inputs = {}
    fields = [
        ('sensitivity', 'Độ nhạy chuột in-game', 0.001, 10.0, 3),
        ('center_x', 'Tọa độ tâm radar X (px)', 0, 8000, 1),
        ('center_y', 'Tọa độ tâm radar Y (px)', 0, 8000, 1),
        ('circle_radius', 'Bán kính radar (px)', 10, 2000, 1)
    ]
    for key, title, low, high, decimals in fields:
        field = QDoubleSpinBox()
        field.setRange(low, high)
        field.setDecimals(decimals)
        field.setFixedHeight(26)
        field.setMinimumWidth(110)
        field.valueChanged.connect(lambda val, k=key: self._safe(self.controller.update_config, **{k: val}))
        self.calibration_inputs[key] = field
        form.addRow(label(title), field)

    self.monitor_selector = QComboBox()
    self.monitor_selector.setFixedHeight(26)
    self.monitor_selector.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    self.monitor_selector.setMinimumContentsLength(8)
    self.monitor_selector.activated.connect(lambda index: self._safe(
        self.controller.update_config, monitor_name=self.monitor_selector.itemData(index)))
    form.addRow(label('Màn hình hiển thị'), self.monitor_selector)
    left.addLayout(form)
    self.monitor_description = label('', 'Muted', wrap=True)
    left.addWidget(self.monitor_description)
    left.addStretch(1)
    columns.addWidget(alignment, 1)

    # Hotkeys Card
    shortcuts, right = card('PHÍM TẮT ĐIỀU KHIỂN (HOTKEYS)')
    right.setAlignment(Qt.AlignmentFlag.AlignTop)
    right.setSpacing(8)
    tip = label('Nhấp vào ô phím rồi bấm phím bất kỳ (hoặc nút chuột) để gán tức thì. ESC để hủy · Backspace để xóa.', 'Muted', wrap=True)
    tip.setStyleSheet("font-family: 'Segoe UI'; font-size: 11px; color: #94a3b8; margin-bottom: 2px;")
    right.addWidget(tip)

    shortcut_form = QFormLayout()
    shortcut_form.setVerticalSpacing(5)
    shortcut_form.setHorizontalSpacing(10)
    shortcut_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
    shortcut_form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.DontWrapRows)
    shortcut_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    shortcut_form.setContentsMargins(0, 0, 4, 0)

    self.binding_inputs = {}
    for action, title in ACTION_LABELS.items():
        field = HotkeyRecorderWidget()
        field.key_changed.connect(lambda k, act=action: self._on_hotkey_changed(act, k))
        self.binding_inputs[action] = field
        shortcut_form.addRow(label(title), field)

    right.addLayout(shortcut_form)

    apply = QPushButton('Áp dụng phím tắt')
    apply.setFixedHeight(28)
    apply.clicked.connect(self._apply_bindings)
    right.addWidget(apply)
    right.addStretch(1)
    columns.addWidget(shortcuts, 1)

    layout.addLayout(columns, 1)

    bottom_bar = QHBoxLayout()
    bottom_bar.setContentsMargins(4, 4, 4, 0)
    hint = label('Mọi thay đổi căn chỉnh và phím tắt được tự động áp dụng tức thì.', 'Muted')
    bottom_bar.addWidget(hint)
    bottom_bar.addStretch()
    save = QPushButton('Lưu cấu hình')
    save.setObjectName('Primary')
    save.setFixedSize(130, 32)
    save.clicked.connect(self._save_settings)
    bottom_bar.addWidget(save)
    layout.addLayout(bottom_bar)

    QApplication.instance().screenAdded.connect(self._populate_monitors)
    QApplication.instance().screenRemoved.connect(self._populate_monitors)
    return page
