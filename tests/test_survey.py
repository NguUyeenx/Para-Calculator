import copy
import math

import pytest


def context():
    return {'center_x': 240.0, 'center_y': 232.0, 'circle_radius': 139.0,
            'monitor_name': 'test-monitor', 'physical_width': 1920, 'physical_height': 1080}


def measured_data():
    from core.survey import empty_survey, make_sample
    data = empty_survey()
    for pitch, distance in [(-30, 15), (0, 50), (30, 100), (50, 80), (75, 30)]:
        data['samples'].append(make_sample(pitch, (240, 232 - distance), context()))
    return data


def test_empty_survey_does_not_invent_a_prediction():
    from core.survey import SurveyModel, empty_survey
    model = SurveyModel(empty_survey())
    assert not model.ready
    assert model.predict(30) is None
    assert model.coverage is None


def test_five_measured_points_interpolate_without_overshoot_or_extrapolation():
    from core.survey import SurveyModel
    model = SurveyModel(measured_data())
    assert model.ready
    assert model.coverage == (-30, 75)
    for sample in model.data['samples']:
        assert model.predict(sample['pitch']) == pytest.approx(sample['distance_px'])
    assert model.predict(-31) is None
    assert model.predict(76) is None
    for angle in range(-30, 76):
        assert 15 <= model.predict(angle) <= 100


def test_repeated_angles_are_averaged_but_do_not_fake_coverage():
    from core.survey import SurveyModel, empty_survey, make_sample
    data = empty_survey()
    for pitch, distance in [(0, 40), (.1, 44), (0, 42), (30, 80), (60, 50)]:
        data['samples'].append(make_sample(pitch, (240, 232 - distance), context()))
    model = SurveyModel(data)
    assert len(model.points) == 3
    assert model.points[0][1] == pytest.approx(42)
    assert model.ready
    single = empty_survey()
    single['samples'] = [make_sample(0, (240, 190), context()) for _ in range(5)]
    assert not SurveyModel(single).ready


def test_samples_validate_click_geometry_and_real_distance():
    from core.survey import make_sample, SurveyModel
    with pytest.raises(ValueError):
        make_sample(0, (240, 0), context())
    with pytest.raises(ValueError):
        make_sample(math.nan, (240, 200), context())
    data = measured_data()
    data['samples'][0]['distance_px'] = 99
    with pytest.raises(ValueError):
        SurveyModel(data)


def test_store_preserves_legacy_files_and_rejects_corrupt_survey(tmp_path):
    from core.survey_store import SurveyStore
    from core.storage import DataError
    legacy = tmp_path / 'config.json'
    legacy.write_text('{"sensitivity":0.42,"center_x":300}', encoding='utf-8')
    before = legacy.read_bytes()
    store = SurveyStore(tmp_path)
    settings, survey = store.load_survey()
    assert settings['sensitivity'] == .42
    assert settings['center_x'] == 300
    assert survey['samples'] == []
    assert legacy.read_bytes() == before
    store.save_survey(measured_data())
    assert len(store.load_survey()[1]['samples']) == 5
    path = tmp_path / 'survey.json'
    path.write_text('{broken', encoding='utf-8')
    with pytest.raises(DataError, match='survey.json'):
        store.load_survey()
    assert path.read_text(encoding='utf-8') == '{broken'


@pytest.fixture
def survey_controller(qt_app, tmp_path):
    from core.survey_controller import SurveyController
    from core.survey_store import SurveyStore
    controller = SurveyController(SurveyStore(tmp_path))
    controller.set_display('test-monitor', (1920, 1080))
    return controller


def test_throw_pitch_is_frozen_and_later_mouse_clicks_cannot_replace_it(survey_controller):
    controller = survey_controller
    with pytest.raises(ValueError):
        controller.set_survey_active(True)
    controller.calibrate(10)
    controller.set_survey_active(True)
    controller.capture_throw()
    controller.handle_delta(-100)
    controller.capture_throw()
    assert controller.pending.pitch == 10
    assert controller.pitch > 10
    controller.confirm_landing(240, 180)
    assert controller.pending is None
    assert controller.model.data['samples'][0]['pitch'] == 10
    assert controller.store.load_survey()[1]['samples'][0]['distance_px'] == 52


def test_failed_sample_save_keeps_pending_throw_for_retry(survey_controller, monkeypatch):
    controller = survey_controller
    controller.calibrate(20)
    controller.set_survey_active(True)
    controller.capture_throw()
    original = controller.store.save_profiles
    monkeypatch.setattr(controller.store, 'save_profiles', lambda data: (_ for _ in ()).throw(OSError('full')))
    with pytest.raises(OSError):
        controller.confirm_landing(240, 190)
    assert controller.pending.pitch == 20
    assert not controller.model.data['samples']
    monkeypatch.setattr(controller.store, 'save_profiles', original)
    controller.confirm_landing(240, 190)
    assert len(controller.model.data['samples']) == 1


def test_geometry_changes_do_not_mix_measurements(survey_controller):
    controller = survey_controller
    controller.calibrate(0)
    controller.set_survey_active(True)
    controller.capture_throw()
    with pytest.raises(ValueError):
        controller.update_config(center_x=300)
    controller.confirm_landing(240, 200)
    controller.set_survey_active(False)
    controller.update_config(circle_radius=150)
    assert not controller.compatible
    with pytest.raises(ValueError):
        controller.set_survey_active(True)
    controller.new_session()
    assert controller.compatible
    assert not controller.model.data['samples']
    assert list((controller.store.directory / 'surveys').glob('*.json'))


def test_marking_pauses_tracking_cancel_keeps_pending(survey_controller):
    controller = survey_controller
    controller.calibrate(20)
    controller.set_survey_active(True)
    controller.capture_throw()
    controller.set_marking(True)
    controller.handle_delta(-100)
    assert controller.pitch == 20
    controller.set_marking(False)
    assert controller.pending.pitch == 20
    controller.cancel_throw()
    assert controller.pending is None


def test_display_mode_change_disarms_survey_and_requires_recalibration(survey_controller):
    controller = survey_controller
    controller.calibrate(20)
    controller.set_survey_active(True)
    controller.set_display('test-monitor', (2560, 1440))
    assert not controller.survey_active
    assert not controller.calibrated
    controller.capture_throw()
    assert controller.pending is None
