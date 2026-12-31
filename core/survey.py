"""Measured pixel distances only; no invented endpoints or extrapolation."""

from copy import deepcopy
from datetime import datetime, timezone
import math
from uuid import uuid4

import numpy as np
from scipy.interpolate import PchipInterpolator

from core.validation import number

TARGET_SAMPLES = 5
ANGLE_BIN_DEGREES = .25


def empty_survey():
    return {'schema_version': 1, 'samples': []}


def validate_geometry(value):
    if not isinstance(value, dict):
        raise ValueError('Thiếu thông tin minimap của lần ném')
    result = {}
    for key, low, high in [('center_x', 0, 100000), ('center_y', 0, 100000),
                         ('circle_radius', 1, 5000), ('physical_width', 1, 100000),
                         ('physical_height', 1, 100000)]:
        result[key] = number(value.get(key), key, low, high)
    if not isinstance(value.get('monitor_name'), str) or not value['monitor_name']:
        raise ValueError('Chưa xác định được màn hình để khảo sát')
    result['monitor_name'] = value['monitor_name']
    x, y, r = result['center_x'], result['center_y'], result['circle_radius']
    if x - r < 0 or y - r < 0 or x + r > result['physical_width'] or y + r > result['physical_height']:
        raise ValueError('Vòng minimap phải nằm trọn trong màn hình đã chọn')
    return result


def make_sample(pitch, landing, geometry, captured_at=None):
    pitch = number(pitch, 'Pitch', -90, 90)
    geometry = validate_geometry(geometry)
    if not isinstance(landing, (list, tuple)) or len(landing) != 2:
        raise ValueError('Điểm rơi cần hai tọa độ')
    x = number(landing[0], 'Landing X', 0, geometry['physical_width'])
    y = number(landing[1], 'Landing Y', 0, geometry['physical_height'])
    distance = math.hypot(x - geometry['center_x'], y - geometry['center_y'])
    if distance > geometry['circle_radius'] + 1e-6:
        raise ValueError('Hãy chọn điểm rơi nằm trong vòng minimap; không chọn điểm bị kẹp ở mép')
    now = datetime.now(timezone.utc).isoformat()
    return {'id': uuid4().hex, 'pitch': pitch, 'landing': [x, y],
            'distance_px': distance, 'geometry': geometry,
            'captured_at': captured_at or now, 'measured_at': now}


def validate_survey(data):
    if not isinstance(data, dict) or type(data.get('schema_version')) is not int or data['schema_version'] != 1:
        raise ValueError('Không hỗ trợ phiên bản dữ liệu khảo sát này')
    if not isinstance(data.get('samples'), list) or len(data['samples']) > 10000:
        raise ValueError('Danh sách mẫu khảo sát không hợp lệ')
    clean = empty_survey()
    ids = set()
    geometry = None
    for sample in data['samples']:
        if not isinstance(sample, dict):
            raise ValueError('Mẫu khảo sát không hợp lệ')
        checked = make_sample(sample.get('pitch'), sample.get('landing'), sample.get('geometry'))
        stored_distance = number(sample.get('distance_px'), 'Distance', 0, 10000)
        if not math.isclose(stored_distance, checked['distance_px'], rel_tol=1e-10, abs_tol=1e-6):
            raise ValueError('Khoảng cách lưu không khớp với điểm rơi và tâm minimap')
        identifier = sample.get('id')
        if not isinstance(identifier, str) or not identifier or identifier in ids:
            raise ValueError('Mã lần đo bị thiếu hoặc trùng')
        ids.add(identifier)
        for field in ('captured_at', 'measured_at'):
            if not isinstance(sample.get(field), str):
                raise ValueError('Thiếu thời gian đo')
            try:
                date = datetime.fromisoformat(sample[field])
            except ValueError as exc:
                raise ValueError('Thời gian đo không hợp lệ') from exc
            if date.tzinfo is None:
                raise ValueError('Thời gian đo cần có múi giờ')
        if geometry is not None and geometry != checked['geometry']:
            raise ValueError('Không trộn mẫu từ các cấu hình minimap hoặc độ phân giải khác nhau')
        geometry = checked['geometry']
        checked.update(id=identifier, captured_at=sample['captured_at'], measured_at=sample['measured_at'])
        clean['samples'].append(checked)
    return clean


class SurveyModel:
    def __init__(self, data):
        self.data = validate_survey(data)
        groups = []
        for sample in sorted(self.data['samples'], key=lambda value: value['pitch']):
            if not groups or sample['pitch'] - groups[-1][0]['pitch'] > ANGLE_BIN_DEGREES:
                groups.append([])
            groups[-1].append(sample)
        self.points = [(float(np.mean([s['pitch'] for s in group])),
                        float(np.mean([s['distance_px'] for s in group]))) for group in groups]
        self.repeat_scatter = max((float(np.std([s['distance_px'] for s in group]))
                                   for group in groups), default=0.0)
        self.ready = len(self.data['samples']) >= TARGET_SAMPLES and len(self.points) >= 3
        self._curve = None
        if self.ready:
            values = np.asarray(self.points)
            self._curve = PchipInterpolator(values[:, 0], values[:, 1], extrapolate=False)

    @property
    def coverage(self):
        return (self.points[0][0], self.points[-1][0]) if self.ready else None

    @property
    def largest_gap(self):
        return max((right[0] - left[0] for left, right in zip(self.points, self.points[1:])), default=None)

    @property
    def suggested_angle(self):
        if len(self.points) < 2:
            return None
        left, right = max(zip(self.points, self.points[1:]), key=lambda pair: pair[1][0] - pair[0][0])
        return (left[0] + right[0]) / 2

    def predict(self, pitch):
        pitch = number(pitch, 'Pitch', -90, 90)
        if not self.ready or not self.coverage[0] <= pitch <= self.coverage[1]:
            return None
        return max(0.0, float(self._curve(pitch)))
