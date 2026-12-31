"""Survey state machine owned by Qt's main thread."""

from copy import deepcopy
from contextlib import contextmanager
from core.settings_service import SettingsService
from core.prediction_service import PredictionInputs, PredictionSnapshot, PredictionService
from dataclasses import dataclass
from datetime import datetime, timezone

from PyQt6.QtCore import QObject, pyqtSignal

from core.pitch_tracker import PitchTracker
from core.survey import SurveyModel, empty_survey, make_sample, validate_geometry
from core.survey_defaults import validate_settings
from core.profiles import validate_catalog, active_profile, new_profile
from core.spike_timer import SpikeTimer


@dataclass(frozen=True)
class PendingThrow:
    pitch: float
    geometry: dict
    captured_at: str
    profile_id: str


class SurveyController(QObject):
    changed = pyqtSignal()
    game_settings_sync_requested = pyqtSignal()
    minimap_setup_requested = pyqtSignal()
    running_changed = pyqtSignal(bool)
    mark_requested = pyqtSignal()
    error = pyqtSignal(str)
    notice = pyqtSignal(str)
    ability_cycled = pyqtSignal(str, str, str)
    quick_menu_toggled = pyqtSignal()

    def __init__(self, store):
        super().__init__()
        self.store = store
        config, self.catalog = store.load_profiles()
        self.settings_service = SettingsService(store, config, self)
        self.settings_service.save_failed.connect(self.error)
        self.prediction_service = PredictionService()
        self._frame_prediction = None
        self.model = SurveyModel(active_profile(self.catalog)['survey'])
        if 'mode' not in self.config:
            self.config['mode'] = 'physics'
        from core.ballistics import NATIVE_CAMERA_PITCH_MIN, NATIVE_CAMERA_PITCH_MAX
        is_phys = self.config.get('mode', 'physics') == 'physics'
        self.tracker = PitchTracker(
            self.config['sensitivity'],
            min_pitch=NATIVE_CAMERA_PITCH_MIN if is_phys else -90.0,
            max_pitch=NATIVE_CAMERA_PITCH_MAX if is_phys else 90.0,
        )
        self.spike = SpikeTimer(self.config['spike'])
        self.spike_capture_status = 'Tự nhận diện đang tắt'
        self.spike_monitor = None
        self.game_settings_status = 'Bấm Đồng bộ setting game để đọc giá trị đã lưu.'
        self.game_settings_busy = False
        self.game_settings_profiles = ()
        self.game_settings_monitor = None
        self.minimap_setup = None
        self.minimap_setup_busy = False
        self.minimap_setup_status = 'Thử nghiệm: minimap tròn, xoay và giữ người chơi ở tâm. Nhận diện thành công sẽ tự áp dụng.'
        self.running = False
        self.survey_active = False
        self.calibrated = False
        self.marking = False
        self.pending = None
        self.native = None
        self._left_down = False
        self._left_down_time = None
        self.current_hold_sec = None
        self._display = ('', 0, 0)

    @property
    def config(self):
        return self.settings_service.config

    def prediction_snapshot(self):
        if self._frame_prediction is not None:
            return self._frame_prediction
        if not self.calibrated:
            return PredictionSnapshot(status='uncalibrated')
        self.update_hold_tracking()
        if self.config.get('mode') != 'physics':
            return PredictionSnapshot(distance_px=self.model.predict(self.pitch) if self.compatible else None,
                                      status='survey')
        c = self.config
        return self.prediction_service.evaluate(PredictionInputs(
            self.pitch, c['active_ability'], c['active_map'], c['circle_radius'],
            c['target_elevation'], c['minimap_zoom'], c['sova_charge'],
            self.current_hold_sec, c['sova_bounces'], c['throw_mode']))

    @contextmanager
    def prediction_frame(self):
        previous = self._frame_prediction
        self._frame_prediction = self.prediction_snapshot()
        try:
            yield self._frame_prediction
        finally:
            self._frame_prediction = previous

    def hotkey_binding(self, action):
        requested = self.config['hotkeys'].get(action, '')
        service = getattr(self.native, 'binding_service', None)
        if service is not None and service.last_result is not None:
            requested = service.last_result.active.get(action, '')
        return requested

    def hotkey_hint(self, action):
        return self.hotkey_binding(action) or 'nút tương ứng trong ứng dụng'

    @property
    def pitch(self):
        return self.tracker.pitch

    @property
    def profile_id(self):
        return self.catalog['active_profile_id']

    @property
    def profile_name(self):
        return active_profile(self.catalog)['name']

    @property
    def sample_target(self):
        return active_profile(self.catalog)['target_samples']

    def _guard_profile_change(self):
        if self.pending is not None or self.marking:
            raise ValueError('Hoàn tất hoặc hủy lần ném đang chờ trước khi đổi profile')

    def _commit_catalog(self, catalog):
        checked = validate_catalog(catalog)
        model = SurveyModel(active_profile(checked)['survey'])
        self.store.save_profiles(checked)
        self.catalog, self.model = checked, model

    def _save_model(self, model):
        catalog = deepcopy(self.catalog)
        active_profile(catalog)['survey'] = model.data
        self._commit_catalog(catalog)

    def create_profile(self, name):
        self._guard_profile_change()
        catalog = deepcopy(self.catalog)
        profile = new_profile(name)
        catalog['profiles'].append(profile)
        catalog['active_profile_id'] = profile['id']
        self._commit_catalog(catalog)
        self.survey_active = False
        self.changed.emit()
        self.notice.emit(f'Đã tạo profile {self.profile_name}; bộ mẫu đang trống')
        return self.profile_id

    def select_profile(self, identifier):
        if identifier == self.profile_id:
            return
        self._guard_profile_change()
        catalog = deepcopy(self.catalog)
        catalog['active_profile_id'] = identifier
        self._commit_catalog(catalog)
        self.survey_active = False
        self.changed.emit()
        self.notice.emit(f'Đã chuyển sang {self.profile_name}; khảo sát đang dừng')

    def cycle_profile(self):
        profiles = self.catalog['profiles']
        index = next(i for i, profile in enumerate(profiles) if profile['id'] == self.profile_id)
        self.select_profile(profiles[(index + 1) % len(profiles)]['id'])

    def cycle_bounce(self):
        current = int(self.config.get('sova_bounces', 0))
        next_bounce = (current + 1) % 3
        self.update_config(sova_bounces=next_bounce)

    def select_ability(self, ability_key):
        from core.molotov_plane import PLANE_ABILITY_KEYS
        changes = {'active_ability': ability_key}
        if ability_key in PLANE_ABILITY_KEYS:
            changes['throw_mode'] = 'standing'
        self.update_config(**changes)

    def cycle_agent_ability(self):
        from core.tactical_catalog import (
            get_agent_for_ability,
            get_abilities_for_agent,
            ABILITY_CATALOG,
            get_agent_info,
        )
        current_ability = self.config.get('active_ability', 'brimstone_molotov_plane')
        agent = get_agent_for_ability(current_ability)
        abilities = get_abilities_for_agent(agent)
        if len(abilities) > 1:
            keys = [a.key for a in abilities]
            try:
                curr_idx = keys.index(current_ability)
            except ValueError:
                curr_idx = 0
            next_key = keys[(curr_idx + 1) % len(keys)]
            self.select_ability(next_key)
            self.notice.emit(f'Đã chuyển sang {next_key}')

            ab_info = ABILITY_CATALOG.get(next_key)
            ag_info = get_agent_info(agent)
            title = f"[{agent.upper()}] {ab_info.name_en if ab_info else next_key}"
            subtitle = ab_info.name_vi if ab_info else ""
            color = ag_info.accent_color if ag_info else "#00f5c4"
            self.ability_cycled.emit(title, subtitle, color)

    def rename_profile(self, identifier, name):
        self._guard_profile_change()
        catalog = deepcopy(self.catalog)
        profile = next((p for p in catalog['profiles'] if p['id'] == identifier), None)
        if profile is None:
            raise ValueError('Profile không tồn tại')
        profile['name'] = name
        self._commit_catalog(catalog)
        self.changed.emit()

    def delete_profile(self, identifier):
        self._guard_profile_change()
        catalog = deepcopy(self.catalog)
        if len(catalog['profiles']) == 1:
            raise ValueError('Cần giữ ít nhất một profile')
        profile = next((p for p in catalog['profiles'] if p['id'] == identifier), None)
        if profile is None:
            raise ValueError('Profile không tồn tại')
        self.store.archive_profile(profile)
        catalog['profiles'] = [p for p in catalog['profiles'] if p['id'] != identifier]
        if catalog['active_profile_id'] == identifier:
            catalog['active_profile_id'] = catalog['profiles'][0]['id']
        self._commit_catalog(catalog)
        self.survey_active = False
        self.changed.emit()

    def set_sample_target(self, target):
        catalog = deepcopy(self.catalog)
        active_profile(catalog)['target_samples'] = target
        self._commit_catalog(catalog)
        self.changed.emit()

    @property
    def geometry(self):
        return {key: self.config[key] for key in ('center_x', 'center_y', 'circle_radius')} | {
            'monitor_name': self._display[0], 'physical_width': self._display[1],
            'physical_height': self._display[2]}

    @property
    def compatible(self):
        if self.config.get('mode') == 'physics':
            return True
        samples = self.model.data['samples']
        return not samples or samples[0]['geometry'] == self.geometry

    def handle_mouse_button(self, button: int, is_down: bool):
        import time
        if button == 1:
            if is_down:
                self._left_down = True
                self._left_down_time = time.perf_counter()
            else:
                self._left_down = False
                self._left_down_time = None
                self.current_hold_sec = None
                self.changed.emit()

    def update_hold_tracking(self):
        import time
        if self._left_down and self._left_down_time is not None:
            self.current_hold_sec = time.perf_counter() - self._left_down_time
            return True
        return False

    @property
    def distance(self):
        return self.prediction_snapshot().distance_px


    @property
    def distance_meters(self):
        return self.prediction_snapshot().distance_m


    @property
    def first_contact_distance_meters(self):
        return self.prediction_snapshot().first_contact_m


    @property
    def first_contact_distance(self):
        return self.prediction_snapshot().first_contact_px


    @property
    def flight_time(self):
        return self.prediction_snapshot().flight_time


    @property
    def prediction_status(self):
        if self.config.get('mode') == 'physics':
            from core.molotov_plane import PLANE_ABILITY_KEYS, predict_ability_plane, PlaneStatus
            from core.ballistics import resolve_sova_charge_bars
            active_ab = self.config.get('active_ability')
            map_name = self.config.get('active_map', 'Ascent')
            if active_ab in PLANE_ABILITY_KEYS:
                if self.config.get('throw_mode', 'standing') != 'standing':
                    return 'Bộ giải hỗ trợ tư thế đứng ném'
                if not self.calibrated:
                    return f'Cần đồng bộ góc ngắm (Nhìn kịch chân dùng {self.hotkey_hint("calibrate_down")})'
                result = self.prediction_snapshot()
                if result.status == PlaneStatus.UNREACHABLE.value:
                    return 'Không tới cao độ đã chọn'
                if result.distance_m is None:
                    return 'Góc ngoài tầm tính toán'
                t_str = f" · Thời gian bay: {result.flight_time:.1f}s" if result.flight_time is not None else ""
                return f"Sẵn sàng · {map_name} · Điểm rơi: {result.distance_m:.1f} m{t_str}"
            if not self.calibrated:
                binding = self.hotkey_hint('calibrate_down')
                return f'Nhìn xuống kịch chân → {binding} để đồng bộ góc ngắm'
            dist_m = self.distance_meters or 0.0
            return f"Sẵn sàng · {map_name} · {dist_m:.1f} m"

        if not self.compatible:
            return 'Cấu hình minimap khác phiên đã đo'
        if not self.calibrated:
            if self.model.ready:
                binding = self.config['hotkeys']['calibrate_down'] or 'nút −90° ở Căn chỉnh'
                return (f'Đã nạp {len(self.model.data["samples"])} lần đo · nhìn xuống hết → {binding} '
                        'để đồng bộ góc; không cần khảo sát lại')
            return 'Cần hiệu chuẩn góc ngắm'
        if not self.model.ready:
            return f'Đã đo {len(self.model.data["samples"])} / 5 · cần ít nhất 3 góc khác nhau'
        if self.distance is None:
            low, high = self.model.coverage
            return f'Góc chưa được đo · vùng {low:+.1f}° đến {high:+.1f}°'
        return 'Nội suy từ điểm rơi bạn đã đo'

    def set_display(self, name, physical_size):
        display = (name, round(physical_size[0]), round(physical_size[1]))
        if display == self._display:
            return
        if self._display[0]:
            self.spike.reset_if_idle()
            self.pending = None
            self.survey_active = False
            self.calibrated = False
            self.notice.emit('Màn hình đã thay đổi; đã dừng khảo sát và hủy lần ném đang chờ. Hãy hiệu chuẩn lại.')
        self._display = display
        self.changed.emit()

    def update_config(self, persist=True, **changes):
        if ('game_settings_directory' in changes
                and changes['game_settings_directory'] != self.config['game_settings_directory']):
            changes = {**changes, 'game_settings_profile': ''}
        protected = {'center_x', 'center_y', 'circle_radius', 'monitor_name', 'sensitivity'}
        if (self.pending is not None or self.marking) and any(
                key in protected and value != self.config[key] for key, value in changes.items()):
            raise ValueError('Hoàn tất hoặc hủy lần ném đang chờ trước khi đổi cấu hình')
        merged_config = dict(self.config)
        for k, v in changes.items():
            if k == 'appearance' and isinstance(v, dict) and isinstance(merged_config.get('appearance'), dict):
                merged_config['appearance'] = {**merged_config['appearance'], **v}
            elif k == 'spike' and isinstance(v, dict) and isinstance(merged_config.get('spike'), dict):
                merged_config['spike'] = {**merged_config['spike'], **v}
            else:
                merged_config[k] = v
        candidate = validate_settings(merged_config)
        reset_fields = ('enabled','roi_center_x','roi_top','roi_width','roi_height','foreground_keyword')
        if candidate['monitor_name'] != self.config['monitor_name'] or any(
                candidate['spike'][key] != self.config['spike'][key] for key in reset_fields):
            self.spike.reset_if_idle()
        if abs(float(candidate['sensitivity']) - float(self.config['sensitivity'])) > 1e-9:
            self.calibrated = False
            self.survey_active = False
        self.settings_service.apply(candidate, persist=persist)
        self.spike.configure(candidate['spike'])
        self.tracker.sensitivity = candidate['sensitivity']
        from core.ballistics import NATIVE_CAMERA_PITCH_MIN, NATIVE_CAMERA_PITCH_MAX
        is_phys = self.config.get('mode', 'physics') == 'physics'
        self.tracker.set_bounds(
            NATIVE_CAMERA_PITCH_MIN if is_phys else -90.0,
            NATIVE_CAMERA_PITCH_MAX if is_phys else 90.0,
        )
        self.changed.emit()

    def update_spike(self, **changes):
        self.update_config(spike={**self.config['spike'], **changes})

    def calibrate(self, pitch):
        if self.pending is not None or self.marking:
            raise ValueError('Hoàn tất hoặc hủy lần ném đang chờ trước khi hiệu chuẩn lại')
        self.tracker.calibrate(pitch)
        self.calibrated = True
        self.changed.emit()
        self.notice.emit(f'Đã hiệu chuẩn góc {self.pitch:+.1f}°')

    def handle_delta(self, dy):
        if (self.running or self.survey_active) and not self.marking:
            self.tracker.apply_delta(dy)

    def set_running(self, running):
        self.running = bool(running)
        self.running_changed.emit(self.running)
        self.changed.emit()

    def set_survey_active(self, active):
        if self.marking:
            raise ValueError('Hãy đóng cửa sổ đánh dấu trước')
        if active:
            if not self.calibrated:
                raise ValueError(f'Hãy hiệu chuẩn góc bằng {self.hotkey_hint("calibrate_down")} trước khi khảo sát')
            if not self.compatible:
                raise ValueError('Minimap khác dữ liệu đã đo. Khôi phục cấu hình hoặc bắt đầu phiên mới.')
            validate_geometry(self.geometry)
            self.update_config(mode='survey')
            self.tracker.set_bounds(-90.0, 90.0)
        else:
            self.pending = None
        self.survey_active = bool(active)
        self.changed.emit()

    def capture_throw(self):
        if not self.survey_active or self.pending is not None or self.marking:
            return
        if not self.calibrated:
            raise ValueError('Chưa hiệu chuẩn góc ngắm')
        if not self.compatible:
            raise ValueError('Minimap đã thay đổi; hãy khôi phục cấu hình hoặc bắt đầu phiên mới')
        geometry = validate_geometry(self.geometry)
        self.pending = PendingThrow(self.pitch, geometry, datetime.now(timezone.utc).isoformat(), self.profile_id)
        self.changed.emit()
        self.notice.emit(f'Đã ghi góc ném {self.pitch:+.2f}°. Giữ nguyên vị trí; dùng {self.hotkey_hint("mark_landing")} để đánh dấu điểm rơi.')

    def set_marking(self, marking):
        if marking and self.pending is None:
            raise ValueError('Chưa có lần ném để đánh dấu')
        self.marking = bool(marking)
        self.changed.emit()

    def confirm_landing(self, x, y):
        if self.pending is None:
            raise ValueError('Lần ném đang chờ đã bị hủy')
        if self.pending.profile_id != self.profile_id:
            raise ValueError('Lần ném này thuộc một profile khác')
        if self.pending.geometry != self.geometry:
            raise ValueError('Màn hình hoặc minimap đã đổi sau lần ném')
        sample = make_sample(self.pending.pitch, (x, y), self.pending.geometry, self.pending.captured_at)
        data = deepcopy(self.model.data)
        data['samples'].append(sample)
        model = SurveyModel(data)
        self._save_model(model)
        self.update_config(mode='survey')
        self.pending = None
        self.changed.emit()
        self.notice.emit(f'Đã lưu lần đo {len(model.data["samples"])}: {sample["pitch"]:+.2f}° → {sample["distance_px"]:.1f} px')

    def cancel_throw(self):
        if self.marking:
            return
        self.pending = None
        self.changed.emit()

    def remove_sample(self, identifier):
        if self.pending is not None or self.marking:
            raise ValueError('Hoàn tất hoặc hủy lần ném đang chờ trước')
        data = deepcopy(self.model.data)
        data['samples'] = [sample for sample in data['samples'] if sample['id'] != identifier]
        model = SurveyModel(data)
        self._save_model(model)
        self.changed.emit()

    def new_session(self):
        if self.marking:
            raise ValueError('Hãy đóng cửa sổ đánh dấu trước')
        if self.model.data['samples']:
            self.store.archive(self.model.data)
        self._save_model(SurveyModel(empty_survey()))
        self.pending = None
        self.survey_active = False
        self.changed.emit()

    def apply_bindings(self, bindings):
        settings = validate_settings({**self.config, 'hotkeys': bindings})
        if self.native is not None:
            report = self.native.replace_bindings(bindings)
            if report is not None and not report.applied:
                raise ValueError(report.message or 'Chưa áp dụng được phím tắt mới')
        self.settings_service.apply(settings)
        self.changed.emit()

    def save_settings(self):
        if not self.settings_service.flush():
            raise OSError(self.settings_service.last_error)
        self.notice.emit('Đã lưu thiết lập')


    def handle_action(self, action):
        try:
            if action in ('calibrate_zero', 'calibrate_down', 'calibrate_up'):
                from core.ballistics import NATIVE_CAMERA_PITCH_MIN, NATIVE_CAMERA_PITCH_MAX
                is_phys = self.config.get('mode', 'physics') == 'physics'
                self.tracker.set_bounds(
                    NATIVE_CAMERA_PITCH_MIN if is_phys else -90.0,
                    NATIVE_CAMERA_PITCH_MAX if is_phys else 90.0,
                )
                targets = {
                    'calibrate_zero': 0.0,
                    'calibrate_down': NATIVE_CAMERA_PITCH_MIN if is_phys else -90.0,
                    'calibrate_up': NATIVE_CAMERA_PITCH_MAX if is_phys else 90.0
                }
                self.calibrate(targets[action])
            elif action == 'capture_throw':
                self.capture_throw()
            elif action == 'mark_landing':
                if self.pending is None:
                    raise ValueError('Chưa ghi lần ném nào. Bật khảo sát rồi thực hiện thao tác ném trước.')
                if not self.marking:
                    self.mark_requested.emit()
            elif action == 'cancel_throw':
                self.cancel_throw()
            elif action == 'toggle_overlay':
                self.set_running(not self.running)
            elif action == 'toggle_calibration':
                self.update_config(calibration_mode=not self.config['calibration_mode'])
            elif action == 'next_profile':
                self.cycle_profile()
            elif action == 'cycle_bounce':
                self.cycle_bounce()
            elif action == 'cycle_ability':
                self.cycle_agent_ability()
            elif action == 'quick_menu':
                self.quick_menu_toggled.emit()
        except (OSError, ValueError, RuntimeError) as exc:
            self.error.emit(str(exc))
