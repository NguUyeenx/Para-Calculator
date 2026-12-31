"""Source-derived mathematical helper for the conditional Molotov plane model.

Promoted from reference_bounce_math.py; native transcendental bitwise agreement is not claimed.
"""
from dataclasses import dataclass
import math
from .flight import vector,native_float
from .launch import SOURCE_EXE_SHA256

REFERENCE_ONLY=False
COMPLETE_COLLISION_MODEL=False
BIT_EXACT_NATIVE=False


@dataclass(frozen=True)
class ReflectedContact:
    velocity: tuple[float,float,float]
    reflection_applied: bool


def reflect_contact_velocity(velocity,normal,bounciness,friction,angle_affects_friction):
    velocity,normal=vector(velocity),vector(normal)
    bounciness,friction=native_float(bounciness),native_float(friction)
    # Accumulate double, round to float, THEN compare against zero.
    dot=native_float((normal[0]*velocity[0]+velocity[1]*normal[1])+normal[2]*velocity[2])
    if not dot<0.0:return ReflectedContact(velocity,False)
    inward=-dot
    correction=tuple(n*inward for n in normal)
    tangent=tuple(v+c for v,c in zip(velocity,correction))
    if angle_affects_friction:
        x,y,z=tangent
        tangent_speed=math.sqrt((y*y+x*x)+z*z)
        ratio=inward/tangent_speed if tangent_speed else math.inf
        effective_friction=min(max(ratio,0.0),1.0)*friction
    else:effective_friction=friction
    retention=min(max(native_float(1.0-native_float(effective_friction)),0.0),1.0)
    restitution=max(bounciness,0.0)
    result=tuple(t*retention+c*restitution for t,c in zip(tangent,correction))
    if not all(map(math.isfinite,result)):raise ValueError('Reflection exceeded the finite reference domain')
    return ReflectedContact(result,True)
