from pathlib import Path

import pytest

from core.game_settings import read_game_settings


def config(root, account='account-a', sensitivity='0.345', zoom='0.7', extra=''):
    folder = root / account / 'Windows'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'RiotUserSettings.ini'
    path.write_text('[Settings]\nEAresFloatSettingName::MouseSensitivity=' + sensitivity
                    + '\nEAresFloatSettingName::MinimapZoom=' + zoom + '\n' + extra,
                    encoding='utf-8')
    return path


def test_real_shaped_file_imports_only_required_fields_without_writing(tmp_path):
    p = config(tmp_path, extra='EAresFloatSettingName::MinimapSize=1.2\n'
               'Unknown::Blob=x=y=z\nUnknown::Blob=ignored\n')
    before = p.read_bytes()
    (p.parent/'GameUserSettings.ini').write_text(
        '[/Script/ShooterGame.ShooterGameUserSettings]\nResolutionSizeX=1920\n'
        'ResolutionSizeY=1080\nFullscreenMode=1\n', encoding='utf-8')
    result = read_game_settings(tmp_path)
    assert result.code == 'OK'
    assert result.selected == 'account-a/Windows'
    assert result.settings.sensitivity == pytest.approx(.345)
    assert result.settings.minimap_zoom == pytest.approx(.7)
    assert dict(result.settings.metadata) == {'minimap_size':1.2, 'width':1920,
                                            'height':1080, 'fullscreen_mode':1}
    assert p.read_bytes() == before


@pytest.mark.parametrize('sensitivity,zoom', [('nan','.7'),('inf','.7'),('0','.7'),
    ('101','.7'),('.3','0'),('.3','6'),('oops','.7')])
def test_invalid_required_values_keep_no_candidate(tmp_path, sensitivity, zoom):
    config(tmp_path, sensitivity=sensitivity, zoom=zoom)
    assert read_game_settings(tmp_path).code == 'INVALID'
    assert read_game_settings(tmp_path).settings is None


@pytest.mark.parametrize('extra', ['EAresFloatSettingName::MouseSensitivity=.4\n',
                                  '[Settings]\nEAresFloatSettingName::MinimapZoom=.8\n'])
def test_duplicate_required_values_rejected(tmp_path, extra):
    config(tmp_path, extra=extra)
    assert read_game_settings(tmp_path).code == 'INVALID'


def test_multiple_accounts_require_selection_and_missing_selection_never_substitutes(tmp_path):
    config(tmp_path)
    config(tmp_path,'account-b',sensitivity='.8')
    assert read_game_settings(tmp_path).code == 'SELECT_PROFILE'
    assert read_game_settings(tmp_path,'account-b/Windows').settings.sensitivity == .8
    assert read_game_settings(tmp_path,'missing/Windows').code == 'PROFILE_MISSING'
    assert read_game_settings(tmp_path,'../escape').code == 'INVALID_PROFILE'


def test_missing_partial_oversized_and_bad_optional_metadata(tmp_path):
    assert read_game_settings(tmp_path).code == 'NOT_FOUND'
    p = config(tmp_path,extra='EAresFloatSettingName::MinimapSize=nan\n')
    (p.parent/'GameUserSettings.ini').write_bytes(b'\xff')
    assert read_game_settings(tmp_path).code == 'OK'
    assert read_game_settings(tmp_path).settings.metadata == ()
    p.write_text('[Settings]\nEAresFloatSettingName::MouseSensitivity=.3\n')
    assert read_game_settings(tmp_path).code == 'INVALID'
    p.write_bytes(b'x' * (1024*1024+1))
    assert read_game_settings(tmp_path).code == 'INVALID'


def test_linked_account_not_read(tmp_path):
    outside = tmp_path/'outside'
    p = config(outside)
    root = tmp_path/'root'
    root.mkdir()
    import subprocess
    subprocess.run(['cmd','/c','mklink','/J',str(root/'linked'),str(p.parent.parent)],
                   check=True, capture_output=True)
    try:
        assert read_game_settings(root).code == 'NOT_FOUND'
    finally:
        (root/'linked').rmdir()


def test_display_metadata_in_sibling_windowsclient_folder(tmp_path):
    p = config(tmp_path)
    folder = p.parent.parent/'WindowsClient'
    folder.mkdir()
    (folder/'GameUserSettings.ini').write_text(
        '[/Script/ShooterGame.ShooterGameUserSettings]\nResolutionSizeX=1920\n'
        'ResolutionSizeY=1080\nFullscreenMode=1\n')
    assert dict(read_game_settings(tmp_path).settings.metadata) == {
        'width':1920,'height':1080,'fullscreen_mode':1}


def test_explicit_folder_containing_ini_can_be_read_directly(tmp_path):
    p = config(tmp_path)
    result = read_game_settings(p.parent)
    assert result.code == 'OK'
    assert result.selected == '@direct'
    assert result.settings.sensitivity == .345
    assert read_game_settings(p.parent,'@direct').code == 'OK'
