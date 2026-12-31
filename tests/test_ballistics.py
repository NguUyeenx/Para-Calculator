import math
import pytest
from core.ballistics import (
    MAP_DATA, ABILITY_PROFILES, VALORANT_CAMERA_PITCH_MIN, VALORANT_CAMERA_PITCH_MAX,
    clamp_pitch, flight_time, horizontal_distance_meters, meters_to_minimap_pixels,
    calculate_lineup
)


def test_clamp_pitch():
    assert clamp_pitch(-90.0) == VALORANT_CAMERA_PITCH_MIN
    assert clamp_pitch(90.0) == VALORANT_CAMERA_PITCH_MAX
    assert clamp_pitch(0.0) == 0.0
    assert clamp_pitch(35.5) == 35.5


def test_flight_time_and_distance_flat_ground():
    v0 = 27.80  # Heavy molly
    # Looking horizontally (0 degrees) from eye height 1.62m:
    # 0.5 * 9.81 * t^2 = 1.62 => t = sqrt(2 * 1.62 / 9.81) = 0.5746 s
    t_0 = flight_time(0.0, v0)
    assert math.isclose(t_0, math.sqrt(2 * 1.62 / 9.81), rel_tol=1e-3)
    d_0 = horizontal_distance_meters(0.0, v0)
    assert math.isclose(d_0, v0 * t_0, rel_tol=1e-3)
    assert 15.0 < d_0 < 17.0

    # Looking at 45 degrees: should be close to max range ~79m
    d_45 = horizontal_distance_meters(45.0, v0)
    assert 78.0 < d_45 < 81.0

    # Looking straight down (-88.5): should land near 0m
    d_down = horizontal_distance_meters(-88.5, v0)
    assert 0.0 <= d_down < 1.0


def test_elevation_impact():
    v0 = 27.80
    pitch = 35.0
    d_flat = horizontal_distance_meters(pitch, v0, delta_z=0.0)
    
    # Target on a box 1.6m higher: landing distance must be strictly shorter!
    d_high = horizontal_distance_meters(pitch, v0, delta_z=1.60)
    assert d_high < d_flat
    assert d_flat - d_high > 1.5  # Significant difference

    # Target in a pit 2.0m lower: landing distance must be strictly longer!
    d_low = horizontal_distance_meters(pitch, v0, delta_z=-2.0)
    assert d_low > d_flat


def test_map_minimap_scaling():
    # 50 meters on Ascent (radius 71.43m) vs Bind (radius 84.75m):
    # Same circle radius in pixels (e.g. 200px)
    circle_px = 200.0
    px_ascent = meters_to_minimap_pixels(50.0, 'Ascent', circle_px, minimap_zoom=1.0)
    px_bind = meters_to_minimap_pixels(50.0, 'Bind', circle_px, minimap_zoom=1.0)

    # Bind has a larger radar radius, so 50 meters should take fewer pixels on Bind than on Ascent!
    assert px_bind < px_ascent
    # Ratio should match radius ratio:
    ratio = px_ascent / px_bind
    expected_ratio = MAP_DATA['Bind']['radius_m'] / MAP_DATA['Ascent']['radius_m']
    assert math.isclose(ratio, expected_ratio, rel_tol=1e-3)


def test_calculate_lineup_all_abilities():
    for key, profile in ABILITY_PROFILES.items():
        dist_m, dist_px = calculate_lineup(35.0, key, 'Ascent', 229.0)
        assert 0.0 < dist_m <= profile['max_range_m'] * 1.05
        assert dist_px > 0.0


def test_sova_bow_charge_tiers():
    from core.ballistics import sova_bow_distance
    
    # 0 Bars (Tap)
    d0_max = sova_bow_distance(30.0, charge_level=0)
    assert math.isclose(d0_max, 42.0, abs_tol=0.2)
    d0_0 = sova_bow_distance(0.0, charge_level=0)
    assert 20.0 <= d0_0 <= 22.0

    # 1 Bar
    d1_max = sova_bow_distance(30.0, charge_level=1)
    assert math.isclose(d1_max, 72.0, abs_tol=0.2)
    d1_0 = sova_bow_distance(0.0, charge_level=1)
    assert 28.0 <= d1_0 <= 31.0

    # 2 Bars
    d2_max = sova_bow_distance(30.0, charge_level=2)
    assert math.isclose(d2_max, 129.0, abs_tol=0.2)
    d2_0 = sova_bow_distance(0.0, charge_level=2)
    assert 41.0 <= d2_0 <= 44.0

    # 3 Bars (Full Charge)
    d3_max = sova_bow_distance(30.0, charge_level=3)
    assert math.isclose(d3_max, 256.0, abs_tol=0.2)
    d3_0 = sova_bow_distance(0.0, charge_level=3)
    assert 74.0 <= d3_0 <= 78.0

    # Hold time discrete levels
    assert math.isclose(sova_bow_distance(30.0, hold_sec=0.10), 42.0, abs_tol=0.2)
    assert math.isclose(sova_bow_distance(30.0, hold_sec=0.50), 72.0, abs_tol=0.2)
    assert math.isclose(sova_bow_distance(30.0, hold_sec=0.90), 129.0, abs_tol=0.2)
    assert math.isclose(sova_bow_distance(30.0, hold_sec=1.25), 256.0, abs_tol=0.2)


def test_movement_throw_modes_monotonicity():
    from core.ballistics import THROW_MODES
    abilities = ['heavy_molly', 'standard_throw', 'cypher_cage', 'kayo_knife', 'sova_bow']
    for ab in abilities:
        d_stand = horizontal_distance_meters(35.0, ab, throw_mode='standing')
        d_walk = horizontal_distance_meters(35.0, ab, throw_mode='walking')
        d_run = horizontal_distance_meters(35.0, ab, throw_mode='running')
        d_jump = horizontal_distance_meters(35.0, ab, throw_mode='jump_throw')
        d_rjt = horizontal_distance_meters(35.0, ab, throw_mode='run_jump_throw')

        assert d_stand < d_walk, f"{ab}: walk {d_walk} should exceed standing {d_stand}"
        assert d_walk < d_run, f"{ab}: run {d_run} should exceed walking {d_walk}"
        assert d_run < d_jump, f"{ab}: jump-throw {d_jump} should exceed running {d_run}"
        assert d_jump < d_rjt, f"{ab}: run-jump-throw {d_rjt} should exceed jump-throw {d_jump}"


def test_movement_downward_pitch():
    # Looking down at feet should always land at feet regardless of movement mode
    for mode in ['standing', 'walking', 'running', 'jump_throw', 'run_jump_throw']:
        d_down = horizontal_distance_meters(-90.0, 'heavy_molly', throw_mode=mode)
        assert d_down == 0.0


def test_calculate_lineup_with_throw_mode():
    dist_m_stand, dist_px_stand = calculate_lineup(35.0, 'heavy_molly', 'Ascent', 229.0, throw_mode='standing')
    dist_m_rjt, dist_px_rjt = calculate_lineup(35.0, 'heavy_molly', 'Ascent', 229.0, throw_mode='run_jump_throw')
    assert dist_m_rjt > dist_m_stand * 1.5
    assert dist_px_rjt > dist_px_stand * 1.5
