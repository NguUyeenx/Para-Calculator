import ctypes
import sys

import pytest


def test_binding_aliases_duplicates_and_mouse_buttons():
    from core.bindings import parse_binding, validate_bindings
    from core.defaults import DEFAULT_BINDINGS
    assert parse_binding('Ctrl+Alt+F8') == parse_binding('alt+control+f8')
    assert parse_binding('Mouse4').mouse_flag == 0x40
    assert parse_binding('') is None
    bindings = dict(DEFAULT_BINDINGS)
    bindings['calibrate_zero'] = 'Alt+2'
    with pytest.raises(ValueError, match='Duplicate'):
        validate_bindings(bindings)
    with pytest.raises(ValueError):
        parse_binding('Alt+Alt+1')


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows ABI')
def test_raw_input_layout_is_pointer_safe():
    from core.win32_input import RAWINPUTHEADER, RAWMOUSE, RAWINPUTDEVICE, RAWINPUT
    assert ctypes.sizeof(RAWMOUSE) == 24
    assert RAWMOUSE.lLastY.offset == 16
    assert ctypes.sizeof(RAWINPUTHEADER) == (24 if ctypes.sizeof(ctypes.c_void_p) == 8 else 16)
    assert ctypes.sizeof(RAWINPUTDEVICE) == (16 if ctypes.sizeof(ctypes.c_void_p) == 8 else 12)
    assert RAWINPUT.data.offset == ctypes.sizeof(RAWINPUTHEADER)


def test_hotkey_conflict_rolls_back_previous_bindings():
    from core.win32_input import HotkeyRegistry, NativeInputError
    from core.defaults import DEFAULT_BINDINGS

    class Api:
        def __init__(self):
            self.registered = {}

        def register_hotkey(self, hwnd, identifier, modifiers, key):
            if key == ord('9'):
                raise NativeInputError('Hotkey already in use')
            self.registered[identifier] = (modifiers, key)

        def unregister_hotkey(self, hwnd, identifier):
            self.registered.pop(identifier, None)

    api = Api()
    registry = HotkeyRegistry(123, api)
    registry.replace(DEFAULT_BINDINGS)
    before = dict(api.registered)
    changed = dict(DEFAULT_BINDINGS)
    changed['calibrate_up'] = 'Alt+9'
    with pytest.raises(NativeInputError, match='in use'):
        registry.replace(changed)
    assert api.registered == before
    registry.close()
    assert not api.registered


def test_raw_packet_ignores_absolute_and_handles_mouse_binding(qt_app):
    from core.win32_input import NativeInput, RAWINPUT
    from core.defaults import DEFAULT_BINDINGS
    native = NativeInput()
    # Packet processing must not compete with the user's running app hotkeys.
    native.registry.replace({**{key: '' for key in DEFAULT_BINDINGS}, 'cycle_profile': 'Mouse4'})
    received = []
    actions = []
    native.relative_delta.connect(received.append)
    native.action.connect(actions.append)
    packet = RAWINPUT()
    packet.header.dwType = 0
    packet.data.mouse.lLastY = -50
    native.process_packet(packet, foreground_is_ours=False)
    assert received == [-50]
    packet.data.mouse.usFlags = 1
    native.process_packet(packet, foreground_is_ours=False)
    assert received == [-50]
    packet.data.mouse.usFlags = 0
    native.process_packet(packet, foreground_is_ours=False, cursor_showing=True)
    assert received == [-50]
    packet.data.mouse.usButtonFlags = 0x40
    native.process_packet(packet, foreground_is_ours=True)
    assert received == [-50]
    native.process_packet(packet, foreground_is_ours=False)
    assert actions == ['cycle_profile']
    native.close()


def test_controller_lifecycle_projection_and_persistence(controller):
    controller.handle_delta(-100)
    assert controller.pitch == 0  # stopped
    controller.set_running(True)
    controller.handle_delta(-100)
    assert controller.pitch == pytest.approx(2.45)
    controller.select_map('Bind')
    controller.set_map_scale(1.2)
    controller.cycle_profile()
    assert controller.config['active_trajectory'] == 'heavy_molly'
    controller.handle_action('calibrate_down')
    assert controller.pitch == -90
    controller.update_config(center_x=300, sensitivity=.42)
    controller.save_settings()
    bundle = controller.store.load()
    assert bundle.config['center_x'] == 300
    assert bundle.maps['maps']['Bind']['scale_factor'] == 1.2
    controller.set_running(False)
    assert not controller.running


def test_native_registration_can_start_and_release_on_windows(qt_app):
    from core.win32_input import NativeInput
    from core.defaults import DEFAULT_BINDINGS
    native = NativeInput()
    # No hotkeys claimed here: registration conflicts belong to a separate test.
    native.start({key: '' for key in DEFAULT_BINDINGS})
    assert native.registered
    native.close()
    assert not native.registered


def test_hotkey_message_runs_on_qt_loop_and_registration_is_released(qt_app):
    from core.win32_input import NativeInput, WM_HOTKEY
    from core.defaults import DEFAULT_BINDINGS
    from ctypes import wintypes
    bindings = {key: '' for key in DEFAULT_BINDINGS}
    bindings['calibrate_zero'] = 'Ctrl+Alt+Shift+F24'
    native = NativeInput()
    native.start(bindings)
    assert len(native.registry.actions) == 1
    received = []
    native.action.connect(received.append)
    post = native.api.user32.PostMessageW
    post.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_size_t, ctypes.c_ssize_t]
    post.restype = wintypes.BOOL
    identifier = next(iter(native.registry.actions))
    assert post(int(native.winId()), WM_HOTKEY, identifier, 0)
    qt_app.processEvents()
    assert received == ['calibrate_zero']
    assert native.thread() == qt_app.thread()
    native.close()
    replacement = NativeInput()
    replacement.start(bindings)
    assert len(replacement.registry.actions) == 1
    replacement.close()


def test_raw_left_click_captures_throw_without_suppressing_delta(qt_app):
    from core.win32_input import NativeInput, RAWINPUT
    from core.survey_defaults import SURVEY_BINDINGS
    native = NativeInput()
    native.registry.replace({**{key: '' for key in SURVEY_BINDINGS}, 'capture_throw': 'Mouse1'})
    actions, deltas = [], []
    native.action.connect(actions.append)
    native.relative_delta.connect(deltas.append)
    packet = RAWINPUT()
    packet.data.mouse.usButtonFlags = 1
    packet.data.mouse.lLastY = -7
    native.process_packet(packet, foreground_is_ours=False)
    assert deltas == [-7]
    assert actions == ['capture_throw']
    native.close()
