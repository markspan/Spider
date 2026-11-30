"""The settings panel, generated from :data:`spider3d.config.SLIDERS`."""
from itertools import groupby

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QHBoxLayout,
                               QLabel, QPushButton, QScrollArea, QSlider,
                               QVBoxLayout, QWidget)

from ..config import SLIDERS, SPECIES, Settings
from ..render.quality import ORDER

#: Slider positions between minimum and maximum.
RESOLUTION = 200


class SettingsPanel(QFrame):
    """Edits a :class:`~spider3d.config.Settings` object in place.

    No child takes keyboard focus, so the keys always reach the spider.
    """

    quality_chosen = Signal(str)
    full_screen_requested = Signal()
    insect_requested = Signal()

    WIDTH = 270

    def __init__(self, settings, parent=None):
        """Build the controls for ``settings``."""
        super().__init__(parent)
        self.setObjectName('panel')
        self.settings = settings
        self._sliders = {}
        self._checks = {}

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(14, 6, 14, 12)
        layout.setSpacing(3)

        for group, specs in groupby(SLIDERS, key=lambda spec: spec.group):
            self._heading(layout, group)
            for spec in specs:
                self._slider(layout, spec)

        self._heading(layout, 'Appearance')
        self.species = self._combo(layout, 'Species', SPECIES)
        self.species.currentIndexChanged.connect(
            lambda _: setattr(settings, 'species', self.species.currentData()))
        qualities = {'auto': 'Automatic', **{q: q.title() for q in ORDER}}
        self.quality = self._combo(layout, 'Quality', qualities)
        self.quality.currentIndexChanged.connect(
            lambda _: self.quality_chosen.emit(self.quality.currentData()))

        self._heading(layout, 'Behaviour')
        self._check(layout, 'user_control', 'User control (arrow keys)')
        self._check(layout, 'follow_camera', 'Camera follows spider')

        row = QHBoxLayout()
        for text, action in (('Add insect', self.insect_requested.emit),
                             ('Full screen', self.full_screen_requested.emit),
                             ('Reset', self.reset)):
            button = QPushButton(text)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _=False, run=action: run())
            row.addWidget(button)
        layout.addSpacing(10)
        layout.addLayout(row)

        scroll = QScrollArea()
        scroll.setWidget(content)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        scroll.viewport().setAutoFillBackground(False)
        content.setAutoFillBackground(False)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 6, 1, 6)
        outer.addWidget(scroll)
        self.content_height = content.sizeHint().height() + 16
        self.refresh()

    @staticmethod
    def _heading(layout, text):
        label = QLabel(text.upper())
        label.setObjectName('group')
        layout.addWidget(label)

    def _slider(self, layout, spec):
        label = QLabel(spec.label)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, RESOLUTION)
        slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        slider.setToolTip(spec.help)
        label.setToolTip(spec.help)
        span = spec.maximum - spec.minimum
        slider.valueChanged.connect(lambda position: self.settings.set(
            spec.key, spec.minimum + span * position / RESOLUTION))
        layout.addWidget(label)
        layout.addWidget(slider)
        self._sliders[spec.key] = (slider, spec)

    def _combo(self, layout, title, options):
        row = QHBoxLayout()
        row.addWidget(QLabel(title))
        combo = QComboBox()
        combo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        for key, text in options.items():
            combo.addItem(text, key)
        row.addWidget(combo, 1)
        layout.addLayout(row)
        return combo

    def _check(self, layout, key, text):
        box = QCheckBox(text)
        box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        box.toggled.connect(lambda on: self._toggle(key, on))
        layout.addWidget(box)
        self._checks[key] = box

    def _toggle(self, key, on):
        setattr(self.settings, key, on)
        # Driving by keyboard is easier when the camera keeps up.
        if key == 'user_control' and on:
            self._checks['follow_camera'].setChecked(True)

    def refresh(self):
        """Move every control to match the settings (without side effects)."""
        for key, (slider, spec) in self._sliders.items():
            fraction = ((getattr(self.settings, key) - spec.minimum)
                        / (spec.maximum - spec.minimum))
            slider.blockSignals(True)
            slider.setValue(round(fraction * RESOLUTION))
            slider.blockSignals(False)
        for key, box in self._checks.items():
            box.blockSignals(True)
            box.setChecked(getattr(self.settings, key))
            box.blockSignals(False)
        self.species.blockSignals(True)
        self.species.setCurrentIndex(self.species.findData(self.settings.species))
        self.species.blockSignals(False)

    def reset(self):
        """Restore the default settings."""
        defaults = Settings()
        for name in vars(defaults):
            setattr(self.settings, name, getattr(defaults, name))
        self.refresh()
