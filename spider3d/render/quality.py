"""Rendering quality presets and the automatic fallback between them."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Quality:
    """One preset."""

    name: str
    render_scale: float    # internal resolution relative to the window
    samples: int           # multisample anti-aliasing
    shadow_size: int
    shadow_taps: int
    fur: float             # fraction of the maximum hair count
    depth_of_field: bool


PRESETS = {
    'low': Quality('low', 0.66, 0, 1024, 4, 0.22, False),
    'medium': Quality('medium', 0.8, 2, 1536, 6, 0.4, True),
    'high': Quality('high', 1.0, 4, 2048, 9, 0.62, True),
    'ultra': Quality('ultra', 1.0, 8, 4096, 16, 1.0, True),
}
ORDER = ('low', 'medium', 'high', 'ultra')


class AutoQuality:
    """Steps the preset down while the frame rate stays low.

    It only ever goes down, so the picture cannot oscillate between presets.
    """

    def __init__(self, start='high', minimum_fps=42.0, patience=2.5):
        """Begin at preset ``start``."""
        self.name = start
        self.minimum_fps = minimum_fps
        self.patience = patience
        self._elapsed = 0.0
        self._frames = 0
        self._grace = 3.0   # ignore start-up hitches

    def frame(self, seconds):
        """Report one frame's duration; return a new preset name or ``None``."""
        if self._grace > 0:
            self._grace -= seconds
            return None
        self._elapsed += seconds
        self._frames += 1
        if self._elapsed < self.patience:
            return None
        fps = self._frames / self._elapsed
        self._elapsed, self._frames = 0.0, 0
        index = ORDER.index(self.name)
        if fps < self.minimum_fps and index > 0:
            self.name = ORDER[index - 1]
            self._grace = 1.0
            return self.name
        return None
