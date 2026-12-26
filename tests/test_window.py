"""The window around the 3D view.  Runs in a subprocess; needs no OpenGL."""
import os
import subprocess
import sys

from conftest import ROOT

DRIVER = """
from PySide6.QtWidgets import QApplication
from spider3d.config import Settings
from spider3d.sim.world import World
from spider3d.ui.window import MainWindow, SpiderView

app = QApplication([])
settings = Settings()
view = SpiderView(World(settings, seed=1), settings)
window = MainWindow(view)

# As a top-level window the view turns black if it is resized while opening.
assert view.window() is window and not view.isWindow()
screen = window.screen().availableGeometry()
assert screen.contains(window.geometry()), (screen, window.geometry())
assert window.focusWidget() is view, 'keys would not reach the view'
print(screen.width(), screen.height(), window.width(), window.height())
"""


def _open(scale):
    environment = dict(os.environ, PYTHONPATH=str(ROOT), QT_SCALE_FACTOR=scale,
                       QT_QPA_PLATFORM='offscreen')
    result = subprocess.run([sys.executable, '-c', DRIVER], env=environment,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    return [int(number) for number in result.stdout.split()]


def test_window_fits_the_screen_at_every_scale():
    for scale in ('1', '1.5', '2'):
        screen_width, screen_height, width, height = _open(scale)
        assert 200 < width < screen_width and 200 < height < screen_height
