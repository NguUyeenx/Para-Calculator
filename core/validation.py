"""Shared validation at file and UI boundaries."""

import math
from numbers import Real


def number(value, name: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f'{name} must be a number')
    value = float(value)
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError(f'{name} must be finite and between {minimum:g} and {maximum:g}')
    return value
