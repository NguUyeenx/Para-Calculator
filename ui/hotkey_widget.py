"""Modern esports-styled interactive hotkey recorder widget for PyQt6.

Allows gamers to bind keys by simply clicking and pressing a key or mouse button,
without having to manually type string syntax like 'Alt+2' or 'Mouse4'.
"""

from __future__ import annotations

import logging
from typing import Callable

from PyQt6.QtCore import Qt, pyqtSignal, QEvent
from PyQt6.QtGui import QKeyEvent, QMouseEvent, QCursor
from PyQt6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QPushButton,
    QToolButton,
    QMenu,
    QApplication,
)

from core.bindings import parse_binding, NAMED_KEYS, MODIFIERS, MOUSE_FLAGS

LOGGER = logging.getLogger(__name__)


def format_binding_display(binding_str: str) -> str:
    """Format raw binding string into a clean, human-friendly label."""
    if not binding_str:
        return "[ Nhấn để gán phím ]"
    
    # Handle mouse names
    mouse_labels = {
        'MOUSE1': 'Chuột Trái (Mouse 1)',
        'MOUSE2': 'Chuột Phải (Mouse 2)',
        'MIDDLE': 'Chuột Giữa (Middle)',
        'MOUSE4': 'Chuột Hông 1 (Mouse 4)',
        'MOUSE5': 'Chuột Hông 2 (Mouse 5)',
    }
    upper = binding_str.strip().upper()
    if upper in mouse_labels:
        return mouse_labels[upper]
    
    parts = [p.strip().capitalize() for p in binding_str.split('+')]
    return " + ".join(parts)


def qt_key_to_binding_key(key: int, text: str = "") -> str | None:
    """Map a Qt.Key enum code and typed text to an AGY/Win32 binding key name."""
    # Function keys F1 - F24
    if Qt.Key.Key_F1 <= key <= Qt.Key.Key_F24:
        return f"F{key - Qt.Key.Key_F1 + 1}"
    
    # Number keys 0 - 9
    if Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
        return chr(ord('0') + (key - Qt.Key.Key_0))
    
    # Alphabet keys A - Z
    if Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
        return chr(ord('A') + (key - Qt.Key.Key_A))
    
    # Named keys
    named_map = {
        Qt.Key.Key_Space: 'SPACE',
        Qt.Key.Key_Home: 'HOME',
        Qt.Key.Key_End: 'END',
        Qt.Key.Key_Insert: 'INSERT',
        Qt.Key.Key_Delete: 'DELETE',
        Qt.Key.Key_PageUp: 'PAGEUP',
        Qt.Key.Key_PageDown: 'PAGEDOWN',
        Qt.Key.Key_Up: 'UP',
        Qt.Key.Key_Down: 'DOWN',
        Qt.Key.Key_Left: 'LEFT',
        Qt.Key.Key_Right: 'RIGHT',
        Qt.Key.Key_Pause: 'PAUSE',
        Qt.Key.Key_BracketRight: ']',
        Qt.Key.Key_BracketLeft: '[',
        Qt.Key.Key_Escape: 'ESC',
    }
    if key in named_map:
        return named_map[key]
    
    # ASCII alnum fallback
    if text and len(text) == 1 and text.isascii() and text.isalnum():
        return text.upper()
    
    return None


class HotkeyButton(QPushButton):
    """Button that intercepts key and mouse events when recording a shortcut."""

    key_captured = pyqtSignal(str)
    cancelled = pyqtSignal()
    cleared = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.is_recording = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self.is_recording:
            super().keyPressEvent(event)
            return

        key = event.key()

        # Cancel on Escape
        if key == Qt.Key.Key_Escape:
            self.cancelled.emit()
            event.accept()
            return

        # Clear on Backspace or Delete without modifiers
        if key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete) and not event.modifiers():
            self.cleared.emit()
            event.accept()
            return

        # Live modifier feedback if only modifier is pressed
        if key in (Qt.Key.Key_Alt, Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Meta):
            mods = []
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier or key == Qt.Key.Key_Control:
                mods.append("Ctrl")
            if event.modifiers() & Qt.KeyboardModifier.AltModifier or key == Qt.Key.Key_Alt:
                mods.append("Alt")
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier or key == Qt.Key.Key_Shift:
                mods.append("Shift")
            if event.modifiers() & Qt.KeyboardModifier.MetaModifier or key == Qt.Key.Key_Meta:
                mods.append("Win")
            self.setText(f"{' + '.join(mods)} + ...")
            event.accept()
            return

        # Key pressed with or without modifiers
        k_str = qt_key_to_binding_key(key, event.text())
        if k_str:
            mods = []
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                mods.append("Ctrl")
            if event.modifiers() & Qt.KeyboardModifier.AltModifier:
                mods.append("Alt")
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                mods.append("Shift")
            if event.modifiers() & Qt.KeyboardModifier.MetaModifier:
                mods.append("Win")
            
            mods.append(k_str)
            candidate = "+".join(mods)
            try:
                parse_binding(candidate)
                self.key_captured.emit(candidate)
            except ValueError:
                LOGGER.warning("Unsupported shortcut combination: %s", candidate)
            event.accept()
            return

        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self.is_recording:
            btn = event.button()
            if btn == Qt.MouseButton.MiddleButton:
                self.key_captured.emit("Middle")
                event.accept()
                return
            elif btn == Qt.MouseButton.BackButton:
                self.key_captured.emit("Mouse4")
                event.accept()
                return
            elif btn == Qt.MouseButton.ForwardButton:
                self.key_captured.emit("Mouse5")
                event.accept()
                return
            elif btn == Qt.MouseButton.RightButton:
                self.key_captured.emit("Mouse2")
                event.accept()
                return
            elif btn == Qt.MouseButton.LeftButton:
                # Left click while recording cancels
                self.cancelled.emit()
                event.accept()
                return
        super().mousePressEvent(event)

    def focusOutEvent(self, event) -> None:
        if self.is_recording:
            self.cancelled.emit()
        super().focusOutEvent(event)


class HotkeyRecorderWidget(QWidget):
    """Esports-grade interactive hotkey recorder widget with keyboard capture,
    mouse menu, and clear button. Drop-in replacement for QLineEdit."""

    key_changed = pyqtSignal(str)

    def __init__(self, initial_key: str = "", placeholder: str = "Chưa gán", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._binding_str = initial_key.strip()
        self._placeholder = placeholder
        self._is_recording = False

        self._setup_ui()
        self._update_display()

    def _setup_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        # 1. Main Key Capture Button
        self.btn_key = HotkeyButton(self)
        self.btn_key.setFixedHeight(30)
        self.btn_key.setMinimumWidth(95)
        self.btn_key.clicked.connect(self._on_key_btn_clicked)
        self.btn_key.key_captured.connect(self._on_key_captured)
        self.btn_key.cancelled.connect(self._cancel_recording)
        self.btn_key.cleared.connect(self._clear_key)
        layout.addWidget(self.btn_key, 1)

        # 2. Mouse Quick-Select Dropdown Button
        self.btn_mouse = QPushButton("Chuột ▾", self)
        self.btn_mouse.setFixedSize(62, 30)
        self.btn_mouse.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_mouse.setToolTip("Gán phím chuột (Mouse 1, 2, 4, 5, Middle)")
        self.btn_mouse.setStyleSheet("""
            QPushButton {
                background: #14151c;
                border: 1px solid #242632;
                border-radius: 6px;
                color: #94a3b8;
                font-family: 'Segoe UI';
                font-size: 11px;
                font-weight: 600;
                padding: 0px 4px;
            }
            QPushButton:hover {
                background: #1e202a;
                border-color: #e10600;
                color: #ff2800;
            }
        """)
        self.btn_mouse.clicked.connect(self._show_mouse_menu)
        layout.addWidget(self.btn_mouse)

        # 3. Clear Button
        self.btn_clear = QPushButton("✕", self)
        self.btn_clear.setFixedSize(28, 30)
        self.btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear.setToolTip("Xóa phím tắt (Clear)")
        self.btn_clear.setStyleSheet("""
            QPushButton {
                background: #14151c;
                border: 1px solid #242632;
                border-radius: 6px;
                color: #64748b;
                font-family: 'Segoe UI';
                font-size: 11px;
                font-weight: 700;
                padding: 0px;
            }
            QPushButton:hover {
                background: #2b0b0e;
                border-color: #ef4444;
                color: #ef4444;
            }
        """)
        self.btn_clear.clicked.connect(self._clear_key)
        layout.addWidget(self.btn_clear)

    def _update_display(self) -> None:
        if self._is_recording:
            self.btn_key.setText("Nhấn phím... (ESC hủy)")
            self.btn_key.setStyleSheet("""
                QPushButton {
                    background-color: #240808;
                    border: 2px solid #e10600;
                    border-radius: 6px;
                    color: #ff2800;
                    font-family: 'Segoe UI';
                    font-size: 11px;
                    font-weight: 800;
                    letter-spacing: 0.5px;
                    padding: 3px 8px;
                    text-align: center;
                }
            """)
            self.btn_clear.setEnabled(False)
            self.btn_mouse.setEnabled(False)
        else:
            self.btn_clear.setEnabled(True)
            self.btn_mouse.setEnabled(True)
            has_val = bool(self._binding_str)
            text = format_binding_display(self._binding_str)
            self.btn_key.setText(text)
            
            if has_val:
                self.btn_key.setStyleSheet("""
                    QPushButton {
                        background-color: #12131a;
                        border: 1px solid #242633;
                        border-radius: 6px;
                        color: #ff3b30;
                        font-family: 'Segoe UI';
                        font-size: 11px;
                        font-weight: 700;
                        padding: 3px 10px;
                        text-align: center;
                    }
                    QPushButton:hover {
                        background-color: #1a1c24;
                        border-color: #e10600;
                        color: #ff2800;
                    }
                    QPushButton:focus {
                        border-color: #e10600;
                    }
                """)
            else:
                self.btn_key.setStyleSheet("""
                    QPushButton {
                        background-color: #0d0e12;
                        border: 1px dashed #20222c;
                        border-radius: 6px;
                        color: #64748b;
                        font-family: 'Segoe UI';
                        font-size: 11px;
                        font-weight: 600;
                        padding: 3px 10px;
                        text-align: center;
                    }
                    QPushButton:hover {
                        background-color: #14151b;
                        border-color: #e10600;
                        color: #94a3b8;
                    }
                """)

    def _on_key_btn_clicked(self) -> None:
        if self._is_recording:
            self._cancel_recording()
        else:
            self._start_recording()

    def _start_recording(self) -> None:
        self._is_recording = True
        self.btn_key.is_recording = True
        self._update_display()
        self.btn_key.setFocus()
        self.btn_key.grabKeyboard()

    def _cancel_recording(self) -> None:
        if self._is_recording:
            self.btn_key.releaseKeyboard()
            self._is_recording = False
            self.btn_key.is_recording = False
            self._update_display()

    def _on_key_captured(self, new_key: str) -> None:
        self.btn_key.releaseKeyboard()
        self._is_recording = False
        self.btn_key.is_recording = False
        self.setText(new_key)
        self.key_changed.emit(self._binding_str)

    def _clear_key(self) -> None:
        if self._is_recording:
            self._cancel_recording()
        self.setText("")
        self.key_changed.emit("")

    def _show_mouse_menu(self) -> None:
        if self._is_recording:
            self._cancel_recording()

        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #0f1015;
                border: 1px solid #242633;
                border-radius: 6px;
                color: #e2e8f0;
                font-family: 'Segoe UI';
                font-size: 11px;
                padding: 4px;
            }
            QMenu::item {
                padding: 6px 14px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #2b0808;
                color: #ff2800;
            }
        """)

        options = [
            ("Chuột Trái (Mouse1)", "Mouse1"),
            ("Chuột Phải (Mouse2)", "Mouse2"),
            ("Chuột Giữa (Middle)", "Middle"),
            ("Chuột Hông 1 (Mouse4)", "Mouse4"),
            ("Chuột Hông 2 (Mouse5)", "Mouse5"),
        ]

        for label, val in options:
            act = menu.addAction(label)
            act.triggered.connect(lambda _, v=val: self._set_and_emit(v))

        menu.exec(QCursor.pos())

    def _set_and_emit(self, val: str) -> None:
        self.setText(val)
        self.key_changed.emit(self._binding_str)

    # -------------------------------------------------------------
    # API Compatibility with QLineEdit (setText, text, setPlaceholderText)
    # -------------------------------------------------------------
    def setText(self, text: str) -> None:
        self._binding_str = (text or "").strip()
        self._update_display()

    def text(self) -> str:
        return self._binding_str

    def setPlaceholderText(self, text: str) -> None:
        self._placeholder = text
