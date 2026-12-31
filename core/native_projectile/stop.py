"""Source-derived mathematical helper for the conditional Molotov plane model.

Promoted from reference_stop_rules.py; native transcendental bitwise agreement is not claimed.
"""
import math
from .flight import vector,native_float
from .launch import SOURCE_EXE_SHA256

REFERENCE_ONLY=False
COMPLETE_COLLISION_MODEL=False
BIT_EXACT_NATIVE=False

def ordinary_stop_permitted(hit_actor_exists,actor_is_pawn,component_has_prevent_tag):
    if not hit_actor_exists:return True
    return not actor_is_pawn and not component_has_prevent_tag

def low_speed_surface_stop(velocity,normal,threshold,surface_angle_degrees,role_is_3,ordinary_permitted):
    velocity,normal=vector(velocity),vector(normal)
    threshold=native_float(threshold);angle=native_float(surface_angle_degrees)
    if not role_is_3 or not ordinary_permitted:return False
    x,y,z=velocity
    threshold_squared=native_float(threshold*threshold)
    if (y*y+x*x)+z*z>=threshold_squared:return False
    radians=native_float(angle*native_float(math.pi/180))
    cosine=native_float(math.cos(radians))
    return normal[2]>=cosine

def short_bounce_counter(previous_count,previous_position,current_position,short_distance,max_short_bounces,role_is_3):
    previous_position,current_position=vector(previous_position),vector(current_position)
    if not isinstance(previous_count,int) or not -1<=previous_count<0x7fffffff:raise ValueError('Counter outside non-overflow source domain')
    if not isinstance(max_short_bounces,int) or not 0<=max_short_bounces<0x7fffffff:raise ValueError('Invalid max-short-bounce count')
    short_distance=native_float(short_distance)
    if short_distance<0:raise ValueError('Negative short distance outside reference domain')
    if previous_count==-1 or not role_is_3:return 0,False
    x,y,z=(v-p for v,p in zip(current_position,previous_position))
    if (x*x+y*y)+z*z>=native_float(short_distance*short_distance):return 0,False
    count=previous_count+1
    return count,count>max_short_bounces
