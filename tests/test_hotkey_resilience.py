"""Tests for hotkey registration resilience against collision/in-use errors."""

from unittest.mock import MagicMock
import pytest

from core.bindings import parse_binding, validate_bindings
from core.survey_defaults import SURVEY_BINDINGS
from core.win32_input import HotkeyRegistry, NativeInputError, NativeInput


class FakeWin32API:
    def __init__(self, failing_keys=None):
        self.failing_keys = set(failing_keys or [])
        self.registered = []
        self.unregistered = []

    def register_hotkey(self, hwnd, identifier, modifiers, key):
        if key in self.failing_keys:
            raise NativeInputError("Register hotkey (possibly already in use): Win32 1409")
        self.registered.append((hwnd, identifier, modifiers, key))
        return True

    def unregister_hotkey(self, hwnd, identifier):
        self.unregistered.append((hwnd, identifier))
        return True


def test_partial_hotkey_registration_preserves_working_keys():
    """When a single hotkey fails on startup, others must remain active (no all-or-nothing wipeout)."""
    alt_f8_vk = parse_binding("Alt+F8").virtual_key
    fake_api = FakeWin32API(failing_keys=[alt_f8_vk])

    registry = HotkeyRegistry(hwnd=1234, api=fake_api)
    bindings = dict(SURVEY_BINDINGS)

    with pytest.raises(NativeInputError) as exc_info:
        registry.replace(bindings)

    # toggle_overlay failed, but other keyboard actions must be registered
    assert "toggle_overlay" in registry.failed_hotkeys
    assert len(registry.actions) > 0
    assert "quick_menu" in registry.actions.values()
    assert "toggle_calibration" in registry.actions.values()

    # Verify that the successful keys were NOT unregistered
    assert len(fake_api.registered) > 0
    # Alt+F8 should not be in registered
    assert not any(key == alt_f8_vk for _, _, _, key in fake_api.registered)


def test_failed_hotkey_informative_warning():
    """Verify warning message indicates exactly which key failed and that others work."""
    alt_m_vk = parse_binding("Alt+M").virtual_key
    fake_api = FakeWin32API(failing_keys=[alt_m_vk])

    registry = HotkeyRegistry(hwnd=1234, api=fake_api)
    bindings = dict(SURVEY_BINDINGS)

    with pytest.raises(NativeInputError) as exc_info:
        registry.replace(bindings)

    assert "quick_menu" in registry.failed_hotkeys
    msg = str(exc_info.value)
    assert "Alt+M" in msg
    assert "các phím còn lại vẫn hoạt động" in msg.lower()


def test_all_hotkeys_failing_raises_error():
    """When all keyboard hotkeys fail, replace() must raise NativeInputError with fatal message."""
    all_keys = [b.virtual_key for b in validate_bindings(SURVEY_BINDINGS).values() if b and not b.mouse_flag]
    fake_api = FakeWin32API(failing_keys=all_keys)

    registry = HotkeyRegistry(hwnd=1234, api=fake_api)
    bindings = dict(SURVEY_BINDINGS)

    with pytest.raises(NativeInputError) as exc_info:
        registry.replace(bindings)

    assert "Không thể đăng ký bất kỳ phím tắt nào" in str(exc_info.value)
    assert len(registry.actions) == 0


def test_unregister_cleans_only_registered_keys():
    """_unregister must only call unregister_hotkey for actually registered identifiers."""
    alt_f8_vk = parse_binding("Alt+F8").virtual_key
    fake_api = FakeWin32API(failing_keys=[alt_f8_vk])

    registry = HotkeyRegistry(hwnd=1234, api=fake_api)
    bindings = dict(SURVEY_BINDINGS)
    try:
        registry.replace(bindings)
    except NativeInputError:
        pass

    reg_count = len(registry._registered)
    assert reg_count > 0

    fake_api.unregistered.clear()
    registry.close()
    assert len(fake_api.unregistered) == reg_count
