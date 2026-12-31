"""Tactical Skill Dock Widget for dynamically selecting abilities of the active agent."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPaintEvent,
    QPixmap,
    QPen,
)
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.asset_resolver import get_asset_path
from core.tactical_catalog import (
    AGENT_CATALOG,
    AbilityInfo,
    get_abilities_for_agent,
    get_agent_info,
)

LOGGER = logging.getLogger(__name__)


class AbilityCardWidget(QFrame):
    """Modern tactical card representing an individual agent ability."""

    clicked = pyqtSignal()

    def __init__(
        self,
        info: AbilityInfo,
        accent_color: str = "#00f5c4",
        is_active: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.info = info
        self.accent_color = accent_color
        self.is_active = is_active
        self._icon_pixmap: QPixmap | None = None

        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(120)
        self.setMinimumWidth(210)

        self._load_icon()
        self._build_ui()
        self.update_style()

    def _load_icon(self) -> None:
        p = get_asset_path(self.info.icon_asset)
        if not p.exists():
            fallback = get_asset_path(f"assets/abilities/{Path(self.info.icon_asset).stem}.png")
            if fallback.exists():
                p = fallback
        if p.exists():
            self._icon_pixmap = QPixmap(str(p))
        else:
            self._icon_pixmap = None

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        # Top row: Icon + Names
        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        # Vector Icon container
        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(36, 36)
        if self._icon_pixmap and not self._icon_pixmap.isNull():
            scaled = self._icon_pixmap.scaled(
                36, 36, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            self.icon_lbl.setPixmap(scaled)
        else:
            self.icon_lbl.setStyleSheet(f"background: rgba(0,245,196,0.1); border: 1px solid {self.accent_color}; border-radius: 6px;")
        top_row.addWidget(self.icon_lbl)

        # Typography
        name_vbox = QVBoxLayout()
        name_vbox.setSpacing(1)

        self.vi_label = QLabel(self.info.name_vi)
        self.vi_label.setStyleSheet("font-size: 13px; font-weight: 800; color: #f8fafc;")
        name_vbox.addWidget(self.vi_label)

        self.en_label = QLabel(self.info.name_en.upper())
        self.en_label.setStyleSheet("font-family: 'Cascadia Code'; font-size: 10px; font-weight: 700; color: #94a3b8; letter-spacing: 0.5px;")
        name_vbox.addWidget(self.en_label)

        top_row.addLayout(name_vbox)
        top_row.addStretch()
        layout.addLayout(top_row)

        # Tactical bracket tag (e.g. [ RECON RADAR ])
        self.tag_label = QLabel(self.info.tactical_tag)
        self.tag_label.setStyleSheet("font-family: 'Cascadia Code'; font-size: 9px; font-weight: 700; color: #64748b; letter-spacing: 0.8px;")
        layout.addWidget(self.tag_label)

        # Action Button (ACTIVE or SELECT)
        self.action_btn = QPushButton("SELECT")
        self.action_btn.setFixedHeight(26)
        self.action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.action_btn.clicked.connect(self.clicked.emit)
        layout.addWidget(self.action_btn)

    def set_active(self, active: bool) -> None:
        self.is_active = active
        self.update_style()

    def update_style(self) -> None:
        if self.is_active:
            self.setStyleSheet(f"""
                QFrame {{
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #131c2a, stop:1 #0b111a);
                    border: 2px solid {self.accent_color};
                    border-radius: 8px;
                }}
            """)
            self.action_btn.setText("ACTIVE")
            self.action_btn.setStyleSheet(f"""
                QPushButton {{
                    background: {self.accent_color};
                    color: #080b10;
                    font-family: 'Cascadia Code';
                    font-size: 10px;
                    font-weight: 800;
                    letter-spacing: 1px;
                    border: none;
                    border-radius: 4px;
                }}
            """)
            self.tag_label.setStyleSheet(f"font-family: 'Cascadia Code'; font-size: 9px; font-weight: 700; color: {self.accent_color}; letter-spacing: 0.8px;")
        else:
            self.setStyleSheet("""
                QFrame {{
                    background: #0f1622;
                    border: 1px solid #1c2638;
                    border-radius: 8px;
                }}
                QFrame:hover {{
                    border-color: #334155;
                    background: #141d2d;
                }}
            """)
            self.action_btn.setText("SELECT")
            self.action_btn.setStyleSheet("""
                QPushButton {{
                    background: #1e293b;
                    color: #94a3b8;
                    font-family: 'Cascadia Code';
                    font-size: 10px;
                    font-weight: 700;
                    letter-spacing: 1px;
                    border: 1px solid #334155;
                    border-radius: 4px;
                }}
                QPushButton:hover {{
                    background: #334155;
                    color: #f8fafc;
                }}
            """)
            self.tag_label.setStyleSheet("font-family: 'Cascadia Code'; font-size: 9px; font-weight: 700; color: #64748b; letter-spacing: 0.8px;")

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class AbilityDockWidget(QWidget):
    """Dynamic Dock widget presenting ability slots for the selected agent."""

    ability_selected = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.current_agent = ""
        self.active_ability_key = ""
        self.cards: dict[str, AbilityCardWidget] = {}

        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(0, 4, 0, 4)
        self.layout.setSpacing(10)

    def set_agent(self, agent_name: str, active_ability_key: str = "") -> None:
        """Clear previous cards and render new abilities for the chosen agent."""
        self.current_agent = agent_name
        self.active_ability_key = active_ability_key

        # Clear existing cards
        while self.layout.count() > 0:
            item = self.layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.cards.clear()

        info = get_agent_info(agent_name)
        abilities = get_abilities_for_agent(agent_name)

        if not abilities:
            empty_lbl = QLabel(f"Đặc vụ {agent_name} chưa có kỹ năng ném đạn đạo.")
            empty_lbl.setStyleSheet("color: #64748b; font-style: italic; padding: 12px;")
            self.layout.addWidget(empty_lbl)
            self.layout.addStretch()
            return

        if not self.active_ability_key or self.active_ability_key not in [a.key for a in abilities]:
            self.active_ability_key = abilities[0].key

        for ab in abilities:
            card = AbilityCardWidget(
                info=ab,
                accent_color=info.accent_color,
                is_active=(ab.key == self.active_ability_key),
            )
            card.clicked.connect(lambda k=ab.key: self._on_card_clicked(k))
            self.layout.addWidget(card)
            self.cards[ab.key] = card

        self.layout.addStretch()

    def set_active_ability(self, ability_key: str) -> None:
        """Highlight active card without recreating the dock."""
        self.active_ability_key = ability_key
        for key, card in self.cards.items():
            card.set_active(key == ability_key)

    def _on_card_clicked(self, ability_key: str) -> None:
        self.set_active_ability(ability_key)
        self.ability_selected.emit(ability_key)
