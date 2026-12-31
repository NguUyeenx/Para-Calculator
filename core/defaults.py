"""Starter data. Distances and radii are illustrative, not game measurements."""

import math

MAP_NAMES = ('Ascent', 'Bind', 'Breeze', 'Fracture', 'Haven', 'Icebox',
             'Lotus', 'Pearl', 'Split', 'Sunset', 'Abyss', 'Corrode')
PROFILE_INFO = {
    'standard_trajectory': ('Standard trajectory', 48, 4.0,
        ['Killjoy Nanoswarm', 'Viper Snake Bite', 'Deadlock GravNet', 'Gekko Mosh Pit',
         'KAY/O FRAG/ment', 'Clove Meddle', 'Iso', 'Phoenix']),
    'heavy_molly': ('Heavy molly', 60, 4.5, ['Brimstone Incendiary', 'Viper Poison Cloud']),
    'cypher_smoke': ('Cypher smoke', 22, 3.5, ['Cypher Cyber Cage']),
    'sova_arrow_0': ('Sova arrow · tap', 32, 0.0, ['Sova Bow (0 bar / tap)']),
    'sova_arrow_1': ('Sova arrow · 1 bar', 55, 0.0, ['Sova Bow (1 bar charge)']),
    'sova_arrow_2': ('Sova arrow · 2 bars', 80, 0.0, ['Sova Bow (2 bars charge)']),
    'sova_arrow_3_kayo_knife': ('Sova full / KAY/O knife', 110, 0.0,
        ['Sova Bow (3 bars full charge)', 'KAY/O ZERO/point knife']),
}
DEFAULT_BINDINGS = {'calibrate_zero': 'Alt+1', 'calibrate_down': 'Alt+2',
                    'calibrate_up': 'Alt+3', 'cycle_profile': 'Alt+4',
                    'toggle_overlay': 'Alt+F8', 'toggle_calibration': 'Alt+F9'}


def default_config() -> dict:
    return {'schema_version': 1, 'sensitivity': 0.350, 'center_x': 240.0,
            'center_y': 232.0, 'circle_radius': 139.0, 'base_px_per_meter': 4.52,
            'active_map': 'Icebox', 'active_trajectory': 'standard_trajectory',
            'monitor_name': '', 'calibration_mode': False,
            'hotkeys': dict(DEFAULT_BINDINGS)}


def default_maps() -> dict:
    return {'schema_version': 1,
            'maps': {name: {'scale_factor': 1.0} for name in MAP_NAMES}}


def default_trajectories() -> dict:
    profiles = {}
    # t^2(1-t) has its maximum at t=2/3, corresponding to +30 degrees.
    for key, (name, peak, radius, abilities) in PROFILE_INFO.items():
        points = []
        for angle in range(-90, 91, 10):
            t = (angle + 90) / 180
            distance = peak * t * t * (1 - t) / (4 / 27)
            points.append([angle, round(distance, 3)])
        profiles[key] = {'name': name, 'abilities': list(abilities),
                         'aoe_radius_m': radius,
                         'source': 'Synthetic starter curve; not empirically measured',
                         'points': points}
    return {'schema_version': 1, 'profiles': profiles}
