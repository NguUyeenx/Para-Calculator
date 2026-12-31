"""Validated natural cubic splines with atomic profile updates."""

from copy import deepcopy

import numpy as np
from scipy.interpolate import CubicSpline

from core.defaults import PROFILE_INFO
from core.validation import number


def validate_points(points) -> list[list[float]]:
    if not isinstance(points, (list, tuple)) or len(points) < 3:
        raise ValueError('A trajectory needs at least three points spanning -90° to +90°')
    clean = []
    for index, pair in enumerate(points):
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError(f'Point {index + 1} must contain an angle and a distance')
        clean.append([number(pair[0], 'Angle', -90, 90),
                      number(pair[1], 'Distance', 0, 10000)])
    clean.sort(key=lambda pair: pair[0])
    if any(a[0] == b[0] for a, b in zip(clean, clean[1:])):
        raise ValueError('Each angle must be unique')
    if clean[0][0] != -90 or clean[-1][0] != 90:
        raise ValueError('Include endpoint angles -90° and +90°')
    return clean


class TrajectoryEngine:
    def __init__(self, data: dict):
        if not isinstance(data, dict) or data.get('schema_version') != 1:
            raise ValueError('Unsupported trajectories schema_version (expected 1)')
        profiles = data.get('profiles')
        if not isinstance(profiles, dict) or set(profiles) != set(PROFILE_INFO):
            raise ValueError('The trajectories file must contain all seven supported profiles')
        self.data = deepcopy(data)
        self._splines = {}
        for key, profile in self.data['profiles'].items():
            if not isinstance(profile, dict):
                raise ValueError(f'Invalid profile: {key}')
            if not isinstance(profile.get('name'), str) or not profile['name'].strip():
                raise ValueError(f'Missing profile name: {key}')
            if not isinstance(profile.get('source'), str):
                raise ValueError(f'Missing data source: {key}')
            if not isinstance(profile.get('abilities'), list) or not all(
                    isinstance(a, str) for a in profile['abilities']):
                raise ValueError(f'Invalid abilities list: {key}')
            profile['aoe_radius_m'] = number(profile.get('aoe_radius_m'), 'AoE radius', 0, 100)
            self.update_points(key, profile.get('points'))

    @property
    def profiles(self) -> dict:
        return self.data['profiles']

    def update_points(self, profile: str, points) -> None:
        if profile not in self.profiles:
            raise ValueError(f'Unknown trajectory: {profile}')
        clean = validate_points(points)
        values = np.asarray(clean, dtype=float)
        try:
            with np.errstate(over='raise', divide='raise', invalid='raise'):
                spline = CubicSpline(values[:, 0], values[:, 1], bc_type='natural', extrapolate=False)
                if not np.isfinite(spline.c).all():
                    raise ValueError('Spline coefficients must be finite')
                extrema = spline.derivative().roots(extrapolate=False)
                extrema = extrema[np.isfinite(extrema)]
                checks = np.concatenate((values[:, 0], extrema))
                if not np.isfinite(spline(checks)).all():
                    raise ValueError('Spline evaluations must be finite')
        except (ValueError, FloatingPointError) as exc:
            raise ValueError('Samples are too close for a numerically stable, finite spline') from exc
        self.profiles[profile]['points'] = clean
        self._splines[profile] = spline

    def distance(self, profile: str, pitch: float) -> float:
        pitch = number(pitch, 'Pitch', -1e12, 1e12)
        return max(0.0, float(self._splines[profile](max(-90.0, min(90.0, pitch)))))
