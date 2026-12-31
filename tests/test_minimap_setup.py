import time
import threading
from dataclasses import replace

import numpy as np
import pytest
from PyQt6.QtTest import QTest

from core.game_window import GameWindow
from core.minimap_detection import Circle
from core.minimap_setup import MinimapSetup


class Overlay:
    suspended=False
    successes=0
    def set_capture_suspended(self,value):self.suspended=value
    def show_minimap_success(self):self.successes+=1


class Adapter:
    window=GameWindow(10,0,0,1920,1080,'test-monitor',0,0,1920,1080,96)
    visible=True
    calls=0
    def foreground(self):return self.window if self.visible else None
    def capture(self,window):
        self.calls+=1
        return np.zeros((1080,1920,3),np.uint8)


@pytest.fixture
def setup(survey_controller):
    adapter=Adapter();overlay=Overlay();clock=[100.]
    service=MinimapSetup(survey_controller,overlay,adapter=adapter,
                         detector=lambda rgb,h:Circle(248,272,230),clock=lambda:clock[0])
    yield survey_controller,service,adapter,overlay,clock
    service.close()


def drain(service):
    deadline=time.monotonic()+5
    while service.worker_busy and time.monotonic()<deadline:QTest.qWait(10)
    assert not service.worker_busy


def acquire(service):
    assert service.request();service.tick();drain(service)


class Drawer:
    def __init__(self):
        self.visible=True;self.attribute=False;self.shows=[]
    def isVisible(self):return self.visible
    def hide(self):self.visible=False
    def show(self):self.shows.append(self.attribute);self.visible=True
    def testAttribute(self,attribute):return self.attribute
    def setAttribute(self,attribute,value):self.attribute=value


def test_success_leaves_drawer_hidden_to_preserve_game_focus(setup):
    c,s,a,o,clock=setup;s.drawer=Drawer()
    acquire(s)
    assert c.running and o.successes==1
    assert not s.drawer.visible and s.drawer.shows==[]


def test_cancel_restores_drawer_without_activation(setup):
    c,s,a,o,clock=setup;s.drawer=Drawer()
    assert s.request();assert not s.drawer.visible
    s.cancel()
    assert s.drawer.visible and s.drawer.shows==[True]
    assert not s.drawer.attribute and not c.running and o.successes==0


def test_explicit_recognition_applies_and_enables_overlay_ring_once(setup):
    c,s,a,o,clock=setup
    QTest.qWait(220);assert a.calls==0
    acquire(s)
    assert a.calls==3 and s.state=='idle'
    assert (c.config['center_x'],c.config['center_y'],c.config['circle_radius'])==(248,272,230)
    assert c.running and c.config['calibration_mode']
    assert not o.suspended and o.successes==1
    s.tick();assert o.successes==1
    assert c.settings_service.flush()
    from core.survey_controller import SurveyController
    restored=SurveyController(c.store)
    assert restored.config['circle_radius']==230 and restored.config['calibration_mode']


@pytest.mark.parametrize('kind',['background','height','dpi','pid'])
def test_delivery_rechecks_exact_foreground_without_accepting_background_trim(setup,kind):
    c,s,a,o,clock=setup
    calls=[0];original=a.window
    def foreground():
        calls[0]+=1
        # One acquisition probe + seven worker probes; change at GUI delivery.
        if calls[0]>=9:
            if kind=='background':return None
            return replace(original,**{kind:{'height':1079,'dpi':144,'pid':1234}[kind]})
        return original
    a.foreground=foreground
    acquire(s)
    assert c.config['center_x']==240 and not c.running and not c.config['calibration_mode']
    assert o.successes==0 and not o.suspended


def test_stale_result_does_not_commit(setup):
    c,s,a,o,clock=setup;calls=[0]
    def detect(rgb,h):
        calls[0]+=1
        if calls[0]==3:
            clock[0]+=31
        return Circle(248,272,230)
    s.detector=detect;acquire(s)
    assert c.config['center_x']==240 and not c.running and not c.config['calibration_mode']
    assert o.successes==0 and not o.suspended


def test_wait_for_game_timeout_never_captures(setup):
    c,s,a,o,clock=setup;a.visible=False
    assert s.request();s.tick();assert a.calls==0
    clock[0]+=16;s.tick()
    assert not c.minimap_setup_busy and not o.suspended and o.successes==0


@pytest.mark.parametrize('field',['pending','marking','survey_active'])
def test_active_user_operation_rejects_request(setup,field):
    c,s,a,o,clock=setup;setattr(c,field,True)
    assert not s.request() and a.calls==0 and not o.suspended


@pytest.mark.parametrize('enabled',[False,True])
def test_bad_detection_preserves_previous_overlay_and_ring_state(setup,enabled):
    c,s,a,o,clock=setup
    c.set_running(enabled);c.update_config(calibration_mode=enabled)
    s.detector=lambda rgb,h:None
    acquire(s)
    assert c.config['center_x']==240 and c.running==enabled and c.config['calibration_mode']==enabled
    assert not o.suspended and o.successes==0


def test_inconsistent_frames_and_wrong_monitor_rejected(setup):
    c,s,a,o,clock=setup;original=a.window
    a.window=replace(original,monitor_name='other')
    assert s.request();s.tick();assert a.calls==0
    a.window=original
    values=iter([Circle(248,272,230),Circle(270,272,230),Circle(248,272,230)])
    s.detector=lambda rgb,h:next(values);acquire(s)
    assert c.config['center_x']==240 and o.successes==0 and not o.suspended


@pytest.mark.parametrize('kind',['cancel','settings','shutdown'])
def test_blocked_worker_result_cannot_overwrite_after_invalidation(setup,kind):
    c,s,a,o,clock=setup;entered,release=threading.Event(),threading.Event()
    def slow(rgb,h):
        entered.set();release.wait(3)
        return Circle(248,272,230)
    s.detector=slow
    try:
        assert s.request();s.tick();assert entered.wait(3)
        if kind=='cancel':s.cancel()
        if kind=='settings':c.update_config(center_x=333)
        if kind=='shutdown':s.close()
    finally:release.set()
    drain(s)
    assert c.config['center_x']==(333 if kind=='settings' else 240)
    assert not c.running and o.successes==0


def test_success_notification_ignores_ability_toast_preference(survey_controller,qt_app):
    from ui.overlay_window import OverlayWindow
    c=survey_controller;o=OverlayWindow(c)
    try:
        c.update_config(appearance={'show_ability_toast':False})
        c.set_running(True);o.set_capture_suspended(True)
        c.changed.emit();o.show_ability_toast('not shown')
        assert not o.isVisible()
        o.set_capture_suspended(False);o.show_minimap_success()
        assert o.isVisible() and o._toast_data is not None
        assert 'minimap' in o._toast_data['title'].casefold()
    finally:c.set_running(False);o.close()


def test_ui_auto_apply_updates_fields_without_opening_or_activating_window(survey_controller,qt_app,monkeypatch):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    c=survey_controller;o=OverlayWindow(c)
    monkeypatch.setattr(o,'_configure_screen',lambda:None)
    c.set_display('test-monitor',(1920,1080))
    w=MainWindow(c,o)
    def no_focus():raise AssertionError('Recognition must not activate the app')
    monkeypatch.setattr(w,'activateWindow',no_focus)
    s=MinimapSetup(c,o,adapter=Adapter(),detector=lambda rgb,h:Circle(248,272,230))
    c.minimap_setup=s
    try:
        w.minimap_setup_button.click();s.tick();drain(s)
        assert c.running and c.config['calibration_mode'] and not w.isVisible()
        for key,expected in (('center_x',248),('center_y',272),('circle_radius',230)):
            assert w.calibration_inputs[key].value()==expected
        assert o._toast_data is not None and 'minimap' in o._toast_data['title'].casefold()
        assert w.runtime.cleanup() and s.closed
    finally:s.close();w.close();o.close()
