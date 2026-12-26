"""Live calibration stick views with display-only zoom."""
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QLabel, QPushButton
from .widgets import StickPlot
from ..models import StickMetrics

class LiveSticks(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        self.mode = QComboBox()
        self.mode.addItems(['Normal', '10× zoom', 'Check circularity'])
        layout.addWidget(self.mode)
        row = QHBoxLayout()
        self.plots, self.labels = [], []
        for title in ('Left stick', 'Right stick'):
            column = QVBoxLayout()
            column.addWidget(QLabel(title))
            plot = StickPlot()
            column.addWidget(plot)
            label = QLabel('Waiting for controller input')
            column.addWidget(label)
            row.addLayout(column)
            self.plots.append(plot)
            self.labels.append(label)
        layout.addLayout(row)
        reset = QPushButton('Clear traces and measurements')
        reset.clicked.connect(self.reset)
        layout.addWidget(reset)
        self.mode.currentIndexChanged.connect(self.reset)
        self.reset()

    def reset(self):
        self.metrics = [StickMetrics(), StickMetrics()]
        for plot in self.plots:
            plot.clear()
            plot.zoom = 10 if self.mode.currentIndex() == 1 else 1
            plot.update()

    def update_axes(self, axes):
        for i, plot in enumerate(self.plots):
            x, y = axes[i*2:i*2+2]
            plot.set_point((x, y))
            text = f'X {x:+.5f}   Y {y:+.5f}'
            if self.mode.currentIndex() == 2:
                self.metrics[i].add(x, y)
                result = self.metrics[i].summary()
                error = result['mean_radial_error_percent']
                text += f"\nCoverage {result['coverage_percent']:.0f}%"
                if error is not None:
                    text += f' · Error {error:.2f}%'
            self.labels[i].setText(text)
