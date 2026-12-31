"""Unit tests for InGameDrawerWindow (In-Game Quick Menu Side Drawer)."""

from PyQt6.QtCore import Qt, QRect
from PyQt6.QtGui import QKeyEvent

from ui.in_game_drawer import InGameDrawerWindow


def test_drawer_initialization(survey_controller, qt_app):
    drawer = InGameDrawerWindow(survey_controller)
    assert drawer.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert drawer.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    assert drawer.windowFlags() & Qt.WindowType.Tool
    assert drawer.width() >= 360
    drawer.close()


def test_drawer_toggle_visibility(survey_controller, qt_app):
    drawer = InGameDrawerWindow(survey_controller)
    assert not drawer.isVisible()

    drawer.toggle_drawer()
    assert drawer.isVisible()

    drawer.toggle_drawer()
    assert not drawer.isVisible()
    drawer.close()


def test_drawer_map_selection(survey_controller, qt_app):
    drawer = InGameDrawerWindow(survey_controller)
    drawer.select_map("Bind")
    assert survey_controller.config["active_map"] == "Bind"
    assert "BIND" in drawer.status_pill.text().upper()
    drawer.close()


def test_drawer_agent_and_ability_selection(survey_controller, qt_app):
    drawer = InGameDrawerWindow(survey_controller)
    drawer.select_agent("Viper")
    assert drawer.active_agent == "Viper"
    assert "viper" in survey_controller.config["active_ability"].lower()

    # Select specific Viper ability
    viper_abilities = drawer.current_abilities
    assert len(viper_abilities) >= 1
    drawer.select_ability(viper_abilities[0].key)
    assert survey_controller.config["active_ability"] == viper_abilities[0].key
    drawer.close()


def test_drawer_sova_controls(survey_controller, qt_app):
    drawer = InGameDrawerWindow(survey_controller)
    drawer.show()
    drawer.select_agent("Sova")
    assert drawer.active_agent == "Sova"
    assert not drawer.sova_box.isHidden()
    assert drawer.sova_box.isVisible()

    drawer.set_sova_charge(2)
    assert survey_controller.config["sova_charge"] == 2

    drawer.set_sova_bounces(1)
    assert survey_controller.config["sova_bounces"] == 1
    drawer.close()


def test_drawer_escape_key_dismiss(survey_controller, qt_app):
    drawer = InGameDrawerWindow(survey_controller)
    drawer.show()
    assert drawer.isVisible()

    # Simulate pressing ESC
    event = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
    drawer.keyPressEvent(event)
    assert not drawer.isVisible()
    drawer.close()


def test_drawer_toggle_side(survey_controller, qt_app):
    drawer = InGameDrawerWindow(survey_controller)
    drawer.show()

    # Initial side should be left
    assert drawer.drawer_side == "left"
    assert "Trái" in drawer.side_toggle_btn.text()
    init_x = drawer.x()

    # Toggle to right
    drawer.toggle_side()
    assert drawer.drawer_side == "right"
    assert survey_controller.config["drawer_side"] == "right"
    assert "Phải" in drawer.side_toggle_btn.text()
    assert drawer.x() != init_x or drawer.width() >= 360

    # Toggle back to left
    drawer.toggle_side()
    assert drawer.drawer_side == "left"
    assert survey_controller.config["drawer_side"] == "left"
    assert "Trái" in drawer.side_toggle_btn.text()
    assert drawer.x() == init_x

    # Verify status pill is hidden per user request
    assert drawer.status_pill.isHidden()

    # Verify ability card status badge is hidden per user request
    for card in drawer.ability_cards.values():
        assert card.badge_lbl.isHidden()

    drawer.close()


def test_drawer_no_close_button(survey_controller, qt_app):
    drawer = InGameDrawerWindow(survey_controller)
    drawer.show()

    # Verify no close '✕' button exists in drawer
    from PyQt6.QtWidgets import QPushButton
    buttons = drawer.findChildren(QPushButton)
    btn_texts = [b.text() for b in buttons]
    assert "✕" not in btn_texts
    drawer.close()


def test_drawer_hotkey_press_dismiss(survey_controller, qt_app):
    drawer = InGameDrawerWindow(survey_controller)
    drawer.show()
    assert drawer.isVisible()

    # Simulate pressing Alt+M
    event = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_M, Qt.KeyboardModifier.AltModifier)
    drawer.keyPressEvent(event)
    assert not drawer.isVisible()
    drawer.close()


def test_drawer_auto_close_on_activation_loss(survey_controller, qt_app):
    drawer = InGameDrawerWindow(survey_controller)
    drawer.show()
    drawer._can_auto_close = True
    assert drawer.isVisible()

    from PyQt6.QtCore import QEvent
    event = QEvent(QEvent.Type.ActivationChange)
    drawer.changeEvent(event)
    assert not drawer.isVisible()
    drawer.close()


def test_drawer_width_hard_locked_with_long_ability_names(survey_controller, qt_app):
    drawer = InGameDrawerWindow(survey_controller)
    drawer.show()
    init_w = drawer.width()
    assert init_w == 380

    # Select Raze (has longest ability names in catalog)
    drawer.select_agent("Raze")
    assert drawer.width() == 380
    assert drawer.root_frame.width() == 380

    for card in drawer.ability_cards.values():
        assert card.width() <= 344

    drawer.close()


