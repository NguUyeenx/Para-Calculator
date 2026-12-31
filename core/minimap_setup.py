"""Explicit foreground recognition and automatic setup on Qt's thread."""
from dataclasses import dataclass
import threading
import time

from PyQt6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, pyqtSignal

from core.game_window import WindowsGameCapture
from core.minimap_detection import consensus, detect_minimap


@dataclass(frozen=True)
class Measurement:
    window: object
    circle: object
    observed_at: float


class _Signals(QObject):
    finished=pyqtSignal(object)


class _Capture(QRunnable):
    def __init__(self,adapter,window,detector,clock,cancel,generation):
        super().__init__()
        self.adapter,self.window,self.detector=adapter,window,detector
        self.clock,self.cancel,self.generation=clock,cancel,generation
        self.signals=_Signals()

    def run(self):
        result=None
        try:
            observations=[]
            for _ in range(3):
                if self.cancel.is_set() or self.adapter.foreground()!=self.window:
                    raise ValueError('Context changed')
                rgb=self.adapter.capture(self.window)
                observed_at=self.clock()
                if self.cancel.is_set() or self.adapter.foreground()!=self.window:
                    raise ValueError('Context changed')
                observations.append(self.detector(rgb,self.window.height))
            circle=consensus(observations,self.window.height)
            if self.cancel.is_set() or self.adapter.foreground()!=self.window:
                raise ValueError('Context changed')
            if (circle.x-circle.radius<0 or circle.y-circle.radius<0
                    or circle.x+circle.radius>self.window.width or circle.y+circle.radius>self.window.height):
                raise ValueError('Clipped circle')
            result=Measurement(self.window,circle,observed_at)
        except Exception:
            # No raw native exceptions, paths or screenshots in logs/status.
            result=None
        self.signals.finished.emit((self.generation,result))


class MinimapSetup(QObject):

    def __init__(self,controller,overlay,*,drawer=None,adapter=None,detector=detect_minimap,clock=time.monotonic,parent=None):
        super().__init__(parent)
        self.controller,self.overlay,self.drawer=controller,overlay,drawer
        self.adapter=adapter or WindowsGameCapture()
        self.detector,self.clock=detector,clock
        self.state='idle'
        self.closed=self.worker_busy=False
        self.generation=0
        self.job=None
        self._signature=None
        self._applying=False
        self._drawer_visible=False
        self._cancel=threading.Event()
        self.pool=QThreadPool(self);self.pool.setMaxThreadCount(1)
        self.timer=QTimer(self);self.timer.setInterval(200);self.timer.timeout.connect(self.tick)
        controller.minimap_setup_requested.connect(self.request)
        controller.changed.connect(self._changed)
        controller.quick_menu_toggled.connect(self._quick_menu)

    def _current_signature(self):
        c=self.controller
        return (tuple(sorted(c.geometry.items())),c.config['sensitivity'],c.config['minimap_zoom'],
                c.config['active_map'],c.running,c.marking,c.pending is not None,c.survey_active)

    def _eligible(self):
        c=self.controller
        return not (c.pending is not None or c.marking or c.survey_active)

    def _publish(self,text):
        c=self.controller
        busy=self.state!='idle' or self.worker_busy
        if (c.minimap_setup_status,c.minimap_setup_busy)!=(text,busy):
            c.minimap_setup_status,c.minimap_setup_busy=text,busy
            c.changed.emit()

    def request(self):
        if self.closed or self.state!='idle' or self.worker_busy:return False
        if not self._eligible():
            self._publish('Hoàn tất khảo sát/lần ném trước khi nhận diện.')
            return False
        self.generation+=1
        self._signature=self._current_signature()
        self._cancel=threading.Event()
        self.state='waiting';self._deadline=self.clock()+15
        self.overlay.set_capture_suspended(True)
        if self.drawer is not None:
            self._drawer_visible=self.drawer.isVisible()
            self.drawer.hide()
        self._publish('Trở lại VALORANT trong 15 giây; đang chờ minimap hiển thị rõ.')
        self.timer.start()
        return True

    def _changed(self):
        if self.state!='idle' and not self._applying and (
                not self._eligible() or self._current_signature()!=self._signature):
            self.cancel('Thiết lập đã thay đổi; bấm Nhận diện lại.')

    def _quick_menu(self):
        if self.state!='idle':self.cancel('Menu nhanh đã thay đổi; bấm Nhận diện lại.')

    def tick(self):
        if self.closed or self.state=='idle':return
        self._changed()
        if self.state=='idle':return
        if self.clock()>self._deadline:
            self.cancel('Hết thời gian nhận diện. Cấu hình cũ được giữ.')
            return
        if self.worker_busy:return
        try:
            window=self.adapter.foreground()
            if window is None:return
            geometry=self.controller.geometry
            if not window.supported(geometry['monitor_name'],(geometry['physical_width'],geometry['physical_height'])):
                self.cancel('Game cần nằm trọn trên màn hình đã chọn, với vùng hiển thị 16:9 được hỗ trợ.')
                return
        except Exception:
            self.cancel('Không đọc được cửa sổ game. Cấu hình cũ được giữ.')
            return
        self.state='capturing';self.worker_busy=True;self._deadline=self.clock()+15
        self._publish('Đang đo minimap qua ba ảnh; hãy giữ game ở phía trước.')
        self.job=_Capture(self.adapter,window,self.detector,self.clock,self._cancel,self.generation)
        self.job.signals.finished.connect(self._finished)
        self.pool.start(self.job)

    def _finished(self,payload):
        self.worker_busy=False;self.job=None
        generation,result=payload
        if self.closed:return
        if generation!=self.generation:
            self._publish(self.controller.minimap_setup_status)
            return
        self._changed()
        if self.state=='idle':return
        if result is None or self.clock()-result.observed_at>30:
            self.cancel('Không nhận diện được minimap rõ và ổn định. Cấu hình cũ được giữ.')
            return
        self._commit_measurement(result)

    def _commit_measurement(self,result):
        try:
            valid=(self._eligible() and self._signature==self._current_signature()
                   and 0<=self.clock()-result.observed_at<=30
                   and self.adapter.foreground()==result.window)
        except Exception:valid=False
        if not valid:
            self.cancel('Game hoặc thiết lập đã thay đổi. Giữ game ở phía trước rồi nhận diện lại.')
            return False
        self._applying=True
        try:
            self.controller.update_config(**result.window.geometry_changes(result.circle),calibration_mode=True)
            self.controller.set_running(True)
        except ValueError:
            self.cancel('Chưa áp dụng được vùng minimap. Cấu hình cũ được giữ.')
            return False
        finally:self._applying=False
        self._end('Nhận diện thành công: đã áp dụng và bật overlay cùng vòng căn chỉnh.',restore_drawer=False)
        self.overlay.show_minimap_success()
        return True

    def _end(self,text,*,restore_drawer=True):
        self.state='idle';self.generation+=1;self._cancel.set();self.timer.stop()
        if not self.closed:
            self.overlay.set_capture_suspended(False)
            if restore_drawer and self.drawer is not None and self._drawer_visible:
                attribute=Qt.WidgetAttribute.WA_ShowWithoutActivating
                previous=self.drawer.testAttribute(attribute)
                self.drawer.setAttribute(attribute,True)
                try:self.drawer.show()
                finally:self.drawer.setAttribute(attribute,previous)
        self._drawer_visible=False
        self._publish(text)

    def cancel(self,text='Đã hủy nhận diện. Cấu hình cũ được giữ.'):
        if self.state!='idle':self._end(text)

    def close(self):
        if self.closed:return
        self.closed=True
        self._end('Đã dừng nhận diện.')
        self.pool.clear();self.pool.waitForDone(2000)
