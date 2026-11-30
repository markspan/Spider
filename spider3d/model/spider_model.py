"""Builds the tarantula's primitives from a :class:`~spider3d.sim.pose.SpiderPose`.

Dimensions here are for size 1; the pose already includes the size in joint
positions, and radii are scaled to match.
"""
from ..sim.vec import Vec3, lerp
from .materials import Mat

# Per leg segment: radius at start and end, accent band, material, hair length.
_LEG_STYLE = (
    ((0.56, 0.50), (2.0, 2.0), Mat.LEG, 0.36),        # coxa
    ((0.46, 0.42), (0.93, 1.1), Mat.LEG, 0.46),       # femur
    ((0.46, 0.41), (-0.3, 0.93), Mat.KNEE, 0.44),     # patella
    ((0.40, 0.34), (0.72, 1.1), Mat.LEG, 0.50),       # tibia
    ((0.33, 0.24), (0.80, 0.97), Mat.LEG, 0.42),      # metatarsus
    ((0.27, 0.21), (2.0, 2.0), Mat.FOOT, 0.22),       # tarsus
)
_PALP_STYLE = (
    ((0.42, 0.37), (2.0, 2.0), Mat.LEG, 0.34),
    ((0.35, 0.32), (0.8, 1.1), Mat.LEG, 0.36),
    ((0.33, 0.29), (0.0, 0.75), Mat.KNEE, 0.34),
    ((0.28, 0.22), (0.7, 0.95), Mat.FOOT, 0.24),
)
# Eight eyes on the tubercle: forward, sideways, up, radius.
_EYES = ((2.17, 0.12, 1.02, 0.115), (2.10, 0.34, 0.93, 0.095),
         (1.93, 0.20, 1.10, 0.075), (1.90, 0.43, 0.97, 0.085))


def build(batch, pose, settings):
    """Append the whole spider to ``batch``."""
    scale = pose.size * settings.body_scale
    thick = pose.size * settings.leg_thickness
    hair = pose.size * settings.hairiness
    _body(batch, pose, scale, hair)
    _mouth_parts(batch, pose, scale, hair)
    for index, joints in enumerate(pose.legs):
        _limb(batch, joints, _LEG_STYLE, thick, hair, seed=index * 7.3)
        _foot(batch, joints, thick, hair, index)
    for index, joints in enumerate(pose.palps):
        _limb(batch, joints, _PALP_STYLE, thick * (scale / pose.size), hair,
              seed=61.0 + index)
        batch.sphere(joints[-1], 0.25 * thick, Mat.FOOT, 0.2 * hair, index)


def _limb(batch, joints, styles, thick, hair, seed):
    """Tubes for a chain of joints lying (mostly) in one vertical plane."""
    chord = joints[-1] - joints[1]
    # The normal of the leg plane is a stable reference for the hair layout.
    side = chord.cross(Vec3(0.0, 0.0, 1.0)).normalised((0.0, 1.0, 0.0))
    for k, (radii, band, material, fur) in enumerate(styles):
        batch.tube(joints[k], radii[0] * thick, joints[k + 1], radii[1] * thick,
                   material, up=side, fur=fur * hair, band=band, seed=seed + k)


def _foot(batch, joints, thick, hair, index):
    """Foot pad and two small claws."""
    tip, ankle = joints[-1], joints[-2]
    along = (tip - ankle).normalised()
    side = along.cross(Vec3(0.0, 0.0, 1.0)).normalised((0.0, 1.0, 0.0))
    batch.sphere(tip, 0.23 * thick, Mat.FOOT, 0.16 * hair, index)
    for sign in (-1.0, 1.0):
        start = tip + along * (0.16 * thick) + side * (sign * 0.09 * thick)
        end = start + along * (0.24 * thick) - Vec3(0.0, 0.0, 0.13 * thick)
        batch.tube(start, 0.06 * thick, end, 0.012 * thick, Mat.FANG)


def _body(batch, pose, scale, hair):
    """Carapace, eyes, pedicel, abdomen and spinnerets."""
    t, a = pose.thorax, pose.abdomen

    def axes(frame, x, y, z):
        return frame.forward * (x * scale), frame.left * (y * scale), \
            frame.up * (z * scale)

    batch.blob('carapace', t.point(0.25 * scale, 0.0, 0.12 * scale),
               *axes(t, 2.2, 1.72, 1.05), Mat.CARAPACE, 0.3 * hair, 1.0)
    batch.blob('ball', t.point(1.9 * scale, 0.0, 0.76 * scale),
               *axes(t, 0.46, 0.62, 0.34), Mat.FOOT, 0.12 * hair, 2.0)
    for x, y, z, radius in _EYES:
        for sign in (-1, 1):
            batch.sphere(t.point(x * scale, sign * y * scale, z * scale),
                         radius * scale, Mat.EYE)
    batch.sphere(t.point(-1.5 * scale, 0.0, 0.05 * scale), 0.62 * scale,
                 Mat.FOOT, 0.3 * hair, 3.0)

    swell = pose.breath
    batch.blob('abdomen', a.origin,
               *axes(a, 2.75 * (1 + 0.012 * swell), 2.12 * (1 + 0.022 * swell),
                     1.82 * (1 + 0.028 * swell)),
               Mat.ABDOMEN, 0.6 * hair, 4.0)
    for sign in (-1, 1):
        root = a.point(-2.5 * scale, sign * 0.3 * scale, -0.42 * scale)
        mid = a.point(-3.05 * scale, sign * 0.48 * scale, -0.5 * scale)
        end = a.point(-3.5 * scale, sign * 0.55 * scale, -0.38 * scale)
        batch.tube(root, 0.24 * scale, mid, 0.17 * scale, Mat.ABDOMEN,
                   up=a.left, fur=0.25 * hair, seed=20.0 + sign)
        batch.tube(mid, 0.17 * scale, end, 0.06 * scale, Mat.ABDOMEN,
                   up=a.left, fur=0.2 * hair, seed=22.0 + sign)


def _mouth_parts(batch, pose, scale, hair):
    """The two chelicerae and their fangs."""
    t = pose.thorax
    opening = pose.fang_open
    for sign in (-1, 1):
        centre = t.point(2.42 * scale, sign * 0.47 * scale,
                         (-0.12 + 0.12 * opening) * scale)
        forward = t.direction(0.92, 0.0, -0.4).normalised()
        up = forward.cross(t.left).normalised()
        if up.dot(t.up) < 0:
            up = -up
        batch.blob('ball', centre, forward * (0.88 * scale),
                   t.left * (0.47 * scale), up * (0.55 * scale),
                   Mat.CHELICERA, 0.3 * hair, 5.0 + sign)
        root = t.point(3.0 * scale, sign * 0.45 * scale,
                       (-0.42 + 0.2 * opening) * scale)
        bend = t.point((3.22 + 0.35 * opening) * scale,
                       sign * (0.42 + 0.22 * opening) * scale,
                       (-0.95 + 0.3 * opening) * scale)
        point = lerp(
            t.point(2.86 * scale, sign * 0.22 * scale, -1.34 * scale),
            t.point(3.75 * scale, sign * 0.55 * scale, -1.02 * scale), opening)
        batch.tube(root, 0.22 * scale, bend, 0.13 * scale, Mat.FANG)
        batch.tube(bend, 0.13 * scale, point, 0.015 * scale, Mat.FANG)
