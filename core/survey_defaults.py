"""Settings for measured trajectory surveys and profile switching."""
from copy import deepcopy

RETICLE_SIZES = {'cross':10,'ring':8,'dot':3,'diamond':9,
                 'x':10,'square':8,'triangle':10,'ring_dot':8}

SURVEY_BINDINGS = {'calibrate_zero': 'Alt+1', 'calibrate_down': 'Alt+2',
    'calibrate_up': 'Alt+3', 'capture_throw': 'Mouse1', 'mark_landing': 'Alt+5',
    'cancel_throw': 'Alt+6', 'toggle_overlay': 'Alt+F8', 'toggle_calibration': 'Alt+F9'}
LEGACY_SURVEY_ACTIONS = frozenset(SURVEY_BINDINGS)
PRE_BOUNCE_SURVEY_ACTIONS = frozenset(SURVEY_BINDINGS | {'next_profile': 'Alt+4'})
SURVEY_BINDINGS['next_profile'] = 'Alt+4'
SURVEY_BINDINGS['cycle_bounce'] = 'Alt+B'
SURVEY_BINDINGS['cycle_ability'] = 'Alt+]'
SURVEY_BINDINGS['quick_menu'] = 'Alt+M'
PRE_ABILITY_SURVEY_ACTIONS = frozenset(SURVEY_BINDINGS.keys() - {'cycle_ability', 'quick_menu'})
PRE_QUICK_MENU_SURVEY_ACTIONS = frozenset(SURVEY_BINDINGS.keys() - {'quick_menu'})


DEFAULT_APPEARANCE = {
    'theme_color': '#00f5c4',
    'opacity': 0.85,
    'reticle_style': 'cross',
    'reticle_sizes': dict(RETICLE_SIZES),
    'show_guide_line': True,
    'show_distance_tag': True,
    'show_status_hud': True,
    'show_ability_toast': True,
}
RETICLE_STYLES = tuple(RETICLE_SIZES)


def survey_settings():
    from core.spike_timer import default_spike_settings
    return {'schema_version': 1, 'sensitivity': .35, 'center_x': 240.0,
            'center_y': 232.0, 'circle_radius': 139.0, 'monitor_name': '',
            'calibration_mode': False, 'hotkeys': dict(SURVEY_BINDINGS),
            'game_settings_profile': '', 'game_settings_directory': '',
            'spike': default_spike_settings(),
            'mode': 'physics',
            'active_map': 'Ascent',
            'active_ability': 'brimstone_molotov_plane',
            'target_elevation': 0.0,
            'minimap_zoom': 1.0,
            'sova_charge': 0,
            'sova_bounces': 0,
            'throw_mode': 'standing',
            'drawer_side': 'left',
            'appearance': deepcopy(DEFAULT_APPEARANCE)}


def validate_settings(data):
    from core.bindings import validate_bindings
    from core.validation import number
    if not isinstance(data, dict):
        raise ValueError('Thiết lập phải là một đối tượng JSON')
    result = survey_settings()
    result.update(data)
    from core.game_settings import _PROFILE
    # Retire the old automatic-sync flag, including previously saved True values.
    result.pop('game_settings_sync', None)
    from pathlib import Path
    directory = result['game_settings_directory']
    if (not isinstance(directory, str) or len(directory) > 4096 or '\x00' in directory
            or (directory and not Path(directory).is_absolute())):
        raise ValueError('Thư mục cấu hình game phải là đường dẫn tuyệt đối hợp lệ')
    profile = result['game_settings_profile']
    if not isinstance(profile, str) or (profile and not _PROFILE.fullmatch(profile)):
        raise ValueError('Nguồn setting game không hợp lệ')
    if type(result['schema_version']) is not int or result['schema_version'] != 1:
        raise ValueError('Không hỗ trợ phiên bản thiết lập này')
    for key, low, high in [('sensitivity', .001, 100), ('center_x', 0, 100000),
                         ('center_y', 0, 100000), ('circle_radius', 1, 5000),
                         ('target_elevation', -100.0, 100.0), ('minimap_zoom', 0.1, 5.0),
                         ('sova_charge', 0, 3), ('sova_bounces', 0, 2)]:
        if key in result:
            result[key] = number(result[key], key, low, high)
    result['sova_charge'] = int(result['sova_charge'])
    result['sova_bounces'] = int(result['sova_bounces'])
    if result.get('mode') not in ('physics', 'survey'):
        result['mode'] = 'physics'
    if result.get('throw_mode') not in ('standing', 'walking', 'running', 'jump_throw', 'run_jump_throw'):
        result['throw_mode'] = 'standing'
    if result.get('drawer_side') not in ('left', 'right'):
        result['drawer_side'] = 'left'
    if not isinstance(result.get('active_map'), str) or not result['active_map']:
        result['active_map'] = 'Ascent'
    if not isinstance(result.get('active_ability'), str) or not result['active_ability']:
        result['active_ability'] = 'brimstone_molotov_plane'
    if not isinstance(result['monitor_name'], str) or type(result['calibration_mode']) is not bool:
        raise ValueError('Màn hình hoặc chế độ căn chỉnh không hợp lệ')
    if not isinstance(result['hotkeys'], dict):
        raise ValueError('Danh sách phím tắt không hợp lệ')
    result['hotkeys'] = dict(result['hotkeys'])
    # Automatically prune unknown keys and populate any missing keys for seamless upgrades
    from core.bindings import parse_binding
    result['hotkeys'] = {k: v for k, v in result['hotkeys'].items() if k in SURVEY_BINDINGS}
    for act, default_val in SURVEY_BINDINGS.items():
        if act not in result['hotkeys']:
            desired = parse_binding(default_val)
            occupied = any(parse_binding(value) == desired for value in result['hotkeys'].values())
            result['hotkeys'][act] = '' if occupied else default_val
    validate_bindings(result['hotkeys'])
    from core.spike_timer import validate_spike_settings
    result['spike'] = validate_spike_settings(result['spike'])

    # Appearance validation
    raw_app = result.get('appearance')
    app = deepcopy(DEFAULT_APPEARANCE)
    if isinstance(raw_app, dict):
        import re
        c = raw_app.get('theme_color')
        if isinstance(c, str) and re.match(r'^#(?:[0-9a-fA-F]{3}){1,2}$', c):
            app['theme_color'] = c.lower() if len(c) == 7 else f"#{c[1]*2}{c[2]*2}{c[3]*2}".lower()
        op = raw_app.get('opacity')
        if isinstance(op, (int, float)) and 0.30 <= float(op) <= 1.0:
            app['opacity'] = round(float(op), 2)
        rs = raw_app.get('reticle_style')
        if rs in RETICLE_STYLES:
            app['reticle_style'] = rs
        sizes=raw_app.get('reticle_sizes')
        if isinstance(sizes,dict):
            for style,value in sizes.items():
                if style in RETICLE_SIZES and type(value) is int and 1<=value<=32:
                    app['reticle_sizes'][style]=value
        for k in ('show_guide_line', 'show_distance_tag', 'show_status_hud', 'show_ability_toast'):
            if k in raw_app:
                app[k] = bool(raw_app[k])
    result['appearance'] = app
    return result
