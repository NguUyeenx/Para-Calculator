"""Tactical Identity Card Widgets and Modal Pickers for Map and Agent Selection."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPaintEvent,
    QPixmap,
    QLinearGradient,
    QPen,
)
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.asset_resolver import get_asset_path
from core.ballistics import MAP_DATA
from core.tactical_catalog import (
    AGENT_CATALOG,
    ROLES,
    ROLE_METADATA,
    AgentInfo,
    get_agent_info,
)
from ui.theme import STYLESHEET

LOGGER = logging.getLogger(__name__)


class TacticalCardWidget(QFrame):
    """Horizontal identity card with high-resolution art, dark gradient, and centered typography."""

    clicked = pyqtSignal()

    def __init__(
        self,
        title: str,
        subtitle: str = "",
        badge: str = "TACTICAL",
        bg_image_path: str = "",
        accent_color: str = "#00f5c4",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.title = title
        self.subtitle = subtitle
        self.badge = badge
        self.bg_image_path = bg_image_path
        self.accent_color = accent_color
        self._pixmap: QPixmap | None = None

        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(105)
        self.setMinimumWidth(260)
        self._load_pixmap()

    def update_content(
        self,
        title: str,
        subtitle: str,
        bg_image_path: str,
        accent_color: str = "#00f5c4",
    ) -> None:
        self.title = title
        self.subtitle = subtitle
        self.bg_image_path = bg_image_path
        self.accent_color = accent_color
        self._load_pixmap()
        self.update()

    def _load_pixmap(self) -> None:
        if self.bg_image_path and Path(self.bg_image_path).exists():
            self._pixmap = QPixmap(str(self.bg_image_path))
        else:
            self._pixmap = None

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect()
        w = rect.width()
        h = rect.height()

        # 1. Background Image or cybernetic fallback gradient
        if self._pixmap and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(
                w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
            )
            # Center crop
            sx = max(0, (scaled.width() - w) // 2)
            sy = max(0, (scaled.height() - h) // 2)
            painter.drawPixmap(0, 0, scaled, sx, sy, w, h)
        else:
            painter.fillRect(rect, QColor("#0e1520"))

        # 2. Dual Gradient Overlay (darkens for maximum typography contrast)
        grad = QLinearGradient(0, 0, w, 0)
        grad.setColorAt(0.0, QColor(10, 15, 23, 230))
        grad.setColorAt(0.5, QColor(10, 15, 23, 180))
        grad.setColorAt(1.0, QColor(10, 15, 23, 230))
        painter.fillRect(rect, grad)

        # 3. Ambient Accent Glow at bottom
        accent = QColor(self.accent_color)
        glow_grad = QLinearGradient(0, h - 35, 0, h)
        glow_grad.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
        glow_grad.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 70))
        painter.fillRect(rect, glow_grad)

        # 4. Outer Border
        pen = QPen(QColor(accent.red(), accent.green(), accent.blue(), 140), 1.5)
        painter.setPen(pen)
        painter.drawRoundedRect(0, 0, w - 1, h - 1, 8, 8)

        # 5. Bottom accent line
        painter.setPen(QPen(accent, 3))
        painter.drawLine(8, h - 2, w - 8, h - 2)

        # 6. Typography (Centered)
        # Title (Uppercase Bold)
        painter.setPen(QColor("#ffffff"))
        font_title = QFont("Cascadia Code", 16, QFont.Weight.ExtraBold)
        font_title.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.8)
        painter.setFont(font_title)
        painter.drawText(0, 22, w, 32, Qt.AlignmentFlag.AlignCenter, self.title.upper())

        # Subtitle
        painter.setPen(QColor("#94a3b8"))
        font_sub = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
        font_sub.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.0)
        painter.setFont(font_sub)
        painter.drawText(0, 56, w, 22, Qt.AlignmentFlag.AlignCenter, self.subtitle.upper())

        # Click prompt hint
        painter.setPen(QColor(accent.red(), accent.green(), accent.blue(), 180))
        font_hint = QFont("Segoe UI", 7, QFont.Weight.Bold)
        font_hint.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.2)
        painter.setFont(font_hint)
        painter.drawText(0, 78, w, 16, Qt.AlignmentFlag.AlignCenter, "CLICK ĐỂ ĐỔI")


class MapPickerDialog(QDialog):
    """Modal dialog displaying official map splash banners with search filter."""

    def __init__(self, current_map: str = "Sunset", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.selected_map = current_map
        self.map_buttons: dict[str, QPushButton] = {}

        self.setWindowTitle("Chọn Bản Đồ Chiến Thuật")
        self.setFixedSize(680, 520)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setStyleSheet(STYLESHEET)

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # Header
        header = QHBoxLayout()
        title = QLabel("CHỌN BẢN ĐỒ CHIẾN THUẬT")
        title.setStyleSheet("font-family: 'Segoe UI'; font-size: 16px; font-weight: 800; color: #e10600; letter-spacing: 1.5px;")
        header.addWidget(title)
        header.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Tìm kiếm bản đồ...")
        self.search_input.setFixedWidth(220)
        self.search_input.setStyleSheet(
            "background: #101117; border: 1px solid #22242f; border-radius: 6px; color: #f1f5f9; padding: 6px 12px; font-size: 12px;"
        )
        self.search_input.textChanged.connect(self._filter_maps)
        header.addWidget(self.search_input)
        layout.addLayout(header)

        # Scroll Area for Map Grid
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background: transparent; border: none;")

        grid_widget = QWidget()
        self.grid = QGridLayout(grid_widget)
        self.grid.setSpacing(12)

        maps_sorted = sorted(MAP_DATA.keys())
        cols = 2
        for idx, map_name in enumerate(maps_sorted):
            data = MAP_DATA[map_name]
            radius = data.get("radar_radius", 64.0)

            btn = QPushButton()
            btn.setFixedHeight(80)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            
            # Find image
            img_path = get_asset_path(f"assets/maps/{map_name.lower()}.jpg")
            if not img_path.exists():
                img_path = get_asset_path(f"assets/maps/the {map_name.lower()}.jpg")
            has_img = img_path.exists()
            img_str = str(img_path).replace("\\", "/") if has_img else ""

            is_cur = map_name == self.selected_map
            border_col = "#e10600" if is_cur else "#1f212a"
            border_w = "2px" if is_cur else "1px"

            btn.setStyleSheet(f"""
                QPushButton {{
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(16,17,23,0.92), stop:1 rgba(10,11,15,0.96));
                    border: {border_w} solid {border_col};
                    border-radius: 8px;
                    text-align: left;
                    padding-left: 16px;
                }}
                QPushButton:hover {{
                    border-color: #e10600;
                    background: rgba(225, 6, 0, 0.08);
                }}
            """)

            btn_layout = QVBoxLayout(btn)
            btn_layout.setContentsMargins(12, 10, 12, 10)
            btn_layout.setSpacing(2)

            name_lbl = QLabel(map_name.upper())
            name_lbl.setStyleSheet("font-family: 'Cascadia Code'; font-size: 15px; font-weight: 800; color: #f8fafc;")
            btn_layout.addWidget(name_lbl)

            rad_lbl = QLabel(f"RADAR RADIUS: {radius:.1f}M")
            rad_lbl.setStyleSheet("font-size: 10px; font-weight: 700; color: #64748b; letter-spacing: 0.5px;")
            btn_layout.addWidget(rad_lbl)

            btn.clicked.connect(lambda checked, m=map_name: self._select_map(m))
            row = idx // cols
            col = idx % cols
            self.grid.addWidget(btn, row, col)
            self.map_buttons[map_name] = btn

        scroll.setWidget(grid_widget)
        layout.addWidget(scroll)

    def _filter_maps(self, query: str) -> None:
        q = query.strip().lower()
        for name, btn in self.map_buttons.items():
            match = q in name.lower()
            btn.setVisible(match)

    def _select_map(self, map_name: str) -> None:
        self.selected_map = map_name
        self.accept()


class AgentPickerDialog(QDialog):
    """Modal dialog displaying supported Valorant agents with official English role filters."""

    def __init__(self, current_agent: str = "Sova", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.selected_agent = current_agent
        self.agent_buttons: dict[str, QPushButton] = {}
        self.current_role_filter = "ALL"
        self.role_buttons: dict[str, QPushButton] = {}

        self.setWindowTitle("Chọn Đặc Vụ Tác Chiến")
        self.setFixedSize(720, 560)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setStyleSheet(STYLESHEET)

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # Header
        header = QHBoxLayout()
        title = QLabel("CHỌN ĐẶC VỤ TÁC CHIẾN")
        title.setStyleSheet("font-family: 'Segoe UI'; font-size: 16px; font-weight: 800; color: #e10600; letter-spacing: 1.5px;")
        header.addWidget(title)
        header.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Tìm kiếm đặc vụ...")
        self.search_input.setFixedWidth(200)
        self.search_input.setStyleSheet(
            "background: #101117; border: 1px solid #22242f; border-radius: 6px; color: #f1f5f9; padding: 6px 12px; font-size: 12px;"
        )
        self.search_input.textChanged.connect(self._filter_agents)
        header.addWidget(self.search_input)
        layout.addLayout(header)

        # Role Filter Tabs
        role_bar = QHBoxLayout()
        role_bar.setSpacing(8)

        for role in ROLES:
            btn = QPushButton(role)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(34)
            btn.clicked.connect(lambda checked, r=role: self.set_role_filter(r))
            self.role_buttons[role] = btn
            role_bar.addWidget(btn)

        layout.addLayout(role_bar)
        self._update_role_bar_styles()

        # Scroll Area for Agent Cards Grid
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background: transparent; border: none;")

        grid_widget = QWidget()
        self.grid = QGridLayout(grid_widget)
        self.grid.setSpacing(12)

        cols = 3
        sorted_agents = sorted(AGENT_CATALOG.keys())
        for idx, agent_name in enumerate(sorted_agents):
            info = AGENT_CATALOG[agent_name]

            btn = QPushButton()
            btn.setFixedHeight(85)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)

            is_cur = agent_name == self.selected_agent
            border_col = info.accent_color if is_cur else "#1e293b"
            border_w = "2px" if is_cur else "1px"

            btn.setStyleSheet(f"""
                QPushButton {{
                    background: #0f172a;
                    border: {border_w} solid {border_col};
                    border-radius: 8px;
                    text-align: left;
                }}
                QPushButton:hover {{
                    border-color: {info.accent_color};
                    background: rgba(255, 255, 255, 0.05);
                }}
            """)

            btn_layout = QHBoxLayout(btn)
            btn_layout.setContentsMargins(12, 10, 12, 10)
            btn_layout.setSpacing(12)

            # Portrait Thumbnail if exists
            clean_name = agent_name.lower().replace("/", "_").replace(" ", "_")
            portrait_path = get_asset_path(info.portrait_asset)
            if not portrait_path.exists():
                portrait_path = get_asset_path(f"assets/agents/{clean_name}.png")

            icon_lbl = QLabel()
            icon_lbl.setFixedSize(50, 50)
            if portrait_path.exists():
                pix = QPixmap(str(portrait_path)).scaled(
                    50, 50, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
                icon_lbl.setPixmap(pix)
            else:
                icon_lbl.setStyleSheet(f"background: {info.accent_color}; border-radius: 25px;")
            btn_layout.addWidget(icon_lbl)

            # Details
            info_vbox = QVBoxLayout()
            info_vbox.setSpacing(2)

            name_lbl = QLabel(info.name.upper())
            name_lbl.setStyleSheet("font-family: 'Cascadia Code'; font-size: 14px; font-weight: 800; color: #f8fafc;")
            info_vbox.addWidget(name_lbl)

            role_lbl = QLabel(info.role)
            role_lbl.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {info.accent_color}; letter-spacing: 0.8px;")
            info_vbox.addWidget(role_lbl)

            btn_layout.addLayout(info_vbox)
            btn_layout.addStretch()

            btn.clicked.connect(lambda checked, a=agent_name: self._select_agent(a))
            row = idx // cols
            col = idx % cols
            self.grid.addWidget(btn, row, col)
            self.agent_buttons[agent_name] = btn

        scroll.setWidget(grid_widget)
        layout.addWidget(scroll)

    def set_role_filter(self, role: str) -> None:
        self.current_role_filter = role
        self._update_role_bar_styles()
        self._filter_agents(self.search_input.text())

    def _update_role_bar_styles(self) -> None:
        for r, btn in self.role_buttons.items():
            if r == self.current_role_filter:
                btn.setStyleSheet(
                    "background: #e10600; color: #ffffff; font-weight: 800; border-radius: 6px; padding: 6px 14px; font-size: 11px; letter-spacing: 1px;"
                )
            else:
                btn.setStyleSheet(
                    "background: #121319; color: #94a3b8; font-weight: 600; border: 1px solid #20222a; border-radius: 6px; padding: 6px 14px; font-size: 11px;"
                )

    def _filter_agents(self, query: str = "") -> None:
        q = query.strip().lower()
        for name, btn in self.agent_buttons.items():
            info = AGENT_CATALOG[name]
            role_match = (self.current_role_filter == "ALL") or (info.role == self.current_role_filter)
            text_match = q in name.lower() or q in info.role.lower()
            btn.setVisible(role_match and text_match)

    def _select_agent(self, agent_name: str) -> None:
        self.selected_agent = agent_name
        self.accept()
