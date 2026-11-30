"""Procedural unit meshes and hair fields (pure NumPy, no OpenGL).

Surface meshes are drawn once per instance and shaped by the vertex shaders.
Hair meshes live in the same unit space, so a hair stays glued to its surface
however the instance is stretched.  Hairs are stored in random order, so
drawing only the first part of a hair mesh thins the coat evenly.
"""
import numpy as np

#: Vertices of one hair as (position along the hair, ribbon side).
_HAIR_VERTICES = np.array(((0.0, -1), (0.0, 1), (0.5, -1), (0.5, 1), (1.0, 0)),
                          np.float32)
_HAIR_INDICES = np.array((0, 1, 2, 1, 3, 2, 2, 3, 4), np.uint32)
INDICES_PER_HAIR = len(_HAIR_INDICES)
#: Tube hair roots extend this far past each end, onto the rounded caps.
CAP_RANGE = 0.13


def grid_indices(rows, columns):
    """Triangle indices for a ``rows`` x ``columns`` vertex grid."""
    row, col = np.mgrid[0:rows - 1, 0:columns - 1]
    a = (row * columns + col).ravel()
    b, c, d = a + 1, a + columns, a + columns + 1
    return np.stack((a, c, b, b, c, d), 1).astype(np.uint32).ravel()


def capsule(around=18, cap=4, along=8):
    """Unit capsule as ``(t, sin phi, cos phi cos a, cos phi sin a)`` vertices.

    ``t`` runs along the axis; ``phi`` rounds off the two ends.
    """
    start = np.linspace(-np.pi / 2, 0.0, cap + 1)
    end = np.linspace(0.0, np.pi / 2, cap + 1)
    t = np.concatenate((np.zeros(cap), np.linspace(0, 1, along), np.ones(cap)))
    phi = np.concatenate((start[:-1], np.zeros(along), end[1:]))
    angle = np.linspace(0.0, 2 * np.pi, around + 1)
    rows = [np.stack((np.full_like(angle, ti), np.full_like(angle, np.sin(p)),
                      np.cos(p) * np.cos(angle), np.cos(p) * np.sin(angle)), 1)
            for ti, p in zip(t, phi)]
    vertices = np.concatenate(rows).astype(np.float32)
    return vertices, grid_indices(len(t), len(angle))


def icosphere(level):
    """Unit sphere from a subdivided icosahedron: ``(points, indices)``."""
    golden = (1 + 5 ** 0.5) / 2
    points = [np.array(p, float) for p in (
        (-1, golden, 0), (1, golden, 0), (-1, -golden, 0), (1, -golden, 0),
        (0, -1, golden), (0, 1, golden), (0, -1, -golden), (0, 1, -golden),
        (golden, 0, -1), (golden, 0, 1), (-golden, 0, -1), (-golden, 0, 1))]
    points = [p / np.linalg.norm(p) for p in points]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
             (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
             (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
             (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(level):
        middles = {}

        def middle(i, j):
            key = (min(i, j), max(i, j))
            if key not in middles:
                p = points[i] + points[j]
                points.append(p / np.linalg.norm(p))
                middles[key] = len(points) - 1
            return middles[key]

        finer = []
        for a, b, c in faces:
            ab, bc, ca = middle(a, b), middle(b, c), middle(c, a)
            finer += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = finer
    return np.array(points), np.array(faces, np.uint32).ravel()


def _smooth(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def value_noise(points, seed=0):
    """Smooth 3D value noise in ``[-1, 1]`` for an ``(n, 3)`` array."""
    cell = np.floor(points).astype(np.int64)
    local = points - cell
    local = local * local * (3 - 2 * local)
    result = 0.0
    for corner in range(8):
        offset = np.array(((corner >> 0) & 1, (corner >> 1) & 1, (corner >> 2) & 1))
        c = cell + offset
        h = (c[:, 0] * 374761393 + c[:, 1] * 668265263
             + c[:, 2] * 2147483647 + seed * 1442695041) & 0x7FFFFFFF
        h = ((h ^ (h >> 13)) * 1274126177) & 0x7FFFFFFF
        value = (h % 100003) / 50001.0 - 1.0
        weight = np.prod(np.where(offset, local, 1 - local), axis=1)
        result = result + value * weight
    return result


def _deform_ball(p):
    return p


def _deform_abdomen(p):
    """Egg shape: narrower at the front, a little flat underneath."""
    q = p.copy()
    q[:, 1] *= 1 - 0.15 * p[:, 0]
    q[:, 2] *= (1 - 0.1 * p[:, 0]) * np.where(p[:, 2] < 0, 0.86, 1.0)
    return q


def _deform_carapace(p):
    """Flat below, tapering to a raised head, with the central fovea."""
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    q = p.copy()
    q[:, 1] = y * (1 - 0.24 * _smooth(0.1, 1.0, x))
    lifted = z * (1 + 0.2 * _smooth(-0.1, 0.75, x)
                  - 0.3 * _smooth(0.15, 1.0, -x))
    fovea = 0.16 * np.exp(-(((x + 0.12) / 0.13) ** 2 + (y / 0.2) ** 2))
    q[:, 2] = np.where(z > 0, lifted - fovea * (z > 0.3), z * 0.46)
    return q


def _deform_rock(p):
    lumps = 0.3 * value_noise(p * 1.6, 3) + 0.14 * value_noise(p * 3.7, 11)
    return p * (1 + lumps)[:, None]


DEFORMS = {'ball': _deform_ball, 'abdomen': _deform_abdomen,
           'carapace': _deform_carapace, 'rock': _deform_rock}


def shape_points(kind, directions):
    """Points and outward normals of a blob shape along unit ``directions``."""
    deform = DEFORMS[kind]
    helper = np.where(np.abs(directions[:, 2:3]) < 0.9,
                      np.array((0.0, 0.0, 1.0)), np.array((1.0, 0.0, 0.0)))
    t1 = np.cross(helper, directions)
    t1 /= np.linalg.norm(t1, axis=1, keepdims=True)
    t2 = np.cross(directions, t1)

    def at(d):
        return deform(d / np.linalg.norm(d, axis=1, keepdims=True))

    step = 0.02
    normals = np.cross(at(directions + t1 * step) - at(directions - t1 * step),
                       at(directions + t2 * step) - at(directions - t2 * step))
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    return at(directions), normals


def blob(kind, level):
    """``(position, normal)`` vertices and indices of a deformed sphere."""
    directions, indices = icosphere(level)
    points, normals = shape_points(kind, directions)
    return np.hstack((points, normals)).astype(np.float32), indices


def wing(along=24, across=9):
    """A flat leaf-shaped wing from ``x = 0`` (root) to ``x = 1`` (tip)."""
    u = np.linspace(0.0, 1.0, along)
    v = np.linspace(-1.0, 1.0, across)
    width = np.sin(np.pi * np.clip(u ** 0.75, 0, 1)) ** 0.62 * (0.55 + 0.45 * u)
    uu = np.repeat(u, across)
    yy = np.outer(width, v).ravel()
    zz = 0.05 * np.sin(np.pi * uu)
    zero = np.zeros_like(uu)
    vertices = np.stack((uu, yy, zz, zero, zero, zero + 1), 1)
    return vertices.astype(np.float32), grid_indices(along, across)


def _expand_hairs(per_hair):
    """Repeat per-hair data for each hair vertex and append ``(k, side)``."""
    count = len(per_hair)
    repeated = np.repeat(per_hair, len(_HAIR_VERTICES), axis=0)
    shape = np.tile(_HAIR_VERTICES, (count, 1))
    indices = (_HAIR_INDICES[None, :]
               + np.arange(count, dtype=np.uint32)[:, None]
               * len(_HAIR_VERTICES)).ravel()
    return np.hstack((repeated, shape)).astype(np.float32), indices.astype(np.uint32)


def _hair_traits(count, rng):
    """Length, random number and guard-hair flag for each hair."""
    guard = (rng.random(count) < 0.07).astype(float)
    length = np.where(guard > 0, rng.uniform(1.45, 2.1, count),
                      rng.uniform(0.5, 1.0, count))
    return np.stack((length, rng.random(count), guard), 1)


def tube_hairs(count, seed=1):
    """Hairs on the unit capsule.

    Vertex layout: ``t, cos a, sin a | length, random, guard | k, side``.
    """
    rng = np.random.default_rng(seed)
    # Golden-angle spiral: even coverage without visible rows.
    index = rng.permutation(count)
    t = ((index + rng.random(count)) / count * (1 + 2 * CAP_RANGE)
         - CAP_RANGE)
    angle = index * np.pi * (3 - 5 ** 0.5) + rng.uniform(-0.3, 0.3, count)
    roots = np.stack((t, np.cos(angle), np.sin(angle)), 1)
    return _expand_hairs(np.hstack((roots, _hair_traits(count, rng))))


def blob_hairs(kind, count, seed=2):
    """Hairs on a blob shape.

    Vertex layout: ``root xyz | normal xyz | length, random, guard | k, side``.
    """
    rng = np.random.default_rng(seed)
    index = rng.permutation(count)
    z = 1 - 2 * (index + 0.5) / count
    radius = np.sqrt(1 - z * z)
    angle = index * np.pi * (3 - 5 ** 0.5)
    directions = np.stack((radius * np.cos(angle), radius * np.sin(angle), z), 1)
    directions += rng.normal(0, 0.6 / count ** 0.5, directions.shape)
    directions /= np.linalg.norm(directions, axis=1, keepdims=True)
    points, normals = shape_points(kind, directions)
    return _expand_hairs(np.hstack((points, normals, _hair_traits(count, rng))))
