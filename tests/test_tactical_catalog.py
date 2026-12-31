"""Tests for tactical catalog metadata and mapping functions."""

import pytest
from core.tactical_catalog import (
    AGENT_CATALOG,
    ROLE_METADATA,
    ROLES,
    AgentInfo,
    AbilityInfo,
    get_agent_for_ability,
    get_abilities_for_agent,
    get_agent_info,
)


def test_roles_definition():
    expected_roles = ["ALL", "INITIATOR", "CONTROLLER", "SENTINEL", "DUELIST"]
    assert ROLES == expected_roles
    for role in expected_roles[1:]:
        assert role in ROLE_METADATA
        assert "icon_svg" in ROLE_METADATA[role]
        assert "color" in ROLE_METADATA[role]


def test_agent_catalog_contains_supported_agents():
    # Key agents required by ballistics lineups
    required = ["Sova", "Viper", "Brimstone", "Fade", "KAY/O", "Killjoy", "Cypher", "Raze"]
    for agent in required:
        assert agent in AGENT_CATALOG
        info = AGENT_CATALOG[agent]
        assert isinstance(info, AgentInfo)
        assert info.name == agent
        assert info.role in ("INITIATOR", "CONTROLLER", "SENTINEL", "DUELIST")
        assert info.accent_color.startswith("#")


def test_get_agent_for_ability():
    assert get_agent_for_ability("sova_recon_plane") == "Sova"
    assert get_agent_for_ability("viper_snake_bite_plane") == "Viper"
    assert get_agent_for_ability("brimstone_molotov_plane") == "Brimstone"
    assert get_agent_for_ability("fade_haunt_plane") == "Fade"
    assert get_agent_for_ability("kayo_knife_plane") == "KAY/O"
    assert get_agent_for_ability("raze_paint_shells_plane") == "Raze"
    # Unknown ability falls back safely
    assert get_agent_for_ability("unknown_ability_xyz") == "Unknown"


def test_get_abilities_for_agent():
    sova_abilities = get_abilities_for_agent("Sova")
    assert len(sova_abilities) >= 1
    # Check ability structure
    recon = next(a for a in sova_abilities if a.key == "sova_recon_plane")
    assert recon.name_vi
    assert recon.name_en
    assert recon.tactical_tag.startswith("[")

    viper_abilities = get_abilities_for_agent("Viper")
    assert len(viper_abilities) >= 2
    keys = [a.key for a in viper_abilities]
    assert "viper_snake_bite_plane" in keys
    assert "viper_poison_cloud_plane" in keys


def test_get_agent_info_fallback():
    info = get_agent_info("NonExistentAgent")
    assert info.name == "NonExistentAgent"
    assert info.role == "INITIATOR"
    assert info.accent_color == "#00f5c4"
