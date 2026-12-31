"""Same-user/session named mutex. A second launch never terminates processes."""
import atexit
import ctypes
from ctypes import wintypes
import getpass
import hashlib
import json
import os
from pathlib import Path
import sys


class SingleInstanceManager:
    def __init__(self, app_name='ParaCalculator', data_dir=None):
        self.app_name = app_name
        self.current_pid = os.getpid()
        self.data_dir = Path(data_dir) if data_dir else Path(__file__).resolve().parents[1]/'data'
        self.appdata_dir = Path(os.environ.get('APPDATA', str(Path.home())))/'ParaCalculator'
        self.pid_files = [self.data_dir/f'{app_name.lower()}.pid', self.appdata_dir/f'{app_name.lower()}.pid']
        self.mutex_handle = None
        self._kernel = ctypes.WinDLL('kernel32', use_last_error=True) if sys.platform == 'win32' else None
        session = wintypes.DWORD()
        if self._kernel:
            self._kernel.ProcessIdToSessionId(self.current_pid, ctypes.byref(session))
            self._kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
            self._kernel.CreateMutexW.restype = wintypes.HANDLE
            self._kernel.CloseHandle.argtypes = [wintypes.HANDLE]
            self._kernel.CloseHandle.restype = wintypes.BOOL
        scope = hashlib.sha256(f'{os.environ.get("USERDOMAIN", "")}:{getpass.getuser()}:{session.value}'.encode()).hexdigest()[:16]
        self.identity = f'{app_name}_{scope}'
        self.mutex_name = f'Local\\{self.identity}_SingleInstance_Mutex'

    def _create_mutex(self):
        ctypes.set_last_error(0)
        return self._kernel.CreateMutexW(None, False, self.mutex_name)

    def acquire_mutex(self):
        self.release_mutex()
        if self._kernel is None:
            return True
        handle = self._create_mutex()
        if not handle:
            raise OSError(ctypes.get_last_error(), 'Không tạo được khóa ứng dụng')
        self.mutex_handle = handle
        return ctypes.get_last_error() != 183

    def release_mutex(self):
        if self.mutex_handle:
            self._kernel.CloseHandle(self.mutex_handle)
            self.mutex_handle = None

    def enforce_single_instance(self):
        acquired = self.acquire_mutex()
        atexit.register(self.remove_pid_files)
        return acquired

    def write_pid_files(self):
        for path in self.pid_files:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({'pid': self.current_pid, 'app': self.app_name}), encoding='utf-8')

    def remove_pid_files(self):
        self.release_mutex()
        for path in self.pid_files:
            try:
                if json.loads(path.read_text(encoding='utf-8')).get('pid') == self.current_pid:
                    path.unlink()
            except (OSError, ValueError, TypeError):
                pass

    def is_pid_alive(self, pid):
        if pid <= 0 or pid == self.current_pid or self._kernel is None:
            return False
        self._kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self._kernel.OpenProcess.restype = wintypes.HANDLE
        handle = self._kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return False
        try:
            code = wintypes.DWORD()
            self._kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
            return bool(self._kernel.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259
        finally:
            self._kernel.CloseHandle(handle)
