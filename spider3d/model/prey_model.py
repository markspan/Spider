"""Builds the insects from :class:`~spider3d.sim.pose.PreyPose` snapshots."""
import math

from .materials import Mat

#: Overall magnification of the insects, so they stay easy to see.
PREY_SIZE = 1.25


def build(batch, pose):
    """Append one insect to ``batch``."""
    {'fly': _fly, 'beetle': _beetle, 'moth': _moth}[pose.kind](
        batch, pose, pose.scale * PREY_SIZE)


def _part(batch, pose, s, centre, radii, material, fur=0.0, kind='ball'):
    """An ellipsoid given in the insect's local coordinates."""
    f = pose.frame
    batch.blob(kind, f.point(*(c * s for c in centre)),
               f.forward * (radii[0] * s), f.left * (radii[1] * s),
               f.up * (radii[2] * s), material, fur * s, pose.seed % 17)


def _line(batch, pose, s, points, radii, material):
    """Tubes through local points."""
    world = [pose.frame.point(*(c * s for c in p)) for p in points]
    for k in range(len(world) - 1):
        batch.tube(world[k], radii[k] * s, world[k + 1], radii[k + 1] * s,
                   material)


def _six_legs(batch, pose, s, spread, thickness):
    """Insect legs moving in an alternating tripod."""
    for row, along in enumerate((0.38, 0.05, -0.28)):
        for side in (-1, 1):
            tripod = (row + (side > 0)) % 2
            swing = math.sin(pose.gait_phase + math.pi * tripod)
            lift = max(math.cos(pose.gait_phase + math.pi * tripod), 0.0)
            reach = (1 - row) * 0.38 + swing * 0.16
            ground = -pose.frame.origin.z / max(s, 1e-3) + 0.05
            _line(batch, pose, s,
                  ((along, side * 0.18, -0.12),
                   (along + reach * 0.5, side * spread * 0.62, 0.06),
                   (along + reach, side * spread * 0.86,
                    ground * 0.55 + lift * 0.1),
                   (along + reach * 1.2, side * spread, ground + lift * 0.18)),
                  (thickness, thickness * 0.75, thickness * 0.55,
                   thickness * 0.3), Mat.CHITIN)


def _wing(batch, pose, s, root, direction, width, material):
    """A flat wing: ``direction`` and ``width`` are local vectors."""
    f = pose.frame
    batch.blob('wing', f.point(*(c * s for c in root)),
               f.direction(*(c * s for c in direction)),
               f.direction(*(c * s for c in width)), f.up * s, material,
               0.0, pose.seed % 13)


def _fly(batch, pose, s):
    _part(batch, pose, s, (-0.46, 0, 0.0), (0.56, 0.39, 0.34), Mat.FLY, 0.09)
    _part(batch, pose, s, (0.14, 0, 0.07), (0.36, 0.33, 0.31), Mat.FLY, 0.1)
    _part(batch, pose, s, (0.56, 0, 0.05), (0.21, 0.28, 0.22), Mat.CHITIN)
    for side in (-1, 1):
        _part(batch, pose, s, (0.63, side * 0.19, 0.09), (0.15, 0.15, 0.16),
              Mat.FLY_EYE)
        flap = math.sin(pose.clock * 95.0) * pose.wing
        open_angle = 0.28 + 0.9 * pose.wing
        _wing(batch, pose, s, (0.1, side * 0.2, 0.36),
              (-math.cos(open_angle) * 1.25, side * math.sin(open_angle) * 1.25,
               0.12 + flap * 0.65),
              (0.05, side * 0.46, flap * 0.1), Mat.FLY_WING)
    _six_legs(batch, pose, s, 0.9, 0.055)


def _beetle(batch, pose, s):
    _part(batch, pose, s, (-0.32, 0, 0.02), (0.72, 0.52, 0.38), Mat.BEETLE)
    _part(batch, pose, s, (0.46, 0, 0.0), (0.3, 0.38, 0.25), Mat.BEETLE)
    _part(batch, pose, s, (0.82, 0, -0.04), (0.19, 0.22, 0.16), Mat.CHITIN)
    _line(batch, pose, s, ((0.55, 0, 0.19), (-1.0, 0, 0.3)), (0.015, 0.012),
          Mat.CHITIN)
    for side in (-1, 1):
        sway = math.sin(pose.clock * 5.0 + side) * 0.14
        _line(batch, pose, s,
              ((0.9, side * 0.12, 0.02), (1.28, side * (0.42 + sway), 0.2),
               (1.62, side * (0.6 + sway), 0.04)), (0.035, 0.028, 0.045),
              Mat.CHITIN)
    _six_legs(batch, pose, s, 0.92, 0.075)


def _moth(batch, pose, s):
    _part(batch, pose, s, (-0.38, 0, 0.0), (0.62, 0.24, 0.23), Mat.MOTH, 0.18)
    _part(batch, pose, s, (0.22, 0, 0.05), (0.32, 0.27, 0.26), Mat.MOTH, 0.24)
    _part(batch, pose, s, (0.55, 0, 0.05), (0.18, 0.2, 0.17), Mat.MOTH, 0.12)
    for side in (-1, 1):
        _part(batch, pose, s, (0.62, side * 0.15, 0.08), (0.09, 0.09, 0.09),
              Mat.EYE)
        _line(batch, pose, s,
              ((0.65, side * 0.08, 0.18), (1.05, side * 0.38, 0.42),
               (1.34, side * 0.62, 0.34)), (0.025, 0.04, 0.015), Mat.TWIG)
        flap = math.sin(pose.clock * 42.0) * pose.wing
        for root, angle, length, width, height in (
                (0.3, 0.72 + 0.6 * pose.wing, 1.55, 0.95, 0.30),
                (-0.05, 0.36 + 0.5 * pose.wing, 1.25, 0.85, 0.24)):
            _wing(batch, pose, s, (root, side * 0.16, height),
                  (-math.cos(angle) * length, side * math.sin(angle) * length,
                   -0.12 + flap * 0.85),
                  (math.sin(angle) * width * 0.9,
                   side * math.cos(angle) * width * 0.9, 0.0), Mat.MOTH_WING)
    _six_legs(batch, pose, s, 0.75, 0.04)
