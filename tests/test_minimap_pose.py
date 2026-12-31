"""Real image registration and invalid/stale pose contracts, not gameplay proof."""
import json
from pathlib import Path
import time
import numpy as np
import pytest
from PIL import Image
from core.minimap_pose import MinimapLocalizer,PoseEstimate

ROOT=Path(__file__).resolve().parent.parent
CAPTURES=ROOT/'artifacts/minimap-auto-pose-2026-10-31'


@pytest.fixture(autouse=True)
def skip_if_no_auto_pose(request):
    if "survey_controller" in request.fixturenames:
        c = request.getfixturevalue("survey_controller")
        if not hasattr(c, "auto_pose_requested"):
            pytest.skip("Automatic minimap pose not supported in current controller")


def frame(name):
    return np.asarray(Image.open(CAPTURES/name).convert('RGB'))

def test_real_moving_frames_acquire_and_track_without_manual_pose():
    rows=json.loads((CAPTURES/'movement-registration.json').read_text())['frames']
    localizer=MinimapLocalizer()
    a=localizer.locate(frame(rows[0]['file']),(237.,237.),229.,.7,raw_rotation=0.)
    assert a is not None and a.score>.85
    assert a.yaw_deg==pytest.approx(rows[0]['yaw_deg'],abs=1.)
    # Recorded independent cold fits supply a rotation hint, not position.
    hint=rows[1]['yaw_deg']-rows[0]['yaw_deg']
    b=localizer.locate(frame(rows[1]['file']),(237.,237.),229.,.7,raw_rotation=hint)
    assert b is not None and b.score>.85
    assert b.x-a.x>400. and b.y>a.y
    assert b.yaw_deg==pytest.approx(rows[1]['yaw_deg'],abs=1.)
    assert localizer.last_search=='tracking'

def test_blank_frame_never_yields_pose():
    localizer=MinimapLocalizer()
    assert localizer.locate(np.zeros((474,474,3),dtype=np.uint8),(237.,237.),229.,.7) is None

def test_auto_controller_never_falls_back_to_manual_or_flat(survey_controller):
    c=survey_controller
    c.update_config(mode='physics',active_map='Sunset',active_ability='sova_recon_plane',
                    wall_bounce_25d=True,auto_minimap_pose=True)
    c.calibrate(5.)
    assert c.auto_pose_requested
    assert c.prediction_25d is None
    assert c.distance is None and c.distance_meters is None
    assert 'định vị' in c.prediction_status.lower()

def test_auto_prediction_never_runs_wall_solver_on_ui_thread(survey_controller,monkeypatch):
    import core.molotov_plane as physics
    def forbidden(*args,**kwargs):raise AssertionError('Wall solver ran on UI thread')
    monkeypatch.setattr(physics,'predict_ability_25d',forbidden)
    c=survey_controller
    c.update_config(active_map='Sunset',wall_bounce_25d=True,auto_minimap_pose=True)
    c.calibrate(5.)
    c.accept_minimap_pose(PoseEstimate(-3500.,2000.,67.,.95),time.monotonic(),0.)
    assert c.pose_xy is not None
    assert c.prediction_25d is None and c.distance is None and c.distance_meters is None
    assert c.first_contact_distance_meters is None

def test_cached_prediction_rejects_changed_pitch_without_flat_fallback(survey_controller):
    from core.molotov_plane import PlanePrediction,PlaneStatus
    c=survey_controller
    c.update_config(active_map='Sunset',wall_bounce_25d=True,auto_minimap_pose=True)
    c.calibrate(5.)
    prediction=PlanePrediction(PlaneStatus.READY,12.,1.,())
    c.accept_minimap_pose(PoseEstimate(-3500.,2000.,67.,.95),time.monotonic(),0.,
                          prediction=prediction,prediction_key=c.auto_prediction_key())
    assert c.prediction_25d is prediction and c.distance_meters==12.
    c.calibrate(6.)
    assert c.pose_xy is not None
    assert c.prediction_25d is None and c.distance_meters is None

def test_observed_pose_is_transient_and_expires(survey_controller):
    c=survey_controller
    c.update_config(mode='physics',active_map='Sunset',active_ability='sova_recon_plane',
                    wall_bounce_25d=True,auto_minimap_pose=True)
    c.calibrate(5.)
    before=dict(c.config)
    estimate=PoseEstimate(-3500.,2000.,67.,.95)
    c.accept_minimap_pose(estimate,time.monotonic(),0.)
    assert c.pose_xy==pytest.approx((-3500.,2000.))
    assert c.yaw==pytest.approx(67.)
    assert c.config['player_x']==before['player_x'] and c.config['player_y']==before['player_y']
    c.accept_minimap_pose(estimate,time.monotonic()-2.,0.)
    assert c.pose_xy is None and c.distance is None

def test_raw_yaw_total_survives_absolute_corrections(survey_controller):
    c=survey_controller
    c.set_running(True)
    c.handle_x_delta(100)
    total=c.raw_rotation_total
    c.accept_minimap_pose(PoseEstimate(0.,0.,20.,.95),time.monotonic(),0.)
    assert c.raw_rotation_total==total
    assert c.yaw==pytest.approx(20.+total)

def test_auto_ui_disables_manual_xy_and_keeps_native_geometry_condition(survey_controller,qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c=survey_controller
    c.update_config(active_map='Sunset',wall_bounce_25d=True,auto_minimap_pose=True)
    overlay=OverlayWindow(c);window=MainWindow(c,overlay)
    try:
        assert window.auto_pose_toggle.isChecked()
        assert not window.player_x_input.isEnabled()
        assert not window.player_yaw_input.isEnabled()
        assert 'Rotate' in window.auto_pose_status.text()
        window.auto_pose_toggle.setChecked(False)
        assert window.player_x_input.isEnabled()
    finally:
        window.close();overlay.close()

def test_monitor_does_not_capture_another_window(survey_controller):
    from core.minimap_pose_monitor import MinimapPoseMonitor
    c=survey_controller
    c.update_config(active_map='Sunset',wall_bounce_25d=True,auto_minimap_pose=True)
    c.set_running(True)
    monitor=MinimapPoseMonitor(c,title_reader=lambda:'unrelated window')
    try:
        monitor.sample()
        assert not monitor.busy
        assert c.pose_xy is None and 'VALORANT' in c.minimap_pose_status
    finally:
        monitor.close()

def test_late_worker_result_cannot_restore_pose_after_context_change(survey_controller):
    from core.minimap_pose_monitor import MinimapPoseMonitor
    c=survey_controller
    c.update_config(active_map='Sunset',wall_bounce_25d=True,auto_minimap_pose=True)
    monitor=MinimapPoseMonitor(c,title_reader=lambda:'other')
    try:
        generation=monitor.generation
        c.update_config(minimap_zoom=1.2)
        monitor._finished(dict(generation=generation,estimate=PoseEstimate(1.,2.,3.,.95),
                               observed_at=time.monotonic(),raw_rotation=0.,localizer=None,error=None))
        assert c.pose_xy is None
    finally:
        monitor.close()

def test_rotation_snapshot_is_taken_with_frame_not_when_worker_was_queued():
    from core.minimap_pose_monitor import capture_with_rotation
    state={'rotation':0.}
    # Worker was queued at zero; player turns before and during capture.
    state['rotation']=4.
    class Capture:
        def grab(self,*rect):
            state['rotation']=7.
            return np.zeros((4,4,3),dtype=np.uint8)
    rgb,observed_at,rotation=capture_with_rotation(Capture(),(0,0,4,4),lambda:state['rotation'])
    assert rgb.shape==(4,4,3)
    assert rotation==7. and observed_at<=time.monotonic()

def test_background_worker_delivers_real_frame_pose_to_qt_controller(survey_controller,qt_app,monkeypatch):
    import win32api
    import win32gui
    import core.minimap_pose_monitor as module
    from PyQt6.QtCore import QThread
    rgb=frame('live-minimap-20261031T025347748549Z.png')
    class Capture:
        def grab(self,*rect):return rgb.copy()
    monkeypatch.setattr(module,'ScreenCapture',Capture)
    monkeypatch.setattr(module,'foreground_title',lambda:'VALORANT')
    monkeypatch.setattr(win32gui,'GetForegroundWindow',lambda:42)
    monkeypatch.setattr(win32api,'MonitorFromWindow',lambda *args:1)
    monkeypatch.setattr(win32api,'GetMonitorInfo',lambda *args:{'Monitor':(0,0,1920,1080)})
    c=survey_controller
    c.update_config(active_map='Sunset',wall_bounce_25d=True,auto_minimap_pose=True,
                    center_x=248.,center_y=272.,circle_radius=229.,minimap_zoom=.7)
    c.calibrate(5.)
    c.set_running(True)
    callback_threads=[]
    c.changed.connect(lambda:callback_threads.append(QThread.currentThread()))
    monitor=module.MinimapPoseMonitor(c,title_reader=lambda:'VALORANT')
    try:
        deadline=time.monotonic()+5.
        while (c.pose_xy is None or c.prediction_25d is None) and time.monotonic()<deadline:
            qt_app.processEvents()
            time.sleep(.01)
        assert c.pose_xy is not None
        assert c.prediction_25d is not None and c.distance_meters is not None
        assert c.yaw==pytest.approx(67.5,abs=1.)
        assert all(thread==qt_app.thread() for thread in callback_threads)
    finally:
        monitor.close()
