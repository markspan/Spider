"""Body plan of the spider at size 1 (roughly a large tarantula, in cm).

A spider leg has seven segments.  The short trochanter is merged with the
coxa, leaving six simulated ones: coxa, femur, patella, tibia, metatarsus and
tarsus.
"""
import math
from dataclasses import dataclass

SEGMENT_NAMES = ('coxa', 'femur', 'patella', 'tibia', 'metatarsus', 'tarsus')

#: Height of the body centre above the ground when standing normally.
STAND_HEIGHT = 2.5
#: Height of the hips relative to the body centre.
HIP_DROP = -0.3
#: Height of a planted foot (the radius of the foot pad).
FOOT_RADIUS = 0.2


@dataclass(frozen=True)
class LegSpec:
    """Fixed description of one walking leg.

    Local coordinates have ``x`` forward and ``y`` to the spider's left.
    """

    name: str
    side: int            # +1 left, -1 right
    pair: int            # 0 (front) to 3 (rear)
    hip_x: float
    hip_y: float
    rest_angle: float    # direction of the resting foot from the body centre
    rest_radius: float   # distance of the resting foot from the body centre
    lengths: tuple       # six segment lengths, hip to tip
    group: int           # which alternating tetrapod the leg steps with


# Per leg pair: hip position, resting foot angle (degrees), radius, lengths.
_PAIRS = (
    (1.75, 0.85, 36.0, 9.3, (1.35, 3.35, 1.55, 2.55, 2.35, 1.35)),
    (0.95, 1.15, 69.0, 8.4, (1.25, 3.05, 1.45, 2.25, 2.15, 1.25)),
    (0.10, 1.20, 106.0, 8.1, (1.20, 2.90, 1.35, 2.10, 2.25, 1.20)),
    (-0.70, 0.90, 143.0, 10.0, (1.35, 3.40, 1.50, 2.70, 2.85, 1.35)),
)


def _build_legs():
    legs = []
    for side, letter in ((1, 'L'), (-1, 'R')):
        for pair, (hx, hy, angle, radius, lengths) in enumerate(_PAIRS):
            # Spiders walk with two alternating sets of four legs:
            # L1 R2 L3 R4 and R1 L2 R3 L4.
            group = (pair + (0 if side > 0 else 1)) % 2
            legs.append(LegSpec(f'{letter}{pair + 1}', side, pair, hx, hy * side,
                                math.radians(angle) * side, radius, lengths,
                                group))
    return tuple(legs)


#: The eight legs in the order L1-L4, R1-R4.
LEGS = _build_legs()
