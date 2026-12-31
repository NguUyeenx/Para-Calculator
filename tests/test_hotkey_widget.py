"""Unit tests for the HotkeyRecorderWidget."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication

from ui.hotkey_widget import (
    HotkeyRecorderWidget,
    format_binding_display,
    qt_key_to_binding_key,
)
from core.bindings import parse_binding


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_format_binding_display():
    assert format_binding_display("") == "[ Nhấn để gán phím ]"
    assert format_binding_display("Alt+2") == "Alt + 2"
    assert format_binding_display("Ctrl+Shift+F") == "Ctrl + Shift + F"
    assert "Chuột Trái" in format_binding_display("Mouse1")
    assert "Chuột Hông 1" in format_binding_display("Mouse4")
    assert "Chuột Giữa" in format_binding_display("Middle")


def test_qt_key_mapping():
    assert qt_key_to_binding_key(Qt.Key.Key_A, "a") == "A"
    assert qt_key_to_binding_key(Qt.Key.Key_Z, "z") == "Z"
    assert qt_key_to_binding_key(Qt.Key.Key_1, "1") == "1"
    assert qt_key_to_binding_key(Qt.Key.Key_F8, "") == "F8"
    assert qt_key_to_binding_key(Qt.Key.Key_BracketRight, "]") == "]"
    assert qt_key_to_binding_key(Qt.Key.Key_BracketLeft, "[") == "["
    assert qt_key_to_binding_key(Qt.Key.Key_Space, " ") == "SPACE"


def test_hotkey_recorder_get_set_text(qapp):
    w = HotkeyRecorderWidget("Alt+2")
    assert w.text() == "Alt+2"
    assert "Alt + 2" in w.btn_key.text()

    w.setText("Ctrl+Shift+F")
    assert w.text() == "Ctrl+Shift+F"
    assert "Ctrl + Shift + F" in w.btn_key.text()

    w.setText("")
    assert w.text() == ""
    assert "[ Nhấn để gán phím ]" in w.btn_key.text()


def test_hotkey_recorder_clear_signal(qapp):
    w = HotkeyRecorderWidget("Alt+B")
    emitted = []
    w.key_changed.connect(emitted.append)

    w.btn_clear.click()
    assert w.text() == ""
    assert emitted == [""]


def test_hotkey_recorder_mouse_selection(qapp):
    w = HotkeyRecorderWidget("")
    emitted = []
    w.key_changed.connect(emitted.append)

    w._set_and_emit("Mouse4")
    assert w.text() == "Mouse4"
    assert emitted == ["Mouse4"]
    assert parse_binding(w.text()) is not None


def test_hotkey_recorder_key_press_capture(qapp):
    w = HotkeyRecorderWidget("Alt+1")
    emitted = []
    w.key_changed.connect(emitted.append)

    w._start_recording()
    assert w._is_recording is True

    # Simulate pressing Alt+B
    event = QKeyEvent(
        QKeyEvent.Type.KeyPress,
        Qt.Key.Key_B,
        Qt.KeyboardModifier.AltModifier,
        "b"
    )
    w.btn_key.keyPressEvent(event)

    assert w._is_recording is False
    assert w.text() == "Alt+B"
    assert emitted == ["Alt+B"]


def test_hotkey_recorder_escape_cancels(qapp):
    w = HotkeyRecorderWidget("Alt+F8")
    emitted = []
    w.key_changed.connect(emitted.append)

    w._start_recording()
    assert w._is_recording is True

    # Simulate pressing ESC
    event = QKeyEvent(
        QKeyEvent.Type.KeyPress,
        Qt.Key.Key_Escape,
        Qt.KeyboardModifier.NoModifier,
        ""
    )
    w.btn_key.keyPressEvent(event)

    assert w._is_recording is False
    assert w.text() == "Alt+F8"  # Kept original
    assert len(emitted) == 0
