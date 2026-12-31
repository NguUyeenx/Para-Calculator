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
    layout.setSpacing(10)

    # 1. Primary Tactical Configuration
    tactical_frame, tactical_layout = card('1. THIẾT LẬP BẢN ĐỒ & ĐẶC VỤ TÁC CHIẾN')
    tactical_layout.setSpacing(10)

    # Map Selector & Ability Selector (Functional Backwards-Compatibility Adapters)
    self.map_selector = QComboBox()
    self.map_selector.setVisible(False)
    for map_k, map_v in MAP_DATA.items():
        self.map_selector.addItem(f"{map_v['display_name']} ({map_v['radius_m']:.2f}m)", map_k)
    self.map_selector.currentIndexChanged.connect(self._on_map_changed)

    self.ability_selector = QComboBox()
    self.ability_selector.setVisible(False)
    for group_k, group_v in ABILITY_GROUPS.items():
        if group_v.get('hidden'):
            continue
        self.ability_selector.addItem(f"{group_v['name']}", group_k)
    # Hidden alias items for backward compatibility
    if 'cypher_cage_plane' in ABILITY_GROUPS and self.ability_selector.findData('cypher_cage') < 0:
        self.ability_selector.addItem('Cypher Q · Lồng Khói (Cyber Cage) [Alias]', 'cypher_cage')
        if self.ability_selector.view():
            self.ability_selector.view().setRowHidden(self.ability_selector.count() - 1, True)
    if self.ability_selector.findData('sova_shock_plane') < 0:
        self.ability_selector.addItem('Sova Q · Cung Sốc Điện [Alias]', 'sova_shock_plane')
        if self.ability_selector.view():
            self.ability_selector.view().setRowHidden(self.ability_selector.count() - 1, True)
    if self.ability_selector.findData('fade_seize_plane') < 0:
        self.ability_selector.addItem('Fade Q · Lưới Trói Chân [Alias]', 'fade_seize_plane')
        if self.ability_selector.view():
            self.ability_selector.view().setRowHidden(self.ability_selector.count() - 1, True)
    self.ability_selector.currentIndexChanged.connect(self._on_ability_group_changed)

    tactical_layout.addWidget(self.map_selector)
    tactical_layout.addWidget(self.ability_selector)

    # Section 1: 1. BẢN ĐỒ (MAP) - Inline Horizontal Carousel (Mockup V5)
    self.map_carousel = MapCarouselWidget(current_map=self.controller.config.get('active_map', 'Sunset'))
    self.map_carousel.map_selected.connect(self._on_map_carousel_selected)
    tactical_layout.addWidget(self.map_carousel)

    # Section 2: 2. ĐẶC VỤ (AGENT) - Role Tabs & Agent Carousel (Mockup V5)
    self.agent_section = AgentSectionWidget(current_agent='Sova')
    self.agent_section.agent_selected.connect(self._on_agent_section_selected)
    tactical_layout.addWidget(self.agent_section)

    # Section 3: 3. KỸ NĂNG (TACTICAL SKILL DOCK) - Mockup V5
    self.skill_dock = TacticalSkillDockWidget()
    page.add_responsive_row(self.skill_dock.header_layout, padding=64)
    page.add_responsive_row(self.skill_dock.sova_flow, padding=64)
    self.skill_dock.ability_selected.connect(self._on_skill_dock_selected)
    self.skill_dock.charge_changed.connect(lambda val: self._update_and_persist_lineup(sova_charge=val))
    self.skill_dock.bounce_cycled.connect(self.controller.cycle_bounce)
    self.skill_dock.quick_switch_hotkey_changed.connect(
        lambda k: self._on_hotkey_changed('cycle_ability', k)
    )
    tactical_layout.addWidget(self.skill_dock)

    # Backward compatibility aliases
    self.map_card = self.map_carousel
    self.ability_dock = self.skill_dock

    # Tactical Parameters Sub-bar (Elevation Δz & Minimap Zoom)
    params_row = QHBoxLayout()
    params_row.setSpacing(12)

    elev_box = QHBoxLayout()
    elev_lbl = label('CAO ĐỘ (Δz):', 'Section')
    elev_lbl.setFixedWidth(90)
    elev_box.addWidget(elev_lbl)
    self.elevation_input = QDoubleSpinBox()
    self.elevation_input.setMinimumHeight(32)
    self.elevation_input.setRange(-25.0, 25.0)
    self.elevation_input.setSingleStep(0.5)
    self.elevation_input.setDecimals(1)
    self.elevation_input.setSuffix(' m')
    self.elevation_input.setToolTip('Độ cao mục tiêu so với vị trí đứng (ví dụ: +1.6m khi ném lên nóc thùng).')
    self.elevation_input.valueChanged.connect(lambda val: self._update_and_persist_lineup(target_elevation=val))
    elev_box.addWidget(self.elevation_input)
    params_row.addLayout(elev_box, 1)

    zoom_box = QHBoxLayout()
    zoom_lbl = label('ZOOM RADAR:', 'Section')
    zoom_lbl.setFixedWidth(90)
    zoom_box.addWidget(zoom_lbl)
    self.zoom_input = QDoubleSpinBox()
    self.zoom_input.setMinimumHeight(32)
    self.zoom_input.setRange(0.2, 2.0)
    self.zoom_input.setSingleStep(0.05)
    self.zoom_input.setDecimals(2)
    self.zoom_input.setValue(0.70)
    self.zoom_input.setToolTip('Độ phóng đại Minimap trong cài đặt VALORANT (Mặc định: 0.70 hoặc 0.90).')
    self.zoom_input.valueChanged.connect(lambda val: self._update_and_persist_lineup(minimap_zoom=val))
    zoom_box.addWidget(self.zoom_input)
    params_row.addLayout(zoom_box, 1)

    tactical_layout.addLayout(params_row)


    layout.addWidget(tactical_frame)

    # 2. Sova Bow Controls Frame (Compatibility)
    self.sova_frame = QFrame(self._compat_box)
    self.sova_frame.setObjectName('Card')
    self.sova_layout = QVBoxLayout(self.sova_frame)
    self.sova_layout.setContentsMargins(14, 12, 14, 12)
    self.sova_layout.setSpacing(8)
    self.sova_layout.addWidget(label('2. CUNG SOVA (CHỌN LỰC TỤ & SỐ LẦN NẢY · PHÍM TẮT ĐỔI NẢY: ALT+B)', 'Section'))

    charge_row = QHBoxLayout()
    charge_row.setSpacing(6)
    self.sova_charge_group = QButtonGroup(self)
    self.sova_charge_buttons = []
    charge_specs = [
        (0, '0 VẠCH [TAP]'),
        (1, '1 VẠCH'),
        (2, '2 VẠCH'),
        (3, '3 VẠCH [FULL]')
    ]
    for val, title in charge_specs:
        btn = QPushButton(title)
        btn.setObjectName('Segment')
        btn.setCheckable(True)
        btn.setMinimumHeight(32)
        self.sova_charge_group.addButton(btn, val)
        self.sova_charge_buttons.append(btn)
        charge_row.addWidget(btn, 1)
    self.sova_charge_group.idClicked.connect(lambda val: self._update_and_persist_lineup(sova_charge=val))
    self.sova_layout.addLayout(charge_row)

    bounce_row = QHBoxLayout()
    bounce_row.setSpacing(6)
    self.sova_bounce_group = QButtonGroup(self)
    self.sova_bounce_buttons = []
    bounce_specs = [
        (0, '0 NẢY [CẮM / NỔ NGAY]'),
        (1, '1 LẦN NẢY [1 KIM CƯƠNG]'),
        (2, '2 LẦN NẢY [2 KIM CƯƠNG]'),
    ]
    for val, title in bounce_specs:
        btn = QPushButton(title)
        btn.setObjectName('Segment')
        btn.setCheckable(True)
        btn.setMinimumHeight(30)
        self.sova_bounce_group.addButton(btn, val)
        self.sova_bounce_buttons.append(btn)
        bounce_row.addWidget(btn, 1)
    self.sova_bounce_group.idClicked.connect(lambda val: self._update_and_persist_lineup(sova_bounces=val))
    self.sova_layout.addLayout(bounce_row)

    hold_box = QVBoxLayout()
    self.hold_header = label('TIẾN TRÌNH TỤ LỰC CHUỘT TRÁI (MOUSE 1): Sẵn sàng', 'Section')
    self.hold_bar = QProgressBar()
    self.hold_bar.setRange(0, 1250)
    self.hold_bar.setValue(int(15 * 12.5))
    self.hold_bar.setFormat('0 Vạch [Tap nhấp] · Sẵn sàng')
    self.hold_bar.setMinimumHeight(22)
    hold_box.addWidget(self.hold_header)
    hold_box.addWidget(self.hold_bar)
    self.sova_layout.addLayout(hold_box)

    # 3. Real-time Telemetry & Readouts
    tele_frame, tele_layout = card('3. THÔNG SỐ ĐẠN ĐẠO THỜI GIAN THỰC')
    self.prediction_status_label = label('', 'Muted', wrap=True)
    self.prediction_status_label.setStyleSheet('color: #00f5c4; font-weight: 600;')
    tele_layout.addWidget(self.prediction_status_label)
    metrics = QHBoxLayout()
    metrics.setSpacing(8)
    self.metric_labels = {}
    for key, title in [
        ('pitch', 'GÓC NGẮM CAMERA (PITCH)'),
        ('distance_m', 'KHOẢNG CÁCH ƯỚC TÍNH'),
        ('distance', 'CỰ LY MINIMAP (PIXELS)')
    ]:
        frame, inner = card(title)
        inner.setContentsMargins(12, 8, 12, 8)
        inner.setSpacing(3)
        val = label('—', 'MetricValue')
        inner.addWidget(val)
        self.metric_labels[key] = val
        metrics.addWidget(frame, 1)
    tele_layout.addLayout(metrics)

    # Quick Actions Bar
    actions_row = QHBoxLayout()
    page.set_columns(actions_row)
    actions_row.setSpacing(6)

    self.btn_sync_down = QPushButton('Đồng bộ góc chân [−89.9°] (Alt+2)')
    self.btn_sync_down.setToolTip('Nhìn thẳng kịch xuống chân trong VALORANT (−89.9°) rồi bấm để đồng bộ góc.')
    self.btn_sync_down.clicked.connect(lambda: self.controller.handle_action('calibrate_down'))
    actions_row.addWidget(self.btn_sync_down)

    btn_toggle_calib = QPushButton('Bật / Tắt vòng căn Radar')
    self.btn_toggle_calib = btn_toggle_calib
    btn_toggle_calib.clicked.connect(lambda: self._safe(
        self.controller.update_config, calibration_mode=not self.controller.config['calibration_mode']))
    actions_row.addWidget(btn_toggle_calib)

    tele_layout.addLayout(actions_row)
    layout.addWidget(tele_frame)

    return page
