"""Source-derived mathematical helper for the conditional Molotov plane model.

Promoted from reference_flight_step.py; native transcendental bitwise agreement is not claimed.
"""
from dataclasses import dataclass
import math
from struct import error as struct_error
from .launch import f32, SOURCE_EXE_SHA256

REFERENCE_ONLY=False
COMPLETE_FLIGHT_MODEL=False
BIT_EXACT_NATIVE=False


def vector(value):
    result=tuple(map(float,value))
    if len(result)!=3 or not all(map(math.isfinite,result)):
        raise ValueError('Expected a finite three-component vector')
    return result


def native_float(value):
    try:result=f32(value)
    except (OverflowError,struct_error):raise ValueError('Value outside finite Float32 range') from None
    if not math.isfinite(result):raise ValueError('Expected a finite Float32 value')
    return result


def gravity_only_acceleration(gravity_z,gravity_scale):
    """0x1478C8430 mulss then cvtss2sd; excludes its optional force vector."""
    return (0.0,0.0,native_float(native_float(gravity_z)*native_float(gravity_scale)))


@dataclass(frozen=True)
class PreCollisionStep:
    next_velocity: tuple[float,float,float]
    displacement: tuple[float,float,float]
    distance_limited: bool


def pre_collision_step(velocity,acceleration,dt,remaining_distance):
    velocity,acceleration=vector(velocity),vector(acceleration)
    dt,remaining_distance=native_float(dt),native_float(remaining_distance)
    if dt<0 or remaining_distance<0:raise ValueError('Negative duration or distance budget')
    next_velocity=tuple(v+a*dt for v,a in zip(velocity,acceleration))
    half_dt=native_float(dt*0.5)
    displacement=tuple((new-old)*half_dt+old*dt for old,new in zip(velocity,next_velocity))
    # Native sqrtpd -> cvtpd2ps, then COMISS/DIVSS with remaining distance.
    x,y,z=displacement
    length=native_float(math.sqrt(x*x+y*y+z*z))
    limited=length>remaining_distance
    if limited:
        scale=native_float(remaining_distance/length)
        displacement=tuple(d*scale for d in displacement)
    if not all(math.isfinite(v) for v in (*next_velocity,*displacement)):
        raise ValueError('Step arithmetic exceeded the finite reference domain')
    return PreCollisionStep(next_velocity,displacement,limited)
