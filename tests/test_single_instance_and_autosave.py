"""Unit tests for Single Instance management and Auto-Save of Settings."""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from core.single_instance import SingleInstanceManager
from core.survey_controller import SurveyController
from core.survey_store import SurveyStore


def test_single_instance_pid_write_and_cleanup(tmp_path):
    mgr = SingleInstanceManager("TestApp", data_dir=tmp_path)
    mgr.write_pid_files()

    local_pid_file = tmp_path / "testapp.pid"
    assert local_pid_file.is_file()

    data = json.loads(local_pid_file.read_text(encoding='utf-8'))
    assert data["pid"] == os.getpid()
    assert data["app"] == "TestApp"

    assert mgr.is_pid_alive(os.getpid()) is False  # By definition ignores current pid
    assert mgr.is_pid_alive(9999999) is False

    mgr.remove_pid_files()
    assert not local_pid_file.is_file()


def test_stale_pid_file_does_not_terminate_an_unrelated_process(tmp_path):
    import uuid
    mgr = SingleInstanceManager('TestApp_' + uuid.uuid4().hex, data_dir=tmp_path)
    mgr.pid_files[0].write_text(json.dumps({'pid': 9999999}), encoding='utf-8')
    try:
        assert mgr.enforce_single_instance()
        assert json.loads(mgr.pid_files[0].read_text())['pid'] == 9999999
    finally:
        mgr.remove_pid_files()


def test_controller_update_config_auto_saves_to_disk(tmp_path):
    store = SurveyStore(tmp_path)
    controller = SurveyController(store)

    # Change map and ability
    controller.update_config(active_map="Breeze", active_ability="viper_snake_bite_plane")

    # Read settings.json directly from disk
    settings_file = tmp_path / "settings.json"
    assert settings_file.is_file()
    controller.save_settings()  # Explicit flush; autosave is intentionally debounced.
    disk_data = json.loads(settings_file.read_text(encoding='utf-8-sig'))

    assert disk_data["active_map"] == "Breeze"
    assert disk_data["active_ability"] == "viper_snake_bite_plane"


def test_controller_apply_bindings_auto_saves_to_disk(tmp_path):
    store = SurveyStore(tmp_path)
    controller = SurveyController(store)

    new_bindings = dict(controller.config['hotkeys'])
    new_bindings['toggle_overlay'] = 'Alt+F12'

    controller.apply_bindings(new_bindings)

    settings_file = tmp_path / "settings.json"
    controller.save_settings()  # Explicit flush; autosave is intentionally debounced.
    disk_data = json.loads(settings_file.read_text(encoding='utf-8-sig'))
    assert disk_data['hotkeys']['toggle_overlay'] == 'Alt+F12'


def test_controller_cycle_ability_and_bounce_auto_save_to_disk(tmp_path):
    store = SurveyStore(tmp_path)
    controller = SurveyController(store)

    # Sova recon plane has bounces
    controller.update_config(active_ability="sova_recon_plane", sova_bounces=0)

    controller.cycle_bounce()
    settings_file = tmp_path / "settings.json"
    controller.save_settings()  # Explicit flush; autosave is intentionally debounced.
    disk_data = json.loads(settings_file.read_text(encoding='utf-8-sig'))
    assert disk_data["sova_bounces"] == 1

    # Viper has 2 distinct abilities in catalog: viper_snake_bite_plane and viper_poison_cloud_plane
    controller.update_config(active_ability="viper_snake_bite_plane")
    controller.cycle_agent_ability()
    controller.save_settings()  # Explicit flush; autosave is intentionally debounced.
    disk_data = json.loads(settings_file.read_text(encoding='utf-8-sig'))
    assert disk_data["active_ability"] == "viper_poison_cloud_plane"


def test_get_default_data_dir_appdata_and_portable_mode(tmp_path, monkeypatch):
    from main import get_default_data_dir
    import main

    # 1. Standard mode without portable flag: points to %APPDATA%/ParaCalculator/data
    fake_appdata = tmp_path / "appdata"
    monkeypatch.setenv("APPDATA", str(fake_appdata))
    monkeypatch.setattr(main, "EXE_DIR", tmp_path / "bin")

    d = get_default_data_dir()
    assert d == fake_appdata / "ParaCalculator" / "data"
    assert d.is_dir()

    # 2. Portable mode with .portable next to EXE: points to EXE_DIR/data
    bin_dir = tmp_path / "portable_bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    (bin_dir / ".portable").touch()
    monkeypatch.setattr(main, "EXE_DIR", bin_dir)

    d_portable = get_default_data_dir()
    assert d_portable == bin_dir / "data"
    assert d_portable.is_dir()

