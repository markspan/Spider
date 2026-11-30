"""Perspective camera, light direction and the matrices for both.

Matrices are 4 x 4 NumPy arrays using column vectors (``clip = P @ V @ p``).
Normalised device coordinates run from -1 to 1 with ``y`` upwards.
"""
import math

import numpy as np

from ..sim.vec import Vec3

FIELD_OF_VIEW = math.radians(24.0)
#: Half of the ground area that is visible at zoom 1.
HALF_WIDTH, HALF_HEIGHT = 27.0, 16.5


def look_at(eye, target, up):
    """View matrix for a camera at ``eye`` looking at ``target``."""
    eye = np.asarray(eye, float)
    forward = np.asarray(target, float) - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, up)
    right /= np.linalg.norm(right)
    true_up = np.cross(right, forward)
    view = np.identity(4)
    view[0, :3], view[1, :3], view[2, :3] = right, true_up, -forward
    view[:3, 3] = -view[:3, :3] @ eye
    return view


def perspective(fov_y, aspect, near, far):
    """OpenGL perspective projection."""
    f = 1.0 / math.tan(fov_y / 2.0)
    matrix = np.zeros((4, 4))
    matrix[0, 0] = f / aspect
    matrix[1, 1] = f
    matrix[2, 2] = (far + near) / (near - far)
    matrix[2, 3] = 2.0 * far * near / (near - far)
    matrix[3, 2] = -1.0
    return matrix


def orthographic(half, near, far):
    """Symmetric orthographic projection."""
    matrix = np.identity(4)
    matrix[0, 0] = matrix[1, 1] = 1.0 / half
    matrix[2, 2] = -2.0 / (far - near)
    matrix[2, 3] = -(far + near) / (far - near)
    return matrix


def light_direction(sun_angle):
    """Unit vector towards the sun.  Positive angles cast shadows right-down."""
    return Vec3(-0.85 * sun_angle, 0.6 * sun_angle, 1.0).normalised()


def light_matrix(centre, radius, to_light):
    """Orthographic view-projection that covers a disc of ``radius``."""
    centre = np.array((centre[0], centre[1], 0.0))
    eye = centre + np.asarray(to_light, float) * 80.0
    view = look_at(eye, centre, (0.0, 1.0, 0.0))
    return orthographic(radius, 20.0, 150.0) @ view


class Camera:
    """An orbit camera tilted away from straight down."""

    def __init__(self):
        """Create a camera looking at the origin."""
        self.target = np.zeros(3)
        self.distance = 100.0
        self.near, self.far = 5.0, 400.0
        self.aspect = 1.6
        self.eye = np.array((0.0, 0.0, 100.0))
        self.up = np.array((0.0, 1.0, 0.0))
        self.view = np.identity(4)
        self.projection = np.identity(4)
        self.update(38.0, 1.0, 1.6)

    def update(self, view_angle, zoom, aspect, target=None):
        """Recompute the matrices; ``view_angle`` is in degrees from vertical."""
        if target is not None:
            self.target = np.array((target[0], target[1], 0.0))
        self.aspect = max(aspect, 0.1)
        slope = math.tan(FIELD_OF_VIEW / 2.0)
        fit = max(HALF_WIDTH / (slope * self.aspect), HALF_HEIGHT / slope)
        self.distance = fit / zoom
        tilt = math.radians(view_angle)
        offset = np.array((0.0, -math.sin(tilt), math.cos(tilt)))
        self.eye = self.target + offset * self.distance
        self.up = np.array((0.0, math.cos(tilt), math.sin(tilt)))
        self.view = look_at(self.eye, self.target, self.up)
        self.projection = perspective(FIELD_OF_VIEW, self.aspect, self.near,
                                      self.far)

    @property
    def view_projection(self):
        """Combined world to clip matrix."""
        return self.projection @ self.view

    def ray(self, ndc_x, ndc_y):
        """World-space ``(origin, unit direction)`` through a screen point."""
        slope = math.tan(FIELD_OF_VIEW / 2.0)
        local = np.array((ndc_x * slope * self.aspect, ndc_y * slope, -1.0))
        direction = self.view[:3, :3].T @ local
        return self.eye.copy(), direction / np.linalg.norm(direction)

    def ground_point(self, ndc_x, ndc_y, height=0.0):
        """Where the ray through a screen point meets the plane ``z = height``."""
        origin, direction = self.ray(ndc_x, ndc_y)
        along = (height - origin[2]) / min(direction[2], -0.05)
        hit = origin + direction * along
        return Vec3(float(hit[0]), float(hit[1]), float(height))

    def project(self, point):
        """``(ndc_x, ndc_y, view_depth)`` of a world point."""
        clip = self.view_projection @ np.array((*point, 1.0))
        return clip[0] / clip[3], clip[1] / clip[3], clip[3]
