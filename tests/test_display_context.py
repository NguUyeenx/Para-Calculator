def test_unnamed_display_has_stable_identity_and_physical_coordinates():
    from core.display_context import DisplayContext
    from PyQt6.QtCore import QRect
    class Screen:
        def name(self): return ''
        def geometry(self): return QRect(20, 10, 800, 600)
        def devicePixelRatio(self): return 1.5
    ctx = DisplayContext.from_screen(Screen())
    assert ctx.identity and ctx.physical_size == (1200, 900)
    assert ctx.to_logical(300, 150) == (200, 100)


def test_missing_requested_display_does_not_rewrite_configuration(survey_controller, qt_app):
    from ui.overlay_window import OverlayWindow
    c = survey_controller
    c.update_config(monitor_name='unplugged-monitor')
    overlay = OverlayWindow(c)
    assert c.config['monitor_name'] == 'unplugged-monitor'
    assert c.geometry['monitor_name']
    overlay.close()


def test_disabled_quick_switch_does_not_display_default_binding(qt_app):
    from ui.tactical_hub import TacticalSkillDockWidget
    dock = TacticalSkillDockWidget()
    dock.set_quick_switch_hotkey('')
    assert 'Alt' not in dock.pill_key.text()
    dock.close()
