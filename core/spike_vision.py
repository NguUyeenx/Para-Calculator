"""Small-ROI red-shape recognition using the user's reference screenshot."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation, label, find_objects
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage

from core.spike_timer import validate_spike_settings

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / 'assets' / 'spike-red-mask.png'
CANONICAL_WIDTH, CANONICAL_HEIGHT = 96, 88


def image_rgb(image):
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    bits = image.bits()
    bits.setsize(image.sizeInBytes())
    rows = np.frombuffer(bits, np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width()*4].reshape(image.height(), image.width(), 4)[:, :, :3].copy()


def load_rgb_image(path):
    image = QImage(str(path))
    if image.isNull():
        raise ValueError(f'Không đọc được ảnh tham chiếu: {path}')
    return image_rgb(image)


def normalized_rgb(rgb):
    rgb = np.ascontiguousarray(rgb, dtype=np.uint8)
    if rgb.ndim != 3 or rgb.shape[2] != 3 or min(rgb.shape[:2]) < 2:
        raise ValueError('Ảnh nhận diện cần RGB và kích thước hợp lệ')
    if rgb.shape[:2] == (CANONICAL_HEIGHT, CANONICAL_WIDTH):
        return rgb
    image = QImage(rgb.data, rgb.shape[1], rgb.shape[0], rgb.strides[0], QImage.Format.Format_RGB888)
    return image_rgb(image.scaled(CANONICAL_WIDTH, CANONICAL_HEIGHT,
        Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation))


def red_mask(rgb):
    values = rgb.astype(np.float32)
    r, g, b = values[:, :, 0], values[:, :, 1], values[:, :, 2]
    return (r > 65) & (r-g > 35) & (r-b > 30) & (r > g*1.4)


def detection_rect(width, height, config):
    config = validate_spike_settings(config)
    w, h = max(2, round(height*config['roi_width'])), max(2, round(height*config['roi_height']))
    x, y = round(width*config['roi_center_x']-w/2), round(height*config['roi_top'])
    if x < 0 or y < 0 or x+w > width or y+h > height:
        raise ValueError('Vùng nhận diện Spike ra ngoài màn hình; hãy căn chỉnh lại')
    return x, y, w, h


@dataclass(frozen=True)
class Detection:
    kind: str
    score: float


class SpikeDetector:
    def __init__(self):
        self.template = load_rgb_image(TEMPLATE_PATH)[:, :, 0] > 127
        self.expanded_template = binary_dilation(self.template, iterations=1)

    def classify(self, rgb, threshold=.69):
        rgb = normalized_rgb(rgb)
        red = red_mask(rgb)
        recall = float((self.template & binary_dilation(red, iterations=1)).sum() / self.template.sum())
        precision = float((red & self.expanded_template).sum() / max(1, red.sum()))
        score = min(recall, precision)
        if score >= threshold:
            return Detection('planted', score)
        neutral = (rgb.min(axis=2) > 230) & (rgb.max(axis=2).astype(int)-rgb.min(axis=2).astype(int) < 25)
        clock = self._clock_digits(neutral) or self._clock_digits(red)
        return Detection('clock' if clock else 'unknown', score)

    @staticmethod
    def _clock_digits(mask):
        band = mask[10:54, 8:88]
        regions, count = label(band)
        digits = []
        dots = []
        for region in find_objects(regions):
            if region is None:
                continue
            yy, xx = region
            if 9 <= yy.stop-yy.start <= 35 and 3 <= xx.stop-xx.start <= 24:
                digits.append((xx.start, xx.stop))
            if 2 <= yy.stop-yy.start <= 7 and 2 <= xx.stop-xx.start <= 6:
                dots.append(((xx.start+xx.stop)/2, (yy.start+yy.stop)/2))
        # A colon separates digits in the real round clock. Red geometric
        # fragments of a slightly displaced Spike must never rearm the timer.
        colon = any(abs(ax-bx) <= 2 and 6 <= abs(ay-by) <= 20
            and any(right < ax for left,right in digits)
            and any(left > ax for left,right in digits)
            for ax,ay in dots for bx,by in dots)
        return colon and len(digits) >= 2 and min(x[0] for x in digits) < 38 and max(x[1] for x in digits) > 42
