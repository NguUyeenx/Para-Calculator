import ctypes
import sys

import pytest


def test_dashboard_survey_and_calibration_changes(survey_controller, qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    assert not hasattr(window, 'map_buttons')
    assert not hasattr(window, 'profile_list')
    window.calibration_inputs['center_x'].setValue(321)
    assert controller.config['center_x'] == 321
    controller.calibrate(0)
    window.survey_button.click()
    assert controller.survey_active
    controller.handle_action('capture_throw')
    assert controller.pending.pitch == 0
    assert window.mark_button.isEnabled()
    controller.cancel_throw()
    window.survey_button.click()
    controller.set_running(False)
    window.play_button.click()
    qt_app.processEvents()
    assert controller.running and overlay.isVisible()
    window.play_button.click()
    assert not controller.running and not overlay.isVisible()
    window.close()
    overlay.close()


def test_measured_samples_appear_and_enable_common_prediction(survey_controller, qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    assert controller.distance is None
    for pitch, distance in [(-30, 15), (0, 50), (30, 100), (50, 80), (75, 30)]:
        controller.calibrate(pitch)
        controller.set_survey_active(True)
        controller.capture_throw()
        controller.confirm_landing(240, 232 - distance)
    assert window.sample_table.rowCount() == 5
    assert controller.model.ready
    controller.calibrate(30)
    assert controller.distance == pytest.approx(100)
    window.close()


def test_saved_profile_has_direct_resume_control_and_angle_guidance(survey_controller,qt_app):
    from core.survey_controller import SurveyController
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c=survey_controller
    first_overlay=OverlayWindow(c)
    for pitch in (-30,0,30,50,75):
        c.calibrate(pitch)
        c.set_survey_active(True)
        c.capture_throw()
        c.confirm_landing(240,182)
    c.set_survey_active(False)
    first_overlay.close()
    c.save_settings()
    restored=SurveyController(c.store)
    overlay=OverlayWindow(restored)
    window=MainWindow(restored,overlay)
    assert window.resume_button.isEnabled()
    assert 'Alt+2' in window.instructions.text()
    window.resume_button.click()
    assert restored.running and not restored.survey_active
    assert restored.distance is None
    restored.handle_action('calibrate_zero')
    assert restored.distance == pytest.approx(50)
    restored.set_running(False)
    window.close(); overlay.close()


def test_overlay_physical_pixels_and_native_clickthrough(survey_controller, qt_app):
    from PyQt6.QtCore import Qt
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)
    controller.set_running(True)
    qt_app.processEvents()
    screen = overlay.screen()
    assert overlay.geometry() == screen.geometry()
    assert overlay.physical_size[0] == pytest.approx(screen.geometry().width() * screen.devicePixelRatio())
    assert overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput
    if sys.platform == 'win32':
        style = overlay.api.overlay_style(int(overlay.winId()))
        assert style & 0x80000  # layered
        assert style & 0x20     # transparent
        assert style & 0x8      # topmost
        assert style & 0x08000000  # no activate
    controller.set_running(False)
    assert not overlay.timer.isActive()
    overlay.close()


def test_initial_window_fits_available_display(survey_controller, qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    available = qt_app.primaryScreen().availableGeometry()
    assert window.width() <= available.width()
    assert window.height() <= available.height() - 40  # allow a native title bar
    window.close()
    overlay.close()


def test_user_can_close_without_saving_when_disk_write_fails(survey_controller, qt_app, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    window.show()
    def fail_save():
        raise OSError('Disk is full')
    monkeypatch.setattr(controller, 'save_settings', fail_save)
    monkeypatch.setattr(QMessageBox, 'warning', lambda *args, **kwargs: QMessageBox.StandardButton.Discard)
    assert window.close()
    assert not window.isVisible()
    overlay.close()


def test_measurement_pitch_keeps_full_precision(survey_controller, qt_app):
    controller = survey_controller
    controller.calibrate(12.123456789)
    controller.set_survey_active(True)
    controller.capture_throw()
    controller.confirm_landing(240, 200)
    assert controller.store.load_survey()[1]['samples'][0]['pitch'] == 12.123456789


def test_overlay_refits_when_display_geometry_changes(survey_controller, qt_app):
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)
    controller.set_running(True)
    screen = overlay.screen()
    overlay.resize(100, 100)  # stale geometry after a display mode transition
    screen.geometryChanged.emit(screen.geometry())
    assert overlay.geometry() == screen.geometry()
    controller.set_running(False)
    overlay.close()


def test_profile_selector_target_and_cycle_update_workspace(survey_controller, qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    first = controller.profile_id
    assert window.sample_target_input.value() == 15
    second = controller.create_profile('Skill B')
    assert window.profile_selector.currentData() == second
    window.sample_target_input.setValue(25)
    assert controller.sample_target == 25
    controller.handle_action('next_profile')
    assert controller.profile_id == first
    assert window.profile_selector.currentData() == first
    assert window.sample_target_input.value() == 15
    assert window.progress.maximum() == 15
    controller.calibrate(0)
    controller.set_survey_active(True)
    controller.capture_throw()
    assert not window.profile_selector.isEnabled()
    controller.cancel_throw()
    window.close()


def test_progress_counts_samples_beyond_initial_five(survey_controller, qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    controller.set_sample_target(5)
    for pitch in [-30, 0, 30, 50, 75, 15]:
        controller.calibrate(pitch)
        controller.set_survey_active(True)
        controller.capture_throw()
        controller.confirm_landing(240, 180)
    assert window.sample_table.rowCount() == 6
    assert '6 / 5' in window.progress.format()
    assert '−15' in window.suggestion_label.text() or '-15' in window.suggestion_label.text()
    window.close()


def test_delete_confirmation_keeps_original_profile_identity(survey_controller, qt_app, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    first = controller.profile_id
    second = controller.create_profile('B')
    controller.select_profile(first)
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    def confirm(*args, **kwargs):
        controller.handle_action('next_profile')
        return QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, 'question', confirm)
    window._delete_profile()
    assert [p['id'] for p in controller.catalog['profiles']] == [second]
    window.close()


def test_rename_dialog_keeps_original_profile_identity(survey_controller, qt_app, monkeypatch):
    from PyQt6.QtWidgets import QInputDialog
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    first = controller.profile_id
    controller.create_profile('B')
    controller.select_profile(first)
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    def rename(*args, **kwargs):
        controller.handle_action('next_profile')
        return 'A mới', True
    monkeypatch.setattr(QInputDialog, 'getText', rename)
    window._rename_profile()
    assert next(p for p in controller.catalog['profiles'] if p['id'] == first)['name'] == 'A mới'
    assert controller.profile_name == 'B'
    window.close()


def test_clear_confirmation_cannot_clear_a_different_profile(survey_controller, qt_app, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    first = controller.profile_id
    controller.calibrate(0)
    controller.set_survey_active(True)
    controller.capture_throw()
    controller.confirm_landing(240, 190)
    second = controller.create_profile('B')
    controller.calibrate(0)
    controller.set_survey_active(True)
    controller.capture_throw()
    controller.confirm_landing(240, 180)
    controller.select_profile(first)
    def confirm(*args, **kwargs):
        controller.handle_action('next_profile')
        return QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, 'question', confirm)
    window._new_session()
    assert controller.profile_id == second
    assert len(controller.model.data['samples']) == 1
    assert all(len(p['survey']['samples']) == 1 for p in controller.catalog['profiles'])
    window.close()


def test_physics_mode_ui_controls_and_updates(survey_controller, qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)

    assert hasattr(window, 'mode_selector')
    assert hasattr(window, 'map_selector')
    assert hasattr(window, 'ability_selector')
    assert hasattr(window, 'elevation_input')
    assert hasattr(window, 'zoom_input')

    # Switch map to Bind
    bind_idx = window.map_selector.findData('Bind')
    assert bind_idx >= 0
    window.map_selector.setCurrentIndex(bind_idx)
    assert controller.config['active_map'] == 'Bind'

    # Switch ability to cypher_cage
    cage_idx = window.ability_selector.findData('cypher_cage')
    assert cage_idx >= 0
    window.ability_selector.setCurrentIndex(cage_idx)
    assert controller.config['active_ability'] == 'cypher_cage'

    # Adjust elevation
    window.elevation_input.setValue(2.5)
    assert controller.config['target_elevation'] == pytest.approx(2.5)

    # Calibrate pitch
    controller.calibrate(45.0)
    assert controller.calibrated
    assert controller.distance_meters > 0
    assert controller.distance > 0

    window._telemetry()
    assert 'm' in window.metric_labels['distance'].text()
    assert 'px' in window.metric_labels['distance'].text()

    # Test throw movement modes
    assert 'standing' in window.throw_mode_buttons
    assert window.throw_mode_buttons['standing'].isChecked()

    # Click run_jump_throw
    window.throw_mode_buttons['run_jump_throw'].click()
    assert controller.config['throw_mode'] == 'run_jump_throw'
    assert window.throw_mode_buttons['run_jump_throw'].isChecked()

    window._telemetry()
    assert 'Chạy nhảy ném' in window.metric_labels['distance_m'].text()

    # Click jump_throw
    window.throw_mode_buttons['jump_throw'].click()
    assert controller.config['throw_mode'] == 'jump_throw'
    assert window.throw_mode_buttons['jump_throw'].isChecked()

    # Reset back to standing
    window.throw_mode_buttons['standing'].click()
    assert controller.config['throw_mode'] == 'standing'
    assert window.throw_mode_buttons['standing'].isChecked()

    window.close()
    overlay.close()


def test_sova_and_fade_merged_and_bounce_cycle(survey_controller, qt_app):
    from ui.main_window import MainWindow, ACTION_LABELS
    from ui.overlay_window import OverlayWindow
    from core.survey_defaults import SURVEY_BINDINGS

    assert 'cycle_bounce' in SURVEY_BINDINGS
    assert 'cycle_bounce' in ACTION_LABELS

    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)

    try:
        # Check visible items in ability_selector:
        # Sova should have only 1 visible entry (Recon / Shock Bolt merged)
        # Fade should have only 1 visible entry (Haunt / Seize merged)
        visible_data = []
        for i in range(window.ability_selector.count()):
            if window.ability_selector.view() and window.ability_selector.view().isRowHidden(i):
                continue
            visible_data.append(window.ability_selector.itemData(i))

        assert 'sova_recon_plane' in visible_data
        assert 'sova_shock_plane' not in visible_data
        assert 'fade_haunt_plane' in visible_data
        assert 'fade_seize_plane' not in visible_data

        # Check Sova bounce cycling via hotkey action
        controller.update_config(active_ability='sova_recon_plane', sova_bounces=0)
        assert controller.config['sova_bounces'] == 0

        controller.handle_action('cycle_bounce')
        assert controller.config['sova_bounces'] == 1
        assert window.sova_bounce_buttons[1].isChecked()

        controller.handle_action('cycle_bounce')
        assert controller.config['sova_bounces'] == 2
        assert window.sova_bounce_buttons[2].isChecked()

        controller.handle_action('cycle_bounce')
        assert controller.config['sova_bounces'] == 0
        assert window.sova_bounce_buttons[0].isChecked()
    finally:
        window.close()
        overlay.close()


