"""Rendering without a window, for screenshots, benchmarks and tests.

A ``QGuiApplication`` must exist.  Use the platform's normal Qt plugin: the
``offscreen`` plugin usually cannot create OpenGL contexts.
"""
from PySide6.QtGui import QOffscreenSurface, QOpenGLContext, QSurfaceFormat
from PySide6.QtOpenGL import QOpenGLFramebufferObject

from ..view.camera import Camera
from . import gl as G
from .renderer import Renderer


def surface_format():
    """The OpenGL 3.3 core profile the renderer needs."""
    layout = QSurfaceFormat()
    layout.setVersion(3, 3)
    layout.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
    layout.setSwapInterval(1)
    return layout


class OffscreenRenderer:
    """A private OpenGL context plus a :class:`Renderer` drawing into a buffer."""

    def __init__(self, width=1600, height=1000, quality='high'):
        """Create the context and all GPU resources."""
        self.surface = QOffscreenSurface()
        self.surface.setFormat(surface_format())
        self.surface.create()
        self.context = QOpenGLContext()
        self.context.setFormat(surface_format())
        if not self.context.create() or not self.context.makeCurrent(self.surface):
            raise G.GLError('cannot create an OpenGL 3.3 context')
        version = self.context.format().version()
        if version < (3, 3):
            raise G.GLError(f'OpenGL 3.3 is required, got {version}')
        self.gl = self.context.extraFunctions()
        self.renderer = Renderer(self.gl, quality)
        self.camera = Camera()
        self.width, self.height = width, height
        self.output = QOpenGLFramebufferObject(width, height)

    def draw(self, world, settings, target=None):
        """Render one frame."""
        self.camera.update(settings.view_angle, settings.zoom,
                           self.width / self.height, target)
        self.renderer.render(world, settings, self.camera, self.output.handle(),
                             self.width, self.height)

    def image(self):
        """The last frame as a ``QImage``."""
        return self.output.toImage()

    def finish(self):
        """Wait until the GPU has completed all work (for timing)."""
        self.gl.glFinish()
