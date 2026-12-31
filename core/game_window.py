"""Physical game-client geometry and foreground-only capture; no game-memory access."""
from contextlib import contextmanager
from dataclasses import dataclass
import ctypes
from ctypes import wintypes as w
from pathlib import Path


@dataclass(frozen=True)
class GameWindow:
    hwnd: int
    x: int
    y: int
    width: int
    height: int
    monitor_name: str
    monitor_x: int
    monitor_y: int
    monitor_width: int
    monitor_height: int
    dpi: int
    pid: int = 0
    minimized: bool = False

    def supported(self, name, size):
        return (not self.minimized and self.hwnd>0 and 48<=self.dpi<=768 and self.monitor_name.casefold()==name.casefold()
                and (self.monitor_width,self.monitor_height)==tuple(size)
                and 600<=self.height<=2160 and 600<=self.width<=4096
                and abs(self.width/self.height-16/9)<.04
                and self.monitor_x<=self.x and self.monitor_y<=self.y
                and self.x+self.width<=self.monitor_x+self.monitor_width
                and self.y+self.height<=self.monitor_y+self.monitor_height)

    def geometry_changes(self,circle):
        return dict(center_x=self.x-self.monitor_x+circle.x,
                    center_y=self.y-self.monitor_y+circle.y,circle_radius=circle.radius)


class WindowsGameCapture:
    def __init__(self):
        self._native=None

    def _api(self):
        if self._native is None:
            u=ctypes.WinDLL('user32',use_last_error=True)
            k=ctypes.WinDLL('kernel32',use_last_error=True)
            u.SetThreadDpiAwarenessContext.argtypes=[w.HANDLE];u.SetThreadDpiAwarenessContext.restype=w.HANDLE
            u.GetForegroundWindow.restype=w.HWND
            u.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
            u.GetClientRect.argtypes=[w.HWND,ctypes.POINTER(w.RECT)]
            u.ClientToScreen.argtypes=[w.HWND,ctypes.POINTER(w.POINT)]
            u.GetDpiForWindow.argtypes=[w.HWND];u.GetDpiForWindow.restype=w.UINT
            u.IsIconic.argtypes=[w.HWND];u.IsIconic.restype=w.BOOL
            k.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];k.OpenProcess.restype=w.HANDLE
            k.QueryFullProcessImageNameW.argtypes=[w.HANDLE,w.DWORD,w.LPWSTR,ctypes.POINTER(w.DWORD)]
            k.CloseHandle.argtypes=[w.HANDLE]
            self._native=(u,k)
        return self._native

    @contextmanager
    def _physical(self):
        u,k=self._api()
        previous=u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
        if not previous:raise OSError('Không đọc được tọa độ pixel vật lý')
        try:yield u,k
        finally:u.SetThreadDpiAwarenessContext(previous)

    def foreground(self):
        with self._physical() as (u,k):
            return self.current(u.GetForegroundWindow())

    def current(self,hwnd):
        import win32api
        with self._physical() as (u,k):
            pid=w.DWORD();u.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
            process=k.OpenProcess(0x1000,False,pid.value)
            if not process:return None
            try:
                name=ctypes.create_unicode_buffer(32768);length=w.DWORD(len(name))
                if not k.QueryFullProcessImageNameW(process,0,name,ctypes.byref(length)):
                    return None
                if Path(name.value).name.lower()!='valorant-win64-shipping.exe':return None
            finally:k.CloseHandle(process)
            rect=w.RECT();origin=w.POINT()
            if not u.GetClientRect(hwnd,ctypes.byref(rect)) or not u.ClientToScreen(hwnd,ctypes.byref(origin)):
                return None
            info=win32api.GetMonitorInfo(win32api.MonitorFromWindow(hwnd,2))
            left,top,right,bottom=info['Monitor']
            return GameWindow(int(hwnd),origin.x,origin.y,rect.right-rect.left,rect.bottom-rect.top,
                              info['Device'],left,top,right-left,bottom-top,int(u.GetDpiForWindow(hwnd)),pid.value,bool(u.IsIconic(hwnd)))

    def capture(self,window):
        from core.screen_capture import ScreenCapture
        with self._physical():
            if self.foreground()!=window:raise ValueError('Cửa sổ game đã thay đổi')
            rgb=ScreenCapture().grab(window.x,window.y,window.width,window.height)
            if self.foreground()!=window:raise ValueError('Cửa sổ game đã thay đổi')
            return rgb
