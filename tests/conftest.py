"""Shared fixtures."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spider3d.config import Settings  # noqa: E402
from spider3d.sim.world import TIME_STEP, World  # noqa: E402


def simulate(world, seconds):
    """Run ``world`` for ``seconds`` of simulated time."""
    for _ in range(round(seconds / TIME_STEP)):
        world.step()


@pytest.fixture
def settings():
    """Default settings."""
    return Settings()


@pytest.fixture
def world(settings):
    """A reproducible world whose spider has finished dropping in."""
    world = World(settings, seed=1)
    simulate(world, 2.0)
    return world
