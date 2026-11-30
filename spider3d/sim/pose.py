"""Plain data describing where everything is: the simulation's output."""
import math
from dataclasses import dataclass

from .vec import Vec3


@dataclass(frozen=True)
class Frame:
    """A position with three orthonormal axes (forward, left, up)."""

    origin: Vec3
    forward: Vec3 = Vec3(1.0, 0.0, 0.0)
    left: Vec3 = Vec3(0.0, 1.0, 0.0)
    up: Vec3 = Vec3(0.0, 0.0, 1.0)

    @classmethod
    def from_angles(cls, origin, yaw, pitch=0.0, roll=0.0):
        """Build a frame; positive pitch raises the nose, positive roll the left."""
        forward = Vec3(math.cos(pitch), 0.0, math.sin(pitch)).rotated_z(yaw)
        flat_up = Vec3(-math.sin(pitch), 0.0, math.cos(pitch)).rotated_z(yaw)
        flat_left = Vec3(0.0, 1.0, 0.0).rotated_z(yaw)
        left = flat_left * math.cos(roll) + flat_up * math.sin(roll)
        up = flat_up * math.cos(roll) - flat_left * math.sin(roll)
        return cls(Vec3(*origin), forward, left, up)

    def point(self, x, y=0.0, z=0.0):
        """World position of the local point ``(x, y, z)``."""
        return self.origin + self.direction(x, y, z)

    def direction(self, x, y=0.0, z=0.0):
        """World direction of the local vector ``(x, y, z)``."""
        return self.forward * x + self.left * y + self.up * z


@dataclass(frozen=True)
class SpiderPose:
    """Everything needed to draw the spider."""

    thorax: Frame
    abdomen: Frame
    legs: tuple          # eight tuples of seven joints, in anatomy order
    palps: tuple         # two tuples of five joints (left, right)
    fang_open: float     # 0 closed .. 1 wide open
    breath: float        # abdomen swelling, about -1 .. 1
    size: float


@dataclass(frozen=True)
class PreyPose:
    """Everything needed to draw one insect."""

    kind: str            # 'fly', 'beetle' or 'moth'
    frame: Frame
    scale: float         # shrinks while being eaten
    gait_phase: float    # advances while crawling
    wing: float          # 0 folded .. 1 fully buzzing
    clock: float
    seed: int
