import math
import pytest
from core.survey_defaults import survey_settings,validate_settings


def test_styles_sizes_migrate_sanitize_and_are_independent():
    a=survey_settings()['appearance'];b=survey_settings()['appearance']
    assert a['reticle_sizes']['dot']==3
    a['reticle_sizes']['dot']=20
    assert b['reticle_sizes']['dot']==3
    for style in ('x','square','triangle','ring_dot'):
        assert validate_settings({'appearance':{'reticle_style':style}})['appearance']['reticle_style']==style
    raw={'cross':12,'dot':True,'ring':float('nan'),'x':100,'triangle':-1,'square':'8','unknown':5}
    result=validate_settings({'appearance':{'reticle_sizes':raw}})['appearance']['reticle_sizes']
    assert result['cross']==12 and result['dot']==3 and result['square']==8
    assert 'unknown' not in result and all(math.isfinite(v) and 1<=v<=32 for v in result.values())


def render(style,size,color='#e10600'):
    from PyQt6.QtGui import QImage,QPainter,QColor
    from PyQt6.QtCore import QPointF
    from ui.landing_reticle import paint_reticle
    image=QImage(80,80,QImage.Format.Format_ARGB32);image.fill(0)
    painter=QPainter(image);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    try:paint_reticle(painter,QPointF(40,40),style,size,QColor(color))
    finally:painter.end()
    return image


@pytest.mark.parametrize('style',['cross','ring','dot','diamond','x','square','triangle','ring_dot'])
@pytest.mark.parametrize('size',[1,3,12,32])
def test_all_shapes_have_bounded_physical_size_and_selected_color(qt_app,style,size):
    img=render(style,size)
    pixels=[(x,y) for y in range(80) for x in range(80) if img.pixelColor(x,y).alpha()>0]
    assert pixels
    xs,ys=zip(*pixels)
    assert max(xs)-min(xs)+1<=size+2 and max(ys)-min(ys)+1<=size+2
    assert any(img.pixelColor(x,y).red()>150 and img.pixelColor(x,y).green()<40 for x,y in pixels)


def test_cross_has_no_ring_and_hollow_shapes_keep_center_clear(qt_app):
    cross=render('cross',24)
    assert cross.pixelColor(40,40).alpha()>0
    # A center ring would color the diagonal here; straight cross arms do not.
    assert cross.pixelColor(44,44).alpha()==0
    for style in ('ring','diamond','square','triangle'):
        assert render(style,24).pixelColor(40,40).alpha()==0
    assert render('ring_dot',24).pixelColor(40,40).alpha()>0


def test_ui_remembers_per_style_size_and_persists(survey_controller,qt_app):
    from ui.main_window import MainWindow
    from ui.overlay_window import OverlayWindow
    from core.survey_controller import SurveyController
    c=survey_controller;o=OverlayWindow(c);w=MainWindow(c,o)
    try:
        w.reticle_buttons['dot'].click()
        assert w.reticle_size_spin.value()==3
        w.reticle_size_spin.setValue(5)
        w.reticle_buttons['x'].click();w.reticle_size_spin.setValue(16)
        w.reticle_buttons['dot'].click()
        assert w.reticle_size_spin.value()==5
        assert w.reticle_preview.appearance['reticle_sizes']['x']==16
        assert c.settings_service.flush()
        loaded=SurveyController(c.store)
        assert loaded.config['appearance']['reticle_sizes']['dot']==5
        assert loaded.config['appearance']['reticle_sizes']['x']==16
    finally:w.runtime.cleanup();w.close();o.close()
