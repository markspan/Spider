"""What the spider does."""
import math

from conftest import simulate
from spider3d.config import SLIDERS, Settings
from spider3d.sim.behaviour import POINTER_DISTANCE
from spider3d.sim.spider import HOLD_LIMIT, Mode
from spider3d.sim.vec import Vec3, heading_vector
from spider3d.sim.world import MAX_PREY, World


def _finite(world):
    return all(math.isfinite(c) for joints in world.spider.joints
               for point in joints for c in point)


def test_it_drops_in_and_starts_roaming():
    world = World(Settings(), seed=2)
    assert world.spider.mode == Mode.ENTERING
    simulate(world, 2.0)
    assert world.spider.mode == Mode.ROAMING


def test_it_walks_to_the_pointer_and_stops_short(world):
    goal = Vec3(24.0, 12.0, 0.0)
    world.set_pointer(goal)
    simulate(world, 8.0)
    distance = (world.spider.position - goal).length()
    assert 0.6 * POINTER_DISTANCE < distance < 1.5 * POINTER_DISTANCE


def test_it_hunts_and_eats(world):
    world.add_prey((-18.0, 8.0, 0.0), 'beetle')
    world.add_prey((14.0, -9.0, 0.0), 'moth')
    simulate(world, 20.0)
    assert world.eaten == 2
    assert not world.prey


def test_prey_count_is_limited(world):
    for i in range(MAX_PREY + 5):
        world.add_prey((40.0 + i, 40.0, 0.0))
    assert len(world.prey) == MAX_PREY


def test_a_held_leg_follows_then_the_spider_breaks_free(world):
    spider = world.spider
    spider.grab_leg(0)
    target = Vec3(spider.position.x + 20.0, spider.position.y, 3.0)
    world.set_pointer(target)
    simulate(world, 3.0)
    assert spider.mode == Mode.HELD_LEG
    assert (spider.joints[0][-1] - target).length() < 1.5
    simulate(world, HOLD_LIMIT)
    assert spider.mode != Mode.HELD_LEG
    assert spider.held_leg == -1


def test_the_body_follows_when_dragged(world):
    world.spider.grab_body()
    world.set_pointer((15.0, 10.0, 0.0))
    simulate(world, 1.5)
    assert (world.spider.position - Vec3(15.0, 10.0, 0.0)).length() < 0.5
    world.spider.release()
    assert world.spider.mode == Mode.ROAMING


def test_arrow_keys_drive_forwards(world):
    world.settings.user_control = True
    spider = world.spider
    start, ahead = spider.position, heading_vector(spider.heading)
    spider.controls.forward = 1
    simulate(world, 1.5)
    assert (spider.position - start).dot(ahead) > 8.0


def test_leap_rises_and_lands(world):
    spider = world.spider
    spider.crouch()
    simulate(world, 0.4)
    crouched = spider.height.value
    spider.leap()
    simulate(world, 0.27)
    assert spider.mode == Mode.LEAPING
    assert spider.height.value > crouched + 5.0
    simulate(world, 1.0)
    assert spider.mode == Mode.ROAMING
    assert spider.height.value < 4.0


def test_spin_turns_a_full_circle(world):
    world.settings.user_control = True
    spider = world.spider
    spider.spin()
    turned, last = 0.0, spider.heading
    while spider.mode == Mode.SPINNING:
        world.step()
        turned += math.remainder(spider.heading - last, math.tau)
        last = spider.heading
    assert math.isclose(abs(turned), math.tau, rel_tol=0.05)


def test_every_setting_extreme_stays_finite(world):
    world.set_pointer((20.0, -10.0, 0.0))
    for spec in SLIDERS:
        for value in (spec.minimum, spec.maximum):
            world.settings.set(spec.key, value)
            simulate(world, 0.5)
            assert _finite(world), (spec.key, value)


def test_settings_are_clamped(settings):
    settings.set('speed', 99)
    assert settings.speed == 2.0
    settings.set('speed', -99)
    assert settings.speed == 0.5


def test_same_seed_same_behaviour():
    runs = []
    for _ in range(2):
        world = World(Settings(), seed=7)
        world.add_prey((10.0, 5.0, 0.0))
        simulate(world, 3.0)
        runs.append((world.spider.position, world.spider.heading))
    assert runs[0] == runs[1]


def test_advance_uses_fixed_steps(world):
    clock = world.spider.clock
    world.advance(10.0)                  # a long stall is capped
    assert world.spider.clock - clock <= 0.101
