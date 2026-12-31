"""Tests for robust monitor geometry resolution and fallback strategies."""

from unittest.mock import patch, MagicMock
import pytest
import pywintypes

from core.screen_capture import monitor_geometry


class FakeDevMode:
    def __init__(self, x=0, y=0, width=1920, height=1080):
        self.Position_x = x
        self.Position_y = y
        self.PelsWidth = width
        self.PelsHeight = height


def test_monitor_geometry_with_empty_string():
    """monitor_geometry('') must not raise pywintypes.error, should fallback to primary."""
    with patch("win32api.EnumDisplaySettings") as mock_enum:
        mock_enum.side_effect = lambda dev, mode: FakeDevMode(0, 0, 1920, 1080) if dev is None else pywintypes.error(0, "EnumDisplaySettings", "No error message is available")
        geom = monitor_geometry("")
        assert geom == (0, 0, 1920, 1080)
        mock_enum.assert_called_with(None, -1)


def test_monitor_geometry_with_none():
    """monitor_geometry(None) should directly query primary display."""
    with patch("win32api.EnumDisplaySettings") as mock_enum:
        mock_enum.return_value = FakeDevMode(100, 200, 2560, 1440)
        geom = monitor_geometry(None)
        assert geom == (100, 200, 2560, 1440)
        mock_enum.assert_called_with(None, -1)


def test_monitor_geometry_with_disconnected_display():
    """When a named display is disconnected or invalid, fallback to primary."""
    with patch("win32api.EnumDisplaySettings") as mock_enum:
        def side_effect(dev, mode):
            if dev == r"\\.\DISPLAY99":
                raise pywintypes.error(0, "EnumDisplaySettings", "Device not found")
            return FakeDevMode(0, 0, 1920, 1080)
        mock_enum.side_effect = side_effect

        geom = monitor_geometry(r"\\.\DISPLAY99")
        assert geom == (0, 0, 1920, 1080)


def test_monitor_geometry_extreme_fallback_to_system_metrics():
    """When EnumDisplaySettings completely fails, fallback to GetSystemMetrics."""
    with patch("win32api.EnumDisplaySettings") as mock_enum, \
         patch("win32api.GetSystemMetrics") as mock_metrics:
        mock_enum.side_effect = pywintypes.error(0, "EnumDisplaySettings", "GDI failure")
        mock_metrics.side_effect = lambda idx: 1366 if idx == 0 else 768

        geom = monitor_geometry("INVALID_DEV")
        assert geom == (0, 0, 1366, 768)
        mock_metrics.assert_any_call(0)
        mock_metrics.assert_any_call(1)
