"""Material table: colours and surface behaviour, uploaded as uniform arrays."""
from enum import IntEnum

import numpy as np


class Mat(IntEnum):
    """Material indices used in instance records."""

    CARAPACE = 0
    ABDOMEN = 1
    LEG = 2
    KNEE = 3
    FANG = 4
    EYE = 5
    FOOT = 6
    CHELICERA = 7
    BEETLE = 8
    CHITIN = 9
    FLY = 10
    FLY_EYE = 11
    MOTH = 12
    PEBBLE = 13
    TWIG = 14
    FLY_WING = 15
    MOTH_WING = 16
    GRASS = 17


class Pattern(IntEnum):
    """Procedural surface patterns implemented in ``surface.frag``."""

    MOTTLED = 0
    BANDED = 1
    ABDOMEN = 2
    CARAPACE = 3
    IRIDESCENT = 4
    FACETS = 5
    STONE = 6
    WING = 7


MATERIAL_SLOTS = 24


def _rgb(code):
    """``'rrggbb'`` to linear-light floats."""
    return tuple((int(code[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4))


# Per colour scheme: carapace, carapace rim, abdomen, abdomen guard hair,
# leg, leg band, hair on legs, hair tips.
_SCHEMES = {
    'redknee': ('1c1411', 'a87a54', '14100f', 'a6532c', '171110', 'c44e17',
                '2a1d17', 'a58a74'),
    'black': ('0f0e10', '3a3438', '0c0b0d', '4a3b36', '0e0d0f', '262126',
              '17141a', '6a5d66'),
    'cobalt': ('152349', '5878a8', '1a1d2c', '6a6f86', '0e1f58', '2a55b8',
               '12286e', '7f9ce0'),
    'golden': ('4a3018', 'e0b45e', '24180f', 'c98a35', '2c1d10', 'e6a62e',
               '4a3018', 'e3c58a'),
}


def table(species):
    """Four ``(MATERIAL_SLOTS, 4)`` float32 arrays for the shaders.

    * base:   skin rgb, roughness
    * accent: accent rgb, pattern id
    * hair:   hair rgb, specular strength
    * tip:    hair tip rgb, opacity (wings) or iridescence
    """
    (cara, rim, abdo, guard, leg, band, hair, tip) = _SCHEMES[species]
    rows = {
        # material: base, rough, accent, pattern, hair, spec, tip, extra
        Mat.CARAPACE: (cara, .62, rim, Pattern.CARAPACE, cara, .3, rim, 0),
        Mat.ABDOMEN: (abdo, .75, guard, Pattern.ABDOMEN, abdo, .25, guard, 0),
        Mat.LEG: (leg, .6, band, Pattern.BANDED, hair, .3, tip, 0),
        Mat.KNEE: (leg, .6, band, Pattern.BANDED, hair, .3, tip, 0),
        Mat.FANG: ('0b0807', .16, '3a1208', Pattern.MOTTLED, cara, .9, cara, 0),
        Mat.EYE: ('050506', .06, '050506', Pattern.MOTTLED, cara, 1.0, cara, 0),
        Mat.FOOT: (leg, .8, leg, Pattern.MOTTLED, hair, .2, '5a4a44', 0),
        Mat.CHELICERA: (cara, .45, '7a2a16', Pattern.MOTTLED, cara, .3,
                        '9a5538', 0),
        Mat.BEETLE: ('0c2a22', .17, '1a6a55', Pattern.IRIDESCENT, '101010', .9,
                     '101010', .9),
        Mat.CHITIN: ('0e0c0b', .34, '1c1713', Pattern.MOTTLED, '201a16', .6,
                     '4a4038', 0),
        Mat.FLY: ('26282b', .42, '47494c', Pattern.MOTTLED, '202022', .4,
                  '77787c', 0),
        Mat.FLY_EYE: ('5a100c', .22, 'a42a18', Pattern.FACETS, '000000', .8,
                      '000000', 0),
        Mat.MOTH: ('4a3a2a', .85, '8a785c', Pattern.MOTTLED, '55442f', .2,
                   'a8987a', 0),
        Mat.PEBBLE: ('46382b', .92, '1c1612', Pattern.STONE, '000000', .08,
                     '000000', 0),
        Mat.TWIG: ('4c3624', .88, '24180f', Pattern.STONE, '000000', .15,
                   '000000', 0),
        Mat.FLY_WING: ('9aa8b8', .12, '30363e', Pattern.WING, '000000', .9,
                       '000000', .34),
        Mat.MOTH_WING: ('5e4a34', .85, '1e140d', Pattern.WING, '000000', .2,
                        '000000', .97),
        Mat.GRASS: ('8f7848', .85, '55421f', Pattern.STONE, '000000', .2,
                    '000000', 0),
    }
    base, accent, hair_a, tip_a = (np.zeros((MATERIAL_SLOTS, 4), np.float32)
                                   for _ in range(4))
    for material, row in rows.items():
        colour, rough, accent_colour, pattern, hair_colour, spec, tip_colour, extra = row
        base[material] = (*_rgb(colour), rough)
        accent[material] = (*_rgb(accent_colour), float(pattern))
        hair_a[material] = (*_rgb(hair_colour), spec)
        tip_a[material] = (*_rgb(tip_colour), extra)
    return base, accent, hair_a, tip_a
