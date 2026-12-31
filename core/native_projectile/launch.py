"""Source-derived mathematical helper for the conditional Molotov plane model.

Promoted from reference_launch_math.py; native transcendental bitwise agreement is not claimed.
"""
from dataclasses import dataclass
import math
import struct

REFERENCE_ONLY = False
BIT_EXACT_NATIVE = False
SOURCE_EXE_SHA256 = '147763350504d241ee20b77607d04bc85cebfedb1d8bc2f32473ca93bf8fe92f'


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def dot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2],
            a[0]*b[1]-a[1]*b[0])


def normalize(vector):
    square = dot(vector, vector)
    if square == 1.0:
        return vector
    if square < f32(1e-8):
        return (0.0, 0.0, 0.0)
    inverse = 1.0/math.sqrt(square)
    return tuple(x*inverse for x in vector)


def near_zero(vector):
    return all(abs(x) <= f32(1e-4) for x in vector)


def rotate_toward_up(vector, degrees):
    """Reference of 0x147964a20 -> 0x147964b10 -> 0x1419ad7d0."""
    length = f32(math.sqrt(dot(vector, vector)))
    inverse = f32(1.0/length) if length > f32(1e-8) else 0.0
    unit = tuple(x*inverse for x in vector)
    if near_zero(unit):
        return (0.0, 0.0, 0.0)
    threshold = f32(math.cos(f32(degrees*f32(math.pi/180))))
    if threshold < unit[2]:
        return (0.0, 0.0, float(length))
    axis = cross(unit, (0.0, 0.0, 1.0))
    if near_zero(axis):
        x, y, z = map(abs, unit)
        basis = ((0.0, 1.0, 0.0) if y < x and y < z else
                 (0.0, 0.0, 1.0) if z < x else (1.0, 0.0, 0.0))
        axis = cross(unit, basis)
    axis = normalize(axis)
    radians = float(degrees)*(math.pi/180)
    sine, cosine = math.sin(radians), math.cos(radians)
    perpendicular = cross(axis, unit)
    projection = dot(axis, unit)*(1.0-cosine)
    return tuple(length*(unit[i]*cosine + perpendicular[i]*sine + axis[i]*projection)
                 for i in range(3))


@dataclass(frozen=True)
class LaunchAdjustment:
    origin: tuple[float, float, float]
    direction: tuple[float, float, float]
    weight: float
    effective_arc_degrees: float


def adjust_launch(origin, direction, upward_arc, upward_shift):
    origin, direction = tuple(map(float, origin)), tuple(map(float, direction))
    if len(origin) != 3 or len(direction) != 3:
        raise ValueError('Origin and direction must have three components')
    if not all(math.isfinite(v) for v in (*origin, *direction, upward_arc, upward_shift)):
        raise ValueError('Launch inputs must be finite')
    unit = normalize(direction)
    # 0x147964920: negate dot with up BEFORE acos, then cast degrees to float.
    angle_down = f32(math.acos(max(-1.0, min(1.0, -unit[2])))*(180/math.pi))
    alpha = f32(min(90.0, abs(f32(angle_down-90.0)))*f32(1.0/90))
    if alpha <= 0.0:
        weight = 1.0
    elif alpha >= 1.0:
        weight = 0.75
    else:
        # Constant is f32(f32(e)-1), not f32(e-1).
        argument = f32(1.0 + f32(1.7182817459106445*alpha))
        weight = f32(1.0-f32(0.25*f32(math.log(argument))))
    result_origin = (origin[0], origin[1], origin[2]-f32(weight*f32(upward_shift)))
    arc = f32(weight*f32(upward_arc))
    angle_up = f32(math.acos(max(-1.0, min(1.0, unit[2]))))
    if f32(arc*f32(math.pi/180)) < angle_up:
        arc = f32(arc*f32(math.sin(angle_up)))
    return LaunchAdjustment(result_origin, normalize(rotate_toward_up(direction, arc)), weight, arc)
