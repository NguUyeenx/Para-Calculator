import json
from pathlib import Path


def test_prediction_service_matches_frozen_outputs():
    from core.prediction_service import PredictionInputs, PredictionService
    from tests.test_prediction_baseline import encode
    cases = json.loads((Path(__file__).parent/'fixtures/prediction-baseline.json').read_text())['cases']
    service = PredictionService()
    for index, case in enumerate(cases):
        result = service.evaluate(PredictionInputs(**case['input']))
        assert encode((result.distance_m, result.distance_px)) == case['expected']['lineup'], index
        if 'plane' in case['expected']:
            expected = case['expected']['plane']
            assert encode(result.first_contact_m) == expected['first_contact_distance_m'], index
            assert result.status == expected['status'], index


def test_controller_snapshot_freezes_hold_once_per_frame(survey_controller, monkeypatch):
    import core.survey_controller as module
    c = survey_controller
    c.update_config(active_ability='sova_recon_plane')
    c.calibrate(35)
    c._left_down = True
    c._left_down_time = 10.0
    times = iter([10.3499, 10.3501, 10.9])
    monkeypatch.setattr('time.perf_counter', lambda: next(times))
    with c.prediction_frame() as frame:
        assert frame.charge_bars == 0
        assert c.distance_meters == frame.distance_m
        assert c.distance == frame.distance_px
        assert c.flight_time == frame.flight_time
    with c.prediction_frame() as frame:
        assert frame.charge_bars == 1


def test_ui_telemetry_samples_hold_once_for_all_visible_fields(survey_controller, qt_app, monkeypatch):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c = survey_controller
    overlay = OverlayWindow(c)
    window = MainWindow(c, overlay)
    c.select_ability('sova_recon_plane')
    c.calibrate(35)
    calls = []
    original = c.update_hold_tracking
    def observe():
        calls.append(True)
        return original()
    monkeypatch.setattr(c, 'update_hold_tracking', observe)
    window._telemetry()
    assert len(calls) == 1
    window.close()
    overlay.close()
