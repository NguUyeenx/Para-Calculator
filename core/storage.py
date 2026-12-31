"""Validated JSON with atomic per-file writes. Never overwrite corrupt inputs."""

from copy import deepcopy
from dataclasses import dataclass
import json
import os
from pathlib import Path
import tempfile

from core.defaults import (MAP_NAMES, PROFILE_INFO, DEFAULT_BINDINGS,
                           default_config, default_maps, default_trajectories)
from core.trajectory_engine import TrajectoryEngine
from core.validation import number


class DataError(ValueError):
    """A named data file could not be read or validated."""


@dataclass
class DataBundle:
    config: dict
    maps: dict
    trajectories: dict


def validate_config(data: dict) -> dict:
    if not isinstance(data, dict):
        raise ValueError('Configuration must be a JSON object')
    result = default_config()
    result.update(deepcopy(data))
    if type(result['schema_version']) is not int or result['schema_version'] != 1:
        raise ValueError('Unsupported config schema_version (expected 1)')
    for field, minimum, maximum in (
            ('sensitivity', .001, 100), ('center_x', 0, 100000),
            ('center_y', 0, 100000), ('circle_radius', 1, 5000),
            ('base_px_per_meter', .001, 10000)):
        result[field] = number(result[field], field, minimum, maximum)
    if result['active_map'] not in MAP_NAMES:
        raise ValueError('Unknown active map')
    if result['active_trajectory'] not in PROFILE_INFO:
        raise ValueError('Unknown active trajectory')
    if not isinstance(result['monitor_name'], str):
        raise ValueError('Monitor name must be a string')
    if type(result['calibration_mode']) is not bool:
        raise ValueError('Calibration mode must be true or false')
    bindings = result['hotkeys']
    if not isinstance(bindings, dict) or set(bindings) != set(DEFAULT_BINDINGS):
        raise ValueError('Hotkeys must define each of the six supported actions')
    if not all(isinstance(value, str) for value in bindings.values()):
        raise ValueError('Hotkey bindings must be strings')
    # The parser is Qt-free; importing here avoids a Win32 dependency for math.
    from core.bindings import validate_bindings
    validate_bindings(bindings)
    return result


def validate_maps(data: dict) -> dict:
    if not isinstance(data, dict) or type(data.get('schema_version')) is not int or data['schema_version'] != 1:
        raise ValueError('Unsupported maps schema_version (expected 1)')
    if not isinstance(data.get('maps'), dict) or set(data['maps']) != set(MAP_NAMES):
        raise ValueError('The maps file must contain all twelve supported maps')
    result = deepcopy(data)
    for name, entry in result['maps'].items():
        if not isinstance(entry, dict):
            raise ValueError(f'Invalid map entry: {name}')
        entry['scale_factor'] = number(entry.get('scale_factor'), f'{name} scale', .001, 100)
    return result


class JsonStore:
    def __init__(self, directory: Path | str):
        self.directory = Path(directory).resolve()

    def _read(self, name, factory, validator):
        path = self.directory / name
        try:
            data = json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else factory()
            return validator(data)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise DataError(f'{path.name}: {exc}. Existing file was preserved.') from exc

    def load(self) -> DataBundle:
        config = self._read('config.json', default_config, validate_config)
        maps = self._read('maps.json', default_maps, validate_maps)
        trajectories = self._read('trajectories.json', default_trajectories,
                                  lambda value: TrajectoryEngine(value).data)
        bundle = DataBundle(config, maps, trajectories)
        # Validate the entire bundle before creating any missing files.
        for name, data in (('config.json', config), ('maps.json', maps),
                           ('trajectories.json', trajectories)):
            if not (self.directory / name).exists():
                self._write(name, data)
        return bundle

    def _write(self, name: str, data: dict):
        self.directory.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                    dir=self.directory, prefix=name + '.', suffix='.tmp', delete=False) as handle:
                temporary = Path(handle.name)
                json.dump(data, handle, indent=2, ensure_ascii=False, allow_nan=False)
                handle.write('\n')
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.directory / name)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def save_config(self, data: dict):
        self._write('config.json', validate_config(data))

    def save_maps(self, data: dict):
        self._write('maps.json', validate_maps(data))

    def save_trajectories(self, data: dict):
        self._write('trajectories.json', TrajectoryEngine(data).data)
