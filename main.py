"""OrbitCalculator Windows desktop entry point."""

import argparse
import json
import logging
import os
from pathlib import Path
import sys

IS_COMPILED = "__compiled__" in globals() or getattr(sys, "frozen", False) or hasattr(sys, "__compiled__")
if IS_COMPILED:
    sys.__compiled__ = True
    # Onefile sys.executable may identify the unpacked runtime; argv[0] is the launcher.
    EXE_DIR = Path(sys.argv[0]).resolve().parent
else:
    EXE_DIR = Path(__file__).resolve().parent

ROOT = Path(__file__).resolve().parent


def get_default_data_dir() -> Path:
    from core.app_paths import resolve_data_dir
    return resolve_data_dir(EXE_DIR, ROOT)



def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='OrbitCalculator external minimap trajectory overlay')
    parser.add_argument('--data-dir', type=Path, default=None, help='Directory for settings.json and profiles.json')
    parser.add_argument('--check-data', action='store_true', help='Validate data, create missing defaults, then exit')
    parser.add_argument('--smoke-test', type=int, metavar='SECONDS', help='Run a bounded overlay session (1–60 seconds)')
    parser.add_argument('--screenshots', type=Path, metavar='DIRECTORY', help='Save dashboard and transparent overlay previews during smoke test')
    args = parser.parse_args(argv)
    if args.smoke_test is not None and not 1 <= args.smoke_test <= 60:
        parser.error('--smoke-test must be between 1 and 60 seconds')
    if args.screenshots and args.smoke_test is None:
        parser.error('--screenshots requires --smoke-test')
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')

    from core.survey_store import SurveyStore
    if args.check_data:
        try:
            data_dir = args.data_dir if args.data_dir is not None else get_default_data_dir()
            store = SurveyStore(data_dir)
            settings, catalog = store.load_profiles()
            count = sum(len(p['survey']['samples']) for p in catalog['profiles'])
            print(f'Valid profile data: {len(catalog["profiles"])} profiles, {count} measured samples · {store.directory}')
            return 0
        except (OSError, ValueError) as exc:
            logging.error('%s', exc)
            return 2
    if sys.platform != 'win32':
        logging.error('The desktop overlay requires Windows 10 or newer.')
        return 2

    from PyQt6.QtCore import QTimer
    from PyQt6.QtGui import QFont, QIcon
    from PyQt6.QtWidgets import QApplication, QMessageBox
    app = QApplication.instance() or QApplication([sys.argv[0]])
    app.setQuitOnLastWindowClosed(False)
    single_instance = channel = None
    if args.smoke_test is None:
        from core.single_instance import SingleInstanceManager
        from core.instance_channel import InstanceChannel
        single_instance = SingleInstanceManager('ParaCalculator', data_dir=args.data_dir)
        try:
            acquired = single_instance.enforce_single_instance()
            channel = InstanceChannel(single_instance.identity)
            if not acquired:
                channel.request_show()
                single_instance.remove_pid_files()
                return 0
            channel.start()
        except OSError as exc:
            single_instance.remove_pid_files()
            logging.error('%s', exc)
            return 2
    def release_instance():
        if channel is not None:
            channel.close()
        if single_instance is not None:
            single_instance.remove_pid_files()
    app.aboutToQuit.connect(release_instance)
    try:
        data_dir = args.data_dir if args.data_dir is not None else get_default_data_dir()
        store = SurveyStore(data_dir)
    except (OSError, ValueError) as exc:
        release_instance()
        logging.error('%s', exc)
        return 2
    from core.diagnostics import configure_logging
    configure_logging(Path(data_dir).parent / 'logs')
    from core.survey_controller import SurveyController
    from core.win32_input import NativeInput, NativeInputError
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    from ui.landing_picker import MarkCoordinator
    from ui.theme import STYLESHEET
    from core.spike_monitor import SpikeMonitor
    app.setApplicationName('Para Calculator')
    from core.version import VERSION
    app.setApplicationVersion(VERSION)
    app.setOrganizationName('Para Calculator')
    app.setFont(QFont('Segoe UI', 10))
    app.setStyleSheet(STYLESHEET)

    icon_path = ROOT / 'assets' / 'icon.png'
    if not icon_path.exists():
        icon_path = EXE_DIR / 'assets' / 'icon.png'
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    try:
        controller = SurveyController(store)
    except (OSError, ValueError) as exc:
        logging.error('%s', exc)
        if args.smoke_test is None:
            QMessageBox.critical(None, 'Para Calculator — Data error', str(exc))
        release_instance()
        return 2
    overlay = OverlayWindow(controller)
    window = MainWindow(controller, overlay)
    window.runtime.add_closer(release_instance)
    if channel is not None:
        channel.set_window(window)
    marker = MarkCoordinator(controller, overlay, window)
    if args.smoke_test:
        controller.update_spike(enabled=False)
    spike_monitor = SpikeMonitor(controller,window)
    controller.spike_monitor = spike_monitor
    if args.smoke_test is None:
        from core.game_settings_sync import GameSettingsSync
        game_settings_sync = GameSettingsSync(controller, parent=window)
        controller.game_settings_monitor = game_settings_sync
        window.runtime.add_closer(game_settings_sync.close)
        from core.minimap_setup import MinimapSetup
        minimap_setup = MinimapSetup(controller, overlay, drawer=window.in_game_drawer, parent=window)
        controller.minimap_setup = minimap_setup
    controller.error.connect(lambda text: logging.error('%s', text))
    native = None
    startup_ok = False
    try:
        native = NativeInput()
        controller.native = native
        native.relative_delta.connect(controller.handle_delta)
        native.action.connect(controller.handle_action)
        native.mouse_button.connect(controller.handle_mouse_button)
        native.error.connect(controller.error)
        # A bounded smoke run must not compete with an already running app's
        # shortcuts or observe throw clicks. Native hotkey dispatch has its own test.
        smoke_bindings = {action: '' for action in controller.config['hotkeys']}
        native.start(smoke_bindings if args.smoke_test else controller.config['hotkeys'])
        startup_ok = native.registered
        controller.changed.emit()
    except NativeInputError as exc:
        controller.error.emit(str(exc))
        window.play_button.setEnabled(False)
    window.show()

    exit_status = [0 if startup_ok else 3]

    def cleanup():
        window.runtime.cleanup()

    app.aboutToQuit.connect(cleanup)

    def capture():
        try:
            directory = args.screenshots.resolve()
            directory.mkdir(parents=True, exist_ok=True)
            for index, name in enumerate(('survey', 'alignment', 'spike', 'appearance')):
                window.pages.setCurrentIndex(index)
                window.nav_group.button(index).setChecked(True)
                app.processEvents()
                if not window.grab().save(str(directory / f'{name}.png')):
                    raise OSError(f'Could not save {name}.png')
            window.pages.setCurrentIndex(0)
            window.nav_group.button(0).setChecked(True)
            app.processEvents()
            if not overlay.grab().save(str(directory / 'overlay.png')):
                raise OSError('Could not save overlay.png')
            logging.info('Previews saved to %s', directory)
        except Exception as exc:
            exit_status[0] = 4
            logging.exception('Screenshot capture failed: %s', exc)

    def finish_smoke():
        try:
            if not native or not native.registered:
                raise RuntimeError('Raw Input registration unavailable')
            if not overlay.isVisible():
                raise RuntimeError('Overlay did not remain visible')
            styles = overlay.api.overlay_style(int(overlay.winId()))
            required = 0x80000 | 0x20 | 0x8 | 0x08000000
            if styles & required != required:
                raise RuntimeError('Overlay native style verification failed')
            report = {'raw_input_registered': native.registered,
                      'keyboard_hotkeys_registered': len(native.registry.actions),
                      'overlay_visible': overlay.isVisible(), 'overlay_extended_style': hex(styles),
                      'monitor': overlay.screen().name(),
                      'device_pixel_ratio': overlay.devicePixelRatioF(),
                      'physical_size': list(overlay.physical_size),
                      'predicted_distance_px': controller.distance,
                      'measured_samples': len(controller.model.data['samples']),
                      'profile_name': controller.profile_name,
                      'profile_count': len(controller.catalog['profiles']),
                      'sample_target': controller.sample_target,
                      'model_ready': controller.model.ready, 'gameplay_verified': False}
            print(json.dumps(report, indent=2), flush=True)
        except Exception as exc:
            exit_status[0] = 3
            logging.error('Smoke test failed: %s', exc)
        finally:
            cleanup()
            window._closing = True
            window.close()
            app.quit()

    if args.smoke_test is not None:
        # Preview flags are transient; do not write them into the user's config.
        controller.update_config(calibration_mode=True)
        controller.calibrate(20)
        if startup_ok:
            controller.set_running(True)
        if args.screenshots:
            QTimer.singleShot(400, capture)
        QTimer.singleShot(args.smoke_test * 1000, finish_smoke)
    result = app.exec()
    cleanup()
    release_instance()
    return exit_status[0] or result


if __name__ == '__main__':
    raise SystemExit(main())
