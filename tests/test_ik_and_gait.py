"""Inverse kinematics and foot placement."""
import math
import random

from conftest import simulate
from spider3d.sim.anatomy import LEGS
from spider3d.sim.gait import STEP_THRESHOLD
from spider3d.sim.ik import solve_leg
from spider3d.sim.vec import Vec3, heading_vector, wrap_angle

HIP = Vec3(0.0, 0.0, 2.2)


def _lengths_are_exact(joints, lengths):
    return all(math.isclose((joints[k + 1] - joints[k]).length(), length,
                            abs_tol=1e-6)
               for k, length in enumerate(lengths))


def test_wrap_angle_is_in_range():
    for value in (-20.0, -math.pi, 0.0, math.pi, 7.5):
        wrapped = wrap_angle(value)
        assert -math.pi <= wrapped < math.pi
        assert math.isclose(math.sin(wrapped), math.sin(value), abs_tol=1e-9)


def test_segment_lengths_never_change():
    rng = random.Random(0)
    for _ in range(2000):
        spec = rng.choice(LEGS)
        goal = Vec3(rng.uniform(-20, 20), rng.uniform(-20, 20), rng.uniform(-3, 9))
        solution = solve_leg(HIP, goal, spec.lengths, spec.rest_angle)
        assert _lengths_are_exact(solution.joints, spec.lengths)


def test_comfortable_goals_are_reached():
    for spec in LEGS:
        goal = heading_vector(spec.rest_angle) * (spec.rest_radius - 1.0) \
            + Vec3(0, 0, 0.2)
        solution = solve_leg(HIP, goal, spec.lengths, spec.rest_angle)
        assert solution.reached, spec.name
        knee = solution.joints[2]
        assert knee.z > HIP.z, 'the knee arches above the hip'


def test_distant_goals_stretch_the_leg_towards_them():
    spec = LEGS[0]
    goal = heading_vector(spec.rest_angle) * 60.0
    solution = solve_leg(HIP, goal, spec.lengths, spec.rest_angle)
    assert not solution.reached
    assert (solution.foot - goal).length() < (HIP - goal).length() - 9.0


def test_solution_is_continuous():
    """Sweeping the goal must never make a joint jump."""
    spec = LEGS[1]
    previous = None
    for i in range(600):
        radius = 4.0 + i * 0.02          # from folded to far out of reach
        goal = heading_vector(spec.rest_angle) * radius + Vec3(0, 0, 0.2)
        joints = solve_leg(HIP, goal, spec.lengths, spec.rest_angle).joints
        if previous:
            assert max((a - b).length() for a, b in zip(joints, previous)) < 0.35
        previous = joints


def test_planted_feet_do_not_slide(world):
    world.set_pointer((25.0, 5.0, 0.0))
    spider = world.spider
    for _ in range(360):
        before = [(f.position, f.swinging) for f in spider.gait.feet]
        world.step()
        if spider.tap_leg >= 0:
            continue
        for (position, was_swinging), foot in zip(before, spider.gait.feet):
            if not was_swinging and not foot.swinging:
                assert foot.position == position


def test_walking_alternates_and_keeps_up(world):
    world.set_pointer((40.0, 0.0, 0.0))
    spider = world.spider
    lifted = set()
    both_groups = frames = 0
    for _ in range(360):
        world.step()
        frames += 1
        both_groups += len(spider.gait.swinging_groups()) == 2
        for i, foot in enumerate(spider.gait.feet):
            if foot.swinging:
                lifted.add(i)
            error = (foot.position - spider.home(i)).flat().length()
            assert error < STEP_THRESHOLD * 5, LEGS[i].name
    assert lifted == set(range(8)), 'every leg takes part'
    assert both_groups < frames * 0.15, 'the two tetrapods take turns'


def test_each_tetrapod_has_four_legs():
    assert sum(spec.group == 0 for spec in LEGS) == 4
    assert [spec.group for spec in LEGS if spec.pair == 0] in ([0, 1], [1, 0])


def test_standing_still_settles_the_feet(world):
    world.set_pointer(world.spider.mouth)
    world.settings.user_control = True
    simulate(world, 3.0)
    assert not world.spider.gait.swinging_groups()
