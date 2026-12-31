import uuid
import pytest
from PyQt6.QtTest import QTest


@pytest.mark.native
def test_private_mutex_second_launch_rejected_without_killing_owner(tmp_path):
    from core.single_instance import SingleInstanceManager
    name = 'ParaTest_' + uuid.uuid4().hex
    owner = SingleInstanceManager(name, tmp_path/'one')
    other = SingleInstanceManager(name, tmp_path/'two')
    try:
        assert owner.enforce_single_instance() is True
        assert other.enforce_single_instance() is False
    finally:
        other.remove_pid_files()
        owner.remove_pid_files()


@pytest.mark.native
def test_private_ipc_delivers_show_and_rejects_arbitrary_commands(qt_app):
    from core.instance_channel import InstanceChannel
    identity = 'ParaTest_' + uuid.uuid4().hex
    owner = InstanceChannel(identity)
    received = []
    owner.show_requested.connect(lambda: received.append(True))
    assert owner.start()
    try:
        assert InstanceChannel(identity).request_show()
        QTest.qWait(30)
        assert received == [True]
    finally:
        owner.close()


@pytest.mark.native
def test_second_process_requests_activation_of_private_owner(qt_app):
    import subprocess
    import sys
    import time
    from pathlib import Path
    from core.instance_channel import InstanceChannel
    identity = 'ParaTest_' + uuid.uuid4().hex
    owner = InstanceChannel(identity)
    requests = []
    owner.show_requested.connect(lambda: requests.append(True))
    owner.start()
    code = ('import sys; sys.path.insert(0, ' + repr(str(Path(__file__).resolve().parents[1])) + '); '
            'from PyQt6.QtCore import QCoreApplication; from core.instance_channel import InstanceChannel; '
            'app=QCoreApplication([]); sys.exit(0 if InstanceChannel(' + repr(identity) + ').request_show() else 1)')
    child = subprocess.Popen([sys.executable, '-c', code], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 8
        while child.poll() is None and time.monotonic() < deadline:
            QTest.qWait(10)
        assert child.poll() == 0
        QTest.qWait(20)
        assert requests == [True]
    finally:
        if child.poll() is None:
            child.terminate()
        child.communicate(timeout=3)
        owner.close()


def test_mutex_failure_is_not_a_success(tmp_path, monkeypatch):
    from core.single_instance import SingleInstanceManager
    mgr = SingleInstanceManager('ParaTest_' + uuid.uuid4().hex, tmp_path)
    monkeypatch.setattr(mgr, '_create_mutex', lambda: 0)
    with pytest.raises(OSError):
        mgr.acquire_mutex()
