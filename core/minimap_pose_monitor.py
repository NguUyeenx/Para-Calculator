"""Foreground-gated ROI observations processed outside the Qt UI thread."""
import math
import time

from PyQt6.QtCore import QObject,QRunnable,QThreadPool,QTimer,pyqtSignal
from core.screen_capture import ScreenCapture,foreground_title

def capture_with_rotation(capture,rect,rotation_reader):
    """Pair input with acquisition, after queue/import/texture setup delays.

    The screen and input APIs are not an engine-synchronized atomic snapshot;
    take rotation immediately at frame delivery and compensate only later input.
    """
    observed_at=time.monotonic()
    rgb=capture.grab(*rect)
    return rgb,observed_at,float(rotation_reader())

class WorkerSignals(QObject):
    finished=pyqtSignal(object)

class PoseTask(QRunnable):
    def __init__(self,generation,config,rotation_reader,localizer):
        super().__init__()
        self.signals=WorkerSignals()
        self.generation=generation
        self.config=config
        self.rotation_reader=rotation_reader
        self.localizer=localizer

    def run(self):
        result=dict(generation=self.generation,estimate=None,observed_at=0.,
                    raw_rotation=0.,localizer=self.localizer,error=None,
                    prediction=None,prediction_key=self.config.get('prediction_key'))
        try:
            import win32api
            import win32gui
            from core.minimap_pose import MinimapLocalizer
            if foreground_title().strip().casefold()!='valorant':
                raise ValueError('Chờ VALORANT ở phía trước')
            hwnd=win32gui.GetForegroundWindow()
            if self.config['monitor_name']:
                from core.screen_capture import monitor_geometry
                left,top,width,height=monitor_geometry(self.config['monitor_name'])
                right,bottom=left+width,top+height
            else:
                left,top,right,bottom=win32api.GetMonitorInfo(win32api.MonitorFromWindow(hwnd,2))['Monitor']
            if self.localizer is None:
                self.localizer=MinimapLocalizer()
            radius=float(self.config['circle_radius'])
            cx,cy=float(self.config['center_x']),float(self.config['center_y'])
            x,y=left+math.floor(cx-radius-8),top+math.floor(cy-radius-8)
            size=math.ceil(2*(radius+8))
            if x<left or y<top or x+size>right or y+size>bottom or size>768:
                raise ValueError('Vùng minimap ra ngoài màn hình; cần căn chỉnh radar')
            rgb,result['observed_at'],result['raw_rotation']=capture_with_rotation(
                ScreenCapture(),(x,y,size,size),self.rotation_reader)
            if hwnd!=win32gui.GetForegroundWindow() or foreground_title().strip().casefold()!='valorant':
                raise ValueError('Chờ VALORANT ở phía trước')
            estimate=self.localizer.locate(rgb,(left+cx-x,top+cy-y),radius,
                self.config['minimap_zoom'],raw_rotation=result['raw_rotation'])
            key=result['prediction_key']
            if estimate is not None and key is not None:
                from core.molotov_plane import predict_ability_25d
                pitch,dz,ability,charge,bounces,z=key
                result['prediction']=predict_ability_25d(pitch,dz,ability,sova_charge=charge,bounces=bounces,
                    player_x=estimate.x,player_y=estimate.y,player_z=z,yaw_deg=estimate.yaw_deg)
            # A cold fit can take seconds. Recheck window after matching too.
            if hwnd!=win32gui.GetForegroundWindow() or foreground_title().strip().casefold()!='valorant':
                raise ValueError('Chờ VALORANT ở phía trước')
            result.update(estimate=estimate,localizer=self.localizer)
        except Exception as exc:
            # The boundary must always release the in-flight flag, including
            # native/Qt failures. Errors stay visible and never become poses.
            result.update(error=str(exc),localizer=None)
        self.signals.finished.emit(result)

class MinimapPoseMonitor(QObject):
    def __init__(self,controller,parent=None,*,title_reader=None):
        super().__init__(parent)
        self.controller=controller
        self.title_reader=title_reader or foreground_title
        self.pool=QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.timer=QTimer(self)
        self.timer.setInterval(150)
        self.timer.timeout.connect(self.sample)
        self.busy=False
        self.generation=0
        self.localizer=None
        self.context=None
        self.hold_reason=None
        self.closed=False
        self.job=None
        controller.changed.connect(self.configure)
        self.configure()
        self.timer.start()

    def configure(self):
        if self.closed:return
        c=self.controller
        context=(c.auto_pose_requested,c.running,c.marking,c.config.get('throw_mode'),
                 c.config.get('monitor_name'),c.config.get('center_x'),c.config.get('center_y'),
                 c.config.get('circle_radius'),c.config.get('minimap_zoom'),c.config.get('sensitivity'))
        if context!=self.context:
            self.context=context
            self.generation+=1
            self.localizer=None
            self.hold_reason=None
            c.clear_minimap_pose()

    def _hold(self,reason):
        if reason!=self.hold_reason:
            self.hold_reason=reason
            self.generation+=1
            self.localizer=None
        self.controller.clear_minimap_pose(reason)

    def sample(self):
        if self.closed:return
        c=self.controller
        if not c.auto_pose_requested or not c.running or c.marking or c.config.get('throw_mode')!='standing':
            self._hold('Định vị chờ bật overlay và chế độ đứng yên');return
        if self.title_reader().strip().casefold()!='valorant':
            self._hold('Chờ VALORANT ở phía trước');return
        self.hold_reason=None
        if c._minimap_pose is not None and c.pose_xy is None:
            c.clear_minimap_pose('Đang định vị · chờ ảnh mới')
        if self.busy:return
        self.busy=True
        config=dict(c.config)
        config['prediction_key']=c.auto_prediction_key() if c.calibrated else None
        self.job=PoseTask(self.generation,config,lambda:c.raw_rotation_total,self.localizer)
        self.job.signals.finished.connect(self._finished)
        self.pool.start(self.job)

    def _finished(self,result):
        self.busy=False
        self.job=None
        if self.closed or result['generation']!=self.generation:return
        self.localizer=result['localizer']
        if result['error']:
            self._hold(result['error']);return
        if self.title_reader().strip().casefold()!='valorant':
            self._hold('Chờ VALORANT ở phía trước');return
        if result['estimate'] is None:
            self.controller.clear_minimap_pose('Chưa đủ hình bản đồ để định vị');return
        self.controller.accept_minimap_pose(result['estimate'],result['observed_at'],result['raw_rotation'],
            prediction=result.get('prediction'),prediction_key=result.get('prediction_key'))

    def close(self):
        if self.closed:return
        self.closed=True
        self.generation+=1
        self.timer.stop()
        self.pool.clear()
        self.pool.waitForDone(5000)
