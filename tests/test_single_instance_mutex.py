"""Tests for atomic Windows Named Mutex in SingleInstanceManager."""

import ctypes
import pytest
from core.single_instance import SingleInstanceManager


def test_single_instance_mutex_lifecycle(tmp_path):
    mgr = SingleInstanceManager("TestMutexApp", data_dir=tmp_path)
    acquired = mgr.acquire_mutex()
    assert acquired is True
    assert mgr.mutex_handle is not None

    # A second manager with the same app_name must detect the mutex already exists
    mgr2 = SingleInstanceManager("TestMutexApp", data_dir=tmp_path)
    acquired2 = mgr2.acquire_mutex()
    assert acquired2 is False

    # Cleanup
    mgr.release_mutex()
    mgr2.release_mutex()

    # Now acquire should succeed again
    mgr3 = SingleInstanceManager("TestMutexApp", data_dir=tmp_path)
    assert mgr3.acquire_mutex() is True
    mgr3.release_mutex()
