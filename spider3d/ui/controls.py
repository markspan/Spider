"""Translates mouse and keyboard input into actions on the world.

Kept separate from the OpenGL widget, so it can be tested without a window.
"""
from PySide6.QtCore import Qt

from ..sim.spider import HELD_LIFT, Mode
from ..sim.vec import Vec3
from ..view.picking import pick

ARROWS = {Qt.Key.Key_Left: ('turn', 1), Qt.Key.Key_Right: ('turn', -1),
          Qt.Key.Key_Up: ('forward', 1), Qt.Key.Key_Down: ('forward', -1)}


class Controller:
    """Input state for one world seen through one camera.

    Screen positions are given in normalised device coordinates.
    """

    def __init__(self, world, settings, camera):
        """Control ``world`` as seen through ``camera``."""
        self.world = world
        self.settings = settings
        self.camera = camera
        self.ndc = (0.25, -0.35)
        self.grabbed = None
        self._grab_offset = Vec3()
        self._held_arrows = []

    # -- pointer --------------------------------------------------------------

    def pointer_height(self):
        """Height of the plane in which the pointer currently moves."""
        if self.grabbed == 'leg':
            return HELD_LIFT * self.settings.size
        if self.grabbed == 'body':
            return self.world.spider.height.value
        return 0.0

    def pointer_point(self):
        """World position under the mouse."""
        return self.camera.ground_point(*self.ndc, height=self.pointer_height())

    def update_pointer(self):
        """Send the pointer to the spider (call every frame: the camera moves)."""
        point = self.pointer_point()
        if self.grabbed == 'body':
            point = point + self._grab_offset
        self.world.set_pointer(point)

    def move(self, ndc):
        """The mouse moved."""
        self.ndc = ndc

    def press(self, ndc):
        """Left button down: grab whatever part of the spider is there.

        Returns ``'leg'``, ``'body'`` or ``None``.
        """
        self.ndc = ndc
        spider = self.world.spider
        hit = pick(*self.camera.ray(*ndc), spider.pose(),
                   self.settings.body_scale)
        if hit is None or spider.mode == Mode.ENTERING:
            return None
        self.grabbed, index = hit
        if self.grabbed == 'leg':
            spider.grab_leg(index)
        else:
            # Keep the same spot of the body under the cursor.
            self._grab_offset = (spider.position - self.pointer_point()).flat()
            spider.grab_body()
        self.update_pointer()
        return self.grabbed

    def release(self):
        """Left button up."""
        if self.grabbed:
            self.grabbed = None
            self.world.spider.release()

    def add_insect(self, ndc=None):
        """Drop an insect under the mouse."""
        self.world.add_prey(self.camera.ground_point(*(ndc or self.ndc)))

    # -- keyboard -------------------------------------------------------------

    def _apply_arrows(self):
        controls = self.world.spider.controls
        controls.forward = controls.turn = 0
        for key in self._held_arrows:   # the most recent key wins
            axis, value = ARROWS[key]
            setattr(controls, axis, value)

    def key_down(self, key):
        """Handle a key press; returns true if it was used."""
        spider = self.world.spider
        if key in ARROWS:
            if key not in self._held_arrows:
                self._held_arrows.append(key)
            self._apply_arrows()
        elif key == Qt.Key.Key_Space:
            if self.settings.user_control:
                spider.crouch()
            else:
                self.add_insect()
        elif key == Qt.Key.Key_G and self.settings.user_control:
            spider.spin()
        elif key == Qt.Key.Key_A:
            spider.stand_tall = not spider.stand_tall
        else:
            return False
        return True

    def key_up(self, key):
        """Handle a key release."""
        if key in ARROWS and key in self._held_arrows:
            self._held_arrows.remove(key)
            self._apply_arrows()
        elif key == Qt.Key.Key_Space:
            self.world.spider.leap()

    def release_all(self):
        """Forget held keys and buttons (used when the window loses focus)."""
        self._held_arrows.clear()
        self._apply_arrows()
        if self.world.spider.mode == Mode.CROUCHING:
            self.world.spider.leap()
        self.release()
