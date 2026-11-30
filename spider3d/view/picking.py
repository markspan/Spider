"""Which part of the spider is under the mouse?"""
from ..sim.vec import Vec3

LEG_RADIUS = 0.85      # generous, so thin legs are easy to grab
BODY_RADIUS = 2.1


def ray_segment_distance(origin, direction, start, end):
    """Shortest distance between a ray (unit ``direction``) and a segment."""
    origin, direction = Vec3(*origin), Vec3(*direction)
    segment = end - start
    offset = origin - start
    b = direction.dot(segment)
    c = segment.dot(segment)
    d = direction.dot(offset)
    e = segment.dot(offset)
    denominator = c - b * b
    t = 0.0 if c < 1e-12 else (
        (e - b * d) / denominator if denominator > 1e-9 else e / c)
    t = min(max(t, 0.0), 1.0)
    nearest = start + segment * t
    along = max(direction.dot(nearest - origin), 0.0)
    return (origin + direction * along - nearest).length()


def pick(origin, direction, pose, body_scale=1.0):
    """Return ``('body', None)``, ``('leg', index)`` or ``None``.

    The candidate with the smallest miss distance relative to its pick radius
    wins.
    """
    best, result = 1.0, None
    scale = pose.size * body_scale
    for centre, radius in ((pose.thorax.origin, BODY_RADIUS),
                           (pose.abdomen.origin, BODY_RADIUS * 1.1)):
        miss = ray_segment_distance(origin, direction, centre, centre)
        score = miss / (radius * scale)
        if score < best:
            best, result = score, ('body', None)
    for index, joints in enumerate(pose.legs):
        # The first two segments hide under the body and are not grabbable.
        for k in range(2, len(joints) - 1):
            miss = ray_segment_distance(origin, direction, joints[k],
                                        joints[k + 1])
            score = miss / (LEG_RADIUS * pose.size)
            if score < best:
                best, result = score, ('leg', index)
    return result
