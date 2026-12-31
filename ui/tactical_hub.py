"""Tactical Hub components replicating the exact Mockup V5 design.

Includes:
1. Map Carousel: Horizontal scrollable cards (148x72) with map splash, Segoe UI typography, and unselected dimming.
2. Agent Grid: Role filter tabs (ALL, INITIATOR, CONTROLLER, SENTINEL, DUELIST) + thematic agent cards (148x72) with unselected dimming.
3. Tactical Skill Dock: Detailed ability cards with official vector icons, dual naming,
   multi-colored tags, detailed descriptions, ACTIVE/SELECT badges, and embedded Sova controls.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal, QSize, QPointF, QRectF
from PyQt6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPixmap,
    QLinearGradient,
    QPen,
    QBrush,
    QResizeEvent,
)
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
    QGridLayout,
)

from core.asset_resolver import get_asset_path
from core.ballistics import MAP_DATA
from core.tactical_catalog import (
    AGENT_CATALOG,
    ROLES,
    ROLE_METADATA,
    AbilityInfo,
    AbilityTag,
    get_abilities_for_agent,
    get_agent_info,
)
from ui.hotkey_widget import HotkeyButton, format_binding_display

LOGGER = logging.getLogger(__name__)


class MapCardItem(QFrame):
    """Horizontal map card (148x72) with splash background, centered map name, and unselected dimming."""

    clicked = pyqtSignal(str)

    def __init__(self, map_name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.map_name = map_name
        self.is_active = False
        self.setFixedSize(148, 72)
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

        # Rounded clip path for smooth 10px rounded corners
        clip_path = QPainterPath()
        clip_path.addRoundedRect(0.5, 0.5, w - 1, h - 1, 10.0, 10.0)
        painter.setClipPath(clip_path)

        # Unselected dimming mechanism (opacity 0.65 when inactive, 1.0 when active)
        painter.setOpacity(1.0 if self.is_active else 0.65)

        # Background image
        if self._pixmap and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(
                w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
            )
            sx = max(0, (scaled.width() - w) // 2)
            sy = max(0, (scaled.height() - h) // 2)
            painter.drawPixmap(0, 0, scaled, sx, sy, w, h)
        else:
            painter.fillRect(0, 0, w, h, QColor("#111827"))

        # Dark gradient overlay: linear-gradient(180deg, rgba(8,13,20,0.15) 0%, rgba(8,13,20,0.7) 100%)
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor(8, 13, 20, 40))
        grad.setColorAt(1.0, QColor(8, 13, 20, 180))
        painter.fillRect(0, 0, w, h, grad)

        # Border & Glow
        if self.is_active:
            glow_pen = QPen(QColor(225, 6, 0, 90), 4)
            painter.setPen(glow_pen)
            painter.drawRoundedRect(1, 1, w - 2, h - 2, 10, 10)
            pen = QPen(QColor("#e10600"), 2)
            painter.setPen(pen)
            painter.drawRoundedRect(1, 1, w - 2, h - 2, 10, 10)
        else:
            pen = QPen(QColor("#1f212a"), 1)
            painter.setPen(pen)
            painter.drawRoundedRect(0, 0, w - 1, h - 1, 10, 10)

        # Centered Map Name (Font: Segoe UI, Weight: 800, Size: 12pt, Spacing: 1.5px, Drop Shadow)
        font = QFont("Segoe UI", 12, QFont.Weight.ExtraBold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.5)
        painter.setFont(font)
        # Drop shadow: 0 2px 6px rgba(0,0,0,0.9)
        painter.setPen(QColor(0, 0, 0, 230))
        painter.drawText(0, 2, w, h, Qt.AlignmentFlag.AlignCenter, self.map_name.upper())
        painter.setPen(QColor("#ffffff"))
        painter.drawText(0, 0, w, h, Qt.AlignmentFlag.AlignCenter, self.map_name.upper())


class MapCarouselWidget(QWidget):
    """Section 1: Inline Map Carousel with Segoe UI typography and unselected dimming."""

    map_selected = pyqtSignal(str)

    def __init__(self, current_map: str = "Sunset", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.current_map = current_map
        self.cards: dict[str, MapCardItem] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Header
        hdr = QHBoxLayout()
        title_lbl = QLabel("1. BẢN ĐỒ (MAP)")
        title_lbl.setStyleSheet("font-family: 'Segoe UI'; font-size: 11px; font-weight: 800; color: #94a3b8; letter-spacing: 1.5px;")
        hdr.addWidget(title_lbl)

        hdr.addStretch()

        self.cur_map_lbl = QLabel(f"Đang chọn: {current_map.upper()}")
        self.cur_map_lbl.setStyleSheet("font-family: 'Segoe UI'; font-size: 11px; color: #00f5c4; font-weight: 800; letter-spacing: 0.5px;")
        hdr.addWidget(self.cur_map_lbl)
        layout.addLayout(hdr)

        # Scroll Area for Carousel
        self.scroll = QScrollArea()
        self.scroll.setFixedHeight(88)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("background: transparent; border: none;")

        container = QWidget()
        row = QHBoxLayout(container)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)

        for map_name in sorted(MAP_DATA.keys()):
            card = MapCardItem(map_name)
            card.set_active(map_name.lower() == current_map.lower())
            card.clicked.connect(self._on_map_clicked)
            row.addWidget(card)
            self.cards[map_name] = card

        row.addStretch()
        self.scroll.setWidget(container)
        layout.addWidget(self.scroll)

    def set_selected_map(self, map_name: str) -> None:
        if self.current_map.lower() == map_name.lower():
            return
        self.current_map = map_name
        self.cur_map_lbl.setText(f"Đang chọn: {map_name.upper()}")
        for k, c in self.cards.items():
            active = (k.lower() == map_name.lower())
            c.set_active(active)
            if active:
                self.scroll.ensureWidgetVisible(c)

    def _on_map_clicked(self, map_name: str) -> None:
        self.set_selected_map(map_name)
        self.map_selected.emit(map_name)


class AgentCardItem(QFrame):
    """Horizontal agent card (148x72) with thematic colors, avatar art, and unselected dimming."""

    clicked = pyqtSignal(str)

    def __init__(self, agent_name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.agent_name = agent_name
        self.info = get_agent_info(agent_name)
        self.is_active = False

        self.setFixedSize(148, 72)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._bg_pixmap: QPixmap | None = None
        self._icon_pixmap: QPixmap | None = None
        clean_name = agent_name.lower().replace("/", "_").replace(" ", "_")
        bg_path = get_asset_path(f"assets/agents/{clean_name}_bg.png")
        icon_path = get_asset_path(f"assets/agents/{clean_name}_icon.png")
        if not icon_path.exists():
            icon_path = get_asset_path(f"assets/agents/{clean_name}.png")
        if bg_path.exists():
            self._bg_pixmap = QPixmap(str(bg_path))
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

        # Rounded clip path for smooth 10px rounded corners
        clip_path = QPainterPath()
        clip_path.addRoundedRect(0.5, 0.5, w - 1, h - 1, 10.0, 10.0)
        painter.setClipPath(clip_path)

        # Unselected dimming mechanism (opacity 0.65 when inactive, 1.0 when active)
        painter.setOpacity(1.0 if self.is_active else 0.65)

        theme_col = QColor(getattr(self.info, "theme_bg_color", "#0c4a6e"))

        # 1. Base thematic background color
        painter.fillRect(0, 0, w, h, theme_col)

        # 2. Background glyph art
        if self._bg_pixmap and not self._bg_pixmap.isNull():
            scaled_bg = self._bg_pixmap.scaled(
                w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
            )
            sx = max(0, (scaled_bg.width() - w) // 2)
            sy = max(0, (scaled_bg.height() - h) // 2)
            painter.drawPixmap(0, 0, scaled_bg, sx, sy, w, h)

        # 3. Agent display icon on right side (right: -8px, top: -6px, height: 86px, opacity: 0.35)
        if self._icon_pixmap and not self._icon_pixmap.isNull():
            current_op = painter.opacity()
            painter.setOpacity(current_op * 0.38)
            icon_sz = 86
            scaled_icon = self._icon_pixmap.scaled(
                icon_sz, icon_sz, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            painter.drawPixmap(w - icon_sz + 8, -6, scaled_icon)
            painter.setOpacity(current_op)

        # 4. Thematic color gradient overlay (90deg: rgba(R,G,B, 0.88) -> rgba(R,G,B, 0.55) -> rgba(R,G,B, 0.88))
        r, g, b = theme_col.red(), theme_col.green(), theme_col.blue()
        grad = QLinearGradient(0, 0, w, 0)
        grad.setColorAt(0.0, QColor(r, g, b, 225))
        grad.setColorAt(0.5, QColor(r, g, b, 140))
        grad.setColorAt(1.0, QColor(r, g, b, 225))
        painter.fillRect(0, 0, w, h, grad)

        # 5. Border & Glow
        if self.is_active:
            glow_pen = QPen(QColor(225, 6, 0, 90), 4)
            painter.setPen(glow_pen)
            painter.drawRoundedRect(1, 1, w - 2, h - 2, 10, 10)
            pen = QPen(QColor("#e10600"), 2)
            painter.setPen(pen)
            painter.drawRoundedRect(1, 1, w - 2, h - 2, 10, 10)
        else:
            pen = QPen(QColor("#1f212a"), 1)
            painter.setPen(pen)
            painter.drawRoundedRect(0, 0, w - 1, h - 1, 10, 10)

        # 6. Centered Agent Name (Font: Segoe UI, Weight: 800, Size: 12pt, Spacing: 2.0px, Drop Shadow)
        font = QFont("Segoe UI", 12, QFont.Weight.ExtraBold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2.0)
        painter.setFont(font)
        # Drop shadow: 0 2px 6px rgba(0,0,0,0.9)
        painter.setPen(QColor(0, 0, 0, 230))
        painter.drawText(0, 2, w, h, Qt.AlignmentFlag.AlignCenter, self.agent_name.upper())
        painter.setPen(QColor("#ffffff"))
        painter.drawText(0, 0, w, h, Qt.AlignmentFlag.AlignCenter, self.agent_name.upper())


class AgentSectionWidget(QWidget):
    """Section 2: Role filter tabs + Inline Agent Grid."""

    agent_selected = pyqtSignal(str)

    def __init__(self, current_agent: str = "Sova", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.current_agent = current_agent
        self.cards: dict[str, AgentCardItem] = {}
        self.role_buttons: dict[str, QPushButton] = {}
        self.active_role = "ALL"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Header with Role Tabs
        hdr = QHBoxLayout()
        title_lbl = QLabel("2. ĐẶC VỤ (AGENT)")
        title_lbl.setStyleSheet("font-family: 'Segoe UI'; font-size: 11px; font-weight: 800; color: #94a3b8; letter-spacing: 1.5px;")
        hdr.addWidget(title_lbl)

        hdr.addStretch()

        # Role Buttons
        roles_layout = QHBoxLayout()
        roles_layout.setSpacing(6)
        for role in ROLES:
            btn = QPushButton(role)
            btn.setFixedHeight(28)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if role != "ALL":
                btn.setIcon(self._create_role_icon(role, active=(role == self.active_role)))
                btn.setIconSize(QSize(13, 13))
            btn.clicked.connect(lambda checked, r=role: self.filter_role(r))
            self.role_buttons[role] = btn
            roles_layout.addWidget(btn)
        role_container = QWidget()
        role_container.setLayout(roles_layout)
        role_scroll = QScrollArea()
        role_scroll.setWidget(role_container)
        role_scroll.setFixedHeight(46)
        role_scroll.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        role_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        role_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        role_scroll.setStyleSheet('background: transparent; border: none;')
        hdr.addWidget(role_scroll, 1)
        layout.addLayout(hdr)

        self._update_role_btn_styles()

        # Scroll Area for Agent Cards Grid
        self.scroll = QScrollArea()
        self.scroll.setFixedHeight(88)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("background: transparent; border: none;")

        container = QWidget()
        self.cards_row = QHBoxLayout(container)
        self.cards_row.setContentsMargins(0, 0, 0, 0)
        self.cards_row.setSpacing(10)

        for agent_name in sorted(AGENT_CATALOG.keys()):
            card = AgentCardItem(agent_name)
            card.set_active(agent_name.lower() == current_agent.lower())
            card.clicked.connect(self._on_agent_clicked)
            self.cards_row.addWidget(card)
            self.cards[agent_name] = card

        self.cards_row.addStretch()
        self.scroll.setWidget(container)
        layout.addWidget(self.scroll)

    def filter_role(self, role: str) -> None:
        self.active_role = role
        self._update_role_btn_styles()
        for name, card in self.cards.items():
            info = AGENT_CATALOG[name]
            visible = (role == "ALL") or (info.role == role)
            card.setVisible(visible)

    def set_selected_agent(self, agent_name: str) -> None:
        if self.current_agent.lower() == agent_name.lower():
            return
        self.current_agent = agent_name
        for k, c in self.cards.items():
            active = (k.lower() == agent_name.lower())
            c.set_active(active)
            if active:
                self.scroll.ensureWidgetVisible(c)

    def _on_agent_clicked(self, agent_name: str) -> None:
        self.set_selected_agent(agent_name)
        self.agent_selected.emit(agent_name)

    @staticmethod
    def _create_role_icon(role: str, active: bool) -> QIcon:
        role_key = role.lower()
        path = get_asset_path(f"assets/roles/{role_key}.png")
        if not path.exists():
            return QIcon()
        pix = QPixmap(str(path))
        if pix.isNull():
            return QIcon()
        tinted = QPixmap(pix.size())
        tinted.fill(Qt.GlobalColor.transparent)
        painter = QPainter(tinted)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(0, 0, pix)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        color = QColor("#080d14") if active else QColor("#94a3b8")
        painter.fillRect(tinted.rect(), color)
        painter.end()
        return QIcon(tinted)

    def _update_role_btn_styles(self) -> None:
        for r, btn in self.role_buttons.items():
            is_act = (r == self.active_role)
            if r != "ALL":
                btn.setIcon(self._create_role_icon(r, active=is_act))
            if is_act:
                btn.setStyleSheet(
                    "font-family: 'Segoe UI'; background: #e10600; color: #ffffff; font-weight: 800; font-size: 10px; padding: 4px 10px; border-radius: 5px; border: none; letter-spacing: 0.8px;"
                )
            else:
                btn.setStyleSheet(
                    "font-family: 'Segoe UI'; background: #121319; color: #94a3b8; font-size: 10px; font-weight: 700; padding: 4px 10px; border-radius: 5px; border: 1px solid #20222a; letter-spacing: 0.8px;"
                )


class TacticalSkillCardItem(QFrame):
    """Detailed horizontal ability card replicating Mockup V5 with multi-tags and description."""

    clicked = pyqtSignal(str)

    def __init__(self, info: AbilityInfo, accent_color: str, is_active: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TacticalSkillCardItem")
        self.info = info
        self.accent_color = accent_color
        self.is_active = is_active
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(90)

        self._load_ui()
        self.update_style()

    def _load_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(16)

        # 1. Vector Ability Icon (48x48) with glow
        self.icon_frame = QFrame()
        self.icon_frame.setObjectName("AbilityIconFrame")
        self.icon_frame.setFixedSize(48, 48)
        self.icon_frame.setStyleSheet(
            "background: rgba(0,0,0,0.5); border: 1px solid rgba(255,255,255,0.1); border-radius: 8px;"
        )
        icon_layout = QVBoxLayout(self.icon_frame)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        self.icon_lbl = QLabel()
        self.icon_lbl.setStyleSheet("border: none; background: transparent;")
        self.icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        p = get_asset_path(self.info.icon_asset)
        if not p.exists():
            p = get_asset_path(f"assets/abilities/{Path(self.info.icon_asset).stem}.png")
        if p.exists():
            pix = QPixmap(str(p)).scaled(36, 36, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self.icon_lbl.setPixmap(pix)
        else:
            self.icon_lbl.setText("✦")
            self.icon_lbl.setStyleSheet(f"border: none; background: transparent; font-family: 'Segoe UI'; color: {self.accent_color}; font-size: 18px;")
        icon_layout.addWidget(self.icon_lbl)
        layout.addWidget(self.icon_frame)

        # 2. Text Details: Vietnamese Name + (English Name) + Multi-Tags + Description
        vbox = QVBoxLayout()
        vbox.setSpacing(4)

        # Row 1: Dual Name
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        self.title_lbl = QLabel(self.info.name_vi)
        self.title_lbl.setStyleSheet("border: none; background: transparent; font-family: 'Segoe UI'; font-size: 15px; font-weight: 800; color: #ffffff; letter-spacing: 0.5px;")
        title_row.addWidget(self.title_lbl)

        self.en_lbl = QLabel(f"({self.info.name_en})")
        self.en_lbl.setStyleSheet("border: none; background: transparent; font-family: 'Segoe UI'; font-size: 11px; color: #64748b; font-style: italic;")
        title_row.addWidget(self.en_lbl)
        title_row.addStretch()
        vbox.addLayout(title_row)

        # Row 2: Tactical Multi-Tags
        tags_row = QHBoxLayout()
        tags_row.setSpacing(6)
        if self.info.tags:
            for tag in self.info.tags:
                tag_lbl = QLabel(tag.label)
                tag_lbl.setStyleSheet(
                    f"font-family: 'Segoe UI'; font-size: 9px; font-weight: 800; background: {tag.bg_color}; color: {tag.text_color}; border: 1px solid {tag.border_color}; padding: 2px 7px; border-radius: 3px; letter-spacing: 0.5px;"
                )
                tags_row.addWidget(tag_lbl)
        else:
            tag_lbl = QLabel(self.info.tactical_tag)
            tag_lbl.setStyleSheet(
                "font-family: 'Segoe UI'; font-size: 9px; font-weight: 800; background: rgba(225,6,0,0.12); color: #ff2800; border: 1px solid rgba(225,6,0,0.3); padding: 2px 7px; border-radius: 3px; letter-spacing: 0.5px;"
            )
            tags_row.addWidget(tag_lbl)
        tags_row.addStretch()
        vbox.addLayout(tags_row)

        # Row 3: Tactical Description (Fixed height to prevent card height jumping)
        self.desc_lbl = QLabel(self.info.description or "Thông số đạn đạo chuyên nghiệp cho quỹ đạo bay và góc ngắm.")
        self.desc_lbl.setFixedHeight(30)
        self.desc_lbl.setWordWrap(True)
        self.desc_lbl.setStyleSheet("border: none; background: transparent; font-family: 'Segoe UI'; font-size: 11px; color: #94a3b8; line-height: 1.4;")
        vbox.addWidget(self.desc_lbl)

        layout.addLayout(vbox, 1)

    def set_active(self, active: bool) -> None:
        self.is_active = active
        self.update_style()

    def update_style(self) -> None:
        if self.is_active:
            self.setStyleSheet("""
                #TacticalSkillCardItem {
                    background: #101117;
                    border: 2px solid #e10600;
                    border-radius: 10px;
                }
                #TacticalSkillCardItem QLabel {
                    border: none;
                    background: transparent;
                }
            """)
        else:
            self.setStyleSheet("""
                #TacticalSkillCardItem {
                    background: #0d0e13;
                    border: 1px solid #1f212a;
                    border-radius: 10px;
                }
                #TacticalSkillCardItem:hover {
                    border-color: #3b3e4e;
                    background: #14151c;
                }
                #TacticalSkillCardItem QLabel {
                    border: none;
                    background: transparent;
                }
            """)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.info.key)
        super().mousePressEvent(event)


class TacticalSkillDockWidget(QFrame):
    """Section 3: Tactical Skill Dock matching Mockup V5."""

    ability_selected = pyqtSignal(str)
    charge_changed = pyqtSignal(int)
    bounce_cycled = pyqtSignal()
    quick_switch_hotkey_changed = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.current_agent = ""
        self.active_ability_key = ""
        self._quick_key_raw = "Alt+]"
        self.cards: dict[str, TacticalSkillCardItem] = {}
        self._is_two_col = False

        self.setStyleSheet("""
            QFrame#SkillDockFrame {
                background: #0a0b0e;
                border: 1px solid #1c1d25;
                border-radius: 10px;
            }
        """)
        self.setObjectName("SkillDockFrame")

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 14, 16, 14)
        main_layout.setSpacing(12)

        # Header
        hdr = QHBoxLayout()
        self.dock_title = QLabel("3. KỸ NĂNG SOVA")
        self.dock_title.setStyleSheet("font-family: 'Segoe UI'; font-size: 12px; font-weight: 800; color: #e10600; letter-spacing: 1px;")
        hdr.addWidget(self.dock_title)

        hdr.addStretch()

        # In-game Hotkey Pill - subtle dark frame without highlight border
        pill = QFrame()
        pill.setStyleSheet("background: #111218; border: 1px solid #1f212a; border-radius: 14px;")
        pill_layout = QHBoxLayout(pill)
        pill_layout.setContentsMargins(10, 3, 10, 3)
        pill_layout.setSpacing(6)

        pill_text = QLabel("Đổi chiêu trong game:")
        pill_text.setStyleSheet("font-family: 'Segoe UI'; font-size: 10px; color: #94a3b8;")
        pill_layout.addWidget(pill_text)

        self.pill_key = HotkeyButton()
        self.pill_key.setFixedHeight(22)
        self.pill_key.setToolTip("Nhấp để đổi phím tắt chuyển chiêu nhanh (ESC hủy)")
        self.pill_key.setStyleSheet("""
            QPushButton {
                font-family: 'Segoe UI';
                background: #181920;
                color: #cbd5e1;
                font-weight: 800;
                font-size: 10px;
                padding: 1px 7px;
                border-radius: 4px;
                border: 1px solid #282a36;
            }
            QPushButton:hover {
                background: #240808;
                border-color: #e10600;
                color: #ff2800;
            }
        """)
        self.pill_key.key_captured.connect(self._on_quick_key_captured)
        self.pill_key.cancelled.connect(self._on_quick_key_cancelled)
        self.set_quick_switch_hotkey("Alt+]")
        pill_layout.addWidget(self.pill_key)

        hdr.addWidget(pill)
        self.header_layout = hdr
        main_layout.addLayout(hdr)

        # Cards container with responsive layout support
        self.cards_holder = QWidget()
        self.cards_holder.setStyleSheet("background: transparent; border: none;")
        self.skills_container = QVBoxLayout(self.cards_holder)
        self.skills_container.setContentsMargins(0, 0, 0, 0)
        self.skills_container.setSpacing(10)
        main_layout.addWidget(self.cards_holder)

        # Sova Custom Bar (Charge & Bounce)
        self.sova_bar = QFrame()
        self.sova_bar.setStyleSheet("background: #090a0e; border: 1px solid #1c1d25; border-radius: 8px; padding: 8px;")
        sova_layout = QHBoxLayout(self.sova_bar)
        sova_layout.setContentsMargins(12, 8, 12, 8)
        sova_layout.setSpacing(12)
        self.sova_flow = sova_layout
        charge_group, bounce_group = QWidget(), QWidget()
        charge_row, bounce_row = QVBoxLayout(charge_group), QHBoxLayout(bounce_group)
        charge_row.setContentsMargins(0, 0, 0, 0)
        bounce_row.setContentsMargins(0, 0, 0, 0)
        charge_row.setSpacing(6)
        bounce_row.setSpacing(6)
        sova_layout.addWidget(charge_group)
        sova_layout.addWidget(bounce_group)

        lbl_c = QLabel("CHARGE LEVEL:")
        lbl_c.setStyleSheet("font-family: 'Segoe UI'; font-size: 11px; font-weight: 700; color: #ff2800; letter-spacing: 0.5px;")
        charge_row.addWidget(lbl_c)
        self.charge_grid = QGridLayout()
        self.charge_grid.setSpacing(6)
        charge_row.addLayout(self.charge_grid)
        self._charge_columns = 2

        self.charge_buttons: list[QPushButton] = []
        for i, text in enumerate(["0 BARS (TAP)", "1 BAR", "2 BARS", "FULL (3 BARS)"]):
            b = QPushButton(text)
            b.setFixedHeight(28)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda checked, idx=i: self._on_charge_clicked(idx))
            self.charge_buttons.append(b)
            self.charge_grid.addWidget(b, i // 2, i % 2)


        lbl_b = QLabel("BOUNCES:")
        lbl_b.setStyleSheet("font-family: 'Segoe UI'; font-size: 11px; font-weight: 700; color: #ff2800; letter-spacing: 0.5px;")
        bounce_row.addWidget(lbl_b)

        self.bounce_badge = QPushButton("0 BOUNCE")
        self.bounce_badge.setFixedHeight(26)
        self.bounce_badge.setFixedWidth(88)
        self.bounce_badge.setStyleSheet("font-family: 'Segoe UI'; background: #e10600; color: white; font-weight: 800; font-size: 10px; padding: 3px 8px; border-radius: 3px; border: none;")
        self.bounce_badge.clicked.connect(self.bounce_cycled.emit)
        bounce_row.addWidget(self.bounce_badge)

        lbl_kb = QLabel("Alt+B")
        self.bounce_key_label = lbl_kb
        lbl_kb.setStyleSheet("font-family: 'Segoe UI'; font-size: 9px; font-weight: 800; color: #ff2800; background: rgba(225,6,0,0.12); padding: 2px 6px; border-radius: 3px; border: 1px solid rgba(225,6,0,0.3);")
        bounce_row.addWidget(lbl_kb)

        sova_layout.addStretch()
        main_layout.addWidget(self.sova_bar)

    def _rebuild_cards_layout(self, two_columns: bool) -> None:
        """Dynamically toggle cards between 1-column list and 2-column grid."""
        self._is_two_col = two_columns
        cards_list = list(self.cards.values())
        while self.skills_container.count() > 0:
            self.skills_container.takeAt(0)

        QWidget().setLayout(self.cards_holder.layout())

        if two_columns and len(cards_list) >= 2:
            grid = QGridLayout(self.cards_holder)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setSpacing(10)
            for i, card in enumerate(cards_list):
                r = i // 2
                c = i % 2
                if len(cards_list) % 2 == 1 and i == len(cards_list) - 1:
                    grid.addWidget(card, r, 0, 1, 2)
                else:
                    grid.addWidget(card, r, c)
            self.skills_container = grid
        else:
            vbox = QVBoxLayout(self.cards_holder)
            vbox.setContentsMargins(0, 0, 0, 0)
            vbox.setSpacing(10)
            for card in cards_list:
                vbox.addWidget(card)
            self.skills_container = vbox

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, 'charge_grid'):
            needed = sum(button.minimumSizeHint().width() for button in self.charge_buttons) + 18
            columns = 4 if self.width() >= needed + 90 else 2
            if columns != self._charge_columns:
                while self.charge_grid.count():
                    self.charge_grid.takeAt(0)
                for i, button in enumerate(self.charge_buttons):
                    self.charge_grid.addWidget(button, i // columns, i % columns)
                self._charge_columns = columns
        # Threshold: if dock widget width >= 700 and at least 2 cards, use 2 columns
        should_two = (event.size().width() >= 700) and len(self.cards) >= 2
        if should_two != self._is_two_col:
            self._rebuild_cards_layout(should_two)

    def set_agent(self, agent_name: str, active_ability_key: str = "") -> None:
        self.dock_title.setText(f"3. KỸ NĂNG {agent_name.upper()}")
        self.sova_bar.setVisible(agent_name.upper() == "SOVA")

        # If agent is already loaded, only toggle active card without destroying/recreating cards
        if self.current_agent.lower() == agent_name.lower() and self.cards:
            if active_ability_key:
                self.set_active_ability(active_ability_key)
            return

        self.current_agent = agent_name
        # Clear existing cards immediately
        while self.skills_container.count() > 0:
            item = self.skills_container.takeAt(0)
            widget = item.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
        self.cards.clear()

        info = get_agent_info(agent_name)
        abilities = get_abilities_for_agent(agent_name)
        if not active_ability_key or active_ability_key not in [a.key for a in abilities]:
            active_ability_key = abilities[0].key if abilities else ""
        self.active_ability_key = active_ability_key

        is_two = (self.width() >= 700) and len(abilities) >= 2
        self._is_two_col = is_two

        QWidget().setLayout(self.cards_holder.layout())
        if is_two:
            grid = QGridLayout(self.cards_holder)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setSpacing(10)
            self.skills_container = grid
        else:
            vbox = QVBoxLayout(self.cards_holder)
            vbox.setContentsMargins(0, 0, 0, 0)
            vbox.setSpacing(10)
            self.skills_container = vbox

        for i, ab in enumerate(abilities):
            item = TacticalSkillCardItem(
                info=ab,
                accent_color=info.accent_color,
                is_active=(ab.key == self.active_ability_key),
            )
            item.clicked.connect(self._on_card_clicked)
            if is_two:
                r = i // 2
                c = i % 2
                if len(abilities) % 2 == 1 and i == len(abilities) - 1:
                    self.skills_container.addWidget(item, r, 0, 1, 2)
                else:
                    self.skills_container.addWidget(item, r, c)
            else:
                self.skills_container.addWidget(item)
            self.cards[ab.key] = item

    def set_active_ability(self, ability_key: str) -> None:
        self.active_ability_key = ability_key
        for key, card in self.cards.items():
            card.set_active(key == ability_key)

    def _on_card_clicked(self, ability_key: str) -> None:
        self.set_active_ability(ability_key)
        self.ability_selected.emit(ability_key)

    def _on_charge_clicked(self, level: int) -> None:
        self.set_charge_ui(level)
        self.charge_changed.emit(level)

    def set_charge_ui(self, level: int) -> None:
        for i, btn in enumerate(self.charge_buttons):
            if i == level:
                btn.setStyleSheet("font-family: 'Segoe UI'; background: #e10600; color: white; font-weight: 800; font-size: 11px; padding: 4px 12px; border-radius: 4px; border: 1px solid #ff2800;")
            else:
                btn.setStyleSheet("font-family: 'Segoe UI'; background: #14151b; color: #94a3b8; font-size: 11px; padding: 4px 12px; border-radius: 4px; border: 1px solid #242630;")

    def set_sova_state(self, charge: int, bounces: int) -> None:
        self.set_charge_ui(charge)
        bounce_texts = ["0 BOUNCE", "1 BOUNCE", "2 BOUNCES"]
        txt = bounce_texts[bounces % 3]
        self.bounce_badge.setText(txt)

    def set_quick_switch_hotkey(self, key_text: str) -> None:
        self._quick_key_raw = key_text or ""
        if hasattr(self, 'pill_key') and not self.pill_key.is_recording:
            disp = format_binding_display(key_text)
            self.pill_key.setText(disp)

    def _on_quick_key_captured(self, new_key: str) -> None:
        self.set_quick_switch_hotkey(new_key)
        self.quick_switch_hotkey_changed.emit(new_key)

    def _on_quick_key_cancelled(self) -> None:
        disp = format_binding_display(getattr(self, '_quick_key_raw', ''))
        self.pill_key.setText(disp)
