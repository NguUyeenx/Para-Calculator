import os
import pytest


def pytest_addoption(parser):
    parser.addoption('--native-desktop', action='store_true', help='Use the real Windows Qt backend')
    parser.addoption('--research', action='store_true', help='Collect retired research tests with recorded evidence')


def pytest_ignore_collect(collection_path, config):
    if collection_path.name == 'test_minimap_pose.py' and not config.getoption('--research'):
        return True


def pytest_configure(config):
    os.environ['QT_QPA_PLATFORM'] = 'windows' if config.getoption('--native-desktop') else 'offscreen'


def pytest_collection_modifyitems(items):
    native_names = {
        'test_native_registration_can_start_and_release_on_windows',
        'test_hotkey_message_runs_on_qt_loop_and_registration_is_released',
        'test_native_gdi_reads_own_test_window_in_rgb_order',
        'test_overlay_physical_pixels_and_native_clickthrough',
        'test_single_instance_mutex_lifecycle',
    }
    for item in items:
        if item.originalname in native_names:
            item.add_marker(pytest.mark.native)
        if item.path.name == 'test_minimap_pose.py':
            item.add_marker(pytest.mark.research)
        if item.originalname == 'test_single_instance_terminates_old_process':
            item.add_marker(pytest.mark.destructive)


@pytest.fixture(autouse=True)
def isolated_environment(tmp_path, monkeypatch, request):
    import sys,traceback
    callback_errors=[]
    monkeypatch.setattr(sys,'excepthook',lambda kind,error,tb:callback_errors.append(''.join(traceback.format_exception(kind,error,tb))))
    monkeypatch.setenv('APPDATA', str(tmp_path / 'appdata'))
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path / 'localappdata'))
    import urllib.request
    from urllib.error import URLError
    def no_external_requests(*args, **kwargs):
        raise URLError('Network disabled in isolated tests; use an explicit transport fixture')
    monkeypatch.setattr(urllib.request, 'urlopen', no_external_requests)
    # Path migration must never inspect the user's seed data during a test.
    import main
    monkeypatch.setattr(main, 'ROOT', tmp_path / 'seed')
    if not request.node.get_closest_marker('native'):
        from core.win32_input import Win32API
        monkeypatch.setattr(Win32API, 'set_overlay_styles', lambda self, hwnd: None)
    yield
    assert not callback_errors, '\n'.join(callback_errors)


@pytest.fixture(scope='session')
def qt_app():
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    yield app


@pytest.fixture
def controller(qt_app, tmp_path):
    from core.controller import AppController
    from core.storage import JsonStore
    return AppController(JsonStore(tmp_path))


@pytest.fixture
def survey_controller(qt_app, tmp_path):
    from core.survey_controller import SurveyController
    from core.survey_store import SurveyStore
    controller = SurveyController(SurveyStore(tmp_path))
    controller.set_display('test-monitor', (1920, 1080))
    return controller
