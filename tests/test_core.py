import copy
import json
import math

import numpy as np
import pytest


def test_pitch_uses_relative_counts_and_saturates():
    from core.pitch_tracker import PitchTracker
    tracker = PitchTracker(0.35)
    tracker.apply_delta(-100)
    assert tracker.pitch == pytest.approx(2.45)
    tracker.apply_delta(-100000)
    assert tracker.pitch == 90
    tracker.apply_delta(10)
    assert tracker.pitch == pytest.approx(89.755)
    tracker.apply_delta(100000)
    assert tracker.pitch == -90
    tracker.calibrate(0)
    assert tracker.pitch == 0


@pytest.mark.parametrize('value', [float('nan'), float('inf'), -1, 0, True])
def test_pitch_rejects_invalid_sensitivity(value):
    from core.pitch_tracker import PitchTracker
    with pytest.raises(ValueError):
        PitchTracker(value)


def test_default_groups_maps_and_synthetic_provenance():
    from core.defaults import default_trajectories, default_maps
    from core.trajectory_engine import TrajectoryEngine
    data = default_trajectories()
    assert len(data['profiles']) == 7
    assert len(default_maps()['maps']) == 12
    engine = TrajectoryEngine(data)
    for key, profile in data['profiles'].items():
        assert 'synthetic' in profile['source'].lower()
        points = np.array(profile['points'])
        peak = points[np.argmax(points[:, 1]), 0]
        assert 30 <= peak <= 45
        assert engine.distance(key, -90) == pytest.approx(0)
        assert engine.distance(key, 90) == pytest.approx(0, abs=1e-9)
        for angle, distance in points:
            assert engine.distance(key, angle) == pytest.approx(distance)


def test_spline_updates_atomically_and_rejects_duplicate_or_nan():
    from core.defaults import default_trajectories
    from core.trajectory_engine import TrajectoryEngine
    engine = TrajectoryEngine(default_trajectories())
    key = 'standard_trajectory'
    engine.update_points(key, [[-90, 0], [0, 20], [90, 0]])
    assert engine.distance(key, 0) == 20
    for bad in ([[ -90, 0], [0, 5], [0, 6], [90, 0]],
                [[-90, 0], [0, math.nan], [90, 0]],
                [[-80, 0], [0, 5], [90, 0]],
                [[-90, 0], [0, -1], [90, 0]]):
        with pytest.raises(ValueError):
            engine.update_points(key, bad)
        assert engine.distance(key, 0) == 20
    assert engine.distance(key, -120) == pytest.approx(0)
    with pytest.raises(ValueError):
        engine.distance(key, math.nan)


def test_projection_keeps_true_distance_but_clamps_marker():
    from core.defaults import default_config
    from core.map_converter import MapConverter
    config = default_config()
    result = MapConverter.project(100, config, 2, 4)
    assert result.distance_pixels == pytest.approx(904)
    assert result.x == 240
    assert result.y == 232 - 139
    assert result.out_of_bounds
    assert result.aoe_radius_pixels == pytest.approx(36.16)
    near = MapConverter.project(10, config, 1, 2)
    assert near.y == pytest.approx(186.8)
    assert not near.out_of_bounds


def test_store_creates_roundtrips_and_preserves_corrupt_file(tmp_path):
    from core.storage import JsonStore, DataError
    store = JsonStore(tmp_path)
    bundle = store.load()
    bundle.config['sensitivity'] = 0.42
    store.save_config(bundle.config)
    assert store.load().config['sensitivity'] == 0.42
    target = tmp_path / 'maps.json'
    target.write_text('{broken', encoding='utf-8')
    with pytest.raises(DataError, match='maps.json'):
        store.load()
    assert target.read_text(encoding='utf-8') == '{broken'
    assert not list(tmp_path.glob('*.tmp'))


def test_invalid_save_does_not_replace_good_data(tmp_path):
    from core.storage import JsonStore
    store = JsonStore(tmp_path)
    bundle = store.load()
    target = tmp_path / 'config.json'
    before = target.read_bytes()
    invalid = copy.deepcopy(bundle.config)
    invalid['base_px_per_meter'] = math.nan
    with pytest.raises(ValueError):
        store.save_config(invalid)
    assert target.read_bytes() == before


def test_missing_config_fields_receive_defaults_but_wrong_types_rejected(tmp_path):
    from core.storage import JsonStore, DataError
    store = JsonStore(tmp_path)
    store.load()
    target = tmp_path / 'config.json'
    target.write_text(json.dumps({'schema_version': 1, 'sensitivity': 0.5}), encoding='utf-8')
    assert store.load().config['center_x'] == 240
    target.write_text(json.dumps({'sensitivity': '0.5'}), encoding='utf-8')
    with pytest.raises(DataError):
        store.load()


def test_finite_spline_overshoot_can_be_projected_without_crashing():
    from core.defaults import default_config, default_trajectories
    from core.trajectory_engine import TrajectoryEngine
    from core.map_converter import MapConverter
    engine = TrajectoryEngine(default_trajectories())
    engine.update_points('standard_trajectory', [[-90, 0], [0, 0], [.001, 1], [90, 0]])
    distance = engine.distance('standard_trajectory', 30)
    assert distance > 10000
    result = MapConverter.project(distance, default_config(), 1, 4)
    assert result.out_of_bounds
    assert result.y == 93


def test_numerically_degenerate_spline_is_rejected_atomically():
    from core.defaults import default_trajectories
    from core.trajectory_engine import TrajectoryEngine
    engine = TrajectoryEngine(default_trajectories())
    before = engine.distance('standard_trajectory', 0)
    with pytest.raises(ValueError, match='(stable|finite|small|numerical)'):
        engine.update_points('standard_trajectory', [[-90, 0], [0, 0], [1e-310, 1], [90, 0]])
    assert engine.distance('standard_trajectory', 0) == before
