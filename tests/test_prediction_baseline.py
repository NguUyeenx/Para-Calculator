"""Captured pre-refactor outputs are an invariant, not a gameplay accuracy claim."""
from dataclasses import asdict
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / 'tests/fixtures/prediction-baseline.json'


def encode(value):
    if isinstance(value, float):
        return {'float': value.hex()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    return value


def test_prediction_outputs_match_pre_modernization_capture():
    from core.ballistics import calculate_lineup, resolve_sova_charge_bars
    from core.molotov_plane import predict_ability_plane
    for index, case in enumerate(json.loads(BASELINE.read_text(encoding='utf-8'))['cases']):
        args = case['input']
        actual = {'lineup': calculate_lineup(**args)}
        if args['throw_mode'] == 'standing':
            plane = predict_ability_plane(args['pitch_deg'], args['delta_z'], args['ability_key'],
                sova_charge=resolve_sova_charge_bars(args['sova_charge'], args['hold_sec']), bounces=args['bounces'])
            actual['plane'] = {k: v for k, v in asdict(plane).items() if k != 'contacts'}
        assert encode(actual) == case['expected'], (index, args)


def test_protected_sources_match_captured_hashes():
    from scripts.verify_protected_sources import verify
    assert verify(ROOT) == []


def test_protected_source_check_rejects_a_modified_copy(tmp_path):
    import shutil
    from scripts.verify_protected_sources import verify
    data = json.loads(BASELINE.read_text(encoding='utf-8'))
    target = tmp_path / 'tests/fixtures'
    target.mkdir(parents=True)
    shutil.copy2(BASELINE, target / BASELINE.name)
    for name in data['protected_sha256']:
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, p)
    changed = tmp_path / 'core/ballistics.py'
    changed.write_bytes(changed.read_bytes() + b'\n# unexpected edit\n')
    assert verify(tmp_path) == ['core/ballistics.py']
