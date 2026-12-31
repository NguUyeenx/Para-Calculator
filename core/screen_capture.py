"""Small physical-pixel GDI captures with paired native resource cleanup."""

import ctypes
from ctypes import wintypes

import numpy as np


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG),
        ('biHeight', wintypes.LONG), ('biPlanes', wintypes.WORD),
        ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
        ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', wintypes.LONG),
        ('biYPelsPerMeter', wintypes.LONG), ('biClrUsed', wintypes.DWORD),
        ('biClrImportant', wintypes.DWORD)]


class ScreenCapture:
    def __init__(self):
        self.user32 = ctypes.WinDLL('user32', use_last_error=True)
        self.gdi32 = ctypes.WinDLL('gdi32', use_last_error=True)
        pointer = ctypes.c_void_p
        signatures = [
            (self.user32, 'GetDC', [pointer], pointer),
            (self.user32, 'ReleaseDC', [pointer, pointer], ctypes.c_int),
            (self.gdi32, 'CreateCompatibleDC', [pointer], pointer),
            (self.gdi32, 'CreateDIBSection', [pointer, ctypes.POINTER(BITMAPINFOHEADER),
                wintypes.UINT, ctypes.POINTER(pointer), pointer, wintypes.DWORD], pointer),
            (self.gdi32, 'SelectObject', [pointer, pointer], pointer),
            (self.gdi32, 'BitBlt', [pointer, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                ctypes.c_int, pointer, ctypes.c_int, ctypes.c_int, wintypes.DWORD], wintypes.BOOL),
            (self.gdi32, 'GdiFlush', [], wintypes.BOOL),
            (self.gdi32, 'DeleteObject', [pointer], wintypes.BOOL),
            (self.gdi32, 'DeleteDC', [pointer], wintypes.BOOL),
        ]
        for library, name, args, result in signatures:
            function = getattr(library, name)
            function.argtypes, function.restype = args, result

    def grab(self, x, y, width, height):
        if not all(type(v) is int for v in (x, y, width, height)) or not 2 <= width <= 4096 or not 2 <= height <= 4096:
            raise ValueError('Vùng chụp pixel không hợp lệ')
        desktop = memory = bitmap = previous = None
        try:
            desktop = self.user32.GetDC(None)
            if not desktop:
                raise OSError('Không lấy được desktop DC')
            memory = self.gdi32.CreateCompatibleDC(desktop)
            if not memory:
                raise OSError('Không tạo được memory DC')
            info = BITMAPINFOHEADER()
            info.biSize = ctypes.sizeof(info)
            info.biWidth, info.biHeight = width, -height
            info.biPlanes, info.biBitCount = 1, 32
            bits = ctypes.c_void_p()
            bitmap = self.gdi32.CreateDIBSection(desktop, ctypes.byref(info), 0, ctypes.byref(bits), None, 0)
            if not bitmap or not bits.value:
                raise OSError('Không tạo được bitmap nhận diện')
            previous = self.gdi32.SelectObject(memory, bitmap)
            if not previous or previous == ctypes.c_void_p(-1).value:
                previous = None
                raise OSError('Không chọn được bitmap nhận diện')
            if not self.gdi32.BitBlt(memory, 0, 0, width, height, desktop, x, y, 0x40CC0020):
                raise OSError('Không đọc được vùng màn hình; kiểm tra chế độ cửa sổ')
            if not self.gdi32.GdiFlush():
                raise OSError('Không đồng bộ được bitmap nhận diện')
            raw = ctypes.string_at(bits.value, width*height*4)
            bgra = np.frombuffer(raw, np.uint8).reshape(height, width, 4)
            return bgra[:, :, [2, 1, 0]].copy()
        finally:
            if previous and memory:
                self.gdi32.SelectObject(memory, previous)
            if bitmap:
                self.gdi32.DeleteObject(bitmap)
            if memory:
                self.gdi32.DeleteDC(memory)
            if desktop:
                self.user32.ReleaseDC(None, desktop)


def monitor_geometry(name):
    import win32api
    # 1. If name is not specified, directly query primary monitor
    dev_name = name if name else None
    try:
        settings = win32api.EnumDisplaySettings(dev_name, -1)
        return int(settings.Position_x), int(settings.Position_y), int(settings.PelsWidth), int(settings.PelsHeight)
    except Exception:
        pass

    # 2. Fallback to primary monitor if a specific display device was invalid or disconnected
    if dev_name is not None:
        try:
            settings = win32api.EnumDisplaySettings(None, -1)
            return int(settings.Position_x), int(settings.Position_y), int(settings.PelsWidth), int(settings.PelsHeight)
        except Exception:
            pass

    # 3. Ultimate GDI fallback using GetSystemMetrics
    try:
        width = int(win32api.GetSystemMetrics(0))   # SM_CXSCREEN
        height = int(win32api.GetSystemMetrics(1))  # SM_CYSCREEN
        if width > 0 and height > 0:
            return 0, 0, width, height
    except Exception:
        pass

    # 4. Safe default
    return 0, 0, 1920, 1080


def foreground_title():
    import win32gui
    return win32gui.GetWindowText(win32gui.GetForegroundWindow())
