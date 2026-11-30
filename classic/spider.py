"""Interactive spider: a Python/PySide6 version of spider.swf.

Original Flash work by Tomas Eriksson.

    python spider.py [--background PICTURE]
"""
import argparse
import math
import random
import sys
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QPainter,
                           QPixmap, QPolygonF, QTransform)
from PySide6.QtWidgets import QApplication, QWidget

from creature import CENTRE_X, CENTRE_Y, FPS, STAGE_H, STAGE_W, Spider, blur_amount

ASSETS = Path(__file__).with_name('assets')

# Bitmap placement matrices taken from the SWF shapes: (a, b, c, d, tx, ty),
# with a-d in twips per bitmap pixel.  Legs have two mirrored variants.
SHAPES = {
    'leg_base': [(17.7783, 0, 0, 15.7574, -21.6, -13.5),
                 (17.7783, 0, 0, -15.7574, -21.6, 12.5)],
    'leg_middle': [(25.4294, -1.2253, 1.5292, 13.2492, -13.85, -6.8),
                   (25.4294, 1.2277, 1.5292, -13.2748, -13.9, 7.1)],
    'leg_tip': [(32.4289, 0, 0, 12.5, -12.5, -8),
                (32.4289, 0, 0, -12.5, -12.5, 7)],
    'palp': [(15.1611, -0.0003, 0.0003, 15.1611, -6.05, -12.85)],
    'shadow_leg_outer': [(15.1303, 0, 0, 13.1332, -13.5, -12)],
    'shadow_leg_inner': [(16.7679, 0, 0, 15, -27, -24)],
    'shadow_body': [(0, 25.8533, -25.8533, 0, 45, -48.55)],
    'body': [(-3.8553, 11.7123, -12.5888, -3.6935, 40.2, -19.85)],
    'back': [(0, 20.3473, -20, 0, 4.5, -32)],
    'light': [(0, 20, -20, 0, 88.05, -31.45)],
    'pupa': [(11.7648, 0, 0, 11.7648, -16.65, -8)],
    'fly': [(20, 0, 0, 20, -19, -13)],
    'bug': [(15, 0, 0, 15, -17.25, -17.5)],
}

# (name, label, y in the panel, minimum, maximum, start value)
SLIDERS = [
    ('tilt', 'View angle', 310.35, 20, 60, 45),
    ('shadow_scale', 'Shadow angle', 340.35, -1.5, 1.5, 0.7),
    ('speed', 'Spider speed', 40.35, 1, 2, 1.3),
    ('body_height', 'Body height', 100.35, 0, 30, 10),
    ('body_scale', 'Body scale', 130.35, 0, 1, 1),
    ('leg_scale', 'Spider scale', 70.35, 0.5, 1.5, 1.2),
    ('leg_thickness', 'Leg thickness', 205.35, 0.5, 1.5, 1),
    ('leg_dist_scale', 'Leg reach', 235.35, 0.8, 1.2, 1),
    ('bounce', 'Walk bounce', 160.35, 0, 100, 10),
    ('leg_raise', 'Raise height', 264.35, 0, 60, 30),
]

PANEL_TRANSFORM = QTransform(1.1451, 0, 0, 1.1451, 1601.7, 15.55)

KEYS = {Qt.Key.Key_Left: 'left', Qt.Key.Key_Right: 'right',
        Qt.Key.Key_Up: 'up', Qt.Key.Key_Down: 'down',
        Qt.Key.Key_Space: 'space', Qt.Key.Key_G: 'g', Qt.Key.Key_A: 'a'}

SMOOTH = (QPainter.RenderHint.Antialiasing
          | QPainter.RenderHint.SmoothPixmapTransform)


def placed(x=0.0, y=0.0, rotation=0.0, sx=1.0, sy=1.0):
    """Flash display-object transform: scale, then rotate, then translate."""
    t = QTransform()
    t.translate(x, y)
    t.rotate(rotation)
    t.scale(sx, sy)
    return t


class Art:
    def __init__(self):
        self.frames = {}
        for name, matrices in SHAPES.items():
            image = QImage(str(ASSETS / f'{name}.png'))
            if image.isNull():
                raise FileNotFoundError(ASSETS / f'{name}.png')
            self.frames[name] = [
                (image, QTransform(a / 20, b / 20, c / 20, d / 20, tx, ty))
                for a, b, c, d, tx, ty in matrices]

    def item(self, name, transform, frame=0):
        image, matrix = self.frames[name][frame]
        return image, matrix * transform


def bounds_of(items):
    area = QRectF()
    for image, transform in items:
        area = area.united(transform.mapRect(QRectF(image.rect())))
    return area


def make_ground(path=None):
    """The 1600 x 1600 ground texture.

    The Flash file downloaded a photograph for this when it started; the
    photograph is not part of the SWF, so without ``path`` a sandy surface
    is generated.
    """
    size = 1600
    ground = QImage(size, size, QImage.Format.Format_RGB32)
    if path:
        photo = QImage(str(path))
        if photo.isNull():
            raise SystemExit(f'Cannot read background picture: {path}')
        painter = QPainter(ground)
        painter.setRenderHints(SMOOTH)
        painter.drawImage(ground.rect(), photo)
        painter.end()
        return ground

    rng = random.Random(7)
    ground.fill(QColor(172, 156, 132))
    painter = QPainter(ground)
    painter.setRenderHints(SMOOTH)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Overlay)
    for cells, opacity in ((12, 0.22), (48, 0.20), (200, 0.18), (800, 0.22)):
        data = rng.randbytes(cells * cells)
        noise = QImage(data, cells, cells, cells,
                       QImage.Format.Format_Grayscale8).copy()
        painter.setOpacity(opacity)
        painter.drawImage(ground.rect(), noise.scaled(
            size, size, Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation))
    painter.setOpacity(1)
    painter.setCompositionMode(
        QPainter.CompositionMode.CompositionMode_SourceOver)
    painter.setPen(Qt.PenStyle.NoPen)
    for _ in range(2500):  # small pebbles
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        r = rng.uniform(0.8, 3.5)
        painter.setBrush(QColor(0, 0, 0, 40))
        painter.drawEllipse(QPointF(x + r * 0.6, y + r * 0.6), r, r)
        shade = rng.randint(120, 215)
        painter.setBrush(QColor(shade, shade - 12, shade - 32, 200))
        painter.drawEllipse(QPointF(x, y), r, r)
    painter.end()
    return ground


class SpiderWidget(QWidget):
    def __init__(self, background=None):
        super().__init__()
        self.setWindowTitle('Spider (after Tomas Eriksson)')
        self.resize(1280, 800)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.art = Art()
        self.ground = make_ground(background)
        self.ground_cache = None
        self.ground_key = None
        self.spider = Spider()
        self.values = {}
        for name, _, _, low, high, start in SLIDERS:
            self.set_slider(name, start)
        self.spider.animate()

        self.panel_visible = False
        self.interface_visible = True
        self.active_slider = None
        self.last_click = -1000

        self.clock = QElapsedTimer()
        self.clock.start()
        self.last_tick = 0
        self.owed = 0.0
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.timer.start(8)

    # -- timing -----------------------------------------------------------

    def tick(self):
        """Run the simulation at a fixed 60 steps per second."""
        now = self.clock.elapsed()
        self.owed += (now - self.last_tick) * FPS / 1000
        self.last_tick = now
        steps = int(self.owed)
        self.owed -= steps
        for _ in range(min(steps, 4)):
            self.spider.animate()
        if steps:
            self.update()

    # -- settings ---------------------------------------------------------

    def set_slider(self, name, value):
        low, high = next((s[3], s[4]) for s in SLIDERS if s[0] == name)
        value = min(max(value, low), high)
        self.values[name] = value
        getattr(self.spider, f'set_{name}')(value)

    # -- coordinates ------------------------------------------------------

    def view(self):
        """Stage to window transform: scale to fit and centre."""
        scale = min(self.width() / STAGE_W, self.height() / STAGE_H)
        return QTransform(scale, 0, 0, scale,
                          (self.width() - STAGE_W * scale) / 2,
                          (self.height() - STAGE_H * scale) / 2)

    def stage_point(self, event):
        return self.view().inverted()[0].map(event.position())

    # -- display list -----------------------------------------------------

    def spider_items(self):
        """Return (shadow items, body items) in stage coordinates."""
        s, art = self.spider, self.art
        root = QTransform.fromTranslate(s.screen_x, s.screen_y)

        def local(part):
            return placed(part.x, part.y, part.rotation,
                          part.sx, part.sy) * root

        shadows = [art.item('shadow_body', placed(
            rotation=s.head_dir, sx=0.8, sy=0.8) * local(s.shadow_body))]
        for leg in s.legs:
            for part in (leg.shadow_inner, leg.shadow_outer):
                shadows.append(art.item(part.art, local(part)))

        body = []
        for part in s.group:
            if part is s.body:
                turn = placed(0.05, 0, s.head_dir, 1.149, 1) * local(part)
                body.append(art.item('body', turn))
                body.append(art.item('light', placed(
                    -36.6, s.light_y, 0, 0.6626, 0.6626) * turn))
            elif part is s.back:
                turn = placed(-0.05, 0, s.head_dir) * local(part)
                body.append(art.item('back', turn))
                body.append(art.item(
                    'light', placed(-87.75, s.light_y) * turn))
            else:
                body.append(art.item(part.art, local(part), part.frame))
        return shadows, body

    # -- painting ---------------------------------------------------------

    def paintEvent(self, _event):
        painter = QPainter(self)
        view = self.view()
        painter.setRenderHints(SMOOTH)
        painter.drawPixmap(0, 0, self.ground_layer(view))
        painter.setClipRect(view.mapRect(QRectF(0, 0, STAGE_W, STAGE_H)))

        s = self.spider
        for insect in s.insect_draw_order:
            part = insect.part
            transform = (placed(0, 0, part.rotation, part.sx, s.factor_y)
                         * QTransform.fromTranslate(
                             insect.x + CENTRE_X,
                             insect.y * s.factor_y + CENTRE_Y))
            self.draw_layer(painter, view, [self.art.item(part.art, transform)],
                            blur_amount(insect.y))

        shadows, body = self.spider_items()
        blur = math.floor(blur_amount(s.y))
        self.draw_layer(painter, view, shadows, blur, shadow=True)
        self.draw_layer(painter, view, body, blur)

        if self.interface_visible:
            painter.setTransform(view)
            self.draw_text(painter)
            if self.panel_visible:
                self.draw_panel(painter, view)

    def ground_layer(self, view):
        ratio = self.devicePixelRatioF()
        key = (self.width(), self.height(), ratio, self.spider.factor_y)
        if key != self.ground_key:
            pixmap = QPixmap(round(self.width() * ratio),
                             round(self.height() * ratio))
            pixmap.setDevicePixelRatio(ratio)
            pixmap.fill(Qt.GlobalColor.black)
            painter = QPainter(pixmap)
            painter.setRenderHints(SMOOTH)
            painter.setTransform(view)
            painter.setClipRect(QRectF(0, 0, STAGE_W, STAGE_H))
            painter.translate(CENTRE_X, CENTRE_Y)
            painter.scale(1, self.spider.factor_y)
            painter.drawImage(QRectF(-800, -800, 1600, 1600), self.ground)
            painter.end()
            self.ground_cache, self.ground_key = pixmap, key
        return self.ground_cache

    def draw_layer(self, painter, view, items, blur, shadow=False):
        """Draw sprites, going through an off-screen image if needed.

        Shadows are combined with "darken" on white and the result is then
        multiplied onto the scene, so overlapping shadows do not add up.
        """
        if not shadow and blur <= 1:
            for image, transform in items:
                painter.setTransform(transform * view)
                painter.drawImage(0, 0, image)
            painter.resetTransform()
            return

        area = view.mapRect(bounds_of(items)).toAlignedRect()
        area = area.adjusted(-8, -8, 8, 8).intersected(
            QRect(0, 0, self.width(), self.height()))
        if area.isEmpty():
            return
        ratio = self.devicePixelRatioF()
        width = math.ceil(area.width() * ratio)
        height = math.ceil(area.height() * ratio)
        layer = QImage(width, height,
                       QImage.Format.Format_ARGB32_Premultiplied)
        layer.setDevicePixelRatio(ratio)
        layer.fill(Qt.GlobalColor.white if shadow
                   else Qt.GlobalColor.transparent)
        local = QPainter(layer)
        local.setRenderHints(SMOOTH)
        if shadow:
            local.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_Darken)
        shift = QTransform.fromTranslate(-area.x(), -area.y())
        for image, transform in items:
            local.setTransform(transform * view * shift)
            local.drawImage(0, 0, image)
        local.end()

        if blur > 1:
            # Shrinking and re-enlarging is a cheap stand-in for a box blur.
            shrink = 1 + (blur - 1) * 0.5 * view.m11() * ratio
            small = layer.scaled(
                max(1, round(width / shrink)), max(1, round(height / shrink)),
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            layer = small.scaled(
                width, height, Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            layer.setDevicePixelRatio(ratio)

        painter.resetTransform()
        if shadow:
            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_Multiply)
        painter.drawImage(area.topLeft(), layer)
        painter.setCompositionMode(
            QPainter.CompositionMode.CompositionMode_SourceOver)

    @staticmethod
    def font(pixels, underline=False):
        font = QFont('Arial')
        font.setPixelSize(pixels)
        font.setUnderline(underline)
        return font

    def write(self, painter, x, top, text, pixels, colour, underline=False):
        font = self.font(pixels, underline)
        painter.setFont(font)
        painter.setPen(QColor(colour))
        painter.drawText(QPointF(x, top + QFontMetricsF(font).ascent()), text)

    def draw_text(self, painter):
        if self.spider.control:
            text, colour = ('Arrow keys: Move/Turn   Space: Jump', '#ffffd0')
        else:
            text, colour = ('Drag body or leg to move it. Add insects with '
                            'double-click or Space.', '#ffffff')
        # A soft drop shadow keeps the text readable on light pictures.
        for dx, shade in ((2, '#000000'), (0, colour)):
            self.write(painter, 12 + dx, 12 + dx, text, 30, shade)
            self.write(painter, 14 + dx, 53 + dx, 'Options..', 17, shade,
                       underline=True)

    @staticmethod
    def bevel(painter, rect, fill, raised):
        painter.fillRect(rect, QColor(fill))
        light, dark = QColor('#ffffff'), QColor('#666666')
        top, bottom = (light, dark) if raised else (dark, light)
        painter.setPen(top)
        painter.drawLine(rect.topLeft(), rect.topRight())
        painter.drawLine(rect.topLeft(), rect.bottomLeft())
        painter.setPen(bottom)
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())
        painter.drawLine(rect.topRight(), rect.bottomRight())

    def draw_panel(self, painter, view):
        painter.setTransform(PANEL_TRANSFORM * view)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 51))
        painter.drawPolygon(QPolygonF([
            QPointF(-16, 19.45), QPointF(-9.7, 19.45), QPointF(-9.7, 457.7),
            QPointF(-139.75, 457.7), QPointF(-139.75, 450),
            QPointF(-16, 450)]))
        self.bevel(painter, QRectF(-146, 10, 130, 440), '#d7d7d7', True)

        for name, label, y, low, high, _ in SLIDERS:
            self.write(painter, -136, y - 17, label, 14, '#000000')
            self.bevel(painter, QRectF(-136, y, 110, 10), '#cccccc', False)
            knob = (self.values[name] - low) / (high - low) * 100
            self.bevel(painter, QRectF(-136 + knob, y, 10, 10), '#cccccc', True)

        for label, y, checked, text_y in (
                ('User control', 374.3, self.spider.control, 372),
                ('Full screen', 398.15, self.isFullScreen(), 396)):
            self.bevel(painter, QRectF(-136, y, 12, 12), '#cccccc', False)
            if checked:
                painter.fillRect(QRectF(-134, y + 2, 8, 8), Qt.GlobalColor.black)
            self.write(painter, -119, text_y - 1, label, 14, '#000000')
        self.write(painter, -139, 430, 'By Tomas Eriksson', 12, '#999999')

    # -- input ------------------------------------------------------------

    def track(self, event):
        point = self.stage_point(event)
        self.spider.mouse_x, self.spider.mouse_y = point.x(), point.y()
        return point

    def slide(self, name, point):
        x = PANEL_TRANSFORM.inverted()[0].map(point).x() + 136
        low, high = next((s[3], s[4]) for s in SLIDERS if s[0] == name)
        self.set_slider(name, (x - 5) / 100 * (high - low) + low)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        point = self.track(event)
        if self.interface_visible:
            if QRectF(12, 50, 90, 24).contains(point):
                self.panel_visible = not self.panel_visible
                self.update()
                return
            if self.panel_visible:
                local = PANEL_TRANSFORM.inverted()[0].map(point)
                if QRectF(-146, 10, 136, 448).contains(local):
                    self.panel_press(local, point)
                    return

        shadows, body = self.spider_items()
        self.spider.grab(True, bounds_of(shadows + body).contains(point))
        now = self.clock.elapsed()
        if now - self.last_click < 300:
            self.spider.add_insect_at_mouse()
            now = -1000
        self.last_click = now

    # Qt reports the second click of a double-click as a separate event.
    mouseDoubleClickEvent = mousePressEvent

    def panel_press(self, local, point):
        for name, _, y, *_rest in SLIDERS:
            if QRectF(-141, y - 5, 120, 20).contains(local):
                self.active_slider = name
                self.slide(name, point)
        if QRectF(-137, 373, 100, 15).contains(local):
            self.spider.set_control(not self.spider.control)
        if QRectF(-137, 397, 100, 15).contains(local):
            self.toggle_full_screen()
        self.update()

    def mouseMoveEvent(self, event):
        point = self.track(event)
        if self.active_slider:
            self.slide(self.active_slider, point)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.track(event)
            self.active_slider = None
            self.spider.grab(False)

    def wheelEvent(self, event):
        # Flash reported three units per wheel notch.
        self.set_slider('tilt',
                        self.values['tilt'] + event.angleDelta().y() / 40)

    def toggle_full_screen(self):
        if self.isFullScreen():
            self.showNormal()
            self.interface_visible = True
        else:
            self.showFullScreen()
            self.interface_visible = False
            self.panel_visible = False

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_F11 or (key == Qt.Key.Key_Escape
                                     and self.isFullScreen()):
            self.toggle_full_screen()
        elif key in KEYS and not event.isAutoRepeat():
            self.spider.key_down(KEYS[key])

    def keyReleaseEvent(self, event):
        if event.key() in KEYS and not event.isAutoRepeat():
            self.spider.key_up(KEYS[event.key()])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--background', metavar='PICTURE',
                        help='picture to use as the ground')
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    widget = SpiderWidget(args.background)
    widget.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
