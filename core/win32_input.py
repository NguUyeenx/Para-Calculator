"""Raw Input and RegisterHotKey on Qt's GUI thread; no game process access."""

import ctypes
from ctypes import wintypes
import os
import sys

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QWidget

from core.bindings import validate_bindings
from core.input_service import InputService

UINT = ctypes.c_uint32
USHORT = ctypes.c_uint16
LONG = ctypes.c_int32
HANDLE = ctypes.c_void_p
WPARAM = ctypes.c_size_t
WM_INPUT = 0x00FF
WM_HOTKEY = 0x0312
RID_INPUT = 0x10000003
RIDEV_INPUTSINK = 0x00000100
RIDEV_REMOVE = 0x00000001
MOUSE_MOVE_ABSOLUTE = 0x0001
MOD_NOREPEAT = 0x4000
CURSOR_SHOWING = 0x00000001


class CURSORINFO(ctypes.Structure):
    _fields_ = [('cbSize', UINT), ('flags', UINT),
                ('hCursor', HANDLE), ('ptScreenPos', wintypes.POINT)]


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [('usUsagePage', USHORT), ('usUsage', USHORT),
                ('dwFlags', UINT), ('hwndTarget', HANDLE)]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [('dwType', UINT), ('dwSize', UINT),
                ('hDevice', HANDLE), ('wParam', WPARAM)]


class _MouseButtons(ctypes.Structure):
    _fields_ = [('usButtonFlags', USHORT), ('usButtonData', USHORT)]


class _ButtonsUnion(ctypes.Union):
    _anonymous_ = ('buttons',)
    _fields_ = [('ulButtons', UINT), ('buttons', _MouseButtons)]


class RAWMOUSE(ctypes.Structure):
    _anonymous_ = ('button_union',)
    _fields_ = [('usFlags', USHORT), ('button_union', _ButtonsUnion),
                ('ulRawButtons', UINT), ('lLastX', LONG), ('lLastY', LONG),
                ('ulExtraInformation', UINT)]


class _RawUnion(ctypes.Union):
    _fields_ = [('mouse', RAWMOUSE), ('keyboard', ctypes.c_byte * 16)]


class RAWINPUT(ctypes.Structure):
    _fields_ = [('header', RAWINPUTHEADER), ('data', _RawUnion)]


class NativeInputError(RuntimeError):
    pass


class Win32API:
    def __init__(self):
        if sys.platform != 'win32':
            raise NativeInputError('Raw Input and overlay require Windows 10 or newer')
        self.user32 = ctypes.WinDLL('user32', use_last_error=True)
        self.user32.RegisterRawInputDevices.argtypes = [ctypes.POINTER(RAWINPUTDEVICE), UINT, UINT]
        self.user32.RegisterRawInputDevices.restype = wintypes.BOOL
        self.user32.GetRawInputData.argtypes = [HANDLE, UINT, HANDLE, ctypes.POINTER(UINT), UINT]
        self.user32.GetRawInputData.restype = UINT
        self.user32.RegisterHotKey.argtypes = [HANDLE, ctypes.c_int, UINT, UINT]
        self.user32.RegisterHotKey.restype = wintypes.BOOL
        self.user32.UnregisterHotKey.argtypes = [HANDLE, ctypes.c_int]
        self.user32.UnregisterHotKey.restype = wintypes.BOOL
        self.user32.GetForegroundWindow.argtypes = []
        self.user32.GetForegroundWindow.restype = HANDLE
        self.user32.GetWindowThreadProcessId.argtypes = [HANDLE, ctypes.POINTER(UINT)]
        self.user32.GetWindowThreadProcessId.restype = UINT
        self._get_style = getattr(self.user32, 'GetWindowLongPtrW' if ctypes.sizeof(HANDLE) == 8 else 'GetWindowLongW')
        self._set_style = getattr(self.user32, 'SetWindowLongPtrW' if ctypes.sizeof(HANDLE) == 8 else 'SetWindowLongW')
        self._get_style.argtypes = [HANDLE, ctypes.c_int]
        self._get_style.restype = ctypes.c_ssize_t
        self._set_style.argtypes = [HANDLE, ctypes.c_int, ctypes.c_ssize_t]
        self._set_style.restype = ctypes.c_ssize_t
        self.user32.SetWindowPos.argtypes = [HANDLE, HANDLE, ctypes.c_int, ctypes.c_int,
                                           ctypes.c_int, ctypes.c_int, UINT]
        self.user32.SetWindowPos.restype = wintypes.BOOL
        self.user32.GetCursorInfo.argtypes = [ctypes.POINTER(CURSORINFO)]
        self.user32.GetCursorInfo.restype = wintypes.BOOL

    @staticmethod
    def _error(operation):
        code = ctypes.get_last_error()
        if code == 1409:
            return NativeInputError(f'{operation}: Phím tắt đã bị phần mềm khác chiếm giữ (Win32 1409: ERROR_HOTKEY_ALREADY_REGISTERED)')
        return NativeInputError(f'{operation}: {ctypes.FormatError(code).strip()} (Win32 {code})')

    def register_mouse(self, hwnd, remove=False):
        device = RAWINPUTDEVICE(1, 2, RIDEV_REMOVE if remove else RIDEV_INPUTSINK,
                                None if remove else hwnd)
        if not self.user32.RegisterRawInputDevices(ctypes.byref(device), 1, ctypes.sizeof(device)):
            raise self._error('Unregister Raw Input' if remove else 'Register Raw Input')

    def register_hotkey(self, hwnd, identifier, modifiers, key):
        if not self.user32.RegisterHotKey(hwnd, identifier, modifiers | MOD_NOREPEAT, key):
            raise self._error('Register hotkey (possibly already in use)')

    def unregister_hotkey(self, hwnd, identifier):
        self.user32.UnregisterHotKey(hwnd, identifier)

    def foreground_is_ours(self) -> bool:
        foreground = self.user32.GetForegroundWindow()
        process_id = UINT()
        self.user32.GetWindowThreadProcessId(foreground, ctypes.byref(process_id))
        return process_id.value == os.getpid()

    def cursor_is_showing(self) -> bool:
        info = CURSORINFO(cbSize=ctypes.sizeof(CURSORINFO))
        if not self.user32.GetCursorInfo(ctypes.byref(info)):
            return False
        return bool(info.flags & CURSOR_SHOWING)

    def read_mouse(self, handle) -> RAWINPUT | None:
        size = UINT()
        header_size = ctypes.sizeof(RAWINPUTHEADER)
        if self.user32.GetRawInputData(handle, RID_INPUT, None, ctypes.byref(size), header_size) == 0xFFFFFFFF:
            raise self._error('Read Raw Input size')
        if not header_size <= size.value <= 65536:
            return None
        buffer = ctypes.create_string_buffer(size.value)
        copied = self.user32.GetRawInputData(handle, RID_INPUT, buffer, ctypes.byref(size), header_size)
        if copied == 0xFFFFFFFF:
            raise self._error('Read Raw Input packet')
        if copied < ctypes.sizeof(RAWINPUT):
            return None
        packet = RAWINPUT.from_buffer_copy(buffer)
        return packet if packet.header.dwType == 0 else None

    def overlay_style(self, hwnd) -> int:
        return self._get_style(hwnd, -20)

    def set_overlay_styles(self, hwnd):
        # LAYERED | TRANSPARENT | TOPMOST | NOACTIVATE | TOOLWINDOW
        style = self.overlay_style(hwnd) | 0x80000 | 0x20 | 0x8 | 0x08000000 | 0x80
        ctypes.set_last_error(0)
        previous = self._set_style(hwnd, -20, style)
        if not previous and ctypes.get_last_error():
            raise self._error('Set overlay styles')
        # HWND_TOPMOST; no move/size/activate, refresh non-client style cache.
        if not self.user32.SetWindowPos(hwnd, HANDLE(-1), 0, 0, 0, 0, 0x0033):
            raise self._error('Set overlay topmost')


class HotkeyRegistry:
    ID_BASE = 0x4F00

    def __init__(self, hwnd: int, api=None):
        self.hwnd = hwnd
        self.api = api or Win32API()
        self.bindings = {}
        self.actions = {}
        self._registered = []
        self.failed_hotkeys = {}

    def _format_warning(self, failed: dict) -> str:
        details = [f"'{key_text}' ({action})" for action, (key_text, _) in failed.items()]
        return f"Phím tắt {', '.join(details)} không thể đăng ký do bị ứng dụng khác chiếm giữ (in use). Các phím còn lại vẫn hoạt động bình thường."

    @property
    def warning_message(self) -> str | None:
        if not self.failed_hotkeys:
            return None
        return self._format_warning(self.failed_hotkeys)

    def _install(self, parsed, raw_bindings=None, allow_partial=False):
        actions = {}
        failed = {}
        for index, (action, binding) in enumerate(parsed.items()):
            if binding is None or binding.mouse_flag:
                continue
            identifier = self.ID_BASE + index
            try:
                self.api.register_hotkey(self.hwnd, identifier, binding.modifiers, binding.virtual_key)
                self._registered.append(identifier)
                actions[identifier] = action
            except NativeInputError as exc:
                key_text = (raw_bindings.get(action) if raw_bindings else None) or str(binding)
                failed[action] = (key_text, str(exc))
                if not allow_partial:
                    self._unregister()
                    raise

        self.failed_hotkeys = failed
        self.actions = actions

        if failed:
            num_requested = sum(1 for b in parsed.values() if b and not b.mouse_flag)
            if num_requested > 0 and len(actions) == 0:
                self._unregister()
                details = [f"'{k}' ({a})" for a, (k, _) in failed.items()]
                raise NativeInputError(
                    f"Không thể đăng ký bất kỳ phím tắt nào do bị xung đột: {', '.join(details)}"
                )
            raise NativeInputError(self._format_warning(failed))

    def _unregister(self):
        for identifier in self._registered:
            try:
                self.api.unregister_hotkey(self.hwnd, identifier)
            except Exception:
                pass
        self._registered.clear()
        self.actions.clear()
        self.failed_hotkeys.clear()

    def replace(self, bindings):
        parsed = validate_bindings(bindings)
        previous = self.bindings
        self._unregister()
        try:
            self._install(parsed, raw_bindings=bindings, allow_partial=not bool(previous))
        except NativeInputError as exc:
            if previous:
                self._unregister()
                try:
                    self._install(previous, allow_partial=True)
                except NativeInputError:
                    pass
                self.bindings = previous
            else:
                self.bindings = parsed
            raise exc
        self.bindings = parsed


    def close(self):
        self._unregister()
        self.bindings = {}


class NativeInput(QWidget):
    relative_delta = pyqtSignal(int)
    action = pyqtSignal(str)
    mouse_button = pyqtSignal(int, bool)
    error = pyqtSignal(str)

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        self.registered = False
        self._input_error_reported = False
        self.api = Win32API()
        self.registry = HotkeyRegistry(int(self.winId()), self.api)
        self.binding_service = InputService(self.registry)

    def start(self, bindings):
        if not self.registered:
            self.api.register_mouse(int(self.winId()))
            self.registered = True
        return self.replace_bindings(bindings)


    def replace_bindings(self, bindings):
        report = self.binding_service.apply(bindings)
        if report.message:
            self.error.emit(report.message)
        return report


    def process_packet(self, packet: RAWINPUT, foreground_is_ours: bool, cursor_showing: bool = False):
        if packet.header.dwType != 0 or foreground_is_ours:
            return
        mouse = packet.data.mouse
        if not cursor_showing and not mouse.usFlags & MOUSE_MOVE_ABSOLUTE and mouse.lLastY:
            self.relative_delta.emit(mouse.lLastY)
        if mouse.usButtonFlags & 0x0001:
            self.mouse_button.emit(1, True)
        if mouse.usButtonFlags & 0x0002:
            self.mouse_button.emit(1, False)
        if mouse.usButtonFlags & 0x0004:
            self.mouse_button.emit(2, True)
        if mouse.usButtonFlags & 0x0008:
            self.mouse_button.emit(2, False)
        for action, binding in self.registry.bindings.items():
            if binding and binding.mouse_flag and mouse.usButtonFlags & binding.mouse_flag:
                self.action.emit(action)

    def nativeEvent(self, event_type, message):
        msg = wintypes.MSG.from_address(int(message))
        try:
            if msg.message == WM_INPUT and self.registered:
                packet = self.api.read_mouse(msg.lParam)
                if packet is not None:
                    self.process_packet(
                        packet,
                        self.api.foreground_is_ours(),
                        self.api.cursor_is_showing(),
                    )
            elif msg.message == WM_HOTKEY:
                action = self.registry.actions.get(int(msg.wParam))
                if action:
                    self.action.emit(action)
                    return True, 0
        except Exception as exc:
            # Exceptions must not escape the Qt native callback boundary.
            if not self._input_error_reported:
                self._input_error_reported = True
                self.error.emit(f'Native input error: {exc}')
        # Qt must forward WM_INPUT to DefWindowProc for foreground cleanup.
        # Returning unhandled lets Qt dispatch normally. Calling QWidget's
        # wrapped nativeEvent here crashes PyQt6 6.11 on HWND creation.
        return False, 0

    def closeEvent(self, event):
        self.registry.close()
        if self.registered:
            try:
                self.api.register_mouse(None, remove=True)
            except NativeInputError as exc:
                self.error.emit(str(exc))
            self.registered = False
        super().closeEvent(event)
