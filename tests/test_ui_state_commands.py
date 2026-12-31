def test_ui_sync_does_not_clamp_saved_geometry(survey_controller, qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c = survey_controller
    c.update_config(center_x=15000, circle_radius=3000)
    overlay = OverlayWindow(c)
    window = MainWindow(c, overlay)
    assert c.config['center_x'] == 15000
    assert c.config['circle_radius'] == 3000
    window.close()
    overlay.close()


def test_controller_skill_command_normalizes_supported_throw_mode(survey_controller):
    c = survey_controller
    c.update_config(throw_mode='walking')
    c.select_ability('viper_snake_bite_plane')
    assert c.config['active_ability'] == 'viper_snake_bite_plane'
    assert c.config['throw_mode'] == 'standing'


def test_editing_visible_shortcuts_preserves_existing_survey_shortcuts(survey_controller, qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c = survey_controller
    overlay = OverlayWindow(c)
    window = MainWindow(c, overlay)
    original = dict(c.config['hotkeys'])
    try:
        window.binding_inputs['toggle_overlay'].setText('Alt+F12')
        assert window._apply_bindings()
        assert c.config['hotkeys']['toggle_overlay'] == 'Alt+F12'
        for action in ('calibrate_zero','calibrate_up','capture_throw','mark_landing','cancel_throw'):
            assert c.config['hotkeys'][action] == original[action]
    finally:
        window.close()
        overlay.close()


def test_guidance_tracks_reassigned_calibration_shortcut(survey_controller, qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c = survey_controller
    overlay = OverlayWindow(c)
    window = MainWindow(c, overlay)
    try:
        keys = {**c.config['hotkeys'], 'calibrate_down':'Alt+9'}
        c.apply_bindings(keys)
        window._telemetry()
        assert 'Alt+9' in window.btn_sync_down.text()
        assert 'Alt+9' in window.metric_labels['pitch'].text()
    finally:
        window.close()
        overlay.close()


def test_settings_pages_fit_a_narrow_viewport_without_horizontal_clipping(survey_controller, qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    from PyQt6.QtTest import QTest
    c = survey_controller
    overlay = OverlayWindow(c)
    window = MainWindow(c, overlay)
    try:
        window.resize(900, 650)
        window.show()
        c.apply_bindings({action:'' for action in c.config['hotkeys']})
        for ability in ('brimstone_molotov_plane', 'sova_recon_plane'):
            c.select_ability(ability)
            c.calibrate(35)
            window._telemetry()
            for index in (0, 1, 2, 3):
                window.pages.setCurrentIndex(index)
                QTest.qWait(30)
                scroll = window.pages.widget(index)
                assert scroll.widget().width() <= scroll.viewport().width() + 1, (ability, index)
    finally:
        window.close()
        overlay.close()
