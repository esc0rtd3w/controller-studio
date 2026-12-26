"""SVG controller artwork with aligned, cached live input overlays."""
import json
import xml.etree.ElementTree as ET
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QFont
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget
from ..catalog import DATA
from ..visuals import APPEARANCES

ART = DATA / 'controllers'
ACTIVE = QColor('#3c96ff')


class Template:
    def __init__(self, key, layout):
        self.layout = layout
        data = (ART / f'{key}.svg').read_bytes()
        self.renderer = QSvgRenderer(data)
        if not self.renderer.isValid():
            raise ValueError(f'Invalid controller template: {key}')
        self.viewbox = self.renderer.viewBoxF()
        self.width = 1400
        self.height = round(self.width * self.viewbox.height() / self.viewbox.width())
        self.parts = {}
        refs = list(layout['buttons'].values()) + layout['sticks'] + layout['triggers']
        for ref in refs:
            if 'element' in ref and not self.renderer.elementExists(ref['element']):
                raise ValueError(f"Missing controller element: {key}/{ref['element']}")
        tree = ET.fromstring(data)
        if key == 'ps4':
            # The lightbar is drawn separately so a selected color cannot
            # leave the SVG's original blue fill visible underneath it.
            for element in tree.iter():
                if element.get('id') in {'path2171', 'rect3340'}:
                    element.set('style', 'display:none')
        if not layout.get('marker_sticks'):
            stick_ids = {ref['element'] for ref in layout['sticks']}
            for element in tree.iter():
                if element.get('id') in stick_ids:
                    element.set('style', 'display:none')
        base = QSvgRenderer(ET.tostring(tree))
        self.background = QImage(self.width, self.height, QImage.Format_ARGB32_Premultiplied)
        self.background.fill(Qt.transparent)
        painter = QPainter(self.background)
        base.render(painter, QRectF(0, 0, self.width, self.height))
        painter.end()
        for ref in refs:
            self.part(ref)

    def part(self, ref):
        token = json.dumps(ref, sort_keys=True)
        if token in self.parts:
            return self.parts[token]
        if 'region' in ref:
            x,y,w,h = ref['region']
            bounds = QRectF(x*self.viewbox.width()+self.viewbox.x(), y*self.viewbox.height()+self.viewbox.y(),
                            w*self.viewbox.width(), h*self.viewbox.height())
        else:
            element = ref['element']
            bounds = self.renderer.transformForElement(element).mapRect(self.renderer.boundsOnElement(element))
        factor = self.width/self.viewbox.width()
        rect = QRectF((bounds.x()-self.viewbox.x())*factor, (bounds.y()-self.viewbox.y())*factor,
                      bounds.width()*factor, bounds.height()*factor)
        image = QImage(max(1,round(rect.width())),max(1,round(rect.height())),QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        if 'region' in ref:
            painter.setPen(Qt.NoPen);painter.setBrush(Qt.white)
            painter.drawRoundedRect(QRectF(0,0,image.width(),image.height()),12,12)
        else:
            self.renderer.render(painter,ref['element'],QRectF(0,0,image.width(),image.height()))
        painter.end()
        tint = image.copy()
        painter = QPainter(tint)
        painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
        painter.fillRect(tint.rect(),ACTIVE)
        painter.end()
        self.parts[token] = rect,image,tint
        return self.parts[token]


class PadView(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(300,180)
        self.setMaximumHeight(400)
        self.appearance = 'generic'
        self.buttons = []
        self.axes = []
        self.led_color = None
        self.layouts = json.loads((ART/'layouts.json').read_text(encoding='utf-8'))
        self.templates = {}
        self.set_appearance('generic')

    def set_appearance(self, key):
        key = key if key in self.layouts else 'generic'
        if key not in self.templates:
            self.templates[key] = Template(key,self.layouts[key])
        self.appearance = key
        self.setAccessibleName(APPEARANCES[key].title+' live controller inputs')
        self.update()

    def set_state(self, buttons, axes):
        self.buttons, self.axes = list(buttons), list(axes)
        self.update()

    def set_led_color(self, color):
        """Show the last accepted controller LED color on supported artwork."""
        self.led_color = QColor(color) if color is not None else None
        self.update()

    def down(self, index):
        return index < len(self.buttons) and self.buttons[index]

    def paintEvent(self, event):
        template = self.templates[self.appearance]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        footer_height = 32
        available = QRectF(12,12,max(1,self.width()-24),max(1,self.height()-footer_height-24))
        scale = min(available.width()/template.width, available.height()/template.height)
        painter.save()
        painter.translate(available.center().x()-template.width*scale/2,
                          available.center().y()-template.height*scale/2)
        painter.scale(scale,scale)
        painter.drawImage(QPointF(0,0),template.background)

        # Recolor the actual lightbar element in the SVG rather than drawing a
        # guessed rectangle on top of the artwork. This preserves its real
        # curved shape and exact position. DualSense artwork has no equivalent
        # single bar element, so it is left unchanged until a matching asset is
        # available.
        lightbar_elements = {'ps4': 'path2171'}
        if self.appearance in lightbar_elements:
            ref = {'element': lightbar_elements[self.appearance]}
            rect, image, _ = template.part(ref)
            tinted = image.copy()
            color = QColor(self.led_color) if self.led_color is not None else QColor('#004ce8')
            color.setAlpha(235)
            tint_painter = QPainter(tinted)
            tint_painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
            tint_painter.fillRect(tinted.rect(), color)
            tint_painter.end()
            painter.drawImage(rect, tinted)

        def draw_part(ref, tint=False, offset=None, amount=1.0):
            rect,image,highlight = template.part(ref)
            rect = QRectF(rect)
            if offset:
                rect.translate(*offset)
            painter.save()
            if 'clip' in ref:
                x,y,w,h = ref['clip']
                painter.setClipRect(QRectF(rect.x()+rect.width()*x,rect.y()+rect.height()*y,
                                          rect.width()*w,rect.height()*h))
            if amount<1:
                painter.setClipRect(QRectF(rect.x(),rect.bottom()-rect.height()*amount,
                                          rect.width(),rect.height()*amount),Qt.IntersectClip)
            painter.setOpacity(.66 if tint else 1)
            painter.drawImage(rect,highlight if tint else image)
            painter.restore()

        for i,ref in enumerate(template.layout['sticks']):
            rect,_,_ = template.part(ref)
            x = self.axes[i*2] if len(self.axes)>i*2 else 0
            y = self.axes[i*2+1] if len(self.axes)>i*2+1 else 0
            offset = (x*rect.width()*.17,y*rect.height()*.17)
            if template.layout.get('marker_sticks'):
                painter.setPen(QPen(ACTIVE,3));painter.setBrush(ACTIVE)
                if self.axes:
                    painter.drawEllipse(rect.center()+QPointF(*offset),4,4)
            else:
                draw_part(ref,offset=offset)
                if self.down(7+i):
                    draw_part(ref,tint=True,offset=offset)
        for index,ref in template.layout['buttons'].items():
            if int(index) in (7,8) and not template.layout.get('marker_sticks'):
                continue
            if self.down(int(index)):
                draw_part(ref,tint=True)
        for i,ref in enumerate(template.layout['triggers']):
            value = self.axes[4+i] if len(self.axes)>4+i else 0
            if value>0:
                draw_part(ref,tint=True,amount=max(0,min(1,value)))
        painter.restore()
        painter.setPen(QColor('#61738c'))
        painter.setFont(QFont('Segoe UI',10))
        title = APPEARANCES[self.appearance].title
        if not self.buttons:
            title += ' · Mapped inputs unavailable'
        painter.drawText(QRectF(0,self.height()-footer_height,self.width(),footer_height),Qt.AlignCenter,title)
        painter.end()
