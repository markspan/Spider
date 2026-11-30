"""Analytic inverse kinematics for a six-segment spider leg.

The coxa swings horizontally; the remaining five segments lie in the vertical
plane through the end of the coxa and the foot.  Within that plane:

1. the tarsus and metatarsus approach the foot at preferred angles, which
   flatten out smoothly as the leg stretches;
2. femur and patella + tibia are solved as a two-bone chain with the knee up;
3. the patella and tibia are unfolded from their combined chord with a fixed
   bend, which gives the characteristic spider "knee".

The solution is closed form, so it is continuous, cheap and never iterates.
"""
import math
from dataclasses import dataclass

from .vec import Vec3, clamp, heading_vector, lerp, smoothstep, wrap_angle

PATELLA_BEND = math.radians(34.0)
TARSUS_ANGLE = math.radians(-24.0)
METATARSUS_ANGLE = math.radians(-62.0)
COXA_SWING_LIMIT = math.radians(38.0)
COXA_RISE = 0.12


@dataclass(frozen=True)
class LegSolution:
    """Joint positions from hip to foot tip, and whether the goal was met."""

    joints: tuple        # seven Vec3
    reached: bool

    @property
    def foot(self):
        """Position of the foot tip."""
        return self.joints[-1]


def combined_length(patella, tibia):
    """Chord spanned by the patella and tibia at their fixed bend."""
    return math.sqrt(patella ** 2 + tibia ** 2
                     + 2 * patella * tibia * math.cos(PATELLA_BEND))


def solve_leg(hip, goal, lengths, rest_azimuth):
    """Pose a leg from ``hip`` so that its tip is as close to ``goal`` as it can.

    ``rest_azimuth`` is the world direction in which the coxa points when
    relaxed.  Segment lengths are preserved exactly; if ``goal`` cannot be
    reached the returned foot differs from it and ``reached`` is false.
    """
    coxa, femur, patella, tibia, metatarsus, tarsus = lengths
    offset = goal - hip
    wanted = (math.atan2(offset.y, offset.x)
              if offset.flat().length() > 1e-6 else rest_azimuth)
    swing = clamp(wrap_angle(wanted - rest_azimuth),
                  -COXA_SWING_LIMIT, COXA_SWING_LIMIT)
    coxa_dir = Vec3(*heading_vector(rest_azimuth + swing)[:2], COXA_RISE)
    root = hip + coxa_dir.normalised() * coxa

    # Express the goal in the vertical plane: r along the ground, h up.
    to_goal = goal - root
    reach_r = to_goal.flat().length()
    reach_h = to_goal.z
    forward = to_goal.flat().normalised(fallback=coxa_dir.flat().normalised())

    chord = combined_length(patella, tibia)
    total = femur + chord + metatarsus + tarsus
    distance = math.hypot(reach_r, reach_h)
    stretch = smoothstep(0.68, 0.97, distance / total)
    line = math.atan2(reach_h, reach_r)
    tarsus_angle = lerp(TARSUS_ANGLE, line, stretch)
    meta_angle = lerp(METATARSUS_ANGLE, line, stretch)

    # Work back from the goal to where the tibia has to end.
    end_r = (reach_r - tarsus * math.cos(tarsus_angle)
             - metatarsus * math.cos(meta_angle))
    end_h = (reach_h - tarsus * math.sin(tarsus_angle)
             - metatarsus * math.sin(meta_angle))

    # Two-bone solve (femur, chord) with the knee on top.
    span = math.hypot(end_r, end_h)
    usable = clamp(span, abs(femur - chord) + 1e-3, femur + chord - 1e-3)
    base = math.atan2(end_h, end_r)
    cos_hip = (femur ** 2 + usable ** 2 - chord ** 2) / (2 * femur * usable)
    femur_angle = base + math.acos(clamp(cos_hip, -1.0, 1.0))
    knee = (femur * math.cos(femur_angle), femur * math.sin(femur_angle))
    target = (usable * math.cos(base), usable * math.sin(base))
    chord_angle = math.atan2(target[1] - knee[1], target[0] - knee[0])

    bend = math.asin(tibia * math.sin(PATELLA_BEND) / chord)
    patella_angle = chord_angle + bend
    mid = (knee[0] + patella * math.cos(patella_angle),
           knee[1] + patella * math.sin(patella_angle))
    tibia_end = (knee[0] + chord * math.cos(chord_angle),
                 knee[1] + chord * math.sin(chord_angle))
    ankle = (tibia_end[0] + metatarsus * math.cos(meta_angle),
             tibia_end[1] + metatarsus * math.sin(meta_angle))
    tip = (ankle[0] + tarsus * math.cos(tarsus_angle),
           ankle[1] + tarsus * math.sin(tarsus_angle))

    def lift(point):
        return root + forward * point[0] + Vec3(0.0, 0.0, point[1])

    joints = (hip, root, lift(knee), lift(mid), lift(tibia_end), lift(ankle),
              lift(tip))
    return LegSolution(joints, (joints[-1] - goal).length() < 0.05)
