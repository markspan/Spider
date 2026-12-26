"""The main window, and the view that renders every frame inside it."""
import time
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QStandardPaths, Qt, QTimer
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from ..render.offscreen import surface_format
from ..render.quality import AutoQuality
from ..render.renderer import Renderer
from ..sim.vec import approach
from ..view.camera import Camera
from .controls import Controller
from .panel import SettingsPanel
from .theme import STYLE

HINT_ROAMING = ('Drag a leg or the body  ·  Double-click or Space: drop an '
                'insect  ·  Wheel: zoom  ·  Right-drag: tilt')
HINT_CONTROL = ('Arrows: walk and turn  ·  Hold Space, release: leap  ·  '
                'G: spin  ·  C: leave user control')


class MainWindow(QWidget):
    """The top-level window, filled by a :class:`SpiderView`.

    The view must not be the top-level window itself.  If Qt has to resize
    such a window while it opens, as when it does not fit the screen, it shows
    the overlay upside down on black instead of the view (seen in Qt 6.8-6.12).
    """

    SIZE = (1280, 800)
    #: Room to leave on the screen for the title bar and borders.
    MARGIN = (40, 80)

    def __init__(self, view):
        """Hold ``view``, at a size that fits the screen."""
        super().__init__()
        self.setWindowTitle('spider3d')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(view)
        view.setFocus()
        screen = self.screen().availableGeometry()
        width, height = (min(wanted, available - margin)
                         for wanted, available, margin in zip(
                             self.SIZE, (screen.width(), screen.height()),
                             self.MARGIN))
        self.resize(width, height)
        self.move(screen.x() + (screen.width() - width) // 2,
                  screen.y() + (screen.height() - height) // 4)


class SpiderView(QOpenGLWidget):
    """Interactive view of a :class:`~spider3d.sim.world.World`.

    Show it in a :class:`MainWindow`.
    """

    def __init__(self, world, settings, quality='auto'):
        """Show ``world``; ``quality`` is a preset name or ``'auto'``."""
        super().__init__()
        self.setFormat(surface_format())
        self.setStyleSheet(STYLE)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.world = world
        self.settings = settings
        self.camera = Camera()
        self.controller = Controller(world, settings, self.camera)
        self.requested_quality = quality
        self.auto = None
        self.renderer = None
        self.error = None
        self._camera_target = [0.0, 0.0]
        self._tilt_from = None
        self._clock = QElapsedTimer()
        self._clock.start()
        self._last = 0
        self._frame_count = 0
        self._fps_since = time.perf_counter()
        self.fps = 0.0

        self._build_overlay()
        # Redraw as soon as the previous frame is on screen (vertical sync).
        self.frameSwapped.connect(self.update)
        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._refresh_status)
        self._status_timer.start(500)

    # -- overlay --------------------------------------------------------------

    def _build_overlay(self):
        self.hint = QLabel(self)
        self.hint.setObjectName('hint')
        self.status = QLabel(self)
        self.status.setObjectName('status')
        self.menu_button = QPushButton('Settings  (Tab)', self)
        self.menu_button.setObjectName('overlay')
        self.menu_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.menu_button.clicked.connect(self.toggle_panel)
        self.panel = SettingsPanel(self.settings, self)
        self.panel.quality.setCurrentIndex(
            self.panel.quality.findData(self.requested_quality))
        self.panel.quality_chosen.connect(self.choose_quality)
        self.panel.full_screen_requested.connect(self.toggle_full_screen)
        self.panel.insect_requested.connect(self._drop_random_insect)
        self.panel.hide()
        self.show_overlay = True

    def _layout_overlay(self):
        self.hint.setText(HINT_CONTROL if self.settings.user_control
                          else HINT_ROAMING)
        self.hint.setWordWrap(False)
        self.hint.adjustSize()
        self.hint.move(14, 14)
        self.menu_button.adjustSize()
        self.menu_button.move(14, 22 + self.hint.height())
        top = self.menu_button.y() + self.menu_button.height() + 10
        height = min(self.panel.content_height, self.height() - top - 14)
        self.panel.setGeometry(14, top, SettingsPanel.WIDTH, max(height, 100))
        self.status.adjustSize()
        self.status.move(self.width() - self.status.width() - 14,
                         self.height() - self.status.height() - 12)

    def _refresh_status(self):
        if self.renderer is None:
            return
        spider = self.world.spider
        parts = [f'{self.fps:.0f} fps', self.renderer.quality.name,
                 self.renderer.description,
                 spider.mode.name.replace('_', ' ').lower()]
        if self.world.eaten:
            parts.append(f'insects eaten: {self.world.eaten}')
        self.status.setText('   '.join(parts))
        # The check box mirrors the C and F shortcuts.
        if self.panel.isVisible():
            self.panel.refresh()
        self._layout_overlay()

    def toggle_panel(self):
        """Show or hide the settings panel."""
        self.panel.setVisible(not self.panel.isVisible())
        self.panel.refresh()
        self._layout_overlay()

    def set_overlay_visible(self, visible):
        """Show or hide all text and buttons."""
        self.show_overlay = visible
        for widget in (self.hint, self.status, self.menu_button):
            widget.setVisible(visible)
        if not visible:
            self.panel.hide()

    def toggle_full_screen(self):
        """Switch full screen, hiding the overlay while in it."""
        window = self.window()
        if window.isFullScreen():
            window.showNormal()
            self.set_overlay_visible(True)
        else:
            window.showFullScreen()
            self.set_overlay_visible(False)

    def choose_quality(self, name):
        """Select a preset, or ``'auto'`` to adapt to the frame rate."""
        self.requested_quality = name
        if self.renderer is None:
            return
        self.makeCurrent()   # old framebuffers are freed in this context
        self._apply_quality(name)
        self.doneCurrent()

    def _apply_quality(self, name):
        """Switch preset while the OpenGL context is current."""
        self.auto = None
        if name == 'auto':
            # Integrated GPUs start one step down.
            name = 'medium' if 'Intel' in self.renderer.description else 'high'
            self.auto = AutoQuality(name)
        self.renderer.set_quality(name)

    def _drop_random_insect(self):
        rng = self.world.rng
        self.controller.add_insect((rng.uniform(-0.7, 0.7),
                                    rng.uniform(-0.6, 0.4)))

    # -- OpenGL ---------------------------------------------------------------

    def initializeGL(self):
        """Create the renderer once the context exists."""
        try:
            self.renderer = Renderer(self.context().extraFunctions())
        except Exception as error:     # reported by the application
            self.error = error
            QTimer.singleShot(0, self.window().close)
            return
        self._apply_quality(self.requested_quality)
        self._last = self._clock.nsecsElapsed()

    def paintGL(self):
        """Advance the simulation by the elapsed time and draw a frame."""
        if self.renderer is None:
            return
        now = self._clock.nsecsElapsed()
        elapsed = min((now - self._last) / 1e9, 0.1)
        self._last = now

        self._move_camera(elapsed)
        self.controller.update_pointer()
        self.world.advance(elapsed)

        ratio = self.devicePixelRatioF()
        self.renderer.render(self.world, self.settings, self.camera,
                             self.defaultFramebufferObject(),
                             round(self.width() * ratio),
                             round(self.height() * ratio))
        self._count_frame(elapsed)

    def _move_camera(self, elapsed):
        goal = (self.world.spider.position if self.settings.follow_camera
                else (0.0, 0.0, 0.0))
        for axis in range(2):
            self._camera_target[axis] = approach(
                self._camera_target[axis], goal[axis], 2.8, elapsed)
        self.camera.update(self.settings.view_angle, self.settings.zoom,
                           self.width() / max(self.height(), 1),
                           self._camera_target)

    def _count_frame(self, elapsed):
        self._frame_count += 1
        span = time.perf_counter() - self._fps_since
        if span >= 0.5:
            self.fps = self._frame_count / span
            self._frame_count, self._fps_since = 0, time.perf_counter()
        if self.auto is not None and self.isActiveWindow():
            lower = self.auto.frame(elapsed)
            if lower:
                self.renderer.set_quality(lower)

    # -- events ---------------------------------------------------------------

    def resizeEvent(self, event):
        """Keep the overlay in place."""
        super().resizeEvent(event)
        self._layout_overlay()

    def _ndc(self, event):
        point = event.position()
        return (2.0 * point.x() / max(self.width(), 1) - 1.0,
                1.0 - 2.0 * point.y() / max(self.height(), 1))

    def mousePressEvent(self, event):
        """Left: grab.  Right: start tilting."""
        if event.button() == Qt.MouseButton.LeftButton:
            if self.controller.press(self._ndc(event)):
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif event.button() == Qt.MouseButton.RightButton:
            self._tilt_from = (event.position().y(), self.settings.view_angle)

    def mouseDoubleClickEvent(self, event):
        """Drop an insect, unless the spider itself was double-clicked."""
        if event.button() == Qt.MouseButton.LeftButton:
            if not self.controller.press(self._ndc(event)):
                self.controller.add_insect(self._ndc(event))

    def mouseMoveEvent(self, event):
        """Move the pointer, or tilt the camera while right-dragging."""
        if self._tilt_from is not None:
            start, angle = self._tilt_from
            self.settings.set('view_angle',
                              angle + (event.position().y() - start) * 0.2)
        else:
            self.controller.move(self._ndc(event))

    def mouseReleaseEvent(self, event):
        """Let go."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.controller.release()
            self.unsetCursor()
        elif event.button() == Qt.MouseButton.RightButton:
            self._tilt_from = None

    def wheelEvent(self, event):
        """Zoom."""
        steps = event.angleDelta().y() / 120.0
        self.settings.set('zoom', self.settings.zoom * 1.1 ** steps)

    def keyPressEvent(self, event):
        """Window shortcuts first, then spider controls."""
        key = event.key()
        if event.isAutoRepeat():
            return
        if key in (Qt.Key.Key_Tab, Qt.Key.Key_O):
            self.toggle_panel()
        elif key == Qt.Key.Key_F11 or (key == Qt.Key.Key_Escape
                                       and self.window().isFullScreen()):
            self.toggle_full_screen()
        elif key == Qt.Key.Key_Escape:
            self.panel.hide()
        elif key == Qt.Key.Key_C:
            self.panel._checks['user_control'].setChecked(
                not self.settings.user_control)
            self._layout_overlay()
        elif key == Qt.Key.Key_F:
            self.settings.follow_camera = not self.settings.follow_camera
        elif key == Qt.Key.Key_H:
            self.set_overlay_visible(not self.show_overlay)
        elif key == Qt.Key.Key_P:
            self.save_screenshot()
        else:
            self.controller.key_down(key)

    def keyReleaseEvent(self, event):
        """Release spider controls."""
        if not event.isAutoRepeat():
            self.controller.key_up(event.key())

    def event(self, event):
        """Keep Tab for the panel instead of moving keyboard focus."""
        if event.type() == event.Type.KeyPress and event.key() == Qt.Key.Key_Tab:
            self.keyPressEvent(event)
            return True
        return super().event(event)

    def focusOutEvent(self, event):
        """Avoid keys that stay stuck after switching windows."""
        self.controller.release_all()
        super().focusOutEvent(event)

    def save_screenshot(self):
        """Save the current view as a PNG in the Pictures folder."""
        folder = Path(QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.PicturesLocation))
        path = folder / f'spider3d-{time.strftime("%Y%m%d-%H%M%S")}.png'
        saved = self.grabFramebuffer().save(str(path))
        self.status.setText(f'Saved {path}' if saved
                            else f'Could not save {path}')
        self.status.adjustSize()
