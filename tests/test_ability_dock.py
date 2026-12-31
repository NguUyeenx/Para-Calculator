"""Tests for Dynamic Skill Dock Widget."""

import pytest
from PyQt6.QtWidgets import QApplication

from ui.ability_dock import AbilityDockWidget
from core.tactical_catalog import get_abilities_for_agent


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if not app:
        app = QApplication([])
    return app


def test_ability_dock_init(qapp):
    dock = AbilityDockWidget()
    assert dock.active_ability_key == ""
    assert len(dock.cards) == 0


def test_ability_dock_populate_sova(qapp):
    dock = AbilityDockWidget()
    dock.set_agent("Sova", active_ability_key="sova_recon_plane")
    assert dock.current_agent == "Sova"
    assert "sova_recon_plane" in dock.cards
    # Confirm no C / E / Q keyboard chips exist in the card text or children
    card = dock.cards["sova_recon_plane"]
    assert "C" not in [lbl.text() for lbl in card.findChildren(object) if hasattr(lbl, 'text') and lbl.text() in ('C', 'E', 'Q')]
    assert card.is_active is True


def test_ability_dock_selection_signal(qapp):
    dock = AbilityDockWidget()
    dock.set_agent("Viper", active_ability_key="viper_snake_bite_plane")
    assert "viper_poison_cloud_plane" in dock.cards

    emitted = []
    dock.ability_selected.connect(lambda k: emitted.append(k))

    # Click Poison Cloud
    dock.cards["viper_poison_cloud_plane"].clicked.emit()
    assert emitted == ["viper_poison_cloud_plane"]
    assert dock.active_ability_key == "viper_poison_cloud_plane"
    assert dock.cards["viper_poison_cloud_plane"].is_active is True
    assert dock.cards["viper_snake_bite_plane"].is_active is False
