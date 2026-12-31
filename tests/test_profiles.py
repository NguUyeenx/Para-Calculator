import copy
import json

import pytest


def legacy_data():
    from core.survey import empty_survey, make_sample
    geometry = {'center_x': 240., 'center_y': 232., 'circle_radius': 139.,
                'monitor_name': 'test-monitor', 'physical_width': 1920, 'physical_height': 1080}
    data = empty_survey()
    for pitch, distance in [(-30, 10), (0, 50), (30, 100), (50, 80), (75, 30)]:
        data['samples'].append(make_sample(pitch, (240, 232-distance), geometry))
    return data


def test_profile_migration_keeps_exact_existing_samples_and_source_bytes(tmp_path):
    from core.survey_store import SurveyStore
    from core.survey_defaults import survey_settings
    survey = legacy_data()
    source = tmp_path / 'survey.json'
    source.write_text(json.dumps(survey, indent=4), encoding='utf-8')
    settings = survey_settings()
    settings['hotkeys'].pop('next_profile', None)
    settings['hotkeys']['mark_landing'] = 'Ctrl+F9'
    target = tmp_path / 'settings.json'
    target.write_text(json.dumps(settings, indent=4), encoding='utf-8')
    before_survey, before_settings = source.read_bytes(), target.read_bytes()
    store = SurveyStore(tmp_path)
    config, catalog = store.load_profiles()
    assert len(catalog['profiles']) == 1
    assert catalog['profiles'][0]['name'] == 'Quỹ đạo hiện tại'
    assert catalog['profiles'][0]['survey'] == survey
    assert config['hotkeys']['mark_landing'] == 'Ctrl+F9'
    assert config['hotkeys']['next_profile'] == 'Alt+4'
    assert source.read_bytes() == before_survey
    assert target.read_bytes() == before_settings


def test_corrupt_catalog_is_preserved_without_fallback_to_old_survey(tmp_path):
    from core.survey_store import SurveyStore
    from core.storage import DataError
    path = tmp_path / 'profiles.json'
    path.write_text('{broken', encoding='utf-8')
    with pytest.raises(DataError, match='profiles.json'):
        SurveyStore(tmp_path).load_profiles()
    assert path.read_text(encoding='utf-8') == '{broken'


def test_profile_models_and_selection_persist_independently(survey_controller):
    from core.survey_controller import SurveyController
    controller = survey_controller
    original = controller.profile_id
    controller.calibrate(10)
    controller.set_survey_active(True)
    controller.capture_throw()
    controller.confirm_landing(240, 180)
    new_id = controller.create_profile('Skill khác')
    assert controller.profile_id == new_id
    assert not controller.survey_active
    assert controller.model.data['samples'] == []
    controller.calibrate(20)
    controller.set_survey_active(True)
    controller.capture_throw()
    controller.confirm_landing(240, 150)
    controller.select_profile(original)
    assert controller.model.data['samples'][0]['distance_px'] == 52
    restored = SurveyController(controller.store)
    assert restored.profile_id == original
    assert restored.model.data['samples'][0]['pitch'] == 10
    restored.cycle_profile()
    assert restored.profile_id == new_id
    assert restored.model.data['samples'][0]['distance_px'] == 82


def test_pending_throw_cannot_move_to_another_profile(survey_controller):
    controller = survey_controller
    first = controller.profile_id
    second = controller.create_profile('Hai')
    controller.select_profile(first)
    controller.calibrate(20)
    controller.set_survey_active(True)
    controller.capture_throw()
    assert controller.pending.profile_id == first
    with pytest.raises(ValueError):
        controller.select_profile(second)
    with pytest.raises(ValueError):
        controller.create_profile('Ba')
    assert controller.profile_id == first
    controller.confirm_landing(240, 190)
    controller.select_profile(second)
    assert not controller.model.data['samples']


def test_failed_profile_write_keeps_selection_and_pending_data(survey_controller, monkeypatch):
    controller = survey_controller
    first = controller.profile_id
    second = controller.create_profile('Hai')
    controller.select_profile(first)
    before = copy.deepcopy(controller.catalog)
    monkeypatch.setattr(controller.store, 'save_profiles', lambda data: (_ for _ in ()).throw(OSError('full')))
    with pytest.raises(OSError):
        controller.select_profile(second)
    assert controller.profile_id == first
    assert controller.catalog == before
    controller.calibrate(20)
    controller.set_survey_active(True)
    controller.capture_throw()
    with pytest.raises(OSError):
        controller.confirm_landing(240, 190)
    assert controller.pending.profile_id == first
    assert controller.catalog == before


def test_more_than_five_samples_target_and_suggestion(survey_controller):
    controller = survey_controller
    controller.set_sample_target(20)
    for pitch, distance in [(-30, 10), (0, 50), (30, 100), (50, 80), (75, 30), (15, 75)]:
        controller.calibrate(pitch)
        controller.set_survey_active(True)
        controller.capture_throw()
        controller.confirm_landing(240, 232-distance)
    assert controller.model.ready
    assert len(controller.model.data['samples']) == 6
    assert controller.sample_target == 20
    assert controller.model.suggested_angle == pytest.approx(-15)
    assert controller.model.largest_gap == 30
    from core.survey_controller import SurveyController
    assert SurveyController(controller.store).sample_target == 20


def test_saved_15_sample_profile_resumes_after_one_angle_sync(survey_controller):
    from core.survey_controller import SurveyController
    c = survey_controller
    for pitch in range(-70,71,10):
        c.calibrate(pitch)
        c.set_survey_active(True)
        c.capture_throw()
        c.confirm_landing(240,182-pitch/4)
    c.set_survey_active(False)
    c.save_settings()
    profile_path=c.store.directory/'profiles.json'
    before=profile_path.read_bytes()
    restored=SurveyController(c.store)
    restored.set_display('test-monitor',(1920,1080))
    assert restored.model.ready and len(restored.model.data['samples']) == 15
    assert restored.distance is None  # Current camera angle is not persisted.
    assert '15' in restored.prediction_status
    assert 'Alt+2' in restored.prediction_status
    restored.calibrate(0)
    assert restored.distance == pytest.approx(50)
    assert profile_path.read_bytes() == before


def test_rename_delete_archives_and_last_profile_protection(survey_controller):
    controller = survey_controller
    first = controller.profile_id
    with pytest.raises(ValueError):
        controller.delete_profile(first)
    second = controller.create_profile('  Skill B  ')
    assert controller.profile_name == 'Skill B'
    controller.rename_profile(second, 'Skill C')
    assert controller.profile_name == 'Skill C'
    with pytest.raises(ValueError):
        controller.create_profile('skill c')
    controller.delete_profile(second)
    assert controller.profile_id == first
    assert list((controller.store.directory / 'profile-archives').glob('*.json'))


def test_old_custom_hotkey_conflict_does_not_break_settings():
    from core.survey_defaults import survey_settings, validate_settings
    config = survey_settings()
    config['hotkeys'].pop('next_profile', None)
    config['hotkeys']['capture_throw'] = 'Alt+4'
    migrated = validate_settings(config)
    assert migrated['hotkeys']['capture_throw'] == 'Alt+4'
    assert migrated['hotkeys']['next_profile'] == ''


@pytest.mark.parametrize('defect', ['schema_bool', 'target_bool', 'target_small',
                                   'active_missing', 'duplicate_id', 'duplicate_name'])
def test_semantic_catalog_errors_do_not_replace_saved_profiles(tmp_path, defect):
    from core.profiles import initial_catalog, new_profile
    from core.survey_store import SurveyStore
    store = SurveyStore(tmp_path)
    catalog = initial_catalog()
    store.save_profiles(catalog)
    path = tmp_path / 'profiles.json'
    before = path.read_bytes()
    if defect == 'schema_bool':
        catalog['schema_version'] = True
    elif defect == 'target_bool':
        catalog['profiles'][0]['target_samples'] = True
    elif defect == 'target_small':
        catalog['profiles'][0]['target_samples'] = 4
    elif defect == 'active_missing':
        catalog['active_profile_id'] = 'does-not-exist'
    elif defect == 'duplicate_id':
        catalog['profiles'].append(copy.deepcopy(catalog['profiles'][0]))
    else:
        catalog['profiles'].append(new_profile(' QUỸ ĐẠO HIỆN TẠI '))
    with pytest.raises(ValueError):
        store.save_profiles(catalog)
    assert path.read_bytes() == before
