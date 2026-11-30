"""The simulated world: one spider, its prey and the user's pointer."""
import random

from .prey import KINDS, Prey
from .spider import Mode, Spider
from .vec import Vec3, lerp

#: Fixed simulation time step.
TIME_STEP = 1.0 / 120.0
MAX_PREY = 12
#: How close (at size 1) the mouth must get to catch an insect.
CATCH_RADIUS = 1.7


class World:
    """Owns the simulation state and advances it in fixed steps."""

    def __init__(self, settings, seed=None):
        """Create a world; give ``seed`` for a reproducible run."""
        self.settings = settings
        self.rng = random.Random(seed)
        self.spider = Spider(settings, self.rng)
        self.prey = []
        self.eating = None
        self.eaten = 0
        self._owed = 0.0

    def set_pointer(self, point):
        """Tell the spider where the pointer is (a point near the ground)."""
        self.spider.pointer = Vec3(*point)

    def add_prey(self, point, kind=None):
        """Drop an insect at ``point``; the oldest leaves if there are too many."""
        kind = kind or self.rng.choice(KINDS)
        insect = Prey(kind, point, self.rng)
        self.prey.append(insect)
        if len(self.prey) > MAX_PREY:
            oldest = next(p for p in self.prey if p is not self.eating)
            self.prey.remove(oldest)
        return insect

    def target(self):
        """The nearest insect that can still be hunted, or ``None``."""
        free = [p for p in self.prey if not p.caught]
        if not free:
            return None
        here = self.spider.position
        return min(free, key=lambda p: (p.position - here).length())

    def advance(self, elapsed, max_steps=12):
        """Simulate ``elapsed`` seconds of real time in fixed steps."""
        self._owed = min(self._owed + elapsed, max_steps * TIME_STEP)
        while self._owed >= TIME_STEP:
            self.step()
            self._owed -= TIME_STEP

    def step(self):
        """Advance by exactly :data:`TIME_STEP`."""
        for insect in self.prey:
            insect.step(TIME_STEP)

        spider = self.spider
        prey = self.target()
        hunting = prey is not None and not self.settings.user_control
        spider.step(TIME_STEP, prey.position if hunting else None)

        if spider.can_catch and prey is not None:
            reach = CATCH_RADIUS * spider.size
            if (prey.position - spider.mouth).flat().length() < reach:
                prey.caught = True
                self.eating = prey
                spider.feed()
        if self.eating is not None:
            self._digest()

    def _digest(self):
        """Draw the caught insect into the mouth and remove it when finished."""
        insect, spider = self.eating, self.spider
        if spider.mode != Mode.FEEDING:
            self.prey.remove(insect)
            self.eating = None
            self.eaten += 1
            return
        scale = self.settings.size * self.settings.body_scale
        mouth = spider.thorax.point(3.3 * scale, 0.0, -0.9 * scale)
        goal = Vec3(mouth.x, mouth.y, max(mouth.z - 0.5, 0.0))
        insect.position = lerp(insect.position, goal, min(TIME_STEP * 9.0, 1.0))
        insect.scale = max(insect.scale - TIME_STEP * 0.65, 0.2)
