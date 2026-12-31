import time

import pytest
from PyQt6.QtTest import QTest

from core.game_settings_sync import GameSettingsSync
from test_game_settings import config


def poll(sync):
    sync.request_sync()
    deadline = time.monotonic() + 3
    while sync.busy and time.monotonic() < deadline:
        QTest.qWait(10)
    assert not sync.busy


@pytest.fixture
def synced(survey_controller, tmp_path):
    root = tmp_path/'game-config'
    path = config(root)
    sync = GameSettingsSync(survey_controller, root=root)
    yield survey_controller, sync, path
    sync.close()


def test_stable_pair_atomic_apply_and_recalibration(synced):
    c,s,p = synced
    center = (c.config['center_x'], c.config['circle_radius'])
    c.calibrate(30)
    observed = []
    c.changed.connect(lambda: observed.append((c.config['sensitivity'],c.config['minimap_zoom'])))
    assert c.config['sensitivity'] == .35 and c.calibrated
    poll(s)
    assert (c.config['sensitivity'],c.config['minimap_zoom']) == (.345,.7)
    assert not c.calibrated
    assert all(pair in ((.35,1.),(.345,.7)) for pair in observed)
    assert center == (c.config['center_x'],c.config['circle_radius'])
    c.calibrate(30)
    poll(s)
    assert c.calibrated


@pytest.mark.parametrize('busy_field', ['marking','survey_active','pending'])
def test_defer_updates_until_user_operation_ends(synced, busy_field):
    c,s,p = synced
    setattr(c,busy_field,True)
    poll(s); poll(s)
    assert c.config['sensitivity'] == .35
    setattr(c,busy_field,None if busy_field=='pending' else False)
    poll(s)
    assert c.config['sensitivity'] == .345


def test_missing_or_bad_file_preserves_previous_values_and_recovers(synced):
    c,s,p = synced
    poll(s); poll(s)
    p.write_text('broken')
    poll(s)
    assert c.config['sensitivity'] == .345
    assert 'Giữ' in c.game_settings_status
    config(p.parent.parent.parent, sensitivity='.6')
    poll(s)
    assert c.config['sensitivity'] == .6


def test_no_automatic_sync_on_start_or_after_file_change(synced):
    c,s,p = synced
    QTest.qWait(2200)
    assert c.config['sensitivity'] == .35
    poll(s)
    config(p.parent.parent.parent,sensitivity='.8')
    QTest.qWait(2200)
    assert c.config['sensitivity'] == .345
    poll(s)
    assert c.config['sensitivity'] == .8


def test_source_switch_during_worker_rejects_old_source(synced):
    c,s,p = synced
    poll(s)
    config(p.parent.parent.parent,'account-b',sensitivity='.8')
    s.request_sync()
    c.update_config(game_settings_profile='account-b/Windows')
    while s.busy: QTest.qWait(10)
    assert c.config['sensitivity'] == .345
    poll(s); poll(s)
    assert c.config['sensitivity'] == .8


def test_close_prevents_application(synced):
    c, s, p = synced
    s.request_sync()
    s.close()
    QTest.qWait(30)
    assert c.config['sensitivity'] == .35
    assert s.closed


def test_controls_select_profile_button_and_display_status(synced):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c,s,p = synced
    config(p.parent.parent.parent,'account-b')
    overlay = OverlayWindow(c)
    w = MainWindow(c,overlay)
    try:
        poll(s)
        assert w.game_settings_profile.count() == 3
        w.game_settings_profile.setCurrentIndex(2)
        w.game_settings_profile.activated.emit(2)
        assert c.config['game_settings_profile'] == 'account-b/Windows'
        w.game_settings_button.click()
        while s.busy: QTest.qWait(10)
        assert '0.345' in w.game_settings_status.text()
        assert not hasattr(w,'game_settings_toggle')
    finally:
        w.runtime.cleanup()
        w.close(); overlay.close()


def test_new_config_fields_validated(survey_controller):
    from core.survey_defaults import validate_settings
    assert 'game_settings_sync' not in validate_settings({**survey_controller.config,'game_settings_sync':True})
    with pytest.raises(ValueError):
        validate_settings({**survey_controller.config,'game_settings_profile':'../escape'})


def test_shutdown_stops_game_settings_sync(synced):
    from core.app_runtime import AppRuntime
    c, s, p = synced
    c.game_settings_monitor = s
    runtime = AppRuntime(c)
    assert runtime.request_shutdown()
    assert s.closed


def test_test_environment_isolates_default_game_config(survey_controller, tmp_path):
    s = GameSettingsSync(survey_controller)
    try:
        assert s.root.is_relative_to(tmp_path)
    finally:
        s.close()


def test_automatically_selected_source_is_pinned_and_never_replaced(synced):
    c,s,p = synced
    poll(s); poll(s)
    assert c.config['game_settings_profile'] == 'account-a/Windows'
    p.unlink()
    config(p.parent.parent.parent,'account-b',sensitivity='.8')
    poll(s); poll(s)
    assert c.config['sensitivity'] == .345
    assert c.config['game_settings_profile'] == 'account-a/Windows'
    assert 'không còn' in c.game_settings_status
    assert c.settings_service.flush()
    from core.survey_controller import SurveyController
    restored = SurveyController(c.store)
    monitor = GameSettingsSync(restored,root=p.parent.parent.parent)
    try:
        poll(monitor); poll(monitor)
        assert restored.config['sensitivity'] == .345
        assert restored.config['game_settings_profile'] == 'account-a/Windows'
    finally:
        monitor.close()


def test_optional_metadata_changes_never_block_required_pair(synced):
    c,s,p = synced
    poll(s)
    display = p.parent/'GameUserSettings.ini'
    display.write_text('[/Script/ShooterGame.ShooterGameUserSettings]\nResolutionSizeX=1920\n')
    poll(s)
    assert c.config['sensitivity'] == .345


def test_legacy_auto_flag_cannot_trigger_background_sync(survey_controller,tmp_path):
    survey_controller.update_config(game_settings_sync=True)
    s=GameSettingsSync(survey_controller,root=tmp_path)
    try:
        assert not hasattr(s,'timer')
        assert not s.busy
    finally:
        s.close()


def test_changed_file_during_click_is_rejected_and_requires_another_click(synced,monkeypatch):
    from core import game_settings_sync as module
    from core.game_settings import GameSettings, GameSettingsRead
    c,s,p = synced
    results = iter([GameSettingsRead(('account-a/Windows',),'account-a/Windows',
                                    GameSettings(.3,.7),'OK'),
                    GameSettingsRead(('account-a/Windows',),'account-a/Windows',
                                    GameSettings(.8,.7),'OK')])
    monkeypatch.setattr(module,'read_game_settings',lambda *args:next(results))
    poll(s)
    assert c.config['sensitivity'] == .35
    assert 'thay đổi' in c.game_settings_status


def test_singleton_button_sync_replaces_missing_source_label(synced):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c,s,p = synced
    overlay = OverlayWindow(c)
    w = MainWindow(c,overlay)
    try:
        w.game_settings_button.click()
        assert not w.game_settings_button.isEnabled()
        while s.busy: QTest.qWait(10)
        assert w.game_settings_button.isEnabled()
        assert w.game_settings_profile.currentData() == 'account-a/Windows'
        assert 'chưa tìm thấy' not in w.game_settings_profile.currentText()
    finally:
        w.runtime.cleanup();w.close();overlay.close()


def test_custom_directory_is_persisted_and_only_used_on_click(synced,tmp_path):
    from core.survey_controller import SurveyController
    c,s,p = synced
    poll(s)
    alternate = tmp_path/'another-config'
    target = config(alternate,sensitivity='.81')
    c.update_config(game_settings_directory=str(target.parent))
    assert c.config['game_settings_profile'] == ''
    assert c.config['sensitivity'] == .345
    poll(s)
    assert c.config['sensitivity'] == .81
    assert c.config['game_settings_profile'] == '@direct'
    assert c.settings_service.flush()
    restored = SurveyController(c.store)
    other = GameSettingsSync(restored)
    try:
        assert other.root == target.parent
        assert not other.busy
    finally:
        other.close()
    c.update_config(game_settings_directory='')
    assert c.config['game_settings_profile'] == ''
    assert c.config['sensitivity'] == .81
    poll(s)
    assert c.config['sensitivity'] == .345


def test_changing_directory_discards_inflight_result(synced,tmp_path):
    c,s,p = synced
    s.request_sync()
    config(tmp_path/'new-config',sensitivity='.9')
    c.update_config(game_settings_directory=str(tmp_path/'new-config'))
    while s.busy:QTest.qWait(10)
    assert c.config['sensitivity'] == .35
    poll(s)
    assert c.config['sensitivity'] == .9


def test_folder_chooser_cancel_select_and_reset(synced,tmp_path,monkeypatch):
    from PyQt6.QtWidgets import QFileDialog
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c,s,p = synced
    overlay = OverlayWindow(c);w = MainWindow(c,overlay)
    try:
        monkeypatch.setattr(QFileDialog,'getExistingDirectory',lambda *a,**kw:'')
        w.game_settings_directory_button.click()
        assert c.config['game_settings_directory'] == ''
        selected = str(config(tmp_path/'alternate').parent)
        monkeypatch.setattr(QFileDialog,'getExistingDirectory',lambda *a,**kw:selected)
        w.game_settings_directory_button.click()
        assert c.config['game_settings_directory'] == selected
        assert selected in w.game_settings_directory_label.text()
        assert c.config['sensitivity'] == .35 and not s.busy
        w.game_settings_default_button.click()
        assert c.config['game_settings_directory'] == ''
    finally:
        w.runtime.cleanup();w.close();overlay.close()


@pytest.mark.parametrize('path',[None,123,'relative/folder','bad\x00folder'])
def test_custom_directory_validation(survey_controller,path):
    with pytest.raises(ValueError):
        survey_controller.update_config(game_settings_directory=path)
