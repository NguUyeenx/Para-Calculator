"""Shared physical-pixel landing glyphs and their live settings preview."""
from copy import deepcopy
from PyQt6.QtCore import QPointF,QRectF,Qt
from PyQt6.QtGui import QColor,QPainter,QPainterPath,QPen
from PyQt6.QtWidgets import QWidget
from core.survey_defaults import DEFAULT_APPEARANCE,RETICLE_SIZES


def reticle_size(appearance,style):
    return appearance.get('reticle_sizes',{}).get(style,RETICLE_SIZES.get(style,10))


def paint_reticle(painter,endpoint,style,size,color):
    """Size includes stroke; endpoint stays fixed for every glyph and size."""
    painter.save()
    try:
        painter.translate(endpoint)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        if style=='dot' or size<=2:
            painter.drawEllipse(QRectF(-size/2,-size/2,size,size))
            return
        r=(size-2)/2
        path=QPainterPath()
        if style in ('ring','ring_dot'):
            path.addEllipse(QRectF(-r,-r,2*r,2*r))
        elif style=='square':
            path.addRect(QRectF(-r,-r,2*r,2*r))
        elif style in ('diamond','triangle'):
            points=([(0,-r),(r,0),(0,r),(-r,0)] if style=='diamond'
                    else [(0,-r),(r,r),(-r,r)])
            path.moveTo(*points[0])
            for point in points[1:]:path.lineTo(*point)
            path.closeSubpath()
        elif style=='x':
            path.moveTo(-r,-r);path.lineTo(r,r)
            path.moveTo(-r,r);path.lineTo(r,-r)
        else:
            path.moveTo(-r,0);path.lineTo(r,0)
            path.moveTo(0,-r);path.lineTo(0,r)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        outline=QColor(4,8,12,round(color.alpha()*.85))
        strokes=((outline,2.0),(color,1.2)) if size>5 else ((color,1.2),)
        for ink,width in strokes:
            pen=QPen(ink,width);pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen);painter.drawPath(path)
        if style=='ring_dot':
            painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(color)
            radius=min(1.25,max(.5,size/10))
            painter.drawEllipse(QPointF(0,0),radius,radius)
    finally:painter.restore()


class ReticlePreview(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.appearance=deepcopy(DEFAULT_APPEARANCE)
        self.setMinimumHeight(180)
        self.setAccessibleName('Xem trước điểm tiếp đất')

    def set_appearance(self,appearance):
        self.appearance=deepcopy(appearance);self.update()

    def paintEvent(self,event):
        painter=QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.fillRect(self.rect(),QColor('#0b121b'))
            painter.setPen(QColor('#94a3b8'))
            for x,title in ((0,'Kích thước thật'),(self.width()/2,'Phóng to 4×')):
                painter.drawText(QRectF(x,8,self.width()/2,24),Qt.AlignmentFlag.AlignCenter,title)
            app=self.appearance;style=app['reticle_style']
            color=QColor(app['theme_color']);color.setAlpha(round(255*app['opacity']))
            dpr=self.devicePixelRatioF()
            painter.scale(1/dpr,1/dpr)
            for fraction,scale in ((.25,1),(.75,4)):
                painter.save()
                painter.translate(self.width()*dpr*fraction,self.height()*dpr*.62)
                painter.scale(scale,scale)
                paint_reticle(painter,QPointF(0,0),style,reticle_size(app,style),color)
                painter.restore()
        finally:painter.end()
