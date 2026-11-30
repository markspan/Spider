"""A small immutable 3D vector and scalar helpers.

NumPy is deliberately not used here: for single three-element vectors plain
Python is faster, and the simulation stays dependency free.
"""
import math
from typing import NamedTuple


class Vec3(NamedTuple):
    """An immutable 3D vector."""

    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def __add__(self, other):
        """Component-wise sum."""
        return Vec3(self.x + other[0], self.y + other[1], self.z + other[2])

    def __sub__(self, other):
        """Component-wise difference."""
        return Vec3(self.x - other[0], self.y - other[1], self.z - other[2])

    def __mul__(self, scalar):
        """Scale by a number."""
        return Vec3(self.x * scalar, self.y * scalar, self.z * scalar)

    __rmul__ = __mul__

    def __truediv__(self, scalar):
        """Divide by a number."""
        return self * (1.0 / scalar)

    def __neg__(self):
        """Opposite vector."""
        return Vec3(-self.x, -self.y, -self.z)

    def dot(self, other):
        """Scalar product."""
        return self.x * other[0] + self.y * other[1] + self.z * other[2]

    def cross(self, other):
        """Vector product."""
        return Vec3(self.y * other[2] - self.z * other[1],
                    self.z * other[0] - self.x * other[2],
                    self.x * other[1] - self.y * other[0])

    def length(self):
        """Euclidean length."""
        return math.sqrt(self.dot(self))

    def normalised(self, fallback=(1.0, 0.0, 0.0)):
        """Unit vector in this direction, or ``fallback`` for a zero vector."""
        size = self.length()
        return self / size if size > 1e-9 else Vec3(*fallback)

    def flat(self):
        """Projection onto the ground plane."""
        return Vec3(self.x, self.y, 0.0)

    def rotated_z(self, angle):
        """Rotation about the vertical axis (counter-clockwise from above)."""
        c, s = math.cos(angle), math.sin(angle)
        return Vec3(c * self.x - s * self.y, s * self.x + c * self.y, self.z)


def heading_vector(angle):
    """Unit ground vector pointing along ``angle``."""
    return Vec3(math.cos(angle), math.sin(angle), 0.0)


def clamp(value, low, high):
    """Limit ``value`` to the range ``[low, high]``."""
    return low if value < low else high if value > high else value


def lerp(a, b, t):
    """Linear interpolation between ``a`` and ``b`` (numbers or vectors)."""
    return a + (b - a) * t


def wrap_angle(angle):
    """Equivalent angle in ``[-pi, pi)``."""
    return (angle + math.pi) % (2 * math.pi) - math.pi


def smoothstep(edge0, edge1, value):
    """Hermite ramp from 0 at ``edge0`` to 1 at ``edge1``."""
    t = clamp((value - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def smootherstep(t):
    """Ease in and out with zero velocity and acceleration at both ends."""
    t = clamp(t, 0.0, 1.0)
    return t * t * t * (t * (t * 6 - 15) + 10)


def approach(current, target, rate, dt):
    """Frame-rate independent exponential approach towards ``target``."""
    return current + (target - current) * (1.0 - math.exp(-rate * dt))


class Spring:
    """A damped spring, used for body height and other secondary motion."""

    def __init__(self, value=0.0, stiffness=120.0, damping=16.0):
        """Create a spring at rest at ``value``."""
        self.value = value
        self.velocity = 0.0
        self.stiffness = stiffness
        self.damping = damping

    def step(self, target, dt):
        """Advance by ``dt`` seconds towards ``target``; return the value."""
        accel = self.stiffness * (target - self.value) - self.damping * self.velocity
        self.velocity += accel * dt
        self.value += self.velocity * dt
        return self.value
