"""Portable parser for Win32 keyboard hotkeys and Raw Input mouse buttons."""

from dataclasses import dataclass

from core.defaults import DEFAULT_BINDINGS
from core.survey_defaults import SURVEY_BINDINGS, LEGACY_SURVEY_ACTIONS, PRE_BOUNCE_SURVEY_ACTIONS, PRE_ABILITY_SURVEY_ACTIONS, PRE_QUICK_MENU_SURVEY_ACTIONS

MODIFIERS = {'ALT': 0x0001, 'CTRL': 0x0002, 'CONTROL': 0x0002,
             'SHIFT': 0x0004, 'WIN': 0x0008}
NAMED_KEYS = {'SPACE': 0x20, 'HOME': 0x24, 'END': 0x23, 'INSERT': 0x2D,
              'DELETE': 0x2E, 'PAGEUP': 0x21, 'PAGEDOWN': 0x22,
              'UP': 0x26, 'DOWN': 0x28, 'LEFT': 0x25, 'RIGHT': 0x27,
              'PAUSE': 0x13, 'ESC': 0x1B, ']': 0xDD, '[': 0xDB}
MOUSE_FLAGS = {'MOUSE1': 0x0001, 'MOUSE2': 0x0004, 'MIDDLE': 0x0010,
               'MOUSE4': 0x0040, 'MOUSE5': 0x0100}


@dataclass(frozen=True)
class Binding:
    modifiers: int = 0
    virtual_key: int = 0
    mouse_flag: int = 0


def parse_binding(text: str) -> Binding | None:
    if not isinstance(text, str):
        raise ValueError('Binding must be text')
    text = text.strip().upper()
    if not text:
        return None
    if text in MOUSE_FLAGS:
        return Binding(mouse_flag=MOUSE_FLAGS[text])
    parts = [part.strip() for part in text.split('+')]
    modifiers = 0
    for part in parts[:-1]:
        if part not in MODIFIERS or modifiers & MODIFIERS[part]:
            raise ValueError(f'Invalid or repeated modifier: {part}')
        modifiers |= MODIFIERS[part]
    key = parts[-1]
    if len(key) == 1 and key.isascii() and key.isalnum():
        vk = ord(key)
    elif key.startswith('F') and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x70 + int(key[1:]) - 1
    elif key in NAMED_KEYS:
        vk = NAMED_KEYS[key]
    else:
        raise ValueError(f'Unsupported key: {key or "(empty)"}')
    return Binding(modifiers, vk)


def validate_bindings(bindings: dict) -> dict[str, Binding | None]:
    if not isinstance(bindings, dict) or set(bindings) not in (
            set(DEFAULT_BINDINGS), set(SURVEY_BINDINGS), LEGACY_SURVEY_ACTIONS, PRE_BOUNCE_SURVEY_ACTIONS, PRE_ABILITY_SURVEY_ACTIONS, PRE_QUICK_MENU_SURVEY_ACTIONS):
        raise ValueError('Bindings must contain all supported actions')
    parsed = {action: parse_binding(text) for action, text in bindings.items()}
    seen = set()
    for action, binding in parsed.items():
        if binding is not None:
            if binding in seen:
                raise ValueError(f'Duplicate hotkey for {action}')
            seen.add(binding)
    return parsed
