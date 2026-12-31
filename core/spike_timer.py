"""Monotonic estimates starting at the first recognized Spike icon."""

from copy import deepcopy
import time

from core.validation import number

SPIKE_DURATION = 45.0
SPIKE_RESET_DELAY = 5.0
FULL_DEFUSE = 7.0
HALF_DEFUSE = 3.5


def default_spike_settings():
    return {'enabled': False, 'orange_at': 10.0, 'red_at': 4.0,
            'roi_center_x': .5, 'roi_top': 15 / 1080,
            'roi_width': 96 / 1080, 'roi_height': 88 / 1080,
            'hud_x': .5, 'hud_y': .135, 'match_threshold': .69,
            'foreground_keyword': 'VALORANT'}


def validate_spike_settings(data):
    if not isinstance(data, dict):
        raise ValueError('Thiết lập Spike phải là một đối tượng')
    result = default_spike_settings()
    result.update(deepcopy(data))
    if type(result['enabled']) is not bool:
        raise ValueError('Bật nhận diện Spike phải là true hoặc false')
    for field, low, high in [('orange_at', .1, 44.9), ('red_at', .1, 44.8),
        ('roi_center_x', .05, .95), ('roi_top', 0, .9), ('roi_width', .02, .5),
        ('roi_height', .02, .3), ('hud_x', 0, 1), ('hud_y', 0, 1), ('match_threshold', .4, .98)]:
        result[field] = number(result[field], field, low, high)
    if result['red_at'] >= result['orange_at']:
        raise ValueError('Ngưỡng đỏ phải nhỏ hơn ngưỡng cam; cả hai dưới 45 giây')
    if result['roi_top'] + result['roi_height'] > 1:
        raise ValueError('Vùng nhận diện Spike phải nằm trong màn hình')
    keyword = result['foreground_keyword']
    if not isinstance(keyword, str) or not keyword.strip() or len(keyword) > 80:
        raise ValueError('Từ khóa tiêu đề game cần 1–80 ký tự')
    result['foreground_keyword'] = keyword.strip()
    return result


class SpikeTimer:
    def __init__(self, config=None):
        self.config = validate_spike_settings(config or {})
        self.reset()

    def reset(self):
        self.state = 'waiting'
        self.started_at = None
        self.armed = False
        self._clock_since = None
        self._clock_last = None

    def reset_if_idle(self):
        """Keep the countdown and its five-second hold across context changes."""
        self.advance()
        if self.started_at is None:
            self.reset()

    def advance(self, now=None):
        now = time.monotonic() if now is None else now
        if self.started_at is not None and now-self.started_at >= SPIKE_DURATION+SPIKE_RESET_DELAY:
            self.reset()

    def configure(self, config):
        self.config = validate_spike_settings(config)

    def pause_observations(self):
        # Time keeps running; no unseen frame can count toward evidence.
        self._clock_since = self._clock_last = None
        if self.started_at is None:
            self.armed = False
            if self.state == 'armed':
                self.state = 'waiting'

    def observe(self, kind, now=None):
        now = time.monotonic() if now is None else now
        self.advance(now)
        if self.started_at is not None:
            return  # No observations can interrupt countdown or five-second hold.
        if kind == 'clock':
            if self._clock_since is None or self._clock_last is None or now-self._clock_last > .35:
                self._clock_since = now
            elif now - self._clock_since >= .5:
                self.started_at = None
                self.armed = True
                self.state = 'armed'
            self._clock_last = now
            return
        self._clock_since = self._clock_last = None
        if kind == 'planted':
            if self.started_at is not None:
                return  # Same plant stays latched until round clock or reset.
            self.started_at = now
            self.armed = False
            self.state = 'active'
            return

    def remaining(self, now=None):
        if self.started_at is None:
            return None
        now = time.monotonic() if now is None else now
        return max(0.0, SPIKE_DURATION - max(0.0, now - self.started_at))

    def color(self, now=None):
        remaining = self.remaining(now)
        if remaining is None:
            return 'muted'
        if remaining <= self.config['red_at']:
            return 'red'
        if remaining <= self.config['orange_at']:
            return 'orange'
        return 'green'

    @property
    def status(self):
        remaining = self.remaining()
        if remaining == 0:
            return 'Đã hết 45 giây · tự về chờ sau 5 giây'
        return {'waiting': 'Chờ biểu tượng Spike đạt ngưỡng nhận diện',
                'armed': 'Sẵn sàng · chờ Spike được đặt',
                'active': 'Đếm đủ 45 giây · không phụ thuộc icon'}[self.state]
