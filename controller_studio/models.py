"""Backend-independent input and measurement models."""
from dataclasses import dataclass, field
import math

BUTTONS = ('South', 'East', 'West', 'North', 'Back', 'Guide', 'Start',
           'L stick', 'R stick', 'L shoulder', 'R shoulder', 'Up', 'Down',
           'Left', 'Right', 'Misc', 'Paddle 1', 'Paddle 2', 'Paddle 3', 'Paddle 4', 'Touchpad')
AXES = ('Left X', 'Left Y', 'Right X', 'Right Y', 'Left trigger', 'Right trigger')

@dataclass
class Snapshot:
    axes: list[float] = field(default_factory=list)
    buttons: list[bool] = field(default_factory=list)
    hats: list[tuple[int, int]] = field(default_factory=list)
    standard_axes: list[float] = field(default_factory=list)
    standard_buttons: list[bool] = field(default_factory=list)
    power: str = 'unknown'

@dataclass
class StickMetrics:
    """Peak radius per angular sector; missing sectors are never zero-filled."""
    peaks: list[float | None] = field(default_factory=lambda: [None] * 72)

    def add(self, x: float, y: float):
        radius = math.hypot(x, y)
        if radius < 0.2:
            return
        index = int((math.atan2(y, x) + math.pi) / (2 * math.pi) * len(self.peaks)) % len(self.peaks)
        self.peaks[index] = max(radius, self.peaks[index] or 0)

    def summary(self):
        values = [v for v in self.peaks if v is not None]
        return {'coverage_percent': len(values) / len(self.peaks) * 100,
                'mean_radial_error_percent': (sum(abs(v - 1) for v in values) / len(values) * 100
                                              if len(values) == len(self.peaks) else None),
                'sector_peak_radii': self.peaks[:]}

@dataclass
class Session:
    samples: int = 0
    minimum: list[float] = field(default_factory=list)
    maximum: list[float] = field(default_factory=list)
    pressed: set[int] = field(default_factory=set)
    sticks: list[StickMetrics] = field(default_factory=lambda: [StickMetrics(), StickMetrics()])

    def add(self, state: Snapshot):
        self.samples += 1
        if len(self.minimum) != len(state.axes):
            self.minimum, self.maximum = state.axes[:], state.axes[:]
        self.minimum = [min(a, b) for a, b in zip(self.minimum, state.axes)]
        self.maximum = [max(a, b) for a, b in zip(self.maximum, state.axes)]
        self.pressed.update(i for i, down in enumerate(state.buttons) if down)


def idle_summary(samples):
    if not samples:
        return None
    count = len(samples)
    x = sum(s[0] for s in samples) / count
    y = sum(s[1] for s in samples) / count
    return {'samples': count, 'mean_x': x, 'mean_y': y,
            'center_offset_percent': math.hypot(x, y) * 100,
            'peak_to_peak_x_percent': (max(s[0] for s in samples) - min(s[0] for s in samples)) * 100,
            'peak_to_peak_y_percent': (max(s[1] for s in samples) - min(s[1] for s in samples)) * 100}
