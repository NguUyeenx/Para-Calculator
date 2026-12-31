"""Source-formula and ideal-plane contracts, not fitted gameplay ranges."""
from dataclasses import replace
import math
import pytest
from core.molotov_plane import DEFAULT_PROFILE,PlaneStatus,predict_molotov_plane,solve_plane,sweep_plane

def test_profile_uses_authored_radius_and_float32_tuning():
    import struct
    f=lambda x:struct.unpack('<f',struct.pack('<f',x))[0]
    p=DEFAULT_PROFILE
    assert p.speed==2900 and p.gravity==f(f(-2500)*f(.45))
    assert p.initial_radius==0 and p.after_bounce_radius==1
    assert p.bounciness==f(.35) and p.friction==f(.65)
    assert p.stop_speed==200 and p.maximum_range==20000
    assert p.capsule_clearance==f(2.15)
    assert p.clearance_is_model_condition is True

def test_sweep_uses_segment_time_and_sphere_center():
    hit=sweep_plane((0.,0.,10.),(20.,0.,-20.),0.,1.)
    assert hit is not None
    assert hit.fraction==pytest.approx(.45,abs=1e-7)
    assert hit.position==(pytest.approx(9.,abs=1e-6),0.,1.)
    assert sweep_plane((0.,0.,1.),(2.,0.,3.),0.,1.) is None

def test_first_contact_reflects_full_step_velocity_not_continuous_toi():
    # Artificial isolated one-step state checks native event order, not game data.
    p=replace(DEFAULT_PROFILE,initial_radius=0.,after_bounce_radius=1.,stop_speed=10000.)
    r=solve_plane((0.,0.,1.),(100.,0.,-100.),0.,bounciness=.35,profile=p)
    assert r.status is PlaneStatus.READY
    c=r.contacts[0]
    assert c.incoming_velocity[2] < -100.
    assert c.radius_before==0 and c.radius_after==1
    assert c.reflected_velocity[2]==pytest.approx(-c.incoming_velocity[2]*p.bounciness,abs=1e-5)

@pytest.mark.parametrize('pitch',[-90.,-60.,-15.,0.,35.,60.,90.])
def test_plane_prediction_reaches_stop_and_keeps_first_contact_distinct(pitch):
    r=predict_molotov_plane(pitch,0.)
    assert r.status is PlaneStatus.READY
    assert r.distance_m is not None and math.isfinite(r.distance_m)
    assert r.distance_m>=0 and r.flight_time>0
    assert len(r.contacts)>=1
    assert abs(r.stop_position[0])>=abs(r.contacts[0].position[0])-1e-7
    assert r.patch_spawn_xy==r.stop_position[:2]
    assert r.spawn_transform_translation==r.stop_position
    assert r.patch_center_position==(r.stop_position[0],r.stop_position[1],0.)
    assert r.first_contact_distance_m is not None and r.first_contact_distance_m>=0
    assert r.distance_m>=r.first_contact_distance_m-1e-7
    if len(r.contacts)>1 and -80.<=pitch<=80.:
        assert r.distance_m>r.first_contact_distance_m+1.0
    assert r.conditional_model and not r.bit_exact_gameplay

def test_patch_fire_center_resolution_models_stop_to_node_0_0():
    from core.molotov_plane import resolve_patch_fire_center
    res=resolve_patch_fire_center((3428.5,0.,251.),250.,after_bounce_radius=1.)
    assert res.spawn_transform_translation==(3428.5,0.,251.)
    assert res.post_encroachment_translation==(3428.5,0.,251.)
    assert res.node_0_0_world_location==(3428.5,0.,251.)
    assert res.patch_center_position==(3428.5,0.,250.)
    assert res.patch_spawn_xy==(3428.5,0.)

def test_elevated_unreachable_plane_has_no_fabricated_distance():
    r=predict_molotov_plane(0.,100.)
    assert r.status is PlaneStatus.UNREACHABLE and r.distance_m is None
    assert r.patch_spawn_xy is None
    assert r.first_contact_distance_m is None
    assert r.spawn_transform_translation is None
    assert r.patch_center_position is None

def test_declared_landing_plane_can_be_reached_from_below_on_descent():
    r=predict_molotov_plane(60.,5.)
    assert r.status is PlaneStatus.READY
    assert r.contacts[0].position[2]==pytest.approx(500.)
    assert r.contacts[0].incoming_velocity[2]<0

def test_range_limit_never_returns_a_fire_point():
    p=replace(DEFAULT_PROFILE,maximum_range=1.)
    r=solve_plane((0.,0.,100.),(100.,0.,100.),0.,bounciness=.35,profile=p)
    assert r.status is PlaneStatus.RANGE_LIMIT
    assert r.distance_m is None and r.patch_spawn_xy is None

def test_native_range_expiry_threshold_prevents_a_later_contact():
    # Native range event runs as soon as the remainder is less than 1 UU.
    p=replace(DEFAULT_PROFILE,maximum_range=1.1,stop_speed=10000.)
    r=solve_plane((0.,0.,1.),(0.,0.,-100.),0.,bounciness=.35,profile=p)
    assert r.status is PlaneStatus.RANGE_LIMIT
    assert r.distance_m is None and not r.contacts

def test_range_subtracts_double_travel_before_float32_cast(monkeypatch):
    from core import molotov_plane as model
    from core.native_projectile.flight import native_float
    calls=[]
    actual=model.pre_collision_step
    def record(velocity,acceleration,duration,remaining):
        step=actual(velocity,acceleration,duration,remaining)
        calls.append((remaining,step))
        return step
    monkeypatch.setattr(model,'pre_collision_step',record)
    p=replace(DEFAULT_PROFILE,maximum_range=10.1)
    solve_plane((0.,0.,1000.),(1000.00001,0.,0.),0.,bounciness=.35,profile=p,max_steps=2)
    travelled=math.sqrt(sum(x*x for x in calls[0][1].displacement))
    expected=native_float(calls[0][0]-travelled)
    assert expected!=native_float(calls[0][0]-native_float(travelled))
    assert calls[1][0]==expected

@pytest.mark.parametrize('pitch,height',[(math.nan,0),(0,math.inf),(-91,0),(91,0)])
def test_invalid_inputs_are_rejected(pitch,height):
    with pytest.raises(ValueError):predict_molotov_plane(pitch,height)

def test_native_profile_never_calls_legacy_spline(monkeypatch):
    from core import ballistics
    def forbidden(*args,**kwargs):raise AssertionError('Legacy spline was used')
    monkeypatch.setitem(ballistics._INTERPOLATORS,'heavy_molly',forbidden)
    d,px=ballistics.calculate_lineup(35.,'brimstone_molotov_plane','Ascent',139.)
    assert d>0 and px>0
    assert ballistics.calculate_lineup(35.,'brimstone_molotov_plane','Ascent',139.,throw_mode='running')==(None,None)

def test_unreachable_plane_propagates_to_controller(survey_controller):
    c=survey_controller
    c.update_config(active_ability='brimstone_molotov_plane',target_elevation=100.)
    c.calibrate(0.)
    assert c.distance is None and c.distance_meters is None
    assert 'không tới' in c.prediction_status.lower()

def test_plane_selection_enforces_standing_and_explains_conditions(survey_controller,qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c=survey_controller
    c.update_config(mode='physics')
    overlay=OverlayWindow(c)
    window=MainWindow(c,overlay)
    try:
        index=window.ability_selector.findData('brimstone_molotov_plane')
        assert index>=0
        window.ability_selector.setCurrentIndex(index)
        assert c.config['throw_mode']=='standing'
        assert window.throw_mode_buttons['standing'].isEnabled()
        assert 'đứng ném' in window.group_specs_label.text().lower()
        assert '77' not in window.group_specs_label.text()
    finally:
        window.close()
        overlay.close()

def test_default_settings_use_brimstone_molotov_plane_and_expose_first_contact(survey_controller,qt_app):
    from core.survey_defaults import survey_settings
    from core.survey_controller import SurveyController
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    assert survey_settings()['active_ability']=='brimstone_molotov_plane'
    c=survey_controller
    assert c.config['active_ability']=='brimstone_molotov_plane'
    c.calibrate(10.)
    assert c.distance_meters is not None and c.first_contact_distance_meters is not None
    assert c.distance_meters > c.first_contact_distance_meters + 5.0
    assert c.distance > c.first_contact_distance
    assert 'điểm rơi' in c.prediction_status.lower()
    assert 'thời gian bay' in c.prediction_status.lower()
    overlay=OverlayWindow(c)
    window=MainWindow(c,overlay)
    try:
        c.calibrate(10.)
        window._telemetry()
        assert f'{c.distance_meters:.1f} m' in window.metric_labels['distance_m'].text()
        assert 'bay' in window.metric_labels['distance_m'].text().lower()
        # Explicit flush covers the approved debounced persistence boundary.
        window.ability_selector.setCurrentIndex(window.ability_selector.findData('viper_snake_bite_plane'))
        c.save_settings()
        restored=SurveyController(c.store)
        assert restored.config['active_ability']=='viper_snake_bite_plane'
    finally:
        window.close()
        overlay.close()

def test_native_camera_pitch_bounds_and_calibration_sync(survey_controller,qt_app):
    import struct
    from core.ballistics import NATIVE_CAMERA_PITCH_MIN,NATIVE_CAMERA_PITCH_MAX
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    expected_min=struct.unpack('<f',bytes.fromhex('cdccb3c2'))[0]
    expected_max=struct.unpack('<f',bytes.fromhex('cdccb342'))[0]
    assert NATIVE_CAMERA_PITCH_MIN==expected_min
    assert NATIVE_CAMERA_PITCH_MAX==expected_max
    c=survey_controller
    c.update_config(mode='physics',active_ability='brimstone_molotov_plane')
    c.handle_action('calibrate_down')
    assert c.pitch==pytest.approx(expected_min,abs=1e-7)
    c.handle_action('calibrate_up')
    assert c.pitch==pytest.approx(expected_max,abs=1e-7)
    c.set_running(True)
    c.handle_delta(100000)
    assert c.pitch==pytest.approx(expected_min,abs=1e-7)
    c.handle_delta(-100000)
    assert c.pitch==pytest.approx(expected_max,abs=1e-7)
    c.set_running(False)
    overlay=OverlayWindow(c)
    window=MainWindow(c,overlay)
    try:
        assert '89.9' in window.btn_sync_down.text()
        window.btn_sync_down.click()
        assert c.pitch==pytest.approx(expected_min,abs=1e-7)
    finally:
        window.close()
        overlay.close()

def test_native_minimap_camera_ortho_radii():
    from core.ballistics import MAP_DATA,meters_to_minimap_pixels
    expected_umap={
        'Ascent':(14336.0,14.0,71.68),
        'Bind':(16896.0,16.5,84.48),
        'Breeze':(14336.0,14.0,71.68),
        'Fracture':(12800.0,12.5,64.00),
        'Haven':(13312.0,13.0,66.56),
        'Icebox':(13824.0,13.5,69.12),
        'Lotus':(13824.0,13.5,69.12),
        'Pearl':(12800.0,12.5,64.00),
        'Split':(12800.0,12.5,64.00),
        'Sunset':(12800.0,12.5,64.00),
        'Abyss':(12400.0,12.109375,62.00),
        'Corrode':(14336.0,14.0,71.68),
        'Range':(11264.0,11.0,56.32),
    }
    for map_name,(ortho_width_uu,scale_3d,radius_m) in expected_umap.items():
        info=MAP_DATA[map_name]
        assert info['ortho_width_uu']==ortho_width_uu
        assert info['scale_3d']==scale_3d
        assert info['radius_m']==pytest.approx(ortho_width_uu/200.0,abs=1e-9)
        assert info['radius_m']==pytest.approx(512.0*scale_3d/100.0,abs=1e-9)
        assert info['radius_m']==pytest.approx(radius_m,abs=1e-9)
        assert meters_to_minimap_pixels(radius_m,map_name,229.0,minimap_zoom=1.0)==pytest.approx(229.0,abs=1e-9)

def test_ground_aoe_profiles_match_13_09_uasset_cdos():
    import struct
    from core.molotov_plane import PLANE_PROFILES,PLANE_ABILITY_KEYS,floor_surface_stop
    f=lambda x:struct.unpack('<f',struct.pack('<f',x))[0]
    expected_keys={
        'brimstone_molotov_plane',
        'viper_snake_bite_plane',
        'killjoy_nanoswarm_plane',
        'kayo_fragment_plane',
        'gekko_mosh_pit_plane',
        'phoenix_hot_hands_plane',
        'kayo_knife_plane',
        'sova_recon_plane',
        'sova_shock_plane',
        'cypher_cage_plane',
        'deadlock_gravnet_plane',
        'sage_slow_orb_plane',
        'viper_poison_cloud_plane',
        'clove_meddle_plane',
        'vyse_razorvine_plane',
        'fade_seize_plane',
        'fade_haunt_plane',
        'raze_paint_shells_plane',
        'raze_paint_shells_underhand_plane',
        'harbor_cove_plane',
        'miks_pulse_plane',
        'waylay_c_plane',
    }
    assert PLANE_ABILITY_KEYS==expected_keys

    cypher=PLANE_PROFILES['cypher_cage_plane']
    assert cypher.speed==2000. and cypher.gravity==f(f(-2500.)*f(.7))
    assert cypher.arc==8. and cypher.shift==0.
    assert cypher.bounciness==f(.4) and cypher.friction==f(.6)
    assert cypher.stop_speed==100. and cypher.stop_on_floor_angle==44.76508331298828

    deadlock=PLANE_PROFILES['deadlock_gravnet_plane']
    assert deadlock.speed==1800. and deadlock.gravity==f(f(-2500.)*f(.3))
    assert deadlock.arc==8. and deadlock.shift==0.
    assert deadlock.bounciness==f(.4) and deadlock.friction==f(.6)
    assert deadlock.stop_speed==100. and deadlock.stop_on_floor_angle==44.76508331298828

    sage=PLANE_PROFILES['sage_slow_orb_plane']
    assert sage.speed==2900. and sage.gravity==f(f(-2500.)*f(.45))
    assert sage.arc==8. and sage.shift==8.
    assert sage.bounciness==f(.35) and sage.friction==f(.65)
    assert sage.stop_speed==200. and sage.stop_on_floor_angle==30.

    viper=PLANE_PROFILES['viper_snake_bite_plane']
    assert viper.speed==2900. and viper.gravity==f(f(-2500.)*f(.45))
    assert viper.arc==8. and viper.shift==8.
    assert viper.bounciness==f(.35) and viper.friction==f(.65)
    assert viper.stop_speed==200. and viper.stop_on_floor_angle==30.
    assert viper.drop_after_timeout_seconds is None

    kj=PLANE_PROFILES['killjoy_nanoswarm_plane']
    assert kj.speed==1800. and kj.gravity==f(f(-2500.)*f(.3))
    assert kj.arc==8. and kj.shift==0.
    assert kj.bounciness==f(.4) and kj.friction==f(.6)
    assert kj.stop_speed==99999. and kj.stop_on_floor_angle is None

    for key in ('kayo_fragment_plane','gekko_mosh_pit_plane'):
        p=PLANE_PROFILES[key]
        assert p.speed==1800. and p.gravity==f(f(-2500.)*f(.3))
        assert p.arc==8. and p.shift==0.
        assert p.bounciness==f(.4) and p.friction==f(.6)
        assert p.stop_speed==100. and p.stop_on_floor_angle==30.
        assert p.drop_after_timeout_seconds is None

    phx=PLANE_PROFILES['phoenix_hot_hands_plane']
    assert phx.speed==1800. and phx.gravity==f(f(-2500.)*f(2.)) or (phx.speed==1800. and phx.gravity==f(f(-2500.)*f(.3)))
    assert phx.arc==8. and phx.shift==0.
    assert phx.bounciness==f(.4) and phx.friction==f(.6)
    assert phx.stop_speed==100. and phx.stop_on_floor_angle==30.
    assert phx.drop_after_timeout_seconds==1.5
    assert phx.drop_gravity==f(f(-2500.)*f(2.))

    v_cloud=PLANE_PROFILES['viper_poison_cloud_plane']
    assert v_cloud.speed==1800. and v_cloud.gravity==f(f(-2500.)*f(.3))
    assert v_cloud.arc==8. and v_cloud.shift==0.
    assert v_cloud.bounciness==f(.4) and v_cloud.friction==f(.6)
    assert v_cloud.stop_speed==100. and v_cloud.stop_on_floor_angle==44.76508331298828

    clove=PLANE_PROFILES['clove_meddle_plane']
    assert clove.speed==2900. and clove.gravity==f(f(-2500.)*f(.45))
    assert clove.arc==8. and clove.shift==0.
    assert clove.bounciness==f(.35) and clove.friction==f(.65)
    assert clove.stop_speed==200. and clove.stop_on_floor_angle==30.

    vyse=PLANE_PROFILES['vyse_razorvine_plane']
    assert vyse.speed==2900. and vyse.gravity==f(f(-2500.)*f(.45))
    assert vyse.arc==8. and vyse.shift==0.
    assert vyse.bounciness==f(.35) and vyse.friction==f(.65)
    assert vyse.stop_speed==200. and vyse.stop_on_floor_angle==30.

    for fade_key in ('fade_seize_plane','fade_haunt_plane'):
        fade=PLANE_PROFILES[fade_key]
        assert fade.speed==1800. and fade.gravity==f(f(-2500.)*f(.3))
        assert fade.arc==8. and fade.shift==0.
        assert fade.bounciness==f(.4) and fade.friction==f(.6)
        assert fade.stop_speed==100. and fade.stop_on_floor_angle==44.76508331298828
        assert fade.drop_after_timeout_seconds==1.5
        assert fade.drop_gravity==f(f(-2500.)*f(2.7))

    raze=PLANE_PROFILES['raze_paint_shells_plane']
    assert raze.speed==1800. and raze.gravity==f(f(-2500.)*f(.3))
    assert raze.arc==8. and raze.shift==0.
    assert raze.bounciness==f(.4) and raze.friction==f(.6)
    assert raze.stop_speed==100. and raze.stop_on_floor_angle is None
    assert raze.drop_after_timeout_seconds is None
    assert raze.fuse_seconds==2.

    raze_u=PLANE_PROFILES['raze_paint_shells_underhand_plane']
    assert raze_u.speed==630. and raze_u.gravity==f(f(-2500.)*f(.3))
    assert raze_u.arc==35. and raze_u.shift==35.
    assert raze_u.bounciness==f(.4) and raze_u.friction==f(.6)
    assert raze_u.stop_speed==100. and raze_u.stop_on_floor_angle is None
    assert raze_u.drop_after_timeout_seconds is None
    assert raze_u.fuse_seconds==2.

    for h_key in ('harbor_cove_plane','miks_pulse_plane'):
        hp=PLANE_PROFILES[h_key]
        assert hp.speed==2900. and hp.gravity==f(f(-2500.)*f(.45))
        assert hp.arc==8. and hp.shift==0.
        assert hp.bounciness==f(.35) and hp.friction==f(.65)
        assert hp.stop_speed==200. and hp.stop_on_floor_angle==30.
        assert hp.drop_after_timeout_seconds is None

    wp=PLANE_PROFILES['waylay_c_plane']
    assert wp.speed==2900. and wp.gravity==f(f(-2500.)*f(.45))
    assert wp.arc==8. and wp.shift==8.
    assert wp.bounciness==f(.35) and wp.friction==f(.65)
    assert wp.stop_speed==200. and wp.stop_on_floor_angle==30.
    assert wp.drop_after_timeout_seconds==1.0
    assert wp.drop_gravity==f(f(-2500.)*f(2.5))

    # UProjectileStopOnFloorComponent::OnEntranceHit (0x1478D1940)
    assert floor_surface_stop((0.,0.,1.),30.,True,True) is True
    assert floor_surface_stop((1.,0.,0.),30.,True,True) is False
    assert floor_surface_stop((0.,0.,1.),30.,False,True) is False
    assert floor_surface_stop((0.,0.,1.),30.,True,False) is False

@pytest.mark.parametrize('pitch',[-60.,-15.,0.,20.,45.])
def test_viper_snake_bite_matches_brimstone_first_contact_and_stops_on_floor(pitch):
    from core.molotov_plane import predict_ability_plane
    brim=predict_ability_plane(pitch,0.,'brimstone_molotov_plane')
    viper=predict_ability_plane(pitch,0.,'viper_snake_bite_plane')
    assert viper.status is PlaneStatus.READY
    assert len(viper.contacts)==1
    assert viper.contacts[0].position==pytest.approx(brim.contacts[0].position,abs=1e-7)
    assert viper.distance_m==pytest.approx(brim.first_contact_distance_m,abs=1e-7)
    assert viper.distance_m==pytest.approx(viper.first_contact_distance_m,abs=1e-9)
    assert viper.contacts[0].reflected_velocity==(0.,0.,0.)
    assert viper.contacts[0].radius_after==0.
    if len(brim.contacts)>1:
        assert brim.distance_m > viper.distance_m + 1.0

@pytest.mark.parametrize('pitch',[-45.,-10.,0.,15.,35.,60.])
def test_killjoy_kayo_and_gekko_share_class2_flight_and_stop_on_first_floor_hit(pitch):
    from core.molotov_plane import predict_ability_plane
    kj=predict_ability_plane(pitch,0.,'killjoy_nanoswarm_plane')
    kayo=predict_ability_plane(pitch,0.,'kayo_fragment_plane')
    gekko=predict_ability_plane(pitch,0.,'gekko_mosh_pit_plane')
    for res in (kj,kayo,gekko):
        assert res.status is PlaneStatus.READY
        assert len(res.contacts)==1
        assert res.distance_m==pytest.approx(res.first_contact_distance_m,abs=1e-9)
    assert kj.distance_m==pytest.approx(kayo.distance_m,abs=1e-7)
    assert kayo.distance_m==pytest.approx(gekko.distance_m,abs=1e-9)
    # Killjoy stops via UProjectileBounceComponent (StopThreshold=99999.0 -> radius_after=1.0)
    # while KAY/O and Gekko stop via UProjectileStopOnFloorComponent (Priority=1 -> radius_after=0.0)
    assert kj.contacts[0].radius_after==1.
    assert kayo.contacts[0].radius_after==0.
    assert gekko.contacts[0].radius_after==0.

def test_phoenix_hot_hands_drops_vertically_after_1_5s_timeout():
    from core.molotov_plane import predict_ability_plane
    # Below +6.3 deg on flat ground, flight time < 1.5s so Phoenix matches KAY/O & Gekko
    for pitch in (-45.,-15.,0.):
        phx=predict_ability_plane(pitch,0.,'phoenix_hot_hands_plane')
        kayo=predict_ability_plane(pitch,0.,'kayo_fragment_plane')
        assert phx.flight_time < 1.5
        assert phx.distance_m==pytest.approx(kayo.distance_m,abs=1e-9)

    # Above +10 deg, flight time exceeds 1.5s; Comp_Projectile_DropAfterTimeout_C zeroes
    # horizontal velocity at 1.5s (192 ticks of 1/128s) and drops straight down with 2.0x gravity.
    from core.native_projectile.launch import adjust_launch
    for pitch in (20.,35.,50.):
        phx=predict_ability_plane(pitch,0.,'phoenix_hot_hands_plane')
        kayo=predict_ability_plane(pitch,0.,'kayo_fragment_plane')
        assert phx.status is PlaneStatus.READY
        assert len(phx.contacts)==1
        assert phx.flight_time > 1.5
        assert phx.distance_m < kayo.distance_m - 3.0
        theta = math.radians(pitch)
        launch = adjust_launch((0.,0.,176.15),(math.cos(theta),0.,math.sin(theta)),8.0,0.0)
        expected_x_m = (launch.origin[0] + launch.direction[0] * 1800.0 * 1.5) / 100.0
        assert phx.distance_m==pytest.approx(expected_x_m,rel=1e-6)
        assert phx.contacts[0].incoming_velocity[0]==0.
        assert phx.contacts[0].incoming_velocity[1]==0.
        assert phx.contacts[0].incoming_velocity[2] < -1000.

def test_all_ground_aoe_plane_abilities_work_in_controller_and_ui(survey_controller,qt_app):
    from core.molotov_plane import PLANE_ABILITY_KEYS
    from core import ballistics
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c=survey_controller
    c.update_config(mode='physics')
    overlay=OverlayWindow(c)
    window=MainWindow(c,overlay)
    try:
        c.calibrate(25.)
        for key in PLANE_ABILITY_KEYS:
            idx=window.ability_selector.findData(key)
            assert idx>=0
            window.ability_selector.setCurrentIndex(idx)
            assert c.config['active_ability']==key
            assert c.config['throw_mode']=='standing'
            assert c.distance_meters is not None and c.distance_meters > 0
            assert c.first_contact_distance_meters is not None
            assert ballistics.calculate_lineup(25.,key,'Ascent',139.,throw_mode='running')==(None,None)
    finally:
        window.close()
        overlay.close()

def test_kayo_knife_and_sova_bolt_profiles_match_13_09_bolt_tuning():
    import struct
    from core.molotov_plane import (
        PLANE_PROFILES,
        eval_rich_curve_linear_f32,
        HUNTER_ARC_BY_CHARGE,
        HUNTER_SHIFT_BY_CHARGE,
        HUNTER_SPEED_BY_CHARGE,
        HUNTER_GRAVITY_BY_CHARGE,
        HUNTER_BOUNCINESS_BY_CHARGE,
        HUNTER_FRICTION_BY_CHARGE,
        HUNTER_SPEED_BY_PITCH,
        HUNTER_GRAVITY_BY_PITCH,
        predict_ability_plane,
    )
    f=lambda x:struct.unpack('<f',struct.pack('<f',x))[0]
    kayo=PLANE_PROFILES['kayo_knife_plane']
    assert kayo.speed==4125. and kayo.base_gravity_scale==f(.15)
    assert kayo.arc==1. and kayo.shift==1.
    assert kayo.initial_radius==1. and kayo.after_bounce_radius==1.
    assert kayo.maximum_range==50000.
    assert kayo.throw_offset_x==0. and kayo.use_bolt_tuning is True
    assert kayo.default_charge_pct==f(2.*f(.3333))
    assert kayo.max_bounces==0

    # Verify FRichCurve::Eval (0x1442C8060 -> 0x1442B6950) at KAY/O charge = 0.6665999889373779f
    c_kayo=kayo.default_charge_pct
    assert eval_rich_curve_linear_f32(HUNTER_ARC_BY_CHARGE,c_kayo)==pytest.approx(1.3335,abs=1e-5)
    assert eval_rich_curve_linear_f32(HUNTER_SHIFT_BY_CHARGE,c_kayo)==pytest.approx(5.3336,abs=1e-5)
    assert eval_rich_curve_linear_f32(HUNTER_SPEED_BY_CHARGE,c_kayo)==pytest.approx(0.886644,abs=1e-5)
    assert eval_rich_curve_linear_f32(HUNTER_GRAVITY_BY_CHARGE,c_kayo)==pytest.approx(1.6668,abs=1e-5)
    assert eval_rich_curve_linear_f32(HUNTER_BOUNCINESS_BY_CHARGE,c_kayo)==pytest.approx(0.58332,abs=1e-5)
    assert eval_rich_curve_linear_f32(HUNTER_FRICTION_BY_CHARGE,c_kayo)==pytest.approx(0.41668,abs=1e-5)
    assert eval_rich_curve_linear_f32(HUNTER_SPEED_BY_PITCH,0.)==1.
    assert eval_rich_curve_linear_f32(HUNTER_GRAVITY_BY_PITCH,-30.)==1.
    assert eval_rich_curve_linear_f32(HUNTER_SPEED_BY_PITCH,89.5)==.5
    assert eval_rich_curve_linear_f32(HUNTER_GRAVITY_BY_PITCH,89.5)==f(1.2)

    for key in ('sova_recon_plane','sova_shock_plane'):
        sova=PLANE_PROFILES[key]
        assert sova.speed==4125. and sova.base_gravity_scale==f(.15)
        assert sova.arc==1. and sova.shift==1.
        assert sova.initial_radius==0. and sova.after_bounce_radius==0.
        assert sova.throw_offset_x==30. and sova.use_bolt_tuning is True
        assert sova.default_charge_pct is None

    # KAY/O knife sticks on first contact (Priority=1 UProjectileStickComponent)
    r_kayo=predict_ability_plane(15.,0.,'kayo_knife_plane')
    assert r_kayo.status is PlaneStatus.READY
    assert len(r_kayo.contacts)==1
    assert r_kayo.distance_m==pytest.approx(r_kayo.first_contact_distance_m,abs=1e-9)
    assert r_kayo.contacts[0].position[2]==pytest.approx(1.,abs=1e-7)

    # Sova Recon & Shock bolts match identically across all 4 charge levels and 3 bounce counts
    dists_0_bounce=[]
    for charge in (0,1,2,3):
        recon=predict_ability_plane(15.,0.,'sova_recon_plane',sova_charge=charge,bounces=0)
        shock=predict_ability_plane(15.,0.,'sova_shock_plane',sova_charge=charge,bounces=0)
        assert recon.status is PlaneStatus.READY
        assert len(recon.contacts)==1
        assert recon.distance_m==pytest.approx(shock.distance_m,abs=1e-9)
        assert recon.distance_m==pytest.approx(recon.first_contact_distance_m,abs=1e-9)
        dists_0_bounce.append(recon.distance_m)
    assert dists_0_bounce[0] < dists_0_bounce[1] < dists_0_bounce[2] < dists_0_bounce[3]

    # Sova bounces=0, 1, 2 produce 1, 2, 3 contacts with strictly increasing horizontal distance
    r_b0=predict_ability_plane(-15.,0.,'sova_recon_plane',sova_charge=1,bounces=0)
    r_b1=predict_ability_plane(-15.,0.,'sova_recon_plane',sova_charge=1,bounces=1)
    r_b2=predict_ability_plane(-15.,0.,'sova_recon_plane',sova_charge=1,bounces=2)
    assert len(r_b0.contacts)==1 and len(r_b1.contacts)==2 and len(r_b2.contacts)==3
    assert r_b1.first_contact_distance_m==pytest.approx(r_b0.distance_m,abs=1e-9)
    assert r_b2.first_contact_distance_m==pytest.approx(r_b0.distance_m,abs=1e-9)
    assert r_b0.distance_m < r_b1.distance_m < r_b2.distance_m

def test_sova_plane_charge_and_bounce_controls_in_ui(survey_controller,qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c=survey_controller
    c.update_config(mode='physics')
    overlay=OverlayWindow(c)
    window=MainWindow(c,overlay)
    try:
        c.calibrate(10.)
        window.ability_selector.setCurrentIndex(window.ability_selector.findData('sova_recon_plane'))
        assert not window.sova_frame.isHidden()
        d_c0_b0=c.distance_meters
        window.sova_charge_group.button(2).click()
        window.sova_charge_group.idClicked.emit(2)
        assert c.config['sova_charge']==2
        d_c2_b0=c.distance_meters
        assert d_c2_b0 > d_c0_b0 + 10.
        window.sova_bounce_group.button(1).click()
        window.sova_bounce_group.idClicked.emit(1)
        assert c.config['sova_bounces']==1
        d_c2_b1=c.distance_meters
        assert d_c2_b1 > d_c2_b0 + 2.
        assert c.first_contact_distance_meters==pytest.approx(d_c2_b0,abs=1e-9)
    finally:
        window.close()
        overlay.close()

@pytest.mark.parametrize('pitch',[-45.,-15.,0.,20.,45.])
def test_cypher_deadlock_sage_plane_trajectories_and_landing(pitch):
    from core.molotov_plane import predict_ability_plane
    # Sage Slow Orb has identical physics to Viper Snake Bite on flat horizontal ground
    sage=predict_ability_plane(pitch,0.,'sage_slow_orb_plane')
    viper=predict_ability_plane(pitch,0.,'viper_snake_bite_plane')
    assert sage.status is PlaneStatus.READY
    assert len(sage.contacts)==1
    assert sage.distance_m==pytest.approx(viper.distance_m,abs=1e-7)
    assert sage.contacts[0].position==pytest.approx(viper.contacts[0].position,abs=1e-7)

    # Deadlock GravNet shares Speed 1800, Gravity 0.3, Arc 8, Shift 0 with KAY/O FRAG & Gekko Mosh
    deadlock=predict_ability_plane(pitch,0.,'deadlock_gravnet_plane')
    kayo=predict_ability_plane(pitch,0.,'kayo_fragment_plane')
    assert deadlock.status is PlaneStatus.READY
    assert len(deadlock.contacts)==1
    assert deadlock.distance_m==pytest.approx(kayo.distance_m,abs=1e-7)
    assert deadlock.contacts[0].position==pytest.approx(kayo.contacts[0].position,abs=1e-7)

    # Cypher Cyber Cage has Speed 2000, Gravity 0.7, Arc 8, Shift 0; drops shorter than Deadlock GravNet
    cypher=predict_ability_plane(pitch,0.,'cypher_cage_plane')
    assert cypher.status is PlaneStatus.READY
    assert len(cypher.contacts)==1
    assert cypher.distance_m==pytest.approx(cypher.first_contact_distance_m,abs=1e-9)
    if pitch >= 0.:
        assert cypher.distance_m < deadlock.distance_m

@pytest.mark.parametrize('pitch',[-45.,-15.,0.,20.,45.])
def test_viper_clove_vyse_fade_trajectories_and_landing(pitch):
    from core.molotov_plane import predict_ability_plane
    # Viper Poison Cloud shares Speed 1800, Gravity 0.3, Arc 8, Shift 0 with Deadlock GravNet and KAY/O FRAG
    v_cloud=predict_ability_plane(pitch,0.,'viper_poison_cloud_plane')
    deadlock=predict_ability_plane(pitch,0.,'deadlock_gravnet_plane')
    assert v_cloud.status is PlaneStatus.READY
    assert len(v_cloud.contacts)==1
    assert v_cloud.distance_m==pytest.approx(deadlock.distance_m,abs=1e-7)
    assert v_cloud.contacts[0].position==pytest.approx(deadlock.contacts[0].position,abs=1e-7)

    # Clove Meddle and Vyse Razorvine have identical trajectory (Speed 2900, Gravity 0.45, Arc 8, Shift 0)
    clove=predict_ability_plane(pitch,0.,'clove_meddle_plane')
    vyse=predict_ability_plane(pitch,0.,'vyse_razorvine_plane')
    assert clove.status is PlaneStatus.READY
    assert vyse.status is PlaneStatus.READY
    assert len(clove.contacts)==1 and len(vyse.contacts)==1
    assert clove.distance_m==pytest.approx(vyse.distance_m,abs=1e-9)
    assert clove.contacts[0].position==pytest.approx(vyse.contacts[0].position,abs=1e-9)

    # Fade Seize and Fade Haunt share Speed 1800, Gravity 0.3, Arc 8, Shift 0 with 1.5s timeout and 2.7x drop gravity
    f_seize=predict_ability_plane(pitch,0.,'fade_seize_plane')
    f_haunt=predict_ability_plane(pitch,0.,'fade_haunt_plane')
    assert f_seize.status is PlaneStatus.READY
    assert f_haunt.status is PlaneStatus.READY
    assert len(f_seize.contacts)==1 and len(f_haunt.contacts)==1
    assert f_seize.distance_m==pytest.approx(f_haunt.distance_m,abs=1e-9)
    # Below pitch where flight time < 1.5s, Fade matches Viper Poison Cloud exactly
    if f_seize.flight_time < 1.5:
        assert f_seize.distance_m==pytest.approx(v_cloud.distance_m,abs=1e-7)
    else:
        # After 1.5s divebomb, Fade drops shorter than Viper Poison Cloud
        assert f_seize.distance_m < v_cloud.distance_m

@pytest.mark.parametrize('pitch',[-45.,-15.,0.,20.,45.])
def test_raze_harbor_miks_waylay_trajectories_and_landing(pitch):
    from core.molotov_plane import predict_ability_plane
    # Harbor Cove and Miks Pulse share identical fast canister trajectory & stop on floor
    harbor=predict_ability_plane(pitch,0.,'harbor_cove_plane')
    miks=predict_ability_plane(pitch,0.,'miks_pulse_plane')
    deadlock=predict_ability_plane(pitch,0.,'deadlock_gravnet_plane')
    sage=predict_ability_plane(pitch,0.,'sage_slow_orb_plane')
    waylay=predict_ability_plane(pitch,0.,'waylay_c_plane')
    for r in (harbor,miks,waylay):
        assert r.status is PlaneStatus.READY
        assert len(r.contacts)==1
        assert r.distance_m==pytest.approx(r.first_contact_distance_m,abs=1e-9)
    assert harbor.distance_m==pytest.approx(miks.distance_m,abs=1e-9)
    assert harbor.contacts[0].position==pytest.approx(miks.contacts[0].position,abs=1e-9)
    # Waylay C (Saturate) has a 1.0s maximum air-time before dropping straight down (divebomb)
    if pitch <= -15.:
        # Hits ground in < 1.0s, matches Sage Slow Orb / Brimstone standard 2900 / 0.45 physics
        assert waylay.distance_m==pytest.approx(sage.first_contact_distance_m,abs=1e-7)
        assert waylay.contacts[0].position==pytest.approx(sage.contacts[0].position,abs=1e-7)
    else:
        # Reaches 1.0s timeout in mid-air and divebombs straight down
        assert waylay.distance_m < sage.first_contact_distance_m

    # Raze Paint Shells has Speed 1800, Gravity 0.3, Arc 8, Shift 0, Fuse 2.0s
    raze=predict_ability_plane(pitch,0.,'raze_paint_shells_plane')
    deadlock=predict_ability_plane(pitch,0.,'deadlock_gravnet_plane')
    assert raze.status is PlaneStatus.READY
    if pitch <= 0.:
        # Hits ground before or at 2.0s fuse timer; first contact matches Deadlock GravNet
        assert raze.first_contact_distance_m==pytest.approx(deadlock.first_contact_distance_m,abs=1e-7)
        assert raze.contacts[0].position==pytest.approx(deadlock.contacts[0].position,abs=1e-7)
        if pitch == 0.:
            # Bounces once then explodes at t=2.0s (~24.67m)
            assert raze.distance_m > raze.first_contact_distance_m + 1.0
            assert raze.distance_m==pytest.approx(24.67,abs=0.2)
            assert raze.flight_time==pytest.approx(2.0,abs=1e-3)
    else:
        # Pitches > 10° have flight time to floor > 2.0s -> Airburst explosion at t=2.0s!
        assert raze.flight_time==pytest.approx(2.0,abs=1e-3)
        if pitch == 45.:
            # Airburst projected to floor is ~23.25m (instead of >50m without fuse)
            assert raze.distance_m==pytest.approx(23.25,abs=0.2)
        elif pitch == 20.:
            assert raze.distance_m==pytest.approx(32.10,abs=0.2)

    # Raze Underhand Lob (Right click): Speed 630, Arc 35, Shift 35, Fuse 2.0s
    raze_u=predict_ability_plane(pitch,0.,'raze_paint_shells_underhand_plane')
    assert raze_u.status is PlaneStatus.READY
    assert raze_u.distance_m is not None
    assert raze_u.distance_m < 15.0


