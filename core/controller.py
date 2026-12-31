"""Single-threaded application state shared by the dashboard and overlay."""

from copy import deepcopy

from PyQt6.QtCore import QObject, pyqtSignal

from core.map_converter import MapConverter
from core.pitch_tracker import PitchTracker
from core.storage import JsonStore, validate_config, validate_maps
from core.trajectory_engine import TrajectoryEngine
from core.validation import number


class AppController(QObject):
    changed = pyqtSignal()
    running_changed = pyqtSignal(bool)
    error = pyqtSignal(str)
    notice = pyqtSignal(str)
    trajectories_saved = pyqtSignal()

    def __init__(self, store: JsonStore):
        super().__init__()
        self.store = store
        bundle = store.load()
        self.config = bundle.config
        self.maps = bundle.maps
        self.engine = TrajectoryEngine(bundle.trajectories)
        self.tracker = PitchTracker(self.config['sensitivity'])
        self.running = False
        self.native = None
        self.trajectories_dirty = False

    @property
    def pitch(self):
        return self.tracker.pitch

    @property
    def profile_key(self):
        return self.config['active_trajectory']

    @property
    def profile(self):
        return self.engine.profiles[self.profile_key]

    @property
    def scale_factor(self):
        return self.maps['maps'][self.config['active_map']]['scale_factor']

    @property
    def distance(self):
        return self.engine.distance(self.profile_key, self.pitch)

    @property
    def landing(self):
        return MapConverter.project(self.distance, self.config, self.scale_factor,
                                    self.profile['aoe_radius_m'])

    def update_config(self, **changes):
        candidate = deepcopy(self.config)
        candidate.update(changes)
        candidate = validate_config(candidate)
        self.tracker.sensitivity = candidate['sensitivity']
        self.config = candidate
        self.changed.emit()

    def select_map(self, name: str):
        self.update_config(active_map=name)

    def select_profile(self, key: str):
        self.update_config(active_trajectory=key)

    def set_map_scale(self, factor: float):
        candidate = deepcopy(self.maps)
        candidate['maps'][self.config['active_map']]['scale_factor'] = factor
        self.maps = validate_maps(candidate)
        self.changed.emit()

    def cycle_profile(self):
        keys = list(self.engine.profiles)
        self.select_profile(keys[(keys.index(self.profile_key) + 1) % len(keys)])

    def set_running(self, running: bool):
        running = bool(running)
        if running == self.running:
            return
        self.running = running
        self.running_changed.emit(running)
        self.changed.emit()
        if running:
            self.notice.emit('Overlay active. Calibrate pitch after switching to your game.')

    def handle_delta(self, dy: int):
        if self.running:
            self.tracker.apply_delta(dy)

    def calibrate(self, pitch: float):
        self.tracker.calibrate(pitch)
        self.changed.emit()
        self.notice.emit(f'Pitch calibrated to {self.pitch:+.1f}°')

    def handle_action(self, action: str):
        if action in ('calibrate_zero', 'calibrate_down', 'calibrate_up'):
            self.calibrate({'calibrate_zero': 0, 'calibrate_down': -90, 'calibrate_up': 90}[action])
        elif action == 'cycle_profile':
            self.cycle_profile()
        elif action == 'toggle_overlay':
            self.set_running(not self.running)
        elif action == 'toggle_calibration':
            self.update_config(calibration_mode=not self.config['calibration_mode'])

    def update_trajectory(self, key: str, points, radius: float):
        radius = number(radius, 'AoE radius', 0, 100)
        self.engine.update_points(key, points)
        profile = self.engine.profiles[key]
        profile['aoe_radius_m'] = radius
        profile['source'] = 'User edited data; verify against in-game measurements'
        self.trajectories_dirty = True
        self.changed.emit()

    def save_trajectories(self):
        self.store.save_trajectories(self.engine.data)
        self.trajectories_dirty = False
        self.trajectories_saved.emit()
        self.changed.emit()
        self.notice.emit('Trajectory data saved')

    def apply_bindings(self, bindings: dict):
        candidate = validate_config({**self.config, 'hotkeys': bindings})
        if self.native is not None:
            self.native.replace_bindings(bindings)
        self.config = candidate
        self.changed.emit()

    def save_settings(self):
        self.store.save_config(self.config)
        self.store.save_maps(self.maps)
        self.notice.emit('Settings and map scales saved')
