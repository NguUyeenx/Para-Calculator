import ctypes
from pathlib import Path

import pytest


def test_monitor_gates_capture_and_keeps_active_timer_when_background(survey_controller,monkeypatch):
    import core.spike_timer as timer_module
    monkeypatch.setattr(timer_module.time,'monotonic',lambda:110)
    from core.spike_monitor import SpikeMonitor
    from core.spike_vision import load_rgb_image
    class Capture:
        def __init__(self):
            self.calls = []
        def grab(self, *rect):
            self.calls.append(rect)
            return load_rgb_image(Path(__file__).parent/'fixtures'/'spike-unplanted.png')
    controller = survey_controller
    capture = Capture()
    title = ['Other app']
    monitor = SpikeMonitor(controller, capture=capture, title_reader=lambda: title[0],
                           geometry_reader=lambda name: (-1920, 0, 1920, 1080))
    controller.update_spike(enabled=True)
    monitor.sample()
    assert capture.calls == []
    title[0] = 'VALORANT'
    monitor.sample()
    assert capture.calls == [(-1008, 15, 96, 88)]
    assert monitor.last_detection.kind == 'clock'
    controller.spike.started_at = 100
    controller.spike.state = 'active'
    controller.marking = True
    monitor.sample()
    assert len(capture.calls) == 1
    assert controller.spike.started_at == 100
    monitor.close()


def test_capture_error_preserves_estimate_and_threshold_edit_does_not_restart(survey_controller,monkeypatch):
    import core.spike_timer as timer_module
    monkeypatch.setattr(timer_module.time,'monotonic',lambda:110)
    from core.spike_monitor import SpikeMonitor
    class Capture:
        def grab(self, *rect):
            raise OSError('capture failed')
    controller = survey_controller
    monitor = SpikeMonitor(controller, capture=Capture(), title_reader=lambda:'VALORANT',
                           geometry_reader=lambda name:(0,0,1920,1080))
    controller.update_spike(enabled=True)
    controller.spike.started_at = 100
    controller.spike.state = 'active'
    monitor.sample()
    assert controller.spike.started_at == 100
    assert 'capture failed' in controller.spike_capture_status
    controller.update_spike(orange_at=7.5)
    assert controller.spike.started_at == 100
    controller.update_spike(roi_top=.02)
    assert controller.spike.started_at == 100
    controller.update_spike(enabled=False)
    assert not monitor.timer.isActive()
    monitor.close()


def test_monitor_starts_at_editable_threshold_without_round_clock(survey_controller):
    import numpy as np
    from core.spike_monitor import SpikeMonitor
    from core.spike_vision import load_rgb_image
    rgb = load_rgb_image(Path(__file__).parent/'fixtures'/'spike-planted.png')
    shifted = np.zeros_like(rgb)
    shifted[3:,5:] = rgb[:-3,:-5]
    class Capture:
        def grab(self, *rect): return shifted
    controller = survey_controller
    monitor = SpikeMonitor(controller, capture=Capture(), title_reader=lambda:'VALORANT',
                           geometry_reader=lambda name:(0,0,1920,1080))
    controller.update_spike(enabled=True,match_threshold=.75)
    monitor.sample()
    assert controller.spike.started_at is None
    controller.update_spike(match_threshold=.69)
    monitor.sample()
    assert controller.spike.state == 'active'
    assert 44.5 < controller.spike.remaining() <= 45
    started = controller.spike.started_at
    controller.update_spike(match_threshold=.65)
    monitor.sample()
    assert controller.spike.started_at == started
    monitor.close()


def test_gdi_failure_cleans_up_every_allocated_resource():
    from core.screen_capture import ScreenCapture
    calls = []
    class User:
        def GetDC(self, handle): return 1
        def ReleaseDC(self, *args): calls.append('release')
    class Gdi:
        def CreateCompatibleDC(self, handle): return 2
        def CreateDIBSection(self, dc, info, usage, bits, section, offset):
            ctypes.cast(bits, ctypes.POINTER(ctypes.c_void_p))[0] = 123
            return 3
        def SelectObject(self, dc, bitmap):
            calls.append(('select', bitmap))
            return 4
        def BitBlt(self, *args): return False
        def DeleteObject(self, handle): calls.append(('delete_bitmap', handle))
        def DeleteDC(self, handle): calls.append(('delete_dc', handle))
    capture = ScreenCapture.__new__(ScreenCapture)
    capture.user32, capture.gdi32 = User(), Gdi()
    with pytest.raises(OSError):
        capture.grab(0,0,96,88)
    assert calls == [('select',3), ('select',4), ('delete_bitmap',3), ('delete_dc',2), 'release']


def test_native_gdi_reads_own_test_window_in_rgb_order(qt_app):
    import win32gui
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QWidget
    from PyQt6.QtTest import QTest
    from core.screen_capture import ScreenCapture
    window = QWidget(None, Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
    window.setWindowTitle('Orbit capture QA')
    window.setStyleSheet('background: #123456')
    window.resize(120,120)
    window.show()
    window.raise_()
    window.activateWindow()
    QTest.qWaitForWindowExposed(window)
    QTest.qWait(100)
    x,y = win32gui.ClientToScreen(int(window.winId()),(30,30))
    try:
        rgb = ScreenCapture().grab(x,y,8,8)
    except OSError as exc:
        pytest.skip(f"Desktop GDI capture unavailable: {exc}")
    assert rgb.shape == (8,8,3)
    assert tuple(rgb[4,4]) == (0x12,0x34,0x56)
    window.close()


def test_native_window_race_is_reported_without_escaping_timer(survey_controller):
    import pywintypes
    from core.spike_monitor import SpikeMonitor
    def disappeared():
        raise pywintypes.error(1400, 'GetWindowText', 'Invalid window handle')
    monitor = SpikeMonitor(survey_controller, title_reader=disappeared)
    survey_controller.update_spike(enabled=True)
    monitor.sample()
    assert 'Invalid window handle' in survey_controller.spike_capture_status
    monitor.close()


@pytest.mark.parametrize('flush_ok', [True, False])
def test_gdi_flushes_before_pixel_read_and_cleans_up_on_flush_failure(monkeypatch, flush_ok):
    from core.screen_capture import ScreenCapture
    calls = []
    class User:
        def GetDC(self, handle): return 1
        def ReleaseDC(self, *args): calls.append('release')
    class Gdi:
        def CreateCompatibleDC(self, handle): return 2
        def CreateDIBSection(self, dc, info, usage, bits, section, offset):
            ctypes.cast(bits, ctypes.POINTER(ctypes.c_void_p))[0] = 123
            return 3
        def SelectObject(self, dc, bitmap): return 4
        def BitBlt(self, *args): calls.append('blit'); return True
        def GdiFlush(self): calls.append('flush'); return flush_ok
        def DeleteObject(self, handle): calls.append('delete_bitmap')
        def DeleteDC(self, handle): calls.append('delete_dc')
    def read(*args):
        calls.append('read')
        assert calls[-2] == 'flush'
        return bytes(16)
    monkeypatch.setattr(ctypes, 'string_at', read)
    capture = ScreenCapture.__new__(ScreenCapture)
    capture.user32, capture.gdi32 = User(), Gdi()
    if flush_ok:
        assert capture.grab(0,0,2,2).shape == (2,2,3)
    else:
        with pytest.raises(OSError):
            capture.grab(0,0,2,2)
        assert 'read' not in calls
    assert calls[-3:] == ['delete_bitmap','delete_dc','release']


def test_monitor_and_config_changes_cannot_cancel_active_cycle(survey_controller,monkeypatch):
    from core.spike_monitor import SpikeMonitor
    import core.spike_timer as timer_module
    monkeypatch.setattr(timer_module.time,'monotonic',lambda:110)
    c = survey_controller
    monitor = SpikeMonitor(c,title_reader=lambda:'VALORANT',
                           geometry_reader=lambda name:(0,0,2560,1440))
    c.update_spike(enabled=True)
    c.spike.observe('planted',100)
    c.update_spike(roi_top=.02)
    assert c.spike.remaining(110) == 35
    c.update_spike(enabled=False)
    c.update_spike(enabled=True)
    assert c.spike.remaining(110) == 35
    monitor.sample()  # Resolution mismatch must only pause capture.
    assert c.spike.remaining(110) == 35
    c.set_display('other-monitor',(2560,1440))
    assert c.spike.remaining(110) == 35
    c.spike.reset()  # Explicit reset remains available.
    assert c.spike.remaining(110) is None
    monitor.close()


def test_monitor_automatically_rearms_while_game_is_in_background(survey_controller,monkeypatch):
    import core.spike_timer as timer_module
    from core.spike_monitor import SpikeMonitor
    now=[100.]
    monkeypatch.setattr(timer_module.time,'monotonic',lambda:now[0])
    c=survey_controller
    monitor=SpikeMonitor(c,title_reader=lambda:'Other application')
    c.update_spike(enabled=True)
    c.spike.observe('planted',100)
    now[0]=149.9
    c.update_spike(roi_top=.02)
    monitor.sample()
    assert c.spike.started_at == 100
    now[0]=150
    monitor.sample()
    assert c.spike.started_at is None
    assert c.spike.state == 'waiting'
    monitor.close()
