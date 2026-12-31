import pytest


def test_spike_page_decimal_thresholds_and_independent_overlay(survey_controller, qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    assert window.pages.count() == 4
    window.spike_page.inputs['match_threshold'].setValue(69)
    assert controller.config['spike']['match_threshold'] == pytest.approx(.69)
    window.spike_page.inputs['orange_at'].setValue(7.5)
    assert controller.config['spike']['orange_at'] == 7.5
    assert not controller.running
    window.spike_page.enabled_toggle.setChecked(True)
    qt_app.processEvents()
    assert overlay.isVisible()
    assert not controller.running
    window.spike_page.enabled_toggle.setChecked(False)
    assert not overlay.isVisible()
    window.close()


def test_timer_hud_cannot_cover_its_own_detection_region(survey_controller, qt_app):
    from ui.overlay_window import OverlayWindow
    from core.spike_vision import detection_rect
    controller = survey_controller
    overlay = OverlayWindow(controller)
    controller.update_spike(enabled=True, hud_y=0)
    qt_app.processEvents()
    width,height = overlay.physical_size
    x,y,w,h = detection_rect(round(width),round(height),controller.config['spike'])
    hud = overlay.spike_hud_rect()
    assert hud.top() >= y+h+6
    controller.update_spike(enabled=False)
    overlay.close()


def test_native_style_failure_disables_spike_overlay(survey_controller, qt_app, monkeypatch):
    from ui.overlay_window import OverlayWindow
    from core.win32_input import NativeInputError
    overlay = OverlayWindow(survey_controller)
    def fail(*args):
        raise NativeInputError('style failure')
    monkeypatch.setattr(overlay.api, 'set_overlay_styles', fail)
    survey_controller.update_spike(enabled=True)
    qt_app.processEvents()
    assert not survey_controller.config['spike']['enabled']
    assert not overlay.isVisible()
    overlay.close()


def test_adjusted_trajectory_paint_is_clipped_out_of_spike_roi(survey_controller, qt_app):
    from ui.overlay_window import OverlayWindow
    from core.spike_vision import detection_rect
    overlay = OverlayWindow(survey_controller)
    width,height = overlay.physical_size
    survey_controller.update_config(center_x=width/2, center_y=0, circle_radius=1, calibration_mode=True)
    survey_controller.update_spike(enabled=True)
    survey_controller.set_running(True)
    qt_app.processEvents()
    image = overlay.grab().toImage()
    x,y,w,h = detection_rect(round(width),round(height),survey_controller.config['spike'])
    assert all(image.pixelColor(px,py).alpha() == 0 for py in range(y,y+h) for px in range(x,x+w))
    survey_controller.update_spike(enabled=False)
    survey_controller.set_running(False)
    overlay.close()


def test_spike_settings_round_trip_preserves_profile_bytes(survey_controller):
    from core.survey_controller import SurveyController
    controller = survey_controller
    profiles = controller.store.directory/'profiles.json'
    before = profiles.read_bytes()
    controller.update_spike(enabled=True, orange_at=7.5, red_at=3.8, match_threshold=.69)
    controller.save_settings()
    reloaded = SurveyController(controller.store)
    assert reloaded.config['spike']['enabled']
    assert reloaded.config['spike']['orange_at'] == 7.5
    assert reloaded.config['spike']['red_at'] == 3.8
    assert reloaded.config['spike']['match_threshold'] == .69
    assert profiles.read_bytes() == before


def test_waiting_spike_hud_is_invisible_and_active_hud_is_compact(survey_controller,qt_app):
    import time
    from ui.overlay_window import OverlayWindow
    c=survey_controller
    overlay=OverlayWindow(c)
    c.update_spike(enabled=True)
    qt_app.processEvents()
    image=overlay.grab().toImage()
    hud=overlay.spike_hud_rect()
    assert hud.width() <= 130 and hud.height() <= 50
    x,y=round(hud.center().x()),round(hud.center().y())
    assert image.pixelColor(x,y).alpha() == 0
    c.spike.observe('planted',time.monotonic())
    overlay.update();qt_app.processEvents()
    assert overlay.grab().toImage().pixelColor(x,y).alpha() > 0
    c.update_spike(enabled=False)
    overlay.close()
