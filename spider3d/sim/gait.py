"""Foot placement: an event-driven alternating-tetrapod gait.

Planted feet stay fixed in the world while the body moves over them.  A foot
lifts when it has drifted too far from its *home* (the ideal resting spot under
the moving body), provided no foot of the other tetrapod is in the air.  This
produces the alternating pattern at speed and irregular, natural looking single
steps when creeping or turning, without a fixed-frequency clock.
"""
import math

from .anatomy import FOOT_RADIUS, LEGS
from .vec import Vec3, clamp, lerp, smootherstep

#: Drift from home, at size 1, that makes a foot want to step.
STEP_THRESHOLD = 1.35
#: Multiple of the threshold at which a foot steps regardless of its group.
EMERGENCY_FACTOR = 2.1


class Foot:
    """State of one foot."""

    def __init__(self, position):
        """Create a planted foot at ``position``."""
        self.position = Vec3(*position)
        self.swinging = False
        self.progress = 0.0
        self.duration = 0.15
        self.start = self.position
        self.goal = self.position
        self.height = 1.0
        self.wait = 0.0   # time before it may lift again

    def lift(self, goal, duration, height):
        """Begin a step towards ``goal``."""
        self.swinging = True
        self.progress = 0.0
        self.duration = duration
        self.start = self.position
        self.goal = goal
        self.height = height

    def advance(self, dt):
        """Move a swinging foot along its arc."""
        self.progress = min(self.progress + dt / self.duration, 1.0)
        ground = lerp(self.start, self.goal, smootherstep(self.progress))
        arc = math.sin(math.pi * self.progress) * self.height
        self.position = Vec3(ground.x, ground.y, ground.z + arc)
        if self.progress >= 1.0:
            self.swinging = False
            self.position = self.goal
            self.wait = 0.04


class Gait:
    """Decides when and where each of the eight feet steps."""

    def __init__(self, homes):
        """Plant all feet at their ``homes``."""
        self.feet = [Foot(Vec3(h.x, h.y, FOOT_RADIUS)) for h in homes]
        self.idle_time = 0.0

    def swinging_groups(self):
        """Set of tetrapod groups that currently have a foot in the air."""
        return {LEGS[i].group for i, f in enumerate(self.feet) if f.swinging}

    def update(self, dt, homes, velocity, size, step_height, hurry=1.0,
               excluded=()):
        """Advance all feet.

        ``homes`` are the ideal ground positions under the body, ``velocity``
        its ground velocity, ``hurry`` shortens steps (turning quickly or being
        dragged) and legs listed in ``excluded`` are controlled by the caller.
        """
        speed = velocity.length()
        moving = speed > 0.4 * size
        self.idle_time = 0.0 if moving else self.idle_time + dt
        # Faster walking means quicker steps.
        duration = clamp(0.21 / (0.75 + speed / (9.0 * size)), 0.075, 0.24) / hurry
        threshold = STEP_THRESHOLD * size
        if self.idle_time > 0.35:
            threshold *= 0.5          # tidy up the stance when standing still

        def landing(index):
            lead = velocity * (duration * 0.9)
            overshoot = velocity.normalised((0, 0, 0)) * (threshold * 0.55
                                                          if moving else 0.0)
            spot = homes[index] + lead + overshoot
            return Vec3(spot.x, spot.y, FOOT_RADIUS)

        candidates = []
        for i, foot in enumerate(self.feet):
            if i in excluded:
                continue
            foot.wait = max(foot.wait - dt, 0.0)
            if foot.swinging:
                # Retarget in flight so that turns stay accurate.
                foot.goal = lerp(foot.goal, landing(i), min(dt * 12.0, 1.0))
                foot.advance(dt)
                continue
            error = (foot.position - homes[i]).flat().length()
            floating = foot.position.z > FOOT_RADIUS + 0.05
            if floating or (error > threshold and foot.wait == 0.0):
                candidates.append((error / threshold + floating * 10, i))

        for urgency, i in sorted(candidates, reverse=True):
            group = LEGS[i].group
            others_up = (1 - group) in self.swinging_groups()
            if others_up and (urgency < EMERGENCY_FACTOR
                              or self._neighbour_swinging(i)):
                continue
            height = 1.15 * size * step_height
            if not moving:
                height *= 0.6
            self.feet[i].lift(landing(i), duration, height)

    def _neighbour_swinging(self, index):
        """True if an adjacent leg on the same side is in the air."""
        spec = LEGS[index]
        return any(f.swinging for j, f in enumerate(self.feet)
                   if LEGS[j].side == spec.side
                   and abs(LEGS[j].pair - spec.pair) == 1)
