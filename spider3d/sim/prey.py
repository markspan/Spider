"""Insects for the spider to hunt."""
import math

from .pose import Frame, PreyPose
from .vec import Vec3, approach, wrap_angle

KINDS = ('fly', 'beetle', 'moth')
_CRAWL_SPEED = {'fly': 2.4, 'beetle': 1.5, 'moth': 0.7}
_BODY_HEIGHT = {'fly': 0.55, 'beetle': 0.45, 'moth': 0.5}


class Prey:
    """One insect that rests, crawls in short bursts and sometimes buzzes."""

    def __init__(self, kind, position, rng):
        """Place an insect of ``kind`` at ``position``."""
        self.kind = kind
        self.position = Vec3(position[0], position[1], 0.0)
        self.rng = rng
        self.heading = rng.uniform(-math.pi, math.pi)
        self.target_heading = self.heading
        self.timer = rng.uniform(0.4, 1.6)
        self.crawling = False
        self.buzz_time = 0.0
        self.wing = 0.0
        self.phase = 0.0
        self.clock = 0.0
        self.scale = 1.0
        self.caught = False
        self.seed = rng.randrange(1000)

    def step(self, dt):
        """Advance the insect's behaviour by ``dt`` seconds."""
        self.clock += dt
        if self.caught:
            self.wing = 0.6 * self.scale
            return
        self.timer -= dt
        if self.timer <= 0:
            self.crawling = not self.crawling
            self.timer = self.rng.uniform(0.3, 1.1) if self.crawling \
                else self.rng.uniform(0.9, 3.5)
            self.target_heading = self.heading + self.rng.uniform(-1.6, 1.6)
            if self.kind != 'beetle' and self.rng.random() < 0.18:
                self.buzz_time = self.rng.uniform(0.2, 0.7)
        self.buzz_time = max(self.buzz_time - dt, 0.0)
        self.wing = approach(self.wing, 1.0 if self.buzz_time > 0 else 0.0,
                             18.0, dt)
        if self.crawling:
            turn = wrap_angle(self.target_heading - self.heading)
            self.heading += turn * min(dt * 6.0, 1.0)
            pace = _CRAWL_SPEED[self.kind]
            self.position += Vec3(math.cos(self.heading),
                                  math.sin(self.heading)) * (pace * dt)
            self.phase += dt * pace * 7.0

    def pose(self):
        """Snapshot for drawing."""
        height = _BODY_HEIGHT[self.kind]
        height += self.wing * 0.12 * math.sin(self.clock * 40.0)
        origin = Vec3(self.position.x, self.position.y,
                      self.position.z + height)
        return PreyPose(self.kind, Frame.from_angles(origin, self.heading),
                        self.scale, self.phase, self.wing, self.clock,
                        self.seed)
