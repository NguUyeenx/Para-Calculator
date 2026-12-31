import pytest


def geometry():
    return {'center_x': 240., 'center_y': 232., 'circle_radius': 139.,
            'monitor_name': 'test', 'physical_width': 1920, 'physical_height': 1080}


def test_enlarged_picker_maps_clicks_to_original_physical_pixels(qt_app):
    from PyQt6.QtCore import QPointF
    from PyQt6.QtGui import QImage
    from ui.landing_picker import FrozenMinimap
    image = QImage(300, 300, QImage.Format.Format_RGB32)
    image.fill(0x112233)
    image.setDevicePixelRatio(1.5)
    view = FrozenMinimap(image, (90, 82), geometry())
    view.resize(600, 600)
    rect = view.image_rect()
    point = QPointF(rect.left() + rect.width() / 2, rect.top() + rect.height() / 2)
    assert view.screen_point_at(point) == pytest.approx((240, 232))
    point.setY(point.y() - rect.height() / 3)
    assert view.screen_point_at(point) == pytest.approx((240, 132))
    assert view.screen_point_at(QPointF(-10, -10)) is None
    view.close()


def test_mark_dialog_saves_only_after_confirmation(qt_app, tmp_path):
    from PyQt6.QtGui import QImage
    from core.survey_controller import SurveyController
    from core.survey_store import SurveyStore
    from ui.landing_picker import LandingDialog
    controller = SurveyController(SurveyStore(tmp_path))
    controller.set_display('test', (1920, 1080))
    controller.calibrate(30)
    controller.set_survey_active(True)
    controller.capture_throw()
    image = QImage(300, 300, QImage.Format.Format_RGB32)
    image.fill(0x112233)
    dialog = LandingDialog(controller, image, (90, 82))
    assert not dialog.confirm_button.isEnabled()
    dialog.select_point(240, 0)
    assert not dialog.confirm_button.isEnabled()
    dialog.select_point(240, 150)
    assert dialog.confirm_button.isEnabled()
    assert len(controller.model.data['samples']) == 0
    dialog.confirm_button.click()
    assert controller.pending is None
    assert controller.model.data['samples'][0]['distance_px'] == 82


def test_cancel_mark_dialog_does_not_lose_pending_pitch(qt_app, tmp_path):
    from PyQt6.QtGui import QImage
    from core.survey_controller import SurveyController
    from core.survey_store import SurveyStore
    from ui.landing_picker import LandingDialog
    controller = SurveyController(SurveyStore(tmp_path))
    controller.set_display('test', (1920, 1080))
    controller.calibrate(30)
    controller.set_survey_active(True)
    controller.capture_throw()
    image = QImage(300, 300, QImage.Format.Format_RGB32)
    image.fill(0x112233)
    dialog = LandingDialog(controller, image, (90, 82))
    dialog.reject()
    assert controller.pending.pitch == 30
    assert not controller.model.data['samples']


def test_completed_mark_dialog_releases_frozen_image(qt_app, survey_controller):
    from PyQt6 import sip
    from PyQt6.QtCore import QEvent
    from PyQt6.QtGui import QImage
    from ui.landing_picker import LandingDialog
    controller = survey_controller
    controller.calibrate(20)
    controller.set_survey_active(True)
    controller.capture_throw()
    image = QImage(300, 300, QImage.Format.Format_RGB32)
    image.fill(0x112233)
    dialog = LandingDialog(controller, image, (90, 82))
    dialog.show()
    dialog.reject()
    qt_app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert sip.isdeleted(dialog)


def test_capture_coordinator_restores_windows_after_confirm(qt_app, survey_controller, monkeypatch):
    from PyQt6.QtGui import QImage, QPixmap, QScreen
    from PyQt6.QtTest import QTest
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    from ui.landing_picker import MarkCoordinator
    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    window.show()
    controller.calibrate(30)
    controller.set_survey_active(True)
    controller.set_running(True)
    controller.capture_throw()
    geometry = controller.geometry
    image = QImage(int(geometry['physical_width']), int(geometry['physical_height']), QImage.Format.Format_RGB32)
    image.fill(0x112233)  # never capture the user's desktop during tests
    monkeypatch.setattr(QScreen, 'grabWindow', lambda *args: QPixmap.fromImage(image))
    errors = []
    controller.error.connect(errors.append)
    coordinator = MarkCoordinator(controller, overlay, window)
    coordinator.request()
    assert controller.marking
    assert not overlay.isVisible()
    for _ in range(20):
        QTest.qWait(50)
        if coordinator.dialog is not None or errors:
            break
    assert coordinator.dialog is not None, errors
    coordinator.dialog.select_point(controller.config['center_x'], controller.config['center_y'] - 50)
    coordinator.dialog.confirm_button.click()
    assert coordinator.dialog is None
    assert not controller.marking
    assert controller.pending is None
    assert overlay.isVisible() and window.isVisible()
    assert len(controller.model.data['samples']) == 1
    window.close()


def test_failed_capture_restores_overlay_and_keeps_throw_for_retry(qt_app, survey_controller, monkeypatch):
    from PyQt6.QtGui import QPixmap, QScreen
    from PyQt6.QtTest import QTest
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    from ui.landing_picker import MarkCoordinator
    controller = survey_controller
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    window.show()
    controller.calibrate(20)
    controller.set_survey_active(True)
    controller.set_running(True)
    controller.capture_throw()
    monkeypatch.setattr(QScreen, 'grabWindow', lambda *args: QPixmap())
    errors = []
    controller.error.connect(errors.append)
    coordinator = MarkCoordinator(controller, overlay, window)
    coordinator.request()
    for _ in range(20):
        QTest.qWait(50)
        if errors:
            break
    assert errors
    assert not controller.marking
    assert controller.pending.pitch == 20
    assert overlay.isVisible() and window.isVisible()
    controller.cancel_throw()
    window.close()
