"""Bounded, read-only import of saved VALORANT settings; no live-game claims."""
from dataclasses import dataclass
import math
from pathlib import Path
import re

MAX_BYTES = 1024 * 1024
_PROFILE = re.compile(r'(?:@direct|[A-Za-z0-9_-]{1,120}/Windows(?:Client)?)\Z')
_FLOAT = 'EAresFloatSettingName::'


@dataclass(frozen=True)
class GameSettings:
    sensitivity: float
    minimap_zoom: float
    metadata: tuple = ()


@dataclass(frozen=True)
class GameSettingsRead:
    profiles: tuple[str, ...] = ()
    selected: str = ''
    settings: GameSettings | None = None
    code: str = 'NOT_FOUND'


def _linked(path):
    return path.is_symlink() or path.is_junction()


def _read(path):
    if _linked(path):
        raise ValueError('Linked settings file')
    before = path.stat()
    with path.open('rb') as stream:
        content = stream.read(MAX_BYTES + 1)
    after = path.stat()
    if len(content) > MAX_BYTES or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('Oversized or changing file')
    return content.decode('utf-8-sig')


def _values(text, section_name, wanted):
    section = ''
    result = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith((';', '#')):
            continue
        if line.startswith('[') and line.endswith(']'):
            section = line
        elif section == section_name and '=' in line:
            key, value = (s.strip() for s in line.split('=', 1))
            if key in wanted:
                if key in result:
                    raise ValueError('Duplicate setting')
                result[key] = value
    return result


def _number(raw, low, high):
    value = float(raw)
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError('Invalid numeric setting')
    return value


def read_game_settings(root: Path, selected: str = '') -> GameSettingsRead:
    """Return safe status codes, never private file contents or exception strings."""
    root = Path(root)
    if selected and not _PROFILE.fullmatch(selected):
        return GameSettingsRead(code='INVALID_PROFILE')
    profiles = []
    try:
        if not root.exists():
            return GameSettingsRead(selected=selected, code='PROFILE_MISSING' if selected else 'NOT_FOUND')
        if _linked(root):
            raise ValueError('Linked config root')
        if (root/'RiotUserSettings.ini').is_file():
            profiles.append('@direct')
        else:
            for index, account in enumerate(root.iterdir()):
                if index >= 128:
                    raise ValueError('Too many config entries')
                if not account.is_dir() or _linked(account):
                    continue
                for folder_name in ('Windows', 'WindowsClient'):
                    folder = account / folder_name
                    relative = f'{account.name}/{folder_name}'
                    if (_PROFILE.fullmatch(relative) and folder.is_dir() and not _linked(folder)
                            and (folder / 'RiotUserSettings.ini').is_file()):
                        profiles.append(relative)
    except (OSError, ValueError):
        return GameSettingsRead(code='INVALID')
    profiles = tuple(sorted(profiles))
    if selected and selected not in profiles:
        return GameSettingsRead(profiles, selected, code='PROFILE_MISSING')
    if not selected:
        if len(profiles) != 1:
            return GameSettingsRead(profiles, code='SELECT_PROFILE' if profiles else 'NOT_FOUND')
        selected = profiles[0]
    folder = root if selected == '@direct' else root / selected
    try:
        text = _read(folder / 'RiotUserSettings.ini')
        values = _values(text, '[Settings]', {_FLOAT+'MouseSensitivity', _FLOAT+'MinimapZoom'})
        sensitivity = _number(values[_FLOAT+'MouseSensitivity'], .001, 100)
        zoom = _number(values[_FLOAT+'MinimapZoom'], .1, 5)
    except (OSError, ValueError, KeyError, UnicodeError):
        return GameSettingsRead(profiles, selected, code='INVALID')
    metadata = []
    try:
        size = _values(text, '[Settings]', {_FLOAT+'MinimapSize'})
        if size:
            metadata.append(('minimap_size', _number(size[_FLOAT+'MinimapSize'], .1, 5)))
    except (ValueError, KeyError):
        pass
    try:
        display_file = folder/'GameUserSettings.ini'
        if not display_file.exists() and folder != root:
            sibling = folder.parent / ('WindowsClient' if folder.name == 'Windows' else 'Windows')
            if not _linked(sibling):
                display_file = sibling/'GameUserSettings.ini'
        display = _values(_read(display_file),
                          '[/Script/ShooterGame.ShooterGameUserSettings]',
                          {'ResolutionSizeX', 'ResolutionSizeY', 'FullscreenMode'})
        for field, name, low, high in (('ResolutionSizeX','width',320,16384),
                                      ('ResolutionSizeY','height',200,16384),
                                      ('FullscreenMode','fullscreen_mode',0,2)):
            if field in display:
                value = _number(display[field],low,high)
                if value.is_integer():
                    metadata.append((name,int(value)))
    except (OSError, ValueError, UnicodeError):
        pass
    return GameSettingsRead(profiles, selected, GameSettings(sensitivity, zoom, tuple(metadata)), 'OK')
