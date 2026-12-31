"""Relative mouse integration, independent of Qt and Windows."""

from core.validation import number


class PitchTracker:
    DEGREES_PER_COUNT = 0.07

    def __init__(self, sensitivity: float = 0.350, min_pitch: float = -90.0, max_pitch: float = 90.0):
        self.sensitivity = sensitivity
        self._min_pitch = float(min_pitch)
        self._max_pitch = float(max_pitch)
        self._pitch = 0.0

    def set_bounds(self, min_pitch: float, max_pitch: float) -> None:
        self._min_pitch = float(min_pitch)
        self._max_pitch = float(max_pitch)
        self._pitch = max(self._min_pitch, min(self._max_pitch, self._pitch))

    @property
    def sensitivity(self) -> float:
        return self._sensitivity

    @sensitivity.setter
    def sensitivity(self, value: float):
        self._sensitivity = number(value, 'Sensitivity', 0.001, 100)

    @property
    def pitch(self) -> float:
        return self._pitch

    def apply_delta(self, dy: int) -> float:
        dy = number(dy, 'Mouse delta', -(2 ** 31), 2 ** 31 - 1)
        return self.calibrate(self.pitch - dy * self.sensitivity * self.DEGREES_PER_COUNT)

    def calibrate(self, degrees: float) -> float:
        degrees = number(degrees, 'Pitch', -1e12, 1e12)
        self._pitch = max(self._min_pitch, min(self._max_pitch, degrees))
        return self._pitch
