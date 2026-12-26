"""Vector input views, drawn at the current display scale."""
from collections import deque
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath, QFont
from PySide6.QtWidgets import QWidget

BLUE = QColor('#2765dc')

class StickPlot(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(160, 160)
        self.setMaximumHeight(210)
        self.point = None
        self.trace = deque(maxlen=700)
        self.zoom = 1
        self.deadzone = .05
        self.show_trace = True

    def set_point(self, point):
        self.point = point
        if point is not None:
            self.trace.append(point)
        self.update()

    def clear(self):
        self.trace.clear()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        plot_area = QRectF(8, 8, self.width()-16, self.height()-36)
        cx, cy = plot_area.center().x(), plot_area.center().y()
        radius = max(1, min(plot_area.width(), plot_area.height()) / 2 - 10) / 1.15
        p.setPen(QPen(QColor('#dfe6f0'), 1))
        p.setBrush(QColor('#f8faff'))
        p.drawEllipse(QPointF(cx, cy), radius, radius)
        for scale in (.25, .5, .75):
            p.drawEllipse(QPointF(cx, cy), radius * scale, radius * scale)
        p.drawLine(QPointF(cx-radius, cy), QPointF(cx+radius, cy))
        p.drawLine(QPointF(cx, cy-radius), QPointF(cx, cy+radius))
        deadzone_radius = min(1, self.deadzone * self.zoom) * radius
        if self.zoom == 1:
            p.setBrush(QColor('#dce9ff'))
            p.drawEllipse(QPointF(cx, cy), deadzone_radius, deadzone_radius)
        else:
            # The web tool shows the zoomed dead-zone as a reference ring. A
            # filled half-size disc obscures the stick position and is not a
            # useful representation of the raw values.
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor('#c7d9f8'), 1))
            p.drawEllipse(QPointF(cx, cy), deadzone_radius, deadzone_radius)
        p.save()
        # Zoom is a display transform only. Clip to the actual circular graph
        # so a trace can never escape as long diagonal lines outside the plot.
        clip = QPainterPath()
        clip.addEllipse(QPointF(cx, cy), radius, radius)
        p.setClipPath(clip)
        if self.show_trace and self.trace:
            p.setPen(QPen(QColor('#98b8f4'), 1.5))
            p.setBrush(Qt.NoBrush)
            path = QPainterPath()
            for i, (x,y) in enumerate(self.trace):
                point = QPointF(cx+x*radius*self.zoom, cy+y*radius*self.zoom)
                if i == 0:
                    path.moveTo(point)
                else:
                    path.lineTo(point)
            p.drawPath(path)
        if self.point is not None:
            x,y = self.point
            px,py = cx+x*radius*self.zoom, cy+y*radius*self.zoom
            p.setPen(QPen(BLUE, 2))
            p.drawLine(QPointF(cx,cy), QPointF(px,py))
            p.setBrush(BLUE)
            p.drawEllipse(QPointF(px,py), 5,5)
        p.restore()
        p.setPen(QColor('#718096'))
        p.drawText(QRectF(0, self.height()-20, self.width(),20), Qt.AlignCenter,
                   'No axis mapping' if self.point is None else f'{self.zoom}× view · positive Y down')

from .controller_view import PadView
