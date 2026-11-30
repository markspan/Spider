"""Static decoration on the ground: pebbles, twigs and dry grass."""
import math
import random

from ..sim.vec import Vec3, heading_vector
from .materials import Mat
from .primitives import Batch

#: Half extents of the decorated area.
AREA_X, AREA_Y = 75.0, 62.0


def build(seed=4):
    """A :class:`~spider3d.model.primitives.Batch` of scenery for ``seed``."""
    rng = random.Random(seed)
    batch = Batch()
    for _ in range(330):
        x = rng.uniform(-AREA_X, AREA_X)
        y = rng.uniform(-AREA_Y, AREA_Y)
        radius = 0.12 + rng.random() ** 5 * 0.55
        # Larger stones only well away from where the spider usually walks.
        if math.hypot(x / 1.4, y) > 30 and rng.random() < 0.07:
            radius = rng.uniform(0.9, 2.6)
        _pebble(batch, rng, x, y, radius)
    for _ in range(18):
        _twig(batch, rng)
    for _ in range(90):
        _blade(batch, rng)
    return batch


def _pebble(batch, rng, x, y, radius):
    angle = rng.uniform(0, math.tau)
    forward = heading_vector(angle)
    left = heading_vector(angle + math.pi / 2)
    height = radius * rng.uniform(0.4, 0.75)
    batch.blob('rock', (x, y, height * 0.28),
               forward * (radius * rng.uniform(0.9, 1.5)), left * radius,
               Vec3(0.0, 0.0, height), Mat.PEBBLE, 0.0, rng.uniform(0, 100))


def _twig(batch, rng):
    point = Vec3(rng.uniform(-AREA_X, AREA_X), rng.uniform(-AREA_Y, AREA_Y), 0.1)
    angle = rng.uniform(0, math.tau)
    radius = rng.uniform(0.12, 0.3)
    for _ in range(rng.randint(3, 6)):
        angle += rng.uniform(-0.45, 0.45)
        after = point + heading_vector(angle) * rng.uniform(1.4, 3.4)
        batch.tube(point, radius, after, radius * 0.85, Mat.TWIG,
                   seed=rng.uniform(0, 100))
        if rng.random() < 0.3:
            branch = after + heading_vector(angle + rng.choice((-1, 1)) * 0.9) * 1.6
            batch.tube(after, radius * 0.5, branch, radius * 0.2, Mat.TWIG)
        point, radius = after, radius * 0.85


def _blade(batch, rng):
    point = Vec3(rng.uniform(-AREA_X, AREA_X), rng.uniform(-AREA_Y, AREA_Y), 0.06)
    angle = rng.uniform(0, math.tau)
    bend = rng.uniform(-0.3, 0.3)
    step = rng.uniform(0.6, 1.5)
    radius = rng.uniform(0.045, 0.085)
    for k in range(4):
        after = point + heading_vector(angle) * step
        batch.tube(point, radius * (1 - k * 0.2), after,
                   radius * (1 - (k + 1) * 0.2), Mat.GRASS,
                   seed=rng.uniform(0, 100))
        point, angle = after, angle + bend
