from core.survey_defaults import SURVEY_BINDINGS
from core.bindings import parse_binding


def test_failed_live_edit_reports_previous_active_keys(survey_controller):
    from core.input_service import InputService
    from core.win32_input import HotkeyRegistry, NativeInputError
    class Api:
        bad = set()
        def register_hotkey(self, hwnd, identifier, modifiers, key):
            if key in self.bad:
                raise NativeInputError('in use')
        def unregister_hotkey(self, *args):
            pass
    api = Api()
    service = InputService(HotkeyRegistry(1, api))
    original = dict(SURVEY_BINDINGS)
    assert service.apply(original).applied
    changed = {**original, 'toggle_overlay': 'Alt+F12'}
    api.bad = {parse_binding('Alt+F12').virtual_key}
    result = service.apply(changed)
    assert not result.applied
    assert result.active['toggle_overlay'] == 'Alt+F8'
    assert 'toggle_overlay' in result.failures
    class Native:
        def replace_bindings(self, bindings):
            return result
    survey_controller.native = Native()
    before = dict(survey_controller.config['hotkeys'])
    import pytest
    with pytest.raises(ValueError):
        survey_controller.apply_bindings(changed)
    assert survey_controller.config['hotkeys'] == before


def test_partial_restore_reports_only_remaining_active_bindings():
    from core.input_service import InputService
    from core.win32_input import HotkeyRegistry, NativeInputError
    class Api:
        bad = set()
        def register_hotkey(self, hwnd, identifier, modifiers, key):
            if key in self.bad: raise NativeInputError('in use')
        def unregister_hotkey(self, *args): pass
    api = Api()
    service = InputService(HotkeyRegistry(1, api))
    initial = dict(SURVEY_BINDINGS)
    service.apply(initial)
    api.bad = {parse_binding(k).virtual_key for k in ['Alt+F8','Alt+F12']}
    result = service.apply({**initial, 'toggle_overlay': 'Alt+F12'})
    assert not result.applied and result.active['toggle_overlay'] == ''
    assert result.active['quick_menu'] == 'Alt+M'
