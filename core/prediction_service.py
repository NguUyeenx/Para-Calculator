"""Immutable presentation snapshots over the unchanged mathematical kernels."""
from dataclasses import dataclass
from functools import lru_cache
from core.ballistics import calculate_lineup, meters_to_minimap_pixels, resolve_sova_charge_bars
from core.molotov_plane import PLANE_ABILITY_KEYS, predict_ability_plane


@dataclass(frozen=True)
class PredictionInputs:
    pitch_deg: float
    ability_key: str
    map_name: str
    circle_radius_px: float
    delta_z: float = 0.0
    minimap_zoom: float = 1.0
    sova_charge: int = 0
    hold_sec: float | None = None
    bounces: int = 0
    throw_mode: str = 'standing'


@dataclass(frozen=True)
class PredictionSnapshot:
    distance_m: float | None = None
    distance_px: float | None = None
    first_contact_m: float | None = None
    first_contact_px: float | None = None
    flight_time: float | None = None
    status: str = 'unavailable'
    charge_bars: int = 0
    hold_sec: float | None = None


class PredictionService:
    @staticmethod
    @lru_cache(maxsize=256)
    def evaluate(inputs: PredictionInputs) -> PredictionSnapshot:
        charge = resolve_sova_charge_bars(inputs.sova_charge, inputs.hold_sec)
        common = dict(charge_bars=charge, hold_sec=inputs.hold_sec)
        if inputs.ability_key in PLANE_ABILITY_KEYS:
            if inputs.throw_mode != 'standing':
                return PredictionSnapshot(status='unsupported', **common)
            result = predict_ability_plane(inputs.pitch_deg, inputs.delta_z, inputs.ability_key,
                                          sova_charge=charge, bounces=inputs.bounces)
            def pixels(distance):
                return None if distance is None else meters_to_minimap_pixels(
                    distance, inputs.map_name, inputs.circle_radius_px, inputs.minimap_zoom)
            return PredictionSnapshot(result.distance_m, pixels(result.distance_m),
                result.first_contact_distance_m, pixels(result.first_contact_distance_m),
                result.flight_time if result.distance_m is not None else None,
                result.status.value, **common)
        meters, pixels = calculate_lineup(**vars(inputs))
        return PredictionSnapshot(meters, pixels, status='ready' if meters is not None else 'unavailable', **common)
