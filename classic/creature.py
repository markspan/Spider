"""Spider simulation: a Python port of the ActionScript 3 code in spider.swf.

The original is by Tomas Eriksson.  This module has no GUI dependencies; it
only computes where every body part is.  All motion is per frame, designed
for 60 frames per second.

Leg positions live on the flat "ground plane", relative to the spider.  The
camera tilt squashes that plane vertically by ``factor_y`` and shifts raised
objects up the screen by ``factor_z``.
"""
import math
import random

STAGE_W, STAGE_H = 1600, 1000
CENTRE_X, CENTRE_Y = STAGE_W // 2, STAGE_H // 2
FPS = 60


def cosd(angle):
    return math.cos(math.radians(angle))


def sind(angle):
    return math.sin(math.radians(angle))


def atan2d(y, x):
    return math.degrees(math.atan2(y, x))


def nonzero(value):
    """Flash quietly yields NaN on 0/0; Python raises, so avoid exact zero."""
    return value if abs(value) > 1e-9 else 1e-9


def root(value):
    return math.sqrt(max(value, 0.0))


def rotated(x, y, angle):
    c, s = cosd(angle), sind(angle)
    return c * x - s * y, s * x + c * y


def nearest_angle(angle, reference):
    """Return ``angle`` shifted by whole turns to lie closest to ``reference``."""
    while abs(angle - reference - 360) < abs(angle - reference):
        angle -= 360
    while abs(angle - reference + 360) < abs(angle - reference):
        angle += 360
    return angle


def blur_amount(y):
    """Depth-of-field blur for an object at ground position ``y``."""
    return max(abs(y) * 0.01 - 1, 0)


class Part:
    """A placed sprite: position, rotation (degrees), scale and depth key."""

    def __init__(self, art, frame=0):
        self.art = art
        self.frame = frame
        self.x = self.y = 0.0
        self.rotation = 0.0
        self.sx = self.sy = 1.0
        self.depth = -1

    def span(self, x, y, dx, dy):
        """Stretch a 100 px long limb segment from (x, y) along (dx, dy)."""
        self.x, self.y = x, y
        self.rotation = atan2d(dy, dx)
        self.sx = math.hypot(dx, dy) / 100


class Leg:
    def __init__(self, index):
        self.random = random.random() * 0.2 + 0.8
        self.side = index in (1, 2, 5, 6)
        self.angle = index * 30 + (45 if index < 4 else 105)
        self.angle2 = index * 45 + 22.5
        self.x = cosd(self.angle) * 200
        self.y = sind(self.angle) * 200
        self.moving = 0.0
        self.move_speed = 1
        self.dx = self.dy = 0.0
        self.lift = 0.0
        # Three visible segments and two shadow segments.
        self.base = Part('leg_base', random.randrange(2))
        self.middle = Part('leg_middle', random.randrange(2))
        self.shadow_inner = Part('shadow_leg_inner')
        self.shadow_outer = Part('shadow_leg_outer')
        self.tip = Part('leg_tip', random.randrange(2))


class Insect:
    def __init__(self, x, y):
        pick = random.random()
        art = 'fly' if pick < 0.3 else 'bug' if pick < 0.5 else 'pupa'
        self.x, self.y = x, y
        self.part = Part(art)
        self.part.sx = 1 if random.random() < 0.5 else -1
        self.part.rotation = (random.random() - 0.5) * 30


class Spider:
    def __init__(self):
        self.mouse_x, self.mouse_y = CENTRE_X, CENTRE_Y  # stage coordinates
        self.frame_count = 0
        self.intro = 50
        self.insects = []  # sorted nearest first
        self.insect_draw_order = []  # oldest first
        self.control = False

        self.grab_leg = -1
        self.grab_body = False
        self.grab_frame = 0
        self.body_dx = self.body_dy = self.body_rot = 0.0
        self.bounce_counter = 0.0
        self.z = 0.0
        self.head_dir = self.dir = 0.0
        self.active_leg = 0
        self.counter = self.counter_stop = 0.0
        self.pause = 0
        self.go_m = 0.0
        self.go_x = self.go_y = 0.0
        self.x = self.y = 0.0
        self.user_speed = 0.0
        self.key_turn = self.key_forward = 0
        self.jumping = False
        self.jump_counter = 0
        self.spin_counter = 0
        self.jump_turn = 0

        self.palp_a = Part('palp')
        self.palp_b = Part('palp')
        self.back = Part('back')
        self.back.depth = 0
        self.body = Part('body')
        self.body.depth = 10000
        self.shadow_body = Part('shadow_body')
        # Rotation of the artwork inside the three body containers, and the
        # vertical offset of the highlight on top of it.
        self.light_y = -2.0

        self.factor_y, self.factor_z = 1.0, 0.0
        self.shadow_scale = 1.0
        self.base_speed = self.speed = 1.0
        self.body_height = 15.0
        self.body_scale = 1.0
        self.leg_scale = 1.0
        self.leg_thickness = 1.0
        self.leg_dist_scale = 1.0
        self.leg_raise = 30.0
        self.bounce = 5.0

        self.legs = [Leg(i) for i in range(8)]
        self.group = [self.palp_a, self.palp_b, self.back, self.body]
        for leg in self.legs:
            self.group += [leg.base, leg.middle, leg.tip]

        self.set_leg_scale(1)
        self.set_leg_thickness(1)
        self.set_tilt(0)
        self.set_body_scale(1)

    # -- settings ---------------------------------------------------------

    def set_tilt(self, degrees):
        self.factor_y = cosd(degrees)
        self.factor_z = sind(degrees)
        self.update_layout()

    def set_shadow_scale(self, value):
        self.shadow_scale = value

    def set_speed(self, value):
        self.base_speed = value

    def set_body_height(self, value):
        self.body_height = value

    def set_body_scale(self, value):
        self.body_scale = value
        self.update_layout()

    def set_leg_scale(self, value):
        self.leg_scale = value
        self.update_layout()

    def set_leg_thickness(self, value):
        self.leg_thickness = value
        self.update_layout(shuffle=True)

    def set_leg_dist_scale(self, value):
        self.leg_dist_scale = value

    def set_leg_raise(self, value):
        self.leg_raise = value

    def set_bounce(self, value):
        self.bounce = value

    def set_control(self, value):
        self.control = bool(value)

    def update_layout(self, shuffle=False):
        width = self.body_scale * self.leg_scale
        height = (self.factor_y * 0.6 + 0.4) * width
        for part in (self.body, self.shadow_body, self.back):
            part.sx, part.sy = width, height
        self.palp_a.sx = self.palp_b.sx = self.leg_scale
        self.palp_a.sy = self.leg_scale * self.leg_thickness
        self.palp_b.sy = -self.leg_scale * self.leg_thickness

        thick = self.leg_thickness * ((self.leg_scale - 1) * 0.5 + 1)
        for leg in self.legs:
            for part in (leg.base, leg.middle, leg.shadow_inner,
                         leg.shadow_outer, leg.tip):
                part.sy = thick
            if shuffle:
                # Mirror some segments so the legs do not all look alike.
                if random.random() < 0.5:
                    leg.base.sy *= -1
                    leg.shadow_inner.sy *= -1
                if random.random() < 0.5:
                    leg.middle.sy *= -1
                    leg.shadow_outer.sy *= -1

    # -- placement --------------------------------------------------------

    @property
    def screen_x(self):
        return self.x + CENTRE_X

    @property
    def screen_y(self):
        return self.y * self.factor_y + CENTRE_Y

    def set_position(self, x, y, turn):
        self.x, self.y = x, y
        if turn:
            for leg in self.legs:
                leg.x, leg.y = rotated(leg.x, leg.y, turn)
            self.dir += turn

    def local_mouse(self):
        return self.mouse_x - self.screen_x, self.mouse_y - self.screen_y

    # -- inverse kinematics -----------------------------------------------

    def move_leg(self, index, foot_x, foot_y, vel_x, vel_y, heading):
        """Step one leg and solve its three-segment pose."""
        leg = self.legs[index]
        fy, fz, scale = self.factor_y, self.factor_z, self.leg_scale
        grabbed = self.grab_leg == index
        z = self.z

        if 20 <= self.jump_counter <= 80 or self.spin_counter > 0:
            twist = self.jump_turn * (2 if self.key_forward >= 0 else -2)
            foot_x, foot_y = rotated(foot_x, foot_y, twist)
        if grabbed:
            mx, my = self.local_mouse()
            foot_x, foot_y = mx, (my + z * fz) / fy

        # Keep the foot out from under the body.
        dist = nonzero(math.hypot(foot_x, foot_y))
        inner = 50 * self.body_scale * scale
        if dist < inner:
            if grabbed:
                self.body_dx = foot_x - foot_x * inner / dist
                self.body_dy = foot_y - foot_y * inner / dist
            foot_x *= inner / dist
            foot_y *= inner / dist

        hip_angle = leg.angle + self.head_dir
        rest_angle = leg.angle2 + heading
        leg.base.depth = int(10000 + foot_y)
        leg.middle.depth = int(10000 + foot_y * 2)
        leg.tip.depth = int(10000 + foot_y * 3)
        reach = scale * 150
        hip_x = 25 * self.body_scale * scale * cosd(hip_angle)
        hip_y = 25 * self.body_scale * scale * sind(hip_angle)
        rx, ry = foot_x - hip_x, foot_y - hip_y

        # Limit how far a leg may swing away from its natural direction.
        swing = nearest_angle(atan2d(ry, rx), hip_angle)
        if abs(hip_angle - swing) > 40:
            excess = abs(hip_angle - swing) - 40
            correction = excess if hip_angle > swing else -excess
            if grabbed:
                self.body_rot = -correction
            else:
                foot_x, foot_y = rotated(foot_x, foot_y, correction)
                rx, ry = foot_x - hip_x, foot_y - hip_y

        flat = nonzero(math.hypot(rx, ry))  # horizontal hip-to-foot distance
        if flat < 30 * scale:
            if grabbed:
                self.body_dx = foot_x - foot_x * 30 * scale / flat
                self.body_dy = foot_y - foot_y * 30 * scale / flat
            rx *= 30 * scale / flat
            ry *= 30 * scale / flat
            flat = 30 * scale
            foot_x, foot_y = hip_x + rx, hip_y + ry

        if grabbed:
            foot_z = z
        else:
            hop = 0
            if self.spin_counter > 0:
                hop = math.sin(self.spin_counter * math.pi / 100) * 50 * scale
            elif self.jump_counter > 0:
                hop = max((z - 100 * scale) * 2 * leg.random, 0)
            foot_z = leg.lift + hop
        drop = z - foot_z
        span = nonzero(math.hypot(flat, drop))

        out_of_reach = False
        if span > reach:
            if grabbed:
                self.body_dx = (-rx / flat) * (reach - flat)
                self.body_dy = (-ry / flat) * (reach - flat)
            if flat > reach:
                shrink = reach / span
                rx *= shrink
                ry *= shrink
                foot_x, foot_y = hip_x + rx, hip_y + ry
                flat *= shrink
                out_of_reach = True
            sign = 1 if z > 0 else -1
            foot_z = z - sign * root(reach * reach - flat * flat)
            drop = z - foot_z
            span = nonzero(math.hypot(flat, drop))

        # First joint: triangle formed by the thigh and the rest of the leg.
        thigh = reach * 0.4
        rest = reach * 0.6 * (span / reach * 0.1 + 0.9)
        shin = foot = reach * 0.3
        along = (span ** 2 + thigh ** 2 - rest ** 2) / (2 * span * thigh) * thigh
        across = root(thigh ** 2 - along ** 2) if thigh > along else 0
        rem_z = drop - along * drop / span + across * flat / span
        rem_r = (flat - along * flat / span) - across * flat / span * drop / span
        rem = nonzero(math.hypot(rem_r, rem_z))
        # Second joint, solved the same way for the remaining distance.
        along2 = (rem * rem + shin ** 2 - foot ** 2) / (2 * rem * shin) * shin
        across2 = root(shin ** 2 - along2 ** 2) if shin > along2 else 0

        # Where the leg wants to stand next.
        spread = 100 * scale * self.leg_dist_scale
        goal_x = hip_x + cosd(rest_angle) * spread
        goal_y = hip_y + sind(rest_angle) * spread
        if not self.grab_body:
            goal_x += 30 * vel_x
            goal_y += 30 * vel_y
        error = math.hypot(goal_x - foot_x, goal_y - foot_y)

        airborne = not (self.jump_counter < 20 or self.jump_counter > 80) \
            or self.spin_counter != 0
        if not airborne and not grabbed:
            held = self.grab_body or self.grab_leg > -1
            wants_step = (error > 50 * scale
                          and (index == self.active_leg or held)
                          and leg.moving == 0)
            if wants_step or span > reach or out_of_reach:
                leg.move_speed = 3 if held else 1
                leg.moving = 20
                leg.dx = (goal_x - foot_x) / leg.moving * leg.move_speed
                leg.dy = (goal_y - foot_y) / leg.moving * leg.move_speed
            if leg.moving > 0:
                leg.moving = max(leg.moving - self.speed * leg.move_speed, 0)
                held = self.grab_body or self.grab_leg != -1
                leg.lift = (math.sin(math.pi * leg.moving / 20)
                            * (10 if held else self.leg_raise) * scale)
                foot_x += leg.dx
                foot_y += leg.dy

        leg.x, leg.y = foot_x, foot_y
        self.back.y = self.body.y = -z * fz
        ss = self.shadow_scale
        self.shadow_body.x = z * ss
        self.shadow_body.y = z * ss * fy

        # Project the joints to the screen.
        knee_r_x = along * rx / span + across * rx / span * drop / span
        knee_r_y = along * ry / span + across * ry / span * drop / span
        knee_up = along * drop / span - across * flat / span

        x0, y0 = hip_x, hip_y * fy - z * fz
        x1, y1 = knee_r_x, knee_r_y * fy + knee_up * fz
        leg.base.span(x0, y0, x1, y1)
        x2 = along2 * rx / flat * rem_r / rem + across2 * rx / span * rem_z / rem
        y2 = ((along2 * ry / flat * rem_r / rem
               + across2 * ry / span * rem_z / rem) * fy
              + (along2 * rem_z / rem - across2 * rem_r / rem
                 + drop - z + foot_z) * fz)
        leg.middle.span(x0 + x1, y0 + y1, x2, y2)
        x3 = foot_x - x2 - x1 - x0
        y3 = foot_y * fy - foot_z * fz - y2 - y1 - y0
        leg.tip.span(x0 + x1 + x2, y0 + y1 + y2, x3, y3)

        # The same pose projected along the light direction for the shadow.
        sx0 = hip_x + z * ss
        sy0 = hip_y * fy + z * ss * fy
        sx1 = knee_r_x - knee_up * ss
        sy1 = knee_r_y * fy - knee_up * ss * fy
        leg.shadow_inner.span(sx0, sy0, sx1, sy1)
        sx2 = foot_x - sx1 + foot_z * ss - sx0
        sy2 = foot_y * fy + foot_z * ss * fy - sy1 - sy0
        leg.shadow_outer.span(sx0 + sx1, sy0 + sy1, sx2, sy2)

    def move(self, heading, distance):
        distance *= self.speed
        if self.grab_body:
            vx = self.mouse_x - CENTRE_X - self.x
            vy = ((self.mouse_y - CENTRE_Y + self.z * self.factor_z)
                  / self.factor_y - self.y)
        else:
            vx = distance * cosd(heading)
            vy = distance * sind(heading)
        pull_x, pull_y, turn = self.body_dx, self.body_dy, self.body_rot
        self.body_dx = self.body_dy = self.body_rot = 0.0

        grounded = ((self.jump_counter < 20 or self.jump_counter > 80)
                    and self.spin_counter == 0)
        # Planted feet stay put in the world, so shift them against the body.
        for i, leg in enumerate(self.legs):
            self.move_leg(i,
                          leg.x - (vx if grounded else 0) - pull_x,
                          leg.y - (vy if grounded else 0) - pull_y,
                          vx, vy, heading)
        self.sort_parts()

        self.counter += self.speed
        if self.counter >= self.counter_stop:
            self.counter_stop += 5
            self.active_leg = (self.active_leg + 3) % 8
        self.set_position(self.x + vx + pull_x, self.y + vy + pull_y, turn)

    def sort_parts(self):
        """One bubble-sort pass per frame, as in the original."""
        group = self.group
        for i in range(len(group) - 1):
            if group[i].depth > group[i + 1].depth:
                group[i], group[i + 1] = group[i + 1], group[i]

    # -- interaction ------------------------------------------------------

    def grab(self, down, over_spider=False):
        """Mouse button pressed or released."""
        self.grab_leg = -1
        self.grab_body = False
        if not down:
            self.sort_insects()
            return
        if not over_spider:
            return
        self.grab_frame = self.frame_count
        mx, my = self.local_mouse()
        best = mx ** 2 + ((my + self.z * self.factor_z) / self.factor_y) ** 2
        for i, leg in enumerate(self.legs):
            d = (mx - leg.x) ** 2 + (my / self.factor_y - leg.y) ** 2
            if d < best:
                self.grab_leg, best = i, d
        if self.grab_leg == -1:
            self.grab_body = True

    def add_insect(self, x, y):
        insect = Insect(x, y)
        self.insects.append(insect)
        self.insect_draw_order.append(insect)
        self.sort_insects()

    def add_insect_at_mouse(self):
        self.add_insect(self.mouse_x - CENTRE_X,
                        (self.mouse_y - CENTRE_Y) / self.factor_y)

    def sort_insects(self):
        self.insects.sort(key=lambda b: (self.x - b.x) ** 2 + (self.y - b.y) ** 2)

    def eat(self):
        if self.insects:
            self.insect_draw_order.remove(self.insects.pop(0))
            self.sort_insects()

    def key_down(self, key):
        """``key`` is one of left, right, up, down, space, g or a."""
        if self.control:
            if (not self.jumping and self.jump_counter == 0
                    and self.spin_counter == 0):
                if key == 'g':
                    self.jump_turn = self.key_turn
                    self.spin_counter = 100
                    self.user_speed *= 1.5
                if key == 'space':
                    self.jumping = True
            if key == 'left':
                self.key_turn = -1
            if key == 'right':
                self.key_turn = 1
            if key == 'up':
                self.key_forward = 1
            if key == 'down':
                self.key_forward = -1
        elif key == 'space':
            self.add_insect_at_mouse()
        if key == 'a':
            self.set_body_height(50)

    def key_up(self, key):
        if key in ('left', 'right'):
            self.key_turn = 0
        if key in ('up', 'down'):
            self.key_forward = 0
            if key == 'down':
                self.jump_turn *= -1
        if key == 'space' and self.jumping:
            self.jumping = False
            self.jump_counter = 100
            self.jump_turn = self.key_turn
            self.user_speed *= 3

    # -- main loop --------------------------------------------------------

    def animate(self):
        """Advance the simulation by one frame."""
        self.speed = self.base_speed
        grab_leg = self.grab_leg
        if self.insects and grab_leg == -1:
            target_x, target_y = self.insects[0].x, self.insects[0].y
        else:
            target_x = self.mouse_x - CENTRE_X
            target_y = (self.mouse_y - CENTRE_Y) / self.factor_y
        self.go_x += (target_x - self.go_x) * 0.2
        self.go_y += (target_y - self.go_y) * 0.2
        size = self.body_scale * self.leg_scale
        to_x = self.go_x - self.x - cosd(self.head_dir) * 10 * size
        to_y = self.go_y - self.y - sind(self.head_dir) * 10 * size
        distance = math.hypot(to_x, to_y)
        if self.insects and grab_leg == -1 and self.pause == 0 and distance < 10:
            self.pause = 20

        offset = self.legs[grab_leg].angle if grab_leg > -1 else 0
        wanted = nearest_angle(atan2d(to_y, to_x) - offset, self.dir)
        turn_cost = abs(wanted - self.dir) / 180

        if self.control:
            pace = self.user_speed
        elif grab_leg != -1 or self.pause > 0:
            pace = 0
        elif self.jump_counter > 0:
            pace = -3
        elif self.insects:
            pace = max(2 - 4 * turn_cost, -2)
        else:
            pace = max(2 - max((150 - distance) * 0.04, 0) - 3 * turn_cost, -2)
        wander = 1
        if not self.control and self.jump_counter == 0:
            # Irregular variation in walking speed.
            wander = (math.sin(self.counter * 0.01) * 0.3
                      + math.sin(self.counter * 0.003) * 0.3 + 0.6)
        pace *= wander

        self._update_height(pace, distance)
        self._update_heading()
        self._update_palps(distance)
        self.move(self.dir, pace * self.leg_scale)
        self._steer(wanted, wander)
        self.frame_count += 1

    def _update_height(self, pace, distance):
        self.intro -= 1
        if self.intro > 0:  # drop in from above
            self.z = max(math.sin(self.intro * math.pi / 100) * 1800, 0)
        elif self.grab_body:
            pass
        elif self.spin_counter > 0:
            self.z *= 0.9
            self.spin_counter -= 2
            if self.spin_counter == 0:
                self.dir = self.head_dir
                self.user_speed = 0
        elif self.jump_counter > 0:
            self.z = (math.sin(self.jump_counter * math.pi / 100)
                      * 200 * self.leg_scale)
            self.jump_counter -= 4
            if self.jump_counter < 20:
                self.jump_counter = 0
                self.dir = self.head_dir
                self.user_speed = 0
        elif self.jumping:  # crouch while space is held
            self.z *= 0.9
        else:
            self.bounce_counter += pace
            height = (math.sin(self.counter * 0.3) * pace * 0.5
                      * self.bounce * self.leg_scale
                      + self.body_height * self.leg_scale)
            if distance < 100 and self.insects:
                height *= distance / 100
            self.z += (max(height, 0) - self.z) * 0.1

    def _update_heading(self):
        first = 1 if self.grab_leg in (0, 7) else 0
        a = atan2d(self.legs[7 - first].y, self.legs[7 - first].x)
        b = atan2d(self.legs[first].y, self.legs[first].x)
        between = abs(b - a)
        while abs(between - 360) < abs(between):
            between = abs(between - 360)
        self.head_dir = a + between / 2
        self.light_y = -cosd(self.head_dir) * 5 * self.shadow_scale - 2

    def _update_palps(self, distance):
        if self.pause == 0:
            delta = min(distance - 30, 10) - self.go_m
            self.go_m += delta * (0.1 if delta > 0 else 0.5)
        else:  # chewing
            self.go_m -= 2 * self.leg_thickness
            self.pause -= 1
            if self.pause == 0:
                self.eat()

        size = self.body_scale * self.leg_scale
        hx = cosd(self.head_dir) * size
        hy = sind(self.head_dir) * size
        for palp, side, spread in ((self.palp_a, 1, -self.go_m),
                                   (self.palp_b, -1, self.go_m)):
            palp.x = hx * 15 + side * hy * 15
            palp.y = hy * 15 - side * hx * 15 - self.z * self.factor_z
            angle = self.head_dir + spread
            palp.rotation = atan2d(sind(angle) * self.factor_y, cosd(angle))

    def _steer(self, wanted, wander):
        if self.control and self.grab_leg == -1:
            if self.jump_counter == 0 and self.spin_counter == 0:
                self.user_speed += (self.key_forward * 2 - self.user_speed) * 0.02
                self.dir += self.key_turn * (1 if self.key_forward >= 0 else -1)
            else:
                self.jump_turn += (self.key_turn - self.jump_turn) * 0.03
        elif self.grab_leg > -1:
            if self.frame_count - self.grab_frame > 10 * FPS:
                # Held by a leg for ten seconds: jump free.
                self.jump_turn = 0
                self.jump_counter = 100
                self.grab_leg = -1
            self.dir += 5 if wanted > self.dir else -5
        elif not self.grab_body:
            self.dir += (1.5 if wanted > self.dir else -1.5) * wander
