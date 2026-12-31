from pathlib import Path

import numpy as np
import pytest
from PyQt6.QtGui import QImage
from scipy.ndimage import zoom

from core.minimap_detection import Circle, detect_minimap, consensus
from core.game_window import GameWindow


def image(name):
    im=QImage(str(Path(__file__).parent/'fixtures'/name)).convertToFormat(QImage.Format.Format_RGB888)
    return np.frombuffer(im.constBits().asstring(im.sizeInBytes()),np.uint8).reshape(im.height(),im.bytesPerLine())[:,:im.width()*3].reshape(im.height(),im.width(),3).copy()


@pytest.mark.parametrize('name',['minimap-gameplay.png','minimap-gameplay-alt.png'])
def test_recorded_circular_radar_matches_image_reference(qt_app,name):
    c=detect_minimap(image(name),1080)
    assert c is not None
    assert (c.x,c.y,c.radius)==pytest.approx((248,272,230),abs=2)


@pytest.mark.parametrize('height',[720,1440])
def test_synthetic_resize_preserves_physical_coordinate_scale(qt_app,height):
    rgb=zoom(image('minimap-gameplay.png'),(height/1080,height/1080,1),order=1)
    c=detect_minimap(rgb,height)
    assert c is not None
    assert (c.x,c.y,c.radius)==pytest.approx(np.array((248,272,230))*height/1080,abs=4)


def test_menu_blank_and_circle_without_map_do_not_authorize(qt_app):
    assert detect_minimap(image('minimap-settings.png'),1080) is None
    assert detect_minimap(np.zeros((648,594,3),np.uint8),1080) is None
    yy,xx=np.mgrid[:648,:594];r=np.hypot(xx-248,yy-272)
    fake=np.full((648,594,3),40,np.uint8);fake[np.abs(r-230)<.7]=150
    assert detect_minimap(fake,1080) is None


def test_ambiguous_two_map_like_circles_are_rejected():
    yy,xx=np.mgrid[:648,:594];rgb=np.full((648,594,3),40,np.uint8)
    for x,y in ((150,180),(410,430)):
        r=np.hypot(xx-x,yy-y)
        rgb[np.abs(r-110)<.7]=150
        rgb[(abs(xx-x)<35)&(abs(yy-y)<35)]=125
    assert detect_minimap(rgb,1080) is None


def test_strong_circle_cannot_hide_weaker_valid_candidate():
    yy,xx=np.mgrid[:648,:594]
    def scene(circles):
        rgb=np.full((648,594,3),40,np.uint8)
        for x,y,border in circles:
            rgb[np.abs(np.hypot(xx-x,yy-y)-110)<.7]=border
            rgb[(abs(xx-x)<35)&(abs(yy-y)<35)]=125
        return rgb
    assert detect_minimap(scene([(410,430,60)]),1080) is not None
    assert detect_minimap(scene([(150,180,150),(410,430,60)]),1080) is None


@pytest.mark.parametrize('rgb,height',[(np.zeros((20,20),np.uint8),1080),
    (np.zeros((648,594,3),float),1080),(np.zeros((648,594,3),np.uint8),0)])
def test_invalid_input_is_bounded(rgb,height):
    with pytest.raises(ValueError):detect_minimap(rgb,height)


def test_consensus_requires_three_consistent_observations():
    a=Circle(248,272,230)
    assert consensus([a,a,a],1080)==a
    with pytest.raises(ValueError):consensus([a,None,a],1080)
    with pytest.raises(ValueError):consensus([a,a,Circle(260,272,230)],1080)
    with pytest.raises(ValueError):consensus([a,a,Circle(248,272,240)],1080)


def test_consensus_center_tolerance_scales_with_client_height():
    a=Circle(165,181,153)
    with pytest.raises(ValueError):consensus([a,a,Circle(166.6,181,153)],720)


def window(**changes):
    data=dict(hwnd=1,x=-1800,y=80,width=1280,height=720,monitor_name='left',
              monitor_x=-1920,monitor_y=0,monitor_width=1920,monitor_height=1080,dpi=144)
    return GameWindow(**(data|changes))


def test_client_to_monitor_physical_coordinates_with_negative_origin():
    w=window();assert w.supported('left',(1920,1080))
    assert w.geometry_changes(Circle(160,180,150))==dict(center_x=280,center_y=260,circle_radius=150)
    assert not w.supported('right',(1920,1080))
    assert not window(x=-1950).supported('left',(1920,1080))
    assert not window(width=960).supported('left',(1920,1080))


@pytest.mark.native
def test_native_game_identity_rejects_own_window_and_restores_thread_dpi(qt_app):
    import ctypes
    from ctypes import wintypes
    from PyQt6.QtWidgets import QWidget
    from core.game_window import WindowsGameCapture
    u=ctypes.WinDLL('user32',use_last_error=True)
    u.GetThreadDpiAwarenessContext.restype=wintypes.HANDLE
    before=u.GetThreadDpiAwarenessContext()
    window=QWidget();window.setWindowTitle('VALORANT')
    try:
        assert WindowsGameCapture().current(int(window.winId())) is None
        assert u.GetThreadDpiAwarenessContext()==before
    finally:window.close()
