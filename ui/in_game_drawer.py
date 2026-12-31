"""In-Game Quick Menu Side Drawer HUD for VALORANT Lineup Overlay.

Formula Red (#e10600) & Carbon Dark Glass styling.
Sliding drawer docked to screen left edge (~380px wide), allowing live
in-match map, agent, and skill selection without Alt+Tab.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal, QRect, QSize, QEvent, QTimer
from PyQt6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPixmap,
    QLinearGradient,
    QPen,
    QKeyEvent,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.asset_resolver import get_asset_path
from core.display_context import select_screen
from core.ballistics import MAP_DATA
from core.tactical_catalog import (
    AGENT_CATALOG,
    ROLES,
    ROLE_METADATA,
    AbilityInfo,
    get_abilities_for_agent,
    get_agent_info,
    get_agent_for_ability,
)

LOGGER = logging.getLogger(__name__)

DRAWER_WIDTH = 380
FORMULA_RED = "#e10600"
DARK_GLASS_BG = "rgba(10, 13, 20, 0.78)"


class DrawerMapCard(QFrame):
    """Compact map card tailored for the side drawer."""

    clicked = pyqtSignal(str)

    def __init__(self, map_name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.map_name = map_name
        self.is_active = False
        self.setFixedHeight(46)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._pixmap: QPixmap | None = None
        img_file = f"{map_name.lower()}.jpg"
        img_path = get_asset_path(f"assets/maps/{img_file}")
        if not img_path.exists():
            img_path = get_asset_path(f"assets/maps/the {map_name.lower()}.jpg")
        if img_path.exists():
            self._pixmap = QPixmap(str(img_path))

    def set_active(self, active: bool) -> None:
        if self.is_active != active:
            self.is_active = active
            self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.map_name)
        super().mousePressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        clip = QPainterPath()
        clip.addRoundedRect(0.5, 0.5, w - 1, h - 1, 10.0, 10.0)
        painter.setClipPath(clip)
        painter.setOpacity(1.0 if self.is_active else 0.55)

        if self._pixmap and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(
                w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
            )
            sx = max(0, (scaled.width() - w) // 2)
            sy = max(0, (scaled.height() - h) // 2)
            painter.drawPixmap(0, 0, scaled, sx, sy, w, h)
        else:
            painter.fillRect(0, 0, w, h, QColor(17, 24, 39, 160))

        # Dark overlay gradient
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor(8, 12, 18, 70))
        grad.setColorAt(1.0, QColor(8, 12, 18, 210))
        painter.fillRect(0, 0, w, h, grad)

        # Border
        if self.is_active:
            glow = QPen(QColor(225, 6, 0, 90), 3)
            painter.setPen(glow)
            painter.drawRoundedRect(1, 1, w - 2, h - 2, 10, 10)
            pen = QPen(QColor(FORMULA_RED), 2)
            painter.setPen(pen)
            painter.drawRoundedRect(1, 1, w - 2, h - 2, 10, 10)
        else:
            pen = QPen(QColor(255, 255, 255, 22), 1)
            painter.setPen(pen)
            painter.drawRoundedRect(0, 0, w - 1, h - 1, 10, 10)

        # Label
        font = QFont("Segoe UI", 11, QFont.Weight.Bold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.2)
        painter.setFont(font)
        painter.setPen(QColor(0, 0, 0, 220))
        painter.drawText(0, 2, w, h, Qt.AlignmentFlag.AlignCenter, self.map_name.upper())
        painter.setPen(QColor("#ffffff"))
        painter.drawText(0, 0, w, h, Qt.AlignmentFlag.AlignCenter, self.map_name.upper())


class DrawerAgentCard(QFrame):
    """Compact agent card with portrait for the side drawer (no role text)."""

    clicked = pyqtSignal(str)

    def __init__(self, agent_name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.agent_name = agent_name
        self.info = get_agent_info(agent_name)
        self.is_active = False
        self.setFixedHeight(44)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._icon_pixmap: QPixmap | None = None
        clean_name = agent_name.lower().replace("/", "_").replace(" ", "_")
        icon_path = get_asset_path(f"assets/agents/{clean_name}_icon.png")
        if not icon_path.exists():
            icon_path = get_asset_path(f"assets/agents/{clean_name}.png")
        if icon_path.exists():
            self._icon_pixmap = QPixmap(str(icon_path))

    def set_active(self, active: bool) -> None:
        if self.is_active != active:
            self.is_active = active
            self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.agent_name)
        super().mousePressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        clip = QPainterPath()
        clip.addRoundedRect(0.5, 0.5, w - 1, h - 1, 10.0, 10.0)
        painter.setClipPath(clip)

        # Background color
        bg = QColor(18, 22, 32, 160) if not self.is_active else QColor(42, 10, 16, 210)
        painter.fillRect(0, 0, w, h, bg)

        # Active border
        if self.is_active:
            glow = QPen(QColor(225, 6, 0, 90), 3)
            painter.setPen(glow)
            painter.drawRoundedRect(1, 1, w - 2, h - 2, 10, 10)
            pen = QPen(QColor(FORMULA_RED), 2)
            painter.setPen(pen)
            painter.drawRoundedRect(1, 1, w - 2, h - 2, 10, 10)
        else:
            pen = QPen(QColor(255, 255, 255, 20), 1)
            painter.setPen(pen)
            painter.drawRoundedRect(0, 0, w - 1, h - 1, 10, 10)

        # Agent icon on the left
        if self._icon_pixmap and not self._icon_pixmap.isNull():
            target_size = 34
            scaled = self._icon_pixmap.scaled(
                target_size, target_size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            painter.drawPixmap(8, (h - scaled.height()) // 2, scaled)

        # Agent name centered vertically (no role text)
        font_name = QFont("Segoe UI", 11, QFont.Weight.Bold)
        painter.setFont(font_name)
        painter.setPen(QColor("#ffffff") if self.is_active else QColor("#cbd5e1"))
        painter.drawText(50, 0, w - 54, h, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.agent_name)


class DrawerAbilityCard(QFrame):
    """Full-width ability card for the side drawer."""

    clicked = pyqtSignal(str)

    def __init__(self, info: AbilityInfo, is_active: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.info = info
        self.is_active = is_active
        self.setFixedHeight(62)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._load_ui()
        self.update_style()

    def _load_ui(self) -> None:
        self.setMaximumWidth(DRAWER_WIDTH - 36)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(10)

        # Icon frame
        self.icon_frame = QFrame()
        self.icon_frame.setFixedSize(40, 40)
        self.icon_frame.setStyleSheet(
            "background: rgba(0,0,0,0.5); border: 1px solid rgba(255,255,255,0.12); border-radius: 6px;"
        )
        icon_layout = QVBoxLayout(self.icon_frame)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        self.icon_lbl = QLabel()
        self.icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_lbl.setStyleSheet("background: transparent; border: none;")

        p = get_asset_path(self.info.icon_asset)
        if not p.exists():
            p = get_asset_path(f"assets/abilities/{Path(self.info.icon_asset).stem}.png")
        if p.exists():
            pix = QPixmap(str(p)).scaled(30, 30, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self.icon_lbl.setPixmap(pix)
        else:
            self.icon_lbl.setText("●")
            self.icon_lbl.setStyleSheet("color: #e10600; font-size: 14px; background: transparent; border: none;")
        icon_layout.addWidget(self.icon_lbl)
        layout.addWidget(self.icon_frame)

        # Text info: 2 stacked clean rows
        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(2)
        text_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        # Row 1: Vietnamese Name (Bold White)
        self.title_lbl = QLabel(self.info.name_vi)
        self.title_lbl.setStyleSheet(
            "font-family: 'Segoe UI'; font-size: 12px; font-weight: 800; color: #ffffff; background: transparent; border: none;"
        )
        text_layout.addWidget(self.title_lbl)

        # Row 2: English Name + Tactical Tag
        sub_row = QHBoxLayout()
        sub_row.setContentsMargins(0, 0, 0, 0)
        sub_row.setSpacing(5)

        self.en_lbl = QLabel(self.info.name_en)
        self.en_lbl.setStyleSheet(
            "font-family: 'Segoe UI'; font-size: 10px; color: #94a3b8; font-style: italic; background: transparent; border: none;"
        )
        sub_row.addWidget(self.en_lbl)

        dot = QLabel("·")
        dot.setStyleSheet("color: #475569; font-size: 10px; font-weight: bold; background: transparent; border: none;")
        sub_row.addWidget(dot)

        self.tag_lbl = QLabel(self.info.tactical_tag)
        self.tag_lbl.setStyleSheet(
            "font-family: 'Segoe UI'; font-size: 9px; font-weight: 700; color: #00f5c4; background: transparent; border: none;"
        )
        sub_row.addWidget(self.tag_lbl)
        sub_row.addStretch()
        text_layout.addLayout(sub_row)

        layout.addLayout(text_layout, 1)

        # Status badge (hidden per user request)
        self.badge_lbl = QLabel("CHỌN", self)
        self.badge_lbl.hide()

    def set_active(self, active: bool) -> None:
        if self.is_active != active:
            self.is_active = active
            self.update_style()

    def update_style(self) -> None:
        if self.is_active:
            self.setStyleSheet(
                """
                QFrame {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                        stop:0 rgba(225, 6, 0, 0.22),
                        stop:1 rgba(15, 18, 28, 0.75));
                    border: 1.5px solid #e10600;
                    border-radius: 10px;
                }
                """
            )
            self.badge_lbl.setText("ACTIVE")
            self.badge_lbl.setStyleSheet(
                "background: #e10600; color: #ffffff; font-family: 'Segoe UI'; font-size: 9px; font-weight: 800; border-radius: 4px; border: none;"
            )
        else:
            self.setStyleSheet(
                """
                QFrame {
                    background: rgba(16, 20, 30, 0.65);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 10px;
                }
                QFrame:hover {
                    background: rgba(24, 30, 44, 0.80);
                    border: 1px solid rgba(255, 255, 255, 0.16);
                }
                """
            )
            self.badge_lbl.setText("CHỌN")
            self.badge_lbl.setStyleSheet(
                "background: rgba(255, 255, 255, 0.06); color: #94a3b8; font-family: 'Segoe UI'; font-size: 9px; font-weight: 700; border-radius: 4px; border: 1px solid rgba(255, 255, 255, 0.1);"
            )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.info.key)
        super().mousePressEvent(event)


class InGameDrawerWindow(QWidget):
    """Sliding In-Game HUD Side Drawer Window in Formula Red & Dark Glass style."""

    drawer_closed = pyqtSignal()

    def __init__(self, controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.drawer_side = str(self.controller.config.get("drawer_side", "left")).lower()
        if self.drawer_side not in ("left", "right"):
            self.drawer_side = "left"
        self.active_agent = "Sova"
        self.active_role = "ALL"
        self.current_abilities: list[AbilityInfo] = []
        self.map_cards: dict[str, DrawerMapCard] = {}
        self.agent_cards: dict[str, DrawerAgentCard] = {}
        self.ability_cards: dict[str, DrawerAbilityCard] = {}
        self._can_auto_close = False

        self._setup_window_flags()
        self._build_ui()
        self._update_drawer_style()
        self._connect_controller()
        self.refresh_state()

    def _setup_window_flags(self) -> None:
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(DRAWER_WIDTH)
        self.setMaximumWidth(DRAWER_WIDTH)
        self.setMinimumWidth(DRAWER_WIDTH)
        self.update_geometry()

    def update_geometry(self) -> None:
        target_screen = select_screen(self.controller.config.get('monitor_name', ''),
                                      QApplication.screens(), QApplication.primaryScreen())
        if target_screen:
            geo = target_screen.geometry()
            x = geo.x() if self.drawer_side == "left" else (geo.x() + geo.width() - DRAWER_WIDTH)
            target_geo = QRect(x, geo.y(), DRAWER_WIDTH, geo.height())
        else:
            x = 0 if self.drawer_side == "left" else (1920 - DRAWER_WIDTH)
            target_geo = QRect(x, 0, DRAWER_WIDTH, 1080)

        if self.geometry() != target_geo:
            self.setGeometry(target_geo)
            self.setFixedWidth(DRAWER_WIDTH)
            self.setMaximumWidth(DRAWER_WIDTH)
            self.setMinimumWidth(DRAWER_WIDTH)
            self._update_drawer_style()

    def toggle_side(self) -> None:
        self.drawer_side = "right" if self.drawer_side == "left" else "left"
        self.controller.update_config(drawer_side=self.drawer_side)
        self.update_geometry()

    def _update_drawer_style(self) -> None:
        if not hasattr(self, "root_frame"):
            return
        if self.drawer_side == "right":
            self.root_frame.setStyleSheet(
                f"""
                QFrame#DrawerRoot {{
                    background-color: {DARK_GLASS_BG};
                    border-left: 2px solid {FORMULA_RED};
                    border-right: none;
                    border-top: 1px solid rgba(255, 255, 255, 0.08);
                    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                    border-top-left-radius: 18px;
                    border-bottom-left-radius: 18px;
                    border-top-right-radius: 0px;
                    border-bottom-right-radius: 0px;
                }}
                """
            )
            if hasattr(self, "side_toggle_btn"):
                self.side_toggle_btn.setText("Vị trí: Phải")
                self.side_toggle_btn.setToolTip("Đang ở bên Phải màn hình. Nhấp để chuyển sang bên Trái.")
        else:
            self.root_frame.setStyleSheet(
                f"""
                QFrame#DrawerRoot {{
                    background-color: {DARK_GLASS_BG};
                    border-right: 2px solid {FORMULA_RED};
                    border-left: none;
                    border-top: 1px solid rgba(255, 255, 255, 0.08);
                    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                    border-top-right-radius: 18px;
                    border-bottom-right-radius: 18px;
                    border-top-left-radius: 0px;
                    border-bottom-left-radius: 0px;
                }}
                """
            )
            if hasattr(self, "side_toggle_btn"):
                self.side_toggle_btn.setText("Vị trí: Trái")
                self.side_toggle_btn.setToolTip("Đang ở bên Trái màn hình. Nhấp để chuyển sang bên Phải.")

    def _build_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Root drawer container with Formula Red border & rounded glass corners
        self.root_frame = QFrame(self)
        self.root_frame.setObjectName("DrawerRoot")
        self.root_frame.setFixedWidth(DRAWER_WIDTH)
        self.root_frame.setMaximumWidth(DRAWER_WIDTH)
        self.root_frame.setMinimumWidth(DRAWER_WIDTH)
        self._update_drawer_style()
        root_layout = QVBoxLayout(self.root_frame)
        root_layout.setContentsMargins(14, 16, 14, 16)
        root_layout.setSpacing(12)

        # 1. Header Bar
        header = QHBoxLayout()
        header.setSpacing(8)

        title_vbox = QVBoxLayout()
        title_vbox.setSpacing(2)
        title_lbl = QLabel("TACTICAL QUICK MENU")
        title_lbl.setStyleSheet(
            f"font-family: 'Segoe UI'; font-size: 13px; font-weight: 900; color: {FORMULA_RED}; letter-spacing: 1.5px; border: none; background: transparent;"
        )
        title_vbox.addWidget(title_lbl)

        self.status_pill = QLabel("[ ASCENT · SOVA · RECON ]", self)
        self.status_pill.hide()
        header.addLayout(title_vbox)

        header.addStretch()

        self.side_toggle_btn = QPushButton(
            "Vị trí: Phải" if self.drawer_side == "right" else "Vị trí: Trái"
        )
        self.side_toggle_btn.setFixedSize(86, 28)
        self.side_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.side_toggle_btn.setStyleSheet(
            f"""
            QPushButton {{
                background: rgba(255, 255, 255, 0.06);
                color: #cbd5e1;
                font-family: 'Segoe UI';
                font-size: 11px;
                font-weight: 700;
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                padding: 0 4px;
            }}
            QPushButton:hover {{
                background: rgba(225, 6, 0, 0.25);
                color: #ffffff;
                border: 1px solid {FORMULA_RED};
            }}
            """
        )
        self.side_toggle_btn.clicked.connect(self.toggle_side)
        header.addWidget(self.side_toggle_btn)
        root_layout.addLayout(header)

        # 2. Scrollable Body
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.setStyleSheet(
            f"""
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            QScrollBar:vertical {{
                background: rgba(0, 0, 0, 0.2);
                width: 5px;
                margin: 0;
                border-radius: 2px;
            }}
            QScrollBar::handle:vertical {{
                background: {FORMULA_RED};
                min-height: 24px;
                border-radius: 2px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
            """
        )

        content_widget = QWidget()
        content_widget.setStyleSheet("background: transparent;")
        content_widget.setMaximumWidth(DRAWER_WIDTH - 28)
        self.content_layout = QVBoxLayout(content_widget)
        self.content_layout.setContentsMargins(0, 4, 4, 4)
        self.content_layout.setSpacing(12)
        self.content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # --- SECTION 1: MAPS ---
        self.sec1_hdr = QLabel("1. BẢN ĐỒ (MAPS)")
        self.sec1_hdr.setStyleSheet(
            "font-family: 'Segoe UI'; font-size: 11px; font-weight: 800; color: #94a3b8; letter-spacing: 1px;"
        )
        self.content_layout.addWidget(self.sec1_hdr)

        self.maps_grid = QGridLayout()
        self.maps_grid.setSpacing(6)
        self.maps_grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        maps_list = sorted(MAP_DATA.keys())
        for idx, map_name in enumerate(maps_list):
            card = DrawerMapCard(map_name)
            card.clicked.connect(self.select_map)
            r, c = divmod(idx, 2)
            self.maps_grid.addWidget(card, r, c)
            self.map_cards[map_name] = card
        self.content_layout.addLayout(self.maps_grid)

        # --- SECTION 2: AGENTS ---
        self.sec2_hdr = QLabel("2. ĐẶC VỤ (AGENTS)")
        self.sec2_hdr.setStyleSheet(
            "font-family: 'Segoe UI'; font-size: 11px; font-weight: 800; color: #94a3b8; letter-spacing: 1px;"
        )
        self.content_layout.addWidget(self.sec2_hdr)

        # Role filters
        self.role_btn_layout = QHBoxLayout()
        self.role_btn_layout.setSpacing(4)
        self.role_buttons: dict[str, QPushButton] = {}
        for role in ROLES:
            btn = QPushButton(role)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, r=role: self._on_role_filter_changed(r))
            self.role_btn_layout.addWidget(btn)
            self.role_buttons[role] = btn
        self.content_layout.addLayout(self.role_btn_layout)
        self._update_role_btn_styles()

        # Agent grid
        self.agents_grid = QGridLayout()
        self.agents_grid.setSpacing(6)
        self.agents_grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._populate_agents_grid()
        self.content_layout.addLayout(self.agents_grid)

        # --- SECTION 3: SKILLS & SOVA ---
        self.sec3_hdr = QLabel("3. KỸ NĂNG KHẢ DỤNG (AVAILABLE SKILLS)")
        self.sec3_hdr.setStyleSheet(
            "font-family: 'Segoe UI'; font-size: 11px; font-weight: 800; color: #94a3b8; letter-spacing: 1px;"
        )
        self.content_layout.addWidget(self.sec3_hdr)

        self.skills_layout = QVBoxLayout()
        self.skills_layout.setSpacing(6)
        self.skills_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.content_layout.addLayout(self.skills_layout)

        # Sova Controls Box
        self.sova_box = QFrame()
        self.sova_box.setStyleSheet(
            """
            QFrame {
                background: rgba(14, 18, 28, 0.72);
                border: 1px solid rgba(0, 245, 196, 0.22);
                border-radius: 10px;
                padding: 6px;
            }
            """
        )
        sova_vbox = QVBoxLayout(self.sova_box)
        sova_vbox.setSpacing(6)

        sova_hdr = QLabel("SOVA QUY TẮC ĐẠN ĐẠO:")
        sova_hdr.setStyleSheet("font-family: 'Segoe UI'; font-size: 10px; font-weight: 800; color: #00f5c4; border: none;")
        sova_vbox.addWidget(sova_hdr)

        # Charge Level buttons
        charge_lbl = QLabel("MỨC TỤ LỰC (CHARGE BARS):")
        charge_lbl.setStyleSheet("font-family: 'Segoe UI'; font-size: 9px; font-weight: 700; color: #94a3b8; border: none;")
        sova_vbox.addWidget(charge_lbl)

        charge_row = QHBoxLayout()
        charge_row.setSpacing(4)
        self.charge_buttons: list[QPushButton] = []
        charge_labels = ["0 Tụ lực", "1 Vạch", "2 Vạch", "Max (3 Vạch)"]
        for c_idx, c_text in enumerate(charge_labels):
            btn = QPushButton(c_text)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, val=c_idx: self.set_sova_charge(val))
            charge_row.addWidget(btn)
            self.charge_buttons.append(btn)
        sova_vbox.addLayout(charge_row)

        # Bounce buttons
        bounce_lbl = QLabel("SỐ NHỊP NẢY (BOUNCES):")
        bounce_lbl.setStyleSheet("font-family: 'Segoe UI'; font-size: 9px; font-weight: 700; color: #94a3b8; border: none;")
        sova_vbox.addWidget(bounce_lbl)

        bounce_row = QHBoxLayout()
        bounce_row.setSpacing(4)
        self.bounce_buttons: list[QPushButton] = []
        bounce_labels = ["0 Lần nảy", "1 Nhịp", "2 Nhịp"]
        for b_idx, b_text in enumerate(bounce_labels):
            btn = QPushButton(b_text)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, val=b_idx: self.set_sova_bounces(val))
            bounce_row.addWidget(btn)
            self.bounce_buttons.append(btn)
        sova_vbox.addLayout(bounce_row)

        self.content_layout.addWidget(self.sova_box)
        self.content_layout.addStretch(1)

        self.scroll.setWidget(content_widget)
        root_layout.addWidget(self.scroll, 1)

        main_layout.addWidget(self.root_frame)

    def _connect_controller(self) -> None:
        if hasattr(self.controller, "changed"):
            self.controller.changed.connect(self.refresh_state)

    def _populate_agents_grid(self) -> None:
        # Clear existing
        while self.agents_grid.count():
            item = self.agents_grid.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.agent_cards.clear()

        # Filter agents by active role
        filtered = []
        for name, info in AGENT_CATALOG.items():
            if self.active_role == "ALL" or info.role == self.active_role:
                filtered.append(name)

        for idx, agent_name in enumerate(sorted(filtered)):
            card = DrawerAgentCard(agent_name)
            card.clicked.connect(self.select_agent)
            r, c = divmod(idx, 2)
            self.agents_grid.addWidget(card, r, c)
            self.agent_cards[agent_name] = card

    def _on_role_filter_changed(self, role: str) -> None:
        self.active_role = role
        self._update_role_btn_styles()
        self._populate_agents_grid()
        self.refresh_state()

    def _update_role_btn_styles(self) -> None:
        for r, btn in self.role_buttons.items():
            is_act = (r == self.active_role)
            if is_act:
                btn.setStyleSheet(
                    f"background: {FORMULA_RED}; color: #ffffff; font-family: 'Segoe UI'; font-weight: 800; font-size: 9px; padding: 4px 6px; border-radius: 5px; border: none;"
                )
            else:
                btn.setStyleSheet(
                    "background: rgba(20, 24, 36, 0.60); color: #94a3b8; font-family: 'Segoe UI'; font-weight: 700; font-size: 9px; padding: 4px 6px; border-radius: 5px; border: 1px solid rgba(255, 255, 255, 0.08);"
                )

    def update_screen_geometry(self, screen_geo: QRect) -> None:
        x = screen_geo.x() if self.drawer_side == "left" else (screen_geo.x() + screen_geo.width() - DRAWER_WIDTH)
        target_geo = QRect(x, screen_geo.y(), DRAWER_WIDTH, screen_geo.height())
        if self.geometry() != target_geo:
            self.setGeometry(target_geo)
            self.setFixedWidth(DRAWER_WIDTH)
            self.setMaximumWidth(DRAWER_WIDTH)
            self.setMinimumWidth(DRAWER_WIDTH)
            self._update_drawer_style()

    def toggle_drawer(self) -> None:
        if self.isVisible():
            self.hide()
            self.drawer_closed.emit()
        else:
            self.drawer_side = str(self.controller.config.get("drawer_side", self.drawer_side)).lower()
            if self.drawer_side not in ("left", "right"):
                self.drawer_side = "left"
            self.update_geometry()
            self.refresh_state()
            self.show()
            self.raise_()
            self.activateWindow()

    def select_map(self, map_name: str) -> None:
        if self.controller.config.get("active_map", "").lower() == map_name.lower():
            return
        self.controller.update_config(active_map=map_name)

    def select_agent(self, agent_name: str) -> None:
        if self.active_agent.lower() == agent_name.lower() and self.ability_cards:
            return
        self.active_agent = agent_name
        abilities = get_abilities_for_agent(agent_name)
        if abilities:
            first_ability = abilities[0].key
            if self.controller.config.get("active_ability") != first_ability:
                self.controller.select_ability(first_ability)
            else:
                self.refresh_state()

    def select_ability(self, ability_key: str) -> None:
        if self.controller.config.get("active_ability") == ability_key:
            return
        self.controller.select_ability(ability_key)

    def set_sova_charge(self, charge: int) -> None:
        if int(self.controller.config.get("sova_charge", 0)) == charge:
            return
        self.controller.update_config(sova_charge=charge)

    def set_sova_bounces(self, bounces: int) -> None:
        if int(self.controller.config.get("sova_bounces", 0)) == bounces:
            return
        self.controller.update_config(sova_bounces=bounces)

    def refresh_state(self) -> None:
        cfg = getattr(self.controller, "config", {})
        active_map = cfg.get("active_map", "Ascent")
        active_ability = cfg.get("active_ability", "brimstone_molotov_plane")
        sova_charge = int(cfg.get("sova_charge", 0))
        sova_bounces = int(cfg.get("sova_bounces", 0))

        # Detect agent from active ability if active_agent not explicitly set
        agent_from_ab = get_agent_for_ability(active_ability)
        if agent_from_ab != "Unknown":
            self.active_agent = agent_from_ab

        # Update map cards active state
        for name, card in self.map_cards.items():
            card.set_active(name.lower() == active_map.lower())

        # Update agent cards active state
        for name, card in self.agent_cards.items():
            card.set_active(name.lower() == self.active_agent.lower())

        # Update skills list only if agent changed or cards need reconstruction
        new_abilities = get_abilities_for_agent(self.active_agent)
        existing_keys = [info.key for info in self.current_abilities]
        new_keys = [info.key for info in new_abilities]

        if existing_keys != new_keys or not self.ability_cards:
            self.current_abilities = new_abilities
            while self.skills_layout.count():
                item = self.skills_layout.takeAt(0)
                w = item.widget()
                if w:
                    w.hide()
                    w.setParent(None)
                    w.deleteLater()
            self.ability_cards.clear()

            for info in self.current_abilities:
                card = DrawerAbilityCard(info, is_active=(info.key == active_ability))
                card.clicked.connect(self.select_ability)
                self.skills_layout.addWidget(card)
                self.ability_cards[info.key] = card
        else:
            for key, card in self.ability_cards.items():
                card.set_active(key == active_ability)

        # Sova controls visibility
        is_sova = (self.active_agent.lower() == "sova")
        self.sova_box.setVisible(is_sova)
        if is_sova:
            for idx, btn in enumerate(self.charge_buttons):
                is_act = (idx == sova_charge)
                btn.setStyleSheet(
                    f"background: {FORMULA_RED}; color: #ffffff; font-weight: bold; font-size: 9px; padding: 4px; border-radius: 6px; border: none;"
                    if is_act else
                    "background: rgba(22, 28, 42, 0.70); color: #94a3b8; font-size: 9px; padding: 4px; border-radius: 6px; border: 1px solid rgba(255, 255, 255, 0.08);"
                )
            for idx, btn in enumerate(self.bounce_buttons):
                is_act = (idx == sova_bounces)
                btn.setStyleSheet(
                    f"background: {FORMULA_RED}; color: #ffffff; font-weight: bold; font-size: 9px; padding: 4px; border-radius: 6px; border: none;"
                    if is_act else
                    "background: rgba(22, 28, 42, 0.70); color: #94a3b8; font-size: 9px; padding: 4px; border-radius: 6px; border: 1px solid rgba(255, 255, 255, 0.08);"
                )

        # Update status pill
        ab_name = active_ability
        for ab in self.current_abilities:
            if ab.key == active_ability:
                ab_name = ab.name_en
                break
        self.status_pill.setText(f"[ {active_map.upper()} · {self.active_agent.upper()} · {ab_name.upper()} ]")

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._can_auto_close = False
        QTimer.singleShot(150, self._enable_auto_close)

    def _enable_auto_close(self) -> None:
        if self.isVisible():
            self._can_auto_close = True

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.ActivationChange:
            if getattr(self, "_can_auto_close", False) and not self.isActiveWindow():
                self.hide()
                self.drawer_closed.emit()
        super().changeEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            self.drawer_closed.emit()
            event.accept()
            return

        # Check if pressed key matches quick_menu hotkey (e.g. Alt+M)
        cfg_hotkeys = getattr(self.controller, "config", {}).get("hotkeys", {})
        qm_hotkey = cfg_hotkeys.get("quick_menu", "Alt+M").strip().upper()

        parts = []
        mods = event.modifiers()
        if mods & Qt.KeyboardModifier.ControlModifier:
            parts.append("CTRL")
        if mods & Qt.KeyboardModifier.AltModifier:
            parts.append("ALT")
        if mods & Qt.KeyboardModifier.ShiftModifier:
            parts.append("SHIFT")

        key = event.key()
        k_str = None
        if Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
            k_str = chr(ord("A") + (key - Qt.Key.Key_A))
        elif Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
            k_str = chr(ord("0") + (key - Qt.Key.Key_0))
        elif Qt.Key.Key_F1 <= key <= Qt.Key.Key_F24:
            k_str = f"F{key - Qt.Key.Key_F1 + 1}"

        if k_str:
            parts.append(k_str)
            pressed_combo = "+".join(parts)
            if pressed_combo == qm_hotkey:
                self.hide()
                self.drawer_closed.emit()
                event.accept()
                return

        super().keyPressEvent(event)
