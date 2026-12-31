"""Project forward distance into physical pixels on a player-centered minimap."""

from dataclasses import dataclass
import math
import sys

from core.validation import number


@dataclass(frozen=True)
class Landing:
    x: float
    y: float
    distance_pixels: float
    visible_pixels: float
    aoe_radius_pixels: float
    out_of_bounds: bool


class MapConverter:
    @staticmethod
    def project(distance: float, config: dict, scale_factor: float, aoe_radius: float) -> Landing:
        # Cubic interpolation may exceed the largest measured sample.
        distance = number(distance, 'Distance', 0, sys.float_info.max)
        scale = number(config['base_px_per_meter'], 'Base scale', .001, 10000)
        scale *= number(scale_factor, 'Map scale', .001, 100)
        radius = number(config['circle_radius'], 'Circle radius', 1, 5000)
        x = number(config['center_x'], 'Center X', 0, 100000)
        y = number(config['center_y'], 'Center Y', 0, 100000)
        aoe = number(aoe_radius, 'AoE radius', 0, 100)
        pixels = distance * scale
        if not math.isfinite(pixels):
            pixels = sys.float_info.max
        visible = min(radius, pixels)
        return Landing(x, y - visible, pixels, visible, aoe * scale, pixels > radius)
