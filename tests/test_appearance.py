import pytest
from core.survey_defaults import DEFAULT_APPEARANCE, survey_settings, validate_settings


def test_default_appearance_schema_and_validation():
    cfg = survey_settings()
    assert 'appearance' in cfg
    assert cfg['appearance']['theme_color'] == '#00f5c4'
    assert cfg['appearance']['opacity'] == 0.85
    assert cfg['appearance']['reticle_style'] == 'cross'
    assert cfg['appearance']['show_guide_line'] is True
    assert cfg['appearance']['show_distance_tag'] is True
    assert cfg['appearance']['show_status_hud'] is True
    assert cfg['appearance']['show_ability_toast'] is True

    # Validation with custom values
    custom = {
        'appearance': {
            'theme_color': '#e10600',
            'opacity': 0.60,
            'reticle_style': 'diamond',
            'show_guide_line': False,
            'show_distance_tag': False,
            'show_status_hud': False,
            'show_ability_toast': False,
        }
    }
    validated = validate_settings(custom)
    assert validated['appearance']['theme_color'] == '#e10600'
    assert validated['appearance']['opacity'] == 0.60
    assert validated['appearance']['reticle_style'] == 'diamond'
    assert validated['appearance']['show_guide_line'] is False


def test_legacy_config_and_invalid_values_fallback():
    # Legacy config without appearance
    legacy = {'schema_version': 1}
    validated = validate_settings(legacy)
    assert 'appearance' in validated
    assert validated['appearance'] == DEFAULT_APPEARANCE

    # Malformed inputs
    bad = {
        'appearance': {
            'theme_color': 'not-a-color',
            'opacity': 99.0,
            'reticle_style': 'unknown_style',
        }
    }
    sanitized = validate_settings(bad)
    assert sanitized['appearance']['theme_color'] == '#00f5c4'
    assert sanitized['appearance']['opacity'] == 0.85
    assert sanitized['appearance']['reticle_style'] == 'cross'


def test_update_config_appearance_nested_merge(survey_controller):
    controller = survey_controller
    assert 'appearance' in controller.config
    assert controller.config['appearance']['theme_color'] == '#00f5c4'

    # Partial nested update
    controller.update_config(appearance={'theme_color': '#22c55e'})
    assert controller.config['appearance']['theme_color'] == '#22c55e'
    assert controller.config['appearance']['opacity'] == 0.85
    assert controller.config['appearance']['reticle_style'] == 'cross'


def test_overlay_appearance_styles_and_toggles(survey_controller, qt_app):
    from ui.overlay_window import OverlayWindow
    from PyQt6.QtGui import QColor
    controller = survey_controller
    overlay = OverlayWindow(controller)

    # Default cyber cyan
    assert overlay._pen_reticle.color().name().lower() == '#00f5c4'

    # Change to Formula Red #e10600 at 50% opacity
    controller.update_config(appearance={'theme_color': '#e10600', 'opacity': 0.50, 'reticle_style': 'dot'})
    overlay._update_appearance_styles()

    assert overlay._pen_reticle.color().red() == 225
    assert overlay._pen_reticle.color().green() == 6
    assert overlay._pen_reticle.color().blue() == 0
    assert overlay._pen_reticle.color().alpha() == round(255 * 0.50)
    assert overlay._pen_calib_ring.color().red() == 225
    overlay.close()


def test_overlay_reticle_shapes(survey_controller, qt_app):
    from ui.overlay_window import OverlayWindow
    from PyQt6.QtCore import QPointF
    from PyQt6.QtGui import QImage, QPainter
    controller = survey_controller
    overlay = OverlayWindow(controller)

    # Test all 4 reticle styles render without exceptions
    img = QImage(200, 200, QImage.Format.Format_ARGB32)
    painter = QPainter(img)
    for style in ('cross', 'ring', 'dot', 'diamond'):
        overlay._paint_reticle(painter, QPointF(100.0, 100.0), style)
    painter.end()
    overlay.close()


def test_overlay_ability_toast_suppression(survey_controller, qt_app):
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)

    # When show_ability_toast is False, show_ability_toast does not set _toast_data
    controller.update_config(appearance={'show_ability_toast': False})
    overlay.show_ability_toast('TEST', 'Subtitle')
    assert getattr(overlay, '_toast_data', None) is None

    # When True, toast data is set
    controller.update_config(appearance={'show_ability_toast': True})
    overlay.show_ability_toast('TEST', 'Subtitle')
    assert getattr(overlay, '_toast_data', None) is not None
    overlay.close()


def test_main_window_appearance_tab_integration(survey_controller, qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)

    assert window.pages.count() == 4
    # Navigate to Tab 04
    window.nav_group.button(3).click()
    assert window.pages.currentIndex() == 3

    # Check color swatch click
    assert hasattr(window, 'color_swatches')
    window.color_swatches['#e10600'].click()
    assert controller.config['appearance']['theme_color'] == '#e10600'

    # Check reticle button click
    assert hasattr(window, 'reticle_buttons')
    window.reticle_buttons['diamond'].click()
    assert controller.config['appearance']['reticle_style'] == 'diamond'

    # Check opacity slider
    window.opacity_slider.setValue(70)
    assert controller.config['appearance']['opacity'] == pytest.approx(0.70)

    # Check toggles
    window.visibility_checkboxes['show_guide_line'].setChecked(False)
    assert controller.config['appearance']['show_guide_line'] is False

    window.close()
    overlay.close()
