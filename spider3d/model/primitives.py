"""Instance records for GPU instancing.

Every instance is sixteen floats (four ``vec4`` shader attributes):

Tube (a tapered capsule)::

    p0.xyz r0 | p1.xyz r1 | up.xyz material | band_from band_to fur seed

Blob (``ball``, ``abdomen``, ``carapace``, ``rock`` and ``wing`` meshes,
placed by three scaled axes)::

    centre.xyz material | X.xyz fur | Y.xyz seed | Z.xyz spare

``fur`` is the hair length in world units (0 for bald).  Within a tube, the
fraction of its length between ``band_from`` and ``band_to`` takes the
material's accent colour.
"""
import numpy as np

BLOB_KINDS = ('ball', 'abdomen', 'carapace', 'rock', 'wing')
KINDS = ('tube',) + BLOB_KINDS
#: Column holding the fur length, per primitive family.
TUBE_FUR_COLUMN = 14
BLOB_FUR_COLUMN = 7


class Batch:
    """Collects instances of each primitive kind."""

    def __init__(self):
        """Start empty."""
        self._items = {kind: [] for kind in KINDS}

    def tube(self, p0, r0, p1, r1, material, up=(0.0, 0.0, 1.0), fur=0.0,
             band=(2.0, 2.0), seed=0.0):
        """Add a tapered capsule from ``p0`` to ``p1``."""
        self._items['tube'].append((
            p0[0], p0[1], p0[2], r0, p1[0], p1[1], p1[2], r1,
            up[0], up[1], up[2], material, band[0], band[1], fur, seed))

    def blob(self, kind, centre, x_axis, y_axis, z_axis, material, fur=0.0,
             seed=0.0):
        """Add a mesh of ``kind`` spanned by three axes (their lengths scale it)."""
        self._items[kind].append((
            centre[0], centre[1], centre[2], material,
            x_axis[0], x_axis[1], x_axis[2], fur,
            y_axis[0], y_axis[1], y_axis[2], seed,
            z_axis[0], z_axis[1], z_axis[2], 0.0))

    def sphere(self, centre, radius, material, fur=0.0, seed=0.0):
        """Add a plain sphere."""
        self.blob('ball', centre, (radius, 0, 0), (0, radius, 0),
                  (0, 0, radius), material, fur, seed)

    def arrays(self):
        """``{kind: (n, 16) float32 array}`` for every kind."""
        return {kind: np.asarray(items, np.float32).reshape(-1, 16)
                for kind, items in self._items.items()}


def furry(kind, array):
    """The rows of an instance array that carry hair."""
    column = TUBE_FUR_COLUMN if kind == 'tube' else BLOB_FUR_COLUMN
    return array[array[:, column] > 0.0]
