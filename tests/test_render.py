"""End-to-end rendering.  Runs in a subprocess and skips without OpenGL 3.3."""
import os
import subprocess
import sys

import pytest

from conftest import ROOT

DRIVER = """
import sys
from PySide6.QtWidgets import QApplication
from spider3d.config import SPECIES, Settings
from spider3d.render.gl import GLError
from spider3d.render.offscreen import OffscreenRenderer
from spider3d.render.quality import ORDER
from spider3d.sim.world import TIME_STEP, World

app = QApplication([])
try:
    off = OffscreenRenderer(320, 200, 'low')
except GLError as error:
    print(error)
    sys.exit(77 if 'context' in str(error) else 1)
settings = Settings(zoom=2.0)
world = World(settings, seed=1)
for _ in range(int(2 / TIME_STEP)):
    world.step()
for i, kind in enumerate(('fly', 'beetle', 'moth')):
    world.add_prey((-8.0 + 8 * i, -9.0, 0.0), kind)


def picture():
    off.draw(world, settings, world.spider.position)
    image = off.image()
    assert off.gl.glGetError() == 0
    return [image.pixel(x, y) for x in range(0, 320, 8) for y in range(0, 200, 8)]


for name in ORDER:
    off.renderer.set_quality(name)
    assert len(set(picture())) > 200, name + ' looks blank'

off.renderer.set_quality('low')
colours = {}
for species in SPECIES:
    settings.species = species
    colours[species] = tuple(picture())
assert len(set(colours.values())) == len(SPECIES), 'species look identical'

settings.species = 'redknee'
bristly = picture()
settings.hair_bristle = 0.0
assert picture() != bristly, 'hair bristle has no effect'
settings.hair_bristle = 1.0
with_spider = picture()
settings.hairiness = 0.0
assert picture() != with_spider, 'hair has no effect'

# The coat must be rigid: moving the spider and camera together may not change
# the picture.  (Hair directions derived from world position once did.)
settings.hairiness = 1.0
renderer = off.renderer
renderer._ground = lambda *args: None
for mesh in renderer.scenery.values():
    mesh.instances = 0
world.prey.clear()
pose, arrays, occluders = renderer.build_frame(world, settings)
home = world.spider.position


def shifted(dx):
    moved = {kind: array.copy() for kind, array in arrays.items()}
    for kind, array in moved.items():
        array[:, 0] += dx
        if kind == 'tube':
            array[:, 4] += dx
    renderer.build_frame = lambda *args: (pose, moved, occluders)
    world.spider.position = home + type(home)(dx, 0.0, 0.0)
    off.draw(world, settings, world.spider.position)
    image = off.image()
    return [image.pixelColor(x, y).getRgb()[:3]
            for x in range(0, 320, 2) for y in range(0, 200, 2)]


still = shifted(0.0)
changed = sum(max(abs(a - b) for a, b in zip(p, q)) > 24
              for p, q in zip(still, shifted(0.25)))
assert changed < 0.01 * len(still), f'{changed} of {len(still)} samples changed'
"""


def test_renders_every_preset_and_species():
    environment = dict(os.environ, PYTHONPATH=str(ROOT))
    # The offscreen Qt platform usually has no OpenGL.
    environment.pop('QT_QPA_PLATFORM', None)
    result = subprocess.run([sys.executable, '-c', DRIVER], env=environment,
                            capture_output=True, text=True, timeout=240)
    if result.returncode == 77:
        pytest.skip('no OpenGL 3.3 context available')
    assert result.returncode == 0, result.stdout + result.stderr
