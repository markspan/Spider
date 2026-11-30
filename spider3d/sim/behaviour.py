"""Steering: decides how the spider wants to move.

Each function returns a :class:`Drive` (walking speed and turn rate).  They are
pure with respect to the spider, which makes the behaviour easy to test and to
replace.
"""
import math
from dataclasses import dataclass

from .vec import clamp, wrap_angle

#: Top walking speed (units per second) at size and speed 1.
WALK_SPEED = 9.0
#: Top turn rate (radians per second).
TURN_RATE = 2.6
#: The spider stops about this far short of the pointer.
POINTER_DISTANCE = 7.5


@dataclass(frozen=True)
class Drive:
    """Requested motion: forward speed (may be negative) and turn rate."""

    speed: float = 0.0
    turn: float = 0.0


def wander_factor(clock):
    """Slow irregular variation in pace, so walking does not look mechanical."""
    return 0.72 + 0.22 * math.sin(clock * 1.7) + 0.2 * math.sin(clock * 0.53)


def steer_towards(position, heading, target, size, speed, clock, hunting):
    """Walk to ``target``: all the way when hunting, otherwise stop short.

    The spider slows while facing away, so it turns first and then walks.
    """
    offset = (target - position).flat()
    distance = offset.length()
    error = wrap_angle(math.atan2(offset.y, offset.x) - heading)
    turn = clamp(error * 4.0, -TURN_RATE, TURN_RATE) * speed

    facing = clamp(1.0 - abs(error) / (math.pi * 0.55), -0.25, 1.0)
    if hunting:
        gap = distance - 3.2 * size          # the fangs sit this far forward
        approach = clamp(gap / (4.0 * size), -0.35, 1.0)
        pace = WALK_SPEED * approach * (facing if approach > 0 else 1.0)
    else:
        gap = distance - POINTER_DISTANCE * size
        approach = clamp(gap / (7.0 * size), -0.3, 1.0)
        if abs(approach) < 0.09:
            approach = 0.0
        pace = WALK_SPEED * approach * (facing if approach > 0 else 1.0)
        pace *= wander_factor(clock)
        # Do not spin on the spot for a pointer that is practically underfoot.
        turn *= clamp(distance / (3.0 * size), 0.0, 1.0)
        if gap < 0 and abs(error) > math.pi * 0.7:
            turn *= 0.4
    return Drive(pace * size * speed, turn)


def steer_manually(forward, turn, size, speed):
    """Drive from the arrow keys; ``forward`` and ``turn`` are -1, 0 or +1."""
    pace = WALK_SPEED * (1.15 if forward > 0 else 0.6) * forward
    # Steering is mirrored while reversing, like a vehicle.
    direction = -1 if forward < 0 else 1
    return Drive(pace * size * speed, TURN_RATE * 0.85 * turn * direction * speed)
