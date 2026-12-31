"""Tests for in-game ability quick-switch and overlay toast notification."""

import pytest
from PyQt6.QtWidgets import QApplication
from pathlib import Path

from core.survey_store import SurveyStore
from core.survey_controller import SurveyController
from core.survey_defaults import validate_settings, survey_settings, SURVEY_BINDINGS
from ui.overlay_window import OverlayWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if not app:
        app = QApplication([])
    return app


def test_survey_bindings_contain_cycle_ability():
    assert "cycle_ability" in SURVEY_BINDINGS
    defaults = survey_settings()
    assert "cycle_ability" in defaults["hotkeys"]
    # Migration handles older dictionaries without cycle_ability
    legacy = dict(defaults["hotkeys"])
    del legacy["cycle_ability"]
    migrated = validate_settings({"hotkeys": legacy})
    assert "cycle_ability" in migrated["hotkeys"]


def test_controller_cycle_agent_ability(tmp_path):
    store = SurveyStore(tmp_path)
    controller = SurveyController(store)

    # Set Viper
    controller.update_config(active_ability="viper_snake_bite_plane")
    assert controller.config["active_ability"] == "viper_snake_bite_plane"

    # Track ability_cycled signal
    cycled_events = []
    controller.ability_cycled.connect(lambda t, s, c: cycled_events.append((t, s, c)))

    # Cycle ability -> switches to poison cloud
    controller.cycle_agent_ability()
    assert controller.config["active_ability"] == "viper_poison_cloud_plane"
    assert len(cycled_events) == 1
    assert "VIPER" in cycled_events[0][0]
    assert "Poison Cloud" in cycled_events[0][0]

    # Cycle ability again -> wraps around to snake bite
    controller.cycle_agent_ability()
    assert controller.config["active_ability"] == "viper_snake_bite_plane"
    assert len(cycled_events) == 2


def test_controller_cycle_ability_via_hotkey(tmp_path):
    store = SurveyStore(tmp_path)
    controller = SurveyController(store)
    controller.update_config(active_ability="viper_snake_bite_plane")

    controller.handle_action("cycle_ability")
    assert controller.config["active_ability"] == "viper_poison_cloud_plane"


def test_overlay_show_ability_toast(qapp, tmp_path):
    store = SurveyStore(tmp_path)
    controller = SurveyController(store)
    overlay = OverlayWindow(controller)

    overlay.show_ability_toast("[SOVA] RECON BOLT", "Tên Thăm Dò", "#00f5c4", 1500)
    assert overlay._toast_data is not None
    assert overlay._toast_data["title"] == "[SOVA] RECON BOLT"
    assert overlay._toast_data["color"] == "#00f5c4"
