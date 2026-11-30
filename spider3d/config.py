"""User-adjustable settings, shared by every layer.

:data:`SLIDERS` is the single description of each numeric setting.  The
settings panel is generated from it, and :meth:`Settings.set` uses it to keep
values in range, so adding a setting only needs a field and a spec here.
"""
from dataclasses import dataclass

#: Colour schemes the renderer knows about, as ``key: display name``.
SPECIES = {
    'redknee': 'Mexican red-knee',
    'black': 'Brazilian black',
    'cobalt': 'Cobalt blue',
    'golden': 'Golden knee',
}


@dataclass(frozen=True)
class SliderSpec:
    """Description of one numeric setting."""

    key: str
    label: str
    group: str
    minimum: float
    maximum: float
    help: str


SLIDERS = (
    SliderSpec('speed', 'Speed', 'Movement', 0.5, 2.0,
               'How fast the spider walks and turns.'),
    SliderSpec('walk_bounce', 'Walk bounce', 'Movement', 0.0, 3.0,
               'How much the body bobs while walking.'),
    SliderSpec('step_height', 'Step height', 'Movement', 0.2, 2.5,
               'How high the feet are lifted.'),
    SliderSpec('size', 'Spider size', 'Body', 0.5, 1.5,
               'Overall size.'),
    SliderSpec('body_height', 'Body height', 'Body', 0.4, 1.7,
               'How high the body is carried.'),
    SliderSpec('body_scale', 'Body scale', 'Body', 0.6, 1.35,
               'Size of the body relative to the legs.'),
    SliderSpec('leg_thickness', 'Leg thickness', 'Body', 0.6, 1.5,
               'Thickness of the legs and palps.'),
    SliderSpec('leg_reach', 'Leg reach', 'Body', 0.8, 1.2,
               'How widely the feet are placed.'),
    SliderSpec('hairiness', 'Hair length', 'Body', 0.0, 1.8,
               'Length of the hair.'),
    SliderSpec('hair_bristle', 'Hair bristle', 'Body', 0.0, 1.6,
               'How far the hairs stand out and how unruly they are.'),
    SliderSpec('view_angle', 'View angle', 'Camera and light', 0.0, 68.0,
               'Camera tilt in degrees; 0 looks straight down.'),
    SliderSpec('zoom', 'Zoom', 'Camera and light', 0.6, 2.4,
               'Camera magnification.'),
    SliderSpec('focus_blur', 'Depth of field', 'Camera and light', 0.0, 1.0,
               'Strength of the out-of-focus blur.'),
    SliderSpec('sun_angle', 'Sun angle', 'Camera and light', -1.5, 1.5,
               'Direction and length of the shadows.'),
)

_SPEC_BY_KEY = {spec.key: spec for spec in SLIDERS}


@dataclass
class Settings:
    """Current values of everything the user can change."""

    speed: float = 1.0
    walk_bounce: float = 1.0
    step_height: float = 1.0
    size: float = 1.0
    body_height: float = 1.0
    body_scale: float = 1.0
    leg_thickness: float = 1.0
    leg_reach: float = 1.0
    hairiness: float = 1.0
    hair_bristle: float = 1.0
    view_angle: float = 38.0
    zoom: float = 1.15
    focus_blur: float = 0.45
    sun_angle: float = 0.7
    species: str = 'redknee'
    user_control: bool = False
    follow_camera: bool = False

    def set(self, key, value):
        """Assign the slider setting ``key``, clamped to its allowed range."""
        spec = _SPEC_BY_KEY[key]
        setattr(self, key, min(max(float(value), spec.minimum), spec.maximum))
