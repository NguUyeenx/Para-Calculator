"""Editable measurements and immediate natural-spline chart preview."""

from copy import deepcopy

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QComboBox, QDoubleSpinBox, QFrame, QHBoxLayout,
    QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)


class TrajectoryEditor(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self._loading = False
        self._valid = True
        self._key = controller.profile_key
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        header = QHBoxLayout()
        title = QLabel('Trajectory lab')
        title.setObjectName('Title')
        header.addWidget(title)
        header.addStretch()
        self.selector = QComboBox()
        self.selector.setMinimumWidth(265)
        for key, profile in controller.engine.profiles.items():
            self.selector.addItem(profile['name'], key)
        self.selector.setCurrentIndex(self.selector.findData(self._key))
        header.addWidget(self.selector)
        layout.addLayout(header)
        subtitle = QLabel('Turn your measurements into a live distance curve. Valid edits also update the overlay.')
        subtitle.setObjectName('Muted')
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)
        self.source_label = QLabel()
        self.source_label.setObjectName('Warning')
        self.source_label.setWordWrap(True)
        layout.addWidget(self.source_label)

        body = QHBoxLayout()
        body.setSpacing(16)
        plot_card = QFrame()
        plot_card.setObjectName('Card')
        plot_layout = QVBoxLayout(plot_card)
        plot_layout.setContentsMargins(8, 10, 8, 8)
        figure = Figure(figsize=(6, 4), dpi=100, facecolor='#171e2b', layout='constrained')
        self.canvas = FigureCanvasQTAgg(figure)
        self.axes = figure.add_subplot(111)
        self.canvas.setMinimumSize(340, 320)
        plot_layout.addWidget(self.canvas)
        note = QLabel('NATURAL CUBIC SPLINE   /   Negative overshoot is clamped to 0 m')
        note.setObjectName('Muted')
        note.setWordWrap(True)
        plot_layout.addWidget(note)
        body.addWidget(plot_card, 3)
        table_panel = QFrame()
        table_panel.setObjectName('Card')
        table_layout = QVBoxLayout(table_panel)
        table_layout.setContentsMargins(15, 15, 15, 15)
        label = QLabel('MEASUREMENT POINTS')
        label.setObjectName('Section')
        table_layout.addWidget(label)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(['Pitch (°)', 'Distance (m)'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumWidth(245)
        self.table.setMinimumHeight(300)
        table_layout.addWidget(self.table, 1)
        row_actions = QHBoxLayout()
        add = QPushButton('+ Add point')
        remove = QPushButton('Remove')
        add.clicked.connect(self._add_point)
        remove.clicked.connect(self._remove_point)
        row_actions.addWidget(add)
        row_actions.addWidget(remove)
        table_layout.addLayout(row_actions)
        radius_row = QHBoxLayout()
        radius_row.addWidget(QLabel('AoE radius (m)'))
        self.radius = QDoubleSpinBox()
        self.radius.setRange(0, 100)
        self.radius.setDecimals(2)
        self.radius.setSingleStep(.25)
        radius_row.addWidget(self.radius)
        table_layout.addLayout(radius_row)
        body.addWidget(table_panel, 2)
        layout.addLayout(body, 1)
        self.validation_label = QLabel()
        self.validation_label.setWordWrap(True)
        layout.addWidget(self.validation_label)
        footer = QHBoxLayout()
        self.dirty_label = QLabel()
        self.dirty_label.setObjectName('Muted')
        footer.addWidget(self.dirty_label)
        footer.addStretch()
        reload_button = QPushButton('Discard unsaved edits')
        reload_button.clicked.connect(self.discard_changes)
        footer.addWidget(reload_button)
        self.save_button = QPushButton('Save trajectories')
        self.save_button.setObjectName('Primary')
        self.save_button.clicked.connect(self.save)
        footer.addWidget(self.save_button)
        layout.addLayout(footer)

        self.selector.currentIndexChanged.connect(self._select)
        self.table.itemChanged.connect(self._edit)
        self.radius.valueChanged.connect(self._edit)
        controller.trajectories_saved.connect(self._saved)
        self._load_profile()

    @property
    def current_key(self):
        return self._key

    @property
    def has_invalid_edits(self):
        return not self._valid

    def _select(self, index):
        if self._loading:
            return
        if not self._valid:
            self.selector.blockSignals(True)
            self.selector.setCurrentIndex(self.selector.findData(self._key))
            self.selector.blockSignals(False)
            self.validation_label.setText('Fix invalid cells or discard edits before switching profiles.')
            return
        self._key = self.selector.itemData(index)
        self._load_profile()

    def _load_profile(self):
        self._loading = True
        profile = self.controller.engine.profiles[self._key]
        self.table.setRowCount(len(profile['points']))
        for row, point in enumerate(profile['points']):
            for column, value in enumerate(point):
                item = QTableWidgetItem(repr(float(value)))
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(row, column, item)
        self.radius.setValue(profile['aoe_radius_m'])
        self.source_label.setText(profile['source'])
        self._loading = False
        self._valid = True
        self.validation_label.setText('Endpoints −90° and +90° are required. Angles must be unique; distances must be ≥ 0.')
        self.validation_label.setStyleSheet('color: #8d9aaf')
        self.save_button.setEnabled(True)
        self._update_dirty()
        self._plot()

    def _points(self):
        points = []
        for row in range(self.table.rowCount()):
            try:
                points.append([float(self.table.item(row, col).text()) for col in range(2)])
            except (ValueError, AttributeError) as exc:
                raise ValueError(f'Row {row + 1}: enter a numeric angle and distance') from exc
        return points

    def _edit(self, *_):
        if self._loading:
            return
        try:
            self.controller.update_trajectory(self._key, self._points(), self.radius.value())
        except ValueError as exc:
            self._valid = False
            self.validation_label.setText(str(exc) + ' • Overlay retains the last valid curve.')
            self.validation_label.setStyleSheet('color: #ffaaa0')
            self.save_button.setEnabled(False)
            self._update_dirty()
            return
        self._valid = True
        self.validation_label.setText('Valid curve • Live preview updated • Save to keep these measurements.')
        self.validation_label.setStyleSheet('color: #62e6c5')
        self.source_label.setText(self.controller.engine.profiles[self._key]['source'])
        self.save_button.setEnabled(True)
        self._update_dirty()
        self._plot()

    def _plot(self):
        profile = self.controller.engine.profiles[self._key]
        points = np.asarray(profile['points'])
        angles = np.linspace(-90, 90, 361)
        distances = [self.controller.engine.distance(self._key, angle) for angle in angles]
        ax = self.axes
        ax.clear()
        ax.set_facecolor('#171e2b')
        ax.plot(angles, distances, color='#62e6c5', linewidth=2, label='Natural cubic spline')
        ax.fill_between(angles, distances, color='#62e6c5', alpha=.07)
        ax.scatter(points[:, 0], points[:, 1], s=21, c='#f7c87a', edgecolors='#171e2b', zorder=3, label='Data points')
        ax.set(xlim=(-90, 90), ylim=(0, max(1, max(distances) * 1.15)),
               xlabel='Pitch angle (°)', ylabel='Horizontal distance (m)')
        ax.set_xticks([-90, -60, -30, 0, 30, 60, 90])
        ax.grid(color='#344158', alpha=.4, linewidth=.6)
        ax.tick_params(colors='#a7b4c8', labelsize=9)
        ax.xaxis.label.set_color('#a7b4c8')
        ax.yaxis.label.set_color('#a7b4c8')
        for spine in ax.spines.values():
            spine.set_color('#344158')
        legend = ax.legend(facecolor='#171e2b', edgecolor='#344158', fontsize=8, loc='upper left')
        for text in legend.get_texts():
            text.set_color('#dce6ef')
        self.canvas.draw_idle()

    def _add_point(self):
        if not self._valid:
            return
        points = sorted(self._points())
        left, right = max(zip(points, points[1:]), key=lambda pair: pair[1][0] - pair[0][0])
        angle = (left[0] + right[0]) / 2
        distance = self.controller.engine.distance(self._key, angle)
        self.controller.update_trajectory(self._key, points + [[angle, distance]], self.radius.value())
        self._load_profile()

    def _remove_point(self):
        row = self.table.currentRow()
        if row < 0 or not self._valid:
            return
        points = self._points()
        if len(points) <= 3 or points[row][0] in (-90, 90):
            self.validation_label.setText('Keep at least three points, including the two endpoint angles.')
            return
        del points[row]
        self.controller.update_trajectory(self._key, points, self.radius.value())
        self._load_profile()

    def _update_dirty(self):
        self.dirty_label.setText('Unsaved edits' if self.controller.trajectories_dirty or not self._valid else 'All changes saved')

    def _saved(self):
        self._update_dirty()

    def save(self):
        if not self._valid:
            return
        try:
            self.controller.save_trajectories()
        except (OSError, ValueError) as exc:
            self.controller.error.emit(f'Could not save trajectories: {exc}')

    def discard_changes(self):
        try:
            from core.trajectory_engine import TrajectoryEngine
            bundle = self.controller.store.load()
            self.controller.engine = TrajectoryEngine(bundle.trajectories)
            self.controller.trajectories_dirty = False
            self._load_profile()
            self.controller.changed.emit()
        except (OSError, ValueError) as exc:
            self.controller.error.emit(str(exc))
