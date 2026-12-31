"""Source-derived mathematical helper for the conditional Molotov plane model.

Promoted from reference_bounce_tuning.py; native transcendental bitwise agreement is not claimed.
"""
from dataclasses import dataclass
import math
from .flight import native_float
from .launch import SOURCE_EXE_SHA256

REFERENCE_ONLY=False
BIT_EXACT_NATIVE=False

@dataclass(frozen=True)
class DirectionalBounceTuning:
    bounciness: float
    multiplier: float

def apply_directional_bounciness(current_bounciness,degrees_away_from_down):
    current=native_float(current_bounciness)
    angle=native_float(degrees_away_from_down)
    alpha=native_float(min(max(angle,0.0),90.0)/90.0)
    if alpha>=1.0:multiplier=1.0
    elif alpha<=0.0:multiplier=0.5
    else:
        argument=native_float(1.0+native_float(1.7182817459106445*alpha))
        logarithm=native_float(math.log(argument))
        multiplier=native_float(native_float(logarithm*0.5)+0.5)
    # Blueprint promotes both operands to double, multiplies, then casts to float.
    result=native_float(float(current)*float(multiplier))
    return DirectionalBounceTuning(result,multiplier)
