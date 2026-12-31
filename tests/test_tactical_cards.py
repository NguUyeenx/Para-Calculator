"""Tests for Tactical Identity Cards and Modal Picker Dialogs."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from ui.tactical_cards import (
    TacticalCardWidget,
    MapPickerDialog,
    AgentPickerDialog,
)


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if not app:
        app = QApplication([])
    return app


def test_tactical_card_widget_init(qapp):
    card = TacticalCardWidget(
        title="SUNSET",
        subtitle="RADAR RADIUS: 64.0M",
        badge="MAP",
        bg_image_path="assets/maps/sunset.jpg",
        accent_color="#00f5c4",
    )
    assert card.title == "SUNSET"
    assert card.subtitle == "RADAR RADIUS: 64.0M"
    assert card.accent_color == "#00f5c4"

    # Test update
    card.update_content("ASCENT", "RADAR RADIUS: 70.0M", "assets/maps/ascent.jpg", "#38bdf8")
    assert card.title == "ASCENT"
    assert card.subtitle == "RADAR RADIUS: 70.0M"
    assert card.accent_color == "#38bdf8"


def test_map_picker_dialog(qapp):
    dialog = MapPickerDialog(current_map="Sunset")
    assert dialog.selected_map == "Sunset"
    assert len(dialog.map_buttons) >= 10

    # Search filter test
    dialog.search_input.setText("Ascent")
    visible = [btn for btn in dialog.map_buttons.values() if not btn.isHidden()]
    assert len(visible) == 1
    assert "Ascent" in [k for k, btn in dialog.map_buttons.items() if not btn.isHidden()]

    # Clear search
    dialog.search_input.setText("")
    visible_all = [btn for btn in dialog.map_buttons.values() if not btn.isHidden()]
    assert len(visible_all) == len(dialog.map_buttons)


def test_agent_picker_dialog(qapp):
    dialog = AgentPickerDialog(current_agent="Sova")
    assert dialog.selected_agent == "Sova"
    assert len(dialog.agent_buttons) >= 15

    # Role filter test: INITIATOR
    dialog.set_role_filter("INITIATOR")
    visible_initiators = [k for k, btn in dialog.agent_buttons.items() if not btn.isHidden()]
    assert "Sova" in visible_initiators
    assert "Fade" in visible_initiators
    assert "Brimstone" not in visible_initiators

    # Role filter test: CONTROLLER
    dialog.set_role_filter("CONTROLLER")
    visible_controllers = [k for k, btn in dialog.agent_buttons.items() if not btn.isHidden()]
    assert "Brimstone" in visible_controllers
    assert "Viper" in visible_controllers
    assert "Sova" not in visible_controllers

    # Role filter ALL
    dialog.set_role_filter("ALL")
    assert len([btn for btn in dialog.agent_buttons.values() if not btn.isHidden()]) == len(dialog.agent_buttons)
