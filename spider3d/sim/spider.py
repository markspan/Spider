"""The spider: combines steering, gait, body motion and special manoeuvres.

Each step runs in this order:

1. update the current :class:`Mode` (timers, transitions);
2. obtain a :class:`~spider3d.sim.behaviour.Drive` and move the body;
3. place the feet (gait, or posed directly when airborne or held);
4. solve every leg with inverse kinematics and publish a pose.
"""
import math
import random
from enum import Enum, auto

from . import behaviour
from .anatomy import FOOT_RADIUS, HIP_DROP, LEGS, STAND_HEIGHT
from .gait import Gait
from .ik import solve_leg
from .pose import Frame, SpiderPose
from .vec import (Spring, Vec3, approach, clamp, heading_vector, lerp,
                  smoothstep, wrap_angle)

DROP_HEIGHT = 28.0
HOLD_LIMIT = 10.0        # seconds before a spider held by a leg jumps free
FEED_TIME = 1.1
LEAP_TIME = 0.55
SPIN_TIME = 0.95
HELD_LIFT = 3.0          # height of a grabbed foot


class Mode(Enum):
    """What the spider is currently doing."""

    ENTERING = auto()    # dropping into view
    ROAMING = auto()     # follows the pointer, hunts, or obeys the keys
    FEEDING = auto()
    HELD_LEG = auto()
    HELD_BODY = auto()
    CROUCHING = auto()   # loading a jump
    LEAPING = auto()
    SPINNING = auto()


AIRBORNE = (Mode.ENTERING, Mode.LEAPING, Mode.SPINNING)


class Controls:
    """State of the keys used in user-control mode."""

    def __init__(self):
        """Start with nothing pressed."""
        self.forward = 0
        self.turn = 0


class Spider:
    """The simulated animal.  Drive it with :meth:`step`."""

    def __init__(self, settings, rng=None):
        """Create a spider above the origin, about to drop in."""
        self.settings = settings
        self.rng = rng or random.Random()
        self.controls = Controls()
        self.position = Vec3(0.0, 0.0, 0.0)   # ground point under the body
        self.heading = -math.pi / 2           # facing the viewer
        self.velocity = Vec3()
        self.pace = 0.0
        self.turn_velocity = 0.0
        self.clock = 0.0
        self.mode = Mode.ENTERING
        self.mode_time = 0.0
        self.stand_tall = False
        self.held_leg = -1
        self.leap_speed = 0.0
        self.leap_turn = 0.0
        self.pointer = Vec3(0.0, -6.0, 0.0)
        self.smoothed_target = self.pointer

        self.height = Spring(DROP_HEIGHT, stiffness=110.0, damping=14.0)
        self.pitch = Spring(0.0, stiffness=90.0, damping=13.0)
        self.roll = Spring(0.0, stiffness=90.0, damping=13.0)
        self.sway = Spring(0.0, stiffness=60.0, damping=7.0)   # abdomen
        self.nod = Spring(0.0, stiffness=70.0, damping=8.0)
        self.fang = 0.0
        self.tap_timer = 3.0
        self.tap_leg = -1
        self.tap_time = 0.0

        self.gait = Gait(self.homes())
        self.joints = [None] * 8
        self.thorax = Frame(Vec3(0.0, 0.0, DROP_HEIGHT))
        self._solve()

    # -- geometry -----------------------------------------------------------

    @property
    def size(self):
        """Overall scale factor."""
        return self.settings.size

    @property
    def mouth(self):
        """Ground point just in front of the fangs."""
        reach = 3.2 * self.size * self.settings.body_scale
        return self.position + heading_vector(self.heading) * reach

    def home(self, index, position=None, heading=None):
        """Ideal ground position of foot ``index`` for a body placement."""
        spec = LEGS[index]
        position = self.position if position is None else position
        heading = self.heading if heading is None else heading
        radius = spec.rest_radius * self.size * self.settings.leg_reach
        spot = position + heading_vector(heading + spec.rest_angle) * radius
        return Vec3(spot.x, spot.y, FOOT_RADIUS)

    def homes(self):
        """Ideal positions of all eight feet, looking slightly ahead of turns."""
        ahead = self.heading + self.turn_velocity * 0.08
        return [self.home(i, heading=ahead) for i in range(8)]

    # -- interaction --------------------------------------------------------

    def grab_leg(self, index):
        """Pick up leg ``index`` and keep it on the pointer."""
        if self.mode == Mode.ENTERING:
            return
        self.held_leg = index
        self._enter(Mode.HELD_LEG)

    def grab_body(self):
        """Pick up the whole spider."""
        if self.mode != Mode.ENTERING:
            self._enter(Mode.HELD_BODY)

    def release(self):
        """Let go of whatever is held."""
        if self.mode in (Mode.HELD_LEG, Mode.HELD_BODY):
            self.held_leg = -1
            self._enter(Mode.ROAMING)

    def crouch(self):
        """Start loading a jump (only while walking)."""
        if self.mode == Mode.ROAMING:
            self._enter(Mode.CROUCHING)

    def leap(self):
        """Release a loaded jump."""
        if self.mode == Mode.CROUCHING:
            self._launch(22.0)

    def spin(self):
        """Hop and twirl."""
        if self.mode == Mode.ROAMING:
            self.leap_turn = float(self.controls.turn or 1)
            self.leap_speed = max(self.velocity.length(), 6.0 * self.size) * 1.2
            self._enter(Mode.SPINNING)

    def feed(self):
        """Stop and eat; the world removes the prey when feeding ends."""
        self._enter(Mode.FEEDING)

    @property
    def can_catch(self):
        """True when the spider is free to grab prey."""
        return self.mode == Mode.ROAMING

    def _launch(self, speed):
        self.leap_speed = speed * self.size * self.settings.speed ** 0.5
        self.leap_turn = float(self.controls.turn)
        self._enter(Mode.LEAPING)

    def _enter(self, mode):
        self.mode = mode
        self.mode_time = 0.0

    # -- simulation ---------------------------------------------------------

    def step(self, dt, target=None):
        """Advance by ``dt`` seconds.  ``target`` is prey to hunt, if any."""
        self.clock += dt
        self.mode_time += dt
        previous = self.position
        previous_heading = self.heading
        previous_velocity = self.velocity

        self._update_mode()
        self._move_body(dt, target)

        moved = (self.position - previous) / dt
        self.velocity = lerp(self.velocity, moved, min(dt * 14.0, 1.0))
        rate = wrap_angle(self.heading - previous_heading) / dt
        self.turn_velocity = lerp(self.turn_velocity, rate, min(dt * 10.0, 1.0))
        acceleration = (self.velocity - previous_velocity) / dt

        self._update_posture(dt, acceleration)
        self._place_feet(dt)
        self._solve()

    def _update_mode(self):
        if self.mode == Mode.ENTERING:
            if self.height.value < STAND_HEIGHT * self.size * 1.6:
                self._enter(Mode.ROAMING)
        elif self.mode == Mode.LEAPING and self.mode_time >= LEAP_TIME:
            self._land()
        elif self.mode == Mode.SPINNING and self.mode_time >= SPIN_TIME:
            self._land()
        elif self.mode == Mode.FEEDING and self.mode_time >= FEED_TIME:
            self._enter(Mode.ROAMING)
        elif self.mode == Mode.HELD_LEG and self.mode_time >= HOLD_LIMIT:
            self.held_leg = -1
            self._launch(16.0)

    def _land(self):
        self.height.velocity = -14.0 * self.size
        self._enter(Mode.ROAMING)

    def _move_body(self, dt, target):
        mode = self.mode
        speed = self.settings.speed
        drive = behaviour.Drive()
        if mode == Mode.ROAMING:
            if self.settings.user_control:
                drive = behaviour.steer_manually(
                    self.controls.forward, self.controls.turn, self.size, speed)
            else:
                goal = target if target is not None else self.pointer
                self.smoothed_target = lerp(self.smoothed_target, goal,
                                            min(dt * 9.0, 1.0))
                drive = behaviour.steer_towards(
                    self.position, self.heading, self.smoothed_target,
                    self.size, speed, self.clock, target is not None)
        elif mode == Mode.LEAPING:
            fade = 1.0 - smoothstep(0.7, 1.0, self.mode_time / LEAP_TIME)
            drive = behaviour.Drive(self.leap_speed * fade, self.leap_turn * 3.2)
        elif mode == Mode.SPINNING:
            drive = behaviour.Drive(self.leap_speed * 0.55,
                                    self.leap_turn * 2 * math.pi / SPIN_TIME)
        elif mode == Mode.HELD_BODY:
            self.pace = 0.0
            offset = (self.pointer - self.position).flat()
            self.position += offset * min(dt * 9.0, 1.0)
            return
        elif mode == Mode.HELD_LEG:
            self.pace = 0.0
            self._follow_held_leg(dt)
            return

        # Ease into the requested speed while walking.  ``pace`` is the
        # commanded speed; ``velocity`` is only a smoothed measurement.
        if mode == Mode.ROAMING:
            self.pace = approach(self.pace, drive.speed, 7.0, dt)
        else:
            self.pace = drive.speed
        self.heading = wrap_angle(self.heading + drive.turn * dt)
        self.position += heading_vector(self.heading) * (self.pace * dt)

    def _follow_held_leg(self, dt):
        """Turn and drag the body after a grabbed foot."""
        spec = LEGS[self.held_leg]
        offset = (self.pointer - self.position).flat()
        distance = offset.length()
        if distance > 1e-3:
            wanted = math.atan2(offset.y, offset.x) - spec.rest_angle
            error = wrap_angle(wanted - self.heading)
            self.heading = wrap_angle(
                self.heading + clamp(error * 3.0, -3.0, 3.0) * dt)
        comfortable = spec.rest_radius * self.size * self.settings.leg_reach * 1.08
        if distance > comfortable:
            pull = offset.normalised() * (distance - comfortable)
            self.position += pull * min(dt * 8.0, 1.0)
        elif distance < comfortable * 0.55:
            push = offset.normalised() * (distance - comfortable * 0.55)
            self.position += push * min(dt * 5.0, 1.0)

    def _update_posture(self, dt, acceleration):
        s = self.settings
        size = self.size
        target = STAND_HEIGHT * size * (1.7 if self.stand_tall else s.body_height)
        pitch = roll = 0.0
        mode = self.mode
        speed = self.velocity.length()

        if mode == Mode.ROAMING:
            bob = math.sin(self.clock * 19.0) * 0.07 * s.walk_bounce
            target += bob * size * clamp(speed / (6.0 * size), 0.0, 1.0)
        elif mode == Mode.CROUCHING:
            target *= 0.42
            pitch = 0.08
        elif mode == Mode.FEEDING:
            target *= 0.7
            pitch = -0.17 + 0.025 * math.sin(self.clock * 21.0)
        elif mode == Mode.HELD_BODY:
            target = STAND_HEIGHT * size * 2.0
            pitch = 0.05 * math.sin(self.clock * 5.0)

        if mode == Mode.LEAPING:
            phase = clamp(self.mode_time / LEAP_TIME, 0.0, 1.0)
            self.height.value = target * 0.7 + math.sin(math.pi * phase) * 8.0 * size
            self.height.velocity = 0.0
            pitch = 0.35 * math.cos(math.pi * phase)
        elif mode == Mode.SPINNING:
            phase = clamp(self.mode_time / SPIN_TIME, 0.0, 1.0)
            self.height.value = target + math.sin(math.pi * phase) * 3.2 * size
            self.height.velocity = 0.0
        elif mode == Mode.ENTERING:
            # Fall with gravity until close to the ground.
            self.height.velocity -= 60.0 * dt
            self.height.value += self.height.velocity * dt
        else:
            self.height.step(target, dt)
            self.height.value = max(self.height.value, 0.9 * size)

        # Lean with acceleration; tilt towards lifted feet.
        forward = heading_vector(self.heading)
        left = forward.rotated_z(math.pi / 2)
        pitch += clamp(acceleration.dot(forward) / size * 0.0016, -0.09, 0.09)
        roll += clamp(-self.turn_velocity * speed / size * 0.0035, -0.07, 0.07)
        if mode == Mode.HELD_LEG:
            side = LEGS[self.held_leg].side
            roll += 0.12 * side
            pitch += 0.1 if LEGS[self.held_leg].pair < 2 else -0.1
        self.pitch.step(pitch, dt)
        self.roll.step(roll, dt)
        self.sway.step(clamp(-self.turn_velocity * 0.1
                             - acceleration.dot(left) / size * 0.002,
                             -0.3, 0.3), dt)
        self.nod.step(clamp(-self.height.velocity / size * 0.012, -0.2, 0.2), dt)

        chewing = mode == Mode.FEEDING
        opening = 0.55 + 0.45 * math.sin(self.clock * 22.0) if chewing else 0.0
        if mode == Mode.CROUCHING:
            opening = 0.8
        self.fang = approach(self.fang, opening, 18.0, dt)

        self.thorax = Frame.from_angles(
            Vec3(self.position.x, self.position.y, self.height.value),
            self.heading, self.pitch.value, self.roll.value)

    def _place_feet(self, dt):
        mode = self.mode
        feet = self.gait.feet
        if mode in AIRBORNE:
            self._pose_airborne(dt)
            return

        excluded = ()
        if mode == Mode.HELD_LEG:
            held = feet[self.held_leg]
            goal = Vec3(self.pointer.x, self.pointer.y,
                        max(self.pointer.z, HELD_LIFT * self.size))
            held.position = lerp(held.position, goal, min(dt * 16.0, 1.0))
            held.swinging = False
            excluded = (self.held_leg,)
        elif mode == Mode.CROUCHING:
            excluded = tuple(range(8))
        elif mode == Mode.FEEDING:
            excluded = self._pose_feeding(dt)
        elif mode == Mode.ROAMING:
            excluded = self._fidget(dt)

        hurry = 1.0 + 0.35 * abs(self.turn_velocity)
        if mode in (Mode.HELD_BODY, Mode.HELD_LEG):
            hurry += 0.6
        self.gait.update(dt, self.homes(), self.velocity.flat(), self.size,
                         self.settings.step_height,
                         hurry * self.settings.speed ** 0.5, excluded)

    def _pose_airborne(self, dt):
        """Move the feet with the body while off the ground."""
        spread = 1.0
        if self.mode == Mode.ENTERING:
            tuck = 0.45
            spread = 0.9
        else:
            duration = LEAP_TIME if self.mode == Mode.LEAPING else SPIN_TIME
            phase = clamp(self.mode_time / duration, 0.0, 1.0)
            tuck = math.sin(math.pi * phase) * 0.55
            spread = 1.0 - 0.18 * math.sin(math.pi * phase)
        for i, foot in enumerate(self.gait.feet):
            home = self.home(i)
            near = lerp(self.position, home.flat(), spread)
            lift = max(self.height.value - STAND_HEIGHT * self.size, 0.0)
            drop = lift + tuck * 3.0 * self.size * (1.0 + 0.25 * math.sin(i * 2.3))
            goal = Vec3(near.x, near.y, FOOT_RADIUS + drop)
            foot.position = lerp(foot.position, goal, min(dt * 30.0, 1.0))
            foot.swinging = False

    def _pose_feeding(self, dt):
        """Fold the front legs around the prey."""
        mouth = self.mouth
        left = heading_vector(self.heading + math.pi / 2)
        held = []
        for i, spec in enumerate(LEGS):
            if spec.pair != 0:
                continue
            spot = mouth + heading_vector(self.heading) * (2.2 * self.size) \
                + left * (spec.side * 2.0 * self.size)
            goal = Vec3(spot.x, spot.y, FOOT_RADIUS)
            foot = self.gait.feet[i]
            foot.position = lerp(foot.position, goal, min(dt * 10.0, 1.0))
            foot.swinging = False
            held.append(i)
        return tuple(held)

    def _fidget(self, dt):
        """Now and then a resting spider taps the ground with a front leg."""
        if self.velocity.length() > 0.3 * self.size or self.settings.user_control:
            self.tap_leg = -1
            return ()
        if self.tap_leg < 0:
            self.tap_timer -= dt
            if self.tap_timer > 0:
                return ()
            self.tap_leg = self.rng.choice((0, 4, 0, 4, 1, 5))
            self.tap_time = 0.0
            self.tap_timer = self.rng.uniform(1.8, 5.5)
        self.tap_time += dt
        foot = self.gait.feet[self.tap_leg]
        home = self.home(self.tap_leg)
        beat = abs(math.sin(self.tap_time * 9.0))
        goal = Vec3(home.x, home.y, FOOT_RADIUS + beat * 1.5 * self.size)
        foot.position = lerp(foot.position, goal, min(dt * 18.0, 1.0))
        foot.swinging = False
        if self.tap_time > 0.7:
            foot.position = home
            self.tap_leg = -1
            return ()
        return (self.tap_leg,)

    # -- pose ----------------------------------------------------------------

    def _solve(self):
        scale = self.size * self.settings.body_scale
        for i, spec in enumerate(LEGS):
            hip = self.thorax.point(spec.hip_x * scale, spec.hip_y * scale,
                                    HIP_DROP * scale)
            lengths = tuple(length * self.size for length in spec.lengths)
            solution = solve_leg(hip, self.gait.feet[i].position, lengths,
                                 self.heading + spec.rest_angle)
            self.joints[i] = solution.joints
            if not solution.reached and self.mode == Mode.HELD_LEG \
                    and i == self.held_leg:
                self.gait.feet[i].position = solution.foot

    def _palp(self, side):
        """Five joints of one pedipalp, which probe and help with feeding."""
        scale = self.size * self.settings.body_scale
        walking = clamp(self.velocity.length() / (4.0 * self.size), 0.0, 1.0)
        wave = math.sin(self.clock * (3.1 + 8.0 * walking) + side * 1.9)
        if self.mode == Mode.FEEDING:
            wave = math.sin(self.clock * 20.0 + side * math.pi / 2)
            reach, spread, tip = 1.1, 0.45, -1.0
        elif self.mode in (Mode.CROUCHING, Mode.HELD_LEG, Mode.HELD_BODY):
            reach, spread, tip = 1.2, 1.5, 0.2
        else:
            reach, spread, tip = 1.0, 1.0, -1.0 + 0.35 * max(wave, 0.0)
        f = self.thorax
        base = f.point(2.0 * scale, side * 0.75 * scale, -0.4 * scale)
        elbow = f.point(3.35 * scale, side * 1.35 * spread * scale, 0.35 * scale)
        wrist = f.point((4.3 + 0.2 * wave) * reach * scale,
                        side * 1.5 * spread * scale, (0.25 + 0.2 * wave) * scale)
        ground = f.point((5.15 + 0.35 * wave) * reach * scale,
                         side * 1.25 * spread * scale, 0.0)
        end_height = max(ground.z + tip * 1.75 * scale, FOOT_RADIUS)
        end = Vec3(ground.x, ground.y, end_height)
        knuckle = lerp(wrist, end, 0.55) + Vec3(0.0, 0.0, 0.3 * scale)
        return base, elbow, wrist, knuckle, end

    def pose(self):
        """Snapshot of the whole body for drawing and picking."""
        scale = self.size * self.settings.body_scale
        pedicel = self.thorax.point(-1.35 * scale, 0.0, 0.1 * scale)
        abdomen = Frame.from_angles(
            pedicel, self.heading + self.sway.value,
            self.pitch.value * 0.5 + 0.1 - self.nod.value,
            self.roll.value * 0.7)
        centre = abdomen.point(-2.45 * scale, 0.0, 0.3 * scale)
        abdomen = Frame(centre, abdomen.forward, abdomen.left, abdomen.up)
        tired = 1.0 + 1.5 * clamp(self.velocity.length() / 20.0, 0.0, 1.0)
        breath = math.sin(self.clock * 2.1 * tired)
        return SpiderPose(self.thorax, abdomen, tuple(self.joints),
                          (self._palp(1), self._palp(-1)), self.fang, breath,
                          self.size)
