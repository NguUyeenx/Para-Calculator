"""Conditional standing Brimstone model on an ideal horizontal landing plane.

Native arithmetic/event order is transcribed from the pinned13.09 source.
Geometry is an explicit ideal one-sided plane, not an Unreal scene-query clone.
The canonical standing height uses the native floor-adjustment TARGET, not a
claim about every runtime clearance. Fresh default lifecycle, unit upright
scale, zero added forces and ordinary untagged surface are model conditions.
No empirical trajectory knots or fallback distances are used here.
"""
from dataclasses import dataclass, replace
from enum import Enum
from functools import lru_cache
import math

from core.native_projectile.launch import adjust_launch,SOURCE_EXE_SHA256
from core.native_projectile.flight import native_float as f32,pre_collision_step,vector
from core.native_projectile.bounce import reflect_contact_velocity
from core.native_projectile.stop import low_speed_surface_stop,short_bounce_counter
from core.native_projectile.tuning import apply_directional_bounciness

ABILITY_KEY='brimstone_molotov_plane'

# Source-verified 13.09 CurveFloat_Hunter_* linear curves (FRichCurve::Eval 0x1442C8060 -> 0x1442B6950)
HUNTER_ARC_BY_CHARGE: tuple[tuple[float,float],...]=((0.,3.),(1.,.5))
HUNTER_SHIFT_BY_CHARGE: tuple[tuple[float,float],...]=((0.,8.),(1.,4.))
HUNTER_SPEED_BY_CHARGE: tuple[tuple[float,float],...]=((0.,f32(.66)),(1.,1.))
HUNTER_GRAVITY_BY_CHARGE: tuple[tuple[float,float],...]=((0.,3.),(1.,1.))
HUNTER_BOUNCINESS_BY_CHARGE: tuple[tuple[float,float],...]=((0.,f32(.45)),(1.,f32(.65)))
HUNTER_FRICTION_BY_CHARGE: tuple[tuple[float,float],...]=((0.,f32(.55)),(1.,f32(.35)))
HUNTER_SPEED_BY_PITCH: tuple[tuple[float,float],...]=((-90.,1.),(0.,1.),(89.5,.5),(90.,.75))
HUNTER_GRAVITY_BY_PITCH: tuple[tuple[float,float],...]=((0.,1.),(89.5,f32(1.2)),(90.,2.))

def eval_rich_curve_linear_f32(keys: tuple[tuple[float,float],...],in_time: float) -> float:
    """FRichCurve::Eval (0x1442C8060) -> EvalForTwoKeys (0x1442B6950) for RCIM_Linear (InterpMode=0)."""
    t=f32(in_time)
    if t<=f32(keys[0][0]):
        return f32(keys[0][1])
    if t>=f32(keys[-1][0]):
        return f32(keys[-1][1])
    for (t0_raw,v0_raw),(t1_raw,v1_raw) in zip(keys,keys[1:]):
        t0,v0=f32(t0_raw),f32(v0_raw)
        t1,v1=f32(t1_raw),f32(v1_raw)
        if t<=t1:
            dt=f32(t1-t0)
            if dt<=0.:
                return v0
            alpha=f32(f32(t-t0)/dt)
            return f32(f32(f32(v1-v0)*alpha)+v0)
    return f32(keys[-1][1])

def floor_surface_stop(normal,surface_angle_degrees,role_is_3,ordinary_permitted):
    """UProjectileStopOnFloorComponent::OnEntranceHit (0x1478D1940, ctor 0x1478D1750).

    Evaluated at Priority=1 (+0xE0) before UProjectileBounceComponent (Priority=0)
    in AProjectile::DispatchBlockingHit (0x1478CCC30 -> sub_147909F10).
    Returns True (Action 2 = Stop) when (0,0,1).dot(normal) >= cosf(StopSurfaceAngle * pi/180).
    """
    normal=vector(normal)
    angle=f32(surface_angle_degrees)
    if not role_is_3 or not ordinary_permitted:return False
    radians=f32(angle*f32(math.pi/180))
    cosine=f32(math.cos(radians))
    return normal[2]>=cosine

@dataclass(frozen=True)
class PlaneProfile:
    speed: float=2900.
    gravity: float=f32(f32(-2500.)*f32(.45))
    arc: float=8.
    shift: float=8.
    capsule_half_height: float=98.
    standing_eye_offset: float=-22.
    capsule_clearance: float=f32(2.15)
    clearance_is_model_condition: bool=True
    initial_radius: float=0.
    after_bounce_radius: float=1.
    bounciness: float=f32(.35)
    friction: float=f32(.65)
    angle_affects_friction: bool=False
    stop_speed: float=200.
    stop_angle: float=44.76508331298828
    short_distance: float=20.
    max_short_bounces: int=10
    maximum_range: float=20000.
    step_seconds: float=1./128.
    penetration_padding: float=f32(.025)
    units_per_meter: float=100.
    stop_on_floor_angle: float | None=None
    drop_after_timeout_seconds: float | None=None
    drop_gravity: float | None=None
    throw_offset_x: float=0.
    use_bolt_tuning: bool=False
    base_gravity_scale: float=f32(.45)
    default_charge_pct: float | None=None
    apply_grenade_directional_bounce: bool=True
    max_bounces: int | None=None
    fuse_seconds: float | None=None

DEFAULT_PROFILE=PlaneProfile()

# Source-verified 13.09 Ground-AoE / Molly & Line-Missile plane profiles:
# - Brimstone Q: Projectile_Sarge_Q_Molotov_Production (bounces until speed < 200)
# - Viper C: Projectile_Pandemic_Q_AcidGrenade (ProjectileStopOnFloor Priority=1, 30.0 deg)
# - Killjoy C: Projectile_Killjoy_4_RemoteBees_MultiDetonate (StopThreshold=99999.0)
# - KAY/O C: Projectile_Grenadier_Q_SemtexBasic (ProjectileStopOnFloor Priority=1, 30.0 deg)
# - Gekko C: Projectile_Aggrobot_C_ExplodeyPatch (ProjectileStopOnFloor Priority=1, 30.0 deg)
# - Phoenix E: Projectile_Phoenix_4_Molotov_Production (ProjectileStopOnFloor Priority=1, 30.0 deg
#   + Comp_Projectile_DropAfterTimeout_C: TimeDelay=1.5s -> Velocity=(0,0,0), DropGravityScale=2.0)
# - KAY/O E: Projectile_Grenadier_E_SuppressionBlade (Projectile_BaseLineMissile ApplyBoltTuning
#   with ChargePercentage = 2 * 0.3333f = 0.6666f, SphereRadius=1.0, ProjectileStick Priority=1)
# - Sova E: Projectile_Hunter_Q_RevealBolt (Projectile_BaseLineMissile ApplyBoltTuning with
#   ThrowOffset=(30,0,0), ChargePercentage=sova_charge/3.0, AllowedBounces=0..2)
# - Sova Q: Projectile_Hunter_4_ExplosiveBolt (same Projectile_Hunter_BoltParent trajectory & tuning)
# - Miks C: Projectile_Miks_Pulse_Grenade (ProjectileStopOnFloor Priority=1, 30.0 deg)
# - Waylay C (Terra): Projectile_Terra_C_TimeSlowGrenade (Speed=2900, GravityScale=0.45, Arc=8, Shift=8,
#   Bounciness=0.35, Friction=0.65, StopSurfaceAngle=30.0 + Comp_Projectile_DropAfterTimeout_C:
#   TimeDelay=1.0s -> Velocity=(0,0,0), DropGravityScale=2.5)
PLANE_PROFILES: dict[str,PlaneProfile]={
    'brimstone_molotov_plane': DEFAULT_PROFILE,
    'viper_snake_bite_plane': PlaneProfile(
        speed=2900.,
        gravity=f32(f32(-2500.)*f32(.45)),
        arc=8.,
        shift=8.,
        bounciness=f32(.35),
        friction=f32(.65),
        stop_speed=200.,
        stop_on_floor_angle=30.,
    ),
    'killjoy_nanoswarm_plane': PlaneProfile(
        speed=1800.,
        gravity=f32(f32(-2500.)*f32(.3)),
        arc=8.,
        shift=0.,
        bounciness=f32(.4),
        friction=f32(.6),
        stop_speed=99999.,
        stop_on_floor_angle=None,
    ),
    'kayo_fragment_plane': PlaneProfile(
        speed=1800.,
        gravity=f32(f32(-2500.)*f32(.3)),
        arc=8.,
        shift=0.,
        bounciness=f32(.4),
        friction=f32(.6),
        stop_speed=100.,
        stop_on_floor_angle=30.,
    ),
    'gekko_mosh_pit_plane': PlaneProfile(
        speed=1800.,
        gravity=f32(f32(-2500.)*f32(.3)),
        arc=8.,
        shift=0.,
        bounciness=f32(.4),
        friction=f32(.6),
        stop_speed=100.,
        stop_on_floor_angle=30.,
    ),
    'phoenix_hot_hands_plane': PlaneProfile(
        speed=1800.,
        gravity=f32(f32(-2500.)*f32(.3)),
        arc=8.,
        shift=0.,
        bounciness=f32(.4),
        friction=f32(.6),
        stop_speed=100.,
        stop_on_floor_angle=30.,
        drop_after_timeout_seconds=1.5,
        drop_gravity=f32(f32(-2500.)*f32(2.)),
    ),
    'kayo_knife_plane': PlaneProfile(
        speed=4125.,
        gravity=f32(f32(-2500.)*f32(.15)),
        arc=1.,
        shift=1.,
        initial_radius=1.,
        after_bounce_radius=1.,
        bounciness=f32(.58332),
        friction=f32(.41668),
        stop_speed=0.,
        maximum_range=50000.,
        throw_offset_x=0.,
        use_bolt_tuning=True,
        base_gravity_scale=f32(.15),
        default_charge_pct=f32(2.*f32(.3333)),
        apply_grenade_directional_bounce=False,
        max_bounces=0,
    ),
    'sova_recon_plane': PlaneProfile(
        speed=4125.,
        gravity=f32(f32(-2500.)*f32(.15)),
        arc=1.,
        shift=1.,
        initial_radius=0.,
        after_bounce_radius=0.,
        bounciness=f32(.45),
        friction=f32(.55),
        stop_speed=0.,
        maximum_range=50000.,
        throw_offset_x=30.,
        use_bolt_tuning=True,
        base_gravity_scale=f32(.15),
        default_charge_pct=None,
        apply_grenade_directional_bounce=False,
        max_bounces=0,
    ),
    'sova_shock_plane': PlaneProfile(
        speed=4125.,
        gravity=f32(f32(-2500.)*f32(.15)),
        arc=1.,
        shift=1.,
        initial_radius=0.,
        after_bounce_radius=0.,
        bounciness=f32(.45),
        friction=f32(.55),
        stop_speed=0.,
        maximum_range=50000.,
        throw_offset_x=30.,
        use_bolt_tuning=True,
        base_gravity_scale=f32(.15),
        default_charge_pct=None,
        apply_grenade_directional_bounce=False,
        max_bounces=0,
    ),
    'cypher_cage_plane': PlaneProfile(
        speed=2000.,
        gravity=f32(f32(-2500.)*f32(.7)),
        arc=8.,
        shift=0.,
        bounciness=f32(.4),
        friction=f32(.6),
        stop_speed=100.,
        stop_on_floor_angle=44.76508331298828,
    ),
    'deadlock_gravnet_plane': PlaneProfile(
        speed=1800.,
        gravity=f32(f32(-2500.)*f32(.3)),
        arc=8.,
        shift=0.,
        bounciness=f32(.4),
        friction=f32(.6),
        stop_speed=100.,
        stop_on_floor_angle=44.76508331298828,
    ),
    'sage_slow_orb_plane': PlaneProfile(
        speed=2900.,
        gravity=f32(f32(-2500.)*f32(.45)),
        arc=8.,
        shift=8.,
        bounciness=f32(.35),
        friction=f32(.65),
        stop_speed=200.,
        stop_on_floor_angle=30.,
    ),
    'viper_poison_cloud_plane': PlaneProfile(
        speed=1800.,
        gravity=f32(f32(-2500.)*f32(.3)),
        arc=8.,
        shift=0.,
        bounciness=f32(.4),
        friction=f32(.6),
        stop_speed=100.,
        stop_on_floor_angle=44.76508331298828,
    ),
    'clove_meddle_plane': PlaneProfile(
        speed=2900.,
        gravity=f32(f32(-2500.)*f32(.45)),
        arc=8.,
        shift=0.,
        bounciness=f32(.35),
        friction=f32(.65),
        stop_speed=200.,
        stop_on_floor_angle=30.,
    ),
    'vyse_razorvine_plane': PlaneProfile(
        speed=2900.,
        gravity=f32(f32(-2500.)*f32(.45)),
        arc=8.,
        shift=0.,
        bounciness=f32(.35),
        friction=f32(.65),
        stop_speed=200.,
        stop_on_floor_angle=30.,
    ),
    'fade_seize_plane': PlaneProfile(
        speed=1800.,
        gravity=f32(f32(-2500.)*f32(.3)),
        arc=8.,
        shift=0.,
        bounciness=f32(.4),
        friction=f32(.6),
        stop_speed=100.,
        stop_on_floor_angle=44.76508331298828,
        drop_after_timeout_seconds=1.5,
        drop_gravity=f32(f32(-2500.)*f32(2.7)),
    ),
    'fade_haunt_plane': PlaneProfile(
        speed=1800.,
        gravity=f32(f32(-2500.)*f32(.3)),
        arc=8.,
        shift=0.,
        bounciness=f32(.4),
        friction=f32(.6),
        stop_speed=100.,
        stop_on_floor_angle=44.76508331298828,
        drop_after_timeout_seconds=1.5,
        drop_gravity=f32(f32(-2500.)*f32(2.7)),
    ),
    'raze_paint_shells_plane': PlaneProfile(
        speed=1800.,
        gravity=f32(f32(-2500.)*f32(.3)),
        arc=8.,
        shift=0.,
        bounciness=f32(.4),
        friction=f32(.6),
        stop_speed=100.,
        stop_on_floor_angle=None,
        fuse_seconds=2.,
    ),
    'raze_paint_shells_underhand_plane': PlaneProfile(
        speed=630.,
        gravity=f32(f32(-2500.)*f32(.3)),
        arc=35.,
        shift=35.,
        bounciness=f32(.4),
        friction=f32(.6),
        stop_speed=100.,
        stop_on_floor_angle=None,
        fuse_seconds=2.,
    ),
    'harbor_cove_plane': PlaneProfile(
        speed=2900.,
        gravity=f32(f32(-2500.)*f32(.45)),
        arc=8.,
        shift=0.,
        bounciness=f32(.35),
        friction=f32(.65),
        stop_speed=200.,
        stop_on_floor_angle=30.,
    ),
    'miks_pulse_plane': PlaneProfile(
        speed=2900.,
        gravity=f32(f32(-2500.)*f32(.45)),
        arc=8.,
        shift=0.,
        bounciness=f32(.35),
        friction=f32(.65),
        stop_speed=200.,
        stop_on_floor_angle=30.,
    ),
    'waylay_c_plane': PlaneProfile(
        speed=2900.,
        gravity=f32(f32(-2500.)*f32(.45)),
        arc=8.,
        shift=8.,
        bounciness=f32(.35),
        friction=f32(.65),
        stop_speed=200.,
        stop_on_floor_angle=30.,
        drop_after_timeout_seconds=1.0,
        drop_gravity=f32(f32(-2500.)*f32(2.5)),
    ),
}
PLANE_ABILITY_KEYS: frozenset[str]=frozenset(PLANE_PROFILES)

class PlaneStatus(str,Enum):
    READY='ready'
    UNREACHABLE='unreachable'
    RANGE_LIMIT='range_limit'
    ITERATION_LIMIT='iteration_limit'

@dataclass(frozen=True)
class PlaneContact:
    position: tuple[float,float,float]
    fraction: float
    incoming_velocity: tuple[float,float,float]
    reflected_velocity: tuple[float,float,float]
    radius_before: float
    radius_after: float

@dataclass(frozen=True)
class PlaneHit:
    fraction: float
    position: tuple[float,float,float]

@dataclass(frozen=True)
class PatchFireCenterResolution:
    """Verified chain from Projectile Stop to ACellularPatch node (0, 0) PatchCenter.

    1. USpawnActorProjectileEffectComponent::OnProjectileStop (0x1478D5630) ->
       GetSpawnTransform (0x1478D5830): reads Collision.ComponentToWorld.Translation
       with authored SpawnLocationOffset=(0,0,0), bIncludeProjectileVelocity=False.
    2. SpawnActorDeferred (0x1443FADA0) -> FinishSpawningActor (0x143EF6CB0) ->
       PostActorConstruction (0x143EF8270) -> TeleportTo (0x143EFB2A0) ->
       FindTeleportSpot (0x1446312C0 -> 0x1446329D0): ACellularPatch ctor (0x147053DE0)
       sets RootComponent = SceneRoot (USceneComponent, no collision) and OverlapBox
       collision disabled, so FindTeleportSpot makes zero encroachment adjustment.
    3. ACellularPatch::BeginPlay (0x147054C60) & GetNodeLocation(FIntPoint(0, 0))
       (0x147055B10) & GetDistanceToCenterOfPatch (0x1470564D0): for node (0, 0),
       NodeLocation(0, 0) == SceneRoot.ComponentToWorld.Translation regardless of Yaw.
    4. Patch_Global_Spreading (SpreadToNode((0,0), 0)) & Patch_Molotovs_Parent
       (SpawnPatchDecal((0,0)) -> PatchCenter = GetNodeLocation((0,0));
       GetPatchLocation((0,0), FloorZ=plane_z)): initial fire node & PatchCenter
       projected onto the horizontal plane at plane_z is (X_stop, Y_stop, plane_z).
    """
    spawn_transform_translation: tuple[float,float,float]
    post_encroachment_translation: tuple[float,float,float]
    node_0_0_world_location: tuple[float,float,float]
    patch_center_position: tuple[float,float,float]
    patch_spawn_xy: tuple[float,float]

def resolve_patch_fire_center(stop_position,plane_z,*,after_bounce_radius=1.):
    stop=vector(stop_position)
    plane_z=float(plane_z)
    # 0x1478D5830: SpawnLocationOffset=(0,0,0) on SpawnActorProjectileEffect_GEN_VARIABLE
    spawn_trans=stop
    # 0x1446312C0 / 0x1446329D0: SceneRoot has no blocking geometry -> zero adjustment
    post_encroach=spawn_trans
    # 0x147055B10: GetNodeLocation(FIntPoint(0, 0)) = SceneRoot.Translation + CellSize*(0*u + 0*v)
    node_0_0=post_encroach
    # Patch_Molotovs_Parent::GetPatchLocation((0, 0), FloorZ=plane_z) projects onto FloorZ
    patch_center=(node_0_0[0],node_0_0[1],plane_z)
    return PatchFireCenterResolution(
        spawn_transform_translation=spawn_trans,
        post_encroachment_translation=post_encroach,
        node_0_0_world_location=node_0_0,
        patch_center_position=patch_center,
        patch_spawn_xy=patch_center[:2],
    )

@dataclass(frozen=True)
class PlanePrediction:
    """Conditional trajectory, first ground contact, Stop, and PatchCenter (node 0,0) result.

    - first_contact_distance_m: horizontal distance to contacts[0] (first impact on plane)
    - stop_position: projectile Collision sphere center at OnProjectileStop (0x1478D5630)
    - spawn_transform_translation: SpawnActorProjectileEffect GetSpawnTransform (0x1478D5830)
    - patch_center_position: ACellularPatch node (0, 0) / PatchCenter on plane_z (0x147055B10)
    - distance_m: horizontal distance from origin to patch_center_position (fire origin)
    """
    status: PlaneStatus
    distance_m: float | None
    flight_time: float
    contacts: tuple[PlaneContact,...]
    stop_position: tuple[float,float,float] | None=None
    patch_spawn_xy: tuple[float,float] | None=None
    first_contact_distance_m: float | None=None
    spawn_transform_translation: tuple[float,float,float] | None=None
    patch_center_position: tuple[float,float,float] | None=None
    conditional_model: bool=True
    bit_exact_gameplay: bool=False

def sweep_plane(start,displacement,plane_z,radius):
    """Ideal descending segment/sphere-plane contact; no scene-query tolerance."""
    start,displacement=vector(start),vector(displacement)
    surface=float(plane_z)+float(radius)
    if displacement[2]>=0 or start[2]<surface or start[2]+displacement[2]>surface:
        return None
    fraction=f32(min(1.,max(0.,(start[2]-surface)/-displacement[2])))
    return PlaneHit(fraction,(start[0]+displacement[0]*fraction,
        start[1]+displacement[1]*fraction,surface))

def _validate_profile(p):
    numbers=[v for v in vars(p).values() if type(v) in (float,int)]
    if not all(math.isfinite(v) for v in numbers):raise ValueError('Profile values must be finite')
    if p.gravity>=0 or p.speed<=0 or p.units_per_meter<=0 or not 0<p.step_seconds<=1/128:
        raise ValueError('Unsupported plane model profile')
    if min(p.initial_radius,p.after_bounce_radius,p.stop_speed,p.short_distance,p.maximum_range,p.penetration_padding)<0:
        raise ValueError('Negative physical profile value')
    if p.stop_on_floor_angle is not None and not 0.<=p.stop_on_floor_angle<=90.:
        raise ValueError('Invalid stop_on_floor_angle')
    if (p.drop_after_timeout_seconds is None)!=(p.drop_gravity is None):
        raise ValueError('drop_after_timeout_seconds and drop_gravity must be set together')
    if p.drop_after_timeout_seconds is not None and (p.drop_after_timeout_seconds<=0. or p.drop_gravity>=0.):
        raise ValueError('Invalid mid-air drop parameters')
    if p.max_bounces is not None and p.max_bounces<0:
        raise ValueError('Invalid max_bounces')
    if p.fuse_seconds is not None and p.fuse_seconds<=0.:
        raise ValueError('fuse_seconds must be positive')

def solve_plane(origin,velocity,plane_z,*,bounciness,profile=DEFAULT_PROFILE,max_steps=8192,reference_xy=None):
    """Native full-step velocity, ideal sweep, callbacks, then residual duration.

    The landing plane is one-sided: a launch below its height must first rise
    above it. This models a chosen landing elevation, not an infinite solid
    half-space enclosing the character. Padding is the native default; actual
    engine sweep pullback and feature/force overrides are outside this model.
    """
    p=profile;_validate_profile(p)
    position,velocity=vector(origin),vector(velocity)
    ref_x,ref_y=(float(origin[0]),float(origin[1])) if reference_xy is None else (float(reference_xy[0]),float(reference_xy[1]))
    plane_z=float(plane_z);bounciness=f32(bounciness)
    if not math.isfinite(plane_z):raise ValueError('Plane height must be finite')
    if type(max_steps) is not int or max_steps<=0:raise ValueError('Invalid computational step budget')
    radius=p.initial_radius;remaining=f32(p.maximum_range)
    armed=position[2]>=plane_z+radius
    previous_count=-1;previous_position=(0.,0.,0.)
    elapsed=0.;contacts=[]
    current_gravity=p.gravity;drop_triggered=False
    def unavailable(status):return PlanePrediction(status,None,elapsed,tuple(contacts))
    def finish_at(pos,rad):
        patch=resolve_patch_fire_center(pos,plane_z,after_bounce_radius=rad)
        first_c=contacts[0].position
        first_dist=math.hypot(first_c[0]-ref_x,first_c[1]-ref_y)/p.units_per_meter
        fire_dist=math.hypot(patch.patch_center_position[0]-ref_x,patch.patch_center_position[1]-ref_y)/p.units_per_meter
        return PlanePrediction(PlaneStatus.READY,fire_dist,
            elapsed,tuple(contacts),pos,patch.patch_spawn_xy,
            first_contact_distance_m=first_dist,
            spawn_transform_translation=patch.spawn_transform_translation,
            patch_center_position=patch.patch_center_position)
    for _ in range(max_steps):
        if not drop_triggered and p.drop_after_timeout_seconds is not None and elapsed>=p.drop_after_timeout_seconds-1e-9:
            drop_triggered=True
            velocity=(0.,0.,0.)
            current_gravity=p.drop_gravity
        duration=f32(p.step_seconds)
        for _inner in range(32):
            # Native dispatches range expiry below 1 UU. Its lifecycle callback
            # is outside this model, so do not predict a later contact.
            if remaining<1.:return unavailable(PlaneStatus.RANGE_LIMIT)
            old=position
            step=pre_collision_step(velocity,(0.,0.,current_gravity),duration,remaining)
            velocity=step.next_velocity
            # Radius can grow in the previous bounce callback. On an ordinary
            # ideal plane the source normal adjustment is purely vertical.
            if armed and position[2]<plane_z+radius:
                depth=f32(plane_z+radius-position[2])
                position=(position[0],position[1],position[2]+f32(depth+p.penetration_padding))
            hit=sweep_plane(position,step.displacement,plane_z,radius) if armed else None
            if hit is None:
                position=tuple(v+d for v,d in zip(position,step.displacement))
                used=duration
                if not armed:
                    armed=position[2]>=plane_z+radius
                    if not armed and velocity[2]<=0:return unavailable(PlaneStatus.UNREACHABLE)
            else:
                position=hit.position
                used=f32(duration*hit.fraction)
                elapsed+=used
                if p.fuse_seconds is not None and elapsed>=p.fuse_seconds-1e-9:
                    contacts.append(PlaneContact(position,hit.fraction,velocity,(0.,0.,0.),radius,radius))
                    return finish_at(position,radius)
                # UProjectileStopOnFloorComponent (Priority=1, 0x1478D1940) or
                # UProjectileStickComponent (Priority=1, 0x1478D0D70 when max_bounces==0)
                # runs before UProjectileBounceComponent (Priority=0) in 0x1478CCC30.
                if p.stop_on_floor_angle is not None and floor_surface_stop((0.,0.,1.),p.stop_on_floor_angle,True,True):
                    contacts.append(PlaneContact(position,hit.fraction,velocity,(0.,0.,0.),radius,radius))
                    return finish_at(position,radius)
                if p.max_bounces is not None and len(contacts)>=p.max_bounces:
                    contacts.append(PlaneContact(position,hit.fraction,velocity,(0.,0.,0.),radius,radius))
                    return finish_at(position,radius)
                reflected=reflect_contact_velocity(velocity,(0.,0.,1.),bounciness,p.friction,p.angle_affects_friction).velocity
                before=radius
                # OnProjectileBounce callback precedes both native stop checks.
                radius=p.after_bounce_radius
                contacts.append(PlaneContact(position,hit.fraction,velocity,reflected,before,radius))
                velocity=reflected
                if low_speed_surface_stop(velocity,(0.,0.,1.),p.stop_speed,p.stop_angle,True,True):
                    return finish_at(position,radius)
                previous_count,force_stop=short_bounce_counter(previous_count,previous_position,position,
                    p.short_distance,p.max_short_bounces,True)
                previous_position=position
                if force_stop:
                    return finish_at(position,radius)
            dx,dy,dz=(new-previous for new,previous in zip(position,old))
            travelled=math.sqrt((dx*dx+dy*dy)+dz*dz)
            remaining=f32(max(remaining-travelled,0.))
            if hit is None:
                elapsed+=used
                if p.fuse_seconds is not None and elapsed>=p.fuse_seconds-1e-9:
                    det_pos=(position[0],position[1],plane_z)
                    if not contacts:
                        contacts.append(PlaneContact(det_pos,1.0,velocity,(0.,0.,0.),radius,radius))
                    return finish_at(det_pos,radius)
                if remaining<1.:return unavailable(PlaneStatus.RANGE_LIMIT)
                break
            if p.fuse_seconds is not None and elapsed>=p.fuse_seconds-1e-9:
                return finish_at(position,radius)
            if remaining<1.:return unavailable(PlaneStatus.RANGE_LIMIT)
            duration=f32(duration-used)
            if duration<=0:break
        else:
            return unavailable(PlaneStatus.ITERATION_LIMIT)
    return unavailable(PlaneStatus.ITERATION_LIMIT)

@lru_cache(maxsize=4096)
def predict_ability_plane(pitch_deg,delta_z_m=0.,ability_key=ABILITY_KEY,*,sova_charge=0,bounces=0):
    pitch_deg,delta_z_m=float(pitch_deg),float(delta_z_m)
    if not all(map(math.isfinite,(pitch_deg,delta_z_m))) or not -90<=pitch_deg<=90:
        raise ValueError('Pitch and plane height must be finite and pitch within[-90,90]')
    p=PLANE_PROFILES.get(str(ability_key))
    if p is None:
        raise ValueError(f'Unknown plane ability profile: {ability_key}')
    height=2*p.capsule_half_height+p.standing_eye_offset+p.capsule_clearance
    theta=math.radians(pitch_deg)
    view_dir=(math.cos(theta),0.,math.sin(theta))
    # 0x14713AC30: ThrowOffset rotated by FRotationMatrix(ViewRotation) added to ViewPoint
    offset_origin=(p.throw_offset_x*math.cos(theta),0.,height+p.throw_offset_x*math.sin(theta))
    spawn_launch=adjust_launch(offset_origin,view_dir,p.arc,p.shift)
    if p.use_bolt_tuning:
        # Projectile_BaseLineMissile_C::ApplyBoltTuning (called from OnStateExit at t=0)
        if p.default_charge_pct is not None:
            charge_pct=f32(p.default_charge_pct)
            eff_bounces=p.max_bounces
        else:
            bars=max(0,min(3,int(sova_charge)))
            charge_pct=f32(bars/3.)
            eff_bounces=max(0,min(2,int(bounces)))
        arc_2=eval_rich_curve_linear_f32(HUNTER_ARC_BY_CHARGE,charge_pct)
        shift_2=eval_rich_curve_linear_f32(HUNTER_SHIFT_BY_CHARGE,charge_pct)
        launch=adjust_launch(spawn_launch.origin,spawn_launch.direction,arc_2,shift_2)
        p_f32=f32(pitch_deg)
        eff_speed=(float(f32(p.speed))
            *float(eval_rich_curve_linear_f32(HUNTER_SPEED_BY_CHARGE,charge_pct))
            *float(eval_rich_curve_linear_f32(HUNTER_SPEED_BY_PITCH,p_f32)))
        velocity=tuple(v*eff_speed for v in launch.direction)
        grav_scale=f32(float(f32(p.base_gravity_scale))
            *float(eval_rich_curve_linear_f32(HUNTER_GRAVITY_BY_CHARGE,charge_pct))
            *float(eval_rich_curve_linear_f32(HUNTER_GRAVITY_BY_PITCH,p_f32)))
        eff_gravity=f32(f32(-2500.)*grav_scale)
        bounce=eval_rich_curve_linear_f32(HUNTER_BOUNCINESS_BY_CHARGE,charge_pct)
        eff_friction=eval_rich_curve_linear_f32(HUNTER_FRICTION_BY_CHARGE,charge_pct)
        eff_p=replace(p,gravity=eff_gravity,bounciness=bounce,friction=eff_friction,max_bounces=eff_bounces)
        return solve_plane(launch.origin,velocity,delta_z_m*p.units_per_meter,
            bounciness=bounce,profile=eff_p,reference_xy=(0.,0.))
    launch=spawn_launch
    velocity=tuple(v*p.speed for v in launch.direction)
    # GetActorForwardVector uses the adjusted spawn rotation in this model.
    if p.apply_grenade_directional_bounce:
        angle_down=f32(math.degrees(math.acos(max(-1.,min(1.,-launch.direction[2])))))
        bounce=apply_directional_bounciness(p.bounciness,angle_down).bounciness
    else:
        bounce=p.bounciness
    return solve_plane(launch.origin,velocity,delta_z_m*p.units_per_meter,bounciness=bounce,profile=p)

@lru_cache(maxsize=512)
def predict_molotov_plane(pitch_deg,delta_z_m=0.):
    return predict_ability_plane(pitch_deg,delta_z_m,ABILITY_KEY)
