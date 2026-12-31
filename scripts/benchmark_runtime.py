"""Repeatable local measurements; no game capture, inputs or live data."""
import argparse
from contextlib import nullcontext
import ctypes
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def memory_bytes():
    class Counters(ctypes.Structure):
        _fields_ = [('cb', ctypes.c_ulong), ('faults', ctypes.c_ulong)] + [
            (name, ctypes.c_size_t) for name in ('peak', 'working', 'peak_paged', 'paged',
                'peak_nonpaged', 'nonpaged', 'pagefile', 'peak_pagefile')]
    counter = Counters()
    counter.cb = ctypes.sizeof(counter)
    api = ctypes.WinDLL('psapi')
    api.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
    api.GetProcessMemoryInfo(ctypes.c_void_p(-1), ctypes.byref(counter), counter.cb)
    return counter.working


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path)
    parser.add_argument('--frame', action='store_true')
    parser.add_argument('--startup-probe', action='store_true')
    args = parser.parse_args()
    if args.startup_probe:
        import core.survey_controller
        return
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    with tempfile.TemporaryDirectory(prefix='para-benchmark-') as tmp:
        os.environ['APPDATA'] = str(Path(tmp)/'roaming')
        from PyQt6.QtWidgets import QApplication
        from core.survey_controller import SurveyController
        from core.survey_store import SurveyStore
        from ui.overlay_window import OverlayWindow
        app = QApplication([])
        c = SurveyController(SurveyStore(Path(tmp)/'data'))
        overlay = OverlayWindow(c)
        c.select_ability('sova_recon_plane')
        c.calibrate(35)
        c.current_hold_sec = .5
        cpu = time.process_time()
        runs = []
        for _ in range(3):
            predictions, paint = [], []
            for _ in range(200):
                start = time.perf_counter_ns()
                with c.prediction_frame() if args.frame else nullcontext():
                    _ = c.distance_meters, c.distance, c.first_contact_distance, c.flight_time, c.prediction_status
                predictions.append((time.perf_counter_ns()-start)/1000)
            c.running = True  # Render a synthetic local image; no show()/native registration.
            for _ in range(30):
                start = time.perf_counter_ns()
                overlay.grab()
                paint.append((time.perf_counter_ns()-start)/1000)
            c.running = False
            def summary(samples):
                return {'median_us': statistics.median(samples), 'p95_us': sorted(samples)[int(.95*(len(samples)-1))]}
            runs.append({'prediction': summary(predictions), 'paint': summary(paint)})
        writes = []
        original = c.store.save_settings
        def write(data):
            original(data)
            writes.append(True)
        c.store.save_settings = write
        for i in range(30):
            c.update_config(appearance={'opacity': .3 + i/100})
        c.save_settings()
        overlay.close()
        cpu_seconds = time.process_time()-cpu
        startup = []
        for _ in range(3):
            start = time.perf_counter()
            subprocess.run([sys.executable, str(Path(__file__).resolve()), '--startup-probe'],
                           check=True, capture_output=True, cwd=tmp)
            startup.append(time.perf_counter()-start)
        report = {'python': platform.python_version(), 'platform': platform.platform(),
                  'frame': args.frame, 'display': [800, 800], 'runs': runs,
                  'process_cpu_seconds': cpu_seconds, 'working_set_bytes': memory_bytes(),
                  'settings_writes_30_edits_and_flush': len(writes),
                  'startup_import_first_observed_seconds': startup[0],
                  'startup_import_repeat_seconds': startup[1:],
                  'notes': 'OS cache is not flushed. Import startup is a proxy, not full desktop cold-start. Paint uses synthetic offscreen content.'}
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
