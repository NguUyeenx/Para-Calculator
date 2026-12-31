"""Feature-specific page composition; callbacks remain on the controller shell."""
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QColorDialog, QComboBox,
    QDoubleSpinBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
    QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QProgressBar,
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

def build_page(window):
    self = window
    page = ResponsivePage()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 2, 0)
    layout.setSpacing(12)

    columns = QHBoxLayout()
    page.set_columns(columns)
    columns.setSpacing(10)

    # Card 1: Color & Reticle
    color_frame, left = card('MÀU SẮC & ĐIỂM NGẮM (COLOR & RETICLE)')
    left.setAlignment(Qt.AlignmentFlag.AlignTop)
    left.setSpacing(10)

    left.addWidget(label('MÀU SẮC CHỦ ĐẠO OVERLAY (THEME COLOR):', 'Section'))
    swatch_layout = QHBoxLayout()
    swatch_layout.setSpacing(8)

    self.color_swatches = {}
    preset_colors = [
        ('#e10600', 'Đỏ Formula'),
        ('#00f5c4', 'Xanh Cyber Cyan'),
        ('#22c55e', 'Xanh Lá Neon'),
        ('#eab308', 'Vàng Volt'),
        ('#a855f7', 'Tím Amethyst'),
    ]
    for hex_code, name in preset_colors:
        btn = QPushButton()
        btn.setFixedSize(38, 32)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(f'{name} ({hex_code})')
        btn.clicked.connect(lambda _, h=hex_code: self._set_theme_color(h))
        swatch_layout.addWidget(btn)
        self.color_swatches[hex_code] = btn

    self.custom_color_btn = QPushButton('Màu khác...')
    self.custom_color_btn.setFixedHeight(32)
    self.custom_color_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    self.custom_color_btn.clicked.connect(self._open_custom_color_dialog)
    swatch_layout.addWidget(self.custom_color_btn)
    swatch_layout.addStretch()
    left.addLayout(swatch_layout)

    left.addSpacing(6)
    left.addWidget(label('KIỂU DÁNG ĐIỂM TIẾP ĐẤT (RETICLE STYLE):', 'Section'))
    reticle_grid = QGridLayout()
    reticle_grid.setSpacing(6)
    reticle_specs = [
        ('cross', 'Chữ thập [Cross]'),
        ('ring', 'Vòng tròn [Ring]'),
        ('dot', 'Chấm tâm [Dot]'),
        ('diamond', 'Hình thoi [Diamond]'),
        ('x', 'Chữ X'),
        ('square', 'Hình vuông'),
        ('triangle', 'Tam giác'),
        ('ring_dot', 'Vòng tròn + chấm'),
    ]
    self.reticle_group = QButtonGroup(self)
    self.reticle_buttons = {}
    for idx, (r_key, r_title) in enumerate(reticle_specs):
        btn = QPushButton(r_title)
        btn.setObjectName('Segment')
        btn.setCheckable(True)
        btn.setFixedHeight(28)
        btn.clicked.connect(lambda _, k=r_key: self._set_reticle_style(k))
        self.reticle_group.addButton(btn, idx)
        self.reticle_buttons[r_key] = btn
        r, c = divmod(idx, 2)
        reticle_grid.addWidget(btn, r, c)
    left.addLayout(reticle_grid)
    left.addWidget(label('KÍCH THƯỚC ĐIỂM TIẾP ĐẤT:', 'Section'))
    size_row=QHBoxLayout()
    self.reticle_size_slider=QSlider(Qt.Orientation.Horizontal)
    self.reticle_size_slider.setRange(1,32)
    self.reticle_size_spin=QSpinBox()
    self.reticle_size_spin.setRange(1,32)
    self.reticle_size_spin.setSuffix(' px')
    self.reticle_size_spin.setFixedWidth(96)
    self.reticle_size_spin.setAccessibleName('Kích thước điểm tiếp đất')
    self.reticle_size_slider.setAccessibleName('Kích thước điểm tiếp đất')
    self.reticle_size_slider.valueChanged.connect(self.reticle_size_spin.setValue)
    self.reticle_size_spin.valueChanged.connect(self._set_reticle_size)
    size_row.addWidget(self.reticle_size_slider,1)
    size_row.addWidget(self.reticle_size_spin)
    left.addLayout(size_row)
    size_hint=label('Nhớ kích thước riêng cho từng kiểu; không đổi vị trí điểm rơi. Kiểu rỗng rõ hơn từ 4 px.','Muted')
    size_hint.setWordWrap(True)
    left.addWidget(size_hint)
    from ui.landing_reticle import ReticlePreview
    self.reticle_preview=ReticlePreview()
    left.addWidget(self.reticle_preview)
    left.addStretch(1)
    columns.addWidget(color_frame, 1)

    # Card 2: Opacity & Visibility
    hud_frame, right = card('ĐỘ TRONG SUỐT & THÀNH PHẦN HUD (OPACITY & VISIBILITY)')
    right.setAlignment(Qt.AlignmentFlag.AlignTop)
    right.setSpacing(10)

    right.addWidget(label('ĐỘ MỜ HIỂN THỊ OVERLAY (OPACITY):', 'Section'))
    slider_row = QHBoxLayout()
    slider_row.setSpacing(10)
    self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
    self.opacity_slider.setRange(30, 100)
    self.opacity_slider.setSingleStep(5)
    self.opacity_slider.setFixedHeight(26)
    self.opacity_slider_label = label('85%', 'Section')
    self.opacity_slider_label.setFixedWidth(45)
    self.opacity_slider_label.setStyleSheet('color: #ffffff; font-weight: bold;')
    self.opacity_slider.valueChanged.connect(self._on_opacity_slider_changed)
    slider_row.addWidget(self.opacity_slider, 1)
    slider_row.addWidget(self.opacity_slider_label)
    right.addLayout(slider_row)

    right.addSpacing(6)
    right.addWidget(label('BẬT / TẮT THÀNH PHẦN HUD (ELEMENT TOGGLES):', 'Section'))
    self.visibility_checkboxes = {}
    visibility_specs = [
        ('show_guide_line', 'Tia dẫn đường tới điểm ném'),
        ('show_distance_tag', 'Nhãn khoảng cách nổi cạnh tâm ngắm'),
        ('show_status_hud', 'Hộp thông số góc ngắm bên dưới radar'),
        ('show_ability_toast', 'Thông báo nổi khi đổi chiêu thức'),
    ]
    for key, title in visibility_specs:
        cb_row = QHBoxLayout()
        cb_row.setSpacing(8)
        cb = QCheckBox()
        cb.setCursor(Qt.CursorShape.PointingHandCursor)
        cb.toggled.connect(lambda val, k=key: self._set_visibility_flag(k, val))
        cb_lbl = label(title)
        cb_lbl.setCursor(Qt.CursorShape.PointingHandCursor)
        cb_lbl.mousePressEvent = lambda _, c=cb: c.toggle()
        cb_row.addWidget(cb)
        cb_row.addWidget(cb_lbl, 1)
        right.addLayout(cb_row)
        self.visibility_checkboxes[key] = cb

    right.addStretch(1)
    columns.addWidget(hud_frame, 1)

    layout.addLayout(columns, 1)

    bottom_bar = QHBoxLayout()
    bottom_bar.setContentsMargins(4, 4, 4, 0)
    hint = label('Mọi tùy biến hiển thị được áp dụng tức thì lên Overlay trong trận.', 'Muted')
    bottom_bar.addWidget(hint)
    layout.addLayout(bottom_bar)

    return page
